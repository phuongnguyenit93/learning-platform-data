# From Query String to Query Vector and Result Document List

In semantic search, the user enters a question in natural language, while the VectorStore needs a representation that can be compared against stored document vectors. Spring AI connects both sides through `EmbeddingModel` and `VectorStore`: the question is converted into a query vector, that vector is used to find the nearest vectors, and then the content and metadata of matching records are returned as a list of `Document` objects.

This flow is the core retrieval step of a RAG application. Result quality depends on how the query embedding is generated, compatibility with document embeddings, the metric, result count, similarity threshold, and metadata filter. Understanding each step helps distinguish embedding errors from search configuration errors or data issues in the store.

After this lesson, you will be able to:

- Describe the flow from a text question to a query vector and a list of `Document` results.
- Explain the role of `EmbeddingModel` in similarity search queries.
- Use `SearchRequest` to configure `topK`, similarity threshold, and metadata filters.
- Understand how `VectorStore` ranks and returns results.
- Distinguish high-level search APIs that accept query text from low-level APIs that accept vectors.
- Handle cases with no results, irrelevant results, and queries requiring access-control restrictions.

## 1. The Big Picture of a Query

Before searching, the system has already read documents, split them into chunks, generated embeddings, and stored the vectors along with content/metadata into the `VectorStore`. When a user asks a question, the system performs the reverse flow on the query side:

1. Receive the query string and validate the input.
2. Apply necessary preprocessing to the question.
3. Use a compatible `EmbeddingModel` to generate the query vector.
4. Find vectors closest to the query vector according to the `VectorStore` metric.
5. Apply filters and limit the number of results.
6. Convert matching records into `Document` objects.
7. Return the list of `Document` objects to the application or use it as context for RAG.

~~~mermaid
flowchart TD
    A[User question] --> B[Validate and normalize query]
    B --> C[EmbeddingModel]
    C --> D[Query vector]
    D --> E[VectorStore similarity search]
    F[Stored document vectors and metadata] --> E
    G[TopK, threshold, metadata filter] --> E
    E --> H[Document list]
    H --> I[Application or RAG context]
~~~

The query vector and document vectors must belong to the same embedding space or a pair of encoders designed to be compatible. Having the same number of dimensions alone is not enough to guarantee this. If documents are embedded with one model but the question is embedded with another incompatible model, the measurement can still run, but the ranking is no longer reliable.

## 2. From Text Question to Query Vector

Users typically enter a question such as:

~~~text
How do I restrict document access per tenant?
~~~

`EmbeddingModel` converts the question into an array of floating-point numbers with the number of dimensions defined by the model. It can be called directly:

~~~java
float[] queryVector = embeddingModel.embed(
    "How do I restrict document access per tenant?"
);
~~~

The output vector is not a word-for-word translation of the question. It is a representation learned by the model to preserve semantic information in vector space. Questions with different phrasing but the same intent can produce vectors close to each other.

### 2.1. Query Preprocessing

You should not automatically apply every document cleaning step to the question. Queries are usually short and may contain error codes, product names, API names, or exact keywords the user wants to find.

Commonly useful steps include:

- Trim leading/trailing whitespace and check for empty strings.
- Normalize Unicode if the document pipeline also uses the corresponding rule.
- Preserve proper nouns, identifiers, Vietnamese diacritics, and important symbols.
- Apply an instruction or task type to the query if required by the model.
- Do not arbitrarily remove stop words or change the language if the model is trained to handle natural questions.

Query preprocessing must be consistent with the embedding profile. If the document pipeline concatenates the title into the body or adds a specific instruction, the query pipeline must follow the usage specified by the model. With asymmetric retrieval models, the query encoder may differ from the document encoder, but they must be a pair trained to work together.

### 2.2. Validating the Query Vector

Before sending the vector down to the search layer, the system should ensure:

- The vector is non-null and has the number of dimensions matching the embedding profile.
- Every element is a finite number, containing no NaN or infinity.
- The normalization method matches the model and metric.
- The model ID, revision, and task type are compatible with stored document vectors.

If the model returns a vector with a different dimension count than the collection schema, the query should be halted and a configuration error logged. Do not try to truncate or pad with zeros to make the vector fit the size, because such transformations do not produce a compatible embedding space.

## 3. How Does EmbeddingModel Participate in Similarity Search?

Spring AI provides two perspectives on the query embedding generation step.

**High-level approach:** the application passes the query string into `VectorStore` via `SearchRequest`. The `VectorStore` configured with an `EmbeddingModel` automatically generates the query embedding before searching. This is the common approach and avoids managing vectors manually in the application.

**Separated approach:** the application calls `EmbeddingModel` directly to obtain the vector for inspection, metric logging, caching, or a low-level backend search API. Spring AI's general `VectorStore` interface typically accepts query text in `SearchRequest`; it does not require the application to pass an arbitrary vector array into the `similaritySearch` method.

Example of the high-level path:

~~~java
SearchRequest request = SearchRequest.builder()
    .query("How to restrict access per tenant?")
    .topK(5)
    .build();

List<Document> results = vectorStore.similaritySearch(request);
~~~

In this flow, `VectorStore` uses its configured embedding model to generate the query vector. The application does not need to call `embeddingModel.embed(...)` again for the same question.

Example of the separated approach to inspect the vector:

~~~java
float[] queryVector = embeddingModel.embed(question);
int dimensions = queryVector.length;
~~~

Generating `queryVector` does not automatically send that vector into `VectorStore`. If you need to search directly by vector, you must use a low-level backend API or a specific abstraction that supports vector queries. Make sure that query path uses the exact corresponding metric, filter, and collection.

## 4. SearchRequest: Describing a Search Request

`SearchRequest` groups the question and retrieval control parameters. Commonly used properties:

| Property | Meaning | Impact |
|---|---|---|
| query | Query string | Input used to generate the query embedding |
| topK | Maximum number of results to retrieve | Controls the size of the result set |
| similarityThreshold | Minimum similarity threshold per implementation | Filters out results with scores below the threshold |
| filterExpression | Metadata filtering condition | Restricts the scope of documents considered |

Example:

~~~java
SearchRequest request = SearchRequest.builder()
    .query(question)
    .topK(5)
    .similarityThreshold(0.70)
    .build();

List<Document> documents = vectorStore.similaritySearch(request);
~~~

A `topK` value of 5 requests at most five results. The threshold of 0.70 is purely illustrative; there is no single threshold suitable for all models, metrics, backends, and datasets. It must be calibrated based on evaluation results.

### 4.1. Choosing topK

`topK` determines the maximum number of `Document` objects returned by the retrieval step. A low `topK` reduces context size, processing time, and cost in downstream steps, but may miss relevant documents. A high `topK` increases the chance of gathering evidence, but may introduce more noise or duplicate passages into the prompt.

Several points to consider:

- Short, clear documents may require fewer results.
- Multi-part questions may require a larger `topK` to gather sufficient evidence.
- Chunk overlap can cause multiple adjacent results to contain nearly identical content.
- The `ChatModel` context window limits the total amount of content that can be included.
- A reranker can receive a larger candidate set and then reorder it.

Do not increase `topK` to compensate for poor-quality embeddings or chunking. Inspect failed queries and identify the root cause first.

### 4.2. Similarity Threshold

The threshold is a condition that excludes results with similarity lower than the cutoff. It helps the system return fewer results when there are no sufficiently relevant documents, instead of always returning all `topK` results despite low scores.

The score can be a similarity or a value converted by an adapter from distance depending on the backend. Optimization direction and value ranges are not necessarily identical across all implementations. Do not directly compare scores from two different `VectorStore` implementations or two different metrics without understanding how scores are calculated and normalized.

You should calibrate the threshold using a labeled query set:

1. Collect representative questions, including both questions with answers and questions without answers in the store.
2. Record scores of correct and incorrect results.
3. Choose a threshold that balances missed results against false positives.
4. Check separately by question type, language, and tenant if data distributions differ.
5. Re-monitor after changing the model, chunking, metric, or data.

A threshold that is too high causes false negatives: correct documents are excluded. A threshold that is too low causes false positives: insufficiently relevant documents are still returned. For some tasks, returning an empty list is better than feeding wrong context into the LLM.

### 4.3. Metadata Filter

Filters restrict the set of vectors considered based on metadata. For example, a multi-tenant application must only search within documents of the current tenant:

~~~java
SearchRequest request = SearchRequest.builder()
    .query(question)
    .topK(5)
    .filterExpression("tenant_id == 'tenant-42'")
    .build();
~~~

The expression above is an example with a fixed tenant value. In a real application, the tenant must come from the server-side authenticated principal or security context. Do not directly concatenate filter strings from user input; use a typed builder/expression API or escaping mechanism appropriate for the `VectorStore` implementation.

Common filters include:

- `tenant_id` equals a specific tenant.
- `document_type` belongs to an allowed group.
- `is_active` equals `true`.
- `created_at` falls within a time range.
- `access_group` or `visibility` satisfies user permissions.

Supported filter expressions and operators depend on the backend. You need to verify metadata types, filter syntax, and corresponding indexes. A syntactically invalid filter can cause errors; a filter not applied properly can lead to returning out-of-scope data.

## 5. How VectorStore Searches and Ranks Results

After obtaining the query vector, `VectorStore` compares it against document vectors in the collection or index. Common metrics:

- **Cosine similarity:** compares the angle between two vectors; a higher score generally indicates closer alignment in direction.
- **Dot product / inner product:** computes the scalar product; affected by magnitude if vectors are not normalized.
- **Euclidean distance:** measures the distance between two points; a smaller distance indicates closer proximity.

If both document vectors and the query vector are L2-normalized, dot product equals cosine similarity. Euclidean distance also produces the same ranking order as cosine on unit vectors, though in reverse order because it is a distance.

The metric must match the embedding model and index configuration. When using ANN search such as HNSW or IVFFlat, results may be approximate to reduce query latency. Index parameters affect the trade-off between speed, memory, and candidate recall.

### Internal Process

~~~mermaid
flowchart TD
    A[Query vector] --> B[Apply metadata filter]
    B --> C[Find nearest neighbors]
    C --> D[Compute score or distance]
    D --> E[Sort results]
    E --> F[Apply threshold and topK]
    F --> G[Read content and metadata]
    G --> H[List<Document>]
~~~

The exact order among filtering, ANN search, threshold, and `topK` depends on the backend. Some backends use pre-filtering, post-filtering, or hybrid strategies. When a filter is highly selective, the execution strategy can strongly impact recall and latency; inspect the query plan and backend documentation.

## 6. What Does the Result Document List Contain?

Spring AI returns similarity search results as `List<Document>`. Each `Document` typically contains:

- An ID to identify the record.
- Text, which is the retrieved chunk content.
- Metadata such as source, tenant, page, chunk index, or business fields.

The application can use the content to build context, and metadata to display citations or trace back to the original document. Metadata also helps deduplicate results from the same source or group chunks by parent document.

Example of iterating over results:

~~~java
List<Document> results = vectorStore.similaritySearch(request);

for (Document document : results) {
    System.out.println("ID: " + document.getId());
    System.out.println("Text: " + document.getText());
    System.out.println("Metadata: " + document.getMetadata());
}
~~~

In production environments, you should avoid logging full text and metadata if they may contain sensitive data. You can log document ID, source ID, score if the response API provides one, profile ID, and query duration.

### 6.1. Score and Metadata

Some implementations may attach a similarity score or distance into the `Document` metadata, while some APIs/backends provide a separate score in the search result. How scores are stored is not uniform across `VectorStore` implementations. Do not assume every `Document` has the same score key.

If business logic requires a score for display or decision-making, check the contract of the specific implementation. Do not inject an assumed score into the original metadata, as it may overwrite a business field or mix source data with query-time data.

### 6.2. Multiple Chunks from the Same Document

A single question may return multiple chunks belonging to the same document. You may need to:

- Group results by `source_id`.
- Remove exact duplicate chunks.
- Retain preceding and following chunks to supplement context.
- Limit the number of chunks per document.
- Reorder using a reranker.

Merging chunks must preserve content boundaries and ordering. Do not concatenate disjoint passages into a new paragraph without preserving metadata and source positions.

## 7. Creating a Search Service in Spring

A service can receive `VectorStore` via dependency injection and build a `SearchRequest` for each question:

~~~java
import java.util.List;

import org.springframework.ai.document.Document;
import org.springframework.ai.vectorstore.SearchRequest;
import org.springframework.ai.vectorstore.VectorStore;
import org.springframework.stereotype.Service;

@Service
public class KnowledgeSearchService {

    private final VectorStore vectorStore;

    public KnowledgeSearchService(VectorStore vectorStore) {
        this.vectorStore = vectorStore;
    }

    public List<Document> search(String question) {
        if (question == null || question.isBlank()) {
            throw new IllegalArgumentException("Question must not be blank");
        }

        SearchRequest request = SearchRequest.builder()
            .query(question.strip())
            .topK(5)
            .similarityThreshold(0.70)
            .build();

        return vectorStore.similaritySearch(request);
    }
}
~~~

This example uses an illustrative threshold. In a real application, `topK` and threshold should be externalized into configuration per use case or embedding profile. Validate thresholds against an evaluation set and do not share a single value across all query types if quality differs.

### Service with Tenant Filter

In a multi-tenant application, you can build a filter from the authenticated tenant:

~~~java
public List<Document> searchForTenant(String question) {
    if (question == null || question.isBlank()) {
        throw new IllegalArgumentException("Question must not be blank");
    }

    SearchRequest request = SearchRequest.builder()
        .query(question.strip())
        .topK(5)
        .filterExpression("tenant_id == 'tenant-42'")
        .build();

    return vectorStore.similaritySearch(request);
}
~~~

The value `tenant-42` in the example is an illustrative constant. In production code, retrieve the tenant from the authenticated security context and build the expression using the typed `Filter.Expression` API if the implementation supports it, or escape/validate according to the backend's exact filter syntax. Never concatenate an arbitrary tenant string directly into the filter, and never accept a self-reported tenant from a query string or request body.

## 8. Handling Empty or Poor Results

Similarity search may return an empty list because:

- The query is unrelated to the indexed content.
- The threshold is too high.
- The metadata filter is too strict or has a type mismatch.
- Documents have not been ingested or were dropped in the pipeline.
- The query embedding is incompatible with document embeddings.
- The ANN index or query configuration misses candidates.

You should not automatically drop access-control filters or drastically lower the threshold just to force results. Distinguish between "no matching documents within the authorized scope" and "misconfigured query".

A handling policy may include:

1. If the query is empty, ask the user to enter a valid question.
2. If there are no results, return a message indicating no matching documents were found.
3. If results exist but have low scores, do not include that context in the prompt or mark it as low confidence.
4. Log the filter, `topK`, threshold, embedding profile, and latency for investigation.
5. Check ingestion and the query profile if multiple abnormal queries occur simultaneously.

For RAG, there should be a rule against answering based on empty or irrelevant context. You can instruct the LLM to clearly state that there is insufficient information instead of speculating.

## 9. Performance and Query Optimization

Query latency consists of several components:

- Time to embed the question.
- Time to find nearest neighbors.
- Cost of applying metadata filters.
- Time to read text and metadata from the store.
- Post-processing, deduplication, or reranking.

Optimization techniques:

- Keep the embedding model and client reusable; avoid initializing them per request.
- Set `topK` appropriately for the context budget.
- Create ANN indexes with the right metric and workload configuration.
- Create metadata indexes for frequently filtered fields if supported by the backend.
- Cache query embeddings for repeated queries when appropriate, with a cache key containing the embedding profile.
- Measure latency separately for embedding and vector search.
- Monitor ANN recall compared to exact search on a test set.

When using caching, consider permissions, tenant, and query content. A query vector cache can be shared across tenants if the embedding model does not depend on the tenant, but search results must apply per-request access-control filters. Do not cache `Document` lists while ignoring tenant or access scope.

## 10. Evaluating Similarity Search Quality

A query executing successfully does not mean the results are accurate. Prepare a query set labeled with relevant documents and measure quality across multiple dimensions.

| Metric | Meaning |
|---|---|
| Recall@k | Proportion of relevant documents found within the top-k |
| Precision@k | Proportion of top-k results that are actually relevant |
| MRR | Rank position of the first relevant result |
| nDCG@k | Ranking order quality when relevance has multiple levels |
| Empty-result rate | Percentage of queries returning no results |
| Latency p50/p95/p99 | Response times at percentiles |

Evaluate these cases separately:

- Paraphrased questions or questions using synonyms.
- Questions containing product names, error codes, or exact terminology.
- Vietnamese queries and multilingual queries.
- Questions with no answer in the store.
- Filters by tenant, status, document type, and time.
- Short queries, long queries, and multi-intent queries.

When changing the model, dimensions, chunking, metric, or index, re-run the same evaluation set to compare. Do not rely on only a few manual examples.

## 11. Common Pitfalls

| Pitfall | Consequence | Mitigation |
|---|---|---|
| Query uses a different model than documents | Similarity scores are no longer reliable | Use a compatible embedding profile |
| Manually embedding query then passing query text to VectorStore | May generate embeddings twice unnecessarily | Choose one clear query path |
| Truncating or padding vectors to match dimensions | Vector no longer represents the model's space accurately | Verify dimensions and profile |
| topK too low | Misses relevant documents | Evaluate Recall@k and increase in a controlled manner |
| topK too high | Noisy context and high cost | Choose topK according to context budget |
| Uncalibrated threshold | Misses relevant documents or admits irrelevant ones | Select threshold from a labeled query set |
| Filter taken directly from user input | May access wrong tenant or unauthorized scope | Build filter from server-side security context |
| Assuming scores are identical across backends | Wrong comparisons and thresholds | Verify score/distance semantics of the implementation |
| Not handling empty lists | RAG may generate ungrounded answers | Define behavior when no context is available |
| Caching results without checking permissions | May leak Documents across tenants | Include tenant/access scope in cache key or cache vectors separately |

## Key Takeaways

- Similarity search converts a question into a query vector and finds the nearest document vectors.
- With high-level `SearchRequest`, `VectorStore` uses the configured `EmbeddingModel` to embed query text.
- `EmbeddingModel.embed(...)` is useful when you need the vector directly; it does not automatically send the vector to the general `VectorStore` API.
- `SearchRequest` controls `query`, `topK`, `similarityThreshold`, and `filterExpression`.
- Metrics, scores, and ranking order depend on the `VectorStore`/backend configuration.
- Results are typically a `List<Document>` containing ID, text, and metadata of retrieved passages.
- Authorization filters must be built from authenticated server-side identities.
- Handle empty lists, calibrate thresholds, and evaluate using Recall@k, Precision@k, MRR, nDCG, and latency.
- When changing the model, chunking, metric, or index, re-evaluate the entire query flow.
