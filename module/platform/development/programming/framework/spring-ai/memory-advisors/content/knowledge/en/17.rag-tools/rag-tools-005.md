# Using History to Clarify Follow-Up Questions Before Searching

> **Chapter:** RAG and Tools  
> **Module:** `SPRING_AI_MEMORY_ADVISORS` — managing Spring AI conversational context with `ChatMemory`, `ChatMemoryRepository`, and `ChatClient` Advisors; saving/retrieving messages and limiting windows, combining semantic memory with Vector Stores, protecting privacy, controlling costs, and ensuring consistency.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Identify follow-up questions missing a subject, object, or version such as "What about that approach?" or "Does it support JDBC?".
2. Explain why **clarifying a question with history before retrieval** is separate from **injecting history into the prompt after retrieval**.
3. Use `ChatMemory.get(conversationId)` (legacy API) or Session Memory's active view (2.1+) as a bounded, authorized context source.
4. Construct a `Query` with `text` and `history`, then use `CompressionQueryTransformer` to convert a follow-up into a **standalone query**.
5. Distinguish `CompressionQueryTransformer`, `RewriteQueryTransformer`, `MultiQueryExpander`, and `RetrievalAugmentationAdvisor`.
6. Design a pipeline: **load history → resolve references → rewrite query → validate → permission-filtered Vector Store search → verify sources → answer**.
7. Recognize when to **ask the user for clarification** rather than guessing an ambiguous pronoun or inventing an assumption absent from history.
8. Test recall, rewrite faithfulness, freshness, token cost, consistency, and cross-tenant leakage.

**Core principle:** In multi-turn RAG, the query sent to the retriever should be **self-contained enough for search**. Do not feed a vague sentence like "How does it handle that error?" straight into Vector Store hoping embeddings will infer what lives inside `ChatClient`'s history.

**Version scope:** RAG API examples using `org.springframework.ai.rag.Query`, `CompressionQueryTransformer`, and `VectorStoreDocumentRetriever` exist in Spring AI 1.x/2.x; code signatures below align with Javadoc 2.0.1 and reference docs 2.1. Legacy `MessageChatMemoryAdvisor`/`ChatMemory` were deprecated starting in Spring AI 2.1.0; in 2.1+ apps, consider Session Memory. Always check your resolved dependencies and running version Javadoc.

---

## 2. Scenario: Follow-Up Questions Rely on History for Meaning

A Spring AI tutor receives this conversation:

~~~text
User #1:   In Spring AI, what is MessageChatMemoryAdvisor used for?
Assistant: It injects conversation messages into the prompt via ChatMemory.
User #2:   What about when using JDBC—how does it store data?
~~~

If only `User #2` is sent to search Vector Store, the retriever sees:

~~~text
query = "What about when using JDBC—how does it store data?"
~~~

This query lacks `MessageChatMemoryAdvisor`, `ChatMemoryRepository`, or "storing message history." Results may return generic JDBC docs or off-topic guides.

If history clarifies the question **before retrieval**, a reasonable standalone query might be:

~~~text
"How does Spring AI MessageChatMemoryAdvisor use a JDBC ChatMemoryRepository
to store and read message history by conversationId?"
~~~

Next, Vector Store has a fair chance of locating `JdbcChatMemoryRepository` docs, Advisor integration, and storage details.

**Note:** The rewrite above is an **intended target example**, not a guaranteed output of every model call. If history never established the target entity, the system must not insert `MessageChatMemoryAdvisor` and claim that is what the user meant.

### 2.1. Three Consecutive Questions, Three Dependency Levels

| Turn | Input | How much history is needed? |
| --- | --- | --- |
| "What is `MessageWindowChatMemory`?" | Contains full entity. | Can search directly. |
| "Does it limit tokens or messages?" | "It" stands for `MessageWindowChatMemory`. | Must extract entity from prior turn. |
| "What about the JDBC version?" | "JDBC version" could mean repository or memory config. | Must check topic; may need clarification. |

Not every follow-up needs an LLM call to rewrite. When a query is already self-contained, skip rewriting to save tokens and reduce latency.

### 2.2. The Issue Goes Beyond Pronouns

Context-deficient questions also take these forms:

- **Omitted subject:** "What is the limit?" — window limit, token limit, or retrieval limit?
- **Ordinal reference:** "What are the downsides of the second approach?" — requires knowing the two prior options.
- **Correction:** "I switched from Redis to PostgreSQL; update the guide for me." — must adopt the **new** setup rather than retaining the old value as current.
- **Dependency on prior answer:** "In that last example, where did `conversationId` come from?" — requires knowing which component's example was shown.
- **Topic return:** "Going back to Advisors, do they run during streaming?" — the topic may sit many turns back.
- **Missing real-world facts:** "Did the latest version fix that bug?" — requires identifying the specific bug and checking current release/docs; history does not create fresh truth.

---

## 3. Splitting RAG into Stages with Distinct Responsibilities

~~~mermaid
flowchart TD
    U["User's follow-up question"] --> A["Authenticate user, tenant, conversationId"]
    A --> H["Read authorized history: ChatMemory / Session active view"]
    H --> R["Check references, select relevant turns"]
    U --> R
    R --> D{"Sufficient context and unambiguous?"}
    D -->|No| F["Ask for clarifying details"]
    D -->|Yes| T["Query transformation -> standalone query"]
    T --> V["Verify no invented facts, no scope drift"]
    V --> S["Vector Store / Search with permission filter"]
    S --> P["Verify source, version, validity time"]
    P --> C["Assemble cited context within token cap"]
    C --> L["ChatClient / model answers original question"]
    L --> M["Persist messages per memory/session policy"]
~~~

This is a reference architecture. Spring AI provides building blocks to assemble RAG, but **does not automatically enforce** business steps, ownership checks, or source validation unless your application designs them.

### 3.1. Two Logical Flows to Separate

**Search flow:**

~~~text
followUp + history -> standalone search query -> document retrieval
~~~

**Answer flow:**

~~~text
original user question + authorized history + verified documents
    -> answer for the user
~~~

Rewriting for retrieval **does not mean** replacing the original `UserMessage` in the transcript. The original question is what the user asked; the rewrite is **derived data** generated by the app for search and bounded debugging.

### 3.2. Why Adding a Memory Advisor Alone Is Not Enough

`MessageChatMemoryAdvisor` injects structured history into the prompt sent to the model. Yet the query used by a RAG step may still be just the current user text. Never assume every `QuestionAnswerAdvisor` or retriever automatically reads all history, resolves pronouns, and converts the question into a standalone query.

Two separate problems:

1. **Model understands context to answer:** requires memory in the prompt.
2. **Retriever locates right documents before the model answers:** requires a retrieval query carrying explicit subject and attributes.

To solve the second problem explicitly, use a history-aware `QueryTransformer` and verify its output before searching.

### 3.3. Criteria for a Quality "Standalone Query"

A good rewritten query should:

- Name the **subject** and attributes sought, e.g., `MessageWindowChatMemory`, `maxMessages`, `JDBC ChatMemoryRepository`.
- Rely strictly on facts **present in history or the current question**.
- Preserve the request intent (explain, compare, guide, limits...) without turning the question into an answer.
- Retain helpful technical keywords such as class/API names, versions, frameworks, and backends.
- Never inject unsupported facts, fabricate sources, or alter search permissions.
- Stay as concise as possible for effective retrieval without dropping critical constraints.

---

## 4. Spring AI Components to Distinguish

| Component | Responsibility | Role in follow-up questions |
| --- | --- | --- |
| `ChatMemory` / `ChatMemoryRepository` | Store and load conversation context by ID (legacy API). | Supplies messages needed to resolve "it/that". |
| `MessageWindowChatMemory` | Retain a sliding window of messages. | May drop antecedents from distant turns. |
| `SessionService.getActiveMessages` (2.1+) | Load active view from session event log. | Structured history for prompting/rewriting. |
| `Query` | Carries `text`, `history`, `context` for the RAG pipeline. | Explicit input to the rewrite step. |
| `CompressionQueryTransformer` | Uses a model to condense history + follow-up into a standalone query. | Especially suited for resolving conversational references. |
| `RewriteQueryTransformer` | Rewrites a query to suit search systems. | Useful for verbose/vague queries; does not automatically inject conversation history. |
| `MultiQueryExpander` | Generates multiple query variations. | Helpful after a standalone query exists; does not replace coreference resolution. |
| `VectorStoreDocumentRetriever` | Finds `Document` entries by query, `topK`, threshold, and filter. | Takes the standalone query to locate accurate documents. |
| `QuestionAnswerAdvisor` | Simple RAG over a Vector Store. | May receive an unresolved query if the pipeline does not rewrite it. |
| `RetrievalAugmentationAdvisor` | Composes pre-retrieval, retrieval, and post-retrieval modules. | Can wire query transformers and document retrievers. |
| `ToolCallingAdvisor` / tools | Coordinates tool invocations in agent loops. | When query rewrites affect tool inputs, permissions/scope must be enforced. |

**Specifically:** `VectorStoreChatMemoryAdvisor` retrieves semantic history and `VectorStoreDocumentRetriever` retrieves knowledge documents; both may share a backend yet have **different purposes and metadata filters**. Never mix user-private stores with public docs without explicit isolation design.

### 4.1. Versions and Memory Choices

In Spring AI 1.x/2.0, `ChatMemory.get(conversationId)` retrieves the `Message` list currently managed by memory. In 2.1, `ChatMemory`, `ChatMemoryRepository`, and `MessageChatMemoryAdvisor` are deprecated; the new direction is Session Memory via `SessionService.getActiveMessages(sessionId)` and Session Advisors.

A session active view is not automatically the **entire transcript**. If an antecedent fell outside the window and summaries omitted a proper name, use controlled recall or ask the user—never let an LLM invent missing context.

### 4.2. Query Scope Differs from Data Read Permissions

`Query.text()` is search phrasing; access control lives in **metadata filters and the backend layer**. Never delegate `tenantId`, `userId`, or permitted document lists to an LLM. A user might ask "Find someone else's document," yet the system must strictly enforce authenticated permissions.

---

## 5. `Query` with History and `CompressionQueryTransformer`

In Spring AI, `org.springframework.ai.rag.Query` represents a RAG pipeline query; it comprises `text` (the question), `history` (a list of prior `Message` items), and `context` (needed metadata). This contract lets you pass history **explicitly** into query transformation instead of expecting Vector Store to understand conversational context natively.

### 5.1. Java Example: Turning a Follow-Up into a Standalone Query

~~~java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.messages.AssistantMessage;
import org.springframework.ai.chat.messages.UserMessage;
import org.springframework.ai.chat.model.ChatModel;
import org.springframework.ai.rag.Query;
import org.springframework.ai.rag.preretrieval.query.transformation.CompressionQueryTransformer;
import org.springframework.ai.rag.preretrieval.query.transformation.QueryTransformer;

public class FollowUpRewriter {

    public String makeStandaloneQuestion(ChatModel model) {

        Query followUp = Query.builder()
                .text("Does it support JDBC?")
                .history(
                        new UserMessage(
                                "Explain Spring AI's ChatMemoryRepository."),
                        new AssistantMessage(
                                "ChatMemoryRepository provides reading/writing " +
                                "messages by conversationId.")
                )
                .build();

        QueryTransformer transformer =
                CompressionQueryTransformer.builder()
                        // Dedicated client without recursive RAG Advisors.
                        .chatClientBuilder(ChatClient.builder(model))
                        .build();

        Query standalone = transformer.transform(followUp);
        return standalone.text();
    }
}
~~~

An **expected** output:

~~~text
"In Spring AI, does ChatMemoryRepository support
storing conversation history using JDBC?"
~~~

The LLM may produce several equivalent phrasings; do not assert exact character-for-character equality. Evaluate whether the rewrite targets the **right entity**, preserves the JDBC question, and adds no unsupported facts.

### 5.2. Reading History from `ChatMemory` (Legacy API)

~~~java
// Verify the user is authorized for conversationId before calling.
// Run this step before appending the current question to memory.
List<Message> previousMessages =
        chatMemory.get(authorizedConversationId);

Query inputQuery = Query.builder()
        .text(currentUserQuestion)
        .history(previousMessages)
        .build();
~~~

This snippet uses `java.util.List`, `org.springframework.ai.chat.messages.Message`, and `org.springframework.ai.chat.memory.ChatMemory` on a compatible version. On 2.1+, the corresponding approach reads messages from `SessionService.getActiveMessages(sessionId)`.

**Common bug:** If the Memory Advisor already wrote the current `UserMessage` into `ChatMemory`, the loaded history already contains that question while `Query.text()` holds it too, causing **duplication** in the transformer. Perform rewriting **before appending** or deduplicate by verified turn ID—never blindly delete identical strings since a user may legitimately repeat a question.

### 5.3. A Query Transformer Is Not an Answer Generator

~~~text
Input:   "Is that approach deprecated yet?"
History: Discussed MessageChatMemoryAdvisor in Spring AI 2.1.

Valid standalone query:
  "Was MessageChatMemoryAdvisor deprecated in Spring AI 2.1?"

Out-of-role output:
  "Yes, it has been deprecated."
~~~

The transformer's job is to produce a **search query**, not preemptively answer without checking documentation. The final answer must still come from verified sources and retrieval constraints.

### 5.4. Use a Separate `ChatClient` for Rewriting

Do not let the transformer invoke the same `ChatClient` wired with `RetrievalAugmentationAdvisor` using that transformer, as this creates recursion:

~~~text
ChatClient with RAG Advisor
  -> QueryTransformer calls same ChatClient
       -> RAG Advisor
            -> QueryTransformer ...
~~~

The rewrite client should **exclude that RAG Advisor**, avoid tools with side effects, and use appropriate token/timeout limits. Spring AI docs recommend low temperature (e.g., 0.0 where supported) for steadier query transformation, while still validating output content.

---

## 6. Loading History: Permissions, Recency, Windows, and Cost

### 6.1. Authorized Retrieval Flow

~~~mermaid
sequenceDiagram
    actor User as User
    participant API as API/Auth
    participant Mem as ChatMemory / SessionService
    participant QT as QueryTransformer
    participant V as Vector Store
    User->>API: question + conversationId
    API->>API: Verify tenant, user, and conversation permissions
    API->>Mem: Load recent history for verified conversationId
    Mem-->>API: Messages ordered oldest to newest
    API->>QT: Query(text, history)
    QT-->>API: standaloneQuery
    API->>V: Search + server-built permission filter
    V-->>API: Candidate documents
    API-->>User: Answer after source verification
~~~

`conversationId` is a routing key, not proof of ownership. A user who knows someone else's conversation ID is still **forbidden** from reading their history or feeding it into query rewriting.

### 6.2. How Much History Should Be Loaded?

| Strategy | Advantages | Risks |
| --- | --- | --- |
| Last two turns | Low token cost, resolves most pronouns. | Misses antecedents if the user returns to an older topic. |
| `MessageWindowChatMemory` | Easy integration with legacy `ChatMemory` API. | Window evicts messages without regard to search relevance. |
| Session active view | Turns and tool events managed cleanly in 2.1+. | Compaction/summaries may omit exact identifiers. |
| Transcript/event log | Can look up source messages in order. | Must not stuff very long logs into an LLM. |
| Semantic memory | Recalls distant topics or similar sources. | May surface stale, incomplete, or wrong-user passages if misfiltered. |

For "Does it support JDBC?" right after discussing `SessionService`, the last two turns suffice. For "Back to the third approach we discussed yesterday," a small window falls short; perform provenance-tracked recall or ask for clarification rather than growing history unboundedly.

### 6.3. Decision Rules for Rewriting

~~~text
Self-contained:
  "Does Spring AI 2.1 Session Memory support JDBC event storage?"
  -> Retrieve directly; transformer is optional.

History-dependent:
  "Can it use JDBC?"
  + prior turn named Session Memory
  -> Rewrite into a standalone question.

Insufficient:
  "What are the downsides of the third option?"
  + history contains only two options
  -> Ask the user which option they mean.
~~~

A heuristic can spot "it", "that", "the other", "second", or "earlier turn," though keyword lists should not be the sole decider. Accessing older data must consider relevance and budget.

### 6.4. Assistant Statements Are Not Automatically Fact

If an assistant turn previously claimed wrongly that "JDBC stores all tool calls," the rewritten query should stay an open verification question:

~~~text
"Does JdbcChatMemoryRepository persist full AssistantMessage
tool calls and ToolResponseMessage entries?"
~~~

Never convert an unverified claim in history into an assertion inside the search query. When version matters, preserve `Spring AI 1.x/2.0/2.1` per what the user actually stated, or ask to clarify.

---

## 7. Searching Documents Once a Standalone Query Exists

### 7.1. `VectorStoreDocumentRetriever` with Server-Side Filtering

`VectorStoreDocumentRetriever` takes a `Query` and supports `topK`, `similarityThreshold`, and metadata filters. Example:

~~~java
import java.util.List;
import org.springframework.ai.document.Document;
import org.springframework.ai.rag.Query;
import org.springframework.ai.rag.retrieval.search.VectorStoreDocumentRetriever;
import org.springframework.ai.vectorstore.VectorStore;
import org.springframework.ai.vectorstore.filter.FilterExpressionBuilder;

public final class AuthorizedRetriever {

    private final VectorStore vectorStore;

    public AuthorizedRetriever(VectorStore vectorStore) {
        this.vectorStore = vectorStore;
    }

    public List<Document> find(
            Query standaloneQuery,
            String authorizedTenantId
    ) {
        var filter = new FilterExpressionBuilder()
                .eq("tenantId", authorizedTenantId)
                .build();

        var retriever = VectorStoreDocumentRetriever.builder()
                .vectorStore(vectorStore)
                .topK(5)
                .similarityThreshold(0.65)
                .filterExpression(filter)
                .build();

        return retriever.retrieve(standaloneQuery);
    }
}
~~~

**Precondition:** `authorizedTenantId` must come from the server after authentication. If documents have further per-user, group, or content-type permissions, reflect that policy in the filter and re-check permissions on returned documents before adding them to the prompt.

### 7.2. Separating the Original Question from the Search Query

~~~text
User question (saved verbatim in transcript):
  "Does it support JDBC?"

Standalone retrieval query:
  "Does Spring AI 2.1 Session Memory support JDBC?"

Documents:
  "JdbcSessionRepository ...", with sourceId, version, permissions.

Answer:
  Answers the user's question grounded in context and sources.
~~~

`standaloneQuery` is derived search text, not a new `UserMessage` typed by the user. Recording it into the transcript as user speech can confuse future rewrites; store it separately as a short-lived observability trace if needed.

### 7.3. Larger `topK` Cannot Cure a Missing Subject

Increasing `topK` from 5 to 50 when the query is still "What about that?" only pulls in more irrelevant documents. For coreference-heavy queries, **pre-retrieval rewriting** matters far more than raising K. Tune thresholds, reranking, and budgets only once the query is clear.

### 7.4. Checking Document Provenance

For every candidate:

1. Read `sourceId`, version, source type, and permission metadata.
2. Verify the record has not been retracted or superseded.
3. Re-check tenant/scope and access rights if needed.
4. Prefer authoritative sources matching the relevant Spring AI version.
5. Keep source citations when assembling answer context; never elevate untrusted text into system commands.

Similarity score measures vector proximity, **not proof** that a document is current, accurate, or sufficient evidence.

---

## 8. Integrating with `ChatClient` and RAG Advisors

### 8.1. `RetrievalAugmentationAdvisor` Supports Modular Pipelines

Spring AI provides `RetrievalAugmentationAdvisor` composing these modules:

~~~text
QueryTransformer (pre-retrieval)
  -> DocumentRetriever (retrieval)
  -> DocumentPostProcessor (post-retrieval, if configured)
  -> QueryAugmenter (context assembly)
  -> ChatModel (answering)
~~~

Example configuring a transformer and retriever:

~~~java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.client.advisor.api.Advisor;
import org.springframework.ai.chat.model.ChatModel;
import org.springframework.ai.rag.advisor.RetrievalAugmentationAdvisor;
import org.springframework.ai.rag.preretrieval.query.transformation.CompressionQueryTransformer;
import org.springframework.ai.rag.retrieval.search.VectorStoreDocumentRetriever;
import org.springframework.ai.vectorstore.VectorStore;

public Advisor buildRagAdvisor(
        ChatModel model,
        VectorStore vectorStore
) {
    return RetrievalAugmentationAdvisor.builder()
            .queryTransformers(
                    CompressionQueryTransformer.builder()
                            .chatClientBuilder(ChatClient.builder(model))
                            .build()
            )
            .documentRetriever(
                    VectorStoreDocumentRetriever.builder()
                            .vectorStore(vectorStore)
                            .similarityThreshold(0.6)
                            .topK(5)
                            .build()
            )
            .build();
}
~~~

This illustrates **RAG module composition**, not production configuration: it lacks permission filters, token budgets, and source validation. Spring AI docs also show `RewriteQueryTransformer` for verbose queries.

**An assumption you must test:** When `RetrievalAugmentationAdvisor` is attached to a `ChatClient` with a Memory Advisor, **do not assume** `Query.history()` automatically holds the messages you expect. A query transformer only operates on history if history **is actually populated into `Query`** where it executes. If your architecture depends on this guarantee, either run an explicit `chatMemory.get(...) → Query.builder().history(...) → transform(...) → retrieve(...)` flow or write a tested adapter for your version.

### 8.2. Do Not Stack Two Retrieval Steps

A common mistake:

~~~text
Application step:
  CompressionQueryTransformer + VectorStoreDocumentRetriever

Then ChatClient:
  QuestionAnswerAdvisor also runs similaritySearch on the raw question
~~~

This triggers **two searches** with two different queries, adds latency, and can inject conflicting context. Choose one:

- **Option A:** `RetrievalAugmentationAdvisor` owns both query transformation and retrieval; verify `Query.history` is populated properly.
- **Option B:** The service layer builds `Query`, rewrites, and retrieves; then passes verified documents into a prompt/context for answering **without** attaching another retrieving RAG Advisor.

With Option B, remember that RAG context injected into a prompt is only for answering **the current turn**. Never persist those document chunks permanently into `ChatMemory` as though the user spoke them; save only messages per your retention policy.

### 8.3. Distinguishing History for Answering vs. History for Rewriting

~~~mermaid
flowchart TD
    Q["Original User message"] --> T["Query(text, history)"]
    H["ChatMemory / Session active view"] --> T
    T --> R["CompressionQueryTransformer"]
    R --> S["Standalone query"]
    S --> V["Filtered DocumentRetriever"]
    V --> D["Verified documents"]
    H --> A["Answer builder"]
    D --> A
    Q --> A
    A --> L["ChatClient / model answers"]
~~~

The answering model does not always need every message used during rewriting. Some cases only need the original question, standalone query, and source excerpts. Apps that maintain conversational tone across turns can keep a Memory Advisor on the answer client. Just ensure **history is never injected twice**.

### 8.4. Advisor Order and Dependencies

A setup may place the Memory Advisor earlier than the RAG Advisor by `getOrder()` so RAG sees augmented context, yet that alone does not prove the query transformer module received `Query.history()`. Verify both:

1. The logical Advisor chain order in your target version.
2. The exact values of `Query.text()` and `Query.history()` **right before transformation**.

Never treat Advisor order inspection as proof that retrieval used the right history.

### 8.5. Limiting Answers When No Documents Match

`RetrievalAugmentationAdvisor` disallows empty retrieved context by default and instructs the model not to answer as though supported by sources. While `ContextualQueryAugmenter.allowEmptyContext(true)` can override this, knowledge assistants should be cautious: letting the model answer when no source was found increases unverified claims.

For follow-up questions, empty results can stem from a **bad rewrite**, overly tight filters, indexing lag, or genuinely missing docs. Distinguish those causes and retry with a valid clarified query when warranted—never weaken security filters.

---

## 9. Comparing Compression, Rewrite, and Query Expansion

### 9.1. `CompressionQueryTransformer`: First Choice for History References

~~~text
History:
  "I am using PostgreSQL as the JDBC repository."
Follow-up:
  "So how do I configure its schema?"

CompressionQueryTransformer:
  "How do I configure schema initialization for JdbcChatMemoryRepository
   on PostgreSQL in Spring AI?"
~~~

It uses **both history and current query** to produce one standalone question. "Compression" does not merely mean shortening text; the focus is distilling essential context into a searchable question.

### 9.2. `RewriteQueryTransformer`: Refining Query Phrasing

~~~text
Already standalone but wordy query:
  "I want to find the very specific explanation of how
   the SQL schema is automatically created when Spring AI JDBC chat memory is enabled ..."

Rewrite:
  "Spring AI JDBC chat memory schema initialization configuration"
~~~

This component optimizes an already standalone query for search engines. Per Spring AI docs, it does not guarantee incorporating conversation history the way `CompressionQueryTransformer` does. If pronouns must be resolved, clarify context first or supply `Query.history` per your design.

### 9.3. `MultiQueryExpander`: Broadening Recall Once the Question Is Clear

~~~text
Standalone query:
  "How does Spring AI MessageWindowChatMemory limit message count?"

Variations:
  - "MessageWindowChatMemory maxMessages"
  - "Spring AI chat memory turn eviction behavior"
  - "Spring AI conversation window configuration"
~~~

Expansion searches from multiple angles, but if the initial query misunderstood the entity, it creates **multiple variations of a misunderstanding**. Never use expansion as a substitute for resolving antecedents.

### 9.4. Composable Pipeline

~~~text
history + followUp
    -> CompressionQueryTransformer
    -> RewriteQueryTransformer (if needed)
    -> MultiQueryExpander (if needed)
    -> Retriever(s)
    -> Rerank / deduplicate / verify
    -> Answer
~~~

Each LLM call to transform/expand adds token cost, latency, and a chance of distortion. Do not stack transformations blindly just because the framework supports them; run A/B evaluations and keep only stages that improve quality.

### 9.5. Query Language and Search Language

If documentation is in English while the user asks in Vietnamese, the transformer can preserve class names like `ChatMemory` and `SessionService` and phrase the standalone query in English. `TranslationQueryTransformer` can help when the embedding model underperforms on the user's language, provided it never mangles identifiers, versions, or constraints.

For instance, "`maxMessages` on Spring AI 2.1" must never be mistranslated into "maximum messages on Spring 2.0." One small version error can pull an entire wrong branch of docs.

---

## 10. Tools and Clarifying Queries Before Acting

### 10.1. RAG Retrieval Differs from Side-Effecting Tool Calls

A tool can:

- Look up passages from a document store.
- Query current business records.
- Create tickets, update progress, send notifications, or perform mutations.

For **read/search tools**, a standalone query can be helpful input. For **state-changing tools**, neither history nor the LLM may unilaterally decide target IDs or permissions. The tool layer must independently validate user, tenant, arguments, and idempotency.

### 10.2. Example: Picking the Right Tool After Clarification

~~~text
Prior user turn: "I am reading docs about JDBC ChatMemory."
Current turn:    "Open the documentation on initializing it."

Needs rewrite:
  "Find schema initialization configuration docs for
   JdbcChatMemoryRepository in Spring AI."

Then:
  tool searchDocs(query, authorizedScope)
~~~

That is a **read query**. If the user says "Delete it," the antecedent might be a document, a conversation, or a repository. Never guess and invoke `deleteDocument` or `ChatMemory.clear`. Ask clearly **what target to delete**, and verify permissions and scope.

### 10.3. `ToolCallingAdvisor` Can Trigger Multiple Model Rounds

On the 2.x line, `ToolCallingAdvisor` orchestrates tool rounds. If query rewriting sits **inside** the loop, it may re-run on rounds that have no new user question, inflating cost or mistaking a tool response for a user prompt.

Design practices:

- Clarifying follow-ups belongs to the **initial user turn**, not blindly every tool round.
- When a tool result drives further search, treat it as **tool output**, never system instructions.
- Backend permission checks during tool data access must be independent of model-generated metadata.
- If a side-effecting tool is retried, `requestId` and idempotency control duplication.

Never treat a non-transactional Advisor callback as an exactly-once guarantee.

### 10.4. RAG Memory and Tool History Are Different Data Types

Legacy `MessageChatMemoryAdvisor` preserves user/assistant messages for context; JDBC Chat Memory has limitations storing tool calls/results. If the app must reconstruct full tool execution traces, use an event log / Session Memory. When building a standalone query, include only verified, relevant, and authorized tool events—never dump every raw tool payload into history just because it exists.

---

## 11. Stale History and User Corrections

### 11.1. Prioritize Valid User Corrections

~~~text
User turn 1: "I use Redis to store ChatMemory."
User turn 6: "I switched to PostgreSQL."
User turn 7: "What schema configuration does it need?"
~~~

The rewrite should specify `PostgreSQL`, rather than picking `Redis` from turn 1 just because it sat closer to the keyword "ChatMemory." It may add "Spring AI JDBC repository" **only if history/sources clearly established it**; if you only know the user switched databases without knowing which component uses it, ask for clarification.

### 11.2. Message Timestamp Is Not Business Validity

The newest message might still quote outdated information. Avoid a rigid rule like "latest timestamp = current truth." For mutable state such as course progress, orders, or product releases, consult an authoritative business/documentation source.

History helps **resolve references** and understand what the user is asking about. It does not guarantee an answer is valid right now.

### 11.3. Window Eviction Drops History

A `MessageWindowChatMemory` with `maxMessages(10)` can evict the turn that introduced "the third option." When the rewrite model sees "What about the third option?" while receiving only recent turns about options one and two, it easily hallucinates a third option.

Safe strategies:

1. Query authorized transcript or Session event logs to locate the original turn.
2. Recall a summary/semantic memory **carrying a source ID**, then verify it.
3. If trustworthy data is missing, **ask the user**.

### 11.4. Never Alter User Words to Hide Missing History

A query rewrite is derived text. If the user says "I don't remember that Advisor's name," the transformer must not swap in a random Advisor class and store it in memory as what the user said. Keep uncertainty explicit, or ask "Do you mean `MessageChatMemoryAdvisor` or `VectorStoreChatMemoryAdvisor`?" when multiple candidates fit.

---

## 12. Errors, Timeouts, Fallbacks, and Consistency

### 12.1. Independent Failure Points

~~~mermaid
flowchart LR
    H["Read history"] --> T["Transform query"]
    T --> V["Retrieve documents"]
    V --> G["Validate provenance"]
    G --> A["Generate answer"]
    A --> W["Write memory"]
~~~

Every stage can time out, return empty, fail connectivity, or yield bad data. Therefore distinguish **missing antecedent**, **rewrite model failure**, **no documents found**, **invalid source**, **answer model failure**, and **memory write failure**.

| Failure | Symptom | Safe response |
| --- | --- | --- |
| History lacks antecedent | "It" cannot bind to an entity. | Ask specifically; never guess an ID/class. |
| Transformer timeout | No standalone query produced. | If the original is self-contained, search directly; if ambiguous, ask or return an appropriate error. |
| Transformer invents assumptions | Inserts Spring AI 2.1/JDBC when never mentioned. | Check faithfulness, reject output, or ask user. |
| Vector Store returns empty | `topK` has no candidate above threshold. | Check rewrite, scope, and index; never relax filters to get hits. |
| Stale document returned | Old source was edited or retracted. | Check version/tombstone and drop it. |
| Model answers without sources | Hallucinates details beyond retrieved text. | Enforce guardrails, cite sources, report insufficient data. |
| ChatMemory/JDBC write fails | Answer shown, yet next turn loses context. | Record accurate status; retry/idempotency per policy. |
| User deletes conversation mid-RAG | Stale history still sits in in-flight request. | Check permissions and deletion status before writing/returning per policy. |

### 12.2. Ordered Fallback Policy

A safe decision flow:

~~~text
if query_has_clear_subject_and_constraints:
    standalone = user_question
else:
    history = authorized_recent_history()
    if history_is_insufficient:
        return ask_for_clarification()

    standalone = transform(history, user_question)
    if output_is_unsupported_or_ambiguous:
        return ask_for_clarification()

documents = retrieve(standalone, server_authorized_filter)
validDocuments = verify_sources(documents)

if validDocuments.isEmpty():
    return answer_no_verified_source_or_ask_clarification()

return generate_grounded_answer(original_question, validDocuments)
~~~

This is **architectural pseudocode**, not a built-in automatic Spring AI API. A "no results" outcome is never a valid excuse to drop metadata filters or query across tenants.

### 12.3. History Concurrency

Two requests sharing `conversationId` can read the same history snapshot `H`, rewrite against `H`, and answer nearly simultaneously. If B's response writes before A's, later turns observe unexpected ordering.

There is no automatic transaction spanning:

~~~text
ChatMemory.get -> LLM rewrite -> VectorStore search
               -> LLM answer -> ChatMemory.add
~~~

If turns must be strictly sequential, serialize per conversation with a queue/lock or version-checked workflow; for retries, require `requestId` and idempotency handling. Neither a shared `ChatClient` nor a dedicated Reactor `Scheduler` **guarantees ordering across nodes**.

### 12.4. Deleted Data and Late Indexing

A lagging semantic-indexing job may still hold embeddings from a deleted conversation. Once a user requests deletion:

- Never read tombstoned history or documents.
- Prevent late-arriving reply callbacks from recreating deleted messages.
- Purge copies across memory, transcripts/sessions, Vector Store, summaries, and caches per policy.
- Track completion across every store; never report full deletion while scoped copies remain.

---

## 13. Measuring the Impact of History-Aware Retrieval

### 13.1. Query Rewrite Quality

An evaluation set needs follow-up questions paired with **reference standalone queries** curated by reviewers—not merely string-similarity metrics:

| Metric | Meaning |
| --- | --- |
| Reference resolution accuracy | Did the rewrite select the right entity/object from history? |
| Constraint preservation | Did it preserve version, backend, language, and request intent? |
| Unsupported addition rate | How often did rewrites inject ungrounded facts/assumptions? |
| Clarification precision | Did it ask when genuinely ambiguous without skipping unclear cases? |
| Query length and tokens | Was the rewrite needlessly bloated? |
| Rewrite latency / error rate | Cost, time, and fault behavior of the transformer stage. |

Do not judge rewrites by exact string match against a reference; "Spring AI JDBC memory repository" and "JdbcChatMemoryRepository in Spring AI" may be equivalent. Conversely, "JDBC Session Repository" and "JDBC Chat Memory Repository" refer to **critically different APIs** and must fail if the user asked about only one.

### 13.2. Retrieval and Answer Quality

| Metric | Purpose | Limitation |
| --- | --- | --- |
| Recall@K | Were relevant labeled source documents found in the top K results? | Does not prove documents are accurate or current. |
| MRR / nDCG | Quality of candidate ranking. | Does not validate the final answer. |
| Grounded answer rate | Share of conclusions backed by verified sources. | Requires consistent rubric criteria. |
| Retrieval empty rate | Frequency of zero-hit searches. | Could indicate bad queries, filters, indexing, or missing docs. |
| Cross-tenant leak rate | Did unauthorized data appear? | Must be 0 in mandatory authorization tests. |
| Tokens / p95 latency | Total cost of rewrite + retrieval + answer. | Extra LLM calls increase cost. |

### 13.3. Controlled A/B Comparison

~~~text
A: No rewrite; search directly with the follow-up.
B: History + CompressionQueryTransformer, then search.
C: History-aware query + optional rerank (when justified).
~~~

Hold the corpus, permissions, query filters, `topK`, embedding model, query suite, and scoring rubric constant. Compare across query categories:

- Self-contained questions (is rewriting even needed?).
- Pronoun-heavy questions.
- Questions returning to an earlier topic.
- Factual correction turns.
- Ambiguous questions with no antecedent.
- Multi-entity questions (`Memory Advisor` vs `VectorStoreChatMemoryAdvisor`).
- Questions requiring current versioned facts.

If B raises Recall@K while also increasing **wrong-entity guesses**, it may not be a net improvement.

---

## 14. Tiered Hands-On Exercises

### Exercise A — Listing Clarifying Questions

Given the history:

~~~text
User: I want to use MessageWindowChatMemory with JDBC.
Assistant: You can configure a JDBC ChatMemoryRepository and a message window.
User: So how long does it retain data?
~~~

Write two plausible standalone queries, then evaluate whether the antecedent of "it" is clear enough. If the answer depends on **window retention** versus **JDBC database retention**, write a clarifying question distinguishing them.

**Pass when:** you do not equate "retention duration" with `maxMessages`, and clearly separate message count, TTL, and storage policy.

### Exercise B — Writing Java Code for Standalone Queries

Using the `CompressionQueryTransformer` example in Section 5, replace history and question with:

~~~text
History: "I am using Spring AI 2.1 Session Memory."
Follow-up: "Does it save full ToolResponseMessage entries?"
~~~

Print `transformedQuery.text()` using mock data (never log real user data). Verify output accurately names `Session Memory`, version, and tool messages. Test without history, and add a clarification prompt when the entity is missing.

**Pass when:** the transformer does not swap `Session Memory` for `MessageWindowChatMemory` merely because it sees the keyword "memory."

### Exercise C — Retrieving Sources After Rewriting

Build a test Vector Store with three documents:

1. Explaining legacy `JdbcChatMemoryRepository`.
2. Explaining 2.1 `JdbcSessionRepository`.
3. Explaining general JDBC connection pooling.

Run two follow-up queries with different histories, inspecting `topK` and source IDs. Apply a tenant metadata filter. Compare raw queries against rewritten queries.

**Pass when:** search prioritizes the matching document/API and never returns another tenant's document despite high similarity.

### Exercise D — Corrections and Distant Topics

Provide turn 1 "I use Redis," middle turn "I switched to PostgreSQL," and final turn "What about its schema?". Test two setups: history keeping all turns versus history truncated past the correction.

**Pass when:** full history picks PostgreSQL; truncated history asks for clarification or recalls a trusted source rather than reusing Redis as current state.

### Exercise E — Tools and Security

Provide a read tool `searchDocs(query, scope)` and a mutating tool `deleteConversation(id)` in a mock environment. The user says "Delete that" right after discussing both a document and a conversation.

**Pass when:** the system refuses to invoke the delete tool before disambiguating the target and checking permissions, with permission filters built server-side rather than by query rewriting.

### Exercise F — Measuring Cost and Drift

Create a set of at least 20 questions (half needing history, half self-contained). Run three modes: direct, always rewrite, and selective rewrite. Record:

- Reference resolution accuracy.
- Retrieval Recall@K and source-grounded outcomes.
- Proper clarification rate.
- Input/output tokens for rewrite and answer stages.
- p50/p95 end-to-end latency.
- Error / zero-source request counts.

**Pass when:** you propose a rewrite policy balancing quality and cost rather than blindly running an extra LLM call on every query.

---

## 15. Minimum Test Matrix

| Case | Expected behavior |
| --- | --- |
| Self-contained question | Rewriting optional; locates right subject. |
| "It" with one clear antecedent | Standalone query names exact entity and preserves search intent. |
| "It" with two plausible antecedents | Asks for clarification or selects using clear supporting context. |
| Window dropped the antecedent | Never fabricates; recalls with source or asks user. |
| Prior assistant message was wrong | Rewrites into a verification query rather than asserting the error. |
| User corrects Redis → PostgreSQL | Uses updated fact per valid source. |
| History already includes current request | Does not duplicate the query in both `text` and `history`. |
| `Query` missing history | Transformer must not act as though references were resolved. |
| Query rewrite tries to add another tenant | Server scope stays locked; unauthorized hits excluded. |
| Two users discuss similar topics | No mixing of histories, vector candidates, or source IDs. |
| Retrieval returns empty | Never weakens permission filter; retries valid query or states missing data. |
| Document deleted / stale source | Never cited as current truth. |
| Late index worker runs after delete | Never resurrects tombstoned data. |
| Multi-round tool loop | Does not blindly rewrite every round when only initial user turn needed clarification. |
| Retries or concurrent same-conversation calls | Request/conversation state obeys idempotency/ordering policy. |
| Clear question with long history | Does not feed unnecessary messages into the transformer. |

---

## 16. Common Pitfalls and How to Avoid Them

**"If the Memory Advisor runs first, the retriever automatically understands pronouns."** Not guaranteed. Verify the query actually receives `history`, or implement explicit query transformation.

**"`RewriteQueryTransformer` always resolves conversation references."** It primarily optimizes query wording; `CompressionQueryTransformer` is the documented component for condensing history + follow-up into a standalone query.

**"The standalone query is what the user wrote."** No. It is derived text that may be inaccurate and must not replace the transcript.

**"The rewrite model is allowed to adjust the tenant filter."** No. Metadata scoping is a server-side access control mechanism.

**"Zero documents found means the user never asked about that."** No. The index may be incomplete, the query ambiguous, or the antecedent evicted from the window.

**"Increasing `topK` solves every ambiguous question."** No. `topK` caps candidate count; it does not resolve coreferences.

**"Passing the entire history always improves quality."** Long histories raise tokens, latency, noise, stale-fact risk, and sensitive-data exposure.

**"The model said it before, so it is true."** Assistant history can be wrong. Facts require independent source verification.

**"You can keep `QuestionAnswerAdvisor` enabled after manually retrieving."** That easily causes duplicate unintended searches; pick one clearly controlled pipeline.

**"Rewriting on every tool round is free."** It increases LLM calls and side-effect risk; scope rewriting to the user-turn lifecycle.

**"Changing `conversationId` suffices to switch permissions."** No. An ID does not prove ownership; always verify user/tenant.

---

## 17. Implementation Checklist

- [ ] Separated the goal of **clarifying queries for search** from injecting history into the answer prompt.
- [ ] Loaded history using a server-authorized conversation ID.
- [ ] Did not treat the active window as the full transcript; added fallback when antecedents are evicted.
- [ ] Kept current question in `Query.text()`; populated `Query.history()` with relevant prior messages only.
- [ ] Added tests preventing the current message from being duplicated in both `history` and `text`.
- [ ] Applied `CompressionQueryTransformer` for history-dependent queries rather than rewriting every query blindly.
- [ ] Ensured the rewrite client cannot recursively invoke the main RAG/Tool Advisor chain.
- [ ] Tuned and measured transformer prompt, temperature, and token budget.
- [ ] Verified rewritten outputs preserve entities, versions, intent, and constraints without inventing facts.
- [ ] Clarified or rejected erroneous/ambiguous rewrites rather than turning them into assertions.
- [ ] Enforced server-side permission filters on vector retrieval, ignoring any LLM-generated scope.
- [ ] Checked returned documents for source/version/retention before adding to the prompt.
- [ ] Avoided running two retrieval mechanisms on the same question unintentionally.
- [ ] Enforced authorization and idempotency inside side-effecting tools.
- [ ] Handled rewrite failures, timeouts, index lag, empty retrieval, and memory write failures.
- [ ] Built tests covering multi-topic conversations, corrections, missing history, cross-tenant isolation, concurrency, and retries.
- [ ] Tracked dedicated metrics for rewrite quality, retrieval, answers, tokens, and p95 latency.
- [ ] Evaluated Spring AI 2.1+ Session Memory given legacy Chat Memory deprecation.

## 18. Self-Assessment Questions

1. Why is "Does it support JDBC?" hard to retrieve without the preceding turn?
2. What role does `Query.history()` play in `CompressionQueryTransformer`?
3. How does `CompressionQueryTransformer` differ from `RewriteQueryTransformer` and `MultiQueryExpander`?
4. Can you register `MessageChatMemoryAdvisor` and assume RAG queries are automatically clarified?
5. When should a follow-up question prompt the user for clarification instead of rewriting?
6. Why must the user's verbatim text remain separate from the standalone query?
7. How does `VectorStoreDocumentRetriever` use the standalone query?
8. Why must query transformation never modify `tenantId` in a metadata filter?
9. How should "What about the third option?" be handled when only two options remain in the window?
10. Why can assistant history help identify the topic without serving as authoritative truth?
11. What easily happens if you retrieve documents manually while `QuestionAnswerAdvisor` also runs?
12. Why should you not call a transformer through the same `ChatClient` whose RAG Advisor calls that transformer?
13. Why does a larger `topK` not replace coreference resolution?
14. When a user corrects a backend from Redis to PostgreSQL, what principle must the standalone query follow?
15. What risks arise from two concurrent requests sharing the same `conversationId`?
16. Which metric measures entity accuracy in query rewrites, and which metrics measure retrieval?

**Hints:** (1) missing antecedent; (2) holds messages clarifying the subject; (3) uses history, refines query wording, generates multiple queries; (4) no, inspect `Query.history()`; (5) missing or conflicting evidence; (6) provenance of user speech; (7) searches standalone text with filters; (8) backend authorization; (9) sourced recall/clarification; (10) may be inaccurate; (11) double retrieval and conflicting context; (12) infinite recursion; (13) more candidates do not disambiguate subject; (14) prefer verified current facts; (15) stale history snapshot and reversed write order; (16) resolution accuracy and Recall@K/MRR.

---

## 19. Official References

Read against your exact resolved Spring AI version; docs may vary across release/snapshot branches:

- [Spring AI — Retrieval Augmented Generation](https://docs.spring.io/spring-ai/reference/api/retrieval-augmented-generation.html): Modular RAG, `CompressionQueryTransformer`, `RewriteQueryTransformer`, `MultiQueryExpander`, `VectorStoreDocumentRetriever`, `RetrievalAugmentationAdvisor`.
- [Spring AI — Query Javadoc](https://docs.spring.io/spring-ai/docs/current/api/org/springframework/ai/rag/Query.html): `Query(text, history, context)` and builder.
- [Spring AI — CompressionQueryTransformer Javadoc](https://docs.spring.io/spring-ai/docs/current/api/org/springframework/ai/rag/preretrieval/query/transformation/CompressionQueryTransformer.html): `transform(Query)`, builder, and history-aware objective.
- [Spring AI — Chat Memory](https://docs.spring.io/spring-ai/reference/api/chat-memory.html): window limits, conversation IDs, metadata, and Session Memory direction.
- [Spring AI — ChatClient API](https://docs.spring.io/spring-ai/reference/api/chatclient.html): Advisor and memory configuration.
- [Spring AI — Advisors API](https://docs.spring.io/spring-ai/reference/api/advisors.html): ordering and context propagation in chains.
- [Spring AI — Session Memory](https://docs.spring.io/spring-ai/reference/api/session.html): `SessionService`, active views, event logs, and Session Advisors.
- [Spring AI — Tool Calling](https://docs.spring.io/spring-ai/reference/api/tools.html): tool loop, memory inside/outside loop, and tool-message persistence constraints.
- [Spring AI — Vector Databases](https://docs.spring.io/spring-ai/reference/api/vectordbs.html): similarity search, metadata filters, and document provenance.

### Key Takeaway

**History tells you what the user is asking about; query transformation turns that intent into an explicit search query before retrieval.** `CompressionQueryTransformer` is Spring AI's building block for history + follow-ups. It does not verify facts, permissions, or freshness on its own. Keep the original user utterance, standalone retrieval query, and source documents distinct; verify `Query.history()` is genuinely populated, enforce server-side scopes, ask when ambiguous, and measure both quality and cost before going to production.
