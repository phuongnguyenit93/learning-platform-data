# Experimenting with Chunk Size, Models, topK, and Similarity Thresholds

## Context and Practice Objectives

In the `SPRING_AI_EMBEDDINGS_VECTOR_STORE` module, Spring AI supports generating embeddings with `EmbeddingModel`, storing vectors via `VectorStore`, and retrieving content by semantic similarity. Search quality depends on several interrelated decisions: how documents are split into chunks, how the embedding model represents text, how many results the system requests, and at what threshold low-similarity results are filtered out.

This hands-on practice builds a repeatable experiment to compare four parameter groups:

- **Chunk size and overlap:** determine how much context sits inside each vector and the degree of overlap between segments.
- **Embedding model:** affects semantic representation, vector dimensions, cost, and latency.
- **topK:** maximum number of results requested from the vector store.
- **Similarity threshold:** minimum score required to retain a result, according to the semantics of the vector store in use.

The expected outcome is an evidence-backed configuration: which query groups improved, how much quality rose or fell, how latency and cost changed, and whether that configuration fits product goals. There is no single optimal parameter set for every dataset; choices must be based on a representative query set and a consistent evaluation method.

After completing this practice, you can build a retrieval evaluation set, create indexes per configuration, run controlled searches, compute Precision@k/Recall@k/MRR/nDCG metrics, compare costs, and choose an appropriate configuration.

## 1. Preparing the Dataset and Environment

### 1.1. Selecting a Representative Document Set

Create a small corpus that reflects the structure of data your application will process. For example, an internal knowledge base might include:

- Deployment guides.
- API and configuration documentation.
- Troubleshooting guides.
- Operational procedures.
- FAQs and document versions with closely related content.

Include long documents, short documents, tables, code snippets, headings, lists, and passages that share terminology but differ in meaning. If the entire corpus consists only of short paragraphs, chunk-size experiments will poorly reflect real behavior.

Each document needs a stable identifier, such as `sourceId`, along with a content version or timestamp. Retain the source text and segment positions so retrieved results can be mapped back to original evidence. When content changes, bump the corpus version and re-run the evaluation pipeline.

Do not place confidential or personal data into the test set without proper authorization and safeguards. Use synthetic data or data cleared for testing.

### 1.2. Creating a Query Set and Relevance Labels

The evaluation set should contain questions users would actually ask. Each question must be linked to one or more relevant evidence spans. You should include:

- Queries using exact terms from the documents.
- Queries paraphrased with synonyms or natural language.
- Short, under-specified queries or ones with common typos.
- Queries requiring synthesis across multiple passages.
- Queries matching several very similar documents.
- Queries with no answer in the corpus.
- Queries with metadata filters, such as restricting by product, version, or tenant.

Example evaluation sample:

~~~json
{
  "queryId": "q-017",
  "query": "How do I configure a metadata filter when searching vectors?",
  "relevantEvidence": [
    {
      "sourceId": "guide-vector-search",
      "startOffset": 2400,
      "endOffset": 3150,
      "relevance": 3
    },
    {
      "sourceId": "metadata-reference",
      "startOffset": 800,
      "endOffset": 1250,
      "relevance": 2
    }
  ],
  "filters": {
    "product": "knowledge-platform"
  },
  "category": "metadata-filter"
}
~~~

In the example, relevance can use a 0–3 scale: 0 is irrelevant, 1 is marginally relevant, 2 is relevant, and 3 is highly relevant. `startOffset` and `endOffset` describe the evidence span inside the source document. Labeling by text span allows evaluating different chunks each time chunk size or overlap changes.

Labels should be reviewed by someone who understands the content. If you only label the document name, an arbitrary chunk from that document could be counted as relevant even if it lacks the answer. For critical queries, mark the exact evidence span and agree on a resolution rule when two annotators disagree.

### 1.3. Separating Tuning and Final Test Sets

Split queries into two groups:

- **Validation set:** used to tune parameters and select chunk size, model, topK, and threshold.
- **Holdout test set:** run only after selecting a configuration, to verify generalization.

If you repeatedly tune configurations against the same query set and report final numbers on that same set, the configuration can overfit the sample. Keep the holdout set separate, including query groups and documents not used during tuning.

### 1.4. Fixing the Environment

Record the following details before running:

- Application, Spring AI, and vector store adapter versions.
- Embedding model provider, model ID, revision, or deployment.
- Vector dimensions and embedding generation parameters.
- Parser, preprocessing, and chunker versions.
- Corpus version, query set version, and relevance labels.
- PostgreSQL/PGvector or other vector store configuration, distance metric, and index.
- Runtime resources, deployment region, and measurement timestamp.

Ensure experiments use the exact same corpus snapshot, metadata filters, and evaluation rules. When comparing two models, each vector store must be configured with the exact model used to generate the document and query vectors for that index.

## 2. Defining Experiment Variables

A good experiment varies well-defined factors while holding others steady. The four parameter groups play distinct roles:

| Variable | Illustrative Test Values | Effects to Observe |
|---|---|---|
| Chunk size | 256, 512, 768 tokens | Context per passage, vector count, ability to locate exact evidence |
| Overlap | 10%, 15%, 20% of chunk size | Context preservation across boundaries, duplicate passage count |
| Embedding model | Model A, Model B | Relevance, latency, cost, dimensions, and storage requirements |
| topK | 3, 5, 10, 20 | Recall, Precision, context volume, and processing time |
| Similarity threshold | e.g. 0.55, 0.65, 0.75, 0.85 | Retained result count, no-result query rate, and relevance |

These numbers are only starting points. Choose chunk size based on model token limits, document characteristics, and your chunking strategy. If models use different tokenizers, document how tokens are counted; never compare a 500-character chunk with a 500-token chunk as if they were equivalent.

### 2.1. Chunk Size and Overlap

Chunks that are too small can lose essential context, separating a term or procedural step from its explanation. Chunks that are too large can pack multiple topics together, diluting embedding focus and inflating the text passed to answer generation.

Overlap helps retain part of the content across both sides of a chunk boundary. Overlap that is too low can break connections between sentences; overlap that is too high creates nearly duplicate chunks, bloats index size, and fills topK with redundant context.

When testing, record both size and overlap. For example:

| Configuration | Chunk size | Overlap |
|---|---:|---:|
| C1 | 256 tokens | 26 tokens |
| C2 | 512 tokens | 51 tokens |
| C3 | 768 tokens | 77 tokens |

Overlap can be rounded according to your chunker's rules. What matters is keeping the same tokenizer and the same handling of headings, tables, and code blocks across runs within an experiment group.

### 2.2. Embedding Model

Models can differ in representation quality, dimensionality, speed, token limits, language handling, and cost. For a Vietnamese corpus, include natural Vietnamese queries, queries with English technical terms, and mixed-language queries in the evaluation set if that reflects how real users search.

When switching models:

1. Create a separate index for the new model revision and dimensions.
2. Re-embed all documents using that model.
3. Ensure queries are also embedded with the same model and configuration.
4. Never write vectors from different models into the same vector space if they are incompatible.
5. Measure ingestion time, embedding cost, and index size alongside retrieval quality.

Do not compare raw similarity scores from two models directly as if they shared the same scale. Two models or adapters can have different score distributions. Compare ranking quality and retrieval effectiveness first, then calibrate thresholds separately per configuration.

### 2.3. topK and Similarity Threshold

`topK` caps the maximum number of results a query requests. Increasing topK generally improves Recall by giving the system more room to return relevant documents, but can reduce Precision and increase latency or downstream context volume.

The similarity threshold filters out results scoring below the cutoff. Higher thresholds usually yield shorter, more focused lists, but can drop useful documents. Lower thresholds retain more results, including noise.

These two parameters interact: topK is a count limit, while threshold is a score acceptance condition. If the threshold is too high, the system may return fewer than topK results or none at all. If the threshold is low, topK becomes the primary cap on the list.

Verify score and threshold semantics in the vector store you are using. An adapter may convert distance into a similarity score; cosine, inner product, and Euclidean metrics have different interpretations. Never assume the same threshold value means the same thing across backends.

## 3. Designing the Experiment Plan

Avoid running every combination upfront when the number of models, chunk sizes, topK values, and thresholds is large. For example, 3 chunk sizes × 2 models × 4 topK × 4 thresholds already yields 96 configurations, even before overlap. Split experiments into rounds to reduce cost and make results easier to explain.

### Round A — Selecting the Chunking Strategy

Hold one embedding model, topK, and initial threshold fixed. Test chunk size/overlap pairs on the same corpus and query set.

Goals:

- Determine whether chunks hold enough context to answer queries.
- Observe chunk count and index size.
- Measure Recall@k, MRR, or nDCG.
- Check queries requiring evidence that spans passage boundaries.
- Monitor duplicate results or multiple chunks from the same document.

Select the best two or three configurations to carry into the next round.

### Round B — Comparing Embedding Models

Hold the selected one or two chunking strategies fixed. Create a separate index per model and run the same query set.

Goals:

- Compare relevance on the same queries and labels.
- Measure ingestion time and query embedding latency.
- Measure token/request counts and cost per provider pricing.
- Check Vietnamese queries, technical terminology, and multilingual queries separately.
- Record dimensions and storage footprint.

After this round, pick a model balancing quality, cost, latency, and operability. Do not pick a model solely for a tiny relevance bump if cost or latency breaks product targets.

### Round C — Calibrating topK and Threshold

For each retained model/chunking setup, run a smaller matrix of topK and threshold. For example:

| Run | topK | Threshold |
|---|---:|---:|
| T1 | 3 | 0.60 |
| T2 | 5 | 0.60 |
| T3 | 10 | 0.60 |
| T4 | 5 | 0.70 |
| T5 | 5 | 0.80 |
| T6 | 10 | 0.70 |

This matrix is illustrative. Tune thresholds to the score distribution of your specific model and vector store. For each configuration, measure actual result count, no-result query rate, Precision@k, Recall@k, and MRR/nDCG.

If the system needs a response for every query, define an explicit fallback when no result clears the threshold: return a not-found status, expand the query, or fall back to another search path. Never lower the threshold silently, as that can inject irrelevant results into the context.

### Round D — Confirming on Holdout

Freeze the best configuration and run it once on the holdout set. Compare against the baseline, analyze failed queries, and confirm improvements generalize beyond the validation set. Archive the configuration, results, and data versions for reproducibility.

## 4. Preparing Separate Indexes per Configuration

Each configuration needs a traceable identifier. You can name indexes using compact fields, for example:

~~~text
retrieval_<corpusVersion>_<modelRevision>_<chunkSize>_<overlap>
~~~

Examples:

~~~text
retrieval_corpus-v3_model-a_512_51
retrieval_corpus-v3_model-b_512_51
~~~

You do not necessarily need a separate database per configuration. You can use distinct schemas/tables or collections depending on the backend, provided data and configurations are never mixed. If vector dimensions change, columns or indexes may need to be recreated per backend requirements.

Each chunk should store enough metadata for analysis:

- `sourceId`: source document identifier.
- `sourceVersion`: content version.
- `chunkIndex`: chunk order within the document.
- `startOffset`, `endOffset`: evidence span inside normalized text.
- `chunkerVersion`: chunking algorithm version.
- `modelRevision`: model that generated the vector.
- Business fields used for filtering, such as document type or tenant.

When chunking changes, regenerate chunks and the corresponding index. When the model changes, regenerate all vectors in that index using the new model. Never mix vectors from two models in the same index just because their dimensions happen to match; equal dimensionality does not imply shared semantic space.

## 5. Running Queries with Spring AI

At the query layer, Spring AI provides `VectorStore` and `SearchRequest`. The example below illustrates passing query, topK, and similarity threshold:

~~~java
public List<Document> search(
        VectorStore vectorStore,
        String query,
        int topK,
        double threshold) {

    SearchRequest request = SearchRequest.builder()
        .query(query)
        .topK(topK)
        .similarityThreshold(threshold)
        .build();

    return vectorStore.similaritySearch(request);
}
~~~

Builder APIs may vary across Spring AI versions; check your application's dependency version during integration. `vectorStore` in this example must be bound to the index and embedding model corresponding to the configuration under test. Never use a bean configured for Model A to query an index built with Model B.

During ingestion, each chunk is converted into a `Document` with metadata and added to the matching vector store. Conceptual example:

~~~java
List<Document> documents = chunks.stream()
    .map(chunk -> new Document(
        chunk.text(),
        Map.of(
            "sourceId", chunk.sourceId(),
            "chunkIndex", chunk.chunkIndex(),
            "startOffset", chunk.startOffset(),
            "endOffset", chunk.endOffset(),
            "chunkerVersion", chunkerVersion,
            "modelRevision", modelRevision
        )
    ))
    .toList();

vectorStore.add(documents);
~~~

This snippet assumes the application has a `Chunk` type with matching accessors and a properly configured `VectorStore`. Depending on the Spring AI version, the `Document` constructor or builder may differ; what matters is storing chunk metadata alongside content for evaluation and traceability.

If metadata filtering is needed, add a filter expression to `SearchRequest` using syntax supported by your vector store adapter. Keep the same filter across corresponding comparison runs. Different filters change the candidate set and can make experimental results incomparable.

## 6. Computing Evaluation Metrics

Let `Retrieved(q, k)` be the list of k results returned for query `q`, and `Relevant(q)` be the set of labeled relevant evidence.

### Precision@k

Fraction of results in top k judged as relevant:

`Precision@k = number of relevant results in top k / k`

High Precision means the list has little noise. If the system returns fewer than k results due to a threshold, standardize the calculation: either divide by the actual result count and report result count alongside it, or divide by k treating missing slots as non-relevant. Never change rules between configurations.

### Recall@k

Fraction of relevant evidence found within top k:

`Recall@k = relevant evidence found / total relevant evidence`

Recall matters when the application must gather complete information across multiple document sections. When labels are at the text-span level, a chunk counts as a hit when its content range intersects an evidence span per a defined rule. Avoid counting multiple overlapping chunks as multiple independent hits if they merely cover the same span.

### MRR and nDCG

MRR (Mean Reciprocal Rank) measures the rank of the first relevant result. If the first relevant result is at rank 1, reciprocal rank is 1; if at rank 4, it is 1/4. MRR is the mean across all queries, with queries finding no relevant result scoring 0.

nDCG@k fits multi-level relevance labels. It rewards ranking highly relevant results above marginally relevant ones, discounted by position. Use the same relevance scale and IDCG formula across all runs.

### Operational Metrics

Retrieval quality is not the only criterion. Collect additionally:

| Group | Metrics |
|---|---|
| Results | Actual result count, no-result query rate, duplicate chunks, distinct source count |
| Quality | Precision@k, Recall@k, HitRate@k, MRR, nDCG@k |
| Latency | Query embedding time, vector search time, total p50/p95 latency |
| Cost | Ingestion duration, embedding tokens, request count, model cost, index size |
| Stability | Provider errors, timeouts, retries, filter errors, and query failures |

Do not look only at averages across the entire set. Break down by query category to spot configurations that do well on short queries but poorly on multi-passage queries, or strong on Vietnamese yet weak on English terminology.

## 7. Building the Results Table and Choosing a Configuration

Each run should record a result row with these fields:

~~~text
runId
corpusVersion
querySetVersion
modelId
modelRevision
dimensions
chunkSizeTokens
overlapTokens
chunkerVersion
topK
similarityThreshold
precisionAtK
recallAtK
mrr
ndcgAtK
noResultRate
latencyP50
latencyP95
embeddingCost
indexSize
notes
~~~

The illustrative table below shows how to read results, not a benchmark of any specific provider:

| Configuration | Recall@10 | nDCG@10 | No-result rate | p95 (ms) | Relative Cost |
|---|---:|---:|---:|---:|---:|
| A: chunk 256, Model A | 0.72 | 0.68 | 8% | 420 | 1.0x |
| B: chunk 512, Model A | 0.81 | 0.77 | 5% | 450 | 1.2x |
| C: chunk 768, Model A | 0.78 | 0.73 | 6% | 470 | 1.3x |
| D: chunk 512, Model B | 0.84 | 0.80 | 4% | 510 | 1.8x |

In this example, D achieves the highest relevance but also higher cost and p95. B may be the better choice if budget and latency matter; D may fit high-quality query flows. Decisions must rest on real SLOs and budgets rather than picking the maximum of a single metric.

A practical selection workflow:

1. Eliminate configurations that violate hard limits on p95, cost, index size, or no-result rate.
2. Among remaining candidates, compare Recall/nDCG and key query categories.
3. Review Precision and the number of chunks passed to generation to avoid adding noise or context tokens.
4. Pick a configuration balancing quality, latency, and cost.
5. Confirm the choice on the holdout set and archive the deployment configuration.

If two configurations have nearly identical quality, prefer the simpler, easier-to-operate, and lower-cost option unless business requirements dictate otherwise.

## 8. Error Analysis to Guide Tuning

When a query fails, do not immediately raise topK or lower the threshold. Inspect root causes in order:

- **No chunk contains the evidence:** review parser, preprocessing, chunk size, and overlap. Critical text may have been dropped during extraction or split apart.
- **Evidence chunk exists but ranks low:** examine the embedding model, language, terminology, normalization, and content quality.
- **Relevant chunk scores below threshold:** inspect score distribution and calibrate the threshold specifically for that configuration.
- **Relevant result exists outside topK:** raising topK can improve Recall, but measure its impact on Precision, latency, and context size.
- **Many near-duplicate results:** review overlap, chunking, deduplication, and per-document chunk caps.
- **Out-of-scope document returned:** check metadata filters and tenant/permission boundaries; this is a correctness bug to fix before optimizing relevance.
- **No results for an unanswerable query:** this can be the desired behavior. Do not force the system to return documents by lowering the threshold recklessly.

Create an error report containing queryId, configuration, topK results, sourceId, evidence span, adapter score, and reviewer notes. Never write sensitive content or raw vectors into shared logs.

## 9. Common Experimental Pitfalls

- **Changing multiple factors at once without logging configuration:** impossible to tell what caused quality to rise or fall.
- **Sharing one index across different models:** vectors may belong to incompatible representation spaces.
- **Failing to rebuild the index after changing chunking:** stored data does not match the configuration recorded in the report.
- **Comparing raw thresholds across models:** score distributions differ; calibrate per model/backend.
- **Judging by document name instead of evidence span:** a chunk lacking the answer could still be counted as relevant.
- **Using the same validation set to both tune and report final numbers:** results can overfit that set.
- **Measuring only Recall:** a large topK can boost Recall while injecting noisy results and raising generation cost.
- **Measuring only average latency:** p95/p99 expose the slow queries users actually notice.
- **Omitting corpus and model versions:** past results cannot be reproduced after data or provider updates.
- **Skipping unanswerable queries:** the system may return weak matches even when no valid evidence exists.

## 10. Completion Exercise

Execute one experimental cycle with your prepared corpus and query set:

1. Establish a baseline with chunk size 512 tokens, ~10% overlap, one embedding model, topK 5, and a backend-appropriate starting threshold.
2. Test at least three chunk size/overlap configurations while holding model and search parameters constant.
3. Pick two chunking configurations and compare at least two embedding models using separate indexes.
4. For the best setup, run a topK matrix of 3, 5, 10, and 20.
5. Calibrate at least three similarity thresholds on the validation set; report actual result counts and no-result rates.
6. Compute Precision@k, Recall@k, MRR, or nDCG on the same label set.
7. Measure p50/p95 latency, ingestion duration, embedding cost, and index size.
8. Run the chosen configuration on the holdout set and compare against the baseline.
9. Write notes on at least five failed queries or queries with major rank shifts.
10. Propose a deployment configuration along with post-release monitoring conditions.

Your submission should include configuration tables, metric tables, data versions, charts if helpful, a trade-off analysis, and rationale for the final choice. A solid report states which dataset quality was measured on, which conditions were held constant, and what limitations remain.

## 11. Self-Assessment Criteria

- A versioned corpus and query set exist with span-level relevance labels.
- A baseline is saved before varying parameters.
- Each model has a compatible index and is embedded using the exact model spec.
- Chunk size and overlap are tested in a controlled manner.
- topK and threshold are evaluated both independently and together.
- Metrics are computed by the same rules across all configurations.
- Analysis covers query categories and no-result queries.
- Latency, ingestion/embedding cost, and storage footprint are measured.
- The holdout set stays untouched until final verification.
- Selection rationale is grounded in quality, cost, and latency goals.

Upon completion, you can justify with data why a particular chunk size, embedding model, topK, and similarity threshold fit a given workload. This workflow helps optimize retrieval systematically, preserve reproducibility, and catch quality regressions when data, models, or vector store settings change.
