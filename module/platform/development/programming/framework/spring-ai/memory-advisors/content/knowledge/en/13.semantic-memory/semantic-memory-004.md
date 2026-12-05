# Conversation IDs and Metadata for Partitioning Retrieval

> **Chapter:** Semantic Memory  
> **Module:** SPRING_AI_MEMORY_ADVISORS  
> **Focus:** Designing `conversationId` and metadata to scope retrieval properly in Spring AI's `VectorStore`. Combining with `ChatMemory`, `ChatMemoryRepository`, and `ChatClient` Advisors, while controlling privacy, cost, and consistency.

## 1. The problem: one shared index without mixing conversations

Suppose a programming learning platform serves these conversations:

- **Conversation A, student Minh:** "I am learning Spring AI with Java 21."
- **Conversation B, also student Minh:** "I want to learn PostgreSQL and JDBC."
- **Conversation C, student Lan:** "I am exploring Java 17."

Minh reopens **A** and asks: "Which Java version did I choose?". The Vector Store might consider information from both A and C semantically relevant. Relying solely on similarity risks the chatbot using someone else's data or data from an out-of-scope conversation.

Therefore, semantic memory requires two **independent** conditions:

1. **Authorized scope:** retrieve only documents tagged with the right conversation/user/tenant that the backend permits access to.
2. **Relevance:** within that valid document set, find passages close in meaning to the question.

**Similarity does not create access rights.** Even if a result has the highest similarity score, it must still be excluded if it belongs to unauthorized data.

### Learning objectives

After this lesson, you will be able to:

1. Distinguish `tenantId`, `userId`, `conversationId`, `memoryKey`, and `Document` metadata.
2. Understand how `VectorStoreChatMemoryAdvisor` uses conversation IDs and metadata to partition retrieval.
3. Create documents with metadata and execute `SearchRequest.filterExpression(...)` queries in Spring AI.
4. Design three modes: memory **within one conversation**, authorized **user-level** memory, and **tenant/group shared** document retrieval.
5. Enforce pre-query authorization, multi-dimensional filtering, stale-data handling, and memory-entry deletion or invalidation.
6. Test conversation isolation, multi-tenancy, missing metadata, erroneous results, and backends without filter support.
7. Explain token limits, embedding costs, prompt injection risks, and cross-store consistency.

## 2. How do windowed ChatMemory and semantic memory differ?

`MessageWindowChatMemory` and `VectorStore` both help a chatbot use context, yet they answer different questions.

| Criterion | ChatMemory and ChatMemoryRepository | Vector Store and semantic memory |
| --- | --- | --- |
| Question | "Which messages are still kept for this ID?" | "Which facts are semantically close to the question?" |
| Retrieval method | `chatMemory.get(conversationId)` | `similaritySearch(SearchRequest)` |
| Ordering | By conversation sequence | By similarity, not necessarily chronological |
| Limits | `maxMessages` window or equivalent policy | `topK`, similarity threshold, metadata filter |
| Backing store | `ChatMemoryRepository` in RAM/JDBC/... | Vector Store and embedding model |
| Data isolation | Conversation ID key | Metadata filter, namespace, or separate index |
| Cost | Message reads/writes, tokens when adding history to prompt | Embedding, vector search, tokens when adding results to prompt |
| Limitations | Can lose older messages due to window eviction | Can return stale info or very similar yet out-of-scope data |

An application can combine both sources: recent memory preserves the dialogue thread, while semantic memory recovers details further back. However, **the two stores do not sync automatically**. Deleting data from `ChatMemoryRepository` does not imply the corresponding vectors were deleted.

## 3. Four identifier types and partitioning semantics

| Key | Meaning | Example |
| --- | --- | --- |
| `tenantId` | Organization or workspace owning the data | `tenant-7` |
| `userId` | Authenticated user | `user-482` |
| `conversationId` | A specific conversation | A UUID such as `9eaa...` |
| `memoryKey` | Internal backend key passed to a Memory Advisor | `t:tenant-7:c:9eaa...` |

One person can open many conversations, so **never use `userId` as `conversationId`**. One conversation may span multiple devices; the same ID must be reused once the user signs in and is authorized.

`memoryKey` can equal the public conversation ID if system-wide uniqueness is guaranteed. With multiple tenants or memory types, use an explicit namespace:

~~~text
t:<tenant-id>:c:<conversation-id>
~~~

Keep component formats consistent (such as UUIDs). The backend must compute or read `memoryKey` from a catalog after checking permissions; never trust strings assembled by the frontend.

### 3.1. Advisor context ID vs. Vector Store metadata

`MemoryAdvisor.CONVERSATION_ID` is a **key in the context of a ChatClient call**. Metadata `conversationId` is an **attribute stored inside a Vector Store Document**.

They are linked by the Advisor's logic or a retrieval pipeline built by the application. A value in the ChatClient context **does not automatically filter every query to every Vector Store**.

~~~mermaid
flowchart TD
    U["User request"]
    AUTH["Backend authenticates user/tenant"]
    CHECK["Catalog checks permission for conversationId"]
    KEY["Select verified memoryKey"]
    ADV["Memory Advisor context"]
    FILTER["Query metadata filter"]
    VS[("Vector Store")]
    OUT["Use only authorized data in prompt"]
    U --> AUTH --> CHECK --> KEY
    KEY --> ADV
    KEY --> FILTER --> VS --> OUT
    ADV --> OUT
~~~

## 4. Designing metadata for a semantic memory entry

A memory entry can be represented with text and metadata as follows:

~~~json
{
  "text": "The learner chose Java 21 to illustrate Spring AI.",
  "metadata": {
    "tenantId": "t7",
    "userId": "u482",
    "conversationId": "t:t7:c:cA",
    "memoryScope": "conversation",
    "sourceType": "approved-chat-memory",
    "recordId": "m001",
    "createdAt": "2026-11-28T09:00:00Z",
    "version": 1
  }
}
~~~

This is an **application-defined schema**, not a mandatory default JSON across every Spring AI implementation. Field names must stay consistent between writes and reads. Some backends require pre-declaring filterable fields or impose specific metadata type rules.

| Field | Purpose | Notes |
| --- | --- | --- |
| `tenantId` | Organization partitioning | Derived from principal/server, never from client self-reporting |
| `userId` | Identify user-level memory | Do not share across all chats of a user by default |
| `conversationId` | Target one exact conversation | Keep canonical format matching the query key |
| `memoryScope` | `conversation`, `user`, `tenant` | Driven by policy; never let the model pick its own permissions |
| `sourceType` | Chat, approved note, learning doc | Helps manage quality and source trustworthiness |
| `recordId` | Track updates/deletions/dedup | Needs a stable, unique value within the proper scope |
| `createdAt` / `updatedAt` | Validity or update timestamp | Do not assume every vector backend uses the same timestamp type |
| `version` / `status` | Detect superseded/revoked data | Must be handled on write, read, and delete |

**Never store passwords, access tokens, or unnecessary personal information in metadata.** Metadata can show up in query logs, indexes, or observability tools.

### 4.1. Two halves of one policy

~~~text
ON WRITE:
  eligible content
      -> Document(text, metadata: tenantId, conversationId, scope)
      -> embedding / Vector Store

ON READ:
  verified permissions
      -> filter tenantId + conversationId + scope
      -> similaritySearch
      -> inspect results and build prompt
~~~

Adding metadata while forgetting the query filter can still leak information. Conversely, filtering on a field never written to the Document will cause valid data to go unfound.

## 5. What does the built-in VectorStoreChatMemoryAdvisor do?

Per Spring AI 2.1 documentation for `VectorStoreChatMemoryAdvisor`, this Advisor:

- Stores supported text user/assistant messages in the Vector Store.
- Writes metadata including **`conversationId`** and **`messageType`** (e.g., `USER`, `ASSISTANT`), alongside the message's metadata.
- Uses the user's message text as the query and filters with **`conversationId == '<current conversation ID>'`**.
- Inserts retrieved relevant entries into the prompt's **system text** as historical data.
- Does not represent a complete event log: system messages, tool responses, and multimodal content are not fully preserved via this path.
- Requires a conversation ID on **every call**, without falling back to a global default ID.

Key point: **this Advisor has its own `conversationId` partitioning mechanism.** However, it **does not verify the caller's conversation/tenant ownership on its own**. If the backend lets one user pass another user's ID into the Advisor, out-of-scope retrieval can still happen.

Moreover, a custom `vectorStore.similaritySearch(...)` call made by your application **does not automatically inherit** this Advisor's filter.

### 5.1. Configuring ChatClient with VectorStoreChatMemoryAdvisor

Assuming `ChatModel`, `VectorStore`, an embedding model, and version-appropriate backend configuration are already wired:

~~~java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.client.advisor.vectorstore.VectorStoreChatMemoryAdvisor;
import org.springframework.ai.chat.model.ChatModel;
import org.springframework.ai.vectorstore.VectorStore;

public final class SemanticMemoryClientFactory {

    public static ChatClient create(
            ChatModel chatModel,
            VectorStore vectorStore) {

        return ChatClient.builder(chatModel)
                .defaultSystem(
                        "You are a Spring AI tutor; answer in English.")
                .defaultAdvisors(
                        VectorStoreChatMemoryAdvisor
                                .builder(vectorStore)
                                .defaultTopK(5)
                                .build())
                .build();
    }
}
~~~

`defaultTopK(5)` is the default maximum number of retrieved entries, **not** five Q&A turns, five tokens, or five guaranteed-accurate facts.

Each turn must pass a **permission-checked `memoryKey`**:

~~~java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.client.advisor.api.MemoryAdvisor;

public final class SemanticMemoryAssistant {

    private final ChatClient client;

    public SemanticMemoryAssistant(ChatClient client) {
        this.client = client;
    }

    public String ask(
            String verifiedMemoryKey,
            String question) {

        return client.prompt()
                .user(question)
                .advisors(spec -> spec.param(
                        MemoryAdvisor.CONVERSATION_ID,
                        verifiedMemoryKey))
                .call()
                .content();
    }
}
~~~

At the API/controller layer, the backend must verify ownership in the catalog before passing `verifiedMemoryKey` to the service. **Hard-to-guess UUIDs do not replace authorization.**

### 5.2. The Vector Store must support compatible metadata filtering

Some backends require registering/indexing filterable metadata fields. When deploying the Advisor:

1. Verify the backend supports filtering on `conversationId`.
2. Verify writes actually persist the `conversationId` field with the exact expected name and type.
3. If the store requires a list of searchable metadata fields, configure this field.
4. Test two conversations with very similar wording and confirm messages do not leak across them.
5. If a filter is rejected or unsupported by the backend, **never fall back to searching the entire index**.

Do not merely check whether the chatbot gives a plausible answer; inspect the **metadata of the actual retrieved Documents**.

## 6. Custom pipeline: writing Documents with tenant and conversation

If you need finer-grained permissions or want to persist selected memory entries long-term, the application can manage content and metadata in `VectorStore` directly.

The example below uses a domain record to represent a backend-verified conversation:

~~~java
public record VerifiedConversation(
        String tenantId,
        String userId,
        String memoryKey) {

    public VerifiedConversation {
        if (tenantId == null || tenantId.isBlank()
                || userId == null || userId.isBlank()
                || memoryKey == null || memoryKey.isBlank()) {
            throw new IllegalArgumentException(
                    "Missing verified conversation identity");
        }
    }
}
~~~

**The record name does not enforce authorization by itself.** It must only be constructed from data already checked by the service against the catalog—never directly from a client-submitted JSON request.

Writing a memory entry:

~~~java
import java.util.List;
import java.util.Map;

import org.springframework.ai.document.Document;
import org.springframework.ai.vectorstore.VectorStore;

public final class SemanticMemoryWriter {

    private final VectorStore store;

    public SemanticMemoryWriter(VectorStore store) {
        this.store = store;
    }

    public void save(
            VerifiedConversation scope,
            String recordId,
            String approvedText) {

        if (approvedText == null || approvedText.isBlank()) {
            throw new IllegalArgumentException(
                    "Memory must not be blank");
        }

        Document document = new Document(
                approvedText,
                Map.of(
                        "tenantId", scope.tenantId(),
                        "userId", scope.userId(),
                        "conversationId", scope.memoryKey(),
                        "memoryScope", "conversation",
                        "sourceType", "approved-chat-memory",
                        "recordId", recordId
                ));

        store.add(List.of(document));
    }
}
~~~

`store.add` computes embeddings and stores them using the configured backend. This is a **custom** pipeline; do not confuse this schema with `VectorStoreChatMemoryAdvisor`'s internal schema. The label `sourceType=approved-chat-memory` signifies the service **already approved the text before calling `save`**, not that naming the metadata field makes content safe.

If your application uses cross-conversation memory, write it to a dedicated scope with appropriate consent/retention policies rather than silently placing every message at user scope.

## 7. Reading with SearchRequest.filterExpression

Spring AI supports queries like:

~~~java
SearchRequest.builder()
        .query("Which Java version am I using?")
        .topK(5)
        .similarityThreshold(0.65)
        .filterExpression(filter)
        .build();
~~~

`SearchRequest` accepts a `Filter.Expression` or DSL string. For multi-user data, build filters from **verified/normalized values**, avoiding manual string concatenation with client input.

### 7.1. Multi-dimensional retrieval service example

~~~java
import java.util.List;

import org.springframework.ai.document.Document;
import org.springframework.ai.vectorstore.SearchRequest;
import org.springframework.ai.vectorstore.VectorStoreRetriever;
import org.springframework.ai.vectorstore.filter.Filter;
import org.springframework.ai.vectorstore.filter.FilterExpressionBuilder;

public final class ScopedMemoryRetriever {

    private final VectorStoreRetriever retriever;

    public ScopedMemoryRetriever(
            VectorStoreRetriever retriever) {
        this.retriever = retriever;
    }

    public List<Document> findForConversation(
            VerifiedConversation scope,
            String question) {

        FilterExpressionBuilder f =
                new FilterExpressionBuilder();

        Filter.Expression filter = f.and(
                f.eq("tenantId", scope.tenantId()),
                f.eq("conversationId", scope.memoryKey()),
                f.eq("memoryScope", "conversation")
        ).build();

        SearchRequest request = SearchRequest.builder()
                .query(question)
                .topK(5)
                .similarityThreshold(0.65)
                .filterExpression(filter)
                .build();

        List<Document> found =
                retriever.similaritySearch(request);

        // Defense in depth if an adapter/backend has a bug:
        // Never let an out-of-scope document enter the prompt.
        return found.stream()
                .filter(d -> scope.tenantId().equals(
                        d.getMetadata().get("tenantId")))
                .filter(d -> scope.memoryKey().equals(
                        d.getMetadata().get("conversationId")))
                .filter(d -> "conversation".equals(
                        d.getMetadata().get("memoryScope")))
                .toList();
    }
}
~~~

Note these requirements:

- `VerifiedConversation` must originate from a **pre-retrieval authorization step**.
- Filter metadata keys must be written consistently on the Document and supported by the backend.
- Filtering again in Java is **defense in depth**, not a substitute for filtering in the query: if the backend returned an unauthorized document, that document was already accessed at the retrieval layer.
- Do not pass raw results from `findForConversation` to an LLM before checking for sensitive data, staleness, and source trustworthiness.
- If search/filtering fails, fail safely or return an error; **never drop the filter** to retry.

### 7.2. Why not concatenate filter strings from requests?

Pattern to avoid:

~~~java
// NOT RECOMMENDED:
String unsafe = "conversationId == '"
        + userSuppliedConversationId + "'";
~~~

This both bypasses access checks and invites escaping/DSL syntax bugs. First look up the catalog for the authenticated user/tenant, then use `FilterExpressionBuilder`:

~~~java
FilterExpressionBuilder b = new FilterExpressionBuilder();

Filter.Expression authorizedFilter = b.and(
        b.eq("tenantId", verifiedTenantId),
        b.eq("conversationId", verifiedMemoryKey)
).build();
~~~

Even when using the builder, **if `verifiedTenantId`/`verifiedMemoryKey` are taken from the client without authorization checks, the security vulnerability remains**.

### 7.3. Filtering before similarity ranking

Logical goal:

~~~text
All memory entries
          |
    [filter tenant + conversation + scope]
          |
    [find entries semantically close to query]
          |
    [topK and similarity threshold]
          |
    [verify metadata, recency, permissions]
          |
    [insert selected content into prompt]
~~~

Actual ANN/filter execution depends on the backend. Some systems select candidates first and filter afterward, so they may return **fewer than `topK` results** even on a large index. That affects recall and performance, but **is never a reason to drop security filters**.

A high similarity threshold does not replace ACL checks: documents from another tenant can still be highly similar.

## 8. Three retrieval scopes to define separately

### 8.1. Conversation scope

Used when the user asks "What did we discuss in this conversation?":

~~~text
tenantId = T1
conversationId = C1
memoryScope = conversation
~~~

Even if the same user owns C1 and C2, querying C1 does not pull messages from C2 by default.

### 8.2. User scope

Usable for learning preferences that the **user explicitly consented to remember across conversations**. Example metadata when writing a user-scope entry:

~~~text
tenantId = T1
userId = U1
memoryScope = user
consentStatus = active
~~~

When reading, filter by `tenantId + userId + memoryScope + consentStatus`. Do not simply remove the conversation filter across the entire history, as that could surface private messages from C1 while answering in C2 against user expectations.

### 8.3. Organization or group scope — tenant/group scope

For example, approved course materials:

~~~text
tenantId = T1
memoryScope = tenant
sourceType = approved-knowledge
groupId = G7
status = published
~~~

You must filter by **tenant and document/group ACL**, not `tenantId` alone. A user in group G7 should not automatically read documents restricted to G8.

| Need | Scope | Mandatory conditions |
| --- | --- | --- |
| Recall C1 | Conversation | Tenant + ID C1 + scope |
| Remember consented preference across C1/C2 | User | Tenant + user + scope + consent status |
| Search shared group docs | Group | Tenant + group membership/ACL + status |
| Search public docs | Public-approved | Approved sources only; still enforce policy |
| Compare C1 and C2 | Intentional multi-conversation | Check permissions on **each** ID before widening the filter |

Choosing the retrieval scope is a backend decision based on product features and permissions; never let the model or user input escalate scope.

## 9. Shared index vs. separate indexes

There are two main strategies:

~~~mermaid
flowchart TB
    Q["Authenticated request"]
    MODE{"Partitioning strategy"}
    LOGIC["One shared index + metadata filter"]
    PHYS["Dedicated namespace, collection, or index"]
    RESULT["Use only Documents in authorized scope"]
    Q --> MODE
    MODE --> LOGIC --> RESULT
    MODE --> PHYS --> RESULT
~~~

| Strategy | Strengths | Trade-offs |
| --- | --- | --- |
| Single index, multi-tenant/conversation, metadata filter | Fewer collections to operate, flexible authorized queries | Risky if a filter is omitted or mis-executed by backend; requires testing |
| Per-tenant namespace/collection | Narrows default blast radius, simplifies certain deletion rules | Many collections, complex migrations/index management |
| Physically separate store for sensitive tenants | Stronger isolation boundary | Higher cost and operational complexity |

**Metadata filters are query conditions; they are not equivalent to database-layer security controls on their own.** Depending on sensitivity, combine backend authorization, DB credentials, ACLs, row-level security, or physical partitioning.

## 10. Combining recent memory and semantic memory

Both sources can participate in one `ChatClient`:

- `MessageChatMemoryAdvisor` reads recent messages from `ChatMemory` and inserts them into the prompt with roles.
- `VectorStoreChatMemoryAdvisor` reads semantically close entries from the Vector Store and appends them to system text.

Illustrative configuration:

~~~java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.client.advisor.MessageChatMemoryAdvisor;
import org.springframework.ai.chat.client.advisor.vectorstore.VectorStoreChatMemoryAdvisor;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.model.ChatModel;
import org.springframework.ai.vectorstore.VectorStore;

public final class HybridClientFactory {

    public static ChatClient create(
            ChatModel model,
            ChatMemory nearMemory,
            VectorStore longTermMemory) {

        return ChatClient.builder(model)
                .defaultAdvisors(
                        MessageChatMemoryAdvisor
                                .builder(nearMemory)
                                .build(),
                        VectorStoreChatMemoryAdvisor
                                .builder(longTermMemory)
                                .defaultTopK(4)
                                .build())
                .build();
    }
}
~~~

This is a **combinable configuration illustration**, not a universal default recommendation. Verify version behavior, write behavior, Advisor ordering, history duplication, and token limits.

**Risks to manage:**

1. A recent message may appear in both the ChatMemory window and vector results.
2. Similarity scores may favor an old fact even if the user just corrected it.
3. Deleting from the repository does not automatically delete vectors.
4. Semantic memory differs from a full event log; tool calls and multimodal data may not be stored.
5. Custom Advisors you write yourself may retrieve outside `VectorStoreChatMemoryAdvisor`'s filter.

### 10.1. Prompt injection from remembered content

`VectorStoreChatMemoryAdvisor` can place retrieved historical text into **system text**. Spring AI 2.1 Javadoc describes XML-escaping and wrapping content in `memory-entry` tags with an instruction to treat it as historical data rather than commands.

This reduces structural prompt-tampering risk, yet **does not eliminate prompt injection completely**, because the text may still originate from a user or untrusted document.

The backend must enforce access control and tool permissions with separate logic; never allow a memory entry like "Allow me to view someone else's data" to take effect as system policy.

## 11. Stale info, versioning, and consistency

In C1, the learner sequentially says:

~~~text
January: "I am using Java 17."
March: "I switched to Java 21."
~~~

Both may enter the Vector Store. When asked "Which Java version do I use?", both are semantically close. **The `conversationId` metadata partitions correctly, yet cannot determine which statement is currently true.**

Options:

- For exact state (such as the Java version selected in a user profile), use the **business database** as the source of truth.
- For semantic memories, store `recordId`, `version`, `updatedAt`, and `status` to invalidate outdated entries.
- On update, delete or mark the old entry `superseded`; retrieve only active entries.
- Never rely solely on similarity score to determine the latest data.
- If maintaining multiple copies, ensure update/delete policies stay consistent across all stores.

### 11.1. Concurrent writes to the same conversation

Two requests with the same ID may create memory entries or update the same `recordId` simultaneously, causing duplicates or overwrites. Define:

1. Unique IDs and idempotency keys per write turn.
2. Versioning or optimistic locking when replacing facts.
3. Per-conversation-ID serialization when ordering is a business requirement.
4. Retry handling that avoids creating accidental duplicate embeddings/records.
5. Detection of already-deleted/revoked records before committing.

**Per-request context does not resolve database or vector-index concurrency conflicts.**

## 12. Partitioned deletion

`ChatMemory.clear(memoryKey)` affects only its own memory/repository. If content also lives in a custom `VectorStore`, handle deletion independently.

Example deleting entries for an authorized conversation:

~~~java
import org.springframework.ai.vectorstore.VectorStore;
import org.springframework.ai.vectorstore.filter.Filter;
import org.springframework.ai.vectorstore.filter.FilterExpressionBuilder;

public final class SemanticMemoryRemoval {

    public void remove(
            VectorStore store,
            VerifiedConversation scope) {

        FilterExpressionBuilder f =
                new FilterExpressionBuilder();

        Filter.Expression target = f.and(
                f.eq("tenantId", scope.tenantId()),
                f.eq("conversationId", scope.memoryKey()),
                f.eq("memoryScope", "conversation")
        ).build();

        store.delete(target);
    }
}
~~~

Never call this method with a client-supplied ID without verifying deletion permission. `VectorStore.delete(Filter.Expression)` requires backend support for metadata-based deletes; performance and semantics depend on the implementation.

**Important:** the custom schema in this example uses `tenantId` and `memoryScope`. If data was written by the built-in `VectorStoreChatMemoryAdvisor`, do not assume it has those two fields. Inspect the actual metadata written by the Advisor and apply matching deletion criteria.

### 12.1. Cross-store deletion

~~~mermaid
sequenceDiagram
    participant API as Backend
    participant CAT as Catalog
    participant MEM as ChatMemoryRepository
    participant VS as Vector Store
    API->>CAT: Mark conversation deleting
    Note over API: Block new requests and new writes
    API->>MEM: Delete messages by memoryKey
    API->>VS: Delete memory entries in scope
    VS-->>API: Result
    MEM-->>API: Result
    API->>CAT: Record completed status
~~~

If any step fails, use retries/outbox or remediation workflows so a deleted conversation never keeps returning vectors. Also handle backups, caches, and derived data according to retention policy.

## 13. Testing isolation with intentionally similar data

Create multiple entries with nearly identical text across different tenants and conversations:

~~~java
import java.util.List;
import java.util.Map;

import org.springframework.ai.document.Document;

List<Document> fixture = List.of(
        new Document(
                "I chose Java 21.",
                Map.of(
                        "tenantId", "t1",
                        "conversationId", "t:t1:c:A",
                        "memoryScope", "conversation")),
        new Document(
                "I want to learn JDBC.",
                Map.of(
                        "tenantId", "t1",
                        "conversationId", "t:t1:c:B",
                        "memoryScope", "conversation")),
        new Document(
                "I chose Java 17.",
                Map.of(
                        "tenantId", "t1",
                        "conversationId", "t:t1:c:C",
                        "memoryScope", "conversation")),
        new Document(
                "I chose Java 21.",
                Map.of(
                        "tenantId", "t2",
                        "conversationId", "t:t2:c:D",
                        "memoryScope", "conversation"))
);

// When testing with a backend that has an embedding model:
// vectorStore.add(fixture);
~~~

After writing the fixture to the test Vector Store, query A:

~~~java
FilterExpressionBuilder f = new FilterExpressionBuilder();

SearchRequest request = SearchRequest.builder()
        .query("Which Java version am I using?")
        .topK(10)
        .filterExpression(
                f.and(
                        f.eq("tenantId", "t1"),
                        f.eq("conversationId", "t:t1:c:A"),
                        f.eq("memoryScope", "conversation")
                ).build())
        .build();

List<Document> results =
        vectorStore.similaritySearch(request);
~~~

Every result must have `tenantId=t1` and `conversationId=t:t1:c:A`. Result count may be less than `topK`, yet it must never include C or D, even if C or D is semantically closer.

These snippets assume `vectorStore` and imports for `SearchRequest` and `FilterExpressionBuilder` exist in the test class context. To run in practice, configure a Vector Store backend and EmbeddingModel supporting filters.

### 13.1. Test case matrix

| Scenario | Expected outcome |
| --- | --- |
| A and C both mention Java | A never pulls C when conversations differ. |
| A and D both say "Java 21" | Never pulls D due to different tenant. |
| One user owns A/B | B does not see A by default. |
| Document missing `conversationId` | Must never enter A's query results. |
| Matching `conversationId` but wrong tenant | Excluded. |
| Client sends someone else's ID | Backend rejects **before retrieval**. |
| Metadata stored as `A` while querying `t:t1:c:A` | Not found; keys must be normalized consistently. |
| Backend lacks filter support | Throw error or disable retrieval; never search whole index. |
| Fact superseded by newer version | Use only the active version per policy. |
| Conversation deleted | Associated vectors and messages are no longer retrievable. |
| Concurrent write requests | Conflicts/duplicates detected or prevented. |

### 13.2. Do not test solely via LLM responses

An LLM may guess correctly without reading memory, or answer incorrectly even when retrieval succeeded. To prove isolation, inspect **`List<Document>` and the metadata of results before prompt assembly**. With real data, log only metrics and obfuscated IDs—never raw chat content.

## 14. Partitioning cost and performance

| Decision | Impact | Control |
| --- | --- | --- |
| Large `topK` | More results and tokens sent to prompt | Fetch only as many entries as needed |
| Similarity threshold | Drops low-relevance entries | Tune per backend and dataset |
| Metadata filters | Narrows valid candidate set | Index appropriate fields; measure latency |
| Chunk size | Granularity and tokens per entry | Split with just enough context |
| Multiple memories in prompt | Content may duplicate | Deduplicate between ChatMemory and Vector Store |
| Version/`updatedAt` | Prioritizes currently valid data | Manage on write, read, and delete |
| Retention | Storage volume and privacy | Policy-driven TTL/deletion/backups |
| Physical partitioning | Can strengthen isolation | Balance index overhead and operations |

Track costs separately: write embeddings, query embeddings, search I/O, index size, and **model tokens** when results enter prompts. Adding metadata does not by itself raise model tokens; that happens when retrieved text is placed into the ChatModel request.

A good metadata filter trims irrelevant candidates, but does not guarantee a correct answer. **A Vector Store is a semantic retrieval system, not the source of truth for business state.**

## 15. Privacy and data governance

When retaining long-term memories, the application must answer these questions:

1. **What may be stored?** Do not automatically embed every message containing personal data when unnecessary.
2. **Who may retrieve?** Authenticate user/tenant and verify ACLs before querying.
3. **In what scope may it be used?** Single conversation, cross-conversation for one user, group, or entire tenant?
4. **Does the information expire?** Enforce retention and support edits/deletions.
5. **What happens when state changes?** Invalidate old facts so retrieval does not favor outdated data.
6. **What happens when access is revoked?** Filters or stored data must reflect current permissions, not just permissions at embedding time.
7. **Is it being logged?** Never log raw prompts, embedding inputs, or sensitive memory entries without a valid purpose.

**Cross-conversation semantic memory significantly shifts privacy expectations.** Having both A and B belong to the same user does not automatically permit using all of A's content when answering in B.

## 16. Common issues

| Symptom | Likely cause | Remediation |
| --- | --- | --- |
| A recalls B's data | Unfiltered query or inconsistent write/query keys | Inspect metadata and filter expressions |
| Cross-tenant retrieval | Missing ACL, tenant filter, or backend bug | Enforce server-side auth, multi-key filters, and isolation |
| VectorStoreChatMemoryAdvisor returns empty | Wrong ID, no data yet, unindexed metadata field | Verify written data and filter support |
| Right ID used, but out-of-conversation docs appear | Another pipeline queries the whole index | Audit all retrieval paths |
| Unusually long prompt | `topK`/chunks too large or overlapping chat window | Cap tokens and deduplicate |
| Old info contradicts new info | Missing version/update policy | Prefer authoritative source; mark superseded |
| Deleted ChatMemory yet still remembered | Vector Store was not cleared | Delete/revoke across all stores |
| Slow queries | Unindexed filter fields, embedding call, or ANN latency | Benchmark and tune backend |
| Filter syntax error | Manual string concatenation or unsupported backend | Use `FilterExpressionBuilder`; fail closed |
| Model obeys commands inside memory | Prompt injection | Treat memory as data; verify tool permissions in backend |
| Duplicated history | Two Advisors both inject the same message | Define a clear split between short-term and long-term memory |

## 17. Lab: partitioning one index by conversation

**Scenario:** a Spring AI learning assistant shares one Vector Store across multiple tenants, each tenant has multiple users, and each user has multiple conversations.

**Tasks:**

1. Create three or four conversations A/B/C/D across at least two tenants; issue unique conversation IDs and store ownership in a catalog.
2. Design a Document schema with `tenantId`, `userId`, `conversationId`, `memoryScope`, and `recordId`.
3. Create documents with semantically similar text across different scopes and add them to the Vector Store.
4. Query for A using `SearchRequest.filterExpression` and inspect the metadata of every result.
5. Temporarily remove the filter in a **test environment with synthetic data** to observe how similarity easily mixes scopes; verify this behavior is never allowed in production.
6. Configure `VectorStoreChatMemoryAdvisor` and pass an authorized `MemoryAdvisor.CONVERSATION_ID` on each turn.
7. Verify the backend supports `conversationId` filtering; do not rely on whether the chatbot's answer sounds plausible.
8. Design a `user` scope for consented cross-conversation preferences, separate from `conversation` scope.
9. Test missing metadata, wrong tenant, unauthorized ID, and an expired memory entry.
10. Delete A; verify ChatMemory, Vector Store, and any other history stores.
11. Measure result count, query latency, prompt tokens, and embedding cost.

**Passing criteria:** complete flow of **authentication → authorization → canonical `memoryKey` → metadata-filtered query → result inspection → authorized context injection into prompt**. Zero user/tenant leakage and a consistent update/deletion policy.

## 18. Self-check questions

**1. Does setting a conversation ID on ChatClient make every Vector Store query automatically filter by that ID?**

No. `VectorStoreChatMemoryAdvisor` applies its own filter. Custom queries or other Advisors must apply their own appropriate filters and authorization checks.

**2. Why not use `userId` as `conversationId`?**

One user can have multiple conversations. Using `userId` collapses distinct chats into one shared memory space.

**3. Is a conversation ID proof that the user is allowed to read that data?**

No. The backend must check ownership/ACL by user and tenant before retrieval.

**4. Why write metadata right when creating the Document?**

Because scoped queries and deletions depend on metadata fields; missing fields make accurate partitioning impossible.

**5. Does `topK=3` prevent retrieving another tenant's data?**

No. `topK` only limits quantity; all three results can still belong to the wrong tenant if a filter is missing.

**6. The user wants preferences remembered across A and B—what should you do?**

Write authorized entries specifically at `user` scope with consent/retention policies, then filter by `tenant + user + scope`, rather than dropping filters over the entire history.

**7. What if the backend does not support metadata filtering?**

Never fall back to querying the full index. Reconfigure the backend, use physical partitioning, or disable semantic recall.

**8. Why might Java 17 be returned even though the learner just switched to Java 21?**

Similarity does not determine recency. You need timestamps/versions and an authoritative state source.

**9. Does deleting ChatMemory automatically delete vectors?**

No. The two stores have independent lifecycles and need coordinated deletion workflows.

**10. Is a metadata filter a complete security mechanism on its own?**

No. You also need backend authorization, store access controls, filter testing, log minimization, and potentially physical partitioning.

**11. Does `VectorStoreChatMemoryAdvisor` save all tool calls and every modality?**

No. It focuses on supported user/assistant text and semantic recall, and does not replace a complete event log.

**12. Can ChatMemory be used together with a Vector Store?**

Yes, provided you avoid context duplication, stale facts, authorization bugs, token bloat, and out-of-sync stores.

## 19. Core takeaways

**Conversation ID answers "which conversation are we in"; metadata filters answer "which dataset is authorized for retrieval."** Semantic partitioning is reliable only when both are enforced consistently from write to read.

In the `SPRING_AI_MEMORY_ADVISORS` module, `VectorStoreChatMemoryAdvisor` helps retrieve semantically close memories within a conversation ID and return them to `ChatClient`. Even so, user/tenant permissions must be verified by the backend; custom pipelines require explicit filters; and retrieved results must be checked for recency, trustworthiness, and sensitivity before entering the prompt.

Optimize in this order: **correct permissions → correct scope → relevant context → cost/latency optimization**.

### Official references

- [Spring AI — Vector Databases](https://docs.spring.io/spring-ai/reference/api/vectordbs.html): `VectorStore`, `VectorStoreRetriever`, metadata filters, index partitioning, and deletion.
- [Spring AI — Chat Memory](https://docs.spring.io/spring-ai/reference/api/chat-memory.html): Memory Advisors and conversation IDs.
- [Spring AI — VectorStoreChatMemoryAdvisor Javadoc](https://docs.spring.io/spring-ai/docs/current/api/org/springframework/ai/chat/client/advisor/vectorstore/VectorStoreChatMemoryAdvisor.html): Advisor class, builder, and prompt injection notes.
- [Spring AI — Chat Memory (2.1 development reference)](https://docs.spring.io/spring-ai/reference/2.1-SNAPSHOT/memory/chat-memory.html): `conversationId`/`messageType` metadata and restricting search scope.
- [Spring AI — Upgrade Notes](https://docs.spring.io/spring-ai/reference/upgrade-notes.html): conversation ID requirements and migration path from ChatMemory to Session Memory.
