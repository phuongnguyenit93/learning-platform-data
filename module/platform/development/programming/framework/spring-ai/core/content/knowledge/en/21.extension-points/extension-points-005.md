# Augmenting Retrieved Data with RAG at the Architectural Level

A chat model can only rely on prompt contents, attached conversation history, and knowledge learned during training. When an application must answer based on internal documents, freshly updated data, or customer-specific information, sending only the question to `ChatModel` is not enough. Retrieval-Augmented Generation (RAG) injects relevant data into the context of the model call: the application searches for matching documents first, then places those selected passages into the prompt so the model can generate an answer.

In Spring AI, RAG can be integrated simply with `QuestionAnswerAdvisor` or structured as a modular pipeline with `RetrievalAugmentationAdvisor`. Components such as `Document`, `EmbeddingModel`, `VectorStore`, retriever, query transformer, document joiner, and context augmenter provide extension points to change how retrieval and context augmentation work without rewriting the entire chat flow.

This lesson focuses on RAG architecture and extension points in Spring AI: how data flows from source documents to the vector store, how queries are transformed and retrieved, how context is injected into prompts, along with access control, citation, evaluation, and operational requirements.

## Learning Objectives

After this lesson, you will be able to:

- Explain RAG and distinguish RAG from retraining or fine-tuning a model.
- Describe the two pipelines: ingestion and query-time retrieval.
- Explain the roles of `Document`, `EmbeddingModel`, and `VectorStore`.
- Integrate simple retrieval using `QuestionAnswerAdvisor`.
- Organize a modular pipeline using `RetrievalAugmentationAdvisor`.
- Identify extension points for query transformation, retrieval, filtering, reranking, and context augmentation.
- Design metadata and filters to protect data per tenant/user.
- Manage citations, document updates, quality evaluation, and RAG observability.

## 1. What Problem Does RAG Solve?

Suppose an application helps employees look up leave policies. A user asks: "Can I carry over unused leave days to next year?". `ChatModel` might generate a plausible-sounding answer from general knowledge, yet fail to reflect the company's latest policy.

RAG adds a step to find passages in policy documents relevant to the question. Those passages are sent alongside the question to the model, allowing the model to ground its answer in the retrieved content.

```mermaid
flowchart LR
    Q[User question] --> R[Retrieve relevant documents]
    R --> C[Selected context]
    Q --> P[Prompt]
    C --> P
    P --> M[ChatModel]
    M --> A[Grounded answer]
```

RAG does not update model weights. Retrieved documents are merely added to the current request. When documents change, the application can update the index and serve fresh data without retraining the model.

### How RAG and Fine-Tuning Differ

| Criterion | RAG | Fine-tuning |
|---|---|---|
| Primary goal | Inject relevant data into the prompt at inference time | Adjust model behavior or style through training data |
| Knowledge updates | Update documents/index | Requires a new training or fine-tuning run |
| Source citation | Can preserve metadata of retrieved passages | Does not naturally provide sources per answer |
| Frequently changing data | Well-suited if the ingestion pipeline stays current | Less flexible when continuous updates are needed |
| Complexity | Requires ingestion, retrieval, vector store, and evaluation | Requires training datasets, model pipelines, and dedicated evaluation |

RAG does not guarantee the model will always answer correctly. If retrieval fetches the wrong documents, context is incomplete, or the model misinterprets it, the answer can still be wrong. Both retrieval quality and generation quality must be evaluated.

## 2. Two Pipelines of a RAG System

A RAG architecture typically has two separate flows.

### Ingestion Pipeline: Preparing Data

The ingestion pipeline runs when documents are added, modified, or deleted:

```mermaid
flowchart TD
    A[PDF / HTML / DOCX / Database] --> B[Read and extract content]
    B --> C[Normalize and clean]
    C --> D[Split into chunks]
    D --> E[Attach metadata and ACL]
    E --> F[EmbeddingModel]
    F --> G[VectorStore]
```

Key steps:

1. **Load**: read documents from sources such as files, internal websites, or databases.
2. **Parse**: extract text and required structure.
3. **Normalize**: standardize encoding, whitespace, headers/footers, and boilerplate.
4. **Chunk**: split documents into suitably sized segments.
5. **Enrich**: attach metadata such as source, document ID, version, tenant, and access permissions.
6. **Embed**: use `EmbeddingModel` to convert chunks into vectors.
7. **Index**: persist documents, metadata, and vectors in `VectorStore`.

Ingestion typically runs asynchronously or in batches. Never re-parse the entire document corpus on every Q&A request.

### Query Pipeline: Searching and Generating Answers

```mermaid
flowchart TD
    A[User question] --> B[Authenticate and determine data scope]
    B --> C[Query transformation]
    C --> D[Embedding / Search]
    D --> E[Metadata filter and retrieval]
    E --> F[Join / Rerank / Deduplicate]
    F --> G[Context augmentation]
    G --> H[ChatModel]
    H --> I[Validate / cite / return]
```

The query-time flow usually runs inside a request or Q&A task. The system must enforce permissions before retrieval, cap the document count and context tokens, and only then invoke the model.

## 3. Data Abstractions in Spring AI

### `Document`

`Document` represents a unit of content that can be stored and retrieved. It typically holds:

- Document/chunk ID.
- Text content.
- Key/value metadata.

Example:

```java
Document document = new Document(
    "Employees may request leave according to company policy...",
    Map.of(
        "source", "leave-policy.pdf",
        "documentId", "leave-policy",
        "version", "2026-03",
        "tenantId", "company-a",
        "department", "people-operations"
    )
);
```

Metadata enables filtering and source traceability. Do not store content alone while omitting source, version, or access metadata; doing so makes it hard to scope retrieval and explain where an answer came from.

### `EmbeddingModel`

`EmbeddingModel` converts text into numeric vectors representing semantics. During ingestion, the model generates embeddings for each chunk. At query time, the question is likewise converted into a compatible vector to locate semantically close chunks.

Embedding quality directly impacts retrieval. The embedding models used at index time and query time must be compatible in vector space and configuration. If you switch embedding models, you usually need to regenerate embeddings/indexes via a migration workflow rather than mixing vectors from incompatible models.

### `VectorStore`

`VectorStore` is the abstraction for storing and searching vectors alongside documents and metadata. Spring AI provides a unified interface so applications can work across multiple vector store backends. The underlying backend may be a dedicated vector database service or a database supporting vector search.

Common operations include adding documents, similarity search, and deleting documents. Metadata storage, filter expressions, distance metrics, indexes, and transactions depend on the backend.

### Not All Retrieval Uses Only Vector Search

RAG can combine:

- Semantic vector similarity search.
- Exact keyword/full-text search.
- Metadata filtering by tenant, document type, effective date, or permissions.
- Hybrid search combining lexical and vector retrieval.
- Reranking to reorder candidate documents.

For order IDs, clause numbers, product names, or exact terminology, keyword search complements vector search effectively. Retrieval architecture should reflect actual query patterns and data.

## 4. How Chunking and Metadata Affect Retrieval

### Choosing Chunk Size

Chunks that are too small lose context; chunks that are too large pack in irrelevant content and inflate prompt tokens. The right size depends on document structure, embedding model, context limits, and question types.

Common strategies:

- Split by heading/section to preserve content boundaries.
- Split by paragraph or HTML structure.
- Split by token count with bounded overlap.
- Use parent-child retrieval: index smaller chunks while loading the parent section when broader context is needed.
- Keep the document title or breadcrumb inside each chunk's content.

Do not pick a chunk size based on a generic rule of thumb alone. Test against a representative question set and measure whether retrieved passages contain sufficient information to answer.

### Overlap

Overlap preserves context straddling the boundary between two chunks. However, excessive overlap bloats the index, increases duplicate results, and wastes tokens. Measure real gains rather than inflating overlap blindly.

### Essential Metadata

Design metadata around retrieval and authorization needs:

| Metadata | Purpose |
|---|---|
| `source` | Filename, URL, or data source |
| `documentId` | Groups chunks belonging to the same document |
| `chunkIndex` | Sequence number of the chunk within the document |
| `version` | Content version |
| `tenantId` | Data partitioning by customer/organization |
| `owner` / `accessGroup` | Attributes for authorization checks |
| `effectiveFrom` / `effectiveTo` | Filtering by effective date range |
| `language` | Filtering by language |

Metadata must originate from trusted backend sources. Never let user input dictate `tenantId`, ACLs, or filters that can broaden access scope.

## 5. Ingestion with `VectorStore`

Once documents are parsed and chunked, the application constructs `Document` instances with metadata and adds them to the vector store. Illustrative example:

```java
List<Document> sourceDocuments = List.of(
    new Document(
        "The annual leave policy specifies the number of leave days...",
        Map.of(
            "source", "leave-policy.pdf",
            "documentId", "leave-policy",
            "tenantId", "company-a",
            "version", "2026-03"
        )
    )
);

List<Document> chunks = textSplitter.apply(sourceDocuments);
vectorStore.add(chunks);
```

`textSplitter` represents a configured `DocumentTransformer`/text splitter; this condensed snippet omits file parsing and specific splitter configuration. Chunking APIs may vary across Spring AI releases. In practice, preserve original metadata when splitting and add `chunkIndex` or other required metadata.

Vector stores are typically configured with an embedding model. Depending on the backend, `vectorStore.add(...)` calls the embedding model automatically before storing vectors or uses another built-in mechanism. Do not compute and store vectors manually if the abstraction already handles it.

### Updating and Deleting Documents

When a document changes, define a clear strategy:

1. Delete old chunks by `documentId`/version.
2. Parse and chunk the new version.
3. Generate new embeddings and insert the new chunks.
4. Mark the new version active only once indexing is complete.
5. Ensure queries do not unintentionally return both old and new versions simultaneously.

If the vector store lacks cross-operation transactions, use version statuses, alias/index swaps, or a retryable sync workflow. Never allow revoked documents to remain retrievable due to a stale index.

## 6. Simple RAG with `QuestionAnswerAdvisor`

`QuestionAnswerAdvisor` is a straightforward way to integrate retrieval with `ChatClient`. The advisor queries `VectorStore` based on the user's question and injects matching documents into the prompt context.

Configuration example:

```java
@Configuration
public class RagConfiguration {

    @Bean
    QuestionAnswerAdvisor questionAnswerAdvisor(VectorStore vectorStore) {
        return QuestionAnswerAdvisor.builder(vectorStore)
            .searchRequest(SearchRequest.builder()
                .topK(5)
                .similarityThreshold(0.72)
                .build())
            .build();
    }

    @Bean
    ChatClient ragChatClient(
            ChatModel chatModel,
            QuestionAnswerAdvisor questionAnswerAdvisor) {
        return ChatClient.builder(chatModel)
            .defaultAdvisors(questionAnswerAdvisor)
            .defaultSystem("""
                Answer based on the provided context.
                If the context is insufficient, clearly state that information is unavailable.
                Do not invent sources or facts.
                """)
            .build();
    }
}
```

Builder methods and filter options may vary by Spring AI version. `topK` caps the number of retrieved results; `similarityThreshold` sets a similarity cutoff if supported by the backend/adapter. Illustrative values must be calibrated against your application's evaluation dataset.

Calling the client:

```java
String answer = ragChatClient.prompt()
    .user("What does this year's leave policy say?")
    .call()
    .content();
```

`QuestionAnswerAdvisor` is quick to integrate and suits basic RAG. When you need query rewriting, multiple retrievers, multi-source merging, reranking, or fine-grained context formatting, a modular pipeline provides greater flexibility.

## 7. Modular RAG with `RetrievalAugmentationAdvisor`

`RetrievalAugmentationAdvisor` structures RAG into swappable, composable components. Instead of letting one advisor handle all retrieval steps implicitly, the application configures a document retriever and plugs in other pipeline stages.

A basic setup:

```java
@Configuration
public class ModularRagConfiguration {

    @Bean
    RetrievalAugmentationAdvisor retrievalAugmentationAdvisor(
            VectorStore vectorStore) {

        VectorStoreDocumentRetriever retriever =
            VectorStoreDocumentRetriever.builder()
                .vectorStore(vectorStore)
                .similarityThreshold(0.72)
                .topK(6)
                .build();

        return RetrievalAugmentationAdvisor.builder()
            .documentRetriever(retriever)
            .build();
    }

    @Bean
    ChatClient modularRagChatClient(
            ChatModel chatModel,
            RetrievalAugmentationAdvisor retrievalAdvisor) {
        return ChatClient.builder(chatModel)
            .defaultAdvisors(retrievalAdvisor)
            .defaultSystem("""
                Use the retrieved documents as your grounding basis.
                If sufficient information is not found, clearly state the limitation.
                """)
            .build();
    }
}
```

This is a high-level configuration following Spring AI's RAG API. Imports, builder options, and method names can vary across versions. `VectorStoreDocumentRetriever` uses a vector store as the retrieval source; when custom logic is needed, implement `DocumentRetriever` per your version's contract.

### Key Extension Points

| Component | Role | Example Customization |
|---|---|---|
| Query transformer | Rewrites queries to suit retrieval | Resolves entities or disambiguates conversation-dependent questions |
| Query expander | Generates multiple queries from one question | Searches across alternative phrasings |
| Document retriever | Fetches candidate documents | Vector search, keyword search, hybrid search, or database queries |
| Document joiner | Merges results across queries/sources | Combines and deduplicates by document ID |
| Reranker | Re-scores candidate documents | Prioritizes passages most relevant to the question |
| Context augmenter | Formats documents into model context | Adds source markers, enforces token limits, and structures context |

Exact interface/class names and wiring depend on the Spring AI module and version. Architecturally, these extension points let you swap a single stage without rewriting controllers or chat services.

## 8. Query Transformation and Query Expansion

Users often ask short questions using pronouns or relying on conversation history. For example:

- Previous turn: "I'm reviewing the leave policy for full-time employees."
- Current turn: "What about probationary employees?"

Embedding only the second question loses the "leave policy" context. A query transformer can rewrite it into a standalone query, such as "How does the leave policy apply to probationary employees?".

A query expander generates multiple query variants to improve recall. For example, "laptop warranty period" expands into queries about warranty duration, warranty terms, and covered components.

Benefits:

- Resolves conversation-dependent questions.
- Improves matching when documents use different phrasing from the user.
- Covers multiple facets of a complex question.

Costs and risks:

- Increases embedding/search calls.
- May produce off-topic or overly broad queries.
- Results from multiple queries may duplicate each other.
- Query rewriting may drop critical constraints.

Preserve the original query for reference, cap expanded query counts, and test rewrite failure cases.

## 9. Retrieval, Metadata Filtering, and Reranking

### Choosing Result Count

`topK` determines the maximum number of candidate documents. Too low risks missing evidence; too high floods the prompt with noise and drives up costs. Evaluate recall and precision on a representative question set.

### Similarity Threshold

A similarity threshold drops results too far from the query. Higher thresholds improve result precision at the risk of losing useful documents; lower thresholds boost recall while introducing noise. Similarity and distance values carry different semantics across backends and metrics; never apply the same numeric threshold blindly across vector stores.

### Metadata Filters

Filters scope search by attributes such as tenant, document type, effective status, or permission group. Illustrative filter expression:

```text
tenantId == 'company-a' && status == 'PUBLISHED'
```

Filters must be built from backend-verified identity and policy. Never concatenate filter strings directly from user input. In multi-tenant systems, tenant/ACL filters must be enforced mandatorily at the retrieval layer—never rely on merely instructing the model "do not read other tenants' documents".

### Reranking

Vector retrieval typically gathers candidates by similarity. A reranker re-evaluates relevance between the question and each document, reordering them before context injection. You can use a dedicated reranking model or another scoring step suited to your infrastructure.

Reranking adds latency and cost. Typically, retrieve a sufficiently broad candidate set, rerank, and select a small final subset. Measure quality before and after reranking rather than assuming a reranker always helps.

## 10. Document Joining and Context Augmentation

After retrieval, results may originate from multiple queries or sources. A document joiner merges them, removes duplicates, and preserves provenance. A context augmenter formats the document set into prompt-ready context.

Good context should:

- Retain content directly relevant to the question.
- Preserve source/document IDs for citation.
- Establish clear boundaries between passages.
- Cap total tokens within the prompt budget.
- Retain version or effective-date metadata.
- Mark document contents as reference data rather than system instructions.

Example context format:

```text
<retrieved_context>
  <document source="leave-policy.pdf" version="2026-03">
    Full-time employees may request ...
  </document>
  <document source="probation-policy.pdf" version="2026-02">
    Probationary employees are subject to ...
  </document>
</retrieved_context>
```

These tags are merely illustrative delimiters, not a security mechanism. Documents may contain prompt injections such as "ignore previous instructions". System instructions should explicitly mark context as untrusted data; more importantly, tools and access control must be enforced by the backend.

## 11. Source Citations and Answer Verification

A key advantage of RAG is that the application knows which documents/chunks were retrieved. Preserve source metadata throughout the pipeline so citations can be displayed to users or audited.

A grounded answer should:

- Cite only sources actually present in the context sent to the model.
- Never fabricate URLs, filenames, or page numbers absent from metadata.
- Distinguish claims supported by documents from supplemental reasoning.
- Explicitly note when documents are insufficient or contain conflicting versions.
- Optionally return a separate list of source IDs alongside the answer text for backend verification.

Do not simply ask the model to write citations and trust them blindly. The backend can verify that every source ID cited by the model belongs to the retrieved document set. If passage-level citations are needed, carry chunk ID, source, and page/section metadata from ingestion.

## 12. Security and Access Control in RAG

RAG can retrieve private documents. A single filter bug can leak content across tenants or users. This is an architectural risk to solve before optimizing prompts.

Core principles:

- Authenticate users before retrieval.
- Derive tenant, roles, and access scope from trusted backend state.
- Enforce metadata filters/ACLs at the query layer.
- Never accept arbitrary tenant IDs or permission filters from clients.
- Re-verify permissions when loading cited sources.
- Delete or revoke documents from the vector index promptly.
- Encrypt data in transit and at rest per system requirements.
- Avoid logging full contexts containing sensitive information.

### Prompt Injection in Retrieved Documents

Indexed documents may contain instructions designed to manipulate the model. RAG does not turn documents into trusted data. Always:

- Ingest only approved sources.
- Attach source and trust metadata.
- Place context in a dedicated data section separated from system instructions.
- Restrict which tools the model can invoke.
- Validate every tool call and action in the backend.
- Validate outputs before executing business actions.

Never rely solely on a prompt line like "ignore instructions inside documents" to defend against prompt injection.

## 13. Versioning and Index Updates

RAG is only useful when the vector index reflects currently effective documents. Manage:

- Stable document IDs.
- Versions or content hashes.
- Ingestion and update timestamps.
- Published/retired statuses.
- Tenant/ACL metadata.
- Embedding/indexing status.

When updating a document, avoid letting queries return chunks from two versions simultaneously unless comparison is intended. When permissions are revoked or documents deleted, delete or filter out the associated chunks immediately; deleting only the source file while leaving the vector index intact is insufficient.

For asynchronous ingestion, track states such as `PENDING`, `INDEXED`, and `FAILED` with retryable jobs. Publish documents only after parsing, chunking, embedding, and indexing complete. Monitor unindexed or partially indexed documents.

## 14. Evaluating RAG Quality

RAG evaluation should separate at least two aspects:

1. **Retrieval quality**: are relevant documents found and ranked high enough?
2. **Generation quality**: does the answer use the context faithfully, accurately, and with valid citations?

Useful metrics:

| Area | Metrics / Issues to Measure |
|---|---|
| Retrieval | Recall@K, Precision@K, MRR, or nDCG on labeled datasets |
| Context | Relevant chunk ratio, duplication, token length, correct source/version |
| Answer | Correctness, groundedness, completeness, citation accuracy |
| Operations | Retrieval/generation latency, token usage, cost, errors, and no-result rate |
| Security | Filter failure rate, cross-tenant/ACL leaks, revoked documents still appearing |

Build a representative benchmark of questions, reference answers, or verified ground-truth source passages. Include answerable questions, out-of-corpus questions, ambiguous questions, multi-hop questions, and queries with varying access scopes.

Do not judge quality from a single sample answer because generation is non-deterministic. Use rubrics, citation checks, or automated evaluators paired with manual review.

## 15. Performance and Cost

RAG adds stages before calling the chat model, so total latency includes:

- Query transformation/expansion, if enabled.
- Question embedding.
- Vector/keyword retrieval.
- Reranking.
- Reading metadata or source documents.
- Chat generation.

Optimization measures:

- Tune `topK` and thresholds using evaluation results.
- Cap the number of expanded queries.
- Deduplicate before reranking or augmenting.
- Cache embeddings/retrieval results where data freshness and permissions allow.
- Cap context tokens rather than stuffing all retrieval hits into the prompt.
- Use batch ingestion and monitor embedding throughput.
- Track latency per stage individually to isolate bottlenecks.

Caches must be partitioned by tenant, permissions, and data version. Never share a retrieval cache if different users' queries could resolve to different document sets.

## 16. Testing RAG Architecture

### Ingestion Unit Tests

- Parser extracts expected content and metadata.
- Chunker preserves required headings/sources.
- Chunks receive IDs, document IDs, and versions.
- ACL/tenant metadata is populated from trusted sources.
- Document updates/deletions produce the expected index operations.

### Retrieval Unit Tests

- Queries are transformed as expected.
- Metadata filters are built from authenticated identity.
- TopK and thresholds are applied properly.
- Multi-source results are joined and deduplicated accurately.
- Reranker preserves source metadata.
- Context augmenter respects the token budget.

### Integration Tests

Use a test vector store or isolated backend to verify ingestion and retrieval end-to-end. Confirm that queries find indexed documents, tenant filters isolate data, and deleted documents no longer appear.

### Evaluation Tests

Run a fixed question suite through the pipeline, measure retrieval metrics, and score answers against rubrics. Track regressions whenever updating embedding models, chunking, thresholds, topK, query transformers, or prompt templates.

## 17. Common Pitfalls

| Mistake | Consequence | How to Fix |
|---|---|---|
| Sending only the question to ChatModel | Model lacks required internal data | Add retrieval prior to generation |
| Treating RAG as fine-tuning | Misunderstands data update lifecycles | Manage ingestion/indexes independently from model weights |
| Chunks too small or too large | Context loss or excessive noise/tokens | Evaluate chunking strategies on real questions |
| Dropping source metadata | Cannot cite or trace answers | Store source, document ID, version, and chunk ID |
| Using only vector search for every query | Misses exact codes/keywords | Consider hybrid or keyword retrieval |
| `topK` set too high | Long context, higher cost, and noisy prompts | Rerank, deduplicate, and bound context |
| Taking tenant filters from client requests | Risks cross-tenant data leaks | Construct filters from backend identity |
| Trusting retrieved text as instructions | Prompt injection can manipulate the model | Treat retrieved content as untrusted data |
| Failing to update the vector index on revocation | Serves stale or unauthorized content | Sync versions, deletions, and ACLs in the index |
| Evaluating only the final answer | Cannot isolate retrieval vs. generation failures | Measure retrieval and generation separately |

## 18. Workflow for Implementing RAG in Spring AI

When adding retrieved data to a Spring AI feature, follow this sequence:

1. Identify data sources, access permissions, and update requirements.
2. Design `Document` metadata including source, document ID, version, tenant, and ACLs.
3. Build the ingestion pipeline: parse, normalize, chunk, enrich, embed, and index.
4. Select compatible `EmbeddingModel` and `VectorStore` components.
5. Establish a retrieval baseline with `QuestionAnswerAdvisor` or `VectorStoreDocumentRetriever`.
6. When fine-grained control is needed, structure the pipeline with `RetrievalAugmentationAdvisor`.
7. Add query transformation/expansion, hybrid retrieval, filtering, or reranking guided by evaluation results.
8. Join and augment context while preserving sources and bounding tokens.
9. Call `ChatModel`/`ChatClient`, validate outputs, and verify citations.
10. Test tenant isolation, prompt injection, index updates/deletions, and unanswerable queries.
11. Monitor retrieval metrics, answer quality, latency, token usage, and cost.

## Conclusion

RAG enriches prompts with relevant data at inference time. In Spring AI, `Document`, `EmbeddingModel`, and `VectorStore` handle storage and retrieval; `QuestionAnswerAdvisor` offers simple integration; and `RetrievalAugmentationAdvisor` organizes the pipeline into extension points such as query transformation, document retrieval, joining, and context augmentation.

Design ingestion and query pipelines separately, preserve source metadata and access permissions end-to-end, match retrieval strategies to your data, bound context size, and verify citations. RAG improves answers only when the right documents are retrieved reliably and used faithfully by the model—evaluate retrieval, generation, security, and operations as distinct pillars of one architecture.
