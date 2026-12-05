# Measuring the Impact of Chunk Size on Quality, Vector Count, and Cost

When ingesting documents into a Spring AI application, a long document is typically split into smaller segments (chunks) before generating embeddings and storing them in a VectorStore. Chunk size simultaneously affects three dimensions: search quality, the number of vectors to store, and processing cost. Chunks that are too small can lose context; chunks that are too large can mix multiple topics into a single vector. Changing chunk size also changes record counts, index footprint, embedding volume, and the amount of content injected into context upon retrieval.

There is no single optimal chunk size for every dataset. The reliable way to choose is to build a representative query set, test several controlled configurations, measure retrieval quality alongside resource consumption, and select the configuration that meets your application's goals.

This article covers the relationship between chunk size, overlap, quality, vector count, and cost; how to design a benchmark; how to measure within a Spring AI pipeline; and how to operationalize the decision.

## 1. What Does Chunk Size Affect?

An embedding model generates one vector representing its input content. VectorStore uses that vector to find document passages closest to the query vector according to the configured metric. Therefore, each chunk's content is the exact unit the system indexes and retrieves.

Suppose a document contains the following sections:

~~~text
Document: Service Deployment Guide
  1. Overall Architecture
  2. PostgreSQL Configuration
  3. Spring AI Configuration
  4. Monitoring and Troubleshooting
~~~

If split into very large chunks, a single chunk might contain PostgreSQL configuration, Spring AI configuration, and monitoring instructions together. The vector generated from the whole segment reflects multiple topics at once. When a user asks specifically about Spring AI configuration, a passage packed with unrelated content may struggle to rank highly.

If split into chunks that are too small, a configuration question might require information scattered across several chunks. A chunk containing only a single line of code or an isolated sentence may lack enough context for the embedding model to capture its meaning accurately.

The trade-offs of size can be summarized as follows:

| Chunk size | Possible effects |
|---|---|
| Too small | Context loss, many vectors, repeated metadata, fragmented results |
| Well-sized | Focused content, preserved local meaning, balanced vector count and quality |
| Too large | Blends multiple topics, unfocused vectors, results carry excess content, consumes more context in the generative model |

These are general trends that must be verified on actual data. A long chunk can suit continuous explanatory prose; a short chunk can suit FAQs or individual structured records.

## 2. Chunk Size and Overlap

### 2.1. What Is Chunk Size?

Chunk size is the size limit of a segment after splitting. It can be measured in:

- Tokens: usually best when the embedding model's input limit is defined in tokens.
- Characters: easy to configure, though it does not accurately reflect token counts.
- Sentences, paragraphs, or document structures: useful when preserving semantic boundaries.
- Line counts or item counts: can fit logs, code, or structured data.

In systems using embedding models, tokens are usually the primary unit because each model has its own tokenizer and input limit. A 1,000-character Vietnamese passage does not necessarily have the same token count as a 1,000-character English passage or a code snippet.

Never treat character-based chunk size as equivalent to token-based chunk size. If your splitting tool operates on characters, verify the output's token count using a model-compatible tokenizer or estimator.

### 2.2. What Is Overlap?

Overlap is the portion of content repeated between two adjacent chunks. It helps preserve context across split boundaries.

For example, with a 100-token chunk size and 20-token overlap:

~~~text
Chunk 1: tokens  1 ---------------- 100
Chunk 2:                         81 ---------------- 180
Chunk 3:                                           161 ---------------- 260
                                  <--- 20 tokens -->
~~~

If chunk size is \(C\) and overlap is \(O\), the step shift between two chunks is approximately:

\[
S = C - O
\]

Where \(S\) is the stride. Overlap must be smaller than chunk size to ensure forward progress across chunks.

Overlap can improve retrieval when relevant details sit right at the boundary between two chunks. However, excessive overlap duplicates content, increases the number of tokens to embed, increases vector count, and can cause top-k results to return near-duplicate passages.

Do not set a fixed overlap ratio for every document. Documents with crisp heading boundaries may need little overlap; continuous prose or long explanations may need more. Measure and inspect the outputs.

### 2.3. Structure-Based vs. Size-Based Chunking

Size-based chunking splits content once a token or character threshold is reached. Structure-based chunking prioritizes boundaries such as:

- Headings and sections in Markdown.
- Paragraphs and sentences in documents.
- Pages, sections, or tables in PDFs.
- Functions, classes, or logical blocks in code.
- Records or fields in JSON.
- Timestamps or event groups in logs.

In practice, you can combine both: split by structure first, then further split any sections that exceed the token limit. This usually preserves context far better than cutting text at arbitrary positions.

## 3. Impact on Retrieval Quality

### 3.1. Small Chunks Keep Content Focused

When each chunk covers one main idea, its embedding generally represents a clearer topic. This helps queries match specific passages rather than a broad multi-topic block.

For example, for the question “Where is the PGvector dimension configured?”, a chunk covering only vector dimensions may fit much better than a large chunk spanning database installation, application connection setup, backups, and monitoring.

Small chunks are helpful when:

- Documents cover many independent topics.
- Users tend to ask narrow, specific questions.
- Exact passage or location citations are required.
- Fine-grained filtering and ranking are desired.

However, if a chunk is smaller than a complete unit of meaning, it can lose its heading, conditions, subject, or explanation. For instance, a chunk containing only “set this value to 768” without the property name and context is unhelpful when retrieved.

### 3.2. Large Chunks Preserve Broader Context

Large chunks keep multiple related sentences in one unit, helping readers follow a complete procedure or argument. They are helpful when:

- Content requires several consecutive steps to explain.
- A concept relies heavily on prior descriptions.
- Questions typically ask for a summary of an entire section.
- Documents contain many cross-references that belong together.

Yet large chunks can also carry plenty of content unrelated to the query. Because the embedding vector represents the entire passage, extraneous text can dilute discrimination on the core topic. Once injected into context, long chunks also consume more tokens.

### 3.3. Relationship Between Chunk Size and top-k

Top-k is the number of results fetched from VectorStore. Chunk size and top-k must be evaluated together.

For example:

- 200-token chunks, top-k = 5: the system returns roughly 1,000 tokens of content before metadata and prompt framing.
- 800-token chunks, top-k = 5: the content volume can reach roughly 4,000 tokens.

This is only illustrative multiplication; trailing chunks, filters, actual lengths, and context assembly can change the real total.

If you increase chunk size while holding top-k constant, context grows and may pull in extraneous information. If you shrink chunk size while holding top-k constant, context shrinks and may omit necessary supporting passages. Therefore, evaluate both result accuracy and final context usefulness.

You can test two strategies:

1. Hold top-k fixed to compare ranking quality at the same result count.
2. Hold the context token budget fixed to compare how much useful evidence fits within the same budget.

These two experiments answer different questions. Do not rely on only one to draw sweeping conclusions.

### 3.4. Small Chunks Can Increase Duplicate Results

When chunks have substantial overlap or come from the same continuous paragraph, top-k may fill up with very similar chunks. This lowers result diversity and crowds out other relevant passages.

Mitigations include:

- Reducing overlap if context remains intact.
- Merging or deduplicating results from the same document and overlapping region.
- Capping the number of chunks returned per document.
- Using a reranker or diversity-aware context selection algorithm.
- Retrieving focused chunks and expanding to neighboring chunks only when extra context is needed.

Measure the effect of each mitigation; never assume simply raising top-k solves duplication.

## 4. Impact on Vector Count

Each chunk typically becomes one unit embedded and stored in the vector store. Thus, smaller chunk sizes generally produce more chunks and more vectors.

### 4.1. Estimating Chunk Count

Suppose a document has \(L\) tokens, chunk size \(C\), and overlap \(O\), with \(0 \le O < C\). When the document is sufficiently long and uses a uniform sliding window, chunk count can be estimated as:

\[
N \approx \left\lceil \frac{L-O}{C-O} \right\rceil
\]

This formula approximates a single long document. Across multiple documents, calculate per document because chunk boundaries should not span independent documents:

\[
N_{\text{total}} \approx
\sum_{i=1}^{D}
\max\left(1,\left\lceil\frac{L_i-O}{C-O}\right\rceil\right)
\]

Where \(L_i\) is the token count of the \(i\)-th document. Actual counts also depend on the splitter, trailing segments, sentence/heading boundaries, and very short segments dropped or merged.

With no overlap, the simple estimate is:

\[
N \approx \left\lceil\frac{L}{C}\right\rceil
\]

Consequently, reducing chunk size from 800 to 400 tokens roughly doubles the vector count if all else remains equal.

### 4.2. Comparison Example

Assume a corpus totaling 10 million tokens, ignoring document boundaries and trailing remainders:

| Chunk size | Overlap | Stride | Estimated vector count |
|---:|---:|---:|---:|
| 256 | 32 | 224 | Approx. 44,643 |
| 512 | 64 | 448 | Approx. 22,322 |
| 1,024 | 128 | 896 | Approx. 11,161 |

This example shows that doubling chunk size while keeping the overlap ratio constant roughly halves the vector count. These are illustrative estimates, not measurements from a specific VectorStore.

### 4.3. Raw Vector Storage

If each vector has \(d\) dimensions and each component takes \(b\) bytes, approximate raw vector storage is:

\[
M_{\text{vectors}} = N \times d \times b
\]

For float32 vectors, \(b=4\) bytes. For instance, a 1,536-dimensional vector takes roughly 6,144 bytes for numeric values alone. With 100,000 vectors of that size, raw vector data is approximately 614.4 MB (decimal).

This is not the total database footprint. The system must also store:

- Chunk text content.
- Metadata and IDs.
- Vector indexes.
- Metadata filter indexes.
- Document management records and ingestion state.
- WAL, replicas, backups, and database overhead.

Actual storage must therefore be measured on your target backend and index configuration.

### 4.4. Metadata and Index Overhead

Every vector typically carries metadata. When chunks are very small, record counts rise and fields such as source, documentId, page, section, tenant, or version are stored repeatedly.

Higher record counts can increase:

- Data table size.
- Vector index size.
- Metadata index size.
- Vacuum, maintenance, and backup costs.
- Sync or stale-document deletion time.

If metadata holds a large JSON payload, duplication overhead can become substantial. Keep only metadata needed for retrieval and traceability; less frequently used details can live in a separate document management table referenced by ID.

## 5. Impact on Embedding and Ingestion Cost

### 5.1. Embedded Input Tokens

Suppose the corpus contains \(T\) tokens in total. Without overlap and with every passage processed once, total embedded tokens are close to \(T\), regardless of whether you produce many small chunks or fewer large chunks. In practice, however, overlap, trailing padding, filtered content, or prefixes/task instructions affect the total.

With chunk size \(C\) and overlap \(O\), the number of tokens sent for embedding can be approximated as:

\[
T_{\text{embed}} \approx N \times C
\]

This assumes full windows; trailing chunks are typically shorter. Ignoring document boundaries, the token duplication ratio from overlap is roughly:

\[
R_{\text{overlap}} \approx \frac{C}{C-O}
= \frac{1}{1-r}
\]

Where \(r=O/C\) is the overlap ratio. If overlap is 10% of chunk size, processed token volume grows by roughly 11.1% compared to non-overlapping text, before accounting for other overhead.

Crucially, **reducing chunk size alone does not necessarily increase billable tokens proportionally to vector count**. If total content and overlap remain constant, total embedding tokens stay nearly the same. Higher vector counts increase request overhead, metadata, indexes, and storage operations; overlap is what directly causes content to be sent multiple times.

### 5.2. Estimating API Cost

If the provider bills per input token:

\[
C_{\text{embedding}} =
\frac{T_{\text{embed}}}{10^6}
\times P_{\text{million}}
\]

Where:

- \(T_{\text{embed}}\): total actual tokens sent to the model.
- \(P_{\text{million}}\): price per million tokens in the applicable currency and pricing tier.
- \(C_{\text{embedding}}\): embedding generation cost.

If the provider charges per request, processing time, or another model, substitute the actual billing formula. Use usage fields from responses or billing reports to calibrate estimates.

### 5.3. Request and Batching Overhead

With smaller chunks, the number of individual inputs rises. Sending each chunk in a separate request can significantly increase network, authentication, and request overhead. Batch embedding packs multiple chunks into a single request or job, lowering request overhead and improving throughput.

When batching, still check:

- Maximum inputs per batch.
- Total token and payload limits per request.
- Rate limits and concurrency limits.
- Timeouts and response sizes.
- Retry handling for a single failed item or failed batch.
- Checkpointing to avoid re-embedding items that already succeeded.

Batching does not reduce stored vector count or eliminate overlap tokens. It primarily lowers communication overhead and utilizes provider throughput better.

### 5.4. Query-Time Cost

Each query typically requires one query embedding. If the model, prompt, and query formulation stay unchanged, query embedding token count does not depend directly on corpus chunk size.

However, chunk size indirectly affects query-time cost:

- More vectors can enlarge indexes and increase search work.
- Large chunks can pull more extraneous tokens into context.
- Small chunks may require fetching more results or expanding to neighboring chunks.
- A reranker may need to score more candidates.
- Deduplication and context assembly may consume additional resources.

Separate query embedding cost from search, reranking, and answer generation costs.

## 6. Impact on Latency and VectorStore Performance

### 6.1. Ingestion Latency

More chunks usually mean more embedding operations and vector writes. With batching, overall duration may not grow linearly with chunk count, yet every record still has to be generated and stored.

Measure separately:

- Document reading and extraction time.
- Chunk splitting time.
- Embedding generation time.
- VectorStore write time.
- Index build or update time.
- End-to-end time for an ingestion batch.

Record throughput as well—such as chunks or tokens processed per second—alongside p95 processing time per document.

### 6.2. Search Latency

As vector count grows, the vector database must manage a larger point set. ANN indexes, search parameters, memory, and hardware determine the real impact. You cannot assume latency scales by a fixed ratio solely from vector count.

Measure:

- Query p50, p95, and p99 latency.
- Time spent applying metadata filters.
- Number of candidates inspected.
- Number of results actually returned.
- Database CPU, memory, I/O, and cache hit rate.
- Behavior under concurrent and peak load.

If VectorStore uses approximate nearest neighbor (ANN) search, index/search parameters such as target recall, candidate count, or graph settings affect both quality and latency. When comparing chunk sizes, keep index settings equivalent or document any changes so effects are not misattributed.

### 6.3. Context Assembly Latency

After VectorStore returns top-k, the application may fetch neighboring chunks, deduplicate, rerank, or assemble context. Chunk size affects how many passages and tokens flow through this step.

For instance, small chunks may require fetching preceding/following chunks to reconstruct continuous prose. Large chunks may need less expansion while carrying more irrelevant text. Measure both retrieval time and context-assembly time to capture the end-to-end user experience.

## 7. Designing a Controlled Chunk Size Benchmark

To know which chunk size fits best, you need a repeatable experiment. Never change chunk size, embedding model, similarity metric, and top-k all at once and then compare results.

### 7.1. Preparing a Representative Corpus

The corpus should mirror real data:

- Short and long documents.
- Documents with headings, tables, code blocks, and lists.
- Vietnamese, English, and mixed-language content.
- Structured documents and free-form prose.
- New, old, and multi-version documents.
- Cases containing repeated sections or boilerplate.

Freeze a corpus snapshot for the duration of a benchmark round. Record document count, total post-extraction tokens, formats, languages, and source versions.

### 7.2. Preparing Queries and Relevance Judgments

Create questions representing real user needs and identify relevant documents or content spans beforehand.

Example:

| Query | Target Content | Category |
|---|---|---|
| “How do I configure PGvector?” | Database and vector store configuration section | Concepts |
| “Why do dimensions mismatch?” | Vector dimensionality constraints section | Troubleshooting |
| “How does TokenTextSplitter split text?” | Splitter description and parameters section | API |
| “Find a Java example for generating embeddings” | EmbeddingModel code snippet | Code |
| “When is overlap needed?” | Chunk boundary explanation section | Design |

Relevance labels should be tied to source documents or original content spans, then mapped onto each configuration's chunks. Labeling a chunk list built for only one chunk size biases results toward that configuration.

Split queries into easy, medium, and hard groups, including synonym queries, API-name queries, multilingual queries, and multi-passage synthesis queries. Whenever possible, keep evaluation queries separate from queries used for tuning.

### 7.3. Selecting Configurations to Test

Start with sizes spaced far enough apart to reveal clear trends, for example:

- 128 or 256 tokens.
- 384 or 512 tokens.
- 768 tokens.
- 1,024 tokens.

These numbers are only an illustrative test range. Actual limits must respect your embedding model, document structure, tokenizer, and application requirements.

Test overlap at several levels, such as 0%, 10%, and 20%, while limiting combinations so the benchmark remains manageable. You can run in two phases: select chunk size first with fixed overlap, then fine-tune overlap around the best configuration.

For structured documents, include a heading/paragraph-based chunking option as a baseline. Token size is not the only factor defining good boundaries.

### 7.4. Holding Other Factors Constant

Within a chunk size comparison, keep constant:

- Corpus and source versions.
- Reader and extraction rules.
- Text preprocessing and normalization.
- Embedding model, model version, and dimensions.
- Query/document prefixes or task types.
- Similarity metric and VectorStore configuration.
- Metadata and filters.
- Query set, relevance judgments, and top-k.
- Reranker and context assembly logic.
- Hardware environment and test load.

If another factor must change, run a separate experiment or explicitly document it as a multi-variable benchmark.

### 7.5. Running Ingestion for Each Configuration

Each chunk size configuration should write to a separate index or isolated namespace/collection. Never mix vectors from multiple configurations in the same index without strict metadata and isolation rules.

For each run, record:

- Chunk size and overlap.
- Source document count.
- Number of chunks created.
- Total tokens across chunks after splitting.
- Chunks dropped for being empty or too short.
- Vectors successfully generated.
- Errors and retries.
- Ingestion duration.
- Embedding cost.
- Final data and index storage size.

### 7.6. Running Queries and Logging Results

Run the exact same query set against each index. Log results by query ID, chunk configuration, document/chunk ID, score or distance, rank, and latency.

Do not store only average scores. Retain failure cases so you can inspect them and diagnose root causes.

## 8. Quality Evaluation Metrics

### 8.1. Recall@k

Recall@k measures the fraction of relevant items found within the top k results:

\[
Recall@k =
\frac{\text{Number of relevant items in top-k}}
{\text{Total number of labeled relevant items}}
\]

High recall indicates the system rarely misses required content. For chunking, decide whether the evaluation unit is the document, content span, or chunk. Since a configuration that splits finely changes the count of relevant chunks, map results back to source spans or documents for fair comparison.

### 8.2. Precision@k

Precision@k measures the fraction of top-k results that are actually relevant:

\[
Precision@k =
\frac{\text{Number of relevant items in top-k}}{k}
\]

Precision helps spot configurations returning noisy chunks. Small chunks may pinpoint relevant snippets yet also return many adjacent fragments; large chunks may capture relevant info while dragging in irrelevant text.

### 8.3. MRR and nDCG

- **MRR (Mean Reciprocal Rank):** evaluates the position of the first relevant result. Higher values mean helpful results appear higher up.
- **nDCG@k:** evaluates ranking quality while accounting for graded relevance levels. This is useful when one passage answers directly while another provides supporting context.

Pick metrics aligned with the product experience. If users typically open the first result, MRR is informative. If the application packs multiple chunks into context, Recall@k and nDCG@k may matter more.

### 8.4. Context Precision and Context Recall

In RAG, individual chunk rankings are not all that matter. Check whether the final assembled context provides sufficient evidence with minimal noise.

You can evaluate:

- Context recall: does the selected context contain all necessary pieces of evidence?
- Context precision: how much of the context is genuinely relevant?
- Context coverage: does the context cover all aspects needed to answer?
- Redundancy: are multiple chunks repeating the same text?

These metrics can be measured using human annotations or suitable evaluation tools. Inspect result samples rather than relying blindly on a single automated score.

### 8.5. Final Answer Quality

For RAG pipelines, also measure generated outputs:

- Is the answer accurate and complete?
- Are claims grounded in the retrieved context?
- Are source documents and locations cited accurately?
- Were important conditions or version constraints preserved?
- When evidence is absent, does the system refuse to guess?

A chunk size with strong retrieval metrics may not produce better answers if context becomes overly long, redundant, or disconnected across passages.

## 9. Measuring Vector Count, Storage, and Cost

Retrieval quality must be weighed alongside the resources required to achieve it.

### 9.1. Metrics to Collect

| Category | Metrics |
|---|---|
| Chunking | Chunk count, mean length, p50/p95 tokens per chunk |
| Embedding | Successful vectors, total tokens sent, requests, retries |
| Storage | Table size, metadata size, vector size, and index size |
| Ingestion | Splitting time, embedding time, DB write time, throughput |
| Retrieval | p50/p95/p99 latency, candidate count, top-k |
| Context | Total context tokens, duplicate chunks, expanded neighbor chunks |
| Cost | Embedding, database, storage, and operational costs |

Mean length alone cannot describe a distribution. Measure p50 and p95 as well to see if many chunks are overly short or a few are overly long.

### 9.2. Cost per Useful Unit

In addition to total cost, you can compute:

\[
C_{\text{per useful result}} =
\frac{C_{\text{total}}}
{\text{Number of queries meeting quality criteria}}
\]

Or:

\[
C_{\text{per useful document}} =
\frac{C_{\text{total}}}
{\text{Number of correctly retrieved documents}}
\]

These ratios are meaningful only when “meeting quality criteria” is clearly defined and the same query set is used. They help compare configurations that have different costs and deliver different retrieval value.

### 9.3. Separating One-Time and Recurring Costs

Initial indexing cost differs from day-to-day operational cost:

- Initial ingestion: reading, chunking, embedding, and writing vectors.
- Incremental ingestion: processing new or updated documents.
- Querying: generating query embeddings, searching, reranking, and assembling context.
- Re-indexing: regenerating vectors when changing models, chunking, or settings.
- Database: storage, indexes, backups, replication, and maintenance.

If a smaller chunk configuration doubles vector count, database costs can rise substantially even if total embedding tokens barely change. Conversely, larger chunks reduce vector count while lengthening query context. Model total cost against expected traffic.

## 10. Experimental Example for a Spring AI Application

Suppose a system stores documentation for Java, Spring AI, and PostgreSQL. The query set covers conceptual questions, configuration errors, code examples, and Vietnamese queries containing English API names.

The team tests three configurations:

| Config | Chunk size | Overlap |
|---|---:|---:|
| A | 256 tokens | 32 tokens |
| B | 512 tokens | 64 tokens |
| C | 1,024 tokens | 128 tokens |

For each configuration:

1. Use the same DocumentReader and corpus.
2. Split chunks while preserving source metadata.
3. Generate embeddings with the same model and settings.
4. Store in separate collections.
5. Run the same query set and metrics.
6. Record Recall@5, Precision@5, MRR, context tokens, vector count, storage footprint, and latency.
7. Inspect failed queries to diagnose root causes.

A results table can be structured as below. Cells are placeholders for real measurements, not fabricated numbers:

| Metric | A: 256/32 | B: 512/64 | C: 1,024/128 |
|---|---:|---:|---:|
| Vector count | Measured | Measured | Measured |
| Total embedding tokens | Measured | Measured | Measured |
| Index size | Measured | Measured | Measured |
| Recall@5 | Measured | Measured | Measured |
| Precision@5 | Measured | Measured | Measured |
| MRR | Measured | Measured | Measured |
| Context tokens/query | Measured | Measured | Measured |
| Ingestion time | Measured | Measured | Measured |
| Search p95 | Measured | Measured | Measured |
| Cost/query | Computed by load | Computed by load | Computed by load |

Suppose configuration A produces many more vectors without meaningfully improving Recall@5, while increasing database and p95 search costs; A may not be worthwhile. If configuration C produces fewer vectors yet suffers low Precision@5 because chunks blend multiple topics, configuration B may offer a better balance.

This illustrates how to interpret results. Actual decisions must rest on measurements from your own corpus and production load, not an assumption that B is always best.

## 11. Applying This in Spring AI

Spring AI provides components to separate document reading, transformation/splitting, embedding generation, and storage.

A simple flow can be written as:

~~~java
List<Document> extractedDocuments = documentReader.read();

TokenTextSplitter splitter = TokenTextSplitter.builder()
    .withChunkSize(512)
    .withMinChunkSizeChars(200)
    .withMinChunkLengthToEmbed(5)
    .withMaxNumChunks(10000)
    .withKeepSeparator(true)
    .build();

List<Document> chunks = splitter.apply(extractedDocuments);

// Write chunks to a VectorStore configured with an EmbeddingModel.
vectorStore.add(chunks);
~~~

This example shows how to set chunk size limits with TokenTextSplitter. Verify exact method names, packages, and builder options against your Spring AI version. Not every splitter includes an overlap parameter; if overlap is required, use a splitter that supports overlap or implement an appropriate splitting strategy, then validate boundaries and metadata.

### 11.1. Recording Metadata on Each Chunk

Each chunk should carry information tracing it back to the source document:

~~~text
documentId = "guide-001"
source     = "spring-ai-guide.md"
section    = "VectorStore configuration"
chunkIndex = 12
chunkSize  = 512
splitter   = "token-v1"
version    = "2026-01"
~~~

Not all metadata needs to reside in VectorStore. Keep only fields serving filtering, citation, deduplication, or data management. Detailed benchmark telemetry can live in a separate ingestion tracking system.

### 11.2. Managing Multiple Chunking Versions

When changing chunk size or splitter logic, treat it as a new pipeline version. Create a new collection or separate namespace/index for comparison and rollout.

Never mix chunks created under different rules in the same dataset without versioning. If old and new records coexist, retrieval can return passages with inconsistent boundaries and overlap levels.

A safe rollout process:

1. Preserve the current chunking configuration.
2. Build a candidate index with the new configuration.
3. Run benchmarks and check storage footprints.
4. Compare retrieval quality alongside latency.
5. Shift traffic once criteria are met.
6. Retain the old index during a rollback window.
7. Delete the old index per retention policy after cutover completes.

## 12. Choosing Chunk Size by Document Type

Avoid forcing a single size if your corpus contains diverse content types.

| Data Type | Splitting Approach to Test |
|---|---|
| FAQs | One question-and-answer pair per unit |
| Technical Markdown | Prioritize headings, sections, and code blocks; further split oversized sections |
| PDF guides | Preserve page/section metadata; split by paragraphs and headings |
| Code | Split by class, method, or logical block |
| Logs | Split by request, transaction, trace, or time window |
| JSON records | One object or meaningful field group per Document |
| Long articles | Split by headings and paragraphs, then enforce token caps |

For code, splitting mid-method or separating comments from code can destroy meaning. For tables, keep headers and related rows together. For logs, preserve correlation IDs and timestamps for traceability.

A system can route different document types to different splitters. What matters is that each strategy is versioned, benchmarked, and emits consistent metadata.

## 13. Common Pitfalls When Optimizing Chunk Size

### 13.1. Choosing Chunk Size by Intuition

Numbers commonly cited in tutorials or articles do not necessarily fit your corpus. Let retrieval metrics and cost measurements guide your choice.

### 13.2. Measuring Only Vector Count

Fewer vectors does not automatically mean a better system. If Recall drops or context contains noisy irrelevant text, downstream generation cost can rise or answer quality can degrade.

### 13.3. Measuring Only Retrieval Quality

A configuration with high Recall whose vector and index footprint blows past budget is not viable. Include storage, ingestion, latency, and query cost in the same report.

### 13.4. Increasing Overlap to Fix Every Context Loss Issue

Overlap preserves boundary text but increases duplicated data. If the root problem lies in heading or structural splitting, raising overlap may fail to address the real cause.

### 13.5. Evaluating Against Fixed Chunk Labels

When chunk size changes, chunk boundaries and counts change. Reusing relevant chunk labels created for an old configuration biases evaluation against new ones. Label relevance on source documents or content spans and map them to each configuration.

### 13.6. Changing Multiple Parameters at Once

Changing chunk size, overlap, embedding model, metric, and top-k simultaneously makes it impossible to isolate which factor caused a difference. Vary parameters systematically and record each run's configuration.

### 13.7. Ignoring Re-Indexing Cost

Changing chunk size usually requires re-splitting documents, re-generating embeddings, and re-writing vectors. On large corpora, this cost is substantial. Estimate time, resources, and rollback strategy before changing production.

## 14. Workflow for Promoting a Configuration to Production

Follow this workflow:

1. **Define mandatory thresholds:** minimum retrieval quality, maximum p95 latency, storage cap, and budget.
2. **Establish a baseline:** record current chunk size, overlap, splitter, embedding model, metric, and top-k.
3. **Build an evaluation suite:** fixed corpus, representative queries, and span-based relevance judgments.
4. **Test candidate configurations:** vary chunk size first, then tune overlap.
5. **Measure holistically:** retrieval metrics, vector count, total embedding tokens, index footprint, ingestion throughput, search latency, and context tokens.
6. **Analyze errors:** inspect failed queries and classify root causes.
7. **Pick a balanced configuration:** meets quality and operational thresholds at an acceptable total cost.
8. **Deploy the new index:** build in parallel, validate, shift traffic, and keep a rollback path.
9. **Monitor post-deployment:** track quality, latency, cost, and duplication over time.

If two configurations deliver nearly identical quality, prefer the one with lower cost and lower operational complexity. If a costlier configuration significantly improves retrieval of critical evidence, evaluate whether that improvement justifies the budget.

## 15. Chunk Size Evaluation Checklist

- [ ] Identified the embedding model's tokenizer and input limit.
- [ ] Measured total corpus tokens after extraction and preprocessing.
- [ ] Tested multiple well-spaced chunk sizes.
- [ ] Tested appropriate overlap levels and measured repeated tokens.
- [ ] Held all other variables constant during benchmarking.
- [ ] Queries and relevance judgments reflect real user needs.
- [ ] Relevance labels are anchored to documents/spans for fair cross-config comparison.
- [ ] Measured Recall@k, Precision@k, MRR, or nDCG.
- [ ] Checked context precision, context recall, and duplication.
- [ ] Measured vector count, table footprint, and index footprint.
- [ ] Measured embedding tokens, request counts, retries, and ingestion cost.
- [ ] Measured ingestion throughput and p50/p95/p99 search latency.
- [ ] Calculated query-time and context-assembly costs.
- [ ] Preserved source metadata and splitter version.
- [ ] Evaluated re-indexing cost and rollback plan.

## 16. Key Takeaways

- Chunk size determines the granularity of units embedded and retrieved; no single value is optimal for every corpus.
- Smaller chunks make content more focused and retrieval more precise, but increase vector, metadata, and index counts.
- Larger chunks preserve broader context and reduce vector count, but risk blending topics and lengthening context.
- Overlap preserves boundary context at the expense of repeated tokens, more vectors, and near-duplicate results.
- Vector count can be estimated from total tokens, chunk size, and overlap; raw vector storage additionally depends on dimensions and numeric precision.
- Token-based embedding cost depends primarily on total tokens sent, where overlap and prefixes increase volume; vector count also drives request overhead and database costs.
- Evaluate quality with a labeled query set while measuring Recall@k, Precision@k, MRR/nDCG, and context quality.
- Hold model, corpus, preprocessing, metric, filters, and load conditions fixed when comparing configurations.
- In Spring AI, use an appropriate splitter such as TokenTextSplitter while preserving source metadata and chunking configuration version.
- Choose configurations based on retrieval quality, vector count, storage, cost, latency, and operability; benchmark on real data before deploying to production.
