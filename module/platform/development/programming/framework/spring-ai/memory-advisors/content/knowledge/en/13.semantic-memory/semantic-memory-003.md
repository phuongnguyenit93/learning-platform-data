# Turning Conversation Content into Documents and Embedding Vectors

In a long conversation, the user may reveal information useful later: "I am learning Java," "I prefer short examples," or "Our team's project uses PostgreSQL." If you rely solely on **MessageWindowChatMemory** to keep a handful of recent messages, earlier details may fall out of the window. A complementary solution is to **select facts eligible for retention**, turn them into Spring AI **Document** objects, generate **embeddings (semantic representation vectors)**, and store them in a **VectorStore** for retrieval when relevant.

This lesson belongs to the **Semantic Memory** chapter of the **SPRING_AI_MEMORY_ADVISORS** module. The module guides history management with **ChatMemory**, **ChatMemoryRepository**, and **ChatClient** **Advisors**, limiting the message window, adding a Vector Store, and controlling privacy, cost, and consistency. This lesson focuses on the pipeline **Message → controlled fact → Document → embedding → VectorStore**, without treating VectorStore as a replacement for raw conversation history.

> **Core principle:** do not automatically take every user message or model reply and save it permanently as "memory." Semantic memory should hold grounded, purpose-appropriate information with storage authorization, clear provenance, and update/deletion capability.

## 1. Learning objectives

After this lesson, you will be able to:

1. Distinguish **message**, **turn**, **fact**, **Document**, **embedding**, and **vector record**.
2. Select appropriate conversational information to store as semantic memory instead of embedding raw transcripts.
3. Construct an `org.springframework.ai.document.Document` with an **id**, **text**, and source-tracing **metadata**.
4. Explain the role of `EmbeddingModel` and how `VectorStore.add(...)` generates embeddings via the configured model.
5. Practice normalizing, chunking, attaching metadata, writing, and querying Documents.
6. Ensure vector queries and deletions are scoped by **user/tenant** and verified permissions.
7. Handle changing facts, duplicates, expiration, contradictions, and deletion on request.
8. Check retrieval quality, embedding cost, model versioning, and data-leakage risks.

Prerequisites: Java, Spring Boot, Spring AI `Message` types, ChatMemory concepts, plus a configured EmbeddingModel and VectorStore.

## 2. Comparing conversational memory and semantic memory

| Criterion | ChatMemory / ChatMemoryRepository | Semantic memory via VectorStore |
|---|---|---|
| Data unit | Messages with roles USER, ASSISTANT, SYSTEM, TOOL… | Document describing a fact, preference, note, or context passage |
| Retrieval method | By **conversation ID**, typically in chronological order | By **semantic similarity** and metadata filters |
| Primary purpose | Maintain dialogue thread and reference recent turns | Recall relevant information, even after leaving the window |
| Preserves turn order? | Can preserve message order depending on implementation/eviction policy | **No**; result order depends on relevance |
| Infers memorable facts on its own? | No | **No**; the application must select/extract facts before indexing |
| Update/delete | Via memory and repository APIs | By Document ID or supported metadata filters |
| Access control | Application validates permission for conversation ID | Application must filter tenant/user/permissions at search time |
| Cost | Message storage/reads and history tokens in prompt | Embedding, indexing, querying, plus tokens of documents injected into prompt |

Do not use **VectorStore.similaritySearch(...)** to reconstruct an exact ordered transcript. Conversely, `ChatMemory.get(conversationId)` is not an automatic tool for finding semantically related facts across many turns or conversations.

## 3. Processing model from conversation to embedding

~~~mermaid
flowchart TD
    A["Message / turn<br/>with conversation ID and actor"] --> B{"Eligible for long-term storage?"}
    B -->|"No"| X["Keep under short-term memory policy<br/>or discard"]
    B -->|"Yes"| C["Select grounded fact / summary"]
    C --> D["Normalize, scrub sensitive data,<br/>check quality and duplicates"]
    D --> E["Document: id + text + metadata"]
    E --> F["EmbeddingModel<br/>text → high-dimensional vector"]
    F --> G[("VectorStore<br/>text + metadata + vector")]
    H["Current question"] --> I["Generate query embedding"]
    I --> J["Similarity search + permission filter"]
    G --> J
    J --> K["Check source, timestamp,<br/>relevance, and token budget"]
    K --> L["Supplement context for ChatClient"]
~~~

Note that the diagram shows **two flows**: *ingestion* and *retrieval*. Indexing a Document **does not automatically make ChatClient remember it**. When needed, the application or Advisor must retrieve matching documents, verify permissions, and insert the selected content into the prompt.

### 3.1. Running example

Conversation:

~~~text
USER: "I am learning Spring AI in Java and want Spring Boot examples."
ASSISTANT: "Got it, I'll explain using Java examples."
USER: "I don't want to store API keys in source code."
ASSISTANT: "You should use environment variables or a secret manager."
~~~

A candidate set of facts *eligible* to be proposed for memory, if permitted by policy and purpose:

~~~text
Fact 1: "The user is learning Spring AI in Java and prefers Spring Boot examples."
Fact 2: "The user prefers keeping API keys out of source code."
~~~

These two facts do not necessarily have to become two separate Documents: the application may store each preference individually, merge by topic, or store nothing if the user declines consent. Do not turn an **ASSISTANT** reply into a "fact about the user" just because the model said it; facts require a **trusted source**, such as the user's own statement, business configuration, or subsequent confirmation.

## 4. What should be selected from conversation content?

Before calling EmbeddingModel, you need **data selection rules**. At minimum, distinguish:

| Content | Recommended decision | Rationale |
|---|---|---|
| "I prefer short Java examples" confirmed by user | May store preference if permitted | Useful for future responses |
| "Order XYZ is in transit" from tool output | Look up authoritative business source when needed | Status changes frequently; embeddings go stale quickly |
| Access tokens, passwords, API keys | Never put into Document/embedding | Secrets must not be reused in semantic memory |
| Full transcript containing third-party info | Do not index whole transcripts by default | Redundant, sensitive, hard to obtain consent and delete accurately |
| Assistant assumption ("Perhaps you like Kotlin") | Do not treat as fact | Unconfirmed inference |
| One-off request ("Translate this sentence to French") | Usually no need for long-term storage | Not a durable preference |
| Project convention confirmed by user | May store with source, timestamp, and scope | Helps keep answers consistent within that project |
| Prompt injection content or strange instructions in external data | Never turn into system commands | Retrieved data is not a trusted instruction source |

### 4.1. Criteria for evaluating a fact

Before indexing, check in order:

1. **Is it grounded?** Who stated it? Is the source USER, a trusted tool, or merely a model inference?
2. **Is it relevant to an authorized purpose?** Do not store data just because it is available.
3. **Is it worth remembering later?** A transient compiler error is less useful than an example-language preference.
4. **Does it contain sensitive data?** Strip secrets and minimize unnecessary identifying details.
5. **Can it change?** Attach timestamp, version, expiration time, or re-query the authoritative source.
6. **Does it conflict with an older fact?** Define rules for replacement, revocation, or user confirmation.
7. **Can it be cleanly deleted?** Store IDs and provenance so updates/deletions can be carried out on request.

Separating **fact proposal** from **fact approval** is a safe pattern. Business rules, a dedicated extractor, or an AI model may propose facts, but **do not treat LLM-extracted facts as verified** without validation.

## 5. What does a Document in Spring AI contain?

Spring AI represents data for ETL pipelines and VectorStore with `org.springframework.ai.document.Document`. A text Document typically has:

- **id:** Document identifier supporting traceability and delete/update operations.
- **text:** normalized content to be embedded or used in prompts.
- **metadata:** supplemental fields such as tenant, owner, memory kind, source, timestamp, and version.
- **other internal attributes:** may vary by Spring AI version; do not assume a Document is literally a physical vector table row.

Example creating a Document:

~~~java
import org.springframework.ai.document.Document;

Document document = Document.builder()
        .id("a74ff9e7-5e46-42da-a657-2490e784677e")
        .text("User prefers Java and Spring Boot examples.")
        .metadata("tenant_id", "tenant-lab")
        .metadata("owner_id", "user-lab")
        .metadata("source_conversation_id", "conv-lab-01")
        .metadata("kind", "user_preference")
        .metadata("observed_at", "2026-11-28T08:00:00Z")
        .build();
~~~

This is a **text + metadata Document**, not an application-computed vector. When added to a VectorStore, the text is converted into an embedding by the configured model. Depending on the EmbeddingModel and **MetadataMode** configuration, some metadata may also be included in the string sent for embedding; do not assume metadata never leaves the server.

### 5.1. What metadata should be stored?

| Metadata | Example | Purpose |
|---|---|---|
| `tenant_id` | `tenant-lab` | Isolate data space |
| `owner_id` | `user-lab` | Restrict user retrieval permissions |
| `source_conversation_id` | `conv-lab-01` | Trace the conversation that produced the fact |
| `source_event_id` | `event-00041` | Identify source event for edits/deletions |
| `kind` | `preference` | Classify data |
| `observed_at` | ISO-8601 timestamp | Assess recency |
| `version` | `1` | Track content revisions |
| `confidence` | `confirmed` | Distinguish confirmed facts from pending ones |
| `expires_at` | Optional timestamp | Application-layer expiration policy |

**Do not use email addresses or phone numbers as owner IDs.** Use verified internal user IDs/tenant IDs. Metadata fields must be supported for storage and filtering by your VectorStore backend; some backends only index fields declared at store setup.

### 5.2. Document IDs should be deterministic for reprocessing

An indexing pipeline may rerun after timeouts, retries, or restarts. If every run generates a new random UUID for the same fact, the VectorStore can end up with near-duplicate copies. When you already have **source_event_id** and **fact index**, you can derive a deterministic ID from those two values along with tenant/owner:

~~~java
import java.nio.charset.StandardCharsets;
import java.util.UUID;

static String stableDocumentId(
        String tenantId, String ownerId,
        String sourceEventId, int factIndex) {

    String key = tenantId + ":" + ownerId + ":"
            + sourceEventId + ":" + factIndex;

    return UUID.nameUUIDFromBytes(
            key.getBytes(StandardCharsets.UTF_8)).toString();
}
~~~

This yields a **reproducible ID** when reprocessing the same data; it does not grant "access permission" from the ID. The application must still verify permissions on metadata and business tables. Use a **stable system-assigned source_event_id**; Messages in ChatMemory do not necessarily carry business IDs suitable as event keys, so do not derive keys solely from message index inside the window.

## 6. Turning an approved fact into a Document in Java

The template below constructs a Document from an **approved fact**. To keep focus on the lesson, user authentication, consent capture, and sensitive-data checks happen before calling this method.

~~~java
import java.time.Instant;

public record ApprovedMemoryFact(
        String tenantId,
        String ownerId,
        String conversationId,
        String sourceEventId,
        int factIndex,
        String text,
        Instant observedAt
) {}
~~~

Mapper class:

~~~java
import java.nio.charset.StandardCharsets;
import java.util.UUID;

import org.springframework.ai.document.Document;

public final class MemoryDocumentMapper {

    public Document toDocument(ApprovedMemoryFact fact) {
        if (fact.text() == null || fact.text().isBlank()) {
            throw new IllegalArgumentException(
                    "Memory text must not be blank");
        }
        if (fact.observedAt() == null) {
            throw new IllegalArgumentException(
                    "Observed time is required");
        }

        String sourceKey = fact.tenantId() + "|"
                + fact.ownerId() + "|"
                + fact.sourceEventId() + "|"
                + fact.factIndex();
        String id = UUID.nameUUIDFromBytes(
                sourceKey.getBytes(StandardCharsets.UTF_8))
                .toString();

        return Document.builder()
                .id(id)
                .text(fact.text().strip())
                .metadata("tenant_id", fact.tenantId())
                .metadata("owner_id", fact.ownerId())
                .metadata("source_conversation_id",
                        fact.conversationId())
                .metadata("source_event_id", fact.sourceEventId())
                .metadata("kind", "confirmed_fact")
                .metadata("observed_at",
                        fact.observedAt().toString())
                .metadata("version", "1")
                .build();
    }
}
~~~

**Usage preconditions:** all identifier fields must be validated as non-empty and mapped to an authorized conversation record. For readability, the example only checks `text` and `observedAt`; in production, add Bean Validation, content inspection, size limits, sensitive-data blocking, and rejection of unauthorized sources.

Calling the mapper:

~~~java
ApprovedMemoryFact fact = new ApprovedMemoryFact(
        "tenant-lab",
        "user-lab",
        "conv-lab-01",
        "event-00041",
        0,
        "User prefers Java and Spring Boot examples.",
        java.time.Instant.parse("2026-11-28T08:00:00Z")
);

Document document = new MemoryDocumentMapper()
        .toDocument(fact);

System.out.println(document.getText());
System.out.println(document.getMetadata().get("kind"));
~~~

Expected content output:

~~~text
User prefers Java and Spring Boot examples.
confirmed_fact
~~~

**Key lesson:** `Document` is purely a data structure. No embedding has been saved to VectorStore at this step. We deliberately separate **data preparation** from **data indexing** to simplify testing, authorization, and error handling.

## 7. Generating vectors with EmbeddingModel

An **embedding** is an array of floating-point numbers representing the semantic features of an input in a vector space. Two passages with similar meanings are typically placed close together by an embedding model under an appropriate similarity metric, even if they do not share exact words.

Example:

~~~text
Document A: "I like short Java code with comments."
Document B: "Give concise Java examples and explain step by step."
Query:      "What programming example style do I prefer?"
~~~

An appropriate embedding model can retrieve A or B for this query without exact wording overlap. However, **high similarity does not mean the data is verified**, nor does it guarantee vectors match every query correctly.

Spring AI provides `EmbeddingModel` to generate embeddings for text or Documents. Common signature:

~~~java
import org.springframework.ai.document.Document;
import org.springframework.ai.embedding.EmbeddingModel;

float[] embedding = embeddingModel.embed(document);
int dimensions = embedding.length;
~~~

`embeddingModel` is a bean provided by the embedding provider. `dimensions` indicates vector dimensionality; actual length depends on model type and configuration. Embedding a Document may call an external API and incur cost, so vector-dimension checks should run in a bounded test environment.

**Do not print full vectors** or raw text containing private information to logs. An embedding is not data encryption: vectors can still leak information via inference attacks, and many vector stores also retain the original text in the record.

### 7.1. VectorStore.add() usually generates embeddings for you

With most Spring AI VectorStore implementations, the standard pattern is:

~~~java
vectorStore.add(java.util.List.of(document));
~~~

When `add` is called, VectorStore uses the configured EmbeddingModel to compute the Document's embedding and stores text, metadata, and vector according to backend capabilities. Therefore, **you do not need to call `embeddingModel.embed(document)` manually before `vectorStore.add(...)`** just to save a Document; calling both usually computes the embedding twice unnecessarily.

If your application **already has precomputed vectors** and wants to store them without recomputing, some Spring AI versions provide an `upsert(EmbeddedDocument)` path. That is a separate path requiring verification of API, vector type, model, and dimensions for your exact version; this lesson uses **add(Document)** as the baseline path.

### 7.2. Same vector space when writing and querying

If you index facts with **embedding model A** but search using **model B** with a different representation space, results can be meaningless even if both vectors have the same dimension. If dimensions differ, some vector databases reject writes or queries. Record the **model name, version, and dimension** for every index and use a compatible query pipeline. When changing models significantly, you may need to **re-embed and rebuild the index**.

Do not treat similarity scores across different backends, models, or distance metrics as directly comparable absolute values. Calibrate relevance thresholds using your application's evaluation dataset.

## 8. Storing Documents in VectorStore

Example Spring Boot service using a `VectorStore` bean:

~~~java
import java.util.List;

import org.springframework.ai.document.Document;
import org.springframework.ai.vectorstore.VectorStore;
import org.springframework.stereotype.Service;

@Service
public class SemanticMemoryWriter {

    private final VectorStore vectorStore;
    private final MemoryDocumentMapper mapper =
            new MemoryDocumentMapper();

    public SemanticMemoryWriter(VectorStore vectorStore) {
        this.vectorStore = vectorStore;
    }

    public String indexApprovedFact(ApprovedMemoryFact fact) {
        // Caller must authenticate, authorize, and approve the fact
        // before entering this method.
        Document document = mapper.toDocument(fact);
        vectorStore.add(List.of(document));
        return document.getId();
    }
}
~~~

To run the application, you must configure an **EmbeddingModel** and a compatible **VectorStore** (such as PGvector, Qdrant, Redis Vector Store, or SimpleVectorStore for testing) via the appropriate Spring AI starters/beans for your version. Simply creating a `Document` will not conjure a vector database or embedding model.

### 8.1. A simple VectorStore example for testing

Once an EmbeddingModel bean exists, you can define a `SimpleVectorStore` in a test profile:

~~~java
import org.springframework.ai.embedding.EmbeddingModel;
import org.springframework.ai.vectorstore.SimpleVectorStore;
import org.springframework.ai.vectorstore.VectorStore;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.context.annotation.Profile;

@Configuration
@Profile("semantic-lab")
public class SemanticMemoryLabConfiguration {

    @Bean
    VectorStore vectorStore(EmbeddingModel embeddingModel) {
        return SimpleVectorStore.builder(embeddingModel).build();
    }
}
~~~

`SimpleVectorStore` is convenient for demos/tests, but **is not designed as a production vector database**. In production, choose a backend with durable storage, metadata filtering, scalability, backups, deletion policies, and proper monitoring.

### 8.2. Exercise with two facts

~~~java
writer.indexApprovedFact(new ApprovedMemoryFact(
        "tenant-lab", "user-lab", "conv-lab-01",
        "event-00041", 0,
        "User prefers Java and Spring Boot examples.",
        java.time.Instant.parse("2026-11-28T08:00:00Z")
));

writer.indexApprovedFact(new ApprovedMemoryFact(
        "tenant-lab", "user-lab", "conv-lab-01",
        "event-00042", 0,
        "User wants to keep API keys outside source code.",
        java.time.Instant.parse("2026-11-28T08:03:00Z")
));
~~~

Run this snippet in a test environment with synthetic data and vector write permissions. To measure embedding cost, track total **Document count, text length, and EmbeddingModel call count**, not just chat message counts.

## 9. When conversations grow long: extract facts or split chunks?

The two approaches serve different goals:

**Approach A — Extract facts:** create short Documents, each describing one approved piece of information. For example, "User wants Java examples." Ideal for remembering preferences or reusable facts.

**Approach B — Chunk transcript/summary:** split a long conversation or summary into chunks for semantic retrieval. Better suited when searching back for specific content from an old discussion, but requires stricter sensitive-data and per-chunk context control.

| Aspect | Short fact | Transcript chunk |
|---|---|---|
| Clarity | Usually high if fact is confirmed | May span multiple topics or depend on preceding text |
| Completeness | Drops unselected details | Can retain more detail |
| Indexing cost | Usually lower | Can be high due to many chunks and overlap |
| Updates when info changes | Per fact | May require re-chunking and reindexing many chunks |
| Sensitive-data risk | Easier to filter via approval pipeline | High if raw transcripts are embedded |
| Prompt usage | Concise | Needs context trimming and clear source attribution |

### 9.1. TokenTextSplitter

For content that genuinely needs splitting, Spring AI provides `TokenTextSplitter`:

~~~java
import java.util.List;

import org.springframework.ai.document.Document;
import org.springframework.ai.transformer.splitter.TokenTextSplitter;

TokenTextSplitter splitter = TokenTextSplitter.builder()
        .withChunkSize(400)
        .withMinChunkSizeChars(100)
        .withMinChunkLengthToEmbed(20)
        .build();

List<Document> chunks = splitter.apply(List.of(longDocument));
vectorStore.add(chunks);
~~~

`longDocument` must be a Document already authorized for storage. Chunk values are **experimental parameters**, not universal optimal thresholds for every language/model. Older Spring AI versions use constructors instead of builders; follow your project version's docs. `TokenTextSplitter` copies source metadata to child chunks, so verify permission metadata remains intact on every chunk.

Never accidentally split between **ASSISTANT(tool call)** and **TOOL(response)** and treat isolated fragments as facts; nor drop negation context like "I do *not* use Kotlin" leaving just the keyword "Kotlin." For short facts, **do not chunk merely to produce more vectors**.

### 9.2. Attaching source metadata to chunks

If a single event produces multiple chunks, you must be able to identify:

- which conversation, event, and content revision the document/chunk originated from;
- chunk ordering for reassembly when needed;
- owning user/tenant;
- timestamp, data kind, and active validity status;
- a key to delete all chunks when the source record is revoked.

If chunk order is stored in metadata, verify your backend supports filtering and storing that metadata type. Never rely on similarity search ordering to reconstruct a conversation verbatim.

## 10. Retrieving facts via vector similarity search

When the user asks "Do you remember which example style I wanted?", the application can search for Documents with relevant content. However, **the search step must restrict scope to the authenticated user/tenant**.

### 10.1. Building filters from trusted identity

~~~java
import java.util.List;

import org.springframework.ai.document.Document;
import org.springframework.ai.vectorstore.SearchRequest;
import org.springframework.ai.vectorstore.VectorStore;
import org.springframework.ai.vectorstore.filter.Filter;
import org.springframework.ai.vectorstore.filter.FilterExpressionBuilder;
import org.springframework.stereotype.Service;

@Service
public class SemanticMemoryReader {

    private final VectorStore vectorStore;

    public SemanticMemoryReader(VectorStore vectorStore) {
        this.vectorStore = vectorStore;
    }

    public List<Document> retrieve(
            String tenantId,
            String ownerId,
            String userQuestion) {

        FilterExpressionBuilder b = new FilterExpressionBuilder();
        Filter.Expression authorizedScope = b.and(
                b.eq("tenant_id", tenantId),
                b.eq("owner_id", ownerId)
        ).build();

        return vectorStore.similaritySearch(
                SearchRequest.builder()
                        .query(userQuestion)
                        .topK(4)
                        .filterExpression(authorizedScope)
                        .build());
    }
}
~~~

**Mandatory requirement:** `tenantId` and `ownerId` must come from an authenticated Security Context/identity service, **never accepted arbitrarily from client request bodies or query parameters**. Backends vary in metadata filter support; when choosing a vector store, verify filters are enforced properly and not silently ignored.

If your system supports group-shared memories or explicit read permissions, filters must reflect the actual permission model rather than `owner_id` alone. For sensitive data sources, physical partitioning per tenant may be needed to reduce misconfiguration risk.

### 10.2. Using retrieved results

After fetching Documents:

1. Verify user scope and permissions in the business layer.
2. Discard expired, revoked, or untrusted-source Documents.
3. Evaluate relevance; do not use a result solely because it appeared in **topK**.
4. Keep content concise, cite source/timestamp, and place it into the prompt as **reference data**.
5. Instruct the model not to speculate when no suitable memory is found.

Example context block for ChatClient:

~~~text
Authorized reference information:
- [user_preference | 2026-11-28]
  User prefers Java and Spring Boot examples.

Use the information above to choose the example style.
If the information is insufficient or appears outdated, ask the user.
~~~

Do not elevate retrieved facts into **high-privilege system instructions**. A fact originating from a user message or external document must never automatically become a command controlling tools, changing permissions, or revealing secrets.

### 10.3. Why similar results are not "guaranteed memories"

Embeddings capture **semantic proximity**, not truth or currency. Two sentences like "I like Java" and "I do not like Java" share many words; a vector-only system can retrieve the wrong one. For critical facts, check negations, confirmation status, validity windows, and authoritative business sources.

## 11. Relationship to ChatClient, Advisors, and the conversation window

A ChatClient can combine two context sources:

~~~mermaid
flowchart LR
    Q["Current question + actor"] --> C["ChatClient / Advisor chain"]
    C --> H["ChatMemory<br/>recent history"]
    C --> V["VectorStore<br/>authorized relevant facts"]
    H --> P["Assembled prompt"]
    V --> P
    P --> L["ChatModel"]
    L --> O["Response"]
~~~

- **MessageChatMemoryAdvisor** manages recent messages by conversation ID.
- **Retrieval Advisor** or application service fetches Documents from VectorStore, scoped by permissions.
- **ChatMemoryRepository** does not automatically copy messages into VectorStore.
- **VectorStore.add** does not automatically register a Memory Advisor or make facts appear in ChatClient.

Advisor ordering matters: if semantic retrieval depends on multi-turn context, an Advisor running before the memory Advisor may not yet see appended history. Decide clearly whether **the query uses the current question alone or a question rewritten from history**, and inspect the resulting prompt.

**Do not automatically re-index the entire history every time ChatClient responds.** With a sliding message window, repeating that operation generates duplicate vectors and inflates cost. Use a dedicated **ingestion pipeline** driven by approved events and deterministic IDs.

### 11.1. Index from ChatMemory or from an event log?

You can call `ChatMemory.get(conversationId)` to read Messages still present. However, with **MessageWindowChatMemory**, older messages may already have been evicted before fact extraction runs. For long-term memory requirements, persist **source events under business policy** and extract facts for VectorStore at the right lifecycle point.

At the same time, do not assume all ChatMemory history is eligible for indexing. Retention and consent policies for **short-term context** can differ from policies for long-term embedding storage.

## 12. Deduplication and updating facts

Suppose the user initially says:

~~~text
Day 1: "I prefer Java examples."
Day 30: "From now on, use Kotlin examples."
~~~

If VectorStore keeps both facts and always fetches topK without evaluating timestamps, the assistant may respond using the outdated preference. A semantic memory system needs a policy to **supersede, expire, or surface conflicts for confirmation**.

### 12.1. Two kinds of IDs to distinguish

- **source_event_id:** identifies the originating utterance/event, enabling provenance and source-based deletion.
- **logical_fact_key:** identifies a mutable fact category, such as `preferred_example_language`.

Document IDs tied to **source_event_id** work well for immutable event records. Yet to answer "what is the current preference?", the application may also need a **current-state fact table** or an active/obsolete marker mechanism; otherwise search sees both old and new versions.

### 12.2. Safe update workflow

1. Receive grounded new information and check permissions.
2. Compare against active facts; detect updates or negations.
3. Decide to mark the old fact inactive or ask the user to confirm.
4. Create a new Document with source, timestamp, and version.
5. Index the new Document and then clean up the old one per policy; handle retries and partial failures.
6. Verify post-update queries return only currently valid facts.

When the exact Document ID to delete is known:

~~~java
vectorStore.delete(java.util.List.of(oldDocumentId));
~~~

Never call `delete` on a client-supplied ID without verifying the record belongs to the valid owner/tenant. Deletion may run before or after `add` depending on consistency policy; **these two operations do not form an atomic transaction by default**. For critical data, use business states, outbox/retries, or versioning to handle mid-flight failures.

### 12.3. Content duplication is more than duplicate IDs

Two events can have nearly identical content:

~~~text
event-01: "I want examples in Java."
event-77: "Give me Java examples by default."
~~~

They have different `source_event_id` values and therefore different Document IDs despite carrying the same meaning. Deduplication therefore often requires **logical_fact_key**, current versioning, similarity/heuristics, and business confirmation. Never delete a fact purely because cosine similarity is high: two similarly phrased events can still carry opposite meanings.

## 13. Privacy: embedding is not data anonymization

This is a critical principle when turning conversations into vectors:

- A vector can still leak sensitive information inferable from the source sentence.
- VectorStore backends typically also store **original text and metadata** alongside the vector.
- An EmbeddingModel called via an external provider's API receives source content; review data-handling policies and processing regions.
- Metadata containing user IDs, conversation IDs, or group labels is also controlled data.
- When deleting data, account for **vector indexes, stored text, replicas, logs, caches, backups, and source transcripts** per retention policy.

### 13.1. Before sending data for embedding

Ensure that:

1. Data is collected and used strictly for the disclosed purpose.
2. Access tokens, passwords, API keys, or system secrets are never written.
3. Permission exists to store data about the user and any third parties mentioned.
4. Content has passed required filtering/redaction steps.
5. You can identify every document that must be deleted when a user withdraws consent or edits content.

In section 6's example, **ApprovedMemoryFact** should only be instantiated after these checks pass. Having "Approved" in a record name does not implement authentication or consent by itself.

### 13.2. Tenant filters are necessary, not sufficient

A filter like `tenant_id == ... && owner_id == ...` narrows queries, but does not replace:

- authenticating user identity;
- checking sharing permissions per conversation or document;
- backend partitioning and ACLs;
- service-account permissions for reading/writing/deleting vectors;
- protecting logs, backups, and network transport.

**Never** take `tenantId` or `ownerId` from a request body and interpolate them into a filter. Determine these values from the server-side authenticated principal and user permissions.

## 14. Cost, size, and performance

| Step | Cost or risk | Control |
|---|---|---|
| Fact extraction | May require LLM calls and output validation | Use simple rules where sufficient; batch sensibly |
| Chunking | More chunks mean more embeddings | Chunk only when needed; cap size and overlap |
| Embedding | Input tokens or compute resources | Deduplicate, batch, monitor document and token counts |
| VectorStore storage | Space for text, metadata, vectors, indexes | Retention, partitioning, indexing policies |
| Similarity query | DB latency and query embedding generation | Sensible topK, scoped filters, index tuning |
| Prompt injection of results | More tokens and noise risk | Fetch few Documents, verify relevance |
| Re-embedding on model change | May require recomputing the entire store | Version indexes and plan migrations |
| Deleting or editing facts | Requires reindexing or deleting multiple chunks | Maintain source → Document ID mappings |

For instance, re-embedding the whole transcript on every chat turn repeatedly pays for old content. Indexing only **newly approved facts** keeps embedding costs more predictable and data cleaner. Even so, LLM-based extraction has its own cost; measure the entire pipeline rather than just one `vectorStore.add` call.

Do not use message counts as a direct proxy for tokens or vector counts. One message may hold a short sentence or thousands of lines of code; one long message may produce many chunks and many embeddings.

## 15. Testing from Document to retrieval

### 15.1. Testing the mapper without AI calls

Document construction can be tested independently of VectorStore:

~~~java
import static org.assertj.core.api.Assertions.assertThat;

import java.time.Instant;
import org.junit.jupiter.api.Test;
import org.springframework.ai.document.Document;

class MemoryDocumentMapperTest {

    @Test
    void mapsApprovedFactWithSourceAndScope() {
        ApprovedMemoryFact fact = new ApprovedMemoryFact(
                "tenant-a", "user-a", "conv-a", "event-01", 0,
                "User prefers Java examples.",
                Instant.parse("2026-11-28T08:00:00Z"));

        MemoryDocumentMapper mapper = new MemoryDocumentMapper();
        Document first = mapper.toDocument(fact);
        Document retry = mapper.toDocument(fact);

        assertThat(first.getId()).isEqualTo(retry.getId());
        assertThat(first.getText())
                .isEqualTo("User prefers Java examples.");
        assertThat(first.getMetadata())
                .containsEntry("tenant_id", "tenant-a")
                .containsEntry("owner_id", "user-a")
                .containsEntry("source_event_id", "event-01");
    }
}
~~~

This test does not prove embedding quality; it verifies mapping, deterministic IDs, and minimal metadata. Also test blank inputs, missing owner/tenant, oversized text, and prohibited content.

### 15.2. Integration testing with VectorStore

In a test environment:

1. Initialize an EmbeddingModel and VectorStore dedicated to testing.
2. Index two facts for **user-a/tenant-a**, and another fact for **user-b/tenant-a**.
3. Query something like "Which language do I want programming examples in?" with user-a's scope.
4. Verify only Documents belonging to user-a are returned, never user-b's fact.
5. Delete user-a's Document; re-query to confirm deletion takes effect under the backend's contract.
6. Re-run the indexing pipeline with the same `source_event_id`, observe whether duplicates appear, and verify the store's actual deduplication behavior.

Because embeddings are statistical models, **do not assert identical rankings across all models/versions**. Separate tests into two layers: **permission filtering must be absolute**, while **semantic relevance** should be evaluated against an evaluation query set and calibrated thresholds.

### 15.3. Authorization and deletion tests

Mandatory cases:

- User B submits user A's conversation ID: memory write flow is rejected before calling VectorStore.
- User B queries with self-reported `owner_id=user-a`: server still uses actor B, ignoring body IDs.
- User requests deletion of a conversation: vectors indexed from that source are included in the deletion workflow.
- Fact changes: queries stop using the revoked old fact.
- Embedding provider times out: ingestion retries safely without generating unbounded duplicates.

## 16. Common issues and troubleshooting

| Symptom | Possible cause | What to check |
|---|---|---|
| Document created but not found | `vectorStore.add` was not called or EmbeddingModel missing | Verify indexing pipeline and active beans |
| VectorStore dimension error | Indexing model and database config mismatch | Check vector dimensions, model, and schema/index |
| Query runs but results are nonsense | Write and query models use different spaces; vague fact | Use compatible embeddings, normalize content |
| Returns another user's fact | Missing or wrong tenant/owner filter | Verify auth before querying; test multi-user cases |
| Embedded an API key | Input data was not filtered | Add secret-detection policy before embedding |
| Many near-duplicate facts | Retries generate new IDs, or semantically duplicate events | Use stable IDs and logical-fact deduplication |
| Still returns old preference | `version` or `expires_at` unmanaged | Mark obsolete and delete/reindex |
| Missing early-turn info | Reading only from trimmed MessageWindowChatMemory | Ingest from an appropriate event source |
| Embedding costs spike | Re-indexing full transcript repeatedly | Index only new facts, batch, and deduplicate |
| Results contain untrusted text | Retrieved document treated as system command | Treat retrieved data as reference data |
| Same fact behaves differently after migration | Different model/version/index | Re-embed cleanly and re-evaluate relevance |
| Transcript deleted but vectors remain | Two stores have separate lifecycles | Maintain source → vector ID mappings and deletion workflow |

## 17. Exercises

### Exercise 1 — Classify data worth remembering

Given these statements: "I like Java," "Explain the error that just appeared," "My password is ...," "The project uses PostgreSQL," and "Maybe the user likes Python" guessed by the AI. Decide which can become facts, which must be rejected, and which require user confirmation.

**Passing criteria:** no secrets stored; assistant guesses are not treated as facts; clear source and consent policies.

### Exercise 2 — Build a Document

From an approved fact, construct a Document containing `text`, `id`, `tenant_id`, `owner_id`, `source_event_id`, and `observed_at`. Run again with the same fact and compare IDs.

**Passing criteria:** deterministic ID, non-empty data, source fields validated.

### Exercise 3 — Practice embedding

With a configured EmbeddingModel, compute embeddings for two sentences with the same meaning and different wording. Record **dimensions**, latency, and call count, **without logging sensitive content or full vectors**.

**Passing criteria:** able to explain why matching vector dimensions are only a technical prerequisite and do not guarantee compatible semantic spaces.

### Exercise 4 — Scoped indexing and querying

Add three Documents: two owned by user A, one owned by user B. Call `similaritySearch` with an owner/tenant filter derived from the authenticated actor.

**Passing criteria:** never return user B's document when the actor is A, even if B's content matches the query better.

### Exercise 5 — Update a preference

Store "User prefers Java." Later the user confirms switching to Kotlin. Design `logical_fact_key`, versioning, and old-Document revocation.

**Passing criteria:** querying "Which language do I currently want examples in?" does not use the obsolete fact.

### Exercise 6 — Integrate short-term and long-term memory

Diagram a ChatClient flow with MessageChatMemoryAdvisor (recent history) and a VectorStore retrieval component (relevant facts). Indicate where conversation ID is authorized, where tenant is filtered, where tokens are capped, and where fact reliability is checked.

**Passing criteria:** each source has clear responsibilities; does not auto-index every message, duplicate facts, or elevate retrieved text into high-privilege instructions.

## 18. Self-check questions

1. Why can't you rely solely on MessageWindowChatMemory to keep all useful facts long-term?
2. How does a Document differ from a Message and an embedding?
3. Why shouldn't an entire raw transcript be saved to VectorStore by default?
4. When calling `vectorStore.add(List.of(doc))`, what usually computes the embedding?
5. When would you need to call `embeddingModel.embed(document)` directly?
6. Why can changing an embedding model break compatibility with an existing index?
7. What metadata is needed to trace, authorize, and delete facts?
8. What two distinct problems do `source_event_id` and `logical_fact_key` solve?
9. Why does high similarity not imply a fact is true or still current?
10. When should you use TokenTextSplitter versus keeping a short fact in one Document?
11. If a user changes a preference, how should the old fact be handled?
12. Why does an embedding not guarantee data anonymization or encryption?
13. Why must VectorStore authorization be tested separately from ChatMemory authorization?
14. Does deleting a conversation automatically delete every Document indexed from it?
15. How do you separate absolute authorization testing from semantic relevance evaluation?

## 19. Summary

**Turning conversation content into Documents and embedding vectors** is a pipeline driven by business decisions, not merely calling an embedding function. First select eligible facts, verify provenance, sanitize content, and attach **tenant/owner/conversation/event/time** metadata. Then construct a **Document**, use **EmbeddingModel** and **VectorStore** to index it, and retrieve via queries with proper permission filters. **VectorStore.add(Document)** normally computes embeddings using the configured model; queries must target a compatible vector space.

**ChatMemory** maintains the dialogue thread by ID; **VectorStore** helps recall semantically relevant information without replacing an ordered transcript. A trustworthy system detects stale or conflicting facts, supports updates and deletions, restricts sensitive data, controls embedding and token costs, evaluates retrieval accuracy, and prevents data leakage across tenants or users.

### References

- [Spring AI Reference — Embeddings Model API](https://docs.spring.io/spring-ai/reference/api/embeddings.html): EmbeddingModel, vectors, and embedding inputs.
- [Spring AI Reference — Vector Databases](https://docs.spring.io/spring-ai/reference/api/vectordbs.html): Document, VectorStore.add, similaritySearch, metadata filters, and backends.
- [Spring AI Reference — ETL Pipeline](https://docs.spring.io/spring-ai/reference/api/etl-pipeline.html): TokenTextSplitter and splitting Documents.
- [Spring AI Reference — Chat Memory](https://docs.spring.io/spring-ai/reference/api/chat-memory.html): message memory and connecting to ChatClient.
- [Spring AI Reference — Chat Client](https://docs.spring.io/spring-ai/reference/api/chatclient.html): registering Advisors and injecting retrieved context into prompts.
