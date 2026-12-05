# Reducing Duplicate Results and Increasing Source Diversity

When a long document is split into multiple chunks, nearby chunks often share similar embeddings. A vector query can return consecutive chunks from the same document, or even near-identical passages. The topK list then carries high similarity scores yet represents only one or two sources. Other documents containing useful perspectives, conditions, or supporting evidence get pushed down the list.

To make retrieval more useful, two separate issues must be addressed: removing duplicates and selecting a diverse result set. Deduplication removes chunks or documents with duplicate content. Diversification preserves useful results while preventing a single source, topic, or perspective from dominating the entire list. The goal is to broaden coverage while maintaining high relevance to the query.

In Spring AI, `VectorStore` provides candidate retrieval via `SearchRequest`. Applications can add deduplication, reranking, source grouping, or Maximal Marginal Relevance (MMR) steps after retrieving the candidate pool. Some backends support native grouping search, though capabilities and limits vary; the portable `VectorStore` API does not guarantee direct exposure of all these features.

After this lesson, you will be able to:

- Distinguish exact duplicates, near duplicates, and distinct chunks from the same source.
- Design metadata to identify chunks, documents, sources, and versions.
- Remove duplicates at ingestion time and query time.
- Cap the number of results per document or source.
- Use MMR to balance relevance and novelty.
- Leverage Qdrant or Milvus grouping search when appropriate.
- Combine hybrid retrieval, reranking, and source diversity.
- Evaluate quality using relevance, source coverage, and duplicate rate.

## 1. Why does topK often get dominated by a few documents?

A long document can be split into dozens or hundreds of chunks. Adjacent chunks often share headings, terminology, and context. When a query asks about a theme spanning an entire document, multiple chunks from that same document can score high in similarity.

For example, top 8 returns:

| Rank | Document | Chunk | Content |
|---:|---|---|---|
| 1 | policy-access-v3 | 12 | Permission grant conditions |
| 2 | policy-access-v3 | 13 | Permission approval steps |
| 3 | policy-access-v3 | 14 | Permission duration |
| 4 | policy-access-v3 | 11 | Approver roles |
| 5 | policy-access-v3 | 15 | Permission revocation |
| 6 | runbook-iam-02 | 4 | Revocation procedure |
| 7 | iam-overview | 8 | IAM concepts |
| 8 | policy-access-v3 | 16 | Audit log |

The list has eight chunks but only three sources. If the user wants an overview or wants to compare multiple documents, five chunks from a single policy reduce the chance of seeing other sources.

However, multiple chunks from the same document are not always wrong. If a question requires synthesizing sequential steps of a procedure, several chunks from the same runbook may be essential evidence. Diversity policy must depend on query intent.

### 1.1. Three issues to distinguish

| Issue | Example | Handling |
|---|---|---|
| Exact duplicate | Two chunks with identical content due to repeated ingestion | Content hash, stable ID, upsert |
| Near duplicate | Two format variants of a document with nearly identical content | Normalization, MinHash/SimHash, or semantic duplicate check |
| Source concentration | Multiple distinct chunks from the same document/source | Grouping, source cap, MMR, or diversity reranking |

Deduplication and diversity do not replace each other. If two chunks duplicate the same content, drop one copy. If two chunks differ and are both helpful, keep both when the query requires multiple pieces of evidence.

## 2. Define metadata before diversifying

You cannot group by source if ingestion does not store consistent source identifiers. Each chunk should carry metadata describing its relationship to the original document:

| Metadata key | Meaning | Example |
|---|---|---|
| `chunk_id` | Stable chunk identifier | policy-v3-017 |
| `document_id` | Logical document identifier | policy-access-v3 |
| `source_id` | Issuing source or system identifier | security-policy-001 |
| `parent_id` | Parent document or parent section | access-control |
| `chunk_index` | Position of chunk within the document | 17 |
| `content_hash` | Hash of normalized content | SHA-256 |
| `source_type` | Source category | policy, runbook, ticket |
| `publisher_id` | Issuing organization/unit | security-office |
| `version` | Document version | 3 |
| `effective_from` | Effective start date | 2026-01-01 |
| `effective_to` | Effective end date | null |
| `tenant_id` | Tenant scope | tenant-42 |

Do not use `chunk_id` as the source grouping key because every chunk has its own ID. Grouping typically requires `document_id` or `source_id`, depending on your goal.

Distinctions:

- `document_id`: chunks belonging to the same logical document.
- `source_id`: releases or documents originating from the same business source.
- `publisher_id`: documents issued by the same organization.
- `parent_id`: chunks belonging to the same chapter, section, or parent document.

For example, a policy may exist as a PDF, an HTML page, and a backup copy in another store. The three copies have different document IDs yet may share the same source ID. If you want diversity across independent sources, grouping by source ID makes more sense than grouping by document ID.

### 2.1. Keep identifiers stable during re-ingestion

If every document re-ingestion generates random document IDs, the system cannot recognize different versions of the same source. Source caps or grouping will then fail to work properly.

Derive IDs deterministically from business source and version:

    document_id = source_system + source_key + version
    chunk_id = document_id + chunk_index

You can hash or build UUIDs from these components for compact IDs. When a document changes, keep the source ID stable while creating a new document version; this allows grouping by the same source without mixing old and new content.

## 3. Remove duplicates during ingestion

Deduplicating before storage reduces vector count, index size, and noisy candidates. Multiple layers of checks can be applied.

### 3.1. Exact deduplication via content hash

Workflow:

1. Normalize text according to deterministic rules.
2. Generate a hash from the normalized content.
3. Check whether the hash already exists within the same source/tenant scope.
4. If duplicated, update the source link or skip the duplicate per policy.
5. Otherwise, generate a chunk ID and store the vector.

Example pre-hash normalization:

- Normalize Unicode to NFC.
- Normalize line endings and repeated whitespace.
- Strip headers/footers confirmed to be boilerplate.
- Preserve numbers, codes, punctuation, and business-critical wording.

Do not mechanically lowercase everything or strip all punctuation. Changes such as `v1.2` becoming `V12`, `A-B` becoming `AB`, or `not allowed` losing negation markers can alter meaning.

Java example:

~~~java
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.text.Normalizer;

public final class ContentFingerprint {

    private ContentFingerprint() {
    }

    public static String sha256(String content) {
        String normalized = normalize(content);
        try {
            byte[] digest = MessageDigest.getInstance("SHA-256")
                .digest(normalized.getBytes(StandardCharsets.UTF_8));

            StringBuilder hex = new StringBuilder(digest.length * 2);
            for (byte value : digest) {
                hex.append(String.format("%02x", value));
            }
            return hex.toString();
        } catch (NoSuchAlgorithmException exception) {
            throw new IllegalStateException("SHA-256 is unavailable", exception);
        }
    }

    private static String normalize(String content) {
        if (content == null) {
            throw new IllegalArgumentException("content is required");
        }

        return Normalizer.normalize(content, Normalizer.Form.NFC)
            .replace("\r\n", "\n")
            .replace('\r', '\n')
            .replaceAll("[\\t ]+", " ")
            .replaceAll("\\n{3,}", "\n\n")
            .strip();
    }
}
~~~

This is a minimal normalization example. For HTML/PDF documents, clean headers and footers in the parser or document processor per source template. Never strip text merely because it repeats if it is a clause, warning, or legal notice that must be retained.

### 3.2. Near-duplicate detection

Exact hashing misses two texts that are nearly identical apart from a few words, formatting differences, or line order. You can add:

- SimHash: generates similar fingerprints for token-similar text; small Hamming distance suggests a near duplicate.
- MinHash: estimates Jaccard similarity across shingle sets; useful for lightly edited copies.
- Embedding similarity: compares vectors to find passages close in meaning.
- Canonical source/version: uses source ID and version to detect business-level duplicates.

Near-duplicate detection requires thresholds calibrated by data type. Two legal clauses might look almost identical yet differ by a single number or negation word; never merge them automatically solely due to high embedding similarity.

### 3.3. Chunk-level and document-level dedup

A document may appear across multiple copies. Dedup can operate at two levels:

- Chunk-level: merge or drop chunks with duplicate content.
- Document-level: identify documents from the same source or duplicate releases.

If two copies represent different versions, preserve version and effective-date metadata. Current-state queries can filter for active versions; historical queries still need older versions.

## 4. Query-time deduplication

Even when ingestion deduplicates data, a candidate pool can still contain duplicates from distinct sources or closely overlapping chunks. Query-time deduplication cleans the result set per query.

A typical pipeline looks like this:

~~~mermaid
flowchart TD
    A[Query + access permissions] --> B[VectorStore candidate search]
    B --> C[Candidate pool K']
    C --> D[Exact ID / content dedup]
    D --> E[Near-duplicate check]
    E --> F[Relevance reranking]
    F --> G[Source grouping / MMR]
    G --> H[Context token budget]
    H --> I[Final evidence]
~~~

Fetching a candidate pool larger than final K leaves enough options after deduplication and diversification. A starting point might be `candidateK` at 3–5x `finalK`, though this is only a heuristic. If the corpus is small, filters are highly selective, or search cost is high, adjust based on benchmarks.

Example:

~~~java
SearchRequest request = SearchRequest.builder()
    .query(question)
    .topK(candidateK)
    .filterExpression(authorizedFilter)
    .build();

List<Document> candidates = vectorStore.similaritySearch(request);
~~~

After receiving candidates, the application can:

1. Drop chunks whose ID has already appeared.
2. Drop exact duplicates by content hash.
3. Group or cap candidates sharing the same source/document per policy.
4. Rerank remaining candidates.
5. Select `finalK` using a source cap or MMR.

If you deduplicate after fetching only `finalK`, the final list can end up shorter than desired. Oversample within a bounded cap and log `candidate count`, `unique count`, and `final count`.

### 4.1. Do not collapse all chunks of the same document into one

Two chunks from the same document may hold different pieces of evidence. For instance, one chunk states the SLA while another states the owner. A multi-part query may require both.

Instead of always keeping only one chunk per document, choose an appropriate policy:

- `maxChunksPerDocument = 1` for exploratory search or document listings.
- `maxChunksPerDocument = 2` or `3` for RAG requiring multiple pieces of evidence.
- No hard cap when a query explicitly targets a specific document.
- Cap per source while keeping multiple chunks from the same document when they cover different sub-questions.

## 5. Capping results per source

A source cap limits how many results may be selected from the same source/document. It is a simple, explainable way to increase diversity.

Example with `finalK = 8`:

| Policy | Outcome |
|---|---|
| No cap | Could return 7 chunks from one document |
| Max 1 chunk/document | Up to 8 distinct documents |
| Max 2 chunks/document | Allows two complementary passages from one source |
| Max 2 chunks/source | Documents from the same source share the same quota |

A source cap fits well when the goal is surfacing multiple documents. It does not inspect content similarity; two different sources copying identical text can still both pass through.

### 5.1. Fixed caps vs. adaptive caps

Fixed caps are easy to enforce, yet they can hurt recall on queries requiring several passages from one document. Adaptive caps can adjust based on intent:

| Intent | Suggested Policy |
|---|---|
| Topic exploration | Prefer one chunk per document or source |
| Finding the primary document | One representative per document, return link to full doc |
| Single-fact Q&A | One or two chunks per source |
| Multi-step procedure | Allow multiple chunks from the same runbook |
| Comparison | Ensure each subject/source has supporting evidence |
| Query targeting one specific source | Relax cap for the requested source |

Caps must be applied after authorization filters. Never satisfy a relaxed cap by pulling documents outside the tenant or permission scope.

## 6. Maximal Marginal Relevance (MMR)

MMR selects results iteratively based on two factors: relevance to the query and novelty relative to already-selected results. Rather than picking the K results with the highest query similarity, the algorithm weighs whether a candidate adds new information or merely repeats what is already selected.

Common formula:

    MMR(d) = λ × Rel(q, d)
             - (1 - λ) × max Sim(d, s), for s in selected set S

Where:

- `d`: candidate under consideration.
- `q`: query.
- `S`: candidates already selected.
- `Rel(q, d)`: relevance of candidate to the query.
- `Sim(d, s)`: similarity between the candidate and an already-selected result.
- `λ`: trade-off factor between relevance and diversity, from 0 to 1.

When `λ` approaches 1, the algorithm favors relevance. When `λ` is lower, novelty carries more weight. No single `λ` value is optimal for every query; tune it on an evaluation set.

### 6.1. MMR example

Suppose a query asks about revoking permissions. Candidates:

| Candidate | Relevance to query | Similarity to selected result |
|---|---:|---:|
| Chunk A1 – SLA policy | 0.95 | — |
| Chunk A2 – another passage in the same policy | 0.91 | 0.96 |
| Chunk B1 – token revocation runbook | 0.88 | 0.45 |
| Chunk C1 – audit evidence | 0.80 | 0.30 |

Sorting purely by relevance puts A1 and A2 first. MMR may choose A1 first, then pick B1 because B1 remains relevant while overlapping much less with A1. C1 can be chosen next if an audit perspective adds value.

MMR does not mean always picking from a different source. If A2 contains mandatory evidence and other sources do not support the query, high relevance can still lead MMR to select A2.

### 6.2. Normalize scores before computing MMR

Relevance scores and pairwise similarity must sit on comparable scales. One backend may return cosine similarity while another returns distance where smaller is better. Never plug raw distance into the formula as though larger values were better.

You can:

- Map scores to `[0, 1]` via calibration on a development set.
- Use a cross-encoder/reranker to produce consistent relevance scores.
- Shift cosine similarity from `[-1, 1]` to `[0, 1]` via `(cos + 1) / 2`.
- Keep raw scores separately for debugging, while using normalized scores for selection.

If vectors are normalized, cosine similarity equals dot product. Use the same embedding model/profile for both query-document and document-document similarity.

### 6.3. MMR does not replace hard constraints

MMR is a ranking algorithm, not an authorization mechanism. Before computing MMR, strip out documents outside the tenant, wrong versions, or unauthorized records. If a candidate fails a mandatory constraint, a high MMR score does not make it valid.

## 7. Example: implementing MMR in the application layer

Spring AI `VectorStore` provides candidate `Document` objects. To compute MMR, the application needs each candidate's relevance score and vector. Some native backend APIs return vectors alongside results; if you must re-compute embeddings, use the exact model and version used at ingestion. Re-embedding adds cost and latency, so consider fetching vectors from the backend or caching candidate vectors.

The example below uses an application DTO so it does not assume every `VectorStore` exposes identical score/vector fields:

~~~java
import java.util.ArrayList;
import java.util.HashMap;
import java.util.HashSet;
import java.util.List;
import java.util.Map;
import java.util.Set;

import org.springframework.ai.document.Document;

public final class DiversityReranker {

    public record Candidate(
            Document document,
            double relevance,
            float[] embedding) {
    }

    public List<Document> select(
            List<Candidate> candidates,
            int finalK,
            int maxPerSource,
            double lambda) {

        if (finalK <= 0 || candidates.isEmpty()) {
            return List.of();
        }
        if (maxPerSource <= 0) {
            throw new IllegalArgumentException("maxPerSource must be positive");
        }
        if (lambda < 0.0 || lambda > 1.0) {
            throw new IllegalArgumentException("lambda must be between 0 and 1");
        }

        List<Candidate> remaining = new ArrayList<>(candidates);
        List<Candidate> selected = new ArrayList<>();
        Map<String, Integer> sourceCounts = new HashMap<>();
        Set<String> selectedChunkIds = new HashSet<>();

        while (!remaining.isEmpty() && selected.size() < finalK) {
            Candidate best = null;
            double bestScore = Double.NEGATIVE_INFINITY;

            for (Candidate candidate : remaining) {
                validate(candidate);

                String chunkId = candidate.document().getId();
                if (chunkId != null && selectedChunkIds.contains(chunkId)) {
                    continue;
                }

                String sourceId = sourceId(candidate.document());
                if (sourceCounts.getOrDefault(sourceId, 0) >= maxPerSource) {
                    continue;
                }

                double redundancy = 0.0;
                for (Candidate chosen : selected) {
                    redundancy = Math.max(
                        redundancy,
                        cosine01(candidate.embedding(), chosen.embedding())
                    );
                }

                double mmr = lambda * candidate.relevance()
                    - (1.0 - lambda) * redundancy;

                if (mmr > bestScore) {
                    bestScore = mmr;
                    best = candidate;
                }
            }

            if (best == null) {
                break;
            }

            selected.add(best);
            String sourceId = sourceId(best.document());
            sourceCounts.merge(sourceId, 1, Integer::sum);
            if (best.document().getId() != null) {
                selectedChunkIds.add(best.document().getId());
            }
            remaining.remove(best);
        }

        return selected.stream()
            .map(Candidate::document)
            .toList();
    }

    private static String sourceId(Document document) {
        Object source = document.getMetadata().get("source_id");
        if (source != null) {
            return source.toString();
        }

        Object documentId = document.getMetadata().get("document_id");
        if (documentId != null) {
            return documentId.toString();
        }

        String documentId = document.getId();
        if (documentId == null || documentId.isBlank()) {
            throw new IllegalArgumentException(
                "source_id, document_id or a stable Document ID is required"
            );
        }
        return documentId;
    }

    private static void validate(Candidate candidate) {
        if (candidate == null
                || candidate.document() == null
                || candidate.embedding() == null
                || candidate.embedding().length == 0) {
            throw new IllegalArgumentException("Candidate is incomplete");
        }
        if (!Double.isFinite(candidate.relevance())
                || candidate.relevance() < 0.0
                || candidate.relevance() > 1.0) {
            throw new IllegalArgumentException(
                "Relevance must be normalized to [0, 1]"
            );
        }
    }

    private static double cosine01(float[] left, float[] right) {
        if (left.length != right.length) {
            throw new IllegalArgumentException("Embedding dimensions differ");
        }

        double dot = 0.0;
        double leftNorm = 0.0;
        double rightNorm = 0.0;

        for (int i = 0; i < left.length; i++) {
            dot += left[i] * right[i];
            leftNorm += left[i] * left[i];
            rightNorm += right[i] * right[i];
        }

        if (leftNorm == 0.0 || rightNorm == 0.0) {
            throw new IllegalArgumentException("Zero-length embedding");
        }

        double cosine = dot / (Math.sqrt(leftNorm) * Math.sqrt(rightNorm));
        return (Math.max(-1.0, Math.min(1.0, cosine)) + 1.0) / 2.0;
    }
}
~~~

This is an illustrative implementation for small-to-medium candidate pools. For large candidate sets, optimize by caching pairwise similarities, using vectorized operations, or delegating grouping to the backend. `source_id` should always be present in metadata; if missing, falling back to `Document` ID prevents diversity grouping across chunks from the same source.

Before calling `select`, construct `Candidate` objects from `VectorStore` results:

~~~java
List<Document> candidates = vectorStore.similaritySearch(
    SearchRequest.builder()
        .query(question)
        .topK(candidateK)
        .filterExpression(authorizedFilter)
        .build()
);

List<DiversityReranker.Candidate> scored =
    candidateFactory.enrich(question, candidates);

List<Document> finalDocuments =
    diversityReranker.select(scored, finalK, 2, 0.72);
~~~

`candidateFactory` is an application-implemented adapter that obtains normalized relevance scores and vectors for each `Document`. Values for `candidateK`, `finalK`, source cap, and `λ` here are examples only; tune them according to query type, context budget, and benchmarks.

## 8. Grouping search in Qdrant

Qdrant provides a query grouping API to group points by a payload field. This fits well when one document is stored as multiple points and the application wants each document to occupy a capped number of result slots.

Example request:

~~~json
{
  "query": [0.12, -0.31, 0.08, 0.44],
  "group_by": "document_id",
  "limit": 8,
  "group_size": 2,
  "with_payload": ["document_id", "source_id", "chunk_index", "content"],
  "with_vector": false
}
~~~

Meaning:

- `group_by`: payload field used as the grouping key.
- `limit`: maximum number of groups.
- `group_size`: maximum number of points per group.
- `with_payload`: metadata fields to return.

Qdrant's grouping query API was introduced in v1.11.0. The `group_by` field must be a keyword/string or integer payload; create a dedicated payload index on the grouping field for performance. The grouping API currently does not support offset pagination. If a point's payload field holds an array of values, that point can appear in multiple groups.

You can group by `document_id` to keep at most two chunks per document, or by `source_id` if you need source-level diversity. Choose the field matching your goal; grouping by document ID does not stop two copies of the same source from appearing if they carry different document IDs.

The Spring AI `VectorStore` abstraction is not guaranteed to expose Qdrant's full grouping request. When native grouping is needed, call the Qdrant client behind a dedicated adapter and verify server/client versions.

## 9. Grouping search in Milvus

Milvus supports grouping search by a scalar field. Rather than returning many entities from the same document, the search can group by `document_id` and return representative entities from each group.

Key parameters:

| Parameter | Meaning |
|---|---|
| `group_by_field` | Scalar field used for grouping, e.g., `document_id` |
| `limit` | Number of groups to return, not total entities |
| `group_size` | Desired number of entities per group |
| `strict_group_size` | Whether to strive for the exact group size or prioritize filling the group count |

Illustrative logical configuration:

~~~text
group_by_field = "document_id"
limit = 8
group_size = 2
strict_group_size = false
~~~

With `limit = 8` and `group_size = 2`, results can include up to 16 entities. If a group has insufficient matching entries, the actual entity count may be lower. `strict_group_size = true` tries to satisfy `group_size` for each group, which can make queries more expensive.

Grouping search is supported only on specific index types documented by Milvus, including FLAT, IVF_FLAT, IVF_SQ8, HNSW, and certain HNSW/DISKANN/Sparse variants depending on the release. Verify index type and Milvus version before enabling.

Milvus grouping search helps ensure each document gets one group. However, grouping does not determine whether two sources are independent; if identical content is duplicated across two different document IDs, deduplicate or group by source ID.

Like Qdrant, native grouping is not necessarily exposed completely via Spring AI `VectorStore`. Use the native Milvus client through an adapter when you need control over `group_by_field`, `group_size`, and `strict_group_size`.

## 10. Combining grouping, MMR, and reranking

These mechanisms solve three distinct problems:

| Mechanism | Goal | Control Type |
|---|---|---|
| Deduplication | Remove copies with identical content/ID | Hard exclusion |
| Grouping/source cap | Cap results from the same group | Hard quota |
| MMR | Balance relevance and novelty | Soft ranking |
| Cross-encoder reranking | Evaluate query-document relevance more deeply | Relevance ranking |

A common pipeline:

1. Apply authorization and metadata filters.
2. Fetch a candidate pool from vector or hybrid retrieval.
3. Deduplicate exact and near duplicates.
4. Apply a reranker to improve relevance if needed.
5. Apply a source cap or grouping to curb source concentration.
6. Apply MMR to pick results that are both relevant and novel.
7. Trim to fit the context token budget.

Not every pipeline needs all four post-retrieval steps. For simple queries, dedup and a source cap may suffice. For exploratory queries, MMR or grouping widens coverage. For procedural queries needing multiple consecutive steps from one runbook, relax the cap.

### 10.1. Hybrid retrieval and Reciprocal Rank Fusion

Hybrid retrieval combines dense vector search and lexical search to preserve both semantic meaning and exact terminology. Reciprocal Rank Fusion (RRF) merges rankings from multiple lists:

    RRF(d) = sum 1 / (k + rank_i(d))

RRF combines retrievers without forcing raw scores on different scales onto one common scale. However, RRF does not guarantee source diversity on its own. If multiple retrievers all return the same document, that document can still dominate top ranks after fusion.

After RRF, you still need exact/near dedup and source diversity if your use case requires them. Also preserve which retriever found each document for error analysis.

### 10.2. Query decomposition

For multi-part queries, split the query into subqueries and fetch a separate candidate pool for each part. Then merge, deduplicate, and select an evidence set with full coverage.

For example:

- Subquery 1: permission revocation SLA.
- Subquery 2: executing roles.
- Subquery 3: audit evidence.

Running MMR solely on the original query could let one high-similarity topic consume most slots. Separate candidate pools per subquery help retain evidence for every part prior to diversification.

## 11. Source diversity does not mean every source has equal value

An official source may carry far higher authority than copied articles. The goal is not to distribute slots evenly across all sources, but to avoid unnecessary repetition while still prioritizing strong evidence.

Metadata can help assess value:

- `authority_level`: official, internal, community, or unverified source.
- `source_type`: policy, runbook, ticket, FAQ, release note.
- `effective_from`/`effective_to`: validity period.
- `version`: document version.
- `publisher_id`: issuing organization.

Mandatory requirements like tenant, access rights, and query-specified versions should be hard filters. Authority and freshness can participate in reranking or tie-breaking per business policy.

Never intentionally pick a low-quality source just to satisfy a distinct-source count. If only one authoritative document answers the query, keep that document and return fewer results if appropriate.

### 11.1. Diversifying by source, topic, and time

| Dimension | Grouping Key | Goal |
|---|---|---|
| Document | `document_id` | Avoid too many chunks from one document |
| Source | `source_id` | Avoid multiple copies of the same source |
| Publisher | `publisher_id` | Broaden perspectives across issuing units |
| Topic | `topic_id` or subquery | Cover all necessary topics |
| Time/version | `effective_from`, `version` | Avoid returning only one era when history is needed |
| Evidence role | policy, procedure, audit, troubleshooting | Include all needed types of evidence for the question |

Do not apply every dimension simultaneously. Pick the dimensions aligned with query intent and success criteria.

## 12. Selecting results within a context budget

Even after deduplication and diversification, context must still be bounded. Several concise chunks from diverse sources may consume fewer tokens than a couple of huge chunks from one source.

One selection approach:

1. Preserve MMR/relevance ordering.
2. Estimate tokens for each chunk.
3. Select sequentially within the budget.
4. Ensure key subqueries have supporting evidence.
5. Reserve space for the system prompt, question, and answer.

Do not cap only by document count. Cap total tokens and avoid cutting mid-way through critical evidence. If a chunk is long, extract the sub-passage around the evidence sentence or use parent-child retrieval to keep sufficient context.

## 13. Evaluating deduplication and source diversity

If you measure only Recall@K or nDCG@K, a change that makes results more diverse at the expense of missing evidence can be misjudged. Track relevance and diversity together.

### 13.1. Relevance metrics

- Recall@K: are relevant pieces of evidence found?
- Precision@K: how many results in topK are relevant?
- MRR: at what position does the first relevant evidence appear?
- nDCG@K: how well are graded-relevance results ranked?

### 13.2. Diversity metrics

| Metric | Calculation / Meaning |
|---|---|
| Unique source count@K | Number of distinct `source_id` values in topK |
| Source ratio@K | Distinct sources divided by returned result count |
| Duplicate rate@K | Share of results flagged as duplicate/near duplicate |
| Mean pairwise similarity | Average similarity across pairs of results; lower generally means less repetition |
| Max source share | Largest share of results coming from a single source |
| Subtopic coverage | Supported query aspects divided by total required aspects |
| α-nDCG | Ranking metric rewarding coverage of multiple subtopics |

Low mean pairwise similarity is not always better. A single-fact query may legitimately need chunks with overlapping content. Diversity metrics must be interpreted alongside relevance and intent.

### 13.3. Reporting example

| Configuration | nDCG@10 | Recall@10 | Unique source@10 | Duplicate rate | p95 |
|---|---:|---:|---:|---:|---:|
| Vector topK | Measure in practice | Measure in practice | Measure in practice | Measure in practice | Measure in practice |
| Dedup + source cap | Measure in practice | Measure in practice | Measure in practice | Measure in practice | Measure in practice |
| MMR | Measure in practice | Measure in practice | Measure in practice | Measure in practice | Measure in practice |
| Native grouping | Measure in practice | Measure in practice | Measure in practice | Measure in practice | Measure in practice |

Populate figures from the same corpus snapshot and query set. Never conclude MMR is better just because unique source count went up; verify relevance, coverage, and latency.

## 14. Testing diversity scenarios

Build a test suite covering these cases:

1. Multiple chunks with identical hashes from the same source.
2. Near duplicates from PDF and HTML versions of the same document.
3. Distinct chunks from the same document where the query needs a single piece of evidence.
4. Procedural query needing multiple consecutive chunks from the same runbook.
5. Comparison query needing evidence from two or more sources.
6. Exploratory query needing topic diversity.
7. Query requesting a specific source/version.
8. Query without enough independent sources to meet the source quota.
9. Two sources with different IDs but copied content.
10. Missing or inconsistent `source_id` metadata.

Verify that:

- The same chunk ID is never returned twice.
- Exact duplicates are removed.
- Source caps are respected.
- Queries needing multiple chunks from one document can still gather sufficient evidence.
- Authoritative documents are not dropped merely to inflate source count.
- Tenant filters and access permissions are never bypassed.
- Results fit within the context budget.

## 15. Observing in production

To verify whether diversification works in practice, record per-request metrics:

- `candidate_count`: result count from `VectorStore`.
- `unique_chunk_count`: chunk count after exact dedup.
- `unique_document_count`: distinct documents.
- `unique_source_count`: distinct sources.
- `duplicate_removed_count`: candidates dropped as duplicates.
- `source_cap_removed_count`: candidates dropped by quota.
- `final_result_count`: final `Document` count.
- `context_token_count`: total context tokens.
- `mmr_lambda`: parameter value used.
- `mean_pairwise_similarity`: repetition level across results.
- `retrieval_latency`, `dedup_latency`, `rerank_latency`.

Do not log full document contents or sensitive metadata solely to measure diversity. Log pseudonymized IDs, counts, hashes, and aggregate statistics instead.

If unique source count drops suddenly, inspect ingestion metadata and source IDs. If duplicate rate rises, check re-ingestion pipelines, parsers, and versioning. If diversity rises while nDCG drops, MMR lambda or the source cap may be too aggressive.

## 16. Common pitfalls

| Pitfall | Consequence | Fix |
|---|---|---|
| Fetching only `finalK` before deduplicating | Final list ends up short | Oversample `candidateK` within a bounded cap |
| Grouping by `chunk_id` | Every chunk becomes its own group | Group by `document_id` or `source_id` |
| Grouping by document while ignoring source | Copies of the same source still appear | Use `source_id` or a canonical source key |
| Collapsing every chunk from the same document | Loses evidence for multi-part queries | Use an adaptive source cap |
| Setting MMR lambda too low | Picks novel results with poor relevance | Tune on development set and enforce a relevance floor |
| Using raw distance as relevance score | Inverted ranking due to reversed score direction | Normalize scores to a consistent scale |
| Re-embedding candidates with a different model | Pairwise similarity crosses incompatible vector spaces | Use the same model/version or retrieve stored vectors |
| Overly aggressive normalization before hashing | Merges passages with different meanings | Preserve numbers, negations, codes, and versions |
| Deleting older documents as near duplicates | Loses history or differently dated effective versions | Preserve source, version, and effective dates |
| Picking random sources to hit diversity targets | Lowers authority and relevance | Prioritize authoritative sources |
| Assuming RRF increases diversity automatically | One source can still dominate top ranks | Add dedup/grouping/MMR after fusion |
| Skipping relevance measurement after diversification | Higher source count but worse quality | Measure nDCG, Recall, coverage, and diversity together |
| Ignoring native grouping limits | API errors or incorrect queries | Check version, field types, indexes, and pagination |

## Takeaways

- Deduplication removes copies; diversification reduces concentration on a single source or perspective.
- Stable metadata such as `chunk_id`, `document_id`, `source_id`, `publisher_id`, and `version` is essential.
- Exact dedup can use content hashing; near duplicates require SimHash, MinHash, or embedding similarity with validated thresholds.
- Fetch `candidateK` larger than `finalK` so enough candidates remain after dedup and reranking.
- Source caps enforce hard quotas; MMR applies soft ranking balancing relevance and novelty.
- Qdrant grouping uses a payload field `group_by`, `limit`, and `group_size`; it requires appropriate field types, a payload index, and awareness of pagination limits.
- Milvus grouping uses `group_by_field`, `group_size`, and `strict_group_size`; `limit` specifies the number of groups.
- RRF merges rankings but does not guarantee source diversity on its own.
- Never sacrifice required evidence solely to increase the count of distinct sources.
- Evaluate relevance, source coverage, duplicate rate, pairwise similarity, latency, and context tokens together.
- Spring AI `VectorStore` supports candidate retrieval; native grouping and MMR typically require an adapter or application post-processing step.

## References

- [Spring AI – Vector Databases](https://docs.spring.io/spring-ai/reference/api/vectordbs.html): `VectorStore`, `Document`, `SearchRequest`, and similarity search.
- [Qdrant – Search with Grouping](https://qdrant.tech/documentation/search/): grouping points by payload field, group size, and grouping limits.
- [Qdrant – Hybrid Queries](https://qdrant.tech/documentation/hybrid-queries/): grouping inside multi-stage query pipelines.
- [Qdrant – Payload Indexing](https://qdrant.tech/documentation/manage-data/indexing/): payload indexes supporting filters and query planning.
- [Milvus – Grouping Search](https://milvus.io/docs/grouping-search.md): `group_by_field`, `group_size`, `strict_group_size`, and index restrictions.
- [Carbonell and Goldstein – The Use of MMR, Diversity-Based Reranking for Reordering Documents and Producing Summaries](https://www.cs.cmu.edu/afs/cs/Web/People/jgc/publication/MMR_DiversityBased_Reranking_SIGIR_1998.pdf): Maximal Marginal Relevance algorithm.
- [Ragas – Metrics](https://docs.ragas.io/en/stable/concepts/metrics/available_metrics/): evaluating retrieval and RAG.
