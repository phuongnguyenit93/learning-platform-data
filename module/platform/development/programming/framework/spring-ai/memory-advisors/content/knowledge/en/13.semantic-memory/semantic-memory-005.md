# Choosing an Embedding Model Compatible with Your Vector Store in Spring AI

## 1. Why is choosing an embedding model a memory architecture decision?

A learning assistant built with Spring AI typically keeps several recent Q&A turns in `ChatMemory`. When a conversation spans hundreds of turns, `MessageWindowChatMemory` may evict older messages to save context. Still, a learner can ask:

> "Which database did I pick for the project last week? Remind me why."

If the fact "chose PostgreSQL because infrastructure already exists and JDBC is desired" fell outside the window, the application can store a **semantic memory item** and retrieve it when needed. The typical flow is:

1. Select information permitted to be remembered, such as a decision confirmed by the user.
2. Generate a vector representation using an **embedding model**.
3. Store the vector together with content, source, conversation identifier, and access metadata in a **Vector Store**.
4. When a new question arrives, use a **compatible** embedding model to represent the query.
5. Search for nearby vectors under the configured metric and filter by access permissions.
6. Select relevant facts to add to the prompt alongside short-term history from `ChatMemory`.

If the embedding model produces 1,024-dimensional vectors while the vector store collection is configured for 768 dimensions, inserts or searches can fail. Worse still, even if two models both produce 768 dimensions, they can inhabit **two different semantic spaces**, causing search to return wrong results without throwing any error.

This lesson belongs to the **Semantic Memory** chapter in the **SPRING_AI_MEMORY_ADVISORS** module, which covers managing conversation history via `ChatMemory`, `ChatMemoryRepository`, and `ChatClient` Advisors, while using a Vector Store for long-term memory and controlling privacy, cost, and consistency.

**Lesson goal:** choose an embedding model suited to your data, Vietnamese-language requirements, and vector store configuration; keep the **write memory → retrieve memory** flow compatible across the deployment lifecycle.

### After this lesson, you will be able to

- Explain why **matching dimensionality** is necessary but insufficient for two embedding models to be compatible.
- Verify dimensions, metrics, vector types, normalization, text segmentation, and Vietnamese language support.
- Connect `EmbeddingModel` with `VectorStore` in Spring AI and test writes and retrieval.
- Define selection criteria among multilingual models, domain-specific models, self-hosted models, and API-based embedding services.
- Design metadata to partition data by user/tenant/conversation and support memory deletion.
- Plan model/dimension migrations using re-embedding, a new index, quality comparison, and controlled cutover.

## 2. Distinguishing ChatMemory, embeddings, and Vector Store

These components solve distinct problems:

| Component | What question does it answer? | Primary data | Limitations |
| --- | --- | --- | --- |
| `ChatMemory` / `ChatMemoryRepository` | "Which messages are still kept for this conversation?" | `UserMessage`, `AssistantMessage`, and other messages by `conversationId` | May limit window size; does not search by meaning |
| `EmbeddingModel` | "What numeric vector represents this text?" | Floating-point array with a defined dimension and representation space | Not a memory store; does not persist vectors or enforce access control |
| `VectorStore` | "Which indexed passages are semantically close to this query?" | Vectors + documents/text + metadata + index | Has no intrinsic conversation order; does not guarantee factual truth |
| Memory/Retrieval Advisor | "What information should be injected into this ChatClient call?" | Request, context, selected memories | Cannot fix model/index misconfigurations or replace authorization checks |

System view:

```mermaid
flowchart LR
    U[User asks] --> C[ChatClient]
    C --> M[Memory Advisor]
    M <--> H[(ChatMemoryRepository)]
    C --> R[Semantic retrieval]
    R --> E[EmbeddingModel: query]
    E --> V[(Vector Store)]
    V --> R
    R --> P[Select memory by relevance & permissions]
    M --> P
    P --> L[ChatModel]
    L --> O[Assistant response]
```

This diagram illustrates **logical roles**, not that every component integrates automatically just by adding a dependency. `ChatMemory.CONVERSATION_ID` is the history read/write key inside a Memory Advisor; passing that key **does not automatically make Vector Store filter by conversation ID**. Semantic memory filtering must be wired explicitly.

## 3. What is an embedding and why is consistency required?

An embedding model maps a passage of text into a vector in numeric space:

```text
"User chose PostgreSQL for the chatbot"
                   |
              EmbeddingModel
                   |
        [0.12, -0.08, ..., 0.34]
                   |
          Vector Store + metadata
```

Two semantically close sentences can receive relatively close vectors when the model is trained and used properly:

```text
Memory: "I chose PostgreSQL to store history."
Query:  "Which database did I decide to use earlier?"
```

Matching is not simple keyword overlap. The model encodes meaning based on training data and input preprocessing rules. Consequently, retrieval can still err—especially when text is too brief, lacks context, or contains conflicting events.

### Two types of compatibility

**Structural compatibility:** Vectors must satisfy store and index constraints, such as matching dimension, data type, length limits, and supported metric.

**Semantic compatibility:** Document vectors at write time and query vectors at search time must live in the **same compatible representation space**; preprocessing pipelines and model usage must stay consistent. Two vectors with the same dimension produced by two unrelated models **do not automatically become comparable**.

Here is the core rule: **same vector dimension does not mean same semantic meaning**.

## 4. Compatibility contract between embedding model and vector store

Before creating a collection/index, write down an "embedding contract" covering:

| Attribute | What to verify | What happens if mismatched |
| --- | --- | --- |
| `modelId` / model name | Same model used for writing and searching | Mixes embedding spaces, degrades quality or returns nonsense |
| `modelVersion` / revision | Fixed checkpoint, deployment, or configuration | Silent model updates leave old data inconsistent |
| `dimension` | Output `float[]` length | Store/index rejects vectors or queries fail to match |
| Vector data type | Float32/float16 or store-supported type | Precision loss, serialization errors, or index failures |
| Similarity/distance metric | Cosine, dot product, or Euclidean matching model and store | Unexpected result ranking |
| Normalization | Whether model/app normalizes vectors | Dot product is length-sensitive if unnormalized |
| Input preprocessing | Unicode, whitespace, normalization, masking | Similar text can embed noticeably differently |
| Chunking strategy | Size, overlap, fact boundaries | Memory items get split and lose key context |
| Query/document modes | Are separate retrieval modes/prefixes used? | Queries and documents fail to match expected model format |
| Language | Does it represent natural Vietnamese well? | Low recall on accented, unaccented, or paraphrased queries |
| Metadata/ACL | Tenant, user, source, timestamp, permissions | Out-of-scope retrieval or inability to delete data |
| Index settings | Dimension, metric, ANN algorithm, filter indexes | Schema mismatch, unstable performance, or poor recall |

Store this contract alongside your **pipeline deployment** and tag stored records with the embedding/index version. It need not be an internal Spring AI field; it is operational and domain metadata managed by your application.

## 5. Embedding dimensionality: the first check

An embedding model might output vectors of 384, 768, 1,024, 1,536, or other lengths depending on the model and options. These numbers are **examples only**, not universal defaults across providers.

Suppose a vector store is created with dimension 768:

```text
Stored document embedding:  [768 numbers]
Query embedding:            [768 numbers]  -> satisfies dimension constraint

Query embedding:           [1024 numbers]  -> wrong dimension, incompatible with index
```

Some providers allow configuring reduced dimensions. In that case, the **actual configured dimension**—not merely the model name—must be verified.

### 5.1. Measuring directly with Spring AI EmbeddingModel

In Spring AI, `EmbeddingModel` abstracts embedding generation. You can inspect the output vector length directly:

```java
import org.springframework.ai.embedding.EmbeddingModel;

class EmbeddingDimensionProbe {

    private final EmbeddingModel embeddingModel;

    EmbeddingDimensionProbe(EmbeddingModel embeddingModel) {
        this.embeddingModel = embeddingModel;
    }

    int inspect() {
        float[] vector = embeddingModel.embed(
                "I want to use PostgreSQL for conversation memory."
        );

        if (vector == null || vector.length == 0) {
            throw new IllegalStateException("Empty embedding result");
        }

        for (float value : vector) {
            if (!Float.isFinite(value)) {
                throw new IllegalStateException("Non-finite embedding value");
            }
        }

        return vector.length;
    }
}
```

This snippet illustrates `EmbeddingModel.embed(String)` commonly found across supported Spring AI APIs. **Do not hard-code a dimension from the model name when you can measure and verify the running configuration.** The measured dimension must match the initialized vector index schema.

### 5.2. Where should checks run?

- **At startup or deployment:** verify dimension against index configuration (if the vector database exposes a schema API).
- **Before bulk ingestion:** generate a test embedding, check length, data limits, and write capability.
- **Before production queries:** verify the query model matches the expected model/version rather than an unintended auto-configured bean.
- **During upgrades:** re-check dimensions after changing providers, options, or checkpoints.

On mismatch, the application should **fail fast** with a clear error rather than silently switching models, since retrieval can return wrong results without raising technical exceptions.

## 6. Matching dimensions is still not enough: the semantic space must match

Consider `Model-A` and `Model-B`, both outputting 768 elements:

```text
Model-A("PostgreSQL") -> [a1, a2, ..., a768]
Model-B("PostgreSQL") -> [b1, b2, ..., b768]
```

Despite identical dimensions, the coordinate axes and what each dimension encodes can be learned differently. A vector store merely computes arithmetic over number arrays; it **does not know** two vectors came from incompatible spaces.

| Document indexed with | Query embedded with | Assessment |
| --- | --- | --- |
| Model-A, revision 1 | Model-A, revision 1, same settings | Valid baseline |
| Model-A, revision 1 | Model-B, same dimension | Do not mix; must prove shared space |
| Model-A, revision 1 | Model-A, revision 2 | Must evaluate compatibility; usually plan re-embedding |
| Model with `document` mode | Same model with `query` mode per provider docs | Can be a designed-compatible pair |
| Two different models designed by provider as dual-encoder pair | Corresponding query model | Can fit if documented and passing tests |

**Valid exception:** some retrieval systems use separate encoders for documents and queries trained so outputs remain comparable. Never extrapolate from that to assume **any two same-dimension models are compatible**. Rely on provider guidance and empirical testing.

### Is "same model name" enough?

Not necessarily. Pin the revision or deployment ID where available, along with embedding options, tokenizer/preprocessing, and dimension. If an external service can update the model behind an alias, assess drift risk and build monitoring.

## 7. Choosing a similarity metric: cosine, dot product, or Euclidean?

Vector Stores typically let you select how proximity is measured:

| Metric | Intuitive meaning | When to consider |
| --- | --- | --- |
| **Cosine similarity** | Compares the angle between two vectors; less sensitive to vector magnitude | Common for text representations and semantic search |
| **Dot product / inner product** | Scalar product; influenced by both direction **and magnitude** | When the model is designed/optimized for inner product |
| **Euclidean (L2) distance** | Geometric distance between two points | When the model/index is evaluated with Euclidean distance |

For vectors `u` and `v`, cosine similarity:

\[
\cos(u,v)=\frac{u\cdot v}{\|u\|_2\|v\|_2}
\]

Dot product:

\[
u\cdot v=\sum_{i=1}^{d}u_i v_i
\]

Euclidean distance:

\[
\|u-v\|_2=\sqrt{\sum_{i=1}^{d}(u_i-v_i)^2}
\]

When vectors are **unit-normalized to length 1**, dot product equals cosine similarity, and L2 distance varies monotonically with cosine for normalized pairs. When vectors are **unnormalized**, however, different metrics can produce different rankings.

### Practical notes for Spring AI

- Never choose a metric merely because it is the database's convenient default.
- Read metric and normalization recommendations from the model/provider.
- Verify the vector store created its index with the chosen metric.
- Evaluate the metric on your application's real query set rather than generalizing from a two-sentence toy example.
- Providers and vector stores return "scores" under varying conventions (higher similarity is better vs. lower distance is better); never carry over a fixed threshold across backends without verifying score semantics.

`similarityThreshold` in the retrieval layer must be calibrated against how your backend computes scores and your actual score distribution. "0.8" is not a universal quality cutoff for every model.

## 8. Choosing a model capable of Vietnamese and your data's language

An assistant serving Vietnamese learners may encounter many ways of expressing the same intent:

```text
"Đã chọn cơ sở dữ liệu nào?"
"Trước đó mình quyết định xài DB gì?"
"Database của chatbot hôm trước là gì?"
"db luu lich su hoi thoai la cai nao?"
```

An embedding model strong only on English may poorly retrieve natural Vietnamese, abbreviations, unaccented queries, or English–Vietnamese code-mixed phrasing.

### Language evaluation criteria

1. **Vietnamese coverage:** does it handle long sentences, accented text, unaccented text, regional terms, and abbreviations?
2. **Cross-lingual retrieval:** can a Vietnamese query retrieve an English source and vice versa when needed?
3. **Technical terminology:** are pairs like `ChatMemory`, `ChatMemoryRepository`, and `VectorStore` distinguished accurately?
4. **Proper names and identifiers:** embeddings can be imprecise for IDs, software versions, or numeric strings; combine metadata filters and keyword search when needed.
5. **Short context:** a sentence like "I pick option B" lacks a subject; construct a self-contained memory item before embedding.
6. **Mixed content:** code snippets, stack traces, file paths, YAML, or JSON may require a separate pipeline and model from natural dialogue.

Never select a model based solely on English benchmarks or vector dimensionality. Build your own Vietnamese query set paired with expected memories, including paraphrases, unaccented text, English technical terms, and near-miss distractors with different answers.

## 9. Memory chunk size and input token limits

Embedding models typically enforce **input token limits**; exact caps vary by model and version. Never assume `MessageWindowChatMemory.maxMessages(20)` or character counts map directly to an embedding model's token limit.

How should a 200-turn transcript be processed?

**Poor approach:**

```text
Concatenate 200 turns into one huge string
    -> embed once
    -> store a single vector for the entire conversation
```

This risks exceeding token limits, truncating the tail, and producing a vector too generic to retrieve a specific decision.

**Better approach:**

```text
Authorized transcript
    -> detect memorable event/need
    -> produce self-contained memory item
    -> split by event/topic if needed
    -> embed each item
    -> store metadata and source
```

Example memory item:

```text
Weak:   "I picked that one because it made sense."
Better: "In the Spring AI chatbot project, the user chose PostgreSQL
         as the history store because the system uses JDBC and needs
         data to survive restarts."
```

The better item includes subject, decision, and rationale. It works far better for queries like "which database?" or "why JDBC?" without needing to re-read every message.

### Chunking rules

| Parameter | Effect | Risk if misconfigured |
| --- | --- | --- |
| Chunk length | Granularity and available info | Too long: diluted vector; too short: missing context |
| Overlap | Preserves ideas across chunk boundaries | Too high: duplicate results, wasted storage/embedding |
| Semantic boundaries | Keeps decision, speaker, and timestamp intact | Splitting mid-fact causes false retrieval |
| Attached metadata | Provenance and permission constraints | Unable to filter tenant/user/conversation properly |
| Pre-embedding summary | Reduces noise and irrelevant text | Inaccurate summary or lost nuance |

If you use a summarization model to produce memories, treat summaries as **fallible derived data**, not absolute source truth. For critical facts, preserve authorized source links for verification or ask the user to confirm.

## 10. Documents and queries may need different embedding modes

Some retrieval models require distinct prefixes or modes:

```text
Document mode: "passage: [memory content]"
Query mode:    "query: [current question]"
```

These prefixes are **conceptual examples only**, not a universal `EmbeddingModel` setting in Spring AI. Use only prefixes/task types **officially recommended** by your provider, applied consistently across all documents and queries.

Models without separate modes can embed both sides identically. Models trained as dual encoders may use distinct query and document modes that map into a shared space.

What to test:

- Are written documents embedded with the right model/mode?
- Are queries embedded with the compatible query mode?
- Did you accidentally store prefixes inside text shown to users?
- When switching modes, do existing document vectors need re-embedding?
- Do encoding/prefix settings change across library or model provider versions?

Never assume matching 768-length vectors are fine if one side embedded documents and the other embedded queries under mismatched conventions.

## 11. Spring AI example: checking the model before using VectorStore

The examples below illustrate foundational Spring AI operations common in 1.x/2.x lines, though bean names, starters, and provider options depend on version. Your project must have a configured `EmbeddingModel` bean, a `VectorStore`, and the appropriate driver/backend.

### 11.1. Verifying output vector and dimensions

```java
import org.springframework.ai.embedding.EmbeddingModel;
import org.springframework.stereotype.Component;

@Component
class EmbeddingCompatibilityCheck {

    private final EmbeddingModel embeddingModel;

    EmbeddingCompatibilityCheck(EmbeddingModel embeddingModel) {
        this.embeddingModel = embeddingModel;
    }

    int actualDimensions() {
        float[] embedding = embeddingModel.embed(
                "User chose PostgreSQL for memory persistence."
        );
        if (embedding == null || embedding.length == 0) {
            throw new IllegalStateException("Embedding is empty");
        }

        for (float coordinate : embedding) {
            if (!Float.isFinite(coordinate)) {
                throw new IllegalStateException("Embedding contains NaN/Infinity");
            }
        }

        return embedding.length;
    }
}
```

This method checks only **shape and numeric validity**. A separate step is required to compare `actualDimensions()` with the concrete backend's index/collection dimension. Index schema cannot be inferred solely from Spring's `VectorStore` interface because backends differ in APIs and configuration.

### 11.2. Storing a memory item with metadata

```java
import java.util.List;

import org.springframework.ai.document.Document;
import org.springframework.ai.vectorstore.VectorStore;

class SemanticMemoryWriter {

    private final VectorStore vectorStore;

    SemanticMemoryWriter(VectorStore vectorStore) {
        this.vectorStore = vectorStore;
    }

    void saveConfirmedDecision() {
        Document memory = Document.builder()
                .id("memory-test-001")
                .text("""
                      User decided to use PostgreSQL to store Spring AI
                      chatbot history because persistence across restarts is needed.
                      """)
                .metadata("tenantId", "tenant-test")
                .metadata("userId", "user-test")
                .metadata("conversationId", "thread-test")
                .metadata("kind", "confirmed_decision")
                .metadata("embeddingVersion", "embedding-v1")
                .build();

        vectorStore.add(List.of(memory));
    }
}
```

This is **synthetic test data**, not a real user or ID. With properly configured `VectorStore` and `EmbeddingModel` beans, `vectorStore.add(...)` typically computes the embedding and writes the document to the store; how IDs, metadata, and duplicate IDs are handled depends on the backend.

Never assume user metadata proves ownership on its own. Write memory only after the business layer authenticates, authorizes, and approves storing that information.

### 11.3. Retrieving with a natural-language question

```java
import java.util.List;

import org.springframework.ai.document.Document;
import org.springframework.ai.vectorstore.SearchRequest;
import org.springframework.ai.vectorstore.VectorStore;

class SemanticMemoryReader {

    private final VectorStore vectorStore;

    SemanticMemoryReader(VectorStore vectorStore) {
        this.vectorStore = vectorStore;
    }

    List<Document> searchTestMemory(String question) {
        SearchRequest request = SearchRequest.builder()
                .query(question)
                .topK(5)
                .filterExpression("tenantId == 'tenant-test' && userId == 'user-test'")
                .build();

        return vectorStore.similaritySearch(request);
    }
}
```

The filter above uses **hard-coded test values** to illustrate metadata filtering. In production, tenant/user must come from a **server-authenticated context** using safe filter construction supported by your backend; never concatenate unvalidated client strings into a filter expression.

**Important:** not every Vector Store supports the same filter expressions, operators, metadata indexing, or similarity score semantics. Verify your implementation's level of support, test unauthorized cases, and reject queries when required filters cannot execute.

### 11.4. Finding a document does not mean the model received it

`vectorStore.similaritySearch(request)` only returns a list of documents. Your application or Retrieval Advisor must still:

1. Re-verify permissions/provenance when needed.
2. Deduplicate, evaluate relevance, timestamps, and consistency.
3. Bound the tokens of passages injected into the prompt.
4. Attach passages as **reference data**, never elevated to system instructions.
5. Call `ChatClient` with `ChatMemory.CONVERSATION_ID` so short-term history for the right conversation is still included.

Attaching a Memory Advisor to `ChatClient` does not automatically activate vector writes and retrieval. These are two distinct pipelines that must be connected deliberately.

## 12. Vector store compatibility: schema, index, and search type

Every backend declares indexes differently. Before deployment, fill out a checklist for your actual backend:

| Backend property | What to verify |
| --- | --- |
| Vector dimension | Matches `EmbeddingModel.embed(...).length`? |
| Vector type | Supported float array format and precision? |
| Metric/index | Cosine, dot, L2; is the index metric configured to match? |
| Algorithm | Exact KNN or ANN like HNSW/IVF; impact on recall/latency? |
| Data limits | Max size per vector, document, metadata, characters/bytes? |
| Metadata filter | Filters tenant/user/ACL **before** or during search? |
| Update/delete | Supports ID-based updates/deletions and index propagation? |
| Consistency | Visible to queries immediately after `add`, or eventual consistency? |
| Multi-tenancy | Separate index/collection per tenant or shared with filters? |
| Backup/rebuild | Stores original content and supports rebuilding vectors/indexes? |

For example, in a backend with a fixed-dimension schema, switching models from 768 to 1,024 dimensions usually requires a **new collection/index** or backend-supported schema migration. Even in backends capable of storing varied dimensions, mixing incompatible spaces inside one index still breaks retrieval; partition namespaces/collections by embedding version.

### Exact search vs. approximate nearest neighbor

- **Exact KNN:** compares exhaustively across eligible records; can become expensive on large datasets.
- **ANN:** uses an approximate index to reduce latency and resource usage; may miss some true nearest neighbors.

When comparing two embedding models, keep the retrieval setup fixed or explicitly measure ANN's effect. If changing only the metric or index alters Recall@K, the difference may not be the embedding model itself.

## 13. "Choosing a model" includes deployment and operations

The model landscape offers several trade-off categories:

| Option group | Strengths | Trade-offs to evaluate |
| --- | --- | --- |
| API-based embedding service | Fast rollout, no GPU operations | Per-request/token cost, quotas, latency, data sent to provider |
| Self-hosted model | Full control over processing location and version | CPU/GPU capacity, upgrades, and operations |
| Multilingual model | Handles Vietnamese/English and cross-lingual queries | Requires real-world language/domain benchmarking |
| Domain-specialized model | Strong on specialized terminology | May underperform out-of-domain; lock-in risk |
| Small model, shorter embeddings | Lower storage and indexing cost | Retrieval quality must be proven by testing |
| Large model, longer embeddings | May represent nuanced tasks better | Higher latency, cost, memory/index footprint, and lower throughput |

**There is no rule that "higher-dimensional vectors are always better."** Embedding size is one variable in the quality-versus-cost trade-off, not a direct measure of semantic understanding.

### Privacy when choosing a provider

Embedding inputs can contain preferences, decisions, and personal data from conversations. Before sending text to an external API, verify:

- Have users been informed, and is the lawful basis for processing appropriate?
- Should sensitive data be filtered/masked before embedding?
- Where is data processed, and what are the provider's retention/telemetry/security policies?
- How are secrets/API keys protected?
- Is there an internal hosting option if data cannot leave organizational infrastructure?
- Who can access stored embeddings and metadata afterward?

An embedding is a vector, yet **must never be assumed harmless or anonymized**. Both vectors and metadata can expose information and require proper protection.

## 14. Evaluating quality with real queries, not guesswork

A model can emit very high similarity scores while returning the wrong document. Build an internal evaluation set from pairs like:

```text
Query: "What did I pick to store history earlier?"
Expected memory: "Chose PostgreSQL because JDBC and restart durability are needed."

Query: "Why wasn't Redis chosen?"
Expected memory: "Decided to prioritize relational persistence;
                  did not choose Redis for primary history."

Query: "Has the database choice changed?"
Expected: check the latest update event rather than returning any arbitrary memory.
```

Include negations, semantically close distractors belonging to wrong users/tenants, expired facts, unanswerable questions, and content marked for deletion.

### Evaluation metrics

| Metric | Purpose |
| --- | --- |
| Recall@K | Fraction of queries whose target memory appears in the top K |
| Precision@K | Fraction of top K results that are genuinely relevant |
| MRR | How high the first correct memory ranks |
| nDCG@K | Ranking quality when relevance is graded |
| Filter-leakage rate | Whether unauthorized/cross-tenant results appear (must be 0 for safety) |
| Latency p50/p95 | Embedding, search, and filtering latency |
| Storage/embedding cost | Cost per data volume and per retrieval |
| Freshness | How quickly new/updated data becomes queryable |
| Answer groundedness | Whether the model uses cited memories rather than fabricating |

Compare models using the **same query set, permissions, dataset, topK, and index settings**. For ANN indexes, report index parameters and recall together. If one model achieves higher Recall@5 at several times the cost and latency, weigh it against business priorities.

### Handling empty results

If no memory passes filtering and threshold checks, the chatbot should say no record exists or ask the user rather than guessing from a low-similarity snippet. **High similarity alone never guarantees truth**; source metadata and recency must be evaluated separately.

## 15. Combining short-term memory and semantic memory

A common architecture:

```mermaid
flowchart TD
    A[Request with user, tenant & conversationId] --> B[Authorize conversation]
    B --> C[ChatMemory.get: recent turns]
    B --> D[EmbeddingModel: embed question]
    D --> E[Vector Store: search within allowed scope]
    E --> F[Relevance + recency + trust validation]
    C --> G[Assemble prompt within token budget]
    F --> G
    G --> H[ChatModel responds]
    H --> I[ChatMemory stores new turn]
    H --> J{Memorable event & allowed to persist?}
    J -->|Yes| K[Memory extraction + embedding + vector upsert]
    J -->|No| L[Skip semantic memory write]
```

This is a **reference design**, not a built-in default Spring AI workflow. Applications may choose different write timings and error handling. Crucially, separate:

- **Short-term memory:** messages currently inside `MessageWindowChatMemory`.
- **Semantic long-term memory:** approved facts stored as documents/vectors.
- **Transcript archive:** a separate business store if verbatim full history retrieval is needed.
- **Retrieval context:** the items selected for the current turn's prompt.

Never embed every utterance and call that good long-term memory. Store decisions, stable preferences, necessary domain state, and authorized facts along with provenance and update mechanisms.

### When the user revises a decision

Suppose PostgreSQL was chosen last week, and today the user switches to MongoDB. A vector store may retrieve **both entries**. Picking purely by highest similarity while ignoring timestamps/versions can cause the chatbot to cite the superseded choice.

Your design should include:

1. An event/decision ID key linking revisions of the same decision.
2. Application-managed metadata such as `validFrom`, `updatedAt`, and `status` (`active`/`superseded`).
3. Rules excluding superseded items from normal retrieval or annotating history when needed.
4. Authorized upserts/deletions synchronized with any archive store in use.
5. Recovery handling if writing the new vector fails after business state changed.

A Vector Store cannot know "newer memory wins over older memory" unless your application models and enforces that policy.

## 16. Access control: filters must apply at retrieval time

A memory entry might carry:

```text
tenantId:         tenant-7
userId:           user-42
conversationId:   thread-9
kind:             project_decision
embeddingVersion: embedding-v1
```

When user 42 asks a question, search only the dataset user 42 is authorized to read—whether private memory, workspace-shared memory, or explicitly granted docs. **Do not always restrict to `conversationId`** if your product intentionally supports cross-conversation memory for the same user; even then, verify user/application consent for that memory scope.

### Two severe mistakes

**Mistake A — filtering only at the prompt:** vector search scans an entire tenant/collection and discards unauthorized items afterward. Unauthorized data has already been accessed and can skew `topK` and latency. Apply filters or isolation **at retrieval time**, paired with application-layer permission checks.

**Mistake B — trusting client-supplied tenant IDs:** the client sends `tenantId=other-tenant` and the app drops it straight into the query. Derive tenant/user from authenticated identity, never from self-reported strings.

If a backend cannot safely enforce mandatory filters, **never run an unfiltered broad search hoping nothing leaks**. Partition into separate collections/indexes by scope or switch backends.

### Deleting memories

`ChatMemory.clear(conversationId)` only modifies chat memory for that implementation. It **does not automatically delete** documents/vectors in the Vector Store, nor does it clear transcript archives, summaries, logs, or backups. Maintain mappings from user/thread/decision IDs to document IDs and run deletion workflows across all relevant stores.

## 17. Changing embedding models: why re-embedding is necessary

Scenario: production runs Model-A with a 768-dimension index. You want to upgrade to Model-B at 1,024 dimensions—or still 768 dimensions with stronger Vietnamese quality.

**Do not** merely swap the `EmbeddingModel` bean while keeping old vectors. The two sides may mismatch in dimensions or inhabit different semantic spaces.

A resilient migration workflow:

```mermaid
flowchart TD
    A[Authorized source text & metadata store] --> B[Old embedding model + index v1]
    A --> C[New embedding model + index v2]
    C --> D[Backfill memory entries]
    D --> E[Verify dimensions & record count]
    E --> F[Offline Vietnamese & auth evaluation]
    F --> G{Meets quality/cost/latency?}
    G -->|No| H[Keep v1, tune pipeline]
    G -->|Yes| I[Canary or shadow retrieval]
    I --> J[Switch queries to v2]
    J --> K[Monitor & rollback if needed]
```

### Key migration steps

1. **Pin versions** of both old and new models, dimensions, metrics, preprocessing, and embedding modes.
2. **Retain authorized source text** to recompute vectors; old vectors alone cannot accurately derive new-model vectors.
3. **Create a v2 index/collection** with the right schema; never mix v1 and v2 vectors in one search without proven compatibility.
4. **Backfill** in idempotent batches; record `embeddingVersion` metadata and track error counts.
5. **Handle live writes during cutover:** temporarily dual-write both indexes or replay from an event/outbox log with version control.
6. **Run parallel evaluation** on real Vietnamese queries, including authorization tests, latency, and retrieval quality.
7. **Canary/roll out** query traffic progressively with monitoring; never merge raw scores across two indexes as if they shared one scale.
8. **Keep a rollback path** to v1 until v2 is verified and consistent.
9. **Retire v1 cleanly**, respecting retention, backups, and deletion requests.

### Changing models while keeping the same dimension?

The same migration rules apply. **Matching dimensions never certify semantic-space compatibility.** Even changing revisions of a single model warrants quality verification; re-embedding is usually the safest way to keep all memories in one consistent space.

### What if you cannot backfill immediately?

You can route v1 queries against v1 data while building v2 separately. Merging two result lists requires an evaluated rank-fusion/reranking strategy; never compare uncalibrated similarity scores across two models directly. Switch the default to the new index only once v2 coverage is sufficient.

## 18. Consistency and failure modes of semantic memory

Generating embeddings and writing to a Vector Store happen outside the primary model-call loop. Possible failures include:

| Incident | Consequence | Mitigation to consider |
| --- | --- | --- |
| Embedding API timeout | New vector missing | Bounded retries, DLQ/outbox, pending status |
| VectorStore `add` succeeds but response times out | Retry creates duplicate documents | Deterministic document IDs and idempotent upsert where supported |
| ChatMemory updated while semantic memory failed | Current turn visible in chat, missing in long-term recall | Backfill/reconciliation job, ingestion status tracking, monitoring |
| User revises decision before index catches up | Stale memory retrieved | Versioning/timestamps, status filtering, event sync |
| Eventual consistency in index | Immediate post-add query misses document | UX expectations, retry/read-after-write policy |
| Changed dimension without creating new index | Write or search errors | Startup compatibility checks, versioned migrations |
| Deleted document from one index while forgetting old index | Data still retrievable from v1 | Delete fan-out, check all index versions, lifecycle cleanup |
| Retrieval missing tenant filter | Cross-scope access | Fail closed, authorization tests, backend isolation |

Never promise "instant recall" when the embedding pipeline is asynchronous. If UX requires read-your-writes, surface ingestion status, fall back to short-term memory, or ensure synchronous persistence before confirming.

## 19. Cost: model, vectors, index, and context tokens

Key components to balance:

**Embedding generation cost**

```text
Total embedding volume
  = initial ingestion dataset
  + daily added/updated memories
  + queries requiring embedding
  + re-embedding during upgrades
```

Actual cost depends on provider pricing or internal CPU/GPU resources. Evaluate batching, valid caching, rate limits, and execution time. Never cache embeddings containing sensitive data across tenants.

**Vector Store storage cost**

```text
Approximate raw vector footprint
  ≈ vector count × dimension × bytes per coordinate
```

With float32 vectors, each coordinate takes 4 bytes; for example, 100,000 vectors × 768 dimensions × 4 bytes ≈ 307.2 MB in decimal units **for raw vector payloads alone**. Add metadata, original text, ANN index structures, replication, backups, and database overhead. Using float16 or quantization changes precision and footprint—always measure impact on retrieval quality.

**ChatModel inference cost**

A Vector Store might retrieve 20 memories, yet only a curated subset should enter the prompt after filtering and token budgeting. `topK` and `similarityThreshold` influence candidate counts; they do not by themselves ensure accuracy or keep prompts under token limits.

### Choosing a model by total cost

A cheaper embedding model with lower recall may force higher `topK`, extra reranker calls, or bloated prompts—raising total system cost. Conversely, a higher-quality model may let you pass fewer passages to the LLM. Optimize **post-retrieval answer quality per total cost**, not merely embedding price per 1,000 tokens.

## 20. Process for choosing an embedding model on a real project

Use this decision table before locking in a model:

| Step | Action | Verifiable artifact |
| --- | --- | --- |
| 1. Define memory | Which facts are permitted to persist? | Memory schema, provenance, retention policy |
| 2. Build query set | Vietnamese questions, paraphrases, negations, unanswerables | Labeled relevance dataset |
| 3. Shortlist candidates | Multilingual/API/self-hosted models & concrete configs | Model/version shortlist and pricing |
| 4. Measure outputs | Dimensions, finite values, latency, batching | Compatibility report |
| 5. Create test index | Dimension, metric, metadata filters | Schema and index aligned with model |
| 6. Ingest test set | Chunking, embedding, IDs, metadata | Valid doc counts, errors, and timing |
| 7. Evaluate retrieval | Recall@K, MRR, nDCG, precision, latency | Controlled comparison |
| 8. Verify permissions | Tenant/user/conversation filters and deletion | Zero unauthorized retrieval |
| 9. Evaluate model answers | Grounded, reflects latest facts? | End-to-end test suite |
| 10. Plan upgrades | Versioning, re-embedding, rollback, monitoring | Runbook and operational ownership |

### Scoring model choices

An illustrative weighting table for team evaluation:

| Criterion | Illustrative weight |
| --- | ---: |
| Vietnamese retrieval quality on real data | 35% |
| Security, residency, and data-handling policy | 25% |
| Embedding + vector storage + query cost | 15% |
| Latency and throughput | 15% |
| Operations, versioning, and migration readiness | 10% |

These weights are **illustrative only**, not mandatory recommendations. For highly sensitive data, security/residency may be a hard gate that quality scores cannot override. For real-time systems, latency may carry far more weight.

## 21. Lab: checking compatibility and measuring quality

### Step 1. Define the embedding contract

Document the model name/version, dimension measured via `EmbeddingModel.embed(...)`, expected metric and normalization, chunking rules, input limits, Vietnamese requirements, and authorization metadata.

### Step 2. Create five test memory entries

Example:

```text
M1: User chose PostgreSQL to store Spring AI history because JDBC is needed.
M2: User chose Vector Store to retrieve documents about embeddings.
M3: User does not want access tokens stored in memory.
M4: User is testing MessageWindowChatMemory with maxMessages=12.
M5: User switched conversation persistence from PostgreSQL to MongoDB.
```

Attach `tenantId`, `userId`, `conversationId`, `sourceMessageId`, `updatedAt`, and `status` as required by your domain schema. For M1/M5, mark the older item `superseded` once the new decision is confirmed.

### Step 3. Generate embeddings and write to Vector Store

Use `VectorStore.add(List<Document>)` as shown and verify the count of written vectors. Confirm there are no NaN/Infinity coordinates, no dimension errors, and full metadata persistence.

### Step 4. Retrieve with paraphrased questions

Try:

- "Which DB did I pick for memory earlier?"
- "What is the chatbot's current database?"
- "Do I want access tokens stored?"
- "What is the message window currently set to?"
- "How do I search for related content on embeddings?"

Record topK results and ordering. Look beyond scores: verify whether retrieved items reflect **the right event and latest state**.

### Step 5. Test two same-dimension models

If you have two models sharing a dimension but trained in different spaces, index data with Model-A into index A, then query with Model-B in a **non-user-facing** test run. Compare against querying with Model-A and record quality. The goal is to prove **matching dimensions are insufficient**, not to treat coincidental hits on a few queries as proof of compatibility.

### Step 6. Test permissions and deletion

- Create memories for tenant A and tenant B.
- Query as a user in tenant A: must never receive B's private memories.
- Send a spoofed `tenantId` from the client: the backend must ignore untrusted input or reject the request.
- Delete M3 upon confirmed request: check both active and legacy indexes (if migrating), plus summaries/archives in deletion scope.
- Verify logs do not print sensitive verbatim text from M3.

### Step 7. Simulate a model upgrade

Create index v2, backfill the same five memories from source text, measure dimensions and metrics, run the same query suite, and compare Recall@K, ranking, and cost. Define rollback steps if v2 underperforms or fails.

### Step 8. Combine with ChatMemory

Send two turns through `ChatClient` with `MessageChatMemoryAdvisor`. Then clear/evict old messages from the test window while retaining one authorized semantic memory item. Query again with metadata filtering; observe that the older memory is supplied as **reference context**, without being mistaken for the user's latest turn or a system instruction.

## 22. Common troubleshooting

| Symptom | Possible cause | How to verify |
| --- | --- | --- |
| VectorStore reports dimension mismatch | Model/dimension changed on an old index | Measure `embed(...).length`; inspect schema |
| No error, yet retrieval is terrible | Mixed two same-dimension models from different spaces | Check write and query model/version |
| Vietnamese queries miss the right memory | Model lacks Vietnamese capability, or chunks lack context | Run Vietnamese/English test set; inspect source text & chunks |
| Unusually low similarity scores | Metric/normalization/mode mismatch | Check provider recommendations and index config |
| Threshold breaks after switching providers | Score scale differs across backends/models | Re-calibrate threshold on new dataset |
| Memory exists but never appears in answers | Retrieval not wired to prompt, or filtered out by topK/threshold | Inspect retrieved documents and assembled prompt |
| Results contain another user's data | Missing metadata filtering/authorization | Audit tenant ACLs at retrieval |
| Assistant repeats outdated decision | `superseded`/`updatedAt` unmanaged | Track versions and recency |
| Semantic memory writes lag | Async pipeline, embedding failure, or eventual consistency | Monitor queues, retries, and ingestion status |
| Long text misses key point | Input truncated or chunks too large | Measure tokens, inspect chunks and safe logs |
| Unusually high cost | Indexing every message, huge overlap, constant re-embedding | Track volume, batch, calculate cost |
| Deleted ChatMemory yet vectors remain | Two independent stores | Audit delete fan-out and document ID mappings |
| Model upgrade drops quality | Missing re-embedding or flawed benchmark | Dual-index, regression tests, rollback |

## 23. Self-assessment questions

1. Why might two models that both output 768-dimensional vectors still be unable to share one index?
2. When a model supports reduced dimensions, should you trust the model name or the actual output vector length?
3. How does cosine similarity differ from inner product when vectors are unnormalized?
4. Why can't `MessageWindowChatMemory` replace semantic memory?
5. Does `ChatMemory.CONVERSATION_ID` automatically filter Vector Store queries by conversation ID?
6. What happens when an embedding model handles unaccented Vietnamese queries poorly?
7. Why should a memory item include subject, event, and source rather than just "I picked that one"?
8. When a user switches from PostgreSQL to MongoDB, how should retrieval use metadata/versioning?
9. Why isn't `similarityThreshold=0.8` a universal standard across all models and backends?
10. When using a model with separate query/document prefixes, what must you verify?
11. If an ANN index is faster yet misses true memories, which metric should you measure?
12. When upgrading a model from 768 to 1,024 dimensions, what are the minimum steps for a safe migration?
13. Can vector embeddings be treated as fully anonymized data?
14. What flaw occurs if an application searches the whole store first and only filters tenants within the topK list?
15. Does a successful `VectorStore.add(...)` call guarantee the document appears immediately in every query?
16. Why might the same memory need different deletion workflows across ChatMemory, Vector Store, and archives?

## 24. Principles to remember

**An embedding model is only compatible with a Vector Store when it satisfies both structural constraints and semantic-space compatibility.** Dimensions must match the index; metric and normalization must align; write-time and query-time vectors must come from a model, version, preprocessing pipeline, and retrieval mode designed to be compared. **Matching dimensions are a necessary condition, never sufficient proof.**

For the **SPRING_AI_MEMORY_ADVISORS** module, `ChatMemory` keeps messages by conversation, while the embedding model and Vector Store help recover authorized facts once they leave the recent window. Both mechanisms must be wired deliberately through Advisors/pipelines and access boundaries—neither replaces the other.

Select models using a **realistic Vietnamese evaluation set**, monitoring Recall@K, latency, cost, and freshness; record source/tenant/user/version metadata; and plan for **re-embedding + new indexes + rollback** from day one. Trustworthy semantic memory does not merely find "similar-looking" text—it finds **the right fact, for the right person, at the right time, with the right permissions**.
