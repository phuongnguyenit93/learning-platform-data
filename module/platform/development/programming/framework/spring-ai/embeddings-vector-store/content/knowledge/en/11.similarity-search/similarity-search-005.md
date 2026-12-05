# Reading Retrieval Scores, Result Ordering, and Chunk Sources

When calling similarity search in Spring AI, the application typically receives a list of `Document` objects. To use the results properly, you need to read three pieces of information: the **retrieval score** indicating relevance as calculated by the backend, the **ordering** indicating the rank returned by the search engine, and the **source metadata** indicating which document, revision, page, or section each chunk came from.

These three pieces of information are related but do not replace each other. A score is not the probability of a correct answer; result order does not explain the source on its own; and `Document.id` is usually the chunk ID inside the vector store rather than the business document ID. For the `SPRING_AI_EMBEDDINGS_VECTOR_STORE` module, preserving this information from ingestion enables the query pipeline to rank, enforce permissions, and display reliable citations.

## 1. What Do Similarity Search Results Contain?

In Spring AI, `VectorStoreRetriever` provides the retrieval API; `VectorStore` extends it with write and delete operations. A text query is typically executed via `similaritySearch(SearchRequest)` and returns `List<Document>`.

Each `Document` in the list may carry:

| Component | Meaning | Role in the Query Pipeline |
|---|---|---|
| `id` | Identifier of the document/chunk in the vector store. | Deduplicate, open the exact chunk, or manage the index. |
| `text` | Indexed chunk content. | Serve as context for the application or LLM. |
| `metadata` | Source information and attributes attached to the chunk. | Retrieve `sourceId`, page, heading, tenant, revision, and filters. |
| `score` | Relevance/similarity score returned by the adapter if available. | Display relevance level or analyze retrieval quality. |

Example of calling search:

```java
import java.util.List;

import org.springframework.ai.document.Document;
import org.springframework.ai.vectorstore.SearchRequest;
import org.springframework.ai.vectorstore.VectorStoreRetriever;

public class SearchService {

    private final VectorStoreRetriever retriever;

    public SearchService(VectorStoreRetriever retriever) {
        this.retriever = retriever;
    }

    public List<Document> search(String question) {
        SearchRequest request = SearchRequest.builder()
            .query(question)
            .topK(5)
            .build();

        return retriever.similaritySearch(request);
    }
}
```

The returned list consists of candidates matching the query according to the vector store's algorithm and configuration. Do not assume all backends return the same result count, score scale, or tie-breaking behavior.

## 2. Reading Score from Document

Spring AI's `Document` can carry a score provided by the retrieval process. You can read the score via `getScore()`:

```java
List<Document> results = retriever.similaritySearch(request);

for (Document document : results) {
    System.out.println("Chunk ID: " + document.getId());
    System.out.println("Score: " + document.getScore());
    System.out.println("Text: " + document.getText());
}
```

The score may be absent in some implementations or query paths. Therefore, the application should handle the `null` case instead of assuming every result has a score:

```java
Double score = document.getScore();

if (score == null) {
    // Keep the result order returned by the retriever; do not assign a synthetic score.
} else {
    // Can record the score for analysis or display according to UI policy.
}
```

Score is a quantitative signal supplied by the retriever/backend. It does not prove the passage contains the answer, is not a correctness probability, and must not be interpreted as LLM confidence.

## 3. Distinguishing Similarity Score and Distance

Vector databases usually rank using a metric or distance operator. Some metrics express similarity, while others express distance:

| Metric/Quantity | Common Interpretation | Better Direction |
|---|---|---|
| Cosine similarity | Angular similarity between two vectors. | Higher value. |
| Cosine distance | Distance derived from cosine similarity. | Lower value. |
| Euclidean/L2 distance | Geometric distance between two vectors. | Lower value. |
| Inner product/dot product | Scalar product of two vectors. | Usually higher if used by the backend as similarity; normalization depends on the system. |

Do not look at a number and assume it is cosine similarity or cosine distance. For example, PGvector's `<=>` operator returns cosine distance; `<->` returns L2 distance; `<#>` returns negative inner product. Adapters may convert native results into `Document` scores, so inspect the implementation and configured metric to understand the exact meaning of the number received by the application.

A score of `0.82` on one backend does not necessarily mean the same thing as `0.82` on another backend. Even with the same metric, vector normalization, embedding model, data, and index configuration affect the score distribution.

## 4. Score Is Not the Probability of a Correct Answer

Score reflects proximity between the query vector and chunk vector under the chosen metric. It does not directly tell you:

- Whether the chunk contains a complete answer.
- Whether the source content is current or superseded.
- Whether the user has permission to view the document.
- Whether the LLM will use the chunk accurately or misinterpret it.
- Whether the result provides sufficient grounds for a business conclusion.

A high-scoring passage may contain keywords or a topic close to the question without containing an essential condition. A lower-scoring passage might contain the exact figure or exception the user needs. Therefore, combine score with content, source, status, and access policies.

If you want to display scores to end users, consider mapping them into labels such as "relevance level" after evaluating and calibrating on real data. Do not display "82% accurate" simply because the score is `0.82`.

## 5. Reading Result Ordering and Rank

`similaritySearch` returns a list ordered by relevance as provided by the vector store/retriever. The first element is typically the highest-ranked candidate in that result set. The application can derive `rank` from the position in the list:

```java
List<Document> results = retriever.similaritySearch(request);

for (int index = 0; index < results.size(); index++) {
    Document document = results.get(index);
    int rank = index + 1;

    System.out.printf(
        "rank=%d, id=%s, score=%s%n",
        rank,
        document.getId(),
        document.getScore()
    );
}
```

`rank` is the ordering within a specific query execution, not a permanent attribute of the chunk. It can change when the query, model, data, filter, index, or search parameters change.

Do not blindly re-sort the list by score without verifying score semantics. If the backend already returned the correct order but the score is a distance (lower is better), sorting descending will invert the results. If no score is returned, preserving the retriever's ordering is the safer choice.

When a reranking step runs after vector search, keep initial rank (`retrievalRank`) separate from post-reranker rank (`rerankRank`). Do not overwrite one with the other if you need to analyze quality at each stage.

## 6. How Do topK and similarityThreshold Affect Results?

`SearchRequest` lets you adjust maximum result count and similarity threshold:

```java
SearchRequest request = SearchRequest.builder()
    .query(question)
    .topK(8)
    .similarityThreshold(0.70)
    .build();
```

- `topK` sets the maximum number of candidates to retrieve. It does not guarantee that full count; if there are not enough matching records or filters exclude results, the list can be shorter.
- `similarityThreshold` sets a cutoff to exclude low-relevance results according to adapter semantics. The value and how it is applied must be understood in terms of the score used by the backend.
- `filterExpression` restricts metadata scope before or during the query depending on the backend.

For example, `topK(8)` with a threshold may return 3 results if only 3 chunks exceed the threshold. If the threshold is set too high, a query may return no results even though relevant content exists in the store. If too low, the list may contain noisy chunks.

Choose `topK` and threshold using a labeled evaluation query set. Measure recall, precision, and latency across query groups instead of choosing a threshold from a single example.

## 7. Source Metadata: Linking Chunks Back to Original Documents

When ingestion creates chunks, store enough metadata to trace content back to the source document. A reference schema:

| Metadata | Example | Role |
|---|---|---|
| `sourceId` | `security-guide-42` | Canonical business document or source ID. |
| `sourceName` | `Security Guide` | Display name of the source. |
| `sourceUri` | `/documents/security-guide-42` | Identifier/route to open the source through the application. |
| `sourceRevision` | `7` | Document revision at indexing time. |
| `page` | `12` | Page in a PDF or paginated document. |
| `headingPath` | `Security > Encryption > Key Management` | Logical position within the document. |
| `chunkIndex` | `3` | Order of the chunk within the document/revision. |
| `startOffset`, `endOffset` | `1200`, `1850` | Position in normalized text if the pipeline tracks offsets. |
| `tenantId` | `tenant-a` | Tenant scope for filtering and permission checks. |
| `chunkerVersion` | `semantic-v2` | Version of the chunking strategy. |
| `embeddingModelVersion` | `model-revision-1` | Model used to generate vectors. |

Metadata is not a dumping ground for every business field. Include only fields needed for retrieval, filtering, traceability, or display. For sensitive data, avoid storing internal paths, tokens, secrets, or unnecessary personal data. `sourceUri` should be an application-controlled identifier or route, not necessarily a physical file path.

## 8. Distinguishing Document ID, sourceId, and chunkIndex

A source document is usually split into multiple chunks. Therefore, distinguish:

- **`Document.id`:** ID of a document/chunk stored in the vector store.
- **`sourceId`:** ID of the source document or entity to which the chunk belongs.
- **`chunkIndex`:** position of the chunk within the source revision.

Example:

```text
sourceId = handbook-08
sourceRevision = 4

Document 1:
  id = handbook-08:v4:chunk-001
  chunkIndex = 1

Document 2:
  id = handbook-08:v4:chunk-002
  chunkIndex = 2

Document 3:
  id = handbook-08:v4:chunk-003
  chunkIndex = 3
```

When search returns `Document 2`, the application knows that passage belongs to `handbook-08`, revision 4, second position. Storing only `Document.id` without `sourceId` and position makes it difficult for the UI to build useful citations and hard for the system to reopen the exact source.

Chunk IDs should be stable with respect to source, revision, and chunking strategy. When content or chunker changes, a new ID or revision prevents confusing an old chunk with a new chunk at the same position.

## 9. Creating a Result DTO with Score, Rank, and Citation

Avoid returning internal `Document` objects directly through an API when the UI only needs a specific subset of fields. You can map to a DTO:

```java
public record SearchHit(
    String chunkId,
    String sourceId,
    String sourceName,
    String sourceUri,
    String text,
    Double score,
    int rank,
    Integer page,
    String headingPath,
    String sourceRevision
) {}
```

The mapping function should read metadata in a type-safe manner:

```java
import java.util.List;
import java.util.Map;
import java.util.stream.IntStream;

import org.springframework.ai.document.Document;

public List<SearchHit> toSearchHits(List<Document> documents) {
    return IntStream.range(0, documents.size())
        .mapToObj(index -> {
            Document document = documents.get(index);
            Map<String, Object> metadata = document.getMetadata();

            return new SearchHit(
                document.getId(),
                stringValue(metadata, "sourceId"),
                stringValue(metadata, "sourceName"),
                stringValue(metadata, "sourceUri"),
                document.getText(),
                document.getScore(),
                index + 1,
                integerValue(metadata, "page"),
                stringValue(metadata, "headingPath"),
                stringValue(metadata, "sourceRevision")
            );
        })
        .toList();
}

private String stringValue(Map<String, Object> metadata, String key) {
    Object value = metadata.get(key);
    return value == null ? null : value.toString();
}

private Integer integerValue(Map<String, Object> metadata, String key) {
    Object value = metadata.get(key);
    if (value instanceof Number number) {
        return number.intValue();
    }
    return null;
}
```

This is an illustrative DTO. In a real application, define metadata data types clearly from ingestion to avoid ad-hoc conversions. For example, `sourceRevision` could be an integer; if the DTO needs a number, use `Long` instead of converting every value to a string.

## 10. Filtering by Tenant and Access Permissions

Metadata is commonly used to restrict results by tenant, status, or sharing scope. For example:

```java
FilterExpressionBuilder filters = new FilterExpressionBuilder();
var accessFilter = filters.and(
    filters.eq("tenantId", authenticatedUser.tenantId()),
    filters.eq("visibility", "INTERNAL")
).build();

SearchRequest request = SearchRequest.builder()
    .query(question)
    .topK(10)
    .filterExpression(accessFilter)
    .build();
```

`authenticatedUser` must be constructed from the server-side authenticated principal/session. Never accept arbitrary `tenantId`, roles, or filter expressions from the client. Filter syntax and capabilities depend on the backend.

Metadata filters only narrow the candidate set. After retrieval, the application still needs to check the authoritative source or call an authorization policy to verify that the user still has read permission for the document. This is especially important when permissions were recently revoked while the vector store has not yet finished syncing.

If a result is excluded due to permissions, do not pass its content into the LLM prompt before checking. Hiding the citation in the UI after sending the content to the model is already too late.

## 11. Handling Multiple Chunks from the Same Source

A query may return multiple chunks from the same `sourceId`. This commonly happens when a single document has several sections relevant to the question.

Example:

| Rank | Chunk ID | Source ID | Illustrative Score |
|---:|---|---|---:|
| 1 | `guide-42:v7:chunk-008` | `guide-42` | 0.89 |
| 2 | `guide-42:v7:chunk-009` | `guide-42` | 0.86 |
| 3 | `faq-11:v2:chunk-002` | `faq-11` | 0.82 |
| 4 | `guide-42:v7:chunk-003` | `guide-42` | 0.79 |

Do not automatically drop chunks sharing a source before considering the query goal:

- If RAG needs multiple passages for context, chunks from the same source can supplement different points.
- If the UI needs a list of documents, you can group by `sourceId` and select the highest-ranked representative chunk.
- If you need to prevent one document from occupying the entire Top K, apply a per-source chunk cap or reranking/diversification after candidate retrieval.

When grouping by source, preserve the chunk list and citations inside the group. Do not merge content into a new paragraph and discard each chunk's ID and source position.

## 12. With Reranking, Keep Scores and Ranks Separate per Stage

A retrieval system can execute in two stages:

1. Vector search retrieves a relatively broad set of candidates.
2. A reranker re-evaluates pairs of query and candidate content, then reorders them.

Vector search scores and reranker scores are produced by two different models/calculations. Do not directly compare or combine them into a single score without a calibration method.

Store them separately:

| Field | Meaning |
|---|---|
| `retrievalRank` | Order from the vector store before reranking. |
| `retrievalScore` | Score from vector search if provided by the backend. |
| `rerankRank` | Order after reranking. |
| `rerankScore` | Score returned by the reranker. |
| `sourceId` / `chunkId` | Key tracing back to the original content. |

For example, a chunk might have retrieval rank 4 but rerank rank 1. That means the reranker prioritized this chunk after reading the content more deeply; it does not mean the initial vector score changed.

## 13. Designing Citations for Search Results

Citations should tell users where content came from and help the application reopen the source. A useful citation typically includes:

- Document title or source name.
- Page, heading, or passage position.
- Stable source identifier.
- Source revision if content can change.
- Link generated and permission-checked by the application before opening.

Display example:

```text
PostgreSQL Guide
  Section: PGvector > Similarity Queries
  Page: 12
  Chunk: 3
  Link: /documents/database-guide#page=12
```

Do not display physical paths such as `C:\data\private\...` or internal URLs containing tokens. Use `sourceId` to invoke the document service to generate a valid URL for the current user. When a source has been deleted or access is revoked, handle the citation as an unavailable link.

If chunks are created from PDFs, retain the page number and, if possible, bounding boxes/offsets provided by the parser. If from HTML/Markdown, retain heading paths and stable anchors. If from code, retain relative file paths, symbol/class/method names, and line ranges when supported by the parser.

## 14. Evaluating Score, Ranking, and Source Attribution

Do not just glance at a few scores and decide on a threshold. Create an evaluation query set with labeled relevant chunks and measure:

| Metric | Meaning |
|---|---|
| Precision@K | Among Top K, the proportion of chunks rated as relevant. |
| Recall@K | Among known relevant chunks, how many the system found in Top K. |
| MRR | Rank of the first relevant result across multiple queries. |
| nDCG@K | Ranking quality when multiple relevance grades exist. |
| Empty-result rate | Proportion of queries with no results after threshold/filter. |
| Source attribution completeness | Proportion of results with enough metadata to reopen the source. |
| Stale-source rate | Proportion of chunks pointing to outdated revisions or inactive sources. |

Score distributions can help choose a threshold, but must be analyzed by query type, tenant, language, and model. If scores are only available on certain backends, use rank-based metrics to compare retrieval quality across systems.

Manually inspect results at rank 1, the middle of the list, and the end of Top K. Confirm that chunks actually support the question, citations open the right source, and access permissions are enforced.

## 15. Common Pitfalls

- **Treating score as correctness probability:** score only reflects relevance under the metric/adapter. Do not display it as an accuracy percentage.
- **Assuming scores share the same scale across backends:** metrics and how adapters convert distance into score can vary. Evaluate each configuration separately.
- **Sorting scores ascending/descending without checking semantics:** can invert ranking if score is a distance. Prefer the order returned by the retriever.
- **Assuming every Document has a score:** some implementations may not provide one. Handle `null`.
- **Using Document ID as source ID:** one document has multiple chunks. Store `sourceId` and `chunkIndex` separately.
- **Not storing source metadata at indexing time:** makes it impossible to build citations or re-read the document. Design metadata upfront.
- **Trusting old citations to remain valid:** the source may have changed or been deleted. Re-check revision and permissions before opening.
- **Merging chunks from the same source too early:** can lose supplementary passages and citation locations. Keep per-chunk mappings.
- **Mixing retrieval score with rerank score:** two different scales. Store stage-specific scores and ranks separately.
- **Sending content to the LLM before checking permissions:** can leak data even if the UI hides the citation. Check authorization before using context.

## 16. Implementation Checklist

- [ ] Read `Document.getScore()` and handle missing score values.
- [ ] Understand whether the active metric is similarity or distance and which direction is better.
- [ ] Preserve the retriever-returned order unless score interpretation is verified.
- [ ] Set `topK` and `similarityThreshold` based on an evaluation query set.
- [ ] Distinguish `Document.id`, `sourceId`, `sourceRevision`, and `chunkIndex`.
- [ ] Store sufficient metadata to trace back to document, page, heading, or source position.
- [ ] Build filters from server-side tenant/ACL and verify permissions after retrieval.
- [ ] Keep retrieval rank/score separate from rerank rank/score.
- [ ] Group chunks from the same source while preserving each chunk's citation.
- [ ] Generate citations via a document service and controlled URLs.
- [ ] Measure Precision@K, Recall@K, MRR/nDCG, empty-result rate, and stale-source rate.
- [ ] Test score/ranking/source mapping against the actual backend.

When score, rank, and source metadata are preserved as three distinct pieces of information, the application can explain why a chunk was selected, trace back to the exact document, and verify validity before using results for RAG or displaying them to users.
