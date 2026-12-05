# Choosing topK and Understanding Result Count Limits

In similarity search, `topK` is the maximum number of results that the application requests `VectorStore` to return for a query. Choosing `topK` directly impacts the ability to find enough relevant documents, the amount of context fed into RAG, latency, and processing cost. A value that is too small can miss evidence; a value that is too large can introduce noise or duplicate passages into the answer-generation step.

`topK` is a requested limit at the search layer, not a guarantee that the system will always return that exact number of `Document` objects. The actual number of results also depends on indexed data, metadata filters, similarity thresholds, backend limits, ANN execution behavior, and service limits. Therefore, it is important to understand the difference between the requested count, internal candidate count, and final `Document` count.

After this lesson, you will be able to:

- Explain `topK` and distinguish it from the total number of records in `VectorStore`.
- Understand why the number of returned `Document` objects can be smaller than `topK`.
- Choose K according to retrieval goals, chunk length, and context budget.
- Configure `topK` in Spring AI's `SearchRequest`.
- Distinguish the final result count from the candidate count used for ANN or reranking.
- Evaluate the choice of K using retrieval metrics, latency, and cost.

## 1. What Does topK Mean?

K is the maximum number of results the application wants to receive after the similarity search step. If `topK` equals 5, the system requests at most the five most relevant `Document` objects according to the configured metric, filter, and threshold.

For example, suppose a store has 100,000 chunks and a query requests `topK = 5`. `VectorStore` finds vectors close to the query vector and returns at most five `Document` objects. That does not mean the store only searched across five records, nor does it mean all five results are guaranteed to be relevant.

Distinguishing the quantities:

| Quantity | Meaning |
|---|---|
| Corpus size | Total number of vectors/Documents stored in the store |
| Requested topK | Maximum number of results requested by the application |
| Candidate count | Number of candidates examined by the search algorithm or reranking step |
| Returned count | Actual number of `Document` objects returned |
| Context count | Number of `Document` objects finally selected by the application for the prompt or next step |

Normally, `returned count` does not exceed `requested topK`, though it may be smaller. `Context count` may also be smaller than `returned count` because the application deduplicates, merges chunks, checks permissions, or enforces a token budget.

## 2. topK in Spring AI SearchRequest

With the high-level `VectorStore` API, the application passes query text and configures the result count through `SearchRequest`. `VectorStore` uses the configured `EmbeddingModel` to generate the query embedding and then executes similarity search.

~~~java
SearchRequest request = SearchRequest.builder()
    .query("How to configure access permissions per tenant?")
    .topK(5)
    .build();

List<Document> documents = vectorStore.similaritySearch(request);
~~~

In the example, `topK` is 5 so the returned list contains at most five `Document` objects. The application can inspect the actual result count via `documents.size()`.

You can combine `topK` with similarity threshold and metadata filter:

~~~java
SearchRequest request = SearchRequest.builder()
    .query(question)
    .topK(8)
    .similarityThreshold(0.72)
    .filterExpression("document_type == 'policy'")
    .build();

List<Document> documents = vectorStore.similaritySearch(request);
~~~

The values 8 and 0.72 are only examples. The filter expression must use syntax supported by the `VectorStore` implementation. For multi-tenant applications, access-control filters must be constructed from the server-side security context, not taken directly from user-submitted content.

### topK Does Not Replace Threshold

`topK` limits the number of results. Threshold excludes results whose similarity score fails to meet the cutoff according to the implementation's semantics. The two parameters solve different problems:

- `topK` answers: at most how many results should be retrieved?
- `threshold` answers: what minimum relevance level must a result achieve to be kept?

If `topK = 10` is requested but only three results meet the threshold, the system may return only three `Document` objects. Do not automatically lower the threshold just to force the list to contain all ten items.

### topK Is Not Pagination

`topK` typically requests the first set of highest-ranked results. It does not inherently provide stable page 1, page 2, page 3 browsing like relational queries. Many `VectorStore` implementations do not have general-purpose pagination for similarity search in the high-level abstraction.

If you need to browse many results, check backend-specific APIs, cursor strategies, or supported extended search mechanisms. Do not increase `topK` to a huge number and treat it as pagination.

## 3. Why Can the Actual Result Count Be Smaller Than topK?

Suppose the application requests `topK = 10` but receives only four `Document` objects. There are several valid reasons:

1. **Few matching records in the store:** the collection has fewer than ten vectors or only a few vectors satisfy the conditions.
2. **Metadata filter:** after restricting by tenant, document type, or status, fewer than K records remain.
3. **Similarity threshold:** only four vectors reach the configured score threshold.
4. **Backend/service limits:** the API, index, or deployment caps the number of results per request.
5. **ANN search:** the approximate algorithm or search parameters may not find enough candidates after filtering.
6. **Errors or invalid data:** some records were skipped, not fully read, or do not belong to the queried collection.
7. **Application post-processing:** deduplication, per-document chunk limits, or permission checks reduce the final result count.

Do not immediately treat a returned count smaller than `topK` as an error. Identify which layer reduced the count.

### Distinguishing the Layers That Reduce Results

~~~mermaid
flowchart TD
    A[Indexed corpus] --> B[Metadata filter]
    B --> C[ANN / nearest-neighbor candidates]
    C --> D[Similarity threshold]
    D --> E[Requested topK limit]
    E --> F[Document list from VectorStore]
    F --> G[Dedup, permissions, and context budget]
    G --> H[Final context]
~~~

The diagram shows the logical steps. Actual execution order may differ across backends. Some backends filter metadata before vector search, while some use post-filtering or hybrid strategies. ANN may also use its own candidate count and search parameters.

## 4. Limits Affecting topK

There is no single universal `topK` limit across all `VectorStore` implementations. Practical limits can come from:

| Limit Source | What to Verify |
|---|---|
| Spring AI integration | How the API supports `topK`, default values, and validation in the version used |
| VectorStore backend | Maximum results for a query, query type, and collection |
| Provider API | Response, payload, or returned record count limits |
| ANN index | Candidate count, search effort, and search parameters |
| Metadata filter | Number of records remaining after filter conditions |
| Similarity threshold | Number of candidates exceeding the threshold |
| Application | Internal caps, context token budget, and post-processing policies |

Do not hard-code a number assumed to be the maximum limit for every backend. Verify against your running Spring AI version, server, SDK, index type, and deployment configuration.

### 4.1. ANN Search Limits

ANN (Approximate Nearest Neighbor) reduces search time by examining a candidate set instead of computing exact distances against all vectors. Indexes such as HNSW or IVFFlat have parameters controlling the amount of search work.

For example:

- HNSW has parameters controlling the number of neighbors during index construction and search effort at query time.
- IVFFlat uses the number of clusters probed during a query.
- Some backends have separate candidate count or fetch count parameters.

These parameters affect approximate search recall and latency. They are not synonymous with the final `topK`. You might request `topK = 10` while the system needs to examine many more candidates to find ten good results after filtering or reranking.

### 4.2. Filters Can Reduce Result Count

If a collection contains abundant data but a filter allows only one tenant or one document type, the number of eligible records may be lower than K. With pre-filtering, ANN searches within the filtered set; with post-filtering, the backend may fetch candidates first and then drop records that fail the condition. Post-filtering can return fewer than K results even when matching records remain in the corpus.

When a filter is highly selective, check pre-filtering capabilities, metadata indexes, and the backend's iterative scan or candidate-expansion mechanisms. Never remove authorization filters just to increase result count.

### 4.3. Threshold Can Exclude Most Candidates

A high threshold can cause only a few results to be retained. Scores may represent similarity or be converted from distance depending on the implementation. Understand the semantics before comparing scores and choosing a cutoff.

Do not use threshold as a substitute for `topK`. If you want more results, adjust K; if you want to exclude irrelevant results, calibrate the threshold using an evaluation set.

## 5. Choosing K Based on Retrieval Goal

There is no optimal K value for every application. Start from the business goal:

| Use case | Initial K Direction | Reason |
|---|---|---|
| Simple question needing one primary piece of evidence | Small K | Reduces noisy context and latency |
| Q&A requiring synthesis across multiple documents | Moderate K | Increases likelihood of gathering sufficient evidence |
| Exploratory search for users | Larger K, with pagination if supported by backend | Users want to browse multiple options |
| Retrieval before a reranker | Candidate K larger than final K | Reranker needs enough candidates to reorder |
| RAG with a tight context window | K depends on token budget | Avoids exceeding prompt limits |
| Documents with many closely similar chunks | K combined with per-source limits | Prevents one document from dominating all results |

The K levels in the table are qualitative guidance, not default configurations. Measure on your application's data.

### 5.1. Small K

Advantages:

- Less content to read and process.
- Lower token cost during reranking or answer generation.
- Easier to control context and latency.

Risks:

- May miss supporting documents or important exceptions.
- One document with multiple similar chunks can occupy the entire result list.
- Recall drops if the question requires synthesizing multiple sources.

### 5.2. Large K

Advantages:

- Increases the chance of finding relevant documents across multiple sources.
- Useful when retrieval serves as a candidate-generation step for a reranker.
- Suitable for search interfaces allowing users to explore many results.

Risks:

- Increases data to read, transmit, and process.
- Context may contain redundant or weakly relevant content.
- Increases reranking cost and input tokens for `ChatModel`.
- Weakly relevant results can dilute strong evidence.

Large K does not automatically improve answer quality. If retrieval ranking is weak, increasing K may add more noise rather than more evidence.

## 6. Choosing K Based on Context Budget

In RAG, the number of `Document` objects is not the only factor. Each chunk has a different length, so five short chunks may fit in context while five long chunks exceed the budget.

The budget can be modeled as:

    tokens(system) + tokens(question) + tokens(context) + tokens(output reserve)
        <= model context window

The context budget reserved for documents must subtract the system prompt, question, conversation history, instructions, and output reserve. Therefore, `topK` must be paired with a total token limit.

A practical strategy:

1. Retrieve a sufficiently broad candidate set from `VectorStore`.
2. Remove duplicates and apply per-source limits if needed.
3. Estimate tokens for each `Document`.
4. Select `Document` objects in rank order until approaching the context budget.
5. Keep a reserve budget for the question and answer.

For example, if chunks vary in length, do not assume `topK = 8` always consumes the same number of tokens. You might select 3 long chunks and 5 short chunks within the same budget.

### Example of Limiting Context by Tokens

~~~java
import java.util.ArrayList;
import java.util.List;

import org.springframework.ai.document.Document;

public class ContextSelector {

    public List<Document> select(
            List<Document> rankedDocuments,
            int maxDocuments,
            int contextTokenBudget,
            TokenCounter tokenCounter) {

        List<Document> selected = new ArrayList<>();
        int usedTokens = 0;

        for (Document document : rankedDocuments) {
            if (selected.size() >= maxDocuments) {
                break;
            }

            int documentTokens = tokenCounter.count(document.getText());
            if (documentTokens <= 0) {
                continue;
            }
            if (usedTokens + documentTokens > contextTokenBudget) {
                continue;
            }

            selected.add(document);
            usedTokens += documentTokens;
        }

        return selected;
    }
}

interface TokenCounter {
    int count(String text);
}
~~~

`TokenCounter` is an illustrative application interface. In practice, use a tokenizer or counter matching the model that will receive the context. If using character-based estimation only, leave a sufficiently large buffer. The example selects sequentially by rank; you may need a different strategy to optimize diversity or relevance per token.

## 7. Distinguishing final topK and candidateK

Many pipelines do not pass all similarity search results directly to the LLM. They include a reranker or post-processing step.

- **CandidateK:** initial number of candidates retrieved from `VectorStore`.
- **FinalK:** number of `Document` objects retained after reranking, deduplication, per-source limits, and context budget.

For example, `VectorStore` fetches 30 candidates; a reranker reorders them and the application keeps only 6 `Document` objects. Here `candidateK = 30` and `finalK = 6`. Both parameters need to be measured separately.

~~~mermaid
flowchart LR
    A[Query] --> B[VectorStore]
    B --> C[CandidateK documents]
    C --> D[Deduplicate / Reranker]
    D --> E[FinalK documents]
    E --> F[Context budget]
    F --> G[RAG]
~~~

If `candidateK` is too small, the right document may never reach the reranker list. If `candidateK` is too large, reranking latency and cost increase. `FinalK` should match the context budget and question complexity.

Not every `VectorStore` or Spring AI integration exposes a common `candidateK` parameter in `SearchRequest`. You may need backend-specific ANN configuration or a retrieval orchestration layer. Do not confuse the index's internal candidate count with the `topK` received by the application.

## 8. Implementing topK Configuration in Spring

Do not scatter hard-coded `topK` values across multiple services. Externalize configuration into properties and cap values by use case:

~~~yaml
app:
  retrieval:
    default-top-k: 8
    max-top-k: 30
    similarity-threshold: 0.70
~~~

These values are examples only. `max-top-k` is an internal application limit; it should be chosen based on backend, latency, context budget, and evaluation, not as a universal Spring AI limit.

Service example:

~~~java
import java.util.List;

import org.springframework.ai.document.Document;
import org.springframework.ai.vectorstore.SearchRequest;
import org.springframework.ai.vectorstore.VectorStore;
import org.springframework.stereotype.Service;

@Service
public class RetrievalService {

    private final VectorStore vectorStore;
    private final RetrievalProperties properties;

    public RetrievalService(
            VectorStore vectorStore,
            RetrievalProperties properties) {
        this.vectorStore = vectorStore;
        this.properties = properties;
    }

    public List<Document> search(String query, int requestedTopK) {
        if (query == null || query.isBlank()) {
            throw new IllegalArgumentException("Query must not be blank");
        }

        if (requestedTopK < 1) {
            throw new IllegalArgumentException("topK must be positive");
        }

        int effectiveTopK = Math.min(
            requestedTopK,
            properties.maxTopK()
        );

        SearchRequest request = SearchRequest.builder()
            .query(query.strip())
            .topK(effectiveTopK)
            .similarityThreshold(properties.similarityThreshold())
            .build();

        return vectorStore.similaritySearch(request);
    }
}
~~~

`RetrievalProperties` is an illustrative application configuration. In real implementations, declare and validate properties using Spring Boot configuration mechanisms. If `requestedTopK` exceeds `maxTopK`, the service caps it to the allowed internal limit and should log both requested and effective K for observability.

If the application has multiple query types, you can define separate profiles such as FAQ, policy lookup, exploratory search, or synthesis RAG. Do not increase K for all requests just because one use case needs more evidence.

## 9. Evaluating topK with Real Data

Choosing K by intuition often leads to suboptimal configuration. Prepare a representative query set with labeled relevant documents, then run the same set across multiple K values.

Useful metrics:

| Metric | Question to Answer |
|---|---|
| Recall@K | Within the top K results, how many relevant documents were found? |
| Precision@K | How many results in top K are actually relevant? |
| MRR | At what rank does the first relevant result appear? |
| nDCG@K | Are relevant results placed at good rank positions? |
| Latency p50/p95 | How does increasing K affect response time? |
| Context tokens | How many total document tokens are passed to the next step? |
| Cost per query | How do embedding, reranking, and answer-generation costs change? |

Example experiment design:

1. Select a query set covering simple queries, multi-part queries, and unanswerable questions.
2. Keep the model, chunking, metric, filter, and threshold constant.
3. Run `K = 3, 5, 8, 12, 20` or levels suitable for the system.
4. Measure Recall@K, Precision@K, MRR, nDCG, latency, and context tokens.
5. Manually inspect cases where large K returns extra noisy or duplicate documents.
6. Choose the balance point according to business requirements and operational budget.

Do not compare experiments if the model, threshold, or chunking also changed without tracking. Change one factor at a time to understand the impact of K.

### Evaluating by Question Type

A fixed K may not fit every query:

- Questions seeking a single definition usually need few results.
- Questions comparing multiple policies may need multiple sources.
- Queries containing error codes usually need a small, precise set of results.
- Questions synthesizing a procedure may need passages from multiple documents.
- Unanswerable questions should return an empty list or an insufficient-data message, rather than increasing K indefinitely.

You can route by question type to select different K values, but evaluate the classifier and cap the maximum to avoid unexpected cost increases.

## 10. Observing Result Counts in Production

To understand why results are fewer than K, record metrics per request:

- `requested_top_k` and `effective_top_k`.
- `returned_count` from `VectorStore`.
- `context_count` after post-processing.
- `threshold` and applied filter type.
- embedding profile, metric, and backend/index.
- candidate count if provided by the backend.
- latency of embedding, vector search, and reranking.
- context token count and estimated cost.

Do not log sensitive query text, `Document` content, or sensitive metadata unnecessarily. Use request IDs, profile IDs, and aggregate metrics for investigation.

Diagnostic scenarios:

| Symptom | Possible Cause | What to Check |
|---|---|---|
| `returned_count` always equals K | Large enough dataset, low threshold, or unselective filter | Check Precision@K and noise in topK |
| `returned_count` abnormally low | Filter, threshold, corpus, or ANN | Compare unfiltered query in an authorized test environment; check backend logs |
| Increasing K does not increase Recall | Correct document is not in candidate set or embedding/chunking is poor | Check embedding profile, ANN recall, and ingestion data |
| Increasing K lowers answer quality | Context has too much noise or duplication | Check reranking, dedup, and token budget |
| Latency rises sharply with K | Backend fetches large payloads or reranker processes too many candidates | Measure search, fetch, and reranking separately |

Never remove security filters for diagnostics on production data. If comparison is needed, use test data and controlled access.

## 11. Common Pitfalls

| Pitfall | Consequence | Mitigation |
|---|---|---|
| Assuming topK is a guaranteed result count | Misinterpretation when filters or thresholds reduce results | Track requested and returned counts |
| Setting K too low | Misses evidence | Measure Recall@K and increase in a controlled way |
| Setting K too high | Noisy context, higher latency and cost | Cap by use case and token budget |
| Using K as pagination | Cannot browse a stable result set | Use dedicated pagination/cursor APIs if backend supports them |
| Confusing candidateK with finalK | Unclear reranker and VectorStore configuration | Define and measure both parameters separately |
| Increasing K to fix embedding errors | Increases noise without finding the right document | Inspect model, chunking, metric, and ANN |
| Lowering threshold to reach K | Returns extra irrelevant results | Calibrate threshold independently |
| Dropping filters to increase result count | May retrieve unauthorized data | Enforce security filters on the server |
| Ignoring context tokens | Prompt exceeds budget or gets truncated | Select Documents according to token budget |
| Not measuring latency and cost | Optimal K in dev becomes too expensive in production | Benchmark against realistic workloads |

## Key Takeaways

- `topK` is the maximum number of `Document` objects requested, not a guarantee of the actual result count.
- `returned count` can be smaller than K due to the corpus, metadata filter, threshold, backend, or ANN.
- `topK` differs from corpus size, candidate count, and the final number of `Document` objects put into context.
- Choose K based on use case, chunk length, context window, latency, and cost.
- With a reranker, distinguish between `candidateK` and `finalK`.
- Do not use `topK` as a substitute for pagination, and do not increase K to compensate for poor embeddings.
- Spring AI's `SearchRequest` lets you configure `topK` alongside threshold and metadata filters.
- Evaluate using Recall@K, Precision@K, MRR, nDCG, latency, context tokens, and cost per query.
- Monitor `requested_top_k`, `effective_top_k`, `returned_count`, and `context_count` for production diagnostics.
