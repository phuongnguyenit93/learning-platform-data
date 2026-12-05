# Rank-Based Merging with a Custom Strategy

In a Retrieval-Augmented Generation (RAG) application, a single question can be searched using multiple expanded queries or across multiple data sources. Each search returns a separately ranked list of documents. If lists are simply concatenated, repeatedly appearing documents can take up space, while a document ranking top in one source but lower in another is difficult to compare fairly.

Rank fusion solves this problem by combining a document's positions across individual lists. A widely used strategy is Reciprocal Rank Fusion (RRF): a document is awarded points whenever it appears at a high rank in a list, and those points are summed to produce a shared ordering. This approach avoids comparing similarity or distance scores directly, which may use different scales across vector stores, keyword search, and queries.

Spring AI defines `DocumentJoiner` to combine retrieval results into a single `Document` list. You can use the default `ConcatenationDocumentJoiner` or implement a custom `DocumentJoiner` to apply RRF, per-query weights, source priority, or application-specific deduplication rules. This lesson focuses on building a testable RRF joiner that preserves source metadata and integrates into `RetrievalAugmentationAdvisor` in SPRING_AI_RAG.

## 1. Why Is Rank-Based Merging Needed?

Suppose a question is expanded into two queries. The first query searches using the main phrasing, while the second uses near-synonymous terminology. Each query returns a different ordering:

| Rank | Query A | Query B |
|---:|---|---|
| 1 | Chunk A | Chunk B |
| 2 | Chunk B | Chunk D |
| 3 | Chunk C | Chunk A |

Chunk A ranks first in Query A and third in Query B. Chunk B ranks second in Query A and first in Query B. Chunk C appears in only one list. If the two lists are simply concatenated in arrival order, the same chunk can repeat and its position depends on query processing order. If only the first occurrence is retained, the system may overlook that Chunk B was also ranked highly by another query.

Rank fusion considers every position of the same document. A chunk ranked highly by multiple queries generally stands a better chance of rising in the merged list. This approach is helpful when:

- `MultiQueryExpander` generates multiple query variants.
- The system searches simultaneously via vector search and keyword search.
- Multiple vector stores or independent knowledge sources return results.
- A question is split into sub-queries whose evidence needs to be merged.
- Retriever scores are on different scales or lack equivalent semantics.

Rank fusion only improves how already-retrieved candidates are combined. It cannot recover a document that does not appear in any input list. Retrieval quality per source and the `topK` limit of each search remain critical.

## 2. DocumentJoiner in Spring AI

`DocumentJoiner` resides in the `org.springframework.ai.rag.retrieval.join` package. It is the interface that combines documents retrieved from multiple queries and multiple data sources into a single list.

Primary contract:

```java
public interface DocumentJoiner extends Function<
    Map<Query, List<List<Document>>>,
    List<Document>> {

    List<Document> join(
        Map<Query, List<List<Document>>> documentsForQuery
    );
}
```

Key points in the input data type:

- Key `Query` is a query sent to retrievers.
- Value `List<List<Document>>` holds the result lists corresponding to that query.
- Each `List<Document>` is a ranked list from one retrieval call or one data source.
- Return value `List<Document>` is the merged list passed to downstream steps.

Example data structure:

```java
Map<Query, List<List<Document>>> documentsForQuery = new LinkedHashMap<>();

documentsForQuery.put(
    queryA,
    List.of(
        vectorResultsForA,
        keywordResultsForA
    )
);

documentsForQuery.put(
    queryB,
    List.of(
        vectorResultsForB,
        keywordResultsForB
    )
);
```

In this example, there are two queries; each query has results from vector search and keyword search. If there is only one retriever per query, the inner list typically contains only one element.

### 2.1. Default ConcatenationDocumentJoiner

Spring AI provides `ConcatenationDocumentJoiner`. According to current API documentation, this joiner:

- Combines document lists into a single list.
- Treats documents with the same ID as duplicates and keeps the first occurrence.
- Preserves the document's score.
- Sorts results in descending order by score; documents without a score are treated as `0.0`.

Example:

```java
DocumentJoiner joiner = new ConcatenationDocumentJoiner();
List<Document> documents = joiner.join(documentsForQuery);
```

This is a simple choice when scores are comparable or when concatenation and ID-based deduplication already meet requirements. When multiple retrievers use different metrics, scores may not share the same meaning. For example, one source returns cosine similarity, another returns normalized distance, and a third returns no score. Sorting them together by those values can yield an unreasonable order.

### 2.2. When Should You Implement a Custom DocumentJoiner?

Consider a custom joiner when you need to:

- Merge rankings across multiple queries without comparing raw scores.
- Apply RRF or weighted RRF.
- Define deduplication rules by chunk ID or canonical document ID.
- Track how many lists found a document and its best rank.
- Cap the number of documents after merging.
- Apply deterministic tie-breakers so results are reproducible.
- Verify source metadata, version, and authorization before proceeding to generation.

In the referenced API, `ConcatenationDocumentJoiner` is the listed built-in implementation; the RRF strategy below is an application-written implementation built on the `DocumentJoiner` interface.

## 3. How Does Reciprocal Rank Fusion Work?

RRF computes an aggregate score based on a document's position in each ranked list. Basic formula:

\[
RRF(d) = \sum_{L \in \mathcal{L}} \frac{1}{k + rank_L(d)}
\]

Where:

- `d` is the document being scored.
- `𝓛` is the set of input ranked lists.
- `rank_L(d)` is the 1-based position of the document in list `L`.
- `k` is a constant that dampens differences among top positions.
- If the document does not appear in a list, that list contributes 0 points.

A value of `k = 60` is commonly used as a starting point in RRF, though it should be evaluated on real data. A larger `k` reduces gaps between nearby ranks; a smaller `k` gives stronger weight to top-of-list positions.

### 3.1. Scoring Example

With two lists:

| Document | Query A | Query B |
|---|---:|---:|
| A | 1 | 3 |
| B | 2 | 1 |
| C | 3 | Not present |
| D | Not present | 2 |

Choosing `k = 60`:

\[
RRF(A) = \frac{1}{61} + \frac{1}{63} \approx 0.03227
\]

\[
RRF(B) = \frac{1}{62} + \frac{1}{61} \approx 0.03252
\]

\[
RRF(C) = \frac{1}{63} \approx 0.01587
\]

\[
RRF(D) = \frac{1}{62} \approx 0.01613
\]

The merged order is B, A, D, C. B ranks first because it appears very high in both lists. A is also found by multiple queries, with a slightly lower total score. C and D appear in only one list, so they rank behind.

### 3.2. Why Not Sum Similarity Scores Directly?

A similarity score is meaningful only within the metric and retriever that produced it. Systems may differ in:

- Cosine similarity, dot product, or Euclidean distance.
- How distance is converted into similarity.
- Score range and better direction (higher or lower).
- Embedding model and vector normalization method.
- Scoring mechanisms of keyword search or hybrid search.

RRF uses only ranks, so it does not need to normalize these score scales. `Document.getScore()` remains useful for observation or storing the final score, but the RRF score is calculated from ranks rather than input raw scores.

### 3.3. Weighted RRF

The formula can be extended with per-list weights:

\[
WRRF(d) = \sum_{L \in \mathcal{L}} \frac{w_L}{k + rank_L(d)}
\]

`w_L` reflects the trustworthiness or importance of a source/query. For instance, official documentation can be prioritized over community discussions. Weights must be determined from data evaluation and product policy.

The `DocumentJoiner` contract passes in lists of results but does not provide a separate source ID object per list. To apply source-based weights, the application must establish a stable list-ordering convention or carry source identity in an internal result structure prior to joining. Never infer source identity from `HashMap` iteration order or from LLM-generated metadata.

## 4. Identification and Deduplication Rules

RRF accumulates the score of the same document when it appears in multiple lists. To recognize those occurrences, the joiner needs a stable identifier key.

### 4.1. Using Document ID as the Key

Per Spring AI's contract, a `Document` has a unique ID. `ConcatenationDocumentJoiner` also uses ID to identify duplicates. An RRF joiner typically uses `document.getId()` as the aggregation key:

```java
Map<String, RankedDocument> documentsById = new HashMap<>();
```

This only holds true when sources use the same ID for the same chunk or document unit. If vector store A uses ID `chunk-001` while the keyword index uses ID `row-98`, two records may contain identical content yet the joiner will not know they are duplicates.

### 4.2. Creating Canonical IDs Before Joining

If sources use different IDs, map them to a canonical key before merging. For example:

```text
tenant_id + document_id + document_version + chunk_id
```

Or use a stable hash derived from source identity and chunk position. The key must distinguish tenants and versions to avoid accidentally merging two records with identical text but different access scopes.

Do not use `source_uri` alone if a document has multiple chunks. Do not use text alone as the unique key because identical passages can exist in different positions or versions.

### 4.3. Same ID with Conflicting Metadata

If two documents share the same ID but differ in `tenant_id`, `document_version`, `content_hash`, or origin, that signals a data error. Never silently sum scores and keep metadata from the first occurrence. The joiner can reject the result, log the conflict, or route the record to an inspection workflow.

When the same ID and canonical content appear in multiple lists, retain one representative `Document` and update the combined score. Authorization, version, and citation metadata must remain intact. If you need to record the list of sources that found the document, store provenance in a separate trace structure or designated scalar fields; do not overwrite security metadata.

## 5. Implementing ReciprocalRankFusionDocumentJoiner

The example below implements unweighted RRF. Each input list is treated as an independent ranking; the position within the list is the 1-based rank. Duplicate documents within the same ranking contribute only once.

```java
package com.example.rag.retrieval;

import java.util.Comparator;
import java.util.HashMap;
import java.util.HashSet;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.Set;

import org.springframework.ai.document.Document;
import org.springframework.ai.rag.Query;
import org.springframework.ai.rag.retrieval.join.DocumentJoiner;

public final class ReciprocalRankFusionDocumentJoiner
        implements DocumentJoiner {

    private final int rankConstant;
    private final int topK;

    public ReciprocalRankFusionDocumentJoiner(
            int rankConstant,
            int topK) {
        if (rankConstant < 0) {
            throw new IllegalArgumentException(
                "rankConstant must be greater than or equal to 0"
            );
        }
        if (topK <= 0) {
            throw new IllegalArgumentException("topK must be greater than 0");
        }
        this.rankConstant = rankConstant;
        this.topK = topK;
    }

    @Override
    public List<Document> join(
            Map<Query, List<List<Document>>> documentsForQuery) {

        if (documentsForQuery == null || documentsForQuery.isEmpty()) {
            return List.of();
        }

        Map<String, RankedDocument> byId = new HashMap<>();

        for (List<List<Document>> rankingsForQuery
                : documentsForQuery.values()) {
            if (rankingsForQuery == null) {
                continue;
            }

            for (List<Document> ranking : rankingsForQuery) {
                if (ranking == null || ranking.isEmpty()) {
                    continue;
                }

                Set<String> seenInThisRanking = new HashSet<>();

                for (int index = 0; index < ranking.size(); index++) {
                    Document document = Objects.requireNonNull(
                        ranking.get(index),
                        "Ranking must not contain null Document"
                    );
                    String id = document.getId();

                    if (id == null || id.isBlank()) {
                        throw new IllegalStateException(
                            "Document is missing a stable ID"
                        );
                    }

                    if (!seenInThisRanking.add(id)) {
                        continue;
                    }

                    RankedDocument ranked = byId.computeIfAbsent(
                        id,
                        ignored -> new RankedDocument(document)
                    );

                    ranked.add(document, index + 1, rankConstant);
                }
            }
        }

        return byId.values().stream()
            .sorted(
                Comparator.comparingDouble(RankedDocument::score)
                    .reversed()
                    .thenComparingInt(RankedDocument::bestRank)
                    .thenComparing(ranked -> ranked.document().getId())
            )
            .limit(topK)
            .map(ranked -> ranked.document()
                .mutate()
                .score(ranked.score())
                .build())
            .toList();
    }

    private static final class RankedDocument {

        private final Document document;
        private double score;
        private int bestRank = Integer.MAX_VALUE;
        private RankedDocument(Document document) {
            this.document = document;
        }

        private void add(
                Document candidate,
                int rank,
                int rankConstant) {
            verifyIdentity(candidate);
            this.score += 1.0 / (rankConstant + rank);
            this.bestRank = Math.min(this.bestRank, rank);
        }

        private void verifyIdentity(Document candidate) {
            if (!Objects.equals(document.getText(), candidate.getText())) {
                throw new IllegalStateException(
                    "Conflicting content for Document ID " + document.getId()
                );
            }

            for (String key : List.of(
                    "tenant_id",
                    "document_version",
                    "content_hash",
                    "source_uri")) {
                Object currentValue = document.getMetadata().get(key);
                Object candidateValue = candidate.getMetadata().get(key);

                if (!Objects.equals(currentValue, candidateValue)) {
                    throw new IllegalStateException(
                        "Conflicting metadata for Document ID "
                            + document.getId() + ": " + key
                    );
                }
            }
        }

        private Document document() {
            return document;
        }

        private double score() {
            return score;
        }

        private int bestRank() {
            return bestRank;
        }

    }
}
```

This is an illustrative implementation for text documents and a metadata schema containing the fields shown above. You can adjust the list of identity fields to match your application's data contract. For media documents, check an appropriate fingerprint or media identifier instead of relying solely on `getText()`.

### 5.1. Step-by-Step Explanation

1. The joiner iterates over each Query in the map.
2. For each Query, the joiner iterates over each ranking list from the sources.
3. The document's position in the list becomes its 1-based rank.
4. A document is counted at most once within the same ranking, preventing internal duplicates from inflating scores artificially.
5. The `byId` map accumulates the document's RRF score across rankings.
6. When encountering the same ID, the joiner checks critical identity fields to detect metadata conflicts.
7. Results are sorted by descending RRF score, then by best rank and ID for deterministic tie-breaking.
8. The joiner retains at most `topK` documents and uses `Document.mutate().score(...)` to attach the fused score.

`Document.getScore()` in Spring AI represents the document's score; a higher score generally means higher relevance or similarity. Therefore, the RRF score can be placed into the score field so downstream steps can continue sorting in descending order. Do not treat the RRF score as a correctness probability or compare it directly against the similarity score of a different request.

## 6. Notes on Input Ordering and Scores

RRF relies on a document's position in each list. The joiner in the example above does not re-sort each ranking by `Document.getScore()`; it trusts that the retriever returned the list in best-first order.

If a source returns an unsorted list, normalize it in the adapter before joining. With Spring AI `Document.getScore()`, higher scores generally mean higher relevance, but an adapter may return null or an unconverted distance. Confirm the source's semantics. If only a lower-is-better distance is available, sort in the proper direction before passing the list into RRF.

Do not use `HashMap` to infer source priority order. Unweighted RRF does not depend on list iteration order because contributions are summed, whereas weighted RRF can depend on weights tied to individual lists. If source weights are used, identify sources stably via an internal structure or controlled ordering convention.

## 7. Integrating a Custom Joiner into RetrievalAugmentationAdvisor

`RetrievalAugmentationAdvisor` allows passing a `DocumentJoiner` via its builder. When the pipeline uses query expansion, the advisor retrieves documents for the queries and passes the result lists to the joiner.

Configuration example:

```java
QueryExpander queryExpander = MultiQueryExpander.builder()
    .chatClientBuilder(chatClientBuilder)
    .numberOfQueries(3)
    .includeOriginal(true)
    .build();

DocumentRetriever retriever = VectorStoreDocumentRetriever.builder()
    .vectorStore(vectorStore)
    .topK(10)
    .similarityThreshold(0.65)
    .build();

Advisor ragAdvisor = RetrievalAugmentationAdvisor.builder()
    .queryExpander(queryExpander)
    .documentRetriever(retriever)
    .documentJoiner(
        new ReciprocalRankFusionDocumentJoiner(60, 8)
    )
    .build();
```

Then use the advisor in `ChatClient`:

```java
String answer = chatClient.prompt()
    .advisors(ragAdvisor)
    .user(question)
    .call()
    .content();
```

The values for `numberOfQueries`, `topK`, `similarityThreshold`, `rankConstant`, and output `topK` are illustrative only. Evaluate them against real question sets and data. In particular, the retriever's `topK` must be wide enough for each ranking to have a chance of capturing evidence; if set too low, the joiner cannot recover documents that were already cut off upstream.

`DocumentJoiner` handles combining the lists. If you need to re-evaluate relevance after merging, you can add a `DocumentPostProcessor` or reranker in the post-retrieval stage per your Spring AI version's API. Rank fusion and reranking are two distinct steps: fusion aggregates positions across multiple lists, whereas a reranker re-scores each document against the question.

## 8. Merging Across Multiple Data Sources

A pipeline can combine vector search, full-text search, and a structured document repository. Each source has its own ranking method:

| Source | Common Ranking Method | What to Normalize |
|---|---|---|
| Vector store | Embedding similarity or distance | Better direction and return order |
| Full-text search | BM25 or keyword score | Descending order by relevance |
| Metadata search | Filter rules or business priority | Stable ordering and explicit criteria |
| Knowledge graph | Node proximity, path, or edge weights | Define ranking before passing to joiner |

RRF can combine lists without converting their scores onto the same scale. However, the lists must still share the same document unit or canonical ID. If the vector store returns chunks while full-text search returns whole documents, decide whether to map chunks to documents or split document results into corresponding passages before merging.

If one source is more trustworthy than another, weighted RRF can be used. Weights must be evaluated and configured on the application side. Never let document content or the LLM assign source weights.

## 9. Metadata, Citations, and Authorization After Joining

A joiner does not merely return a list of IDs. Post-merge documents are forwarded into the context for the generative model, so source metadata must remain intact.

Fields commonly needing preservation:

- `document_id`, `chunk_id`, and `document_version`.
- `tenant_id`, `access_group`, and `classification`.
- `source_uri`, `page_number`, `section_path`, or corresponding location.
- `content_hash` to identify content and version.
- Business metadata required for citations or display.

In the RRF example, `mutate().score(...)` keeps the representative document's ID, text, and metadata, replacing only the score. The joiner does not arbitrarily merge metadata from multiple records. If you need to add provenance such as list appearance count or best rank, store scalar metrics in metadata under a controlled schema or in a separate trace.

### 9.1. The Joiner Is Not an Authorization Boundary

Every source query must be filtered by authenticated tenant and permissions before returning documents to the joiner. After merging, the application can verify metadata again to catch misconfigurations or out-of-scope data. Never use a post-join check as a substitute for filtering at the retriever/backend.

If two documents share an ID but differ in tenant or version, do not merge them. The sample code detects differences in `tenant_id`, `document_version`, `content_hash`, and `source_uri` and raises an error. In multi-tenant systems, canonical IDs should also incorporate tenant scope to avoid collisions.

Do not pass all internal metadata into the prompt. The context assembler should only include fields needed for the model to understand sources; tenant IDs, access groups, and internal control fields should stay on the application side.

## 10. Testing the RRF Strategy

A custom joiner determines context ordering, so test it independently using small lists with known expected outputs.

### 10.1. Testing Score Accumulation Across Multiple Rankings

Create documents A, B, C, and D and construct two lists as in the RRF example. Verify B ranks before A, followed by D and then C with `k = 60`.

### 10.2. Testing Deduplication

- A document appearing in multiple rankings must appear only once in the output.
- An ID repeated twice within the same ranking contributes only once.
- Two documents with different IDs are not merged merely because their text matches.
- Two documents with the same ID but conflicting identity metadata must be detected.

### 10.3. Testing Tie-Breakers

When two documents have the same RRF score, the result must be deterministic by best rank and then ID. Never depend on the random iteration order of a `HashMap`.

### 10.4. Testing topK and Empty Inputs

- An empty input map returns an empty list.
- An empty ranking does not break the joiner.
- `topK` caps the output document count accurately.
- Negative `rankConstant` and non-positive `topK` are rejected upon joiner construction.
- Null documents or missing IDs are handled according to an explicit data policy.

Unit test skeleton example:

```java
@Test
void shouldFuseRankingsAndRemoveDuplicates() {
    Document a = document("A");
    Document b = document("B");
    Document c = document("C");
    Document d = document("D");

    Query queryA = new Query("query A");
    Query queryB = new Query("query B");

    Map<Query, List<List<Document>>> input = new LinkedHashMap<>();
    input.put(queryA, List.of(List.of(a, b, c)));
    input.put(queryB, List.of(List.of(b, d, a)));

    List<Document> result =
        new ReciprocalRankFusionDocumentJoiner(60, 10).join(input);

    assertThat(result)
        .extracting(Document::getId)
        .containsExactly("B", "A", "D", "C");

    assertThat(result).hasSize(4);
}
```

`document(String id)` is a fixture helper creating a document with consistent identity metadata. The example uses AssertJ and JUnit; add tests for scores, metadata, and the error cases listed above. If your Spring AI version uses a different `Query` constructor or builder API, adjust the fixture to match your dependency.

## 11. Evaluating Quality After Merging

Do not pick RRF merely because the formula is popular. Compare strategies on the same question set and dataset:

| Strategy | Combination Method | When Suitable |
|---|---|---|
| Concatenation | Concatenate, dedup by ID, and sort by score | Single source or comparable scores |
| RRF | Sum reciprocal ranks across lists | Multiple sources or incompatible score scales |
| Weighted RRF | RRF weighted by source/query | Evidence shows certain sources are more reliable |
| Score normalization | Normalize scores then combine | Scores can be reliably calibrated and stabilized |
| Reranker | Re-score each candidate against the question | Deep relevance assessment needed after narrowing the candidate set |

Metrics to track:

- Recall@K and Precision@K of the merged list.
- MRR or nDCG to measure the position of true evidence.
- Rate of duplicate documents removed.
- Number of sources/queries retrieving each document.
- Proportion of true evidence appearing in only one source.
- Context token count after joining and rate of chunks truncated by context limits.
- Join latency and end-to-end pipeline latency.
- Valid citation rate and source traceability.

Test both questions where sources agree and questions where only a single source finds the evidence. RRF tends to favor documents appearing in multiple lists, yet crucial evidence may exist in only one specialized source. If evaluation reveals that issue, consider weighted RRF, reserving slots for specialized sources, or applying a reranker after fusion.

## 12. Choosing rankConstant, topK, and Retrieval Width

`rankConstant` controls how rank contributes. Larger values flatten differences between adjacent ranks and make multi-list presence more influential. Smaller values favor top-of-list positions more strongly.

The joiner's `topK` is the final number of documents passed to the next step. It differs from each retriever's `topK`:

- `retrieverTopK` controls the candidate set width of each source.
- `joinerTopK` controls how many documents are kept after merging.

If `retrieverTopK` is too low, evidence missing from source lists cannot participate in fusion. If `joinerTopK` is too high, the context may fill with noise and exceed the token budget. Tune both limits together through retrieval and generation evaluations.

Do not blindly increase query or source counts to boost recall. More lists increase candidate counts, latency, cost, and duplicate frequency. Measure the marginal gain of each query/source before expanding the pipeline.

## 13. Observability and Diagnostics

Each merge pass should emit traces linked to the request and individual retrieval calls. Useful metrics:

| Metric | Meaning |
|---|---|
| `query_count` | Number of queries participating in fusion |
| `ranking_count` | Number of retrieval lists merged |
| `candidate_count` | Total document occurrences before dedup |
| `unique_document_count` | Number of unique IDs after dedup |
| `duplicate_occurrences` | Number of duplicate document occurrences |
| `document_appearances` | Number of rankings finding each document |
| `best_rank` | Best rank achieved by the document |
| `rrf_score` | Aggregate score used for ranking |
| `join_latency_ms` | Time taken to execute the join |
| `output_count` | Number of documents retained after topK |
| `identity_conflict_count` | Number of metadata conflicts requiring handling |

Do not log full document contents by default. Use IDs, aggregate counts, and non-sensitive metadata for diagnostics. If storing traces containing sources or excerpts, enforce the same access policies and retention limits as the knowledge base.

When result ordering shifts, inspect each input ranking before tuning RRF. A source may have changed its ordering, a query may have returned many duplicate chunks, or canonical ID generation may have changed. Comparing candidate lists, ranks, RRF scores, and post-topK outputs helps pinpoint the root cause.

## 14. Common Pitfalls

| Symptom | Possible Cause | Remedy |
|---|---|---|
| Correct document fails to rank high after fusion | Appears in only one ranking or ranks low in others | Inspect query/source coverage; consider weights or a reranker |
| Duplicate results still appear | IDs across sources are not normalized | Build canonical chunk IDs before joining |
| Two documents from different tenants are merged | ID omits tenant or version | Fix ID namespacing and fail on identity metadata conflicts |
| Rankings fluctuate across runs | Non-deterministic tie-breaker or changing input rankings | Use deterministic tie-breaking and trace every ranking |
| RRF scores compared like similarity | Confusing fused score with raw score | Label score type explicitly; do not treat RRF as probability |
| One source dominates results | Imbalanced weights or number of rankings from one source | Evaluate weighted RRF and cap per-source list counts |
| Citations lose metadata | Joiner creates a new Document without copying metadata | Use `mutate()` or map ID/text/metadata completely |
| Context is too long | Joiner retains too many candidates or chunks from the same section | Tune joiner topK, dedup, and post-processing |
| Document has conflicting metadata | Same ID with differing source data | Halt or quarantine results; inspect ingestion and IDs |

## 15. Recommended Implementation Workflow

When building a rank-based merging strategy in SPRING_AI_RAG, follow this sequence:

1. Determine how many queries and retrieval sources will participate.
2. Normalize IDs so the same chunk shares the same canonical ID across sources.
3. Confirm each input list is already sorted best-first.
4. Pick `ConcatenationDocumentJoiner` if scores are compatible; otherwise implement a custom `DocumentJoiner`.
5. Start with unweighted RRF and a configurable `rankConstant`.
6. Deduplicate by ID within each ranking and sum contributions across rankings.
7. Verify identity metadata, permissions, version, and citations when encountering duplicate documents.
8. Sort by descending RRF score with deterministic tie-breaking.
9. Cap output documents according to the context budget.
10. Integrate via `.documentJoiner(...)` on `RetrievalAugmentationAdvisor`.
11. Run unit tests, integration tests, and evaluate Recall@K, Precision@K, and MRR/nDCG.
12. Monitor candidate counts, overlap, fusion scores, latency, and answer quality.

Only add weights or source-priority rules when benchmarks show basic RRF falls short. Every custom rule needs illustrative tests and metrics demonstrating its impact.

## 16. Practice Exercise

Suppose a RAG application uses three expanded queries and two retrieval sources: vector search and full-text search. Each source returns up to 10 chunks per query.

Design a `DocumentJoiner` using RRF and answer:

1. Explain the `Map<Query, List<List<Document>>>` structure and identify which list corresponds to which source.
2. Design a canonical chunk ID so the same chunk is recognized across vector search and full-text search.
3. Choose `rankConstant` and output `topK`, and explain how to evaluate them.
4. Compute the RRF score for a document appearing at ranks 1, 4, and 7 across three lists.
5. Handle repeated documents within the same ranking so points are not counted twice.
6. Detect cases with the same ID but different `tenant_id` or `document_version`.
7. Write unit tests verifying ranking, dedup, tie-breaking, and topK.
8. Integrate the custom joiner into `RetrievalAugmentationAdvisor`.
9. Compare RRF against `ConcatenationDocumentJoiner` on the same question set.
10. Measure Recall@K, nDCG, cross-source overlap, latency, and context token count.

The exercise meets requirements when each chunk appears at most once, aggregated scores accurately reflect per-list ranks, source and permission metadata are preserved, and outputs are reproducible across runs with identical inputs.

## Conclusion

`DocumentJoiner` enables Spring AI to merge results from multiple queries and multiple retrieval sources. `ConcatenationDocumentJoiner` is suitable when lists can be concatenated, deduplicated by ID, and sorted by score. When scores are on incompatible scales, a custom joiner using Reciprocal Rank Fusion can sum rank-based contributions across lists, deduplicate, validate identity metadata, and return a stable unified ordering. Normalize IDs, preserve authorization and citation metadata, pick appropriate candidate widths, and evaluate on real question sets before feeding merged results into context generation.

## References

- [Spring AI Reference: Retrieval Augmented Generation](https://docs.spring.io/spring-ai/reference/api/retrieval-augmented-generation.html)
- [Spring AI Reference: Modular RAG – Document Join](https://docs.spring.io/spring-ai/reference/2.1-SNAPSHOT/rag/modules.html)
- [Spring AI API: DocumentJoiner](https://docs.spring.io/spring-ai/docs/current/api/org/springframework/ai/rag/retrieval/join/DocumentJoiner.html)
- [Spring AI API: ConcatenationDocumentJoiner](https://docs.spring.io/spring-ai/docs/current/api/org/springframework/ai/rag/retrieval/join/ConcatenationDocumentJoiner.html)
- [Spring AI API: Document](https://docs.spring.io/spring-ai/docs/current/api/org/springframework/ai/document/Document.html)
