# Finalizing Quality, Performance Reports, and Operational Procedures

In the **Spring AI Embeddings & Vector Store** module, a semantic search system is only ready for production when the engineering team proves three things: retrieval results meet user needs, the system operates within performance and cost budgets, and operations can detect, resolve, and recover from incidents. Successfully generating embeddings or returning a list of documents from a query is not enough to conclude the system works well.

This hands-on practice guides you through completing an operational report for a pipeline covering document processing, chunking, embedding generation with `EmbeddingModel`, and storage and querying via `VectorStore` (optionally backed by PGvector). The report brings together retrieval quality evaluation, performance benchmarking, cost tracking, data verification, and incident runbooks. The final output is an evidence package to decide whether to proceed with rollout, tune further, or roll back to a previous index/model version.

## 1. Objectives and Deliverables

Suppose the team operates an internal document Q&A application. Users ask natural-language questions; the application embeds the question, searches for semantically close chunks in the vector store, filters by tenant and document status, and passes matching passages to answer generation.

Upon completing this practice, the team should produce four deliverables:

1. **Retrieval quality report**: evaluation query set, relevance labels, Recall@k, Precision@k, MRR or nDCG, error analysis, and improvement proposals.
2. **Performance and cost report**: p50/p95/p99 latency, throughput, error rate, tokens, batch size, document/chunk counts, estimated cost, and resource limits.
3. **Dashboards and alerts**: metrics to track, Service Level Objectives (SLOs), alert thresholds, and designated owners.
4. **Operational procedures**: routine checks, incident handling, data synchronization, re-indexing, change rollout, and rollback.

The report must specify the environment, measurement timestamp, application version, embedding model, chunking configuration, vector index, evaluation dataset, and test load. Without these details, readers cannot compare results across two releases.

## 2. Locking Scope and System Configuration

Before measuring, build a configuration table for the pipeline. Never change multiple components simultaneously in a single test run if the goal is to isolate what caused quality changes.

| Component | Information to Record |
|---|---|
| Application | Build version, commit, or release ID |
| Spring AI | Running dependency version |
| Embedding model | Provider, model ID, version, or snapshot |
| Vector store | SimpleVectorStore, PGvector, or other backend |
| Vector index | Collection/table name, dimensions, similarity metric |
| Chunking | Chunk size, overlap, structural splitting rules |
| Preprocessing | Text normalization, filtering, metadata enrichment |
| Retrieval | topK, similarity threshold, filter expression |
| Data | Source document count, chunk count, tenant count, sync timestamp |
| Infrastructure | CPU, RAM, database instance, connection pool, network |
| Testing | Query count, concurrency, duration, and environment |

Example test configuration:

```yaml
app:
  retrieval:
    top-k: 5
    similarity-threshold: 0.70
  chunking:
    size: 800
    overlap: 120
  embeddings:
    provider: provider-a
    model: embedding-model-v2
  vector-store:
    type: pgvector
    index: knowledge_v2
```

These numbers only illustrate how to document configuration. Use the exact unit your chunker applies—such as characters or tokens—rather than writing `size` and leaving readers to guess. The similarity threshold must be calibrated to the model, metric, and dataset. Never treat a value like 0.70 as a universal standard across all systems.

When comparing two configurations, hold the dataset and query set constant. Vary only one factor at a time, such as chunk size, topK, or embedding model. For changes with cascading effects, record every changed variable so the experiment remains reproducible.

## 3. Building the Query Set and Relevance Labels

Retrieval quality must be evaluated on questions representative of real needs. Never cherry-pick questions simply because matching documents are easy to find. Collect them from privacy-scrubbed logs, domain-expert authored questions, or common support scenarios.

Each query requires a verified list of relevant documents. You can format evaluation data as:

| Query ID | Question | Relevant Documents | Relevance Grade |
|---|---|---|---|
| Q-001 | How to configure a PGvector connection? | DOC-12, DOC-18 | 3, 2 |
| Q-002 | When should documents be split into chunks? | DOC-04, DOC-09 | 3, 2 |
| Q-003 | How to filter results by tenant? | DOC-21 | 3 |
| Q-004 | How to measure embedding cost? | DOC-31, DOC-32 | 3, 2 |

Relevance grades can use a 0–3 scale:

- **0**: irrelevant or misleading.
- **1**: marginally relevant, provides context only.
- **2**: answers a substantial part of the question.
- **3**: directly answers the question.

If only binary evaluation is needed, mark documents as relevant or irrelevant. If you want graded ranking evaluation, use 0–3 labels to compute nDCG.

Slice the query set by topic, language, length, difficulty, and tenant. Reserve a fixed test set never used to tune chunking or thresholds. You can use a development set for tuning configurations and run final reporting only on the holdout test set. This reduces the risk of overfitting to a known set of questions.

Before running, agree on labeling rules. When two reviewers disagree, include an adjudication step or record inter-annotator agreement. Relevance must be judged on content and ability to answer the question, not merely keyword overlap.

## 4. Choosing Retrieval Quality Metrics

Common metrics complement one another. Never rely on a single number to judge whether a system is good or bad.

**Precision@k** measures the fraction of relevant results in top k:

\[
Precision@k = \frac{\text{Number of relevant results in top k}}{k}
\]

**Recall@k** measures the fraction of labeled relevant documents found in top k:

\[
Recall@k = \frac{\text{Relevant documents found in top k}}{\text{Total labeled relevant documents}}
\]

**Mean Reciprocal Rank (MRR)** measures the rank of the first relevant result:

\[
MRR = \frac{1}{|Q|}\sum_{q \in Q}\frac{1}{rank_q}
\]

If a query yields no relevant result, its reciprocal rank is 0.

**nDCG@k** evaluates ranking quality when relevance labels are multi-level. DCG is summed from the relevance score at each rank and then normalized by ideal DCG:

\[
DCG@k = \sum_{i=1}^{k}\frac{2^{rel_i}-1}{\log_2(i+1)}
\]

\[
nDCG@k = \frac{DCG@k}{IDCG@k}
\]

Here `rel_i` is the relevance score of the result at position i; `IDCG` is the DCG score if documents were sorted in ideal order.

In addition, track:

- **Empty-result rate**: percentage of queries returning no results.
- **Filter correctness**: percentage of results satisfying tenant, status, and access conditions.
- **Freshness**: delay from when a document changes at the source until the update appears in the index.
- **Coverage**: percentage of current source documents indexed.
- **Duplicate rate**: percentage of results repeating the same source document or identical content.
- **Answer support rate**: when evaluating full RAG, percentage of answers supported by retrieved chunks.

Low Precision can clutter the context with noisy passages. Low Recall can omit essential documents before the LLM generates an answer. MRR and nDCG reveal whether relevant results appear near the top. Choose primary metrics aligned with product goals and monitor secondary metrics to catch side effects.

## 5. Running a Retrieval Evaluator on Spring AI

Spring AI provides the `VectorStore` interface for searching via `SearchRequest`. You can build a lightweight evaluator that runs the same query set against each configuration and stores results by query ID.

Define evaluation data structures:

```java
import java.util.List;
import java.util.Map;

record EvaluationQuery(
    String id,
    String text,
    Map<String, Integer> relevanceByDocumentId
) {}

record QueryResult(
    String queryId,
    List<String> retrievedDocumentIds
) {}
```

Query adapter using `VectorStore`:

```java
import java.util.List;

import org.springframework.ai.document.Document;
import org.springframework.ai.vectorstore.SearchRequest;
import org.springframework.ai.vectorstore.VectorStore;

class VectorStoreRetriever {

    private final VectorStore vectorStore;

    VectorStoreRetriever(VectorStore vectorStore) {
        this.vectorStore = vectorStore;
    }

    List<String> retrieve(String query, int topK) {
        SearchRequest request = SearchRequest.builder()
            .query(query)
            .topK(topK)
            .build();

        List<Document> documents = vectorStore.similaritySearch(request);

        return documents.stream()
            .map(Document::getId)
            .toList();
    }
}
```

If the application uses metadata filters, apply the same filter policy in the evaluator as in the production flow. For instance, tenant must come from a well-defined test context rather than hardcoding one filter and concluding the entire system is secure. The evaluation dataset must also include cases testing unauthorized documents.

You can compute Precision@k, Recall@k, and Reciprocal Rank from result IDs:

```java
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.stream.Collectors;

class RetrievalMetrics {

    double precisionAtK(
            List<String> retrieved,
            Set<String> relevant,
            int k) {
        if (k <= 0) {
            throw new IllegalArgumentException("k must be positive");
        }

        long hits = retrieved.stream()
            .limit(k)
            .distinct()
            .filter(relevant::contains)
            .count();

        return (double) hits / k;
    }

    double recallAtK(
            List<String> retrieved,
            Set<String> relevant,
            int k) {
        if (k <= 0) {
            throw new IllegalArgumentException("k must be positive");
        }
        if (relevant.isEmpty()) {
            return 0.0;
        }

        long hits = retrieved.stream()
            .limit(k)
            .filter(relevant::contains)
            .distinct()
            .count();

        return (double) hits / relevant.size();
    }

    double reciprocalRank(
            List<String> retrieved,
            Set<String> relevant) {
        for (int i = 0; i < retrieved.size(); i++) {
            if (relevant.contains(retrieved.get(i))) {
                return 1.0 / (i + 1);
            }
        }
        return 0.0;
    }

    double meanReciprocalRank(
            List<List<String>> resultLists,
            List<Set<String>> relevanceSets) {
        if (resultLists.size() != relevanceSets.size()
                || resultLists.isEmpty()) {
            throw new IllegalArgumentException("Invalid evaluation set");
        }

        double total = 0.0;
        for (int i = 0; i < resultLists.size(); i++) {
            total += reciprocalRank(
                resultLists.get(i),
                relevanceSets.get(i)
            );
        }
        return total / resultLists.size();
    }
}
```

In production implementations, add checks for duplicate IDs in results, queries without relevance labels, and cases with fewer than k results. The Precision@k formula here uses a fixed denominator k; if a report uses another convention, document it explicitly to prevent invalid cross-tool comparisons. Queries without labeled relevant documents must be categorized separately rather than silently entering the Recall denominator.

For nDCG, use integer relevance grades from 0 to 3. Order actual relevance scores by retrieval rank to compute DCG; sort the same label set in descending order to compute IDCG. If IDCG equals 0, mark the query as lacking sufficient labels for nDCG evaluation.

## 6. Interpreting Results and Analyzing Retrieval Failures

After running the evaluator, do not examine only average scores. Persist per-query results to identify failure patterns.

| Failure Group | Symptom | Investigation Path |
|---|---|---|
| Missing documents | Low Recall@k | Check ingestion, chunking, metadata, and threshold |
| Noisy results | Low Precision@k | Check duplicate content, oversized chunks, and filters |
| Poor ranking | Low MRR/nDCG | Evaluate embedding model, topK, and reranking |
| No results | High empty-result rate | Check threshold, language, embeddings, and index coverage |
| Stale data | Poor freshness | Check outbox, sync schedule, retries, and checkpoints |
| Out-of-scope data leak | Filter correctness failure | Check tenant context and access controls across every call path |

Pull a sample of the lowest-scoring queries for manual inspection. For each query, record the question, relevance labels, top results, metadata, similarity scores if exposed by the backend, and suspected cause. Never write sensitive content into widely shared reports; use query IDs and anonymized document codes instead.

When tuning chunking, inspect chunk length, overlap, heading or paragraph boundaries, and context preservation. Chunks that are too small lose context; chunks that are too large mix multiple topics and lower precision. Increasing topK can boost Recall while raising context noise and generation cost. Every change must therefore be evaluated against the exact same query set and data version.

## 7. Measuring Performance Under Representative Load

A single manual query does not reflect production performance. Load test designs should simulate:

- Concurrent query volume and request rate over time.
- Distributions of question length, topK, and metadata filters.
- Repeated hot queries and novel queries.
- Concurrent index writes occurring while queries run.
- Startup, cold caches, and steady-state operation.
- Timeouts, rate limits, and retries from the embedding provider or database.

Record at least these metrics:

| Metric | Interpretation |
|---|---|
| Throughput | Completed queries per second |
| Latency p50 | Experience of the median request |
| Latency p95/p99 | Latency of the slowest request tail |
| Error rate | Failed requests over total requests |
| Timeout rate | Requests exceeding time limits |
| Database pool usage | Connection pool utilization |
| CPU/RAM | Application and database resources |
| Embedding API latency | Latency to generate query vectors |
| Search latency | Vector store query latency |
| Indexing lag | Delay between data source and index |

Measure query embedding time and vector store search time separately if the architecture permits. End-to-end endpoint latency can include authentication, preprocessing, embedding, database queries, reranking, and answer generation. Recording only a single aggregate Timer makes bottlenecks hard to isolate.

With PGvector, inspect query plans and verify indexes match the similarity metric, vector dimensions, and filters. Observe query duration, rows scanned, rows returned, vacuum/analyze status, and memory consumption. Index or database parameter tuning must be tested against production-scale data volumes.

Run at least three phases: ramp-up load to locate limits, sustained load to measure steady-state behavior, and a spike test to verify recovery after sudden bursts. Record load-generator configs and data seeds so results are reproducible.

## 8. Aggregating Tokens and Cost

Embedding cost should be broken down by model, provider, and operation. Separate indexing costs from query embedding costs. If the pipeline retries, measure usage at the actual request boundary so you do not count one business batch when the provider received multiple calls.

When pricing is quoted per million input tokens:

\[
Cost = \frac{InputTokens}{1\,000\,000}
\times PricePerMillionTokens
\]

Illustrative example: 3,500,000 tokens at a unit price of 0.08 USD per million tokens yields an estimated cost:

\[
3{,}500{,}000 / 1{,}000{,}000 \times 0.08 = 0.28\text{ USD}
\]

This is an illustrative calculation; actual pricing must come from the provider's active rate card. When the provider returns actual usage figures, prefer those for reconciliation. If estimating via a tokenizer, state the source and potential variance clearly.

The report should include line items for:

- Input tokens by model and operation.
- Batch count, chunk count, and source document count.
- Backfill embedding cost.
- Dual-write embedding cost.
- Query embedding cost.
- Cost from retries or failed requests if billed by the provider.
- Storage, database query, and infrastructure costs reported separately.

Do not lump vector database costs into embedding costs without corresponding measurements. State the currency and pricing effective date. When comparing models, present cost per 1,000 queries and cost per 1,000 chunks alongside retrieval quality so you avoid choosing a cheap model that fails quality requirements.

## 9. Dashboards, SLOs, and Alerts

Dashboards should cover four perspectives: retrieval quality, query performance, ingestion health, and cost. Metrics must use bounded-cardinality tags such as `model`, `provider`, `operation`, `index_generation`, and `environment`. Never use query text, document ID, user ID, or tenant ID as metric tags due to high cardinality and potential data exposure.

Example dashboard panels:

1. **Retrieval quality**: Recall@k, Precision@k, MRR/nDCG on periodic evaluation sets, empty-result rate, filter correctness.
2. **Search performance**: throughput, p50/p95/p99, error rate, timeout rate, embedding latency, and database latency.
3. **Ingestion health**: documents ingested, chunks indexed, batch errors, retries, queue lag, and freshness.
4. **Cost**: tokens by model/operation, estimated daily/monthly spend, cost per 1,000 queries.
5. **Infrastructure**: CPU, RAM, connection pool, database storage, index size, and backup status.

SLOs must align with product requirements and be grounded in baseline measurements. Illustrative targets might be p95 retrieval under 500 ms at normal load, error rate under 1% over a 30-minute window, and freshness under 10 minutes. Never adopt these numbers blindly; your actual system, SLAs, and budget dictate thresholds.

Alerts should fire only when actionable:

- Sustained p95 or p99 SLO breach.
- Error rate or timeout rate exceeding threshold.
- Continuously growing queue lag with stalled ingestion.
- Freshness exceeding business limits.
- Rising provider rate limits or authentication errors.
- Projected cost approaching budget cap.
- Drop in filter correctness or cross-tenant result leakage detected.
- Database storage or index size approaching limits.

For quality metrics, never alert on a single query. Run periodic evaluations on a fixed set and alert when scores drop significantly below baseline or an agreed confidence interval. Every alert must specify an owner, severity, dashboard link, and matching runbook.

## 10. Routine Operational Procedures

Clear operational routines catch drift before users report issues.

| Frequency | Task | Evidence |
|---|---|---|
| Every deployment | Smoke test search, filters, and embedding provider | Test results, release ID |
| Continuous | Monitor latency, errors, tokens, queue lag | Dashboards and alerts |
| Daily | Review ingestion lag, retries, dead-letter queue, and cost | Operations report |
| Weekly | Run retrieval evaluation on fixed dataset | Recall@k, MRR/nDCG, and failure analysis |
| Monthly | Reconcile usage/cost and index growth | Cost and capacity report |
| Before model/chunker change | Backfill new index, shadow search, canary, and rollback plan | Migration report |
| Per backup policy | Verify backups and test restoration | Restore test log |

Every indexing run needs an event ID or correlation ID, processing status, and retry capability. When source data changes, index updates must be idempotent. If using an outbox, mark events complete only after the vector store confirms writes succeeded. With multiple generations, track sync state independently per generation.

Deletion must also operate as a tracked data flow: consume delete events, remove chunks belonging to the source document, verify results no longer appear, and record completion. When tenant or access permissions change, update metadata and verify filters immediately after sync.

## 11. Runbook for Common Incidents

**Search returns few or no results**

1. Check index coverage and freshness.
2. Verify query embeddings are being generated successfully.
3. Confirm topK, similarity threshold, and filter expressions.
4. Inspect tenant context, metadata, and document status.
5. Re-run queries by ID from the evaluation set to distinguish data issues from configuration issues.
6. If necessary, compare against baseline and roll back to the last stable retrieval config.

**Results include unauthorized documents**

1. Treat as a data authorization incident; restrict or pause the affected query path per incident protocol.
2. Identify the request, generation, index, and filters applied.
3. Verify tenant came from authenticated context rather than an arbitrary client parameter.
4. Audit all retrieval paths and caches to ensure uniform policy enforcement.
5. Remediate, run negative tests for other tenants, and confirm no violating results remain.
6. Document impact scope and follow internal notification procedures per organizational policy.

**Ingestion slows down or batches fail repeatedly**

1. Check queue lag, retry counts, and dead-letter queue.
2. Check provider quotas, rate limits, timeouts, and status.
3. Inspect batch sizes, concurrency, and connection pool usage.
4. Throttle submission rate if the provider or database is overloaded.
5. Recover workers, resume from checkpoints, and verify idempotency.
6. Reconcile source document/chunk counts against the index after processing.

**Sudden latency spike**

1. Isolate whether time increased in the embedding API, vector query, or application layer.
2. Inspect p95/p99, CPU/RAM, database connections, and query plans.
3. Review recent changes to models, topK, filters, chunking, or indexes.
4. If correlated with a release, revert to the prior stable configuration.
5. Re-run standard load checks and confirm latency recovers.

**Embedding cost exceeds forecast**

1. Break down token usage by model and operation.
2. Check retries, repeated backfills, chunk overlap, and duplicate documents.
3. Reconcile tokenizer estimates against provider-reported usage.
4. Temporarily throttle or pause non-urgent batches if over budget.
5. Identify the source of excess spend and plan optimizations paired with quality checks.

Every production rollback or config change must record an owner, timestamp, reason, and post-change verification evidence. Update runbooks after every incident so future responses do not rely on tribal memory.

## 12. Quality, Performance, and Operations Report Template

You can use the following template for a release report. Bracketed or empty fields must be filled from actual measurements; never use illustrative numbers from this lesson as production evidence.

```markdown
# Vector Search Operations Report

## 1. Release Information
- Release:
- Measurement time:
- Environment:
- Spring AI version:
- Embedding provider/model:
- Vector store/index:
- Chunking configuration:
- topK / similarity threshold:
- Dataset version:

## 2. Retrieval Quality
- Evaluation queries:
- Labeled relevant documents:
- Precision@k:
- Recall@k:
- MRR:
- nDCG@k:
- Empty-result rate:
- Filter correctness:
- Freshness:
- Top failure cases:
- Comparison with baseline:

## 3. Performance
- Test duration:
- Concurrency / request rate:
- Throughput:
- Latency p50 / p95 / p99:
- Error / timeout rate:
- Embedding API latency:
- Vector query latency:
- CPU / RAM / DB connections:

## 4. Ingestion and Cost
- Source documents:
- Indexed chunks:
- Failed batches / retries:
- Queue lag:
- Input tokens by model:
- Estimated or provider-reported usage:
- Embedding cost by operation:
- Database and infrastructure cost:

## 5. SLOs and Alerts
- SLO status:
- Alerts triggered:
- Error budget consumed:
- Open incidents:

## 6. Decision
- Decision: GO / CONDITIONAL GO / NO-GO
- Evidence:
- Known risks:
- Required actions:
- Owner and due date:

## 7. Operations and Rollback
- Dashboard:
- Runbook:
- Backup / restore evidence:
- Active model and index generation:
- Rollback trigger:
- Rollback procedure:
- Responsible owner:
```

Attach time-series charts, representative failed query tables, filter test outputs, and backup/restore evidence to the report. When comparing against a baseline, keep the same dataset, load profile, and metric formulas. Explicitly note any differences that make the comparison less than strictly equivalent.

## 13. Example Report Analysis and Decision-Making

The table below contains synthetic data to illustrate analysis; it does not represent a measured system:

| Metric | Baseline | Candidate | Notes |
|---|---:|---:|---|
| Recall@5 | 0.78 | 0.84 | Candidate retrieves more relevant documents |
| MRR | 0.66 | 0.72 | First relevant result ranks higher |
| Precision@5 | 0.62 | 0.60 | Slight noise increase; analyze query groups |
| Search p95 | 410 ms | 470 ms | Still needs comparison against SLO |
| Error rate | 0.3% | 0.4% | Monitor closely under higher load |
| Cost / 1,000 queries | 0.09 USD | 0.11 USD | Candidate is more expensive under assumptions |

The Candidate improves Recall@5 and MRR while Precision@5 dips and latency and cost rise. You cannot decide based on higher Recall alone. Verify whether extra noisy results degrade final answer quality, whether p95 remains within SLO, and whether the cost increase fits the budget.

Decisions can be categorized as:

- **GO** when primary quality metrics hit targets, performance and cost stay within bounds, filter correctness passes, and runbooks are ready.
- **CONDITIONAL GO** when manageable risks remain with clear mitigations, owners, and due dates; limit rollout scope accordingly.
- **NO-GO** when quality falls short, authorization bugs exist, data is missing, SLOs are persistently breached, or no reliable recovery path exists.

Never let strong averages mask a severe failure for one user segment or tenant. Security and data-integrity checks must be evaluated separately as mandatory release gates.

## 14. End-to-End Practice Exercise

Execute the following sequence in a development or staging environment:

1. Record application, model, vector store, chunking, topK, threshold, and dataset versions.
2. Build a representative query set, attach relevance labels, and hold out a fixed test set.
3. Write an evaluator calling `VectorStore.similaritySearch`, record retrieved IDs, and compute Precision@k, Recall@k, and MRR; add nDCG if graded labels exist.
4. Run baseline and candidate on the exact same dataset and load profile; save per-query outputs for failure analysis.
5. Run load tests with ramp-up concurrency, sustained load, and spikes; collect p50/p95/p99, throughput, errors, and resource metrics.
6. Aggregate tokens, batches, documents/chunks, retries, and costs by model and operation.
7. Build dashboards for retrieval quality, search performance, ingestion health, and cost; define SLOs, alert owners, and runbooks.
8. Verify freshness, filter correctness, document deletion, backups, and restore capability.
9. Complete the report template with measured data, document risks, and record a GO, CONDITIONAL GO, or NO-GO decision.
10. Conduct at least one game-day drill simulating an ingestion or latency incident, execute recovery per the runbook, and archive evidence.

## 15. Completion Criteria

This practice is complete when the team can demonstrate and reproduce:

- A versioned, categorized evaluation query set with relevance labels.
- Precision@k, Recall@k, MRR, or nDCG results alongside failure analysis of missed queries.
- Load test results with p50/p95/p99, throughput, error rate, and test configuration.
- Token, batch, document/chunk, retry, and cost figures with clear attribution.
- Dashboards and SLOs tied to owners, alerts, and runbooks.
- Verification of ingestion freshness, tenant filters, data deletion, and backup/restore.
- A release report containing evidence, risks, next actions, and a GO/CONDITIONAL GO/NO-GO decision.
- One rehearsed operational incident drill with recorded recovery results.

After completing this practice, you can evaluate vector search empirically, present quality and performance in comparable terms, control embedding spend, and establish operational procedures capable of detecting, handling, and recovering from issues. This is the final step in turning a Spring AI Embeddings & Vector Store pipeline from a technical experiment into an observable, continuously improvable production service.
