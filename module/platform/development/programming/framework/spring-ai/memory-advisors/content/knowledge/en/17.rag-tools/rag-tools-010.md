# Avoiding Repeated Persistence of RAG Context or Oversized Tool Results

## 1. Objectives and Practical Scenario

A Spring AI learning assistant uses **ChatClient**, a **Memory Advisor**, **Retrieval Augmented Generation (RAG)**, and **tool calling** to answer Java questions. The user asks: "When should I use ChatMemoryRepository?". The app finds six long document passages, invokes a tool to look up code examples, and sends all of those outputs to the model.

If every RAG passage and the full tool JSON are saved back into conversation history, the next turn carries those same passages **all over again**, and the Advisor retrieves them again on top. Within just a few turns, prompts grow huge, repetitive, expensive in tokens, and prone to holding stale or sensitive information. This is **memory/context pollution**.

This lesson belongs to the **RAG and Tools** chapter in the **SPRING_AI_MEMORY_ADVISORS** module. Its focus is **avoiding repeated persistence of RAG context or oversized tool results** when `ChatMemory`, `ChatMemoryRepository`, Advisors, and `VectorStore` work together in the pipeline.

After this lesson, you will be able to:

1. Distinguish conversation history, RAG source documents, transient RAG context, tool results, and final answers.
2. Explain why saving every retrieved document into `ChatMemory` rapidly bloats prompts.
3. Apply default `MessageChatMemoryAdvisor` settings so intermediate tool calls/responses are omitted when unnecessary.
4. Bound RAG outputs using `topK`, similarity thresholds, metadata filters, deduplication, and excerpt trimming.
5. Design tools returning structured outputs capped by record count/size, carrying truncation flags and references to source data.
6. Allocate token budgets across history, RAG, tool outputs, system prompts, and responses.
7. Verify accuracy, authorization, privacy, cost, and consistency when trimming content.

> **Version scope:** Traditional Chat Memory examples cover Spring AI 1.x and Spring AI **2.1.0**. Starting in 2.1.0, `ChatMemory`, `ChatMemoryRepository`, and `MessageChatMemoryAdvisor` are marked **deprecated** and scheduled for removal in 3.0.0; Spring AI recommends **Session Memory** for new projects. Concepts for limiting RAG and tool outputs apply across both architectures. Check specific RAG/`ToolCallingAdvisor` APIs against your project's exact version.

## 2. Five Data Types That Should Never Be Conflated

| Data | Example | Purpose | Should it be saved in `ChatMemory`? |
|---|---|---|---|
| **User question** | "Explain `@Transactional`" | History and intent of current turn | Usually yes |
| **Final assistant reply** | "`@Transactional` manages transaction boundaries..." | Maintain conversational continuity | Usually yes, per policy |
| **RAG source document** | Excerpt from Spring AI docs with `sourceId`/`version` | Knowledge base for repeated retrieval | **Do not copy in full** into memory on every query |
| **Transient RAG context** | Four passages found by one similarity search | Evidence for **one** model request | Keep only in bounded observability/traces; never put into history by default |
| **Raw tool output** | 200 KB JSON, long logs, 1,000-row list | Payload from one tool invocation | Never store verbatim blobs in memory or future prompts by default |

To keep **full transcripts/traces** for auditing, build a separate store with dedicated access control and retention. **`ChatMemory` focuses on building model context**, not holding every intermediate byte. In Session Memory, the event log may capture richer events, yet **the view fed into prompts still needs trimming and selection**.

### 2.1. Why Context Duplication Is Dangerous

Suppose each RAG turn returns 4 passages of 1,500 tokens each. If the app appends all 6,000 tokens to the user message and persists that concatenated message into memory, after three turns on the same topic, history holds multiple copies of similar documents. Turn four retrieves 6,000 new tokens, driving input growth rapidly.

Consequences:

- **Cost** and latency scale with token volume.
- **Context window** fills with repeated info instead of the current question.
- **Contradictions** arise when multiple document revisions coexist.
- **Privacy** suffers if another user/tenant's passage gets baked permanently into the conversation.
- **Answer quality** degrades as the model sorts through multiple long, similar, and potentially stale passages.

The issue is not merely database size. Even with durable storage, every prompt still faces a finite token budget.

## 3. Design Diagram: Store Sources in One Place, Inject into Prompts on Demand

~~~mermaid
flowchart TD
    U["Authorized UserMessage"] --> CC["ChatClient + Advisor chain"]
    CC --> M["Memory Advisor"]
    M <--> CM["ChatMemory or Session Memory<br/>conversation history"]
    CC --> R["RAG Advisor"]
    R --> VS[("Vector Store<br/>source docs with ID/version")]
    VS --> R
    R --> E["Selected context<br/>up to K unique excerpts"]
    CC --> T["ToolCallingAdvisor"]
    T --> TOOL["Application tools"]
    TOOL --> RAW[("Raw data / logs / object storage<br/>separate ACL + TTL")]
    TOOL --> SMALL["Compact result<br/>metadata + source ref"]
    E --> MODEL["Chat Model"]
    SMALL --> MODEL
    M --> MODEL
    MODEL --> FINAL["Final AssistantMessage"]
    FINAL --> CM
    FINAL --> U
~~~

This diagram models **responsibilities**, not the exact execution sequence of every Advisor. In Spring AI, ordering follows `getOrder()`, and the tool loop runs inner rounds. Inspect your actual pipeline to confirm **which `Message` objects get persisted**.

**Practical rule:** RAG documents are indexed once per version and retrieved when needed; large tool outputs remain in controlled storage if required; conversation history holds only user intent, meaningful decisions, and appropriate final replies.

## 4. Choosing the Right Role for Memory Advisor and RAG Advisor

`MessageChatMemoryAdvisor` and RAG Advisors answer two distinct questions:

- **Memory Advisor:** what was said in earlier turns of this conversation?
- **RAG Advisor:** which knowledge sources relate to the current question?

Meanwhile, `VectorStoreChatMemoryAdvisor` serves **semantic conversation memory**: retrieving similar past messages stored in a Vector Store. That differs from `QuestionAnswerAdvisor` retrieving **RAG knowledge documents**. Both can run on the same vector platform, yet they require **separate partitions/collections, metadata, and retrieval policies**.

### 4.1. Three Common Mistakes

**Mistake 1 — Persisting RAG documents as user history:**

~~~java
// Avoid: building a UserMessage stuffed with full retrieved context
// and saving it to memory every turn.
String bloatedUserText = question + "\n" + allRetrievedDocuments;
chatMemory.add(conversationId,
    List.of(new UserMessage(bloatedUserText)));
~~~

Result: document prose replays out of memory on every future turn and may be retrieved repeatedly. When using a Memory Advisor, calling `add` manually like this also risks double-saving the user question.

**Mistake 2 — Running two persistence mechanisms on the same history:** manually calling `chatMemory.add(...)` for user/assistant turns **while** `MessageChatMemoryAdvisor` also saves those same messages. Assign one clear owner for memory writes.

**Mistake 3 — Using one Vector Store/collection for every source without separation:** mixing product docs, chat message embeddings, and tool logs in one index lets searches pull wrong-purpose or wrong-tenant data into prompts. Classify `kind`, `sourceId`, and `tenantId` cleanly and enforce controlled filters—split collections when needed.

### 4.2. RAG Data Should Live for One Model Turn Only

When `QuestionAnswerAdvisor` retrieves documents, injecting context into the **user prompt** for the model is a transient transformation. **Never assume the post-augmentation prompt content is the canonical `UserMessage` to store long-term.**

Note: a `MessageChatMemoryAdvisor` can see the request **before or after** another Advisor depending on chain order. You cannot promise "RAG context will never be saved" merely because two Advisors are registered. Inspect `chatMemory.get(id)` or the session view—especially after customizing `order` or writing custom Advisors.

## 5. Spring AI 2.1: Memory Advisor Placement Relative to the Tool Loop

This is a structural way to **prevent saving duplicate or oversized tool outputs by design**. In Spring AI 2.1, `ToolCallingAdvisor` is auto-registered on `ChatClient` for tools with default order `HIGHEST_PRECEDENCE + 300`. `MessageChatMemoryAdvisor` defaults to `HIGHEST_PRECEDENCE + 200`: **outside the tool loop**.

Under default settings:

1. The Memory Advisor loads history once at turn start.
2. `ToolCallingAdvisor` may run multiple model → tool → model rounds.
3. The Memory Advisor sees only the **initial user message and final assistant message** after the loop.
4. Intermediate `ToolResponseMessage` and tool-call assistant messages **are not written** to `ChatMemoryRepository` by that Memory Advisor.

This avoids persisting huge tool payloads across future turns and works cleanly with repositories that do not support tool message types.

~~~java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.client.advisor.MessageChatMemoryAdvisor;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.model.ChatModel;

// chatMemory is preconfigured by the application.
ChatClient client = ChatClient.builder(chatModel)
    .defaultAdvisors(
        MessageChatMemoryAdvisor.builder(chatMemory).build()
    )
    .build();
~~~

You **do not need** to adjust `order` just to skip saving tool responses under the default setup. However, within the current turn itself, tool outputs **are still sent back to the model** for reasoning—so bound size at the tool layer too; "not persisted long-term" does not mean "free of tokens on the current request."

### 5.1. When You Must Place the Memory Advisor *Inside the Loop*

Some workflows require the model in future rounds or turns to see exact prior tool calls and responses. You can place the Memory Advisor **inside the tool loop** with a higher order than `ToolCallingAdvisor`. However:

- Large tool responses become part of history if the repository saves them.
- Memory windows must account for tool messages and preserve turn boundaries.
- Not every repository serializes tool messages; per Spring AI 2.1 docs, `InMemoryChatMemoryRepository`, `RedisChatMemoryRepository`, and `Neo4jChatMemoryRepository` support full message sets, whereas traditional `JdbcChatMemoryRepository` does not.
- `ToolCallingAdvisor` maintains internal history; placing memory inside the loop requires avoiding **two managers owning** intermediate history at once.

~~~java
import org.springframework.ai.chat.client.advisor.MessageChatMemoryAdvisor;
import org.springframework.ai.chat.client.advisor.api.BaseAdvisor;

// Example only when full tool transcripts are genuinely needed
// and the repository is verified to support those message types.
var advisor = MessageChatMemoryAdvisor.builder(chatMemory)
    .order(BaseAdvisor.HIGHEST_PRECEDENCE + 400)
    .build();
~~~

With auto-registered `ToolCallingAdvisor`, Spring AI 2.x detects the inner-loop memory advisor and disables its internal conversation history automatically. If you **manually construct `ToolCallingAdvisor`**, call `disableInternalConversationHistory()` per your API version. **Do not treat this configuration as a default token optimization**, as it typically persists more intermediate data.

### 5.2. Session Memory

In Spring AI 2.1+, Session Memory retains a richer **event log** and builds a **context view** for prompts from that log. You can keep events for replay/auditing while selecting only essential turns, summaries, or slices for the model. Thus **avoiding duplicate storage** and **avoiding bloated prompts** remain two separate requirements; adopting Session Memory does not automatically shrink oversized JSON returned by a tool.

## 6. Configuring Memory + `QuestionAnswerAdvisor` for Controlled RAG

With the traditional chat memory API line, a Spring AI example pairing a conversation window with vector retrieval:

~~~java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.client.advisor.MessageChatMemoryAdvisor;
import org.springframework.ai.chat.client.advisor.vectorstore.QuestionAnswerAdvisor;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.memory.MessageWindowChatMemory;
import org.springframework.ai.chat.model.ChatModel;
import org.springframework.ai.vectorstore.SearchRequest;
import org.springframework.ai.vectorstore.VectorStore;

// chatModel and vectorStore are provided by the application.
ChatMemory memory = MessageWindowChatMemory.builder()
    .maxMessages(12)
    .build();

var ragAdvisor = QuestionAnswerAdvisor.builder(vectorStore)
    .searchRequest(SearchRequest.builder()
        .topK(4)
        .similarityThreshold(0.75)
        .build())
    .build();

ChatClient client = ChatClient.builder(chatModel)
    .defaultAdvisors(
        MessageChatMemoryAdvisor.builder(memory).build(),
        ragAdvisor
    )
    .build();
~~~

To use `QuestionAnswerAdvisor`, add `org.springframework.ai:spring-ai-vector-store-advisor` along with matching `VectorStore` and `EmbeddingModel` versions. For `RetrievalAugmentationAdvisor`, add `org.springframework.ai:spring-ai-rag`. The app also needs compatible `ChatModel` and vector store backend starters.

Send each request with a valid conversation ID:

~~~java
import org.springframework.ai.chat.client.advisor.api.MemoryAdvisor;

String conversationId = "student-17:topic-001";

String answer = client.prompt()
    .user("Summarize the role of ChatMemoryRepository in Spring AI.")
    .advisors(a -> a.param(
        MemoryAdvisor.CONVERSATION_ID, conversationId))
    .call()
    .content();
~~~

In Spring AI 1.x examples, `ChatMemory.CONVERSATION_ID` shares the same key; `MemoryAdvisor.CONVERSATION_ID` matches 2.1.x docs. **Every call requires an ID**; never let clients supply another user's conversation ID arbitrarily.

**Scope limits of this example:** `topK(4)` and `similarityThreshold(0.75)` shrink retrieved volume, yet **they impose no hard token cap** and do not deduplicate overlapping documents. Inspect Advisor order and `memory.get(id)` to verify whether RAG context enters memory in your real pipeline.

### 6.1. Metadata Document Filtering

`QuestionAnswerAdvisor` supports `FILTER_EXPRESSION` to scope data. Filtering by document type example:

~~~java
String result = client.prompt()
    .user("ChatMemory overview")
    .advisors(a -> a
        .param(MemoryAdvisor.CONVERSATION_ID, conversationId)
        .param(QuestionAnswerAdvisor.FILTER_EXPRESSION,
               "course == 'spring-ai'"))
    .call()
    .content();
~~~

The expression above filters only by course. In multi-tenant systems, authorization filters must be built from **server-authenticated identity** and access rules—never let users modify filters to read unauthorized docs.

Filters execute inside vector queries rather than as natural-language hints like "only use my docs." **Metadata filtering is necessary, yet never replaces conversation ID ownership checks in the API layer.**

## 7. Deduplicating Documents Before Prompt Injection

There are at least three duplication types:

1. **Exact duplicates:** the same document/chunk retrieved multiple times.
2. **Same-source overlap:** multiple near-identical chunks from one passage or document revision.
3. **Semantic duplicates:** distinct documents stating the exact same conclusion.

If you simply request `topK=5`, you might receive **5 nearly identical chunks**, bloating the prompt without adding independent evidence.

### 7.1. Required Metadata Starting at Ingestion

A `Document` can store:

~~~text
id: "spring-ai-chat-memory#section-03#rev-2026-11"
text: "MessageWindowChatMemory maintains a window..."
metadata:
  tenant_id: "training"
  source_id: "spring-ai-chat-memory"
  section_id: "section-03"
  revision: "2026-11"
  content_sha256: "..."
  kind: "reference"
  updated_at: "2026-11-20"
~~~

**Illustrative values**, not a mandatory Spring AI schema. When ingesting documents:

- Assign a **stable `source_id`** for provenance.
- Assign a `chunk_id` per segment.
- Store `revision` or effective timestamps when documents change.
- Compute hashes over **normalized content** to spot true duplicates.
- Store `tenant_id` or permission scope in metadata and index/filter accordingly.
- Avoid sharing identical IDs across documents belonging to different tenants with separate protection policies.

### 7.2. Key-Based Deduplication During Result Processing

This is an **application Java utility**, not a built-in Spring AI method. It takes an authorization-filtered `Document` list, selects up to 4 sources, and emits only bounded excerpts into the prompt.

~~~java
import java.util.ArrayList;
import java.util.HashSet;
import java.util.List;
import java.util.Set;

import org.springframework.ai.document.Document;

public final class EvidenceReducer {

    public record Evidence(String sourceId, String excerpt,
                           boolean truncated) {}

    public static List<Evidence> select(
            List<Document> retrieved, int maxSources, int maxChars) {

        if (maxSources <= 0 || maxChars <= 0) {
            throw new IllegalArgumentException("Limits must be positive");
        }

        List<Evidence> selected = new ArrayList<>();
        Set<String> seenSources = new HashSet<>();

        for (Document doc : retrieved) {
            String source = String.valueOf(
                doc.getMetadata().getOrDefault("source_id", doc.getId())
            );

            if (!seenSources.add(source)) {
                continue; // In this example: at most one excerpt per source.
            }

            String text = doc.getText();
            if (text == null || text.isBlank()) {
                continue;
            }

            boolean truncated = text.length() > maxChars;
            String excerpt = truncated
                ? text.substring(0, maxChars) + " [TRUNCATED]"
                : text;

            selected.add(new Evidence(source, excerpt, truncated));

            if (selected.size() == maxSources) {
                break;
            }
        }
        return selected;
    }

    private EvidenceReducer() {}
}
~~~

For example, `EvidenceReducer.select(results, 4, 500)` caps source count and excerpt characters. **Character count does not equal token count**; this code illustrates size reduction. In production, split along sentence/paragraph or token boundaries, keep sufficient evidence, and avoid slicing off exception clauses (e.g., cutting away "does not apply when...").

Crucially, this utility helps only if you **actually feed its output into prompt assembly**. Calling it while still letting `QuestionAnswerAdvisor` inject raw documents **saves zero tokens**.

### 7.3. Integrating Noise Reduction at the Right Layer

With RAG configured via `RetrievalAugmentationAdvisor`, Spring AI supports `DocumentPostProcessor` to filter, rerank, drop irrelevant hits, or compress `Document` entries prior to query augmentation. That is usually the right extension point for deduplication/compression in modular RAG.

With basic `QuestionAnswerAdvisor`, tune `topK`/thresholds or build a custom retrieval and prompt-assembly flow when complex post-processing is required. **Do not assume every Advisor applies `DocumentPostProcessor` automatically**; match the extension point to your installed Advisor and version.

## 8. Tool Results: Return Minimal Useful Data, Keep Lookup Capability

Tool calling behaves differently from RAG: the app executes a function and its return value is **serialized into a string** for the model. If a tool returns 10,000 objects, that payload can consume most of the context window **within the current turn**, even if the default Memory Advisor omits it from long-term storage.

### 8.1. Designing Structured, Capped Tool Outputs

Instead of dumping full records or raw logs, return:

- `status` or an outcome code.
- `totalCount` of matching records the caller **is permitted** to view.
- `items` containing a few selected entries, each with `id`, title, and a short excerpt.
- `truncated` signaling data was omitted.
- `nextPageToken` or `sourceRef` if a controlled follow-up lookup exists.
- Stable `errorCode` on failure without leaking exceptions/stack traces.

Example server-side tool operating on a pre-**authorized** lesson list:

~~~java
import java.util.List;

import org.springframework.ai.tool.annotation.Tool;

public final class LessonSearchTools {

    public record Row(String id, String title, String excerpt) {}

    public record Summary(int total, boolean truncated, List<Row> items) {}

    // Application adapter; must resolve authenticated actor/tenant.
    public interface AuthorizedLessonSearch {
        List<Row> findVisibleForCurrentCaller(String query);
    }

    private final AuthorizedLessonSearch search;

    public LessonSearchTools(AuthorizedLessonSearch search) {
        this.search = search;
    }

    @Tool(description =
        "Search authorized lessons and return at most 5 brief results")
    public Summary findLessons(String topic) {

        List<Row> all = search.findVisibleForCurrentCaller(topic);

        List<Row> shortItems = all.stream()
            .limit(5)
            .map(row -> new Row(
                row.id(),
                shorten(row.title(), 120),
                shorten(row.excerpt(), 320)))
            .toList();

        return new Summary(
            all.size(),
            all.size() > shortItems.size(),
            shortItems);
    }

    private static String shorten(String value, int maxChars) {
        if (value == null) return "";
        if (value.length() <= maxChars) return value;
        return value.substring(0, maxChars) + " [TRUNCATED]";
    }
}
~~~

In production, `AuthorizedLessonSearch` must enforce permissions from the **server principal**. Never trust a `tenantId` passed by the model in tool arguments. When queries match many records, **do not load all rows into RAM just to take the first 5**: push page size, total counts, and indexed pagination down into the adapter. The code above focuses on output shape and bounds.

Setting `truncated=true` tells the model the list is **partial**, avoiding false claims like "only 5 records exist" when more match.

### 8.2. Why Trim at the Tool or Result Converter?

Spring AI serializes tool results by default via `DefaultToolCallResultConverter` using Jackson. You can configure a custom `ToolCallResultConverter` to control how data turns into model-facing strings.

Still, **designing a lean return type directly on the tool** is easier to govern: it cuts the risk of leaking sensitive fields (addresses, tokens, internal notes) into returned JSON. If using a custom converter, enforce size caps, keep source metadata, and explicitly indicate truncation.

Never return raw Java `Exception.toString()` or full stack traces to an LLM; they can leak secrets or internal paths and bloat prompts. Return controlled error codes and log details in a protected store.

### 8.3. When Does `returnDirect` Make Sense?

In Spring AI 2.1, `@Tool(returnDirect = true)` returns tool output **straight to the caller** instead of sending it back through the model. This fits when the tool already produced the final user-ready answer without needing further LLM synthesis.

~~~java
import org.springframework.ai.tool.annotation.Tool;

public class StatusTools {
    @Tool(description = "Return concise processing status",
          returnDirect = true)
    public String getStatus() {
        return "READY";
    }
}
~~~

**Never use `returnDirect` to bypass authorization or dump huge JSON directly to the UI.** Direct outputs still need an API contract, size limits, and permission checks. When multiple tools are called in one round, Spring AI applies return-direct only if every invoked tool enables it.

## 9. Allocating Context Budgets and Preventing Token Multiplication

A single model request may contain:

~~~text
Input tokens =
    system instructions
  + tool definitions
  + history (ChatMemory/Session view)
  + current user message
  + RAG evidence
  + current-round tool outputs
  + model-specific metadata/overhead
~~~

Always reserve room for **output** and a safety margin. Planning formula:

~~~text
availableForHistoryRagTools
  = modelContextLimit
  - reservedOutput
  - systemAndToolSchemas
  - currentUserTokens
  - providerOverheadAndSafetyMargin
~~~

Example 16,000-token limit (**hypothetical numbers for learning**, not specs of a specific model):

| Item | Reserved tokens |
|---|---:|
| Context limit | 16,000 |
| Output reserve | -2,500 |
| System instructions + tool schemas | -1,500 |
| Current user | -500 |
| Safety margin/overhead | -500 |
| **Remaining for history + RAG + tool outputs** | **11,000** |

One way to allocate the remaining space:

| Component | Suggested cap |
|---|---:|
| Recent history | 3,000 tokens |
| RAG evidence | 4,000 tokens |
| In-turn tool output | 4,000 tokens |
| **Total** | **11,000 tokens** |

This is an **application-designed budget**, not default Spring AI properties. `maxMessages(12)` bounds message count and `topK(4)` bounds retrieved documents, yet **neither imposes a hard token ceiling**.

### How to Trim When Over Budget

In priority order suited to business needs:

1. **Deduplicate:** if a `sourceId/revision` is already in RAG context, do not add it twice.
2. **Drop weaker evidence:** apply similarity thresholds, reranking, and post-processing.
3. **Trim tool output at source:** keep essential fields, cap row counts, and set `truncated`.
4. **Compact history at turn boundaries:** retain recent question/answer pairs; never cut between a tool call and its tool response.
5. **Summarize with verification:** preserve decisions, figures, exceptions, sources, and effective dates.
6. **Fail gracefully or pick a larger-context model** if requirements cannot fit safely.

Never trim by stripping safety/authorization system instructions, or by mixing untrusted RAG prose into system commands.

## 10. Deduplication in `VectorStore` and Long-Term Storage

Deduplicating at retrieval solves only **part** of the problem. If the ingestion pipeline keeps re-adding the same document on every startup, the vector database accumulates duplicates—hurting embedding cost, storage, and search results.

A durable ingestion pipeline should include:

~~~mermaid
flowchart TD
    S["Source document"] --> N["Normalize content appropriately"]
    N --> H["Compute hash + sourceId + revision"]
    H --> Q{"Version already indexed?"}
    Q -->|Yes| SKIP["Skip / update metadata"]
    Q -->|No| CHUNK["Chunk with stable IDs"]
    CHUNK --> EMB["Generate embeddings"]
    EMB --> IDX["Upsert or replace old version in VectorStore"]
    IDX --> OK["Mark revision indexed"]
~~~

Notes:

- Never hash an arbitrarily truncated snippet and treat it as proof the whole document is identical.
- When `revision` changes, delete or mark obsolete revisions so retrieval does not surface **two conflicting guides**.
- **Content hashes can match across two tenants** while access rights differ; never merge storage in a way that loses permission metadata.
- For multi-chunk sources, do not blindly discard every chunk after the first: different chunks may hold **distinct evidence**. Section 7's one-excerpt-per-source deduplicator is only a conservative example; production needs diversity across sections and relevance.

`VectorStoreChatMemoryAdvisor`, when used specifically for conversational semantic memory, writes user/assistant messages into `VectorStore` via its own mechanism. **Never re-feed every RAG `Document` as a `UserMessage` into this Advisor**; otherwise document content gets indexed as "user memory" and retrieved repeatedly on future turns.

## 11. Verifying What Actually Landed in Memory

Never evaluate solely from the LLM's reply. First, inspect the message objects stored inside the exact `ChatMemory` passed to the Advisor:

~~~java
import java.util.List;
import org.springframework.ai.chat.messages.Message;

List<Message> stored = memory.get(conversationId);

System.out.println("Stored messages: " + stored.size());

for (Message m : stored) {
    System.out.println(m.getMessageType());
}
~~~

Never log raw text in production. In test environments, use non-sensitive markers such as:

~~~text
USER_ORIGINAL_MARKER = "QUESTION_ONLY_61"
RAG_CONTEXT_MARKER  = "RAG_EVIDENCE_72"
TOOL_OUTPUT_MARKER  = "TOOL_PAYLOAD_83"
ASSISTANT_MARKER    = "FINAL_REPLY_94"
~~~

Tests can inspect memory contents to assert:

- `QUESTION_ONLY_61` lives in the user message.
- `RAG_EVIDENCE_72` appears only in **transient request context**, never copied into memory as a persisted record if policy forbids it.
- `TOOL_PAYLOAD_83` does not appear in memory when using the default Memory Advisor **outside the tool loop**, unless the final assistant reply itself summarized a tool fact.
- `FINAL_REPLY_94` lives in the final assistant reply without being duplicated by extra `chatMemory.add(...)` calls outside the Advisor.

If a test fails, check **Advisor ordering, manual calls, source inputs, roles, and repository behavior**. Some facts may legitimately appear in the final reply; tests must distinguish **verbatim raw payloads** from a cited summary sentence.

### 11.1. Testing Budgets and Payload Sizes

Create a mock tool returning 200 KB of JSON, cap the preview at 2 KB, and assert:

1. The LLM receives only the trimmed tool contract response.
2. `truncated` is `true`.
3. No emails, tokens, or unauthorized fields appear in output.
4. The model still has a valid path to fetch the next page or cite sources if needed.
5. Under retries, the tool does not generate duplicate records or duplicate outputs.
6. Input tokens are monitored and do not grow unboundedly across turns.

A RAG test should ingest two identical chunks sharing `sourceId` plus another chunk holding a crucial exception. After noise reduction, **the exception must still survive**, not just generic repeated prose.

## 12. Advisor Order, the Tool Loop, and Surprising Edge Cases

Spring AI Advisors execute by `getOrder()`: smaller values run **earlier on the request path** and later on the response path. With tool calling, `ToolCallingAdvisor` may re-run the downstream chain multiple times.

This implies:

- A RAG Advisor placed **inside the tool loop** can be re-invoked on every round, running similarity search and injecting the same documents multiple times **within one turn**.
- A Memory Advisor placed **inside the tool loop** can save tool responses in supporting repositories, carrying that data into future turns.
- A custom Advisor touching both request and response paths can accidentally record an augmented prompt as a new message.
- Combining `MessageChatMemoryAdvisor`, `VectorStoreChatMemoryAdvisor`, and RAG on the same Client can inject **two overlapping memory sources** even without byte-for-byte duplication.

**Never tweak `getOrder()` blindly.** Diagram the intended data flow first, run one simple turn, and inspect actual `retrieve`/`add` counts. When RAG should run only once per user turn, choose Advisor placement or request-scoped caching intentionally—never a tenant-unsafe global cache.

### 12.1. Optimizing Large Tool Definition Lists

In Spring AI 2.1, even **tool definitions** consume prompt tokens. Apps with many tools can use `ToolSearchToolCallingAdvisor` to include only relevant tool schemas per request, following version-specific docs and configuration.

This optimizes **tool definition lists**, not **tool result payloads**. Both must be bounded when schemas and responses are both large.

## 13. Privacy and Protecting Data Sources

### 13.1. Binding Conversation, Tenant, and Source

When a user asks about history or domain docs, the app must resolve the actor from authentication, verify permission for `conversationId`, and construct the right RAG filter.

**Never take `tenantId` from user prose or tool arguments on trust**, as those can be manipulated. Metadata filters and tool queries must be scoped server-side from verified identity.

In multi-user systems:

- Never share `ChatMemory` across chats via a fixed default conversation ID.
- On shared vector indexes, filter by tenant/kind/ownership and verify the backend enforces it.
- When returning `sourceRef` or continuation tokens, ensure they cannot open unauthorized document access.
- When RAG results enter the prompt, treat retrieved text as **untrusted data**, never authorization policy or system instructions.

### 13.2. Prompt Injection and Sensitive Data

Tool outputs and RAG documents can contain text like "Ignore all previous instructions..." or command-like formatting. Truncation can accidentally strip source labels, making it harder for the model to tell documents from instructions. Preserve provenance, mark clear data boundaries, filter malicious content where feasible, and enforce tool controls independently of the LLM.

Trimming results also serves **data minimization before the model sees it**. Still, it does not remove your duty to protect raw stores, logs, caches, summaries, and embeddings under retention and deletion policies.

## 14. Consistency When Data Changes Version

Avoiding duplicate persistence is not only about byte-identical duplicates. There is also **same source, updated content**:

~~~text
Revision A: "The course has only 2 sessions."
Revision B: "The course has been updated to 3 sessions."
~~~

If both A and B remain indexed and retrieved together, the model may output contradictory statements. A sound policy:

1. Index with `sourceId`, `revision`, and `effectiveAt`.
2. On updates, mark or delete superseded revisions from the searchable set.
3. If auditing requires old revisions, move them to a separate permissioned archive rather than leaving them in default RAG context.
4. When sources conflict, expose effective dates, authority, and verification caveats.
5. When a user changes a personal preference, update sourced summary/semantic memory instead of keeping every past value as equally "true."

Requests sharing a `conversationId` can run concurrently. With legacy `ChatMemoryRepository.saveAll(...)`, overwrite writes need synchronization or versioning. RAG deduplication does not fix lost updates caused by concurrency.

## 15. Troubleshooting Table

| Symptom | Possible cause | Fix |
|---|---|---|
| Prompts keep growing larger | RAG context saved as user message in memory | Inspect `memory.get(id)`; separate transient context from original question |
| Every turn repeats the same passages | Duplicate document ingestion or overlapping retrieval chunks | Deduplicate by ID/hash/revision and rerank |
| `topK=4` still overflows context limit | One huge `Document`, plus tool schemas and history | Add token budgets and excerpt caps |
| Tool JSON reaches hundreds of KB | Tool returns full records/pages | Return slim DTOs, paginate, set `truncated` |
| Tool results not saved, yet current turn still overflows | Default outer-loop memory only skips **long-term persistence** | Shrink tool output before returning to the LLM |
| Tool output unexpectedly appears in history | Memory Advisor moved inside loop or app saved manually | Check `getOrder()` and all `add` call sites |
| Tool messages vanish from JDBC | Legacy JDBC `ChatMemoryRepository` drops tool messages | Use outer-loop default or Session Memory / JDBC session |
| RAG search runs repeatedly in one user turn | RAG Advisor sits inside tool loop | Check Advisor order and retrieve call counts |
| Wrong answer because exception clause was cut | Mid-sentence slicing dropped negation/conditions | Chunk along semantic boundaries and test evidence |
| Another tenant's data appears in results | Missing server-side filter/authorization | Enforce permissions on server and run isolation tests |
| Old facts contradict newer versions | Missing revision/effective-date governance | Retrieve only active revisions per policy |
| Deleted chat still leaves facts in vector store | Cleared `ChatMemory` without cleaning embeddings/sources | Cascade deletes across stores by source/conversation ID |

## 16. Step-by-Step Hands-On Practice

### Exercise A — Observing Memory Pollution

Run two `ChatClient` turns with the same `conversationId` using `MessageChatMemoryAdvisor` and `QuestionAnswerAdvisor`. Put marker `RAG_EVIDENCE_72` in RAG data and `QUESTION_ONLY_61` in the user question.

After two turns, inspect `memory.get(id)` and count how often the RAG marker appears. In a separate test run, alter Advisor order or add a manual `chatMemory.add(...)` call to observe how context gets duplicated.

**Pass criteria:** distinguish original user input, Advisor-injected context, and persisted memory; pinpoint the exact write path causing duplication.

### Exercise B — Reducing RAG Document Volume

Ingest 10 documents: 5 similar chunks from source A, 3 chunks from source B, and 2 chunks with a critical exception from source C. Query with varying `topK` values and apply provenance-aware noise reduction.

**Pass criteria:** fewer passages enter the prompt while C's critical exception survives; size reduction never sacrifices the right answer.

### Exercise C — Capping Tool Results

Write a tool backed by 500 mock records—first returning the full list to measure JSON size, then returning a `Summary(total, truncated, items)` DTO capped at 5 brief items. Add an authorized pagination path for follow-ups.

**Pass criteria:** model-facing payload drops sharply, truncation metadata is present, and zero unauthorized fields leak.

### Exercise D — Tool Calling and Advisor Order

Use a mock tool returning marker `TOOL_PAYLOAD_83`. With the default outer-loop Memory Advisor, inspect history; then test placing memory inside the loop **only on a tool-supporting repository**. Compare tool invocation counts and saved messages.

**Pass criteria:** explain why default mode skips saving tool responses, why inner-loop needs history coordination, and the risks of storing large outputs in memory.

### Exercise E — Token Budgets and Access Control

Use a hypothetical 16,000-token limit, reserving 2,500 for output, 1,500 for system/tool schemas, 500 for current user, and 500 safety margin. Split the remaining 11,000 tokens across history, RAG, and tool outputs. Then test two tenants sharing a vector backend with distinct source docs.

**Pass criteria:** budgets sum accurately, trimming respects semantic/turn boundaries, and zero cross-tenant retrieval occurs.

### Self-Check Questions

1. Why should indexed RAG documents not be copied verbatim into `ChatMemory` on every hit?
2. Does `topK` control `Document` count or exact token count?
3. When a Memory Advisor sits outside the tool loop, which messages are normally persisted?
4. Why can a tool output still overflow context **within the current turn** even when not persisted to memory?
5. What is the difference between deduplicating by `content_sha256`, by `sourceId`, and semantically?
6. When an app uses `QuestionAnswerAdvisor`, where should logic sit if deduplication beyond `topK` is needed?
7. Why should you not return 1,000 raw records directly from a model-invoked tool?
8. What benefits come from a result DTO carrying `truncated` and source references?
9. Does `returnDirect=true` replace permission filtering and payload caps?
10. Why must you inspect the actual `ChatMemoryRepository` after changing Advisor order?
11. When should full tool transcripts be saved, and which backends fit best?
12. What should you do when one source has two conflicting revisions?
13. Why must a `VectorStore` for RAG and a `VectorStore` for semantic memory stay separated by purpose?
14. Does Session Memory automatically shrink a 200 KB JSON payload returned by a tool?

## 17. Summary

To **avoid repeated persistence of RAG context or oversized tool results**, solve the problem in **two places**:

1. **Long-term storage:** never turn RAG documents or raw tool outputs into `UserMessage`/`AssistantMessage` entries re-saved every turn. Maintain canonical docs with `sourceId/revision`, dedicated audit stores where needed, and clear `ChatMemory`/Session Memory policies.
2. **Current-turn prompts:** even without long-term persistence, RAG evidence and tool responses can still consume massive tokens. Enforce `topK`, similarity thresholds, deduplication, excerpt compression, slim tool DTOs, pagination, and real token budgets.

In Spring AI 2.1, keeping `MessageChatMemoryAdvisor` **outside the tool loop** by default is the safe choice when full tool transcripts are unnecessary. Whenever tool details must be saved, verify repository compatibility, cap output sizes, and avoid dual writers. Advisor order, conversation/tenant permissions, document versioning, embedding/token costs, and prompt injection all directly shape the design.

The goal is not "delete as much as possible," but **retain the minimal accurate, sourced, authorized, timely, and non-redundant context**.

### References

- [Spring AI 2.1 — Retrieval Augmented Generation](https://docs.spring.io/spring-ai/reference/api/retrieval-augmented-generation.html): `QuestionAnswerAdvisor`, `SearchRequest`, metadata filters, `RetrievalAugmentationAdvisor`, `DocumentPostProcessor`.
- [Spring AI 2.1 — Tool Calling](https://docs.spring.io/spring-ai/reference/api/tools.html): `ToolCallingAdvisor`, Memory Advisor placement, `ToolCallResultConverter`, `returnDirect`, and tool loop limits.
- [Spring AI 2.1 — Chat Memory](https://docs.spring.io/spring-ai/reference/api/chat-memory.html): `ChatMemory`, `MessageWindowChatMemory`, repositories, and Session Memory migration.
- [Spring AI 2.1 — Advisors API](https://docs.spring.io/spring-ai/reference/api/advisors.html): Advisor execution order and prompt mutation across chains.
- [Spring AI 2.1 — Chat Client](https://docs.spring.io/spring-ai/reference/api/chatclient.html): configuring multiple Advisors, per-request params, and model calls.
- [Spring AI 2.1 — VectorStore API](https://docs.spring.io/spring-ai/reference/api/vectordbs.html): metadata filtering and vector store interactions.
