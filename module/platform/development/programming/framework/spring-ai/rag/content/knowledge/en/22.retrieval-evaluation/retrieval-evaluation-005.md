# Comparing Splitters, Embeddings, topK, and Thresholds on the Same Question Set

In a **SPRING_AI_RAG** application, retrieval quality is simultaneously shaped by document splitting, the embedding model, the number of results fetched, and the similarity threshold. A good splitter can preserve complete evidence passages yet create too many chunks; an embedding model may understand Vietnamese semantics well yet carry high cost; a large `topK` can boost recall yet inject noise into the context; a high threshold can filter out weak matches yet drop necessary evidence.

To pick the right configuration, you must run alternatives on **the same data snapshot and the same labeled question set**, varying one factor in a controlled manner and recording both quality and cost. You cannot conclude one configuration is better merely because a few test queries produce convincing-looking results. This lesson builds a repeatable retrieval benchmark workflow with Spring AI, from preparing the gold set, designing the experiment matrix, and configuring `TokenTextSplitter`, `EmbeddingModel`, and `SearchRequest`, to analyzing metrics and selecting the final configuration.

## 1. Evaluation Goals and Scope

The experiment needs to answer four groups of questions:

1. **Splitter**: split by structure, paragraph, sentence, or token; which chunk size and overlap retain good evidence without bloating the index?
2. **Embedding**: which model locates the right documents best across the actual language and data domain; is any quality gain worth the latency, token limits, and cost?
3. **TopK**: how many chunks need to be fetched to find sufficient evidence while keeping the context compact?
4. **Similarity threshold**: what filtering level eliminates weak matches without dropping essential passages?

This is a benchmark for **retrieval**. If evaluating final answers as well, hold the chat model, system prompt, query augmenter, reranker, and context budget fixed so you do not confuse generation effects with retrieval effects.

```mermaid
flowchart TD
    A[Corpus snapshot + metadata] --> B[Splitter variants]
    B --> C[Chunk sets + source offsets]
    C --> D[Embedding model variants]
    D --> E[Separate vector indexes]
    Q[Fixed evaluation query set + gold evidence] --> F[Same query runner]
    E --> F
    F --> G[TopK × threshold grid]
    G --> H[Recall / Precision / MRR / nDCG]
    H --> I[Latency / cost / index size]
    I --> J[Compare per-query and aggregate results]
    J --> K[Select on validation; confirm on holdout]
```

## 2. Designing a Fixed Evaluation Question Set

The question set is the anchor of the entire comparison. Every configuration must run on the exact same query set, metadata filters, and definition of correct evidence. If each configuration uses a different set of questions, metric differences may come from question difficulty rather than splitter or embedding quality.

### Components of an evaluation set

Each question should have at least:

| Field | Meaning | Example |
| --- | --- | --- |
| `query_id` | Stable ID of the question | `q-00042` |
| `question` | Verbatim question | “When an API returns HTTP 429, how long must the client wait?” |
| `relevant_sources` | Documents containing evidence | `RUNBOOK-API-04` |
| `gold_spans` | Position of evidence spans in the source document | character offsets or paragraph/page/section |
| `expected_claims` | Claims that must be supported by evidence | “Respect the Retry-After value” |
| `scope` | Tenant, product, environment, time | `production`, `tenant-42` |
| `query_type` | Question category | factual, multi-hop, procedural, comparison |
| `difficulty` | Labeled difficulty level | easy, medium, hard |

Example of a JSONL record:

```json
{
  "query_id": "q-00042",
  "question": "When an API returns HTTP 429, how long must the client wait before retrying?",
  "gold_spans": [
    {
      "document_id": "RUNBOOK-API-04",
      "revision_id": "v3",
      "start_char": 1840,
      "end_char": 2135,
      "relevance": 3
    }
  ],
  "expected_claims": [
    "If the response includes Retry-After, the client must wait according to the header value before retrying."
  ],
  "scope": {
    "environment": "production",
    "tenant_id": "tenant-42"
  },
  "query_type": "procedural",
  "difficulty": "medium"
}
```

`start_char` and `end_char` are offsets within the normalized text of the revision. If the source is a PDF, you can store page, section path, and offset within the page instead of document-wide offsets. What matters is that every splitter can map chunks back to the same source positions.

### Question distribution

Do not rely solely on simple questions rephrased from headings. Sample from anonymized production queries and supplement with expert-authored questions, including:

- Questions asking for a specific fact or definition.
- Questions asking about a multi-step or multi-condition procedure.
- Questions asking for numbers, deadlines, versions, or error codes.
- Comparisons between two concepts or two configurations.
- Vietnamese questions containing English terms, API names, or code.
- Questions requiring combining evidence from multiple passages or documents.
- Questions with no evidence in the corpus to test abstention capability.
- Questions scoped by tenant, environment, or effective date.

Partition the set by query group to report metrics separately. An embedding model may perform well on English questions while struggling on accented Vietnamese questions; an overall average will hide this difference.

### Avoiding leakage and bias from synthetic questions

You can use an LLM to generate questions from documents to expand the evaluation set, but questions generated directly from a chunk often reuse the chunk's exact wording, making retrieval easier than real queries. Require expert review, remove duplicates, add queries from anonymized production logs, and keep a holdout set unused during tuning.

Separate into:

- **Development set**: used to verify the pipeline and fix data issues.
- **Validation set**: used to compare splitters, embeddings, `topK`, and thresholds to select configurations.
- **Holdout test set**: run only after selecting a configuration, to estimate quality on unseen tuning questions.

## 3. Labeling Evidence by Source, Not by Chunk ID

This is the most important rule when comparing splitters. Every splitter produces different chunk IDs and boundaries. If the gold set stores only `chunk_id`, a new splitter configuration will not share the same IDs for comparison; or a splitter that creates three small chunks around the evidence will be counted three times while another splitter creates one large chunk.

Store gold evidence at the **source document + revision + span** level. When ingested, each chunk must retain metadata allowing it to map back to the source region:

```text
source_document_id = RUNBOOK-API-04
source_revision_id = v3
source_start_char = 1600
source_end_char = 2300
chunk_id = RUNBOOK-API-04:v3:chunk-0012
```

When evaluating a chunk, check whether it contains or covers the labeled evidence region. For chunks split across a boundary, you can compute coverage using the union of source intervals of retrieved chunks instead of requiring a single chunk to contain the entire span. Minimum overlap rules or coverage thresholds must be defined before running the benchmark.

For example, gold span `[1000, 1200)` may be covered by two chunks `[900, 1100)` and `[1080, 1300)`. If both chunks appear in the context, the union of their intervals covers the entire evidence. However, if only the first chunk appears, the context covers only 100/200 characters; it cannot yet be considered a full span hit.

These offsets are benchmark data that must be preserved during transformations. Do not assume `TokenTextSplitter` generates `source_start_char` and `source_end_char` automatically; if span-based evaluation is needed, use a transformer that tracks source positions or add a step mapping chunks back to the original document.

### Measuring reachability before retrieval

For each splitter, check across the entire chunk set whether any chunk or union of chunks covers the gold span. If evidence was stripped by the parser, cut off during chunking, or is no longer mappable, that query is **unreachable** for that splitter. Do not count this failure as an embedding or `topK` miss.

Report `Reachability` separately:

\[
Reachability = \frac{\text{number of gold spans coverable by the chunk set}}{\text{total number of gold spans}}
\]

Low reachability points to extraction or splitting problems. Retrieval metrics are only meaningful when the evidence exists in the index.

## 4. Fixing Variables Outside the Experiment

Before running, take a snapshot and document the conditions that must remain invariant:

| Factor | How to Fix It |
| --- | --- |
| Corpus | Same document list, revisions, statuses, and checksums |
| Reader/parser | Same parser, OCR, Unicode normalization, table and code handling |
| Metadata | Same source ID, revision, tenant, ACL, page, and heading path |
| Query set | Same `query_id`, questions, and scopes |
| Gold labels | Same source spans and relevance grades |
| Retrieval filter | Same tenant/ACL/status/effective-time policy |
| Vector database | Same backend type, version, index algorithm, and ANN settings |
| Distance metric | Same metric within an experiment group; note explicitly when incompatible |
| Query rewriting | Disabled or fixed transformer/expander and prompt |
| Reranker | Disabled in retrieval-only benchmarks or fixed model/version |
| Generation | Fixed chat model, prompt, and context budget if evaluating end-to-end |

Do not change the parser, splitter, and embedding simultaneously and then try to conclude which factor improved results. Establish a baseline and run controlled single-variable experiments.

## 5. Comparing Splitters

The splitter determines the content unit that gets embedded and retrieved. Chunks that are too small can lose definitions or conditions; chunks that are too large can mix multiple topics and lower precision; overlap can preserve sentences across boundaries at the cost of more chunks and higher storage.

### Splitter groups to test

| Strategy | Splitting Method | Strengths | Risks |
| --- | --- | --- | --- |
| Fixed token | Split by token count | Easy to control size and context | Can slice across sentences, tables, or procedure steps |
| Token + punctuation | Split by token, align to suitable punctuation boundaries | Better preserves natural sentences in many texts | Lacks awareness of heading structure or document semantics |
| Sentence-based | Group a number of sentences per chunk | Keeps sentences intact | Very long sentences or tables/code are hard to handle |
| Paragraph-based | Use paragraphs as units | Preserves flow of exposition | Paragraphs that are too long or too short are uneven |
| Structure-aware | Split by heading, section, table, method, or block | Preserves structure and heading paths | Requires custom parsers and logic per document type |
| Semantic splitting | Split when topic/semantics shift | Can keep related ideas in one chunk | Extra analysis step; results can be hard to reproduce |

Spring AI provides `TextSplitter` and `TokenTextSplitter` in its ETL pipeline. Sentence, paragraph, structure-aware, or semantic strategies can be implemented as a `DocumentTransformer` depending on the data source; do not assume every strategy in the table is a built-in Spring AI class. [Spring AI ETL Pipeline](https://docs.spring.io/spring-ai/reference/api/etl-pipeline.html)

### TokenTextSplitter in Spring AI

`TokenTextSplitter` splits text by tokens and allows configuring chunk size, overlap, minimum chunk length, and punctuation marks. In Spring AI 2.1.0, documented defaults include chunk size 800 tokens, overlap 0, minimum chunk size 350 characters, minimum chunk length to embed 5, maximum 10,000 chunks, keeping separators, and using `CL100K_BASE` as the default encoding.

Configuration example:

```java
import org.springframework.ai.transformer.splitter.TokenTextSplitter;

TokenTextSplitter splitter = TokenTextSplitter.builder()
        .withChunkSize(600)
        .withChunkOverlap(80)
        .withMinChunkSizeChars(200)
        .withMinChunkLengthToEmbed(10)
        .withKeepSeparator(true)
        .build();

List<Document> chunks = splitter.apply(sourceDocuments);
```

Overlap must be smaller than chunk size. It counts toward chunk size, repeating trailing tokens of the previous chunk at the start of the next chunk. This helps preserve sentences or conditions near boundaries, but repeated content is embedded and stored multiple times, increasing index size and cost. [Spring AI TokenTextSplitter](https://docs.spring.io/spring-ai/reference/api/etl-pipeline.html)

### Splitter test matrix

Test multiple sizes and overlaps, for example:

| Group | Chunk size | Overlap | Purpose |
| --- | ---: | ---: | --- |
| S1 | 300 | 0 | Small chunks, higher focus |
| S2 | 500 | 0 | Medium chunks, no overlap |
| S3 | 800 | 0 | Baseline matching Spring AI defaults |
| S4 | 500 | 50 | Measure benefit of moderate overlap |
| S5 | 800 | 100 | Measure overlap on large chunks |
| S6 | By section | 0 or boundary-aligned | Structure-aware baseline |

These numbers are experimental configurations, not fixed recommendations. If your data consists mostly of code, tables, or heading-heavy policies, add specialized splitters while keeping source parsing constant across configurations.

### Splitter-specific metrics

Beyond Recall@K and Precision@K, record:

- Reachability of gold spans.
- Chunks per document and total chunk count.
- Chunk token/character distribution: p50, p90, p95, min, and max.
- Proportion of chunks that are too short, empty, or dropped.
- Proportion of chunks spanning multiple unrelated headings/topics.
- Duplicate content across chunks due to overlap.
- Total tokens to embed, ingestion time, and index size.

A splitter that nudges Recall@10 up slightly while doubling chunk count may not be a good choice if embedding, storage, and query costs exceed the budget.

## 6. Comparing Embedding Models

An embedding model turns queries and chunk content into vectors for comparison in semantic space. When changing models, re-embed the entire chunk set of the corresponding splitter configuration and use the exact same model/embedding space on the query side.

### Attributes that must be recorded

| Attribute | Why It Matters |
| --- | --- |
| Provider and model ID | Similarly named models may be different revisions |
| Model version or deployment revision | Ensures reproducible runs |
| Vector dimension | Must match index schema |
| Similarity/distance metric | Scores and rankings can change with the metric |
| Supported languages | Measure Vietnamese, English, and mixed-term queries separately |
| Query/document task type | Some providers configure separate inputs for queries and documents |
| Prefix/instruction | Different prefixes can produce different embeddings |
| Token limit and truncation | Oversized chunks may be rejected or silently truncated |
| Latency, batch size, rate limit | Affects ingestion time and operating costs |
| Dimension reduction | Can save storage yet impact quality |

Spring AI's `EmbeddingModel` provides `embed(...)`, `embed(Document)`, and `dimensions()`. Each model creates its own vector space; two models sharing the same dimensionality does not mean their vectors are compatible. If you write chunks with model A and embed queries with model B, results may look valid yet be semantically meaningless. Create a separate index per model/configuration and never mix vectors across models. [Spring AI Embeddings Model API](https://docs.spring.io/spring-ai/reference/api/embeddings.html) · [Spring AI Vector Databases](https://docs.spring.io/spring-ai/reference/api/vectordbs.html)

### Query embedding and document embedding

Some models use different task types or instructions for documents versus queries. For instance, documents may be embedded with task `RETRIEVAL_DOCUMENT`, while queries use `RETRIEVAL_QUERY`. Use the matching configuration pair per provider documentation; do not blindly apply the same prefix to both sides if the model requires separation.

For each embedding candidate, record:

- model and revision;
- actual dimensions;
- task type/document instruction;
- query instruction;
- normalization and distance metric;
- token limits and truncation policy.

Do not compare raw similarity scores across models as if they share the same scale. Compare rankings and metrics on the gold set; thresholds must be calibrated independently for each model.

## 7. Comparing topK and Similarity Threshold

Spring AI `SearchRequest` provides `topK` and `similarityThreshold`. `topK` is the maximum number of nearest results to retrieve; `similarityThreshold` is the minimum similarity score required to keep a result. `SearchRequest` defaults to `topK = 4` and threshold `0.0`; threshold 0 accepts all scores, while 1.0 requires an exact match on the API's similarity scale.

Example:

```java
import org.springframework.ai.rag.Query;
import org.springframework.ai.rag.retrieval.search.VectorStoreDocumentRetriever;
import org.springframework.ai.vectorstore.VectorStore;

VectorStoreDocumentRetriever retriever = VectorStoreDocumentRetriever.builder()
        .vectorStore(vectorStore)
        .topK(10)
        .similarityThreshold(0.65)
        .build();

List<Document> results = retriever.retrieve(new Query(question));
```

`VectorStoreDocumentRetriever` supports `topK`, threshold, and metadata filters. Thresholding in Spring AI `SearchRequest.Builder` is documented as a client-side post-processing step; thus, if the backend returns K candidates and the threshold filters some out, the final count can be fewer than K. Do not assume the system backfills candidates from rank K+1. Verify the semantics of your adapter/backend and record actual result counts. [VectorStoreDocumentRetriever API](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/rag/retrieval/search/VectorStoreDocumentRetriever.html) · [SearchRequest.Builder API](https://docs.spring.io/spring-ai/docs/2.1.0-M1/api/org/springframework/ai/vectorstore/SearchRequest.Builder.html)

### How does topK affect results?

- Small K: compact context and less noise, but may miss deeper evidence.
- Large K: increases chances of finding enough evidence, but may add duplicate or irrelevant chunks, raising tokens and latency.
- K should be evaluated across multiple values, never picked from a single query.

### How does threshold affect results?

- Low threshold: retains more candidates, raising potential recall while precision may drop.
- High threshold: removes weak matches, potentially boosting precision while lowering recall and causing underfill.
- Thresholds mean different things across embedding models, metrics, backends, and adapters; do not reuse a single number across all configurations.

### topK and threshold test matrix

Example grid:

| Parameter | Tested Values |
| --- | --- |
| `topK` | 3, 5, 8, 10, 15, 20 |
| `similarityThreshold` | 0.0, 0.50, 0.60, 0.70, 0.80, 0.90 |

Run every pair in the grid on the same query set for each chosen splitter–embedding pair. Record returned counts, counts filtered out by the threshold, and the rate of queries returning fewer than K results. If you need to cleanly isolate threshold impact from `topK`, fetch a fixed candidate depth larger than K, apply the threshold, and then slice to K in the evaluation harness; also run one pass using exact production semantics to verify real deployment behavior.

## 8. Designing Staged Experiments

Running every combination upfront can cause index counts and embedding runs to explode quickly. Use a multi-stage workflow.

### Stage A — Baseline

Select a simple splitter, a current embedding model, and current `topK` and threshold. Run the full query set, saving ranked results, metrics, latency, chunk counts, and cost. This serves as the comparison baseline.

### Stage B — Splitter sweep

Hold the embedding model, vector backend, metric, query set, `topK`, and threshold fixed. Build a separate index per splitter and compare reachability, Recall@K, Precision@K, MRR, nDCG, chunk count, and ingestion cost.

### Stage C — Embedding sweep

Hold the selected splitter fixed and vary the embedding model. Re-embed the entire chunk set for each model using a separate index and corresponding query embeddings. Compare metrics, embedding cost, latency, dimensions, and performance across languages/query types.

### Stage D — TopK/threshold sweep

For each promising splitter–embedding pair, run the `topK × threshold` matrix. Compare quality and final context length, especially underfill and empty retrieval rates.

### Stage E — Interaction check

Factors can interact: a splitter that excels with model A may not excel with model B; a threshold that works at `topK=5` may not suit `topK=20`. Take top combinations and run a small factorial check to confirm interactions before finalizing.

```mermaid
flowchart TD
    A[Baseline] --> B[Splitter sweep: keep embedding fixed]
    B --> C[Select 2–3 good splitters]
    C --> D[Embedding sweep: re-embed per model separately]
    D --> E[Select splitter–embedding pair]
    E --> F[Grid topK × threshold]
    F --> G[Interaction check]
    G --> H[Holdout confirmation]
```

## 9. Example Benchmark Configuration Matrix

An experiment configuration should have a clear ID and parameters:

| Config ID | Splitter | Embedding | topK | Threshold |
| --- | --- | --- | ---: | ---: |
| `base-01` | token-800-0 | model-A-v1 | 4 | 0.00 |
| `split-01` | token-300-0 | model-A-v1 | 4 | 0.00 |
| `split-02` | token-500-50 | model-A-v1 | 4 | 0.00 |
| `split-03` | structure-aware-v1 | model-A-v1 | 4 | 0.00 |
| `embed-01` | token-500-50 | model-B-v2 | 4 | 0.00 |
| `search-01` | token-500-50 | model-B-v2 | 5 | 0.60 |
| `search-02` | token-500-50 | model-B-v2 | 10 | 0.60 |
| `search-03` | token-500-50 | model-B-v2 | 10 | 0.75 |

Each run should also record `corpus_snapshot`, `query_set_version`, `gold_label_version`, `vector_store_version`, `distance_metric`, `index_parameters`, `embedding_dimensions`, `timestamp`, and benchmark source code revision.

## 10. Running the Same Query Set with Spring AI

The example below illustrates building a chunk set and configuring a retriever for one case. The benchmark harness repeats this process for each splitter, embedding index, `topK`, and threshold.

```java
import java.util.List;

import org.springframework.ai.document.Document;
import org.springframework.ai.rag.Query;
import org.springframework.ai.rag.retrieval.search.VectorStoreDocumentRetriever;
import org.springframework.ai.transformer.splitter.TokenTextSplitter;
import org.springframework.ai.vectorstore.VectorStore;

// 1. Split the same document snapshot with the current splitter configuration.
TokenTextSplitter splitter = TokenTextSplitter.builder()
        .withChunkSize(500)
        .withChunkOverlap(50)
        .build();

List<Document> chunks = splitter.apply(sourceDocuments);

// 2. Write chunks to the index configured with the experiment's embedding model.
// Each embedding model / splitter configuration uses a separate index.
vectorStore.add(chunks);

// 3. Run one retrieval configuration.
VectorStoreDocumentRetriever retriever = VectorStoreDocumentRetriever.builder()
        .vectorStore(vectorStore)
        .topK(10)
        .similarityThreshold(0.65)
        .build();

for (EvaluationQuestion evaluationQuestion : evaluationQuestions) {
    long startedAt = System.nanoTime();
    List<Document> retrieved = retriever.retrieve(
            new Query(evaluationQuestion.question()));
    long elapsedNanos = System.nanoTime() - startedAt;

    // Record query_id, config_id, rank, document_id, source offsets,
    // score, latency, and comparison results against gold spans.
    resultSink.record(evaluationQuestion, retrieved,
            java.time.Duration.ofNanos(elapsedNanos));
}
```

`sourceDocuments`, `vectorStore`, `evaluationQuestions`, and `resultSink` are harness dependencies. A minimal contract for question data and result recording can be declared as:

```java
import java.util.List;
import java.time.Duration;

import org.springframework.ai.document.Document;

record EvaluationQuestion(String queryId, String question) { }

@FunctionalInterface
interface RetrievalResultSink {
    void record(EvaluationQuestion question, List<Document> retrieved, Duration latency);
}
```

`vectorStore` in the example must be configured with the matching `EmbeddingModel` and index dimensions. When switching embedding models, create a new store/index or isolated namespace with an appropriate schema; never write vectors from a new model into an old index merely because the dimensions happen to match.

### Record configurations rather than relying on defaults

Always set `topK` and `similarityThreshold` explicitly in benchmarks. The defaults `topK = 4` and threshold `0.0` are handy to start with, but they are not optimal for every corpus.

## 11. Defining Retrieval Metrics

Let `Rel(q)` be the set of gold evidence targets for question `q`; `TopK(q)` is the first K results after applying the retrieval configuration.

### Recall@K

The proportion of correct evidence found in top K:

\[
Recall@K(q) = \frac{|CoveredGoldSpans(TopK(q))|}{|GoldSpans(q)|}
\]

`CoveredGoldSpans(TopK(q))` is the set of distinct gold spans covered by the union of source offsets of chunks in top K under the defined rule. A gold span is counted only once even if multiple chunks overlap it. Recall is critical when missing evidence carries high risk, such as policies, operations, and multi-condition questions.

### Precision@K

The proportion of results in top K that are relevant:

\[
Precision@K(q) = \frac{\text{number of relevant results in top K}}{K}
\]

If thresholding causes fewer than K results to be returned, state the calculation clearly. You can use K as the denominator to reflect missing slots as non-hits, while also reporting `Precision@Returned` using the actual returned count. Never change conventions between configurations.

### Hit Rate@K

The proportion of queries having at least one relevant piece of evidence in top K:

\[
HitRate@K = \frac{1}{|Q|}\sum_{q \in Q} I(|CoveredGoldSpans(TopK(q))| > 0)
\]

Hit Rate is easy to read for smoke tests, yet it does not reveal how much evidence the system found when a question requires multiple passages.

### Mean Reciprocal Rank (MRR)

MRR measures the position of the first relevant result:

\[
MRR = \frac{1}{|Q|}\sum_{q \in Q}\frac{1}{rank_q}
\]

If there is no relevant result, the query's reciprocal rank is 0. MRR suits cases where the first chunk heavily influences generation.

### nDCG@K

nDCG measures ranking quality with graded relevance levels, e.g., 0 = irrelevant, 1 = weakly related, 2 = partial support, 3 = direct evidence. DCG:

\[
DCG@K = \sum_{i=1}^{K}\frac{2^{rel_i}-1}{\log_2(i+1)}
\]

\[
nDCG@K = \frac{DCG@K}{IDCG@K}
\]

nDCG is useful when rank order matters and evaluators can assign relevance grades rather than binary right/wrong labels.

### Additional metrics

| Metric | Meaning |
| --- | --- |
| Reachability | Whether gold evidence still exists in the chunk set after splitting |
| Empty result rate | Rate of queries returning zero results after thresholding |
| Underfill rate | Rate of queries returning fewer than K results |
| Duplicate ratio | Rate of duplicate or near-duplicate results in top K |
| Context recall | Coverage of required evidence in the final context |
| Context precision | Proportion of final context genuinely relevant to the question |
| Latency p50/p95 | Typical and tail retrieval latency |
| Index size | Index storage size and vector count |
| Embedding cost | Cost or time to embed the corpus |

Never use a single metric to pick a configuration. High recall with very low precision can flood context with noise; high precision with low reachability may mean the splitter dropped documents.

## 12. Fair Comparisons Across Configurations

For each query, run all configurations and store metrics keyed by `query_id`. This is a paired comparison: the exact same question runs across different configurations. Next, compute macro averages across queries and analyze by question group.

Example results table:

| Config | Reachability | Recall@5 | Recall@10 | Precision@5 | MRR | nDCG@10 | p95 ms |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `base-01` | 0.98 | 0.71 | 0.83 | 0.78 | 0.69 | 0.76 | 120 |
| `split-02` | 1.00 | 0.76 | 0.88 | 0.74 | 0.73 | 0.79 | 128 |
| `embed-01` | 1.00 | 0.81 | 0.91 | 0.80 | 0.78 | 0.85 | 145 |
| `search-03` | 1.00 | 0.77 | 0.86 | 0.89 | 0.79 | 0.87 | 139 |

The numbers above illustrate presentation format only and are not measurements from an actual project. Real reports must include query counts, dataset versions, confidence intervals, and run conditions.

### Analysis by question group

Beyond overall metrics, slice by:

- pure Vietnamese, English, and mixed-language queries;
- factual, procedural, multi-hop, and comparison questions;
- questions containing error codes/APIs/versions;
- PDF, Markdown, HTML, code, or table documents;
- questions with multiple gold spans versus a single span;
- answerable versus unanswerable questions.

A configuration might raise the overall average while dropping sharply on a rare, critical question group. Inspect failure cases and do not let high-volume question groups drown out small, high-risk groups.

### Confidence intervals and stability

Because configurations run on the same query set, compute per-query differences. You can use paired bootstrap over query IDs to estimate confidence intervals for Recall@K or nDCG differences. If the ANN index involves randomness, fix the seed if the backend supports it or run multiple trials and report variance. Do not declare a configuration better based on a small, unstable difference.

## 13. Example Metric Calculation on One Question

Suppose a question has four gold evidence targets: `A`, `B`, `C`, `D`. The top 5 results of configuration X are labeled:

| Rank | Result | Gold Target Covered | Relevance Grade |
| ---: | --- | --- | ---: |
| 1 | Chunk 17 | A | 3 |
| 2 | Chunk 42 | None | 0 |
| 3 | Chunk 43 | B | 2 |
| 4 | Chunk 71 | None | 0 |
| 5 | Chunk 90 | C | 3 |

Then:

- Recall@5 = 3/4 = 0.75.
- Precision@5 = 3/5 = 0.60.
- HitRate@5 = 1.
- Reciprocal rank = 1/1 = 1 because the first relevant result is at rank 1.
- nDCG@5 uses grades `[3, 0, 2, 0, 3]` and the IDCG of the four targets to measure ranking.

If a different splitter splits target `B` into two chunks that each contain part of the same evidence span, do not count them as two distinct targets. Use source-span coverage to compare on the exact same unit of evidence.

## 14. Evaluating Embeddings Without Confusing Them with Dimensions

An embedding model with higher dimensionality is not automatically better. Quality depends on how the model learns semantics, training data, language support, domain, task type, and vector normalization. Dimensionality affects memory, index size, and speed; it is not a quality metric.

When comparing two models:

1. Use the same chunk set and metadata.
2. Create a separate index for each model.
3. Embed documents and queries with compatible configurations of the same model.
4. Use the same query set, filters, backend, ANN settings, and initial `topK`.
5. Calibrate thresholds separately for each model.
6. Compare retrieval metrics, latency, ingestion cost, and query cost.
7. Verify dimensionality and vector-space compatibility before writing data.

In Spring AI, `VectorStore.add(...)` uses the embedding model configured on the store to generate vectors from `Document` objects. If the application generates embeddings itself and uses `upsert` or query-vector search, ensure document and query vectors live in the exact same embedding space. Spring AI documentation warns that vectors with the same width from different embedding spaces can still yield seemingly valid yet meaningless results. [Spring AI Embeddings](https://docs.spring.io/spring-ai/reference/api/embeddings.html) · [Spring AI Vector Databases](https://docs.spring.io/spring-ai/reference/api/vectordbs.html)

## 15. Evaluating Thresholds via Score Distributions

Thresholds should not be chosen by glancing at a few high scores. For each embedding model and backend, collect score distributions of:

- query–chunk pairs with direct evidence;
- query–chunk pairs that are partially relevant;
- query–chunk pairs that are irrelevant;
- query groups in different languages or domains.

Plot histograms or percentiles for each group, then pick candidate thresholds and measure precision/recall on the validation set. If positive and negative scores overlap heavily, a single threshold cannot separate them cleanly; consider a reranker, hybrid search, or query expansion.

In Spring AI, `similarityThreshold` lies in `[0,1]` and acts as a lower bound on similarity score; threshold 0 accepts all results. Never treat a threshold of 0.7 on model A as the same confidence level as 0.7 on model B. Calibrate each configuration and inspect how the adapter maps backend metrics.

Since thresholding may filter after the backend returns topK candidates, record:

- `requested_top_k`;
- `returned_count` after thresholding;
- `filtered_count` if provided by the adapter or harness;
- `threshold`;
- `empty_result` and `underfill`.

If production always needs K results, consider fetching a larger candidate depth than K, applying the threshold, and trimming context afterward. However, never auto-lower the threshold when results are scarce if doing so injects irrelevant chunks into context or breaks abstention policies.

## 16. Separating Retrieval Evaluation from Answer Evaluation

A retriever may locate the right evidence while the model still answers wrongly by ignoring context, misreading conditions, or fabricating claims. Conversely, an answer may look correct from the model's prior knowledge even when the retriever missed the source. Measure the two layers separately:

| Layer | What Is Evaluated | Tools / Metrics |
| --- | --- | --- |
| Retrieval | Does the right evidence appear in ranked results? | Recall@K, Precision@K, HitRate, MRR, nDCG, reachability |
| Context assembly | Is the final context sufficient and low-noise? | Context recall/precision, token count, duplicate ratio |
| Generation | Is the response relevant, faithful to context, and accurately cited? | Relevancy, faithfulness, fact checking, citation correctness |

Spring AI includes `RelevancyEvaluator` to assess responses against queries and context, along with `FactCheckingEvaluator` to verify claims against documents. They are useful for answer evaluation and integration tests, yet they do not replace Recall@K or MRR in retrieval benchmarks. [Spring AI Evaluation Testing](https://docs.spring.io/spring-ai/reference/api/testing.html)

If running end-to-end:

- Use the same chat model and version.
- Use the same system prompt and output format.
- Use the same context token budget.
- Keep temperature and generation options fixed.
- Vary only the retrieval configuration under evaluation.
- Store retrieval results and responses separately so you know which layer failed.

## 17. Optimizing Cost and Performance

Retrieval quality must be weighed alongside full-lifecycle costs:

| Cost | What Drives It Up | How to Track |
| --- | --- | --- |
| Ingestion | Many chunks, large overlap, expensive embedding model | Total chunks, embed tokens, requests, build time, cost |
| Storage | High dimensions, redundant chunks, multiple indexes | Vector count, dimensions, index size |
| Query embedding | Model latency and request volume | p50/p95, tokens/query, provider cost |
| Vector search | Large `topK`/candidate depth, ANN config, filters | Search latency, CPU, QPS, p95 |
| Context/generation | Large `topK`, long chunks, overlap duplicates | Context tokens, input tokens, answer latency |
| Evaluation | Many configs, repeated runs, LLM judges | Queries/config, model calls, evaluator cost |

Do not compare cost per query alone. A large-overlap splitter can raise ingestion and storage costs without noticeably increasing query cost; an expensive embedding model raises both ingestion and query costs. Reports should cover both one-time index build cost and ongoing operating cost per 1,000 queries.

## 18. Criteria for Selecting the Final Configuration

Before running the benchmark, define targets and constraints:

- Minimum Recall@K for critical question groups.
- Minimum Precision@K or Context Precision to keep context clean.
- Maximum p95 latency.
- Embedding and storage budgets.
- Maximum empty result / underfill rate.
- Strict enforcement of tenant/ACL isolation and provenance thresholds.

Configurations can be selected using this workflow:

1. Eliminate configurations with low reachability where the splitter loses evidence.
2. Eliminate configurations failing minimum recall on critical query groups.
3. Among remaining configurations, compare precision, nDCG, and context token count.
4. Eliminate configurations exceeding p95 latency or budget limits.
5. Pick the lowest-cost configuration meeting quality targets, or use a Pareto frontier to inspect trade-offs.
6. Rerun the winning configuration on the holdout set and confirm with end-to-end tests.

Do not pick a configuration based on a single composite score. If a composite score is needed, publish weights and business rationale, while keeping the component metric table visible so reviewers see the trade-offs.

## 19. Failure Analysis: Inspecting Miss Cases

Every query failing to find gold evidence must be categorized by root cause:

| Failure type | Symptom | How to Handle |
| --- | --- | --- |
| `UNREACHABLE` | Gold span is not covered by any chunk set | Fix parser/splitter or source-offset mapping |
| `NOT_INDEXED` | Right chunk exists yet missing from index | Check ingestion, batch failures, and revisions |
| `EMBEDDING_MISS` | Right chunk is in index yet ranked low | Try embedding model, metadata-in-text, query/doc instructions |
| `TOPK_CUTOFF` | Gold chunk appears right after position K | Increase K or improve ranking |
| `THRESHOLD_FILTERED` | Gold chunk was in candidates yet filtered out by threshold | Calibrate threshold per model/backend |
| `FILTER_MISMATCH` | Metadata filter excluded valid document | Check tenant/status/version/scope |
| `ANN_RECALL_LOSS` | Exact search finds it yet ANN search misses it | Check index parameters and candidate depth |
| `GOLD_LABEL_ERROR` | Evidence label is wrong or missing | Review and fix gold set |

Failure classification identifies the exact variable to change. Increasing `topK` will not fix `UNREACHABLE`; swapping the embedding model will not fix a broken filter; lowering the threshold will not recover an uningested chunk.

## 20. Checklist for Reproducible Benchmarks

Before running:

- [ ] Corpus snapshot and revision are fixed.
- [ ] Parser, normalization, and metadata schema are versioned.
- [ ] Query set has IDs, scopes, and question groups.
- [ ] Gold labels rely on source spans/documents, not chunk IDs alone.
- [ ] Validation set and holdout test set are separated.
- [ ] Each splitter creates its own chunk set while preserving source offsets.
- [ ] Each embedding model has its own index, with query/document vectors in the same space.
- [ ] Backend, distance metric, and ANN parameters are fixed.
- [ ] `topK` and `similarityThreshold` are explicitly configured.
- [ ] Query expansion/reranker/generation are disabled or fixed.

After running:

- [ ] Report Reachability, Recall@K, Precision@K, HitRate, MRR, and nDCG.
- [ ] Report empty results, underfill, duplicate ratio, and failure categories.
- [ ] Report p50/p95 latency, index size, build time, and embedding cost.
- [ ] Break down Vietnamese, multi-step, code/API, and high-risk groups separately.
- [ ] Run paired comparisons on the same query IDs with confidence intervals.
- [ ] Validate the winning configuration on the holdout set.
- [ ] Save configuration, model version, index version, and raw results for reproducibility.

## 21. Deployment Workflow in Spring AI RAG

1. Normalize the corpus and build a gold set with source spans and query IDs.
2. Choose a baseline splitter and embedding model, and build the baseline index.
3. Run the splitter sweep with embedding and retrieval settings fixed.
4. Check reachability, select splitter candidates, and re-index.
5. Run the embedding sweep; give each model its own index, right dimensions, and query/document setup.
6. Run the `topK × threshold` grid on the same query set.
7. Compute per-query retrieval metrics, aggregate by group, and analyze failure cases.
8. Measure latency alongside ingestion, storage, and query costs.
9. Select the configuration on the validation set per defined targets.
10. Confirm on the holdout set and run answer evaluation if needed.
11. Record the chosen configuration for deployment and monitor drift over time.

Comparing splitters, embeddings, `topK`, and thresholds on the same question set shows teams exactly which configurations improve evidence discovery, which only inflate chunk counts or costs, and at which step errors arise. When gold labels are anchored to original sources, each embedding model uses its own index, retrieval parameters are swept systematically, and results are verified on a holdout set, RAG configuration decisions rest on measurable evidence rather than impressions from a few trials.

## References

- [Spring AI 2.1.0 — ETL Pipeline](https://docs.spring.io/spring-ai/reference/api/etl-pipeline.html): `DocumentReader`, `DocumentTransformer`, `TokenTextSplitter`, chunk size, and overlap.
- [Spring AI 2.1.0 — Embeddings Model API](https://docs.spring.io/spring-ai/reference/api/embeddings.html): `EmbeddingModel`, `embed`, `dimensions`, and embedded `Document` content.
- [Spring AI 2.1.0 — Vector Databases](https://docs.spring.io/spring-ai/reference/api/vectordbs.html): `SearchRequest`, `topK`, similarity threshold, vector store, and metadata filters.
- [Spring AI 2.1.x API — VectorStoreDocumentRetriever](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/rag/retrieval/search/VectorStoreDocumentRetriever.html): configuring retrievers with vector store, threshold, `topK`, and filters.
- [Spring AI 2.1.x API — SearchRequest](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/vectorstore/SearchRequest.html): default `topK` and similarity threshold.
- [Spring AI 2.1.0-M1 API — SearchRequest.Builder](https://docs.spring.io/spring-ai/docs/2.1.0-M1/api/org/springframework/ai/vectorstore/SearchRequest.Builder.html): threshold as a lower bound and client-side post-processing step; verify adapter/version when deploying.
- [Spring AI 2.1.0 — Evaluation Testing](https://docs.spring.io/spring-ai/reference/api/testing.html): `RelevancyEvaluator`, `FactCheckingEvaluator`, and evaluating responses against context.
- [RAG Retrieval Evaluation Harness](https://github.com/nkrimmel/rag-retrieval-eval): example offline chunker/retriever benchmark on the same query set with Recall@K, MRR, nDCG, reachability, and failure analysis.
