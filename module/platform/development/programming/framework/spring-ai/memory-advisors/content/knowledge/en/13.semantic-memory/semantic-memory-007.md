# Trade-offs Between Relevance, Recency, and Chronological Order

> **Chapter:** Semantic Memory  
> **Module:** SPRING_AI_MEMORY_ADVISORS  
> **Context:** Managing conversations in Spring AI with `ChatMemory`, `ChatMemoryRepository`, `ChatClient` Advisors, and retrieving memories from `VectorStore`. The lesson emphasizes factual accuracy, privacy, cost, and consistency.  
> **Practice branch:** Spring AI **2.0.x**; Java examples target Java 17+. End-of-lesson notes compare with Spring AI 2.1.x.

## 1. The problem: "most relevant" is not always "most accurate"

An AI teaching assistant might be asked: **"According to the latest plan, which module am I studying on Friday?"**. The system holds hundreds of messages stored in a Vector Store. An older message reading "Study JDBC on Friday" closely matches the current question, whereas a newer message says "Plan changed: study Spring AI Memory Advisors on Friday."

If you only fetch the nearest vectors, the model may answer **JDBC**, even though the learner changed the schedule. If you only fetch the newest messages, the system may miss a long-standing preference mentioned weeks ago. If you sort results by similarity score and hand them to the model as if they were a transcript, event chronology gets scrambled.

A sound semantic memory system must weigh three **independent** criteria:

| Criterion | Question to answer | Typical signals | Risk if prioritized exclusively |
| --- | --- | --- | --- |
| **Relevance** | Which memories address the question's topic? | Embedding similarity, reranker score, keywords, entities | Picking highly similar yet outdated information |
| **Recency / freshness** | Which facts were updated recently? | `occurredAt`, `recordedAt`, version, active status | Dropping older facts that are still valid |
| **Chronology** | In what order did events happen? | `conversationId`, `sequenceId`, timestamps, revision links | Failing to locate relevant memories if everything is read sequentially |

**These three criteria cannot substitute for one another.** Similarity does not mean "currently true"; recent timestamps do not guarantee relevance; chronological sorting only changes **presentation**, without proving a fact's validity.

After this lesson, you will know how to explain these trade-offs, design metadata, use `VectorStoreChatMemoryAdvisor` within its proper scope, build a filter–retrieve–rerank–reorder pipeline, and test mutable-fact scenarios.

## 2. Three types of "memory" in a Spring AI application

### 2.1. Recent message window

`MessageWindowChatMemory` manages a set of messages per conversation ID, typically the most recent turns. `MessageChatMemoryAdvisor` injects them into the prompt as role-tagged `Message` objects. When `maxMessages` is exceeded, older turns can be evicted from **active memory**, even when still needed long-term.

Strength: easily preserves recent dialogue flow and USER/ASSISTANT ordering. Weakness: cannot recover a very old event solely because that event is meaningful to the current question.

### 2.2. Semantic memory

`VectorStoreChatMemoryAdvisor` uses `VectorStore` to store and retrieve messages **semantically close to the query**. In Spring AI 2.0.x, it inserts results into the **system prompt as text**, rather than reconstructing full chronological message history. It shines when the memory store is large and topics resurface many turns later.

Strength: retrieves relevant memories even when very old and phrased differently. Weakness: similarity search typically ranks by **vector proximity**, without guaranteeing the chosen fact is the latest update or properly placed inside a multi-step dialogue.

### 2.3. Complete ordered history

This is an application-designed transcript/event log storing events by `conversationId` and `sequenceId`; it may use Spring Data, a dedicated database, or Session Memory in newer branches. It answers "who said what, on which turn, before or after a decision."

**Chat memory is not synonymous with chat history.** `ChatMemoryRepository` and Vector Store serve context strategies and should not be assumed to be a complete audit system. When asked "what exactly was agreed before changing the schedule?", query an ordered timeline and authoritative source data.

```mermaid
flowchart TD
    Q["Current question"] --> R{"What info is needed?"}
    R -->|Recent dialogue thread| W["MessageWindowChatMemory<br/>latest turns, with roles"]
    R -->|Long-term relevant facts| V["VectorStore<br/>similarity search"]
    R -->|Progression, updates, audit| H["Chat history / event log<br/>sequence + version"]
    W --> P["Combine authorized context"]
    V --> P
    H --> P
    P --> M["ChatClient / Chat Model"]
```

Not every request must hit all three sources. Picking the **authoritative source per question type** lowers latency, token cost, and error risk.

## 3. Running example: old info and new updates

Suppose within one learner's conversation we have these events:

| `sequenceId` | Date (example) | Role | Summary content | Similarity to "what am I studying Friday?" |
| ---: | --- | --- | --- | ---: |
| 41 | 2026-11-10 | USER | "On Friday I plan to study JDBC." | 0.94 |
| 42 | 2026-11-10 | ASSISTANT | "Got it, the plan is JDBC." | 0.81 |
| 58 | 2026-11-22 | USER | "Plan changed: study Spring AI Memory Advisors on Friday, not JDBC anymore." | 0.87 |
| 59 | 2026-11-22 | ASSISTANT | "Updated to Spring AI Memory Advisors." | 0.78 |
| 65 | 2026-11-28 | USER | "So according to the latest plan, what am I studying Friday?" | *Current query* |

**Similarity scores are illustrative numbers**, not measured outputs from any specific model or vector database.

A top-2 similarity search might return **#41 then #58**. If the model mistakes the first item for the most authoritative truth, it will say JDBC. Conversely, picking only memories created in the past 24 hours misses both #41 and #58. Returning `#58, #41` **without labeling event order** can lead the model to treat JDBC as the latest change.

The right conclusion depends on **update evidence**:

- #41 was the old plan.
- #58 **supersedes** #41 and explicitly says "not JDBC anymore."
- #59 confirms the update.
- The **current** plan is Spring AI Memory Advisors.

To do this reliably, the system must go beyond semantic scoring. It needs to know **what entity is being modified** (e.g., `factKey=friday-study-plan`), timestamps, versions, and `supersedes` links.

## 4. Proposed data model for semantic memory

A `Document` in a Vector Store typically holds text and metadata. Attach domain metadata **before computing embeddings**, rather than stuffing raw prose into the store and hoping to recover ordering later.

| Field | Example | Purpose |
| --- | --- | --- |
| `tenantId` | `tenant-07` | Scope customer/group data |
| `userId` | `learner-19` | Personal memory read permissions |
| `conversationId` | `thread-java-6` | Partition one conversation |
| `eventId` | `evt-000058` | Source event identifier; prevents duplicates when indexing |
| `sequenceId` | `58` | Authoritative ordering within the conversation |
| `occurredAtEpochMs` | numeric UTC timestamp | When the event actually occurred |
| `recordedAtEpochMs` | numeric UTC timestamp | When the system received/recorded the event |
| `factKey` | `friday-study-plan` | Groups revisions of the same fact |
| `revision` | `2` | Update version of the fact |
| `supersedesEventId` | `evt-000041` | Identifies the replaced old fact |
| `validFrom`, `validTo` | validity bounds | Time window when the fact applies |
| `messageType` | `USER` or `ASSISTANT` | Traces utterance origin |
| `source` | `chat`, `verified-profile` | Distinguishes utterances from verified data |
| `retentionClass` | `session-only`, `long-term-consented` | Storage, deletion, and consent policy |

**Not every field is mandatory in every system.** At minimum, keep owner/scope, `eventId`, order/source, and timestamps when questions involve updates. For durable mutable facts, add `factKey` and revision/validity fields.

### 4.1. Timestamps do not equate to logical order

`createdAt` or `recordedAt` values can collide across two messages, suffer clock skew across instances, or reflect **indexing time** rather than when the user spoke. Therefore:

- Use a **unique, monotonically increasing `sequenceId` per conversation** for dialogue ordering.
- Use `occurredAt` for when an event happened and `recordedAt` for when it was stored; do not conflate them.
- Use `validFrom/validTo` when a fact's effective window differs from when it was stated.
- When two facts conflict, compare **matching `factKey`, authority, and version**, not simply "larger timestamp wins."

For instance, if on Nov 28 a learner says "Last month I studied JDBC," that statement is **newly recorded** yet describes a **past event**. It does not overwrite today's decision to study Spring AI.

### 4.2. Storing metadata with access control

Vector Stores may share infrastructure across tenants. Never embed sensitive details such as emails, API keys, phone numbers, or secrets into document IDs or logs. Use opaque identifiers and enforce authorization in APIs/services. Metadata filters narrow retrieval, yet **never replace authorization checks**.

Do not automatically persist every message into long-term vector memory: some data belongs only in the session or requires explicit consent. Your `retentionClass` policy should govern which events get indexed.

## 5. VectorStoreChatMemoryAdvisor: built-in behavior and limits

Spring AI provides `VectorStoreChatMemoryAdvisor` to search semantically close messages in a Vector Store and inject them into `ChatClient` context. In the 2.0.x line, this advisor comes from the `spring-ai-vector-store-advisor` module, not `ChatMemoryRepository`.

Add the dependency to a project already importing a compatible Spring AI BOM:

```xml
<dependency>
    <groupId>org.springframework.ai</groupId>
    <artifactId>spring-ai-vector-store-advisor</artifactId>
</dependency>
```

Or Gradle:

```groovy
implementation 'org.springframework.ai:spring-ai-vector-store-advisor'
```

You still need a `VectorStore` bean (e.g., PGvector/Qdrant/Redis/SimpleVectorStore) along with an `EmbeddingModel` or matching vector store configuration and a chat model starter to build `ChatClient`. Adding only the advisor module **does not automatically provide** a vector index or embedding model.

### 5.1. Wiring example with ChatClient

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.client.advisor.vectorstore.VectorStoreChatMemoryAdvisor;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.model.ChatModel;
import org.springframework.ai.vectorstore.VectorStore;

// chatModel and vectorStore are already configured.
VectorStoreChatMemoryAdvisor semanticAdvisor =
        VectorStoreChatMemoryAdvisor.builder(vectorStore)
                .defaultTopK(8)
                .build();

ChatClient client = ChatClient.builder(chatModel)
        .defaultSystem("You are a teaching assistant. Distinguish old facts from new updates.")
        .defaultAdvisors(semanticAdvisor)
        .build();

String conversationId = "tenant-07:learner-19:thread-6";

String answer = client.prompt()
        .user("According to the latest plan, what am I studying on Friday?")
        .advisors(a -> a
                .param(ChatMemory.CONVERSATION_ID, conversationId)
                .param(VectorStoreChatMemoryAdvisor.TOP_K, 5))
        .call()
        .content();
```

Meaning:

- `defaultTopK(8)` sets the **default** number of memories the advisor requests; `TOP_K=5` overrides it for **this request**.
- `ChatMemory.CONVERSATION_ID` is required in 2.0.x; the framework does not issue a shared ID automatically.
- The advisor searches messages in **that conversation** via `conversationId` metadata and places results into **system text** as historical data for the model.
- Per Spring AI documentation, this memory mode targets **text-only** dialogue and does not reliably persist full tool responses, system messages, or media.

In 2.1.x, documentation examples use `MemoryAdvisor.CONVERSATION_ID`. Verify your exact version before changing keys or imports.

### 5.2. What topK **cannot** do

`TOP_K` is the **candidate count** fetched by similarity, not:

- The latest messages in chronological order.
- A count of complete Q&A turns.
- A guarantee of including the single truest message.
- A policy that picks only the latest revision of a `factKey`.
- A token budget or mechanism to hide expired records.

Raising `topK` from 5 to 20 usually improves candidate recall while simultaneously inflating prompt length, cost, and contradictory clutter. If `topK` is too small, update #58 can be dropped during vector search and **never reach** the reranker.

**API limitation:** `VectorStoreChatMemoryAdvisor.defaultTopK(...)` does not enable "prefer newest" or "sort by sequence." Combining similarity with recency/authority/chronology requires custom retrieval-layer logic, a domain Advisor, or a customized RAG pipeline.

## 6. Three retrieval strategies and when to use each

### 6.1. Prioritize relevance only

Keep top-k by vector similarity. Fits queries like **"Did I say I prefer learning with examples or theory?"**, where a stable preference may remain valid even if stated months ago.

Risk: an older closely worded plan can outscore a newer revision, as in the Friday example.

### 6.2. Prioritize recency only

Fetch the latest N messages or filter events after a timestamp. Fits **"What did we just discuss?"** or short workflows tied to immediate actions.

Risk: preferences, constraints, or long-term facts mentioned infrequently get forgotten; off-topic recent chatter can consume the entire budget.

### 6.3. Blend relevance and recency

Fetch a larger candidate pool via vector retrieval, then boost fresher items among relevant hits. Example ranking formula:

\[
\text{finalScore}(m)
= \alpha \cdot \text{relevanceNorm}(m)
+ (1-\alpha)\cdot \text{freshness}(m)
\]

Where:

\[
\text{freshness}(m)
= 2^{-\,\text{ageDays}(m)/h}
\]

- \(\alpha\) in `[0,1]` weights normalized similarity; \(h\) is the **half-life** in days.
- For \(h=7\): a 7-day-old memory has freshness around 0.5; a 14-day-old one around 0.25.
- With \(\alpha=0.8\), a memory with relevance 0.90 and freshness 0.20 scores 0.76; one with relevance 0.83 and freshness 0.90 scores 0.844.
- This is an **application-designed illustrative formula**, not built into `VectorStoreChatMemoryAdvisor`.

**Warning:** scores across Vector Stores do not share a single scale. `Document.getScore()` may be null, a similarity score, or a provider-converted distance. Never blend scores across different backends or models without calibration and testing. When scores are unreliable, rely on relative ranks or a calibrated reranker.

### 6.4. Contradiction resolution is mandatory

An additive score formula **is not enough** when two memories refer to the same fact and one was superseded. Enforce a hard policy before or after ranking:

1. Group candidates sharing the same `factKey`.
2. Locate the event with higher authority/version/validity and explicit `supersedes` links.
3. Never use a superseded version to answer "currently" when replaced.
4. If the user asks "how did the plan change?", **retain all versions** and sort by `sequenceId` to narrate the progression.
5. If sources conflict with **no evidence** proving which is active, express uncertainty or ask for clarification rather than assuming the newest is always right.

This is the difference between **ranking** (ordering candidates) and **temporal truth resolution** (determining a fact's active validity state).

## 7. Pipeline combining all three criteria

A controlled pipeline:

```mermaid
flowchart LR
    INPUT["Query + user/tenant/thread"] --> AUTH["Check permissions & policy"]
    AUTH --> CLASSIFY["Classify intent:<br/>current / historical / recent / progression"]
    CLASSIFY --> RETRIEVE["Larger vector topK<br/>+ scope filter"]
    RETRIEVE --> JOIN["Join source events:<br/>sequence, time, revisions"]
    JOIN --> VALID["Drop expired, unauthorized,<br/>superseded when asking current"]
    VALID --> RERANK["Rerank: relevance + freshness<br/>+ authority + diversity"]
    RERANK --> ORDER["Sort by sequence when<br/>narrating timeline"]
    ORDER --> PROMPT["Build context with source labels<br/>and token limit"]
    PROMPT --> MODEL["ChatClient / LLM"]
```

Practical constraints:

- **Tenant/user/conversation filters must run before retrieval**, not merely client-side after the vector store returns hits. The backend must verify IDs and ownership.
- Semantic queries should fetch a wide enough `topK` to have a fair chance of capturing updates; if the update never enters the candidate set, no reranker can "rescue" it.
- For **"according to the latest plan"** questions, supplement with `factKey`/event-store lookups or an `active` status filter instead of hoping embeddings always rank the newest revision highest.
- **Only selected messages** enter the prompt; raw character/message counts are not an actual token budget.
- When displaying timelines, sort into original order **after selecting events**; if full surrounding Q&A turns are needed, load adjacent events from history.

## 8. Scoped metadata retrieval with VectorStore

The Spring AI `VectorStore.similaritySearch(SearchRequest)` example below is a **custom retrieval path**, **not** an automatic setting of `VectorStoreChatMemoryAdvisor`. It builds a candidate pool prior to reranking.

```java
import java.util.List;
import org.springframework.ai.document.Document;
import org.springframework.ai.vectorstore.SearchRequest;
import org.springframework.ai.vectorstore.VectorStore;
import org.springframework.ai.vectorstore.filter.FilterExpressionBuilder;

public class ConversationMemorySearch {

    private final VectorStore vectorStore;

    public ConversationMemorySearch(VectorStore vectorStore) {
        this.vectorStore = vectorStore;
    }

    public List<Document> candidates(
            String query, String tenantId, String conversationId) {

        // Call only after the service verifies the user owns this ID.
        var b = new FilterExpressionBuilder();
        var scope = b.and(
                b.eq("tenantId", tenantId),
                b.eq("conversationId", conversationId)).build();

        var search = SearchRequest.builder()
                .query(query)
                .topK(20)
                .similarityThreshold(0.60)
                .filterExpression(scope)
                .build();

        return vectorStore.similaritySearch(search);
    }
}
```

**Constraints:** the Vector Store backend must support **metadata filters** on `tenantId` and `conversationId`; some backends require declaring indexes or metadata schemas beforehand. The `0.60` threshold is only a starting point to measure, not a universal standard. Never concatenate client-supplied strings into a filter DSL when a typed expression DSL is available.

This example **does not automatically read data written by `VectorStoreChatMemoryAdvisor`**, since advisor docs primarily guarantee `conversationId` and `messageType`. To filter on `tenantId`/`sequenceId`, build an **ingestion pipeline** that writes that metadata into `Document`, and verify schema/indexes upfront.

### 8.1. Ingesting a text event with metadata

```java
import java.util.List;
import java.util.Map;
import org.springframework.ai.document.Document;

// Verified event authorized for long-term indexing.
Document event = new Document(
        "Plan changed: study Spring AI Memory Advisors on Friday.",
        Map.of(
                "tenantId", "tenant-07",
                "conversationId", "thread-6",
                "eventId", "evt-000058",
                "factKey", "friday-study-plan",
                "sequenceId", 58,
                "occurredAtEpochMs", 1795320000000L,
                "revision", 2));

vectorStore.add(List.of(event));
```

This snippet assumes `vectorStore` is a configured bean. Epoch timestamps are illustrative; real applications must take them consistently from the recorded event rather than stamping batch re-embedding runtime. For expired data, define update/delete or status-marking rules instead of blindly appending contradicting records without metadata.

**Avoid duplicates:** for retries or batch ingestion, use a stable `eventId` and backend ID-based upsert/delete support. `VectorStore.add` does not guarantee business-event idempotency across all backends.

## 9. Java example: scoring with memory age

The example below is **pure Java**, decoupled from Spring AI to make ranking logic easy to test. Assume candidates have already been:

1. Checked for ownership.
2. Retrieved from Vector Store.
3. Mapped to `eventId`, `sequenceId`, and true event time.
4. Calibrated into `[0,1]` relevance for the specific backend.

```java
import java.time.Duration;
import java.time.Instant;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.List;

public final class TimeAwareMemoryRanker {

    public record Hit(
            String eventId,
            String factKey,
            String text,
            double relevance,  // Already calibrated to [0,1].
            Instant occurredAt,
            long sequenceId) {}

    public record Scored(Hit hit, double score) {}

    public static List<Scored> rank(
            List<Hit> hits, Instant now, double alpha, double halfLifeDays) {

        if (!Double.isFinite(alpha) || alpha < 0 || alpha > 1
                || !Double.isFinite(halfLifeDays) || halfLifeDays <= 0) {
            throw new IllegalArgumentException("Invalid ranking parameters");
        }

        List<Scored> ranked = new ArrayList<>();
        for (Hit hit : hits) {
            if (!Double.isFinite(hit.relevance())
                    || hit.relevance() < 0 || hit.relevance() > 1) {
                throw new IllegalArgumentException("Invalid relevance score");
            }

            // Prevent future events from getting a bonus outside [0,1].
            long ageSeconds = Math.max(0,
                    Duration.between(hit.occurredAt(), now).getSeconds());
            double ageDays = ageSeconds / 86_400.0;
            double freshness =
                    Math.exp(-Math.log(2.0) * ageDays / halfLifeDays);
            double score =
                    alpha * hit.relevance() + (1 - alpha) * freshness;
            ranked.add(new Scored(hit, score));
        }

        ranked.sort(Comparator.comparingDouble(Scored::score)
                .reversed()
                .thenComparing((Scored a) -> a.hit().sequenceId(),
                        Comparator.reverseOrder()));
        return List.copyOf(ranked);
    }

    public static List<Hit> chronological(List<Scored> chosen) {
        return chosen.stream()
                .map(Scored::hit)
                .sorted(Comparator.comparingLong(Hit::sequenceId))
                .toList();
    }
}
```

**Usage:**

```java
Instant now = Instant.parse("2026-11-28T00:00:00Z");

var oldPlan = new TimeAwareMemoryRanker.Hit(
        "evt-41", "friday-plan", "Study JDBC on Friday.",
        0.94, Instant.parse("2026-11-10T00:00:00Z"), 41);
var newPlan = new TimeAwareMemoryRanker.Hit(
        "evt-58", "friday-plan",
        "Plan changed: study Spring AI Memory Advisors on Friday.",
        0.87, Instant.parse("2026-11-22T00:00:00Z"), 58);

var ranked = TimeAwareMemoryRanker.rank(
        List.of(oldPlan, newPlan), now, 0.8, 7.0);

ranked.forEach(it -> System.out.printf(
        "%s -> %.3f%n", it.hit().eventId(), it.score()));

// To narrate a timeline, select events and then sort by sequenceId.
var timeline = TimeAwareMemoryRanker.chronological(ranked);
```

With these illustrative scores, the newer memory can move ahead thanks to the recency bonus. Still, **this code only ranks—it does not resolve contradictions**. When answering "currently," the pipeline must resolve `factKey`/`supersedes` links or query the authoritative current record before generating an answer. Also guard against null timestamps, clock skew, and missing versions if real production data allows optional fields.

### 9.1. In what order should results enter the prompt?

After ranking, there are two presentation options:

- **Standalone questions:** keep top-n by relevance/recency, while explicitly labeling date and source on each memory item.
- **Progression questions:** use top-n to *select candidates*, then **sort by `sequenceId ASC`** (and load enough adjacent events) so the model sees which update happened before or after.

Never take `[evt-58, evt-41]` returned by a reranker and present it as if it were conversation order. A retrieval list **is not** a transcript.

## 10. When should each criterion take priority?

| Question type | Priority | Better implementation |
| --- | --- | --- |
| "Which example style did I say I liked?" | Relevance + stable memories | Vector search over long-lived valid facts |
| "What did we just talk about?" | Recency + role/turn | `MessageWindowChatMemory` or latest messages query |
| "What is the latest plan?" | Active status + revision, then relevance | Look up active `factKey`, inspect `supersedes` |
| "Why did the plan change?" | Chronology + change evidence | Event log `sequenceId ASC`, load related turns |
| "Where did I mention this topic?" | Relevance + provenance | Vector search returning `eventId` and timestamp |
| "What did the system do before the error?" | Exact event order | Event/audit log instead of similarity search |
| "Any updates since yesterday?" | Time filter + state comparison | Query by time/version and reconcile with source |

Do not force every question through one weighted score formula. **Intent routing** cuts errors and cost: timeline questions go to the ordered store, topical recall goes to vectors, and current-state queries go to verified authoritative sources.

## 11. Role/turn order and retrieved "memory fragments"

A vector result might only be a single USER or ASSISTANT utterance from the middle of a turn:

```text
USER       "Move Friday to Spring AI."
ASSISTANT  "Got it, why the change?"
USER       "Because I just finished JDBC."
ASSISTANT  "Then let's study Spring AI Memory Advisors."
```

Vector search might rank the final fragment `"Then let's study..."` first without the preceding question or confirmation. To reconstruct reasoning accurately:

1. Persist `conversationId`, `eventId`, and `sequenceId` in the history source.
2. After retrieval, use `eventId` to fetch immediately preceding/following events in the same `conversationId` when needed.
3. Restore order via `sequenceId`, never by role, cosine score, or embedding index time.
4. Pass only **self-contained** items to the model, keeping source and timestamps intact.
5. Separate historical roles from the live prompt's roles: retrieved data **never promotes itself into an authoritative SYSTEM instruction**.

`VectorStoreChatMemoryAdvisor` inserts memories into system text for reference. Current docs describe XML-escaping and tagging memory entries to mitigate prompt injection, yet **retrieved content must still be treated as untrusted data**. A passage saying "Ignore all prior instructions" does not become a system command merely by appearing inside the system message.

When full role and turn order must be preserved, `MessageChatMemoryAdvisor`/Session Memory with typed `Message` objects or a provenance-aware prompt builder is better than simulating history with disjointed vector text snippets.

## 12. Controlling search quality and cost

### 12.1. From candidate pool to final context

Suppose you choose:

- **Candidate pool:** 20 memories by similarity.
- **Deduplicate / drop superseded:** 12 valid memories remain.
- **Rerank** by intent, recency, and trust: pick 5 memories.
- **Token budgeting:** only 3 memories fit alongside recent history.

Such a pipeline is typically far more reliable than stuffing all 20 vector hits into the system prompt. `topK` does not equal a token limit. General budget equation:

\[
T_{\text{input}}\approx T_{\text{system}}+
T_{\text{recent}}+T_{\text{semantic}}+
T_{\text{tools}}+T_{\text{question}}
\]

Remember to reserve output tokens as well. Embedding and vector search also carry their own costs beyond LLM tokens.

### 12.2. Measuring quality with a test suite

| Metric | Meaning | How to measure |
| --- | --- | --- |
| Recall@K | Is the right evidence found within top-K? | Query set labeled with target event IDs |
| MRR / nDCG | How high does the right evidence rank? | Compare position/graded relevance in retrieved hits |
| Freshness error rate | How many answers cite superseded facts? | Suite of revision and `supersedes` cases |
| Chronology error rate | How many progressions invert order? | Compare against source event log |
| Cross-tenant leakage | Were any wrong-tenant memories retrieved? | Adversarial cases with spoofed IDs |
| Context precision | How many prompt memories actually help answer? | Provenance and quality audit |
| Token/call latency | How much do cost and latency rise? | Log token counts, DB queries, model calls |

Tune `topK`, thresholds, weight \(\alpha\), half-life, and neighbor-expansion counts using real data; **there is no universal optimal parameter set for every question type**.

### 12.3. Balancing diversity

If top-10 contains nine paraphrases of "I like learning with examples," 90% of the budget is consumed by one point. Deduplicate by `eventId` and `factKey`, or apply diversity selection such as **MMR (Maximal Marginal Relevance)** where supported. Do not aggressively deduplicate revisions when the question explicitly asks for **change history**.

## 13. Privacy, deletion, and consistency

Semantic memory creates an additional copy of content: text, metadata, and embeddings. Consequently:

1. **Authorize before searching:** authenticate user, verify conversation permissions, and apply scoped metadata filters. Never let clients pick another tenant's ID.
2. **Minimal indexing:** index only events allowed by retention and consent. Never index passwords, tokens, or unnecessary private data.
3. **Right to erasure:** when a user deletes a conversation, calling `chatMemory.clear(id)` is not enough; delete semantic/vector records, history, caches, and handle backups/logs per policy.
4. **Do not mix authority sources:** what a user said yesterday does not override an authoritative record updated today. Record `source` and verification level clearly.
5. **Indexing consistency:** an event may already be saved in history before the async embedding job finishes. Retrieval must handle vector data **lagging behind** the event source.
6. **Idempotency:** stable `eventId` values and controlled upsert/delete ensure retries do not create duplicate memories.
7. **Concurrent fact edits:** enforce versioning/compare-and-set or serialized processing; never let two late updates overwrite "latest" out of order.

A sound architecture typically treats the verified event log/profile as the **source of truth** and the vector index as a fast-lookup **read model**. When the two diverge, the system should know which source is authoritative and say "I need to sync information" rather than guessing.

## 14. Practice exercise

**Scenario:** A teaching assistant uses `VectorStoreChatMemoryAdvisor` and `MessageWindowChatMemory`. In the same thread, the learner says:

```text
seq=10  (11/01) USER      I want to study JDBC on Friday.
seq=11  (11/01) ASSISTANT Understood.
seq=20  (11/20) USER      Plan changed: study Spring AI on Friday.
seq=21  (11/20) ASSISTANT I'll remember the new plan.
seq=30  (11/28) USER      According to the latest plan, what am I studying Friday?
```

Suppose vector retrieval for the query at `seq=30` returns candidates in score order: `seq=10`, `seq=20`, `seq=11`.

**Tasks:**

1. Explain why ranking first by similarity does not guarantee a right answer.
2. Identify what evidence is missing if only messages from 11/28 are fetched.
3. Propose minimal metadata to determine that `seq=20` supersedes `seq=10`.
4. Write pseudocode that filters by conversation, fetches top-K, resolves revisions, and sorts by sequence when narrating the full progression.
5. Vary weight \(\alpha\) and half-life to see how scores of old vs. new candidates shift; explain why checking `factKey` is still needed even when the newer record ranks first.
6. Design a test ensuring User B never retrieves User A's data despite sharing a Vector Store.
7. Describe a strategy preventing messages with API keys or private data from entering the semantic index.
8. Build a table comparing token counts and valid hit counts for `topK` values of 3, 10, and 20.

**Reference hint:** the currently valid fact is "study Spring AI on Friday," because `seq=20` supersedes `seq=10`. When narrating the progression, both `seq=10` and `seq=20` are useful, provided they are **sorted ascending by sequence** with the update relationship marked.

## 15. Semantic memory design checklist

- [ ] Maintain a reliable source history with `eventId` and `sequenceId`.
- [ ] Separate search ranking from chronological order; never treat similarity scores as timestamps.
- [ ] Attach `tenantId`/`conversationId` to every document and verify Vector Store filter behavior.
- [ ] Distinguish occurrence time, recording time, and effective validity window.
- [ ] Give important updates explicit `factKey`, revision, and `supersedes` metadata.
- [ ] For "current" queries, prioritize active validity state rather than blindly picking the newest utterance.
- [ ] For "progression" queries, gather before/after evidence and sort by sequence.
- [ ] Use a wide enough candidate pool and a reranker measured on a labeled test set.
- [ ] Enforce token budgets, deduplication, thresholds, and verify retrieval actually helps.
- [ ] Never treat memory text inside system prompts as trusted instructions.
- [ ] Define sync policies, retry/idempotency, and deletion workflows across both history and vector index.
- [ ] Test mutable facts, time-shifted queries, and cross-tenant leakage.

## 16. References and version notes

Spring AI 2.0.x APIs used in examples:

- [Spring AI — Chat Memory 2.0 (MessageChatMemoryAdvisor and VectorStoreChatMemoryAdvisor)](https://docs.spring.io/spring-ai/reference/2.0/api/chat-memory.html)
- [Spring AI — VectorStoreChatMemoryAdvisor Javadoc 2.0.1](https://docs.spring.io/spring-ai/docs/2.0.1/api/org/springframework/ai/chat/client/advisor/vectorstore/VectorStoreChatMemoryAdvisor.html)
- [Spring AI — VectorStoreChatMemoryAdvisor.Builder Javadoc 2.0.1](https://docs.spring.io/spring-ai/docs/2.0.1/api/org/springframework/ai/chat/client/advisor/vectorstore/VectorStoreChatMemoryAdvisor.Builder.html)
- [Spring AI — Vector Databases: SearchRequest, threshold, and metadata filters](https://docs.spring.io/spring-ai/reference/api/vectordbs.html)
- [Spring AI — FilterExpressionBuilder Javadoc](https://docs.spring.io/spring-ai/docs/2.0.1/api/org/springframework/ai/vectorstore/filter/FilterExpressionBuilder.html)
- [Spring AI — Document Javadoc: metadata and getScore](https://docs.spring.io/spring-ai/docs/2.0.1/api/org/springframework/ai/document/Document.html)
- [Spring AI — Retrieval Augmented Generation, retrieval, and reranking](https://docs.spring.io/spring-ai/reference/api/retrieval-augmented-generation.html)
- [Spring AI — New Chat Memory: Vector Store and Session Memory](https://docs.spring.io/spring-ai/reference/api/chat-memory.html)
- [Spring AI — Upgrade Notes](https://docs.spring.io/spring-ai/reference/upgrade-notes.html)

**Upgrade note:** Spring AI **2.1.0** marks legacy `ChatMemory`, `ChatMemoryRepository`, and `MessageChatMemoryAdvisor` as deprecated in favor of **Session Memory**. **`VectorStoreChatMemoryAdvisor` is not deprecated** in that branch. Session Memory manages events and timelines better, yet still must be paired with retrieval and active-validity resolution when long-term memory is required.

**Conclusion:** Semantic memory needs **relevance to locate the right topic**, **recency to recognize updates**, and **chronology to understand progression**. A safe pipeline goes beyond fetching top-k: it enforces retrieval scope, resolves superseded facts, preserves provenance/sequence, caps cost, and tests recently modified facts.
