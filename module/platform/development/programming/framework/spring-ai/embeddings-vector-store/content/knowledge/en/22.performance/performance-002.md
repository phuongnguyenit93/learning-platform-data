# Estimating Vector Counts, Storage Capacity, and Embedding Costs

In the **SPRING_AI_EMBEDDINGS_VECTOR_STORE** module, Spring AI uses **EmbeddingModel** to convert text into vectors and **VectorStore** to store, filter, and search vectors by semantic similarity. When designing the system, you need to estimate data scale before choosing model configurations, chunking strategies, index types, and storage infrastructure. A corpus of tens of thousands of files can produce millions of vectors after splitting; embedding costs also depend on the total tokens actually sent to the model, including chunk overlap and re-embedding runs.

Good estimation helps answer three operational questions: how many vectors need to be stored, how much capacity must be provisioned for VectorStore, and what budget is needed to generate or update embeddings. Initial numbers are predictive models; you must re-measure using representative data on the exact model, tokenizer, chunking configuration, and index type planned for deployment.

## 1. Tracing Data Scale from Documents to Vectors

Do not equate the number of files with the number of vectors. A single document can be split into multiple chunks, and each chunk typically generates its own embedding. A typical data flow is:

~~~text
Source documents
    |
    v
Text extraction and normalization
    |
    v
Chunking + metadata
    |
    v
EmbeddingModel
    |
    v
VectorStore / PGvector
    |
    v
Vector search index
~~~

Under the rule of one embedding per chunk, the number of vectors to store is roughly equal to the total number of chunks accepted for writing into VectorStore. However, the calculation must account for these cases:

- Empty, invalid, or out-of-scope documents are excluded from indexing.
- Duplicate documents or chunks with identical content may be consolidated if data policies allow.
- A single chunk may have multiple embeddings when the application stores multiple representations, such as embeddings for different content fields.
- Each query typically generates an embedding for the question, but query vectors may only exist ephemerally and are not counted toward long-term stored vectors.
- When changing models or pipelines, the system may need to keep both old and new vectors simultaneously during the transition period.

Therefore, separate **stored vectors**, **ephemeral query vectors**, and **migration vectors** into distinct categories.

## 2. Estimating Chunk and Vector Counts

First, determine the token count of the text after extraction, removal of unnecessary content, and normalization. Let:

- \(T_i\): token count of document \(i\);
- \(L\): maximum chunk size, measured in tokens;
- \(O\): number of overlap tokens between two adjacent chunks;
- \(S=L-O\): stride between two chunks.

If \(T_i\) does not exceed \(L\), the document produces one chunk. If it is longer, the estimated number of chunks is:

\[
K_i =
\begin{cases}
0 & \text{if the document has no indexable content}\\
1 & \text{if } 0 < T_i \leq L\\
1+\left\lceil \frac{T_i-L}{L-O}\right\rceil & \text{if } T_i>L
\end{cases}
\]

The condition \(0 \leq O < L\) is required so that the stride is greater than 0. The formula models sliding-window splitting with maximum size \(L\) and overlap \(O\); an actual splitter may adjust boundaries by sentence, paragraph, separator, or model token limits. Consequently, final counts must be measured using the application's actual splitter configuration.

Total chunk count:

\[
K_{\text{total}}=\sum_{i=1}^{D}K_i
\]

Where \(D\) is the number of processed documents. If each chunk has one stored embedding and deduplication is not yet applied:

\[
N_{\text{vector}} \approx K_{\text{total}}
\]

If one chunk produces \(m_i\) vectors or some chunks are discarded after computation, adjust according to actual policy:

\[
N_{\text{vector}}=\sum_i K_i \times m_i - N_{\text{deduplicated}}
\]

### Example of Chunk Size and Overlap Impact

Suppose a normalized document has 6,000 tokens, chunk size is 500 tokens, and overlap is 80 tokens. The stride is \(500-80=420\) tokens. Estimated chunk count:

\[
K=1+\left\lceil\frac{6000-500}{420}\right\rceil=15
\]

One document produces roughly 15 vectors instead of one. Omitting overlap from the calculation can underestimate chunk counts and lead to under-provisioned storage and embedding budgets.

| Chunk size | Overlap | Stride | Estimated chunks for 6,000 tokens |
| ---: | ---: | ---: | ---: |
| 1,000 | 100 | 900 | 7 |
| 500 | 80 | 420 | 15 |
| 300 | 60 | 240 | 25 |

Smaller chunks generally increase vector count, embedding cost, and candidate retrieval volume. Larger chunks can reduce vector count but broaden each result's content, increase tokens passed into prompts, and potentially lower precision when passages cover multiple topics. Choose chunk size based on retrieval quality and total pipeline cost, not vector count alone.

### Estimating from Document Distributions

Do not simply multiply the document count by an average value if document sizes vary widely. A dataset with many short files and a few very long files can cause substantial error. Take representative samples by source type, language, and format, then measure:

- mean, median, 90th percentile, and 99th percentile token counts;
- percentage of empty or unextractable documents;
- average chunks per document after running the splitter;
- duplicate chunk rate and document update rate;
- actual tokens sent to EmbeddingModel.

Once sample data is available, use the empirical chunk-count distribution to forecast rather than relying solely on theoretical formulas. If you cannot run the entire dataset yet, sample per source group and scale by each group's size.

## 3. Calculating Vector Storage Capacity

Vector storage depends on dimensionality \(d\), storage type, and vector count \(N\). With pgvector's float32 `vector` type, the vector payload occupies approximately:

\[
B_{\text{vector}}=4d+8 \quad \text{bytes/vector}
\]

Therefore:

\[
S_{\text{vector}}=N \times (4d+8)
\]

For example, a 1,536-dimensional embedding requires about \(4 \times 1536+8=6152\) bytes per vector. For 1.5 million vectors, the vector payload alone requires about 9.228 GB in decimal units, equivalent to about 8.59 GiB.

Other data types have different vector payload sizes. For instance, `halfvec` uses 16-bit values, so the vector dimension payload is approximately \(2d+8\) bytes. Reducing precision can lower storage and memory costs, but you must evaluate the impact on search quality, distance calculations, and model and index support. Do not change storage types based on capacity calculations alone.

### Table Size Exceeds Vector Payload

In real applications, the VectorStore table also stores IDs, chunk content, metadata, timestamps, source info, and management fields. PostgreSQL also needs space for tuple headers, alignment, TOAST, B-tree indexes, vector indexes, WAL, and temporary records.

Primary table and index size can be modeled as:

\[
S_{\text{primary}} \approx
N \times (B_{\text{vector}}+B_{\text{content}}+B_{\text{metadata}}+B_{\text{row}})
+ S_{\text{vector-index}} + S_{\text{other-index}}
\]

The components \(B_{\text{content}}\), \(B_{\text{metadata}}\), \(B_{\text{row}}\), and index sizes depend on data, schema, compression, and configuration. There is no single fixed multiplier valid for every system. In particular, HNSW or IVFFlat indexes have their own size and memory requirements; they cannot be derived accurately from vector dimensions alone.

With PGvector, you can create a sufficiently representative test dataset, build the exact planned index type, and measure actual size:

~~~sql
SELECT
    pg_size_pretty(pg_relation_size('public.vector_store')) AS heap_main,
    pg_size_pretty(pg_indexes_size('public.vector_store')) AS indexes,
    pg_size_pretty(pg_total_relation_size('public.vector_store')) AS total;
~~~

Replace `public.vector_store` with the table name configured in your application. `pg_total_relation_size` includes the table, indexes, and related structures such as TOAST. When tracking growth, record measurements alongside vector count, dimensions, average content size, metadata field count, and index configuration at the time of measurement.

### Using a Measured Amplification Factor from a Pilot

A useful forecasting method is running a pilot with representative data, then computing an amplification factor:

\[
A=\frac{S_{\text{measured table+index}}}{S_{\text{theoretical vector payload}}}
\]

When schema, vector type, and index type do not change significantly, you can use:

\[
S_{\text{projected primary}} \approx
N_{\text{future vectors}}\times B_{\text{vector}}\times A
\]

The factor \(A\) must come from your own system's pilot. It can change when chunk length, metadata, update rate, index type, or content storage changes. Re-measure after major changes rather than keeping the old factor.

### Distinguishing Primary, Replica, and Backup Storage

Primary table and index size is not the entire infrastructure footprint. Capacity planning must account separately for:

- **Primary database:** tables, indexes, WAL, temporary space for vacuum, index builds, and migrations.
- **Replicas:** each replica stores its own copy of the data; replica count directly multiplies physical cluster storage.
- **Backups:** depends on full/incremental policy, retention period, data churn rate, and compression.
- **Staging or new generation space:** extra capacity needed if building a new index in parallel before shifting traffic.

Do not sum backups as if every backup were a full copy if the system uses incremental backups or block-sharing snapshots. Use backup platform metrics to forecast. Likewise, do not treat WAL as a fixed size proportional to vector count; WAL grows with write volume, updates, and WAL retention duration.

## 4. Estimating Embedding Generation Costs

For services billed per input token, embedding cost is calculated from the tokens actually sent to EmbeddingModel. Let:

- \(T_{\text{ingest}}\): total tokens of chunks sent during data ingestion;
- \(T_{\text{retry}}\): tokens incurred from retries;
- \(T_{\text{reembed}}\): tokens used to regenerate embeddings when content or models change;
- \(T_{\text{query}}\): tokens of queries requiring embeddings;
- \(P\): unit price per million input tokens.

Total billable tokens:

\[
T_{\text{billable}}=
T_{\text{ingest}}+T_{\text{retry}}+T_{\text{reembed}}+T_{\text{query}}+\cdots
\]

Estimated cost:

\[
C_{\text{embedding}}=
\frac{T_{\text{billable}}}{1,000,000}\times P
\]

If a provider bills per character, per request, per processing time, or has tiered pricing by model, replace the formula with the actual billing unit. Unit prices must come from the provider's current contract or pricing sheet at budgeting time; do not hardcode a price into source code.

### Calculating Tokens After Chunking

Input tokens do not necessarily equal source text tokens. With chunk overlap, portions of content are sent multiple times across chunks. If chunks have full size \(L\), overlap \(O\), and chunk count \(K\), you can roughly estimate:

\[
T_{\text{chunks}}\approx T_{\text{source}}+(K-1)\times O
\]

This formula is only approximate because the final chunk may be shorter, the splitter may break on sentences or paragraphs, and cleaning steps may add or remove content. A more accurate measurement is the sum of tokens across each chunk after the splitter finishes.

Do not multiply document count by average source text tokens and treat that as billable tokens if the pipeline sends overlapping chunks. Also include re-embedding runs due to content updates, model changes, dimension changes, or pipeline fixes.

### Budget Calculation Example

Suppose there are 100,000 documents, each averaging 6,000 tokens after extraction. The chunk configuration is 500 tokens with 80-token overlap. Based on the earlier calculation, each document yields about 15 chunks. With 14 full chunks and a final chunk of about 120 tokens, total tokens sent per document is approximately:

\[
14\times500+120=7120 \text{ tokens}
\]

Total tokens for initial ingestion:

\[
T_{\text{ingest}}\approx100,000\times7120=712,000,000
\]

Suppose we reserve an extra 2% of tokens for retries and 10% for re-embedding:

\[
T_{\text{billable}}\approx712\text{M}+14.24\text{M}+71.2\text{M}=797.44\text{M}
\]

Using a **hypothetical** unit price of 0.10 USD per million tokens, the embedding cost for the volume above is about 79.74 USD. This is only a calculation example; it does not include online query embeddings, taxes, platform fees, or other provider pricing tiers.

For real budgeting, create at least three scenarios:

| Scenario | Assumptions | Purpose |
| --- | --- | --- |
| Baseline | Planned data volume and update rate | Routine operational budgeting |
| Growth | Documents, average tokens, or queries grow faster than expected | Sizing scaling budget and storage headroom |
| Migration | Most or all embeddings must be regenerated with a new model/pipeline | Budgeting transition cost and parallel run window |

## 5. Accounting for Growth and Capacity During Model Changes

The vectors requiring capacity at a given point in time are not only the new vectors ingested that month. You must also account for updates, deletions, version retention, and migrations:

\[
N_{t+1}=N_t+N_{\text{insert}}+N_{\text{replacement}}
-N_{\text{deleted}}
\]

If the system retains both old and new vectors during a model transition, temporary capacity can approach the sum of both generations. For example, a full migration from model A to model B may require space for the current index, the new index being built, and database operational overhead. Only after verifying quality and shifting traffic is the old generation deleted according to procedure.

Vectors generated by two different embedding models or two different embedding configurations may belong to different semantic spaces. Do not mix them in the same search simply because they share the same dimensionality. Manage model ID, pipeline version, and dimension as generation metadata; when changing models, create a separate generation or an equivalent isolation mechanism.

Growth plans should be based on daily/monthly ingest rates, document churn rates, retention policies, new tenant onboarding, and re-indexing frequency. Reserve free space for vacuuming, index builds, backup restores, and bulk ingest bursts. Specific headroom levels must be determined from workload characteristics and the lead time required to scale infrastructure.

## 6. A Small Estimator in Java

The following snippet illustrates how to calculate chunk counts, vector payload, and token cost. `tokenCount` must come from a tokenizer matching the model or from pipeline measurements; do not substitute character counts for token counts.

~~~java
import java.math.BigDecimal;
import java.math.RoundingMode;

public final class EmbeddingCapacityEstimate {

    public static long estimateChunks(
            long tokenCount,
            int chunkSize,
            int overlap) {
        if (tokenCount <= 0) {
            return 0;
        }
        if (chunkSize <= 0 || overlap < 0 || overlap >= chunkSize) {
            throw new IllegalArgumentException("Invalid chunk configuration");
        }
        if (tokenCount <= chunkSize) {
            return 1;
        }

        long stride = chunkSize - overlap;
        long remaining = tokenCount - chunkSize;
        return 1 + (remaining + stride - 1) / stride;
    }

    public static long estimateVectorPayloadBytes(
            long vectorCount,
            int dimensions) {
        if (vectorCount < 0 || dimensions <= 0) {
            throw new IllegalArgumentException("Invalid vector parameters");
        }
        long bytesPerVector = 4L * dimensions + 8L; // pgvector vector
        return Math.multiplyExact(vectorCount, bytesPerVector);
    }

    public static BigDecimal estimateEmbeddingCost(
            long billableTokens,
            BigDecimal pricePerMillionTokens) {
        if (billableTokens < 0 || pricePerMillionTokens.signum() < 0) {
            throw new IllegalArgumentException("Invalid cost parameters");
        }
        return BigDecimal.valueOf(billableTokens)
                .multiply(pricePerMillionTokens)
                .divide(BigDecimal.valueOf(1_000_000), 6, RoundingMode.HALF_UP);
    }
}
~~~

Example usage:

~~~java
long chunks = EmbeddingCapacityEstimate.estimateChunks(6_000, 500, 80);
long vectors = 100_000L * chunks;
long vectorBytes =
        EmbeddingCapacityEstimate.estimateVectorPayloadBytes(vectors, 1_536);

BigDecimal estimatedCost =
        EmbeddingCapacityEstimate.estimateEmbeddingCost(
                797_440_000L,
                new BigDecimal("0.10"));
~~~

The `vectorBytes` result is only the vector payload. To forecast database capacity, multiply by a measured factor from a pilot or add content, metadata, and index components. The price passed into the cost function must be in the same currency as the budget and must represent the price per million tokens for the exact model in use.

## 7. Estimation Workflow for a Spring AI System

A practical workflow can be executed in the following steps:

1. **Inventory data sources:** count documents by source type, format, tenant, and status; exclude non-indexed data.
2. **Sample and measure tokens:** run parsers and normalization on a representative sample; store token distributions rather than averages alone.
3. **Test chunking:** use the pipeline's exact splitter, chunk size, overlap, and metadata rules; record chunk counts and post-split tokens.
4. **Identify the model:** record model ID, dimensions, vector data type, billing unit, and provider request limits.
5. **Compute vectors and payload:** multiply stored chunks by the corresponding vector size; separate ephemeral query vectors from long-term stored vectors.
6. **Run a VectorStore pilot:** load representative data, build the exact index, and measure table and index sizes, write throughput, and index build time.
7. **Calculate costs:** sum ingest, overlap, retry, re-embedding, query, and evaluation tokens; apply the unit price for the exact model.
8. **Build growth scenarios:** include new data, updates, deletions, migrations, and concurrent generations.
9. **Reconcile after deployment:** compare forecasts against actual daily or per-batch metrics; update factors and budgets as workloads evolve.

Maintain an auditable table of inputs:

| Parameter | Unit | Source |
| --- | --- | --- |
| Valid document count | documents | Source repository after filtering |
| Tokens per document | tokens | Tokenizer or pipeline measurement |
| Chunk size / overlap | tokens | Splitter configuration |
| Actual chunk count | chunks | Trial run output |
| Dimensions and vector type | dims / type | EmbeddingModel and VectorStore schema |
| Table and index size | bytes | Database pilot measurement |
| Billable tokens | tokens | Provider request statistics |
| Unit price | currency / 1M tokens or other unit | Current pricing sheet/contract |
| Update and migration rate | % or batches | Data history and product roadmap |

## 8. Common Factors That Skew Estimates

- **Using document count instead of chunk count:** overlooking that one document produces multiple embeddings.
- **Ignoring overlap:** underestimating chunk count, tokens, and cost sent to the model.
- **Using the wrong dimensions:** models can change dimensions or applications may use a different storage type.
- **Counting only vector payload:** forgetting chunk content, metadata, row overhead, indexes, and operational space.
- **Using a generic index multiplier:** HNSW, IVFFlat, and different index settings have distinct storage, RAM, and build-time profiles.
- **Ignoring retries and updates:** real costs continue accruing after initial ingestion.
- **Not budgeting for migrations:** two generations may need to coexist during a transition period.
- **Using outdated unit prices:** model pricing, billing policies, and provider quotas can change.
- **Relying solely on averages:** skewed short/long document distributions and per-tenant growth can introduce substantial error.

To control estimation drift, compare forecasts and actuals at the same granularity: valid documents, chunks, vectors, total request tokens, table size, index size, and provider cost. When a metric diverges, trace back to the causing input instead of simply inflating contingency multipliers.

## 9. Pre-Deployment Checklist

- [ ] Measured tokens after extraction and normalization on a representative data sample.
- [ ] Tested chunk size and overlap to obtain actual chunk counts.
- [ ] Separated long-term stored vectors, ephemeral query vectors, and migration vectors.
- [ ] Confirmed dimensions, model ID, and vector data type in the schema.
- [ ] Calculated vector payload using exact dimensions and storage type.
- [ ] Measured table and index sizes on a pilot with representative data.
- [ ] Accounted for content, metadata, WAL, replicas, backups, and index build space.
- [ ] Included overlap, retry, re-embedding, and query tokens in the budget.
- [ ] Used current unit pricing for the exact model and billing unit.
- [ ] Planned growth and migration scenarios with parallel generations.
- [ ] Put tracking metrics in place for chunks, vectors, tokens used, database size, and actual costs.

## Conclusion

Estimating vector counts begins with valid documents, normalized tokens, and chunking configuration. Storage planning must include vector payloads, content, metadata, and indexes; embedding costs must be based on tokens actually sent to the model, including overlap, retries, and re-embedding. With Spring AI and PGvector, the most reliable approach is combining initial formulas with a production-like pilot, then updating forecasts with real operational metrics.
