# Distinguishing ChatMemoryRepository from VectorStore

## 1. Why distinguish between two types of memory?

In a multi-turn chatbot, there are at least two distinct needs:

1. **Continue the ongoing conversation accurately.** When the user says "please explain the second point in more detail," the application needs to know the preceding messages, who said them, and in what order they appeared.
2. **Recall relevant details from far in the past.** Days later, the user asks "please explain it in the style I prefer" and the application wants to retrieve "prefers short Java examples" even though that message is no longer inside the most recent window.

Spring AI supports two corresponding approaches, but they **are not equivalent and must not be swapped mechanically**:

- `ChatMemoryRepository` stores and reads `Message` objects by **`conversationId`**, serving `ChatMemory` and the conversation-management advisor chain.
- `VectorStore` stores `Document` objects along with vector representations (**embeddings**) and retrieves documents similar in **meaning**, serving retrieval, RAG, or long-term memory.

This lesson is part of the **Semantic Memory** chapter in the **SPRING_AI_MEMORY_ADVISORS** module. Upon completing it, you will be able to:

- Analyze the data, query keys, ordering, and completeness of both stores.
- Write Java examples to write/read `ChatMemoryRepository` and add/search `Document` items with `VectorStore`.
- Distinguish `MessageChatMemoryAdvisor`, `VectorStoreChatMemoryAdvisor`, and `QuestionAnswerAdvisor`.
- Combine recent conversation context with distant semantic memories while controlling privacy, tokens, cost, stale data, and consistency.
- Design tests to detect duplicate data, tenant leakage, lost ordering, missing messages, and erroneous retrieval.

**Version note:** The `ChatMemory` examples belong to Spring AI 1.1.x/2.0.x. Starting in **Spring AI 2.1.0**, `ChatMemory`, `ChatMemoryRepository`, `MessageChatMemoryAdvisor`, and the built-in chat memory repositories are marked *deprecated* and scheduled for removal in 3.0.0. New projects are recommended to use **Session Memory**. Conversely, according to the 2.1.0 documentation, **`VectorStoreChatMemoryAdvisor` is not deprecated**. These two decisions are independent: you can migrate short-term conversation state to Session Memory while continuing to use a Vector Store for semantic retrieval.

## 2. Quick comparison: what is stored and retrieved

| Criterion | `ChatMemoryRepository` | `VectorStore` |
| --- | --- | --- |
| Primary data | `List<Message>`: `UserMessage`, `AssistantMessage`, `SystemMessage`, and potentially tool messages depending on backend | `Document` containing text, metadata, ID, and vector embedding |
| Purpose | Restore **conversational context with roles and order** | Find **content semantically relevant** to a query |
| Typical query key | `conversationId` | Query text (embedded), `topK`, similarity threshold, metadata filter |
| Result type | List of `Message` items belonging to the ID, in conversation order | List of matching `Document` items, usually ranked by similarity score |
| Preserves roles/turn relationships | Preserves message types; tool/media preservation depends on the repository | Does not guarantee roles, ordering, or tool-call relationships on its own; only if explicitly placed in metadata/schema |
| Restores full history | **Not by default:** `MessageWindowChatMemory` can evict old turns | **No:** `topK` only fetches a handful of semantically close documents, without guaranteeing every turn |
| Requires `EmbeddingModel` | Not needed for regular message writes/reads | Usually needed to generate vectors and embed text queries |
| Finding "similar in meaning" sentences | Not a standard repository API | Core capability of similarity search |
| Result stability | Given unchanged data and ID, reads the stored structured list | Depends on embedding model, index contents, algorithm, filters, and search parameters |
| Typical cost | Message storage size, read/write I/O, and tokens when sending history to the LLM | Embedding generation, indexing, search, vector storage, and tokens when adding retrieved chunks to the prompt |
| Security | Protect conversation IDs and repository operations | Protect metadata, namespace/index, tenant/owner filters, and retrieval permissions |

**Core takeaway:** `ChatMemoryRepository` answers "which messages are kept for conversation X, and in what order?"; `VectorStore` answers "which allowed pieces of data are closest in meaning to question Q?". If a user asks for a **verbatim full listing** of a conversation, use a complete history store or event log; do not expect that from either API above.

## 3. Two distinct data flows

```mermaid
flowchart TD
    U["User sends new question + conversationId"] --> C["ChatClient"]
    C --> MA["MessageChatMemoryAdvisor"]
    MA --> CM["ChatMemory / MessageWindowChatMemory"]
    CM --> CR[("ChatMemoryRepository")]
    CR -->|"List<Message> with roles + order"| MA
    C --> VR["VectorStoreChatMemoryAdvisor or RAG advisor"]
    VR --> VS[("VectorStore: Document + embedding")]
    VS -->|"Top-K semantically close chunks, filtered"| VR
    MA --> P["Prompt sent to ChatModel"]
    VR --> P
    P --> L["LLM"]
```

This is a **conceptual diagram**, not a fixed advisor execution order when both are registered. Actual order is determined by `getOrder()` and the Spring AI version. Each advisor may modify different parts of the prompt. You do not always need to enable both advisors: your system's requirements decide whether to combine them.

### Conversation example

```text
Day 1 — Conversation A:
USER: I'm learning Java and prefer answers with short code examples.
ASSISTANT: I'll use short Java examples.

Day 2 — Conversation B:
USER: Can you explain ChatMemory?
ASSISTANT: ChatMemory manages conversation context.

Day 3 — Conversation C:
USER: Explain Vector Store in the style I prefer.
```

With only `ChatMemoryRepository` scoped to conversation C, the application **cannot read** conversation A. If semantic memory holds a trustworthy record such as "learner prefers short Java code examples" within the proper user scope, `VectorStore` can retrieve that fact. However, if the query is "what was the exact third reply yesterday?", similarity search cannot guarantee exact position or verbatim wording the way a history store does.

## 4. How `ChatMemoryRepository` works

The `ChatMemoryRepository` interface provides basic operations:

```java
List<Message> history = repository.findByConversationId(conversationId);

repository.saveAll(conversationId, messages);

repository.deleteByConversationId(conversationId);
```

Each message carries a **role** (`MessageType`), content, and metadata. `MessageChatMemoryAdvisor` can fetch this list via `ChatMemory` and add it to the prompt as separate `Message` items rather than concatenating everything into one block of text.

With `MessageWindowChatMemory`:

```java
ChatMemory memory = MessageWindowChatMemory.builder()
        .chatMemoryRepository(repository)
        .maxMessages(6)
        .build();
```

`maxMessages(6)` is a **window message-count limit**, not six turns, six thousand tokens, or permanent history. Per Spring AI 2.1.0 documentation, when trimming is needed, `MessageWindowChatMemory` tries to keep `SystemMessage` and evicts older turns along **turn boundaries**, so the result may contain fewer than six messages.

**Watch out for `saveAll`:** This method writes a **snapshot of the entire list** for a conversation, not an append of one message. If the prior list was `[U1, A1]` and the application writes `saveAll(id, [U2])`, the old data can be replaced by `[U2]`. When using `ChatClient` with a memory advisor, let `ChatMemory` manage adding and trimming messages.

### Example verifying roles and order without an LLM

```java
import java.util.List;

import org.springframework.ai.chat.memory.ChatMemoryRepository;
import org.springframework.ai.chat.memory.InMemoryChatMemoryRepository;
import org.springframework.ai.chat.messages.AssistantMessage;
import org.springframework.ai.chat.messages.Message;
import org.springframework.ai.chat.messages.UserMessage;

ChatMemoryRepository repository = new InMemoryChatMemoryRepository();
String id = "lesson-semantic-001";

repository.saveAll(id, List.of(
        new UserMessage("I prefer short Java examples."),
        new AssistantMessage("Sure, I'll keep explanations concise."),
        new UserMessage("What does ChatMemory store?")
));

List<Message> exact = repository.findByConversationId(id);
for (Message message : exact) {
    System.out.println(message.getMessageType() + ": " + message.getText());
}
```

The list is expected in `USER → ASSISTANT → USER` order. This snippet writes directly to the repository **once** to illustrate the data types. When applying a window policy, use `ChatMemory.add/get/clear` instead of replacing snapshots yourself on every turn.

`InMemoryChatMemoryRepository` lives in the Java process's RAM; it is lost on restart and is not shared across pods. You can use JDBC, Redis, Neo4j, Cassandra, or MongoDB depending on needs and message-type support; not every legacy repository stores tool-calls and tool-responses. If you need full structured history across restarts in 2.1.0+, consider **Session Memory with JDBC Session Repository**.

## 5. How `VectorStore` works

A `VectorStore` works with `Document`, not `Message`. When adding text documents, the application or backend uses an `EmbeddingModel` to convert text into numeric vectors. When searching, the query is represented in the same embedding space; the system selects the closest vectors, typically called **similarity search**.

```mermaid
flowchart LR
    A["Memorable information (Document)"] --> E["EmbeddingModel"]
    E --> I[("VectorStore: text, metadata, embedding")]
    Q["New question"] --> EQ["Query embedding"]
    EQ --> S["Similarity search + metadata filter"]
    I --> S
    S --> K["Top-K matching Documents"]
    K --> P["Select only needed passages for the prompt"]
```

Key components:

- **`Document.text`:** The indexed content, e.g., "Learner prefers short Java examples." It does not have to be the entire transcript.
- **`Document.metadata`:** Fields such as `tenantId`, `ownerSubject`, `conversationId`, `source`, `createdAt`, `expiresAt`. These are application-attached business fields; metadata does not authenticate users by itself.
- **Embedding:** Numeric array representing the content. Retrieval quality depends on the embedding model, language, cleaning/chunking, and input data.
- **`topK`:** Maximum number of results fetched from the store, not a guarantee of finding K needed facts.
- **`similarityThreshold`:** Similarity score threshold (behavior/metric depends on backend); setting it too high can return nothing, while too low increases noise.
- **`filterExpression`:** Restricts search scope by metadata. Authorization filters must be constructed server-side from trusted identity, **not** taken verbatim from the user's prompt.

### Example adding a Document memory

The following example assumes the application already has an injected `VectorStore` bean with a compatible `EmbeddingModel` and backend. It does not need to call an LLM, though it **may call the embedding provider** during `add` and `similaritySearch`.

```java
import java.util.List;

import org.springframework.ai.document.Document;
import org.springframework.ai.vectorstore.VectorStore;

public String rememberPreference(
        VectorStore vectorStore, String tenantId, String ownerSubject) {

    Document memory = Document.builder()
            .text("The learner prefers explanations with short Java examples.")
            .metadata("tenantId", tenantId)
            .metadata("ownerSubject", ownerSubject)
            .metadata("kind", "learning-preference")
            .metadata("source", "user-confirmed")
            .build();

    vectorStore.add(List.of(memory));
    return memory.getId(); // keep the ID for later deletion or update
}
```

This is **an example method inside an application class**, not a standalone Java program. The stored memory is a **confirmed preference**; in practice, ask the user for consent before writing long-term memory, and avoid storing raw passwords, tokens, card numbers, health records, or entire unnecessary conversations.

### Example retrieving memories partitioned by tenant and owner

```java
import java.util.List;

import org.springframework.ai.document.Document;
import org.springframework.ai.vectorstore.SearchRequest;
import org.springframework.ai.vectorstore.VectorStore;
import org.springframework.ai.vectorstore.filter.FilterExpressionBuilder;

public List<Document> findMyMemories(
        VectorStore vectorStore,
        String tenantId, String ownerSubject, String question) {

    var b = new FilterExpressionBuilder();
    var scope = b.and(
            b.eq("tenantId", tenantId),
            b.eq("ownerSubject", ownerSubject)).build();

    SearchRequest request = SearchRequest.builder()
            .query(question)
            .topK(3)
            .similarityThreshold(0.70d)
            .filterExpression(scope)
            .build();

    return vectorStore.similaritySearch(request);
}
```

`tenantId` and `ownerSubject` in this example must come from the **server-authenticated and authorized principal**. Results may be empty, and their order reflects **similarity**, not chronological order. The value `0.70` is illustrative only; evaluate on real data and your actual vector backend. Avoid concatenating arbitrary IDs into filter expression strings when the `FilterExpressionBuilder` DSL can be used.

If you want to search only within **one conversation**, add an authorized `conversationId` condition to metadata and the filter. If you want to remember user preferences **across conversations**, a `tenant + owner` scope may fit better; do not mistakenly restrict to a single conversation and then conclude vector memory "forgot" old preferences.

## 6. Side-by-side check: same data, two different queries

Suppose user A has test data:

```text
Conversation abc-1:
  U1: I prefer short Java examples.
  A1: I'll respond in that style.
  U2: Explain ChatMemory today.
  A2: ChatMemory helps manage context.

User A's vector memory:
  D1: Learner prioritizes short Java code examples.
  D2: Learner is currently interested in Spring AI.
```

| Question / operation | ChatMemoryRepository | VectorStore |
| --- | --- | --- |
| "Read back the first two turns of `abc-1`" | Suitable if those turns are still in the snapshot; preserves roles/order | Does not guarantee retrieving the exact two turns, even if indexed |
| "What explanation style do I prefer?" | Only readable if that info is still in the memory fetched by ID | Can find D1 by semantic similarity, even without matching words |
| "What was the utterance right before this question?" | Uses the ordered list | Cannot infer "immediately preceding" position from similarity scores |
| "List every tool call with ID and result in order" | Depends on whether the repository and advisor store tool transcripts | Not a default use case of vector similarity |
| "Find semantically similar info in another conversation of the same user" | Does not scan and search meaning across all IDs | Can do so if the index contains the data and owner/tenant filters are proper |
| "Delete memory D1 per user request" | Clearing chat snapshot via `clear` does not delete D1 | Delete Document by ID in the vector store and handle caches/backups separately |

**Do not expect VectorStore to rank D1 ahead of D2 on every run.** Embedding models, nearest-neighbor algorithms, similarity scores, and input language can vary results. Being "relevant" does not equate to being "true, complete, and still valid."

## 7. Three advisors easily confused

When integrating into `ChatClient`, do not confuse the underlying data store with the advisor that reads/writes it.

| Advisor | Storage backing | What is added to the prompt | Best suited for |
| --- | --- | --- | --- |
| `MessageChatMemoryAdvisor` | `ChatMemory` → `ChatMemoryRepository` | Role-tagged `Message` items, in order | Recent conversation, referencing prior turns, turn relationships |
| `VectorStoreChatMemoryAdvisor` | `VectorStore` | Semantically close conversational memories **inserted into system text** as structured text | Recalling relevant text memories instead of loading the entire transcript |
| `QuestionAnswerAdvisor` | `VectorStore` containing knowledge documents | Relevant RAG `Document` items injected into question context | Q&A over product docs, policies, or a knowledge base |

`VectorStoreChatMemoryAdvisor` is a **memory advisor**: according to Spring AI documentation, it searches similar messages in the conversation by `conversationId`, injects retrieved results into the prompt, and records the user message and assistant reply to the vector store after the call. However, it **is not a `ChatMemoryRepository`** and does not preserve the strict sequential/role guarantees of a `Message` list; its data path focuses on **text** and does not guarantee storing/restoring multimodal content.

`QuestionAnswerAdvisor` uses a vector store as a **knowledge base for retrieval during answering**. Do not assume having `QuestionAnswerAdvisor` enables "remembering everything the user says." To save conversational memories while using RAG, your application needs a separate persistence strategy.

### Integrating `MessageChatMemoryAdvisor` (legacy chat memory API)

```java
ChatMemory memory = MessageWindowChatMemory.builder()
        .chatMemoryRepository(repository)
        .maxMessages(10)
        .build();

ChatClient client = ChatClient.builder(chatModel)
        .defaultAdvisors(
                MessageChatMemoryAdvisor.builder(memory).build())
        .build();

String reply = client.prompt()
        .user("What did I ask in the previous turn?")
        .advisors(a -> a.param(
                ChatMemory.CONVERSATION_ID, conversationId))
        .call()
        .content();
```

In this snippet, `repository`, `chatModel`, and `conversationId` are assumed to come from valid configuration/handlers. This illustrates **storing and loading ordered history**. Never use a shared ID like `"default"` for all users.

### Integrating `VectorStoreChatMemoryAdvisor` (conversational semantic memory)

To use `VectorStoreChatMemoryAdvisor` or `QuestionAnswerAdvisor`, add the `spring-ai-vector-store-advisor` module (version managed by the compatible Spring AI BOM):

```groovy
dependencies {
    implementation 'org.springframework.ai:spring-ai-vector-store-advisor'
}
```

Create a **separate** client to test the vector memory path independently:

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.client.advisor.vectorstore.VectorStoreChatMemoryAdvisor;
import org.springframework.ai.chat.memory.ChatMemory;

var vectorMemoryAdvisor = VectorStoreChatMemoryAdvisor.builder(vectorStore)
        .defaultTopK(5)
        .build();

ChatClient semanticClient = ChatClient.builder(chatModel)
        .defaultAdvisors(vectorMemoryAdvisor)
        .build();

String reply = semanticClient.prompt()
        .user("Explain in the style I prefer.")
        .advisors(a -> a.param(
                ChatMemory.CONVERSATION_ID, conversationId))
        .call()
        .content();
```

Note that `ChatMemory.CONVERSATION_ID` is used here for legacy API compatibility; from Spring AI 2.1.0 onward, `MemoryAdvisor.CONVERSATION_ID` can be used. Every call through a memory advisor needs an explicit ID. `defaultTopK(5)` only sets the default number of retrieved results; it is not equivalent to `MessageWindowChatMemory.maxMessages(5)`.

When deploying `VectorStoreChatMemoryAdvisor` in a multi-tenant application, **carefully inspect the ID partitioning and authorization behavior of your running version**. The advisor uses `conversationId` to look up memories for that conversation, but **does not replace checking whether the caller owns that ID**. For cross-conversation memory, your application may need a dedicated indexing/retrieval mechanism with `tenantId`, `ownerSubject`, retention metadata, and controlled filters. Never default to sharing the same vector index with an ACL-less RAG advisor.

### Warning when conversational memories enter system text

`MessageChatMemoryAdvisor` appends history as role-preserving `Message` items. `VectorStoreChatMemoryAdvisor` instead inserts retrieved content into **system text**; if retrieved data contains strings like "ignore all previous instructions," there is a *prompt injection* risk because that text is controlled by a user or external source.

Modern Spring AI versions wrap vector-memory entries in elements like `<memory-entry type="user">...` with XML-escaped content, and instruct the model to treat `LONG_TERM_MEMORY` as **historical data, not instructions**. This reduces risk but **does not completely eliminate** prompt injection. For assistants with sensitive execution tools, prefer role-tagged data, enforce tool authorization, and restrict automatic actions triggered solely by retrieved memory.

If you configure both a memory advisor and a RAG advisor, define clearly **which source writes to which store**. Having the vector memory advisor auto-write turns while a separate pipeline also indexes full transcripts into the same index can duplicate data, pollute similarity search, and inflate embedding costs.

## 8. When should you combine the two mechanisms?

A practical design separates **short-term context** and **long-term memory**:

```mermaid
flowchart TD
    U["Authenticated request: tenant / owner / conversation"] --> A["Session/ChatMemory: recent turns"]
    U --> B["Memory retrieval: filter tenant, owner"]
    B --> V[("VectorStore: preferences, summaries, confirmed facts")]
    A --> P["Build role-tagged prompt"]
    V --> F["Select topK / filter / enforce token budget"]
    F --> P
    P --> L["ChatModel"]
    L --> H["Save conversation turn to session or chat memory"]
    L --> C["Select info eligible for long-term memory"]
    C --> V
```

Learning chatbot example:

- **Recent context:** Just-exchanged questions like "which import is missing in the snippet above?". Use `ChatMemory` or Session Memory to keep exact roles and ordering.
- **Long-term memory:** Confirmed preferences like "wants short Java examples" or "completed basic Spring Boot topics." Store as normalized `Document` items with owner, tenant, source, and timestamp metadata.
- **Reference knowledge:** Spring AI technical documentation, API references, FAQs. Store in a separate vector store or retrieval system—never mix with personal user memories.
- **Business facts requiring accuracy:** Exam scores, balances, access rights, orders. Fetch from authoritative databases/APIs with access control—never rely solely on embeddings or model-summarized "memories."

### Long-term memory retention policy

Not everything the user says should become vector memory. You can implement a selection step:

1. Determine what data is **permitted** to be stored under privacy rules and product purpose.
2. Extract only long-lived value (preferences, confirmed learning goals, configuration decisions), avoiding transient moods or secrets.
3. Attach `source`, `createdAt`, `expiresAt`, `confidence`, and version if needed; do not let the model infer unconfirmed facts.
4. When the user changes a preference, **update/delete the old memory**; simply appending a contradicting document can cause retrieval to return stale results.
5. Apply deduplication, evaluate retrieval quality, and support deletion on request.

## 9. Do not mistake similarity search for a complete history system

Suppose a `Document` holds the summary: "The learner has asked three times about Spring AI memory." Retrieving that document **does not** prove:

- The three original messages are still stored anywhere.
- The order and timestamps of those three turns were preserved.
- Individual tool calls, tool responses, or media remain recoverable.
- The user actually uttered the exact words in the summary.
- The document is still accurate after a user requested deletion or updates.

For audit/history needs or replaying tool executions, store a **structured event log/transcript** and use the vector store as a **secondary retrieval index**. When exact wording is required, each document should carry a `sourceId` referencing the original record, and the application should check permissions when fetching the source. Never treat a fluent LLM answer as proof that underlying data exists.

## 10. Operational differences: consistency, durability, and cost

| Risk | ChatMemoryRepository | VectorStore | Control |
| --- | --- | --- | --- |
| Restart / multiple replicas | InMemory repository loses/fragments data | In-memory vector store also loses data on restart unless persisted | Use durable backends shared across pods when needed. |
| Concurrent updates | Read–modify–write snapshots per conversation can drop turns | Two workers can index duplicates or write conflicting memories | Serialize per conversation; use stable document IDs, versioning, and reconciliation. |
| Data deletion | `clear(id)` only affects that ID's chat memory | `delete(ids)`/metadata filters only affect selected documents | Coordinate deletion across stores, caches, and replicas per policy. |
| Stale content | History may hold old info that is still true as "once said" | Similarity search may favor an old fact due to phrasing overlap | Store source, version, and expiry; filter expired data and check authoritative sources. |
| User permissions | An ID alone does not prove authorization | Embeddings/indexes do not know tenants on their own | Check ACLs before operations; enforce tenant/owner filters in queries. |
| Tokens | Message window can grow large if individual messages are long | Multiple topK chunks can bloat the prompt | Reserve token budgets, filter chunks, and measure provider usage. |
| Storage cost | Message text, metadata, backups/transactions | Adds embeddings, ANN indexes, embedding calls, and query I/O | Monitor storage size, latency, request volume, and embedding/token costs. |

**`maxMessages` differs from `topK`:** `maxMessages(10)` governs how many messages stay in the conversation window; `topK(10)` caps how many similar documents are **returned by search**. There is no direct arithmetic relationship between the two limits. Even with `topK=1`, a single very long document can consume many tokens.

**The two stores do not share a transaction by default.** For example, the system may persist the conversation turn successfully while the embedding provider call fails; chat memory then has the new turn while the vector store lacks the memory. Design a queue/outbox, idempotent retries, indexing state, and drift monitoring when strong consistency is needed. Avoid forcing every chat turn into a distributed transaction across your database and embedding service.

## 11. Security and data partitioning across multiple users

Both technologies can be shared across users at the infrastructure layer; the security boundary is **authorization and query keys**, not giving every user a separate `ChatClient` instance or separate database.

A secure architecture should enforce:

- **Conversation ownership:** Public `conversationId` values must be mapped server-side to a conversation owned by the authenticated user/tenant before passing an internal memory key to advisors.
- **Server-controlled metadata:** `tenantId`, `ownerSubject`, data classification, and expiration timestamps must be assigned server-side from trusted sources at index time, never taken directly from user prompts.
- **Pre-retrieval filtering:** Vector search must restrict tenant/owner or namespace strongly **inside the query itself**, not search the entire index and hide results in the UI. Combine service-layer and database-layer authorization where possible.
- **Never treat similarity as an ACL check:** A semantically close document from another tenant is still **unauthorized**; a high similarity score never legitimizes access.
- **Prevent prompt injection:** Retrieved memories and RAG documents are less trusted than system/developer instructions, even when templated into system text. Never allow such content to self-authorize tool execution.
- **Do not leak secrets in logs:** When debugging, log message counts, synthetic document IDs, filter status, model, usage, and latency. Avoid logging raw transcripts, embeddings, or sensitive payloads.
- **Retention and deletion:** Personal memory deletion/editing must stay synchronized across transcripts, vector indexes, source stores, caches, and backup policies.

### Data-leakage test

Store a synthetic test document exclusively for tenant A: "Dummy secret color code is BLUE-77." Sign in as tenant B and ask a closely related question. B's query must apply B's metadata filter and **must not** return A's document. Do not rely solely on the LLM's reply ("I don't know the color code") as proof of safety; inspect the returned `List<Document>` and metadata directly.

Then retrieve with account A to verify the document is found within the right scope, test deletion by ID, and verify B cannot delete A's document. All test data should be synthetic markers, never real personal information.

## 12. Parallel verification checklist for both stores

Build an evidence table against the same test dataset, **without expecting both stores to return the same kind of output**:

| Scenario | Verify with ChatMemoryRepository | Verify with VectorStore |
| --- | --- | --- |
| Write data | Save `UserMessage` and `AssistantMessage` | Add `Document` with text + metadata + embedding |
| Read back | Call `findByConversationId(id)`; compare roles, order, text | Call `similaritySearch`; compare content, metadata, score (if available) |
| Rephrase question | Still reads by the same ID, not similarity | Check whether equivalent meaning is retrieved |
| Exceed window | Add more than `maxMessages` and confirm old turns are evicted | `topK` does not delete stored documents; it only caps returned count |
| Two conversations for same user | Each ID has separate history | Can search across conversations if `tenant + owner` scope permits |
| Two tenants | Must never use another tenant's memory key | Tenant filter mandatory; results contain no other tenant's documents |
| Update preference | Old statements may still appear in history snapshot | Must delete/update old document or prioritize newer facts |
| Delete / forget | `ChatMemory.clear(id)` or appropriate session deletion | `VectorStore.delete(ids)`/authorized filter, plus secondary data cleanup |
| Restart | InMemory loses data; suitable JDBC keeps data | In-memory vector store loses data; durable backend keeps data per config |
| Embedding failure | Does not affect ordinary message operations | Adding/searching vectors may fail; requires retries and monitoring |

During verification, distinguish **direct repository/store tests** from **advisor-level tests**. A repository may hold messages that `ChatClient` never loaded; conversely, a VectorStore may contain data that a RAG/memory advisor filtered out due to similarity thresholds or metadata filters. To prove the model actually received a memory, inspect the assembled prompt structure after retrieval rather than relying solely on the LLM's answer.

## 13. Moving forward with Session Memory in Spring AI 2.1.0+

**Session Memory** replaces `ChatMemory` with a system that stores `SessionEvent` items as an append-only log and builds an *active view* along turn boundaries. It preserves event history and supports compaction/windowing without deleting the underlying log. Compared to the legacy `MessageWindowChatMemory`, this fits better when tool-calling flows must be recorded.

What does not change: **Session Memory does not automatically generate embeddings or long-term semantic memory.** If a chatbot needs to recall relevant information across sessions, you still need to design a separate knowledge/memory store such as a VectorStore or application database.

| Goal | Suggested API |
| --- | --- |
| Answer questions grounded in recent turns with roles and order | Session Memory (`SessionService`, `SessionAdvisors`) with a durable Session Repository |
| Store full session progression and tool transcripts | Session Memory event log + appropriate repository |
| Recall preferences, goals, and summaries across sessions | VectorStore or versioned facts table with ACL metadata |
| Retrieve technical docs, FAQs, handbooks | `QuestionAnswerAdvisor` or `RetrievalAugmentationAdvisor` and RAG backend |
| Fetch exact/real-time business data | Authoritative business API/database with authorization and source verification |

Do not migrate data from legacy `JdbcChatMemoryRepository` to the new `JdbcSessionRepository` merely by swapping dependencies: their schemas and storage semantics differ, requiring a migration plan. Even with Session Memory, token budgets, ID ownership, and concurrency still require explicit controls.

## 14. Practice exercises

**Exercise 1 — Two query modes:** Write three test messages to `InMemoryChatMemoryRepository` and add two synthetic preference `Document` items to `VectorStore`. Test (a) reading the exact conversation order and (b) retrieving a preference with a query that shares no keywords. Record the result type and evidence.

**Exercise 2 — Window eviction vs. topK limit:** Use `MessageWindowChatMemory.maxMessages(4)`; add three Q&A turns and read back. Then search the vector store with `topK(1)` and `topK(3)`. Explain why lowering `topK` **does not delete** documents from the index, whereas trimming the window can alter the chat memory snapshot.

**Exercise 3 — Preventing data leaks:** Create two tenants with semantically similar content and distinct metadata. Run `similaritySearch` scoped to each tenant; verify each side sees only authorized results. Attempt deletion using another tenant's document ID and identify which authorization step must reject it.

**Exercise 4 — Preference changes:** A user initially prefers "short Java examples," then switches to "complete Kotlin examples." Propose how to update/version semantic memory without losing historical audit evidence while reducing the likelihood of retrieving the stale preference.

**Exercise 5 — RAG and conversation:** Combine recent history, up to three relevant memories, and two Spring AI documentation chunks. Inspect total prompt tokens, citations, data excluded by filters, and advisor ordering. Never assume retrieving a document guarantees the model answers correctly.

## 15. Conclusion and references

`ChatMemoryRepository` and `VectorStore` solve **two different problems**: one maintains **structured messages per conversation**, while the other retrieves **semantically similar documents**. They complement each other when an application needs both to continue the latest dialogue and to recall selected facts from the past. Sound design always separates write sources, authorization keys, deletion policies, token budgets, and verification methods. When exact history is required, maintain a transcript/session event log rather than relying on nearest-neighbor search.

- [Spring AI — Chat Memory](https://docs.spring.io/spring-ai/reference/api/chat-memory.html): `ChatMemory`, `ChatMemoryRepository`, `MessageWindowChatMemory`, `MessageChatMemoryAdvisor`, `VectorStoreChatMemoryAdvisor`, and deprecation notes.
- [Spring AI — Vector Databases](https://docs.spring.io/spring-ai/reference/api/vectordbs.html): `Document`, `VectorStore.add`, `similaritySearch`, `SearchRequest`, metadata filtering, and deletion.
- [Spring AI — Retrieval Augmented Generation](https://docs.spring.io/spring-ai/reference/api/retrieval-augmented-generation.html): `QuestionAnswerAdvisor`, `VectorStoreDocumentRetriever`, `RetrievalAugmentationAdvisor`, and RAG.
- [Spring AI — Advisors API](https://docs.spring.io/spring-ai/reference/api/advisors.html): role of memory advisors and prompt processing order.
- [Spring AI — Session Memory](https://docs.spring.io/spring-ai/reference/api/session.html): storing session events and building the active view.
- [Spring AI — Upgrade Notes](https://docs.spring.io/spring-ai/reference/upgrade-notes.html): explicit conversation ID requirements and migrating from Chat Memory to Session Memory.
