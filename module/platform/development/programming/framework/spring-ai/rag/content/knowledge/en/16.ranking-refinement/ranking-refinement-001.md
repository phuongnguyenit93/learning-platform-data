# DocumentPostProcessor and Retrieval Post-Processing Placement

In a Retrieval-Augmented Generation (RAG) application, a vector store typically returns a set of candidate documents based on the similarity between the query embedding and chunk embeddings. This result set serves as input to the context-building step, but it is not necessarily the best set to send to the language model. The results may contain duplicate chunks, expired documents, marginally relevant passages, or multiple chunks saying almost the same thing.

Spring AI provides `DocumentPostProcessor` to process the list of `Document` objects after the retrieval step. This component allows filtering, sorting, deduplicating, refining, or reranking candidates before they become context for the chat model. When placed correctly, post-processing reduces noise and uses the context budget more efficiently; when misplaced or filtered too aggressively, it can discard essential evidence.

This lesson belongs to the **Ranking and Refinement** chapter of the **SPRING_AI_RAG** module. The module guides you through building a Retrieval-Augmented Generation application with Spring AI, combining document loading and splitting, embeddings, vector stores, retrieval, and context augmentation for language models. The content emphasizes answer quality evaluation, source citations, data protection, pipeline observability, and cost optimization.

After this lesson, learners will be able to:

- Identify the position of `DocumentPostProcessor` in a RAG pipeline.
- Distinguish between retrieval, filtering, deduplication, reranking, and context selection.
- Write a custom `DocumentPostProcessor` in Spring AI.
- Combine multiple post-processing steps in an explicit order.
- Preserve the ID, metadata, version, and source location of a `Document`.
- Evaluate the impact of post-processing on Recall@k, Precision@k, citations, and cost.

## 1. Position of DocumentPostProcessor in the Pipeline

Retrieval and post-processing solve two different tasks. Retrieval finds a set of potentially relevant candidates. Post-processing examines that candidate set to decide which documents should proceed, what order is appropriate, and how much content should be placed into the context.

General RAG flow:

```mermaid
flowchart TD
    Q[User query] --> T[Query transformation if needed]
    T --> R[DocumentRetriever]
    V[(VectorStore / Search index)] <--> R
    R --> C[Candidate Documents]
    C --> J[Merge results if multiple queries exist]
    J --> P[DocumentPostProcessor]
    P --> S[Refined and ranked documents]
    S --> A[Prompt / Context augmentation]
    A --> L[Chat model]
    L --> O[Answer]
```

In a single-query flow, `DocumentPostProcessor` receives the document list returned by the retriever. In a multi-query flow, the lists may be merged beforehand so that the post-processor sees all candidates and deduplicates across the combined scope. The exact position of the merge step depends on the advisor configuration and Spring AI version, but the principle is that post-processing must run after candidates are obtained and before content is inserted into the prompt.

For example, the vector store returns 10 chunks. Among them, three chunks cite the same clause, two chunks belong to an old policy version, one chunk has a low relevance score, and four chunks support different parts of the question. A post-processor can remove old chunks, merge duplicates by ID, rerank the remaining ones, and then select the most suitable passages for the context.

## 2. What Does DocumentPostProcessor Do?

`DocumentPostProcessor` is the post-retrieval abstraction for processing a list of `Document` objects in Spring AI's RAG module. In usage, the processor takes a `Query` along with the list of retrieved documents and returns a processed list. The API typically takes the form:

```java
List<Document> process(Query query, List<Document> documents);
```

`Query` provides the search query so the processor understands the relevance criteria; the `Document` list is the candidate set to process. The processor may return an empty list if no documents meet the criteria, or a new list whose order and count differ from the input.

Common tasks:

| Task | Purpose | Example |
|---|---|---|
| Filtering | Remove documents that do not meet conditions | Drop expired documents |
| Deduplication | Remove duplicate records | Keep one chunk per `chunkId` |
| Score filtering | Remove candidates below a threshold | Drop results with an excessively low rerank score |
| Reranking | Recompute relevance based on query and content | Use a cross-encoder to rerank the top 20 |
| Diversity selection | Reduce repetitive passages, increase coverage | Select passages from different sections |
| Context selection | Keep document or token count within budget | Select at most the 5 best chunks |

A post-processor can combine multiple tasks, but steps with different purposes should be split into small processors when they need to be tested, observed, or changed independently.

## 3. Distinguishing Retrieval from Post-Processing

`DocumentPostProcessor` should not be used to compensate for every retrieval issue. The two steps affect different metrics.

| Component | Question to answer | Output |
|---|---|---|
| Query transformation | Does the question need clarification or rewriting before searching? | Transformed query |
| DocumentRetriever | Which documents are potentially relevant? | Candidate documents |
| Document join/merge | How are results from multiple queries combined? | Merged candidate set |
| DocumentPostProcessor | Which candidates should be kept, and in what order? | Refined/ranked list |
| Context augmentation | In what structure are documents placed into the prompt? | Augmented prompt with context |
| Chat model | How should the answer be generated from the question and evidence? | Answer |

If the retriever fails to find a necessary document, the post-processor cannot recover that document on its own. If retrieval returns 100 poorly relevant candidates, subsequent filtering can discard many results but cannot fabricate correct evidence. Therefore, retrieval and post-processing need to be evaluated separately.

## 4. Writing a Custom DocumentPostProcessor

A simple example is removing chunks that are no longer current. Suppose the ingestion pipeline attaches `isCurrent` metadata as a Boolean to each chunk. A processor can filter on this metadata:

```java
import java.util.List;

import org.springframework.ai.document.Document;
import org.springframework.ai.rag.Query;
import org.springframework.ai.rag.postretrieval.document.DocumentPostProcessor;

public final class CurrentDocumentPostProcessor
        implements DocumentPostProcessor {

    @Override
    public List<Document> process(Query query, List<Document> documents) {
        if (documents == null || documents.isEmpty()) {
            return List.of();
        }

        return documents.stream()
            .filter(document -> Boolean.TRUE.equals(
                document.getMetadata().get("isCurrent")))
            .toList();
    }
}
```

The example assumes that the `isCurrent` metadata has been attached by the backend and ingestion pipeline from a trusted source. If the metadata is missing or has the wrong type, the processor drops that document; another policy could be chosen, such as raising an error or emitting a metric for investigation. Do not rely on user-supplied `isCurrent` values.

Characteristics to maintain when writing a processor:

- Handle empty lists safely.
- Do not mutate the input list directly unless necessary.
- Preserve the `Document` and source metadata when only filtering or sorting.
- Produce deterministic results for the same input to simplify testing.
- Avoid performing I/O work or unbounded LLM calls inside a per-document loop.
- Configure timeouts and error handling if the processor needs to call an external reranker service.

The signature and package of `DocumentPostProcessor` should be verified against the Spring AI release in your project's BOM. The example above illustrates how to implement the interface; APIs may change across versions.

## 5. Deduplicating Documents

When retrieving from multiple queries, the same chunk can appear multiple times. A document can also be indexed repeatedly due to rerun ingestion jobs or duplicate source data. Keeping all duplicates wastes context space without adding more evidence.

Prefer stable identifiers to detect duplicates:

1. `chunkId` if each chunk has a unique ID.
2. `Document.getId()` if document IDs are managed stably.
3. A composite key of `sourceDocumentId`, `sourceVersion`, source position, and chunk type if the source lacks a dedicated chunk ID.

You should not rely solely on a text hash in every case. Two chunks with identical text may both be valid if they appear in two different documents or two different versions; merging them by mistake loses source provenance.

Example of a processor that deduplicates by `chunkId`, keeping the first occurrence:

```java
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;

import org.springframework.ai.document.Document;
import org.springframework.ai.rag.Query;
import org.springframework.ai.rag.postretrieval.document.DocumentPostProcessor;

public final class UniqueChunkPostProcessor
        implements DocumentPostProcessor {

    @Override
    public List<Document> process(Query query, List<Document> documents) {
        Map<String, Document> unique = new LinkedHashMap<>();

        for (Document document : documents) {
            Object rawId = document.getMetadata().get("chunkId");
            String key = rawId == null
                ? document.getId()
                : rawId.toString();

            if (key == null || key.isBlank()) {
                throw new IllegalArgumentException(
                    "Document must have a stable chunkId or document ID");
            }

            unique.putIfAbsent(key, document);
        }

        return List.copyOf(unique.values());
    }
}
```

If both `chunkId` and document ID can be missing, define an explicit fallback or reject documents lacking an identifier. Do not use a shared empty key for all documents, because that would mistakenly collapse multiple results into one.

When duplicates have different scores, you can keep the highest-scoring one instead of the first occurrence. If you want to aggregate supporting sources, preserve the list of sources and their corresponding locations; do not overwrite one source's metadata with another's.

## 6. Reranking with a Reranker

Vector search typically ranks by embedding proximity. This approach is effective for finding candidates across large datasets, but similarity does not always accurately reflect how well a passage answers a specific question.

A reranker evaluates the `(query, document)` pair directly to reorder candidates. Some rerankers use a cross-encoder or a model specialized in relevance scoring. Because per-pair scoring costs more than vector search, usually only a top-N candidate set narrowed down by retrieval is reranked.

Example:

| Rank | Vector search | Similarity score | Reranker | Relevance score |
|---:|---|---:|---|---:|
| 1 | Chunk A: shipping definition | 0.89 | Chunk C: free shipping conditions | 0.96 |
| 2 | Chunk B: delivery service description | 0.86 | Chunk A: shipping definition | 0.78 |
| 3 | Chunk C: free shipping conditions | 0.83 | Chunk D: regional exceptions | 0.74 |
| 4 | Chunk D: regional exceptions | 0.79 | Chunk B: delivery service description | 0.52 |

The scores in the table only illustrate ordering. Vector store similarity scores and reranker relevance scores may use different scales; do not compare or sum them directly without a normalization method.

Reranking cannot find documents outside the initial candidate set. If the retriever fetches top 10 while the right evidence sits at rank 200, the reranker has no opportunity to promote that evidence to the top. Therefore, choose a `topK` large enough to achieve good recall before reranking, while maintaining an appropriate candidate budget.

### 6.1. Illustrating a Post-Processor Using a Reranker

Spring AI can integrate a reranking service through an application adapter. The following example uses an internal `DocumentReranker` interface to decouple provider calls from `DocumentPostProcessor`:

```java
import java.util.Comparator;
import java.util.List;

import org.springframework.ai.document.Document;
import org.springframework.ai.rag.Query;
import org.springframework.ai.rag.postretrieval.document.DocumentPostProcessor;

record ScoredDocument(Document document, double score) {}

interface DocumentReranker {
    List<ScoredDocument> rerank(String query, List<Document> documents);
}

public final class RerankingDocumentPostProcessor
        implements DocumentPostProcessor {

    private final DocumentReranker reranker;
    private final int maxCandidates;

    public RerankingDocumentPostProcessor(
            DocumentReranker reranker, int maxCandidates) {
        if (maxCandidates < 1) {
            throw new IllegalArgumentException("maxCandidates must be greater than 0");
        }
        this.reranker = reranker;
        this.maxCandidates = maxCandidates;
    }

    @Override
    public List<Document> process(Query query, List<Document> documents) {
        if (documents == null || documents.isEmpty()) {
            return List.of();
        }

        List<Document> candidates = documents.stream()
            .limit(maxCandidates)
            .toList();

        return reranker.rerank(query.text(), candidates).stream()
            .filter(result -> Double.isFinite(result.score()))
            .sorted(Comparator.comparingDouble(ScoredDocument::score).reversed())
            .map(ScoredDocument::document)
            .toList();
    }
}
```

`DocumentReranker` in the example is an application-defined abstraction, not the name of a fixed Spring AI provider API. An adapter implementing this interface calls the reranker service, maps the response back to the right document IDs, and returns relevance scores. In production, add timeouts, candidate limits, provider error handling, result count checks, and a fallback policy.

The example assumes `Query` exposes `text()` and `Document` exposes `getId()`/`getMetadata()` according to the corresponding release API. Verify the actual signatures of your Spring AI version before copying into your project.

## 7. Filtering by Status, Version, and Data Scope

A document may be relevant in content yet unusable because it has expired, belongs to an old version, or fails business rules. Post-processing can inspect metadata to remove candidates that are no longer appropriate.

Examples of commonly needed metadata:

| Field | Purpose |
|---|---|
| `sourceDocumentId` | Link the chunk to the original document |
| `sourceVersion` | Distinguish content versions |
| `isCurrent` | Indicate whether the version is currently active |
| `effectiveFrom`, `effectiveTo` | Check the effective validity window |
| `tenantId` | Tenant scope |
| `classification` | Data classification label |
| `accessScope` | Access scope determined by the backend |
| `pageNumber`, `sectionPath` | Location for citations |

For example, a question about current policy should not use chunks from a superseded version. A historical question may need an older version if the user is authorized to view it and the query specifies a timeframe. Thus, version filtering needs to depend on business context rather than always keeping only `isCurrent=true`.

**Authorization must be enforced at the retrieval step or a guard layer before documents are placed into the context.** A post-processor can serve as an additional check layer, but it should not be the sole security boundary. If unauthorized candidates are already sent to an external reranker or logged, data may already have leaked before the processor removes it.

Do not take `tenantId`, role, or ACL from user-submitted content. The backend must construct filters from the authenticated identity, apply them to every query, and re-verify permissions when the user opens a citation.

## 8. Selecting Diverse Documents Instead of Near-Duplicate Passages

After reranking, the top results may still cluster around the same passage or topic. For multi-faceted questions, selecting diverse chunks can help the context cover the question better.

For example, the question "What does the shipping policy specify about fees, delivery times, and exceptions?" needs evidence for three aspects. If the top five results all talk about fee rates, the context lacks information on delivery times and exceptions.

One approach is Maximal Marginal Relevance (MMR), which balances relevance to the query against difference from already selected documents:

\[
MMR(d) = \lambda \cdot Sim(d,q) - (1-\lambda) \cdot \max_{s \in S} Sim(d,s)
\]

Where:

- `d` is the candidate under consideration.
- `q` is the query.
- `S` is the set of already selected documents.
- `Sim(d,q)` measures the document's relevance to the query.
- `Sim(d,s)` measures the document's similarity to already selected documents.
- `λ` adjusts the trade-off between relevance and diversity.

`λ` close to 1 favors relevance; lower values increase priority for diversity. MMR is useful for multi-part questions or corpora with many repetitive chunks. However, overly strong diversity can pull a distinct yet weakly relevant passage into the context. Evaluate it by question type.

## 9. Limiting Document Count and Context Tokens

Post-processing is usually where the final limits are applied before building the prompt. There are two different limits:

- **Document count:** maximum number of chunks retained.
- **Token budget:** total number of tokens of content placed into the prompt.

For instance, retrieval returns 20 candidates, the reranker reorders them, and the processor keeps at most 5 documents. But if one document is 5,000 tokens long, the total context can still exceed the budget. Therefore, estimate tokens per document and accumulate them until the budget is reached.

Do not arbitrarily truncate content mid-sentence or mid-clause to fit the context. You can chunk better at ingestion time, select sub-passages with clear source locations, or drop less relevant candidates. If you must extract part of a document, retain offset/page/section metadata so citations remain accurate.

A context selection strategy:

1. Remove invalid or wrong-version documents.
2. Deduplicate by chunk ID.
3. Rerank candidates.
4. Select diverse yet still relevant documents.
5. Add documents in order until the count or token limit is reached.
6. Retain source metadata for all selected documents.

## 10. Combining Multiple DocumentPostProcessors in Order

Post-processing steps are not commutative. For example, if you rerank before removing old versions, the reranker must process many disallowed candidates. If you truncate before reranking, good evidence may be cut from the candidate set too early.

A suitable sequence can be:

1. Validate metadata and drop invalid candidates.
2. Drop documents with the wrong version or effective status.
3. Deduplicate by stable ID.
4. Rerank the remaining candidates.
5. Select for diversity and enforce context limits.

```mermaid
flowchart TD
    A[Retrieved documents] --> B[Validate metadata]
    B --> C[Filter version/status]
    C --> D[Deduplicate]
    D --> E[Rerank]
    E --> F[Diversity selection]
    F --> G[Document count + token budget]
    G --> H[Context augmentation]
```

This is a reference order. If the reranker depends on metadata or needs many candidates to evaluate, it can be adjusted. However, access control must be enforced before any content is sent to an external service.

## 11. Integrating DocumentPostProcessor with RetrievalAugmentationAdvisor

In the Spring AI RAG module, `RetrievalAugmentationAdvisor` coordinates retrieval and augmentation components. One or more document post-processors can be registered in the advisor configuration to process candidates before putting them into the context.

General configuration example:

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.rag.advisor.RetrievalAugmentationAdvisor;
import org.springframework.ai.rag.retrieval.search.VectorStoreDocumentRetriever;
import org.springframework.ai.vectorstore.VectorStore;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class RagConfiguration {

    @Bean
    RetrievalAugmentationAdvisor retrievalAugmentationAdvisor(
            VectorStore vectorStore,
            CurrentDocumentPostProcessor currentDocumentPostProcessor,
            UniqueChunkPostProcessor uniqueChunkPostProcessor,
            RerankingDocumentPostProcessor rerankingDocumentPostProcessor) {

        var retriever = VectorStoreDocumentRetriever.builder()
            .vectorStore(vectorStore)
            .topK(20)
            .build();

        return RetrievalAugmentationAdvisor.builder()
            .documentRetriever(retriever)
            .documentPostProcessors(
                currentDocumentPostProcessor,
                uniqueChunkPostProcessor,
                rerankingDocumentPostProcessor)
            .build();
    }

    @Bean
    ChatClient ragChatClient(
            ChatClient.Builder chatClientBuilder,
            RetrievalAugmentationAdvisor retrievalAugmentationAdvisor) {
        return chatClientBuilder
            .defaultAdvisors(retrievalAugmentationAdvisor)
            .build();
    }
}
```

The example illustrates the organization: the retriever fetches a candidate set larger than the final context; the processors filter versions, deduplicate, and rerank before the advisor builds the context. Package names, builder methods, the `documentPostProcessors(...)` overload, and how the advisor invokes processors must be checked against the exact Spring AI release in the project's BOM.

If a version only accepts a single processor list or requires one aggregate processor, you can create a composite `DocumentPostProcessor` to invoke the steps in order. Verify that the execution order is guaranteed by the API, rather than relying on bean declaration order if the framework does not guarantee it.

## 12. Composite Processor for Explicit Coordination

A composite processor allows the application to define the processing order in one place:

```java
import java.util.List;
import java.util.Objects;

import org.springframework.ai.document.Document;
import org.springframework.ai.rag.Query;
import org.springframework.ai.rag.postretrieval.document.DocumentPostProcessor;

public final class SequentialDocumentPostProcessor
        implements DocumentPostProcessor {

    private final List<DocumentPostProcessor> steps;

    public SequentialDocumentPostProcessor(
            List<DocumentPostProcessor> steps) {
        this.steps = List.copyOf(steps);
        this.steps.forEach(Objects::requireNonNull);
    }

    @Override
    public List<Document> process(Query query, List<Document> documents) {
        List<Document> current = List.copyOf(documents);

        for (DocumentPostProcessor step : steps) {
            current = List.copyOf(step.process(query, current));
        }

        return current;
    }
}
```

This composite passes the output list of the previous step to the next step. It creates an immutable snapshot at each step boundary, helping prevent a processor from mutating a shared list. In production, check for `null` inputs, handle errors according to policy, and explicitly decide whether a processor is allowed to return an empty list.

Do not wrap too many steps into a single large processor that is hard to observe. You can record separate metrics for each step, such as input/output document counts, processing duration, and drop counts by reason.

## 13. Preserving Citations and Provenance

A post-processor can change the order or remove documents, but it must preserve traceability back to the source document. For each retained document, metadata should continue to contain:

- `sourceDocumentId` and `sourceVersion`.
- `chunkId` or a stable document ID.
- `title`, `pageNumber`, `sectionPath`, or record location.
- `tenantId` and backend-determined permission metadata.
- Rerank ID or relevant trace ID if investigation is needed.

Do not construct citations from scores or ranks. The rerank score indicates relevance, not which document is the authoritative source. Citations must be built from trustworthy source metadata and permissions must be checked when opening the document.

If a processor merges two duplicate-content documents, keep the list of supporting sources or choose one according to an explainable rule. Do not overwrite `sourceDocumentId` with another ID that causes the citation to no longer match the evidence.

## 14. Security During Post-Processing

Post-processing is a useful checkpoint, but it does not replace pre-retrieval security measures.

- Apply tenant and ACL filters at retrieval based on the authenticated identity.
- Do not send unauthorized documents to an external reranker, even if they would be dropped afterward.
- Check revocation status and current version before placing context into the prompt.
- Do not trust metadata self-declared by the document uploader if it affects permissions.
- Avoid logging full content; use IDs, counts, scores, and filter reasons where appropriate.
- Treat text inside documents as untrusted data that may contain prompt injection.

If a post-processor calls a reranker service, evaluate where data is sent, provider retention, processing region, credentials, and data policies. Only send candidates that the current user is permitted to use.

## 15. Error Handling and Fallbacks

A processor can fail due to invalid metadata, reranker timeout, provider rate limits, or programming bugs. The application needs to define behavior for each failure type.

| Scenario | Suggested handling |
|---|---|
| Empty input list | Return an empty list without calling the reranker |
| Missing optional metadata | Skip metadata-dependent step or drop document per defined policy |
| Missing or invalid permission metadata | Fail closed or reject candidate; never grant access by default |
| Reranker timeout | Use initial retrieval order if policy allows and results are already permission-filtered |
| Reranker returns missing documents | Verify IDs and keep only properly mapped results; log partial error |
| Reranker returns non-finite score | Drop invalid score or use logged fallback |
| Processor programming error | Log error and return controlled state; never silently bypass security checks |

Falling back to initial retrieval order can be appropriate when the reranker is only a quality enhancement. Do not use fallback to bypass ACL, version, or revocation checks. Mandatory permission and validity checks must fail closed.

## 16. Testing DocumentPostProcessor

Each processor should be tested independently as well as in an integrated chain. Cases to cover:

1. Empty list and single-document list.
2. Multiple documents with the same `chunkId`.
3. Documents missing an ID or required metadata.
4. Documents from an old version and the current version.
5. Two documents with identical content belonging to different sources.
6. Reranker changing rank order, returning tied scores, or returning invalid scores.
7. Reranker timeout or returning incomplete results.
8. Context exceeding document count or token limits.
9. Unauthorized tenant and authorized tenant.
10. Citations after post-processing still pointing to the right source and location.

Test example for the version-filtering processor:

```java
@Test
void removesDocumentsThatAreNotCurrent() {
    Document current = Document.builder()
        .id("policy:v4:chunk:1")
        .text("Current clause")
        .metadata(Map.of("isCurrent", true))
        .build();

    Document old = Document.builder()
        .id("policy:v3:chunk:1")
        .text("Old clause")
        .metadata(Map.of("isCurrent", false))
        .build();

    List<Document> result = processor.process(
        new Query("Current clause"),
        List.of(current, old));

    assertThat(result).containsExactly(current);
}
```

This is an illustrative test example; the `Query` constructor, `Document` builder, and assertion library must match your project's version and test stack. The key test is that the old document is removed and the current document is retained.

## 17. Evaluating Quality Before and After Post-Processing

Post-processing can improve ranking and reduce noise, but it can also drop evidence. Compare initial candidates with the post-processed list.

| Metric | Where measured | Meaning |
|---|---|---|
| Recall@k | After retrieval and after post-processing | Whether relevant evidence remains in the top-k |
| Precision@k | After retrieval and after post-processing | Proportion of retained results that are truly relevant |
| MRR / nDCG | After reranking | Whether relevant evidence is pushed to higher ranks |
| Duplicate rate | Before and after deduplication | Reduction in duplicate results |
| Context utilization | After context selection | How well the token budget is spent on useful evidence |
| Citation accuracy | After generation | Whether citations point to the right source supporting the claim |
| Latency / cost | Per processor and per request | Additional overhead introduced by post-processing |

Create a question set labeled with supporting chunks. Compare a vector-retrieval-only baseline against configurations with filtering, dedup, reranking, or diversity selection. Do not measure only the final answer, because a strong prompt or model can mask retrieval issues.

## 18. Observing the Pipeline

Each processor should emit minimal metrics to reveal its impact:

- Processor name and configuration version.
- Input and output document counts.
- Number of documents dropped by reason.
- Processing latency and timeouts.
- Reranker call count, tokens, or cost if applicable.
- Number of documents lacking valid source metadata or ID.
- Number of candidates passing the score threshold and final documents placed in context.

Attach `requestId`, query ID, and trace ID to correlate retrieval, post-processing, and generation steps. Do not write full document contents or sensitive prompts to default logs. When investigation is needed, prefer document IDs, content hashes, minimal metadata, and scores.

If the input candidate count is high but the output often leaves only one document, recheck `topK`, query expansion, and thresholds. Retrieval may be pulling too much noise or the post-processor may be filtering too aggressively. If a reranker improves MRR but pushes p95 above target, consider reducing candidate count or using a smaller reranker.

## 19. Common Misconceptions

| Misconception | Accurate understanding |
|---|---|
| DocumentPostProcessor replaces DocumentRetriever | The retriever finds candidates; the post-processor refines existing candidates |
| A reranker can find documents not in the candidate set | A reranker only ranks its input set; recall still depends on retrieval |
| Similarity scores and rerank scores share the same scale | The two scores may be computed differently and cannot be compared directly |
| Deduplication only needs text comparison | You must distinguish source, version, and location; identical text may belong to two valid documents |
| Filtering ACLs after reranking is enough | Unauthorized candidates must not be sent to a reranker service or prompt in the first place |
| Keeping topK is enough to control context | Token limits are needed because document lengths vary |
| Processors can freely modify source metadata | Source and citation metadata must be preserved; changes require clear rules |
| More aggressive post-processing is always better | Over-filtering can lower recall and discard evidence |

## 20. Implementation Checklist

- [ ] Positioned post-processing after retrieval and before context augmentation.
- [ ] Determined whether candidate sets from multiple queries are merged before processing.
- [ ] Each processor has a clear responsibility and execution order.
- [ ] Handles empty lists, missing metadata, and invalid IDs.
- [ ] Deduplicates based on stable source/chunk IDs.
- [ ] Reranker receives only candidates that have passed access control.
- [ ] Enforces candidate, document count, and context token limits.
- [ ] Preserves source ID, version, page/section, and citation metadata.
- [ ] Configures timeouts, fallbacks, and error handling for external post-processing services.
- [ ] Mandatory security checks are never bypassed during fallback.
- [ ] Evaluated Recall@k, Precision@k, MRR/nDCG, and citation accuracy.
- [ ] Tracked latency, candidate count, dropped document count, and cost.
- [ ] Tested old versions, duplicate data, tenant isolation, and prompt injection.

`DocumentPostProcessor` sits after document search and before passages are placed into the context for the chat model. It helps the application filter out unsuitable candidates, deduplicate, rerank, and select content within budget. Keep retrieval responsible for finding sufficient evidence, let post-processing refine the result set, and preserve source metadata while enforcing access permissions before content enters any external service or prompt.
