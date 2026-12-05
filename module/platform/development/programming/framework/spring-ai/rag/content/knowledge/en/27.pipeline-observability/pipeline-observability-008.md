# Alerting on Retrieval Degradation, Ingestion Failures, and Cost Spikes

A RAG system can keep returning HTTP 200 while quality and reliability have already degraded. The retriever returns fewer useful documents, a parser starts failing on a new file variant, the ingestion queue backs up, or model costs surge even though user traffic stays flat. When monitoring only uptime and exception rates, operations teams typically discover issues late—after users have received ungrounded answers or bills have spiked abnormally.

RAG operational alerting must combine three domains: retrieval quality, ingestion reliability, and resource consumption. Each domain has distinct signals, measurement windows, and remediation paths. A good alert pinpoints what is abnormal, the blast radius, the urgency level, and the first investigative step. Alerts built on a single isolated metric or arbitrary threshold produce false positives and train operations teams to ignore critical signals.

In the **SPRING_AI_RAG** module, this lesson covers designing metrics, baselines, and alert rules for retrieval, ingestion, and cost; integrating measurements with Spring AI, Micrometer, and observability platforms; classifying incident severity; testing alerts; and writing runbooks for controlled remediation.

## 1. Goals of RAG Alerting

Alerting is not only about detecting service downtime. For RAG, it must also catch cases where the pipeline keeps running yet stops producing useful outcomes.

Three primary operational questions:

- **Retrieval:** is the system still finding relevant, tenant-scoped, and sufficiently fresh evidence for questions?
- **Ingestion:** are new or updated documents being parsed, chunked, embedded, and indexed on time?
- **Cost:** is the cost per request or per successful outcome rising abnormally?

Distinguish technical health alerts from quality alerts. A vector store can appear healthy in latency and availability while returning irrelevant candidates. An ingestion worker can throw zero exceptions while silently skipping a file type because the parser returns an empty list. Total cost can rise simply because traffic grows, while cost per successful answer remains steady.

An alerting system should aim for early detection, clear blast-radius scoping, user-impact prioritization, and concrete next actions.

## 2. Designing Three Signal Domains

Dashboards and alerts can be organized across three domains:

| Domain | What to Protect | Key Signals |
|---|---|---|
| Retrieval quality | Questions receive relevant evidence with sufficient coverage | Offline Recall@K, relevance, empty result rate, evidence coverage, citation validity |
| Ingestion reliability | New sources become retrievable data | Success/failure rate, queue lag, stage latency, freshness, dead-letter count |
| Cost and capacity | Costs stay within budget at acceptable quality | Token usage, cost/request, cost/successful answer, embedding volume, storage, cache hits |

Do not collapse the three domains into a single overall "RAG health" score. A composite score can mask one severely degraded component while the other two look normal.

Each domain needs its own owner, SLO or target, dashboard, alert rules, and runbook. Domains should still correlate via trace ID, model version, pipeline version, and timestamps to investigate shared root causes.

## 3. Distinguishing Metric, SLI, SLO, and Alert

- **Metric:** a collected measurement, such as retrieval requests per minute.
- **SLI (Service Level Indicator):** a metric reflecting actual service quality, such as the proportion of queries returning qualifying evidence.
- **SLO (Service Level Objective):** a target for an SLI over a time window, such as 99% of queries in a defined use-case set meeting requirements.
- **Alert:** a notification triggered when an operational condition requiring attention occurs.

Not every metric warrants an alert. A metric can be valuable for trend analysis without being meaningful enough to page on-call. Alerts should tie to user impact, SLO burn risk, data loss, or budget overruns.

For example, a drop in total chunks in the vector store might simply reflect a legitimate document deletion batch. Without considering deletion events, tenant scope, and ingestion generation, an alert can fire erroneously. Metrics require context and interpretive conditions.

## 4. Defining Appropriate Retrieval SLIs

Retrieval quality is multi-dimensional and cannot be measured completely by latency or result counts.

A candidate SLI set may include:

| SLI | Meaning | How to Measure |
|---|---|---|
| Recall@K | Share of relevant evidence found in top K | Query dataset with relevance labels |
| Precision@K | Share of top-K results that are actually relevant | Query dataset with relevance labels |
| MRR | Rank position of the first relevant result | Query dataset with relevance labels |
| nDCG@K | Ranking quality with graded relevance | Query dataset with relevance labels |
| Evidence coverage | Share of evidence requirements supported by final context | Requirement/evidence annotations or calibrated evaluator |
| Empty result rate | Share of queries returning zero candidates | Online proxy |
| Authorized result rate | Share of queries returning at least one permitted result | Online proxy |
| Citation validity | Share of citations pointing to valid sources | Validator |
| Retrieval latency | Time to retrieve candidates | Timer/trace |

Recall@K and Precision@K require ground truth or relevance judgments. You cannot accurately infer them solely from production returned `Document` counts. Empty result rate is a helpful proxy, yet does not prove quality: returning 10 irrelevant documents is still poor retrieval.

Combine periodic offline evaluations to measure true quality with online proxies to detect rapid shifts between evaluation runs.

## 5. Tracking Retrieval Quality Degradation

Online signals that can indicate shifting retrieval behavior:

- Rising share of queries returning zero candidates.
- Rising share of queries returning candidates where none pass ACL checks.
- Shifts in similarity or reranker score distributions.
- Rising share of requests where context selection drops all candidates.
- Dropping evidence coverage.
- Rising share of answers flagged as insufficient evidence.
- Rising citation validation failures.
- Rising query latency or vector store errors.
- Degradation isolated to a specific query group, language, tenant, or document type.

Never set a single global similarity threshold when models, collections, or query classes have different score distributions. Scores can shift whenever embedding models, normalization, distance metrics, or corpora change.

Compare within meaningful cohorts such as retrieval strategy, model version, collection generation, and use case. Never put raw queries or document titles in metric labels due to cardinality and data-exposure risks.

## 6. Separating Retrieval Errors from Valid Empty Results

Zero results is not automatically an error. Users may ask about topics absent from the corpus or lack permission to view matching documents.

Distinguish outcomes:

| Outcome | Meaning | Handling |
|---|---|---|
| `RESULTS_FOUND` | Candidates found | Continue measuring relevance/coverage |
| `NO_MATCH` | Search succeeded but found no candidates | Track by query class |
| `FILTERED_BY_ACL` | Candidates excluded by permissions | Audit policy if rate is abnormal |
| `FILTERED_BY_POLICY` | Candidates excluded by business rules | Track by policy/version |
| `RETRIEVAL_ERROR` | Backend or adapter error | Technical alert |
| `TIMEOUT` | Did not complete before deadline | Latency/error-budget alert |
| `BUDGET_EMPTY` | No tokens left for context | Inspect prompt/history budget |

Never lump all outcomes into a single `retrieval failure`. Treating `NO_MATCH` as a backend error triggers false alarms on out-of-scope queries. Rolling `RETRIEVAL_ERROR` into zero results hides backend outages.

## 7. Measuring Freshness and Corpus Update Lag

A document may have been uploaded yet remain invisible to retrieval. Measure the elapsed time from source acceptance until the document is searchable.

Key timestamps:

- `source_received_at`
- `ingestion_started_at`
- `parse_completed_at`
- `chunk_completed_at`
- `embedding_completed_at`
- `index_committed_at`
- `retrieval_visible_at`

Freshness lag can be computed as:

\[
L_{freshness} = t_{retrieval\_visible} - t_{source\_received}
\]

Track p50, p95, and p99 by document class or ingestion path. Do not measure worker runtime alone; a job can finish while the index is not yet visible due to eventual consistency or refresh intervals.

When business requirements mandate that documents become searchable within a time bound, set a freshness SLO. Alert when p95/p99 exceeds the target or when documents stay past deadline without reaching `READY`.

## 8. Recommended Metrics for Ingestion

Ingestion spans multiple stages, so measure both per-stage and end-to-end pipeline behavior:

| Stage | Suggested Metrics |
|---|---|
| Receive/upload | Accepted count, rejected count, bytes |
| Queue | Queue depth, oldest message age, enqueue/dequeue rates |
| Parse/OCR | Success, failure, duration, empty extraction |
| Normalize | Validation failures, unsupported format |
| Chunk | Document count, chunk count, empty chunk count |
| Embed | Request count, token usage, rate limits, latency |
| Vector upsert | Success/failure, batch size, duration |
| Metadata commit | Commit failures, orphan record count |
| Publish/visibility | Indexing lag, ready count, stale count |

An overall metric such as ingestion success rate is helpful, yet per-stage metrics are needed to localize failures. For example, parse success can drop while embedding success looks normal simply because failed-parse documents never reach embedding.

Define denominators explicitly. `parse_success_rate` should be successful parses divided by valid parse attempts, not divided by total uploaded files if some files are rejected prior to parsing under policy.

## 9. Detecting Ingestion Failures by Stage

Different failure modes warrant distinct alerts:

- Parser exceptions spiking after deploying a new parser version.
- OCR returning empty text for a specific scan format.
- Chunker producing zero chunks from non-empty documents.
- Embedding provider returning rate limits or dimension mismatches.
- Vector upserts failing due to incompatible schema or collection.
- Metadata commits failing after vectors were written.
- Worker crashes causing continuous message redelivery.
- Poison messages accumulating in the dead-letter queue.
- One tenant experiencing far higher batch failures than others.

Alerts should carry `stage`, `error_code`, `pipeline_version`, `provider`, and batch outcome as bounded-cardinality labels. Document IDs and job IDs belong in controlled logs/traces, never in metric labels.

Do not alert on individual exceptions when one bad batch can emit thousands of identical errors. Aggregate by stage/error class over a time window while retaining sample logs for investigation.

## 10. Queue Lag and Backlog

High queue depth can signal that workers are falling behind incoming traffic, yet message counts alone do not reflect wait times when processing speed varies.

Track at least:

- Queue depth.
- Age of oldest message.
- Enqueue rate.
- Dequeue/processing rate.
- Active running jobs.
- Retry count.
- Dead-letter count.
- Batch completion duration.

Oldest message age is usually more actionable than queue depth for freshness alerts. A queue with 10,000 messages drained by fast workers may be healthy; a queue with 20 messages whose oldest item has waited hours likely breaches SLAs.

If queue lag climbs continuously, inspect worker concurrency, provider rate limits, batch size, downstream capacity, and poison messages. Do not immediately raise concurrency if downstream is rate-limiting; doing so can worsen the outage.

## 11. Monitoring Index Integrity

A pipeline can report ingestion success while the index remains inconsistent. Monitor consistency relationships across sources, metadata, chunks, and vectors.

Reconciliation checks and indicators:

- Document is `READY` yet has zero chunks.
- Chunk has lineage yet lacks a vector record.
- Vector record lacks lineage.
- Vector dimensions mismatch the manifest.
- Newer source revision exists while index holds an older revision.
- Revoked document remains retrievable.
- Metadata ACL version lags behind the source policy.
- Chunk count diverges from expected manifest count.
- Duplicate chunks or duplicate vector IDs are increasing.

These typically come from periodic reconciliation jobs rather than per-request real-time metrics. Alert when discrepancies cross thresholds or persist longer than the allowed sync window.

An orphan record should not automatically be deleted; it may belong to an in-flight batch. Reconciliation should inspect generation IDs and checkpoints before classifying records as orphaned.

## 12. Tracking Cost Per Operation

RAG cost extends well beyond answer generation. One request can consume resources across multiple operations:

- Query rewriting.
- Query embedding.
- Multi-query retrieval.
- Reranking.
- Answer generation.
- Evaluation or fact checking.
- Retries and fallbacks.
- Ingestion parsing/OCR.
- Document embedding and re-embedding.
- Vector storage and network/compute.

Attach token usage and cost attribution to operation type, model/provider, and pipeline version. Without splitting them, operations teams only see total spend rising without knowing whether it comes from answer generation, an ingestion backlog, or overly frequent evaluators.

For token-billed providers, estimate:

\[
C_{model} =
T_{input} \times P_{input}
+
T_{output} \times P_{output}
\]

Unit prices must come from versioned billing configuration with matching units. Some providers charge per request, cached token, batch, image, or model tier; expand the formula to match real price schedules.

## 13. Choosing Meaningful Cost Units

Tracking total cost alone is insufficient because spend naturally rises with traffic. Maintain normalized units:

| Metric | Interpretation |
|---|---|
| Cost per request | Average cost across each request |
| Cost per successful answer | Cost per answer meeting quality criteria |
| Cost per tenant | Cost allocation by tenant |
| Cost per 1,000 queries | Comparing periods with different traffic volumes |
| Embedding cost per document | Cost to ingest one document |
| Reindex cost | Cost to rebuild one generation |
| Cost per covered requirement | Cost to support one evidence requirement |

Cost per successful answer usually reflects efficiency better than cost per request, since failed or abstained requests consume resources without yielding an accepted outcome.

Never optimize cost by silently degrading quality or skipping required evaluators. Read cost alongside retrieval quality, answer quality, citation validity, and latency.

## 14. Detecting Abnormal Cost Spikes

Key cost signals:

- Input tokens/request climbing after a prompt change.
- Output tokens/request climbing due to longer answers.
- Increased query rewriting or multi-query fan-out.
- Rising retry rates multiplying model calls.
- Embedding tokens climbing due to repeated re-ingestion.
- Evaluation calls climbing because policy runs on every request.
- Falling cache hit rate.
- Model fallbacks routing to a more expensive model.
- Storage or vector counts growing unexpectedly.
- Cost per successful answer exceeding budget.

To detect anomalies, compare against baselines by hour/day, day of week, or workload type. Do not use a single flat total-cost threshold when traffic is seasonal. A scheduled bulk import can also legitimately spike embedding costs; factor maintenance windows or batch budgets into alerting.

## 15. Establishing Baselines and Alert Thresholds

Thresholds should reflect service targets, historical behavior, and impact. Three common threshold models:

- **Static threshold:** fixed limit, suited for hard boundaries such as zero dead-letter messages or maximum budget caps.
- **Baseline/anomaly:** comparison against periodic normal behavior, suited for latency, tokens/request, and cost.
- **SLO/error budget:** alerts when error-budget burn rate threatens objectives within a time window.

Examples:

| Signal | Threshold Approach |
|---|---|
| Retrieval timeout rate | Error rate exceeds threshold over 5–10 minutes |
| Evidence coverage | Drops relative to baseline over a sufficient query sample |
| Ingestion oldest age | Exceeds freshness SLO |
| Dead-letter count | Rising continuously or exceeding allowed limit |
| Cost per successful answer | Exceeds budget across multiple windows |
| Embedding rate limits | Rising alongside queue lag |

Specific numbers must be calibrated to your traffic, corpus, models, and SLAs. Never copy illustrative thresholds directly into production without baseline measurement.

## 16. Using Multiple Time Windows and Hysteresis

A brief spike may not warrant paging on-call. Conversely, a small sustained degradation can severely drain error budgets.

Techniques to apply:

- Short windows to catch sudden outages.
- Long windows to confirm persistent trends.
- Hysteresis to prevent alerts from flapping around a threshold.
- Minimum sample counts to avoid firing on tiny request volumes.
- Cooldown or grouping to consolidate a single incident.

For example, alert when the error rate exceeds threshold across both 5-minute and 30-minute windows, or when an SLO burn rate exceeds its target. On low-volume metrics, use absolute counts, oldest age, or synthetic probes rather than unstable percentages.

Avoid setting `for` durations so long that alerts arrive only after users have suffered major impact. Confirmation windows must balance false positives against time to detect.

## 17. Severity Classification

A reference classification:

| Severity | Impact | Examples |
|---|---|---|
| Critical | Core service down or severe data risk | System-wide retrieval outage; ACL bypassed |
| High | Many requests or tenants impacted | Sharp drop in evidence coverage; ingestion backlog breaches SLA |
| Medium | Single stage or workload group degraded | Parser fails on one format; cost spike on one model |
| Low/Info | Needs observation or tuning | Post-release baseline shift with no user impact |

Severity must reflect user/business impact, not just how far a metric crossed a threshold. A minor vector store latency bump may be Medium; a vector store outage across all production traffic is Critical.

Security alerts such as out-of-ACL data appearing in retrieval require dedicated incident procedures and must not be lumped into routine quality alerts.

## 18. Designing Alerts for Retrieval Quality

A retrieval alert can combine online proxies with quality evaluation:

- Rising `retrieval_error_ratio`.
- Rising `retrieval_empty_ratio` on query groups with known corpus coverage.
- Falling `evidence_coverage_ratio` on requirement-labeled query sets.
- Rising `citation_invalid_ratio`.
- `retrieval_latency_p95` exceeding SLO.
- Abnormally dropping `authorized_result_ratio`.

To reduce false positives:

1. Exclude synthetic test queries, health checks, and out-of-scope workloads.
2. Group by collection, strategy, and model version.
3. Require minimum sample counts.
4. Cross-check against the same canonical query set in offline evaluation.
5. Separate `NO_MATCH` from backend errors.
6. Account for scheduled corpus, ACL, and deletion events.

If offline Recall@K drops while online error rates stay flat, suspect embeddings, chunking, or ranking. If online empty rate climbs alongside vector timeouts, suspect infrastructure failure. Alerts should point operators to these diagnostic dimensions.

## 19. Designing Alerts for Ingestion Reliability

Critical alerts:

- Parse/embedding/upsert failure rates exceeding thresholds.
- Oldest message age exceeding the freshness objective.
- Dead-letter queue growing or holding messages too long.
- Sustained ingestion throughput below source arrival rate.
- Documents stuck in `PROCESSING` past deadline.
- Batches failing to create `READY` checkpoints.
- Reconciliation detecting orphan/missing vectors above threshold.
- A new pipeline version causing a sharp failure spike.

Stage-specific alerts are needed for localization. A generic "ingestion failed" alert lacks the detail needed for a runbook.

For high-priority documents, track freshness by source class or business priority. Do not let an experimental test batch obscure delays in high-SLA policy documents.

## 20. Designing Alerts for Cost

Cost alerts should combine absolute budgets with normalized unit costs:

- Daily/hourly total cost exceeding budget.
- Cost per successful answer rising above baseline.
- Input tokens/request climbing after a prompt release.
- Model calls/request rising unexpectedly.
- Retry/evaluation calls increasing.
- Embedding cost per document increasing.
- Falling cache hit rate driving higher model usage.
- Model fallback routing to a higher-cost tier.
- A tenant exceeding an agreed budget.

When a cost alert fires, do not automatically downgrade models or disable evaluators if doing so violates quality or security requirements. Identify the cost-driving operation, impact scope, and budget policy before making adjustments.

Guardrails can throttle requests or pause batch ingestion by tenant/workload, provided clear fallbacks and status notifications are in place.

## 21. Integrating Spring AI and Micrometer

Spring AI provides Micrometer-based observability for components such as `ChatClient`, `ChatModel`, `EmbeddingModel`, and `VectorStore` across supported implementations. These observations and metrics capture durations, operations, and provider-supplied usage metadata.

However, built-in metrics cannot know domain-specific concepts such as evidence coverage, per-document freshness, cost per successful answer, or ingestion batch completeness. Applications must add custom metrics at business boundaries.

An illustrative metric naming convention:

~~~text
rag.retrieval.requests
rag.retrieval.errors
rag.retrieval.empty
rag.retrieval.duration
rag.context.selected.documents
rag.context.selected.tokens
rag.evidence.coverage
rag.citation.invalid
rag.ingestion.documents
rag.ingestion.failures
rag.ingestion.stage.duration
rag.ingestion.queue.age
rag.ingestion.deadletter
rag.model.tokens
rag.model.calls
rag.cost.estimated
rag.cost.successful_answer
~~~

The names above are illustrative application conventions, not guaranteed default metric names emitted by Spring AI. Check the actual observations and metrics emitted by your Spring AI version.

## 22. Recording Custom Metrics with MeterRegistry

You can use `MeterRegistry` to record counters and timers for business operations. Example:

~~~java
import io.micrometer.core.instrument.Counter;
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;

import java.time.Duration;

public class RetrievalMetrics {

    private final Counter requests;
    private final Counter emptyResults;
    private final Counter errors;
    private final Timer duration;

    public RetrievalMetrics(MeterRegistry registry) {
        this.requests = registry.counter("rag.retrieval.requests");
        this.emptyResults = registry.counter("rag.retrieval.empty");
        this.errors = registry.counter("rag.retrieval.errors");
        this.duration = registry.timer("rag.retrieval.duration");
    }

    public void recordSuccess(Duration elapsed, int resultCount) {
        requests.increment();
        duration.record(elapsed);

        if (resultCount == 0) {
            emptyResults.increment();
        }
    }

    public void recordFailure(Duration elapsed) {
        requests.increment();
        errors.increment();
        duration.record(elapsed);
    }
}
~~~

This is a minimal example. Production typically requires bounded tags such as `strategy`, `provider`, `collection_group`, or `outcome`; never put raw queries, document IDs, user IDs, or trace IDs in tags.

To distinguish `NO_MATCH`, `FILTERED_BY_ACL`, and `RETRIEVAL_ERROR`, use a bounded `outcome` tag or separate counters. Ensure every request is counted in the denominator exactly once—never record both success and failure for the same attempt.

## 23. Measuring Ingestion Stages and Queue Age

Stages can be measured with `Timer`, `Counter`, and `Gauge`. Example:

~~~java
import io.micrometer.core.instrument.MeterRegistry;

import java.time.Duration;

public class IngestionStageMetrics {

    private final MeterRegistry registry;

    public IngestionStageMetrics(MeterRegistry registry) {
        this.registry = registry;
    }

    public void recordStage(
            String stage,
            String outcome,
            Duration duration) {

        registry.counter(
            "rag.ingestion.stage.completed",
            "stage", stage,
            "outcome", outcome
        ).increment();

        registry.timer(
            "rag.ingestion.stage.duration",
            "stage", stage
        ).record(duration);
    }
}
~~~

`stage` and `outcome` must come from bounded, code-controlled values such as `parse`, `chunk`, `embed`, `upsert` and `success`, `failure`, `skipped`. Never use exception messages or filenames as tags.

Queue age can be exposed via a `Gauge` or computed from the oldest message's timestamp. With `Gauge`, manage the referenced object's lifecycle carefully; never register a `Gauge` against a temporary object that can be garbage-collected. When the message broker already exports queue lag metrics, prefer the broker's authoritative measurement.

## 24. Computing Cost from Usage Metadata

Cost attribution should rely on actual provider-returned usage whenever available. When usage is absent, you may estimate it, provided it is explicitly flagged as `estimated` alongside the pricing source.

An internal cost record may include:

- Operation type.
- Provider and model ID.
- Input tokens, output tokens, or embedding tokens.
- Cached tokens if differentiated by the provider.
- Retry count.
- Price schedule version.
- Currency and billing unit.
- Request/trace reference.
- Pseudonymized tenant scope if allocation is needed.

Never put high-cardinality `tenant_id` into metric labels. Aggregate cost per tenant in a controlled billing table or analytics store, then export metrics only by workload group or budget tier.

When provider prices change, version the price schedule. Otherwise, historical cost reports may be recalculated using new rates and distort trends.

## 25. Defining Actionable Alert Rules

An alert rule needs:

- Stable name.
- Condition and time window.
- Severity.
- Impacted scope.
- Owning team/recipient.
- Linked dashboard or trace query.
- Runbook link.
- First action.
- Clear or recovery condition.

Illustrative alert definition:

~~~yaml
alert: RagIngestionFreshnessBreached
expr: rag_ingestion_oldest_message_age_seconds > 1800
for: 10m
labels:
  severity: high
  service: spring-ai-rag
annotations:
  summary: "RAG ingestion queue is older than the freshness objective"
  description: "The oldest pending ingestion message has exceeded 30 minutes."
  runbook: "runbooks/rag/ingestion-freshness.md"
~~~

This is an example Prometheus alert rule syntax; metric names and thresholds must match your actual system. Do not deploy this YAML if the metric is not instrumented or its unit is not seconds.

Alerts should describe user/system impact. "Metric X > 10" is far less useful than "new documents have not become searchable for over 30 minutes."

## 26. Alerting on SLOs and Error Budgets

For SLOs with sufficient traffic, multi-window burn-rate alerts detect when the error budget is being consumed too fast.

An example SLI is the share of retrieval requests completing within target latency with a technically valid outcome. For a quality SLI, use a labeled query set or a calibrated online evaluation stream.

Do not make an uncalibrated evaluator model the sole source of truth for an SLO. If the judge model changes, pass rates may shift even when real quality did not change.

Burn-rate design requires:

1. Defining the SLO and measurement window.
2. Defining the error budget.
3. Computing burn rates over short and long windows.
4. Selecting thresholds by urgency level.
5. Verifying sample counts and SLI reliability.
6. Testing against historical data before enabling paging.

At low traffic, percentages swing wildly. Use absolute error counts, oldest age, or synthetic probe queries instead of percentage alerts over a handful of requests.

## 27. Avoiding Cardinality Explosion

Metrics backends typically create a time series for every combination of label values. Unbounded label values cause series counts to explode rapidly.

Never use these fields as metric labels:

- Raw queries or unique per-request query hashes.
- Document IDs, chunk IDs, or source URIs.
- User IDs, conversation IDs, or request IDs.
- Exception messages.
- Prompt text or model responses.
- Arbitrary timestamps or batch IDs.

Use bounded-value labels:

- `operation`: `retrieve`, `rerank`, `generate`, `evaluate`.
- `provider`: one of the configured providers.
- `model_family`: managed model group.
- `outcome`: `success`, `failure`, `no_match`, `timeout`.
- `stage`: `parse`, `chunk`, `embed`, `upsert`.
- `strategy`: `semantic`, `keyword`, `hybrid`.

High-cardinality details belong in traces or an event store with appropriate retention and access controls. Metrics keep only aggregates and dimensions required for dashboards and alerts.

## 28. Alert Grouping, Deduplication, and Routing

A single backend outage can trigger thousands of alerts across requests. Alertmanager or an equivalent router should group by service, environment, provider, stage, and severity.

Examples:

- An unavailable vector store causes many retrieval timeouts; group into one incident per provider/cluster.
- Embedding provider rate limits cause queue lag, ingestion freshness, and retry costs to spike together; correlate these alerts into one root-cause incident.
- A buggy parser release affects only scanned PDFs; group by parser version and file class.

Do not group so broadly that critical tenants or workloads are obscured. Where impact partitioning is required, use controlled dimensions with access protection.

Route by severity and owner. Critical/High alerts can page on-call; Medium can file tickets or notify team channels; Info updates dashboards only. Configure escalation when an alert goes unacknowledged past its SLA.

## 29. Designing Dashboards That Support Alerts

Dashboards should reveal state and root causes, not merely pile up charts.

An overview dashboard can be split into:

**Retrieval**

- Request rate, error rate, and p95/p99 latency.
- Empty/no-match and authorized result rates.
- Evidence coverage and citation validity.
- Candidate count, selected count, and score distributions.

**Ingestion**

- Accepted/processed/failed documents.
- Queue depth and oldest message age.
- Stage success rates and durations.
- Dead-letter count, retry rate, and freshness lag.
- Reconciliation mismatches.

**Cost**

- Cost by operation/model.
- Input/output/embedding tokens.
- Cost per request and per successful answer.
- Cache hit rate, retry calls, and model fallbacks.
- Budget consumption by day and tenant tier.

Dashboards should provide filters for environment, model version, pipeline version, collection generation, and workload class. Avoid filtering metric dashboards by raw user/document ID; use controlled traces or diagnostic tools for individual requests.

## 30. Runbook for Retrieval Degradation Alerts

When a retrieval quality alert fires:

1. Identify the start time and affected collection/tenant/use-case scope.
2. Check vector store availability, timeouts, and latency.
3. Compare candidate counts, empty rates, and authorized result rates.
4. Check embedding model/version, dimensions, and collection generation.
5. Check corpus changes, chunking, metadata filters, and ACLs.
6. Open sample traces and context manifests to inspect which candidates were dropped.
7. Run the canonical query set to measure Recall@K, nDCG, or evidence coverage.
8. Check reranker and query rewrite versions.
9. If a recent release occurred, consider rolling back configuration or index generation.
10. Confirm metrics recover and quality evaluations return to target.

Do not immediately raise `topK` if the root cause is a broken ACL filter or incompatible embedding dimensions. Raising candidate count increases cost and widens exposure without restoring quality.

## 31. Runbook for Ingestion Failures or Backlog Growth

When an ingestion alert fires:

1. Identify affected queues, tenants, source classes, and pipeline versions.
2. Check oldest message age, enqueue/dequeue rates, and worker concurrency.
3. Identify which stage has rising failure rates or latency.
4. Check parser/OCR, embedding provider, vector store, and metadata database health.
5. Inspect retries and dead-letter queues; isolate poison messages.
6. Check quotas, rate limits, and credential rotations.
7. Verify checkpoints and idempotency before replaying batches.
8. Throttle batch intake or adjust concurrency to match downstream capacity.
9. Replay failed jobs with bounds and monitor duplicate/orphan records.
10. Run reconciliation and synthetic retrieval checks once the backlog drains.

Never purge dead-letter messages just to make dashboards look green. Retain minimal metadata per policy or source references, diagnose the root cause, and make an explicit retry/quarantine decision.

## 32. Runbook for Cost Spikes

When a cost alert fires:

1. Compare total cost against request volume and cost per successful answer.
2. Break down by operation, provider, model, and workload.
3. Inspect average and distribution of input/output tokens.
4. Inspect retries, multi-query fan-out, evaluation frequency, and fallbacks.
5. Inspect cache hit rates and prompt/context sizes.
6. Cross-check prompt, model, chunking, or ingestion batch changes.
7. Determine whether cost rose due to legitimate traffic or inefficiency.
8. Apply approved budget guardrails.
9. Re-measure quality, latency, and citations after optimizations.
10. Update forecasts and budget alerts.

Never downgrade models or skip verification steps solely to lower bills without assessing impact. Prefer safe caching, eliminating duplicate retrieval, capping fan-out, trimming unnecessary context, or tuning batch sizes.

## 33. Testing Alerts Before Production

Alert rules should be tested like code. Scenarios to cover:

- Metric crosses threshold and stays elevated long enough.
- Metric spikes briefly and recovers.
- Low traffic yields insufficient samples.
- Metrics go missing or the exporter stops.
- One tenant/workload degrades while the rest remain healthy.
- A new parser or model release increases failure rates.
- Cost rises due to legitimate traffic growth.
- Cost per successful answer rises while request rate stays flat.
- Queue lag rises while worker throughput remains high.
- Dead-letter count grows due to one repeating poison message.
- Recovery occurs and the alert resolves cleanly.

Use rule unit tests or historical data replays in staging. Never test by intentionally causing production incidents without a controlled plan.

Also test routing, grouping, escalation, silences, and runbook links. An alert with accurate metrics routed to the wrong team is still an operational failure.

## 34. Controlling Alert Fatigue

Too many alerts degrade response effectiveness. Warning signs of alert fatigue:

- One incident triggers many duplicate alerts.
- Alerts lack clear actions.
- Thresholds trigger repeatedly due to low traffic noise.
- Alerts fail to auto-resolve after recovery.
- Alerts lack assigned owners or runbooks.
- Many Medium alerts page like Critical alerts.
- Operations staff routinely silence entire alert groups.

Review periodically:

- Actionable alert ratio.
- Known false positives and false negatives.
- Time to acknowledge and time to resolve.
- Duplicate alerts per incident.
- Long-lived silences.
- Alerts lacking runbooks.
- User-experienced incidents that had no corresponding alert.

After each incident, update rules and runbooks based on evidence. Never simply raise thresholds to cut noise; that risks masking real incidents.

## 35. Security and Privacy in Telemetry

Alert payloads and dashboards can contain tenants, document IDs, queries, or cost details. Include only necessary data in notifications.

Principles:

- Never send raw prompts, document text, or model completions in alerts.
- Never place API keys, tokens, or credentials in labels/annotations.
- Pseudonymize tenant/principal identifiers when analysis requires them.
- Restrict access to dashboards and alert channels.
- Enforce retention for metrics, traces, and events.
- Use error codes instead of payload-bearing exception messages.
- Audit access to dashboards containing sensitive data.
- Separate security/audit incidents from routine quality alerts.

An alert can be forwarded through email, chat, or paging providers; treat notification text as data that spreads across external systems. Keep messages concise with an incident code and a link to a protected internal system.

## 36. Example Alert Matrix

The table below illustrates combining conditions, severity, and actions:

| Alert | Reference Condition | Severity | First Action |
|---|---|---|---|
| `RetrievalBackendUnavailable` | Sustained high errors/timeouts | Critical | Check vector store/provider |
| `RetrievalEmptyRateHigh` | Empty rate rises over sufficient cohort samples | Medium/High | Check corpus, filters, and query distribution |
| `EvidenceCoverageDrop` | Coverage drops relative to baseline | High | Run golden queries and open context manifest |
| `CitationInvalidRateHigh` | Citation validator failures rise | High | Check source mapping and prompts |
| `IngestionFreshnessBreached` | Oldest age exceeds freshness SLO | High | Check queues and workers |
| `IngestionDeadLetterGrowing` | DLQ grows continuously | Medium/High | Classify poison messages |
| `ParserFailureSpike` | Parse errors rise post-release | Medium/High | Compare parser version and file class |
| `EmbeddingRateLimited` | Rate limits and queue lag rise together | Medium | Check quotas and concurrency |
| `RagCostBudgetBurn` | Cost burn exceeds budget | High | Break down by operation/model |
| `CostPerSuccessfulAnswerAnomaly` | Normalized cost rises persistently | Medium/High | Check tokens, retries, and cache |

Conditions and severities must be tuned to your SLOs, workloads, and impact levels. This table does not replace real production alert rules.

## 37. Implementation Workflow

Implement in order:

1. Define owners and SLIs/SLOs for retrieval, ingestion, and cost.
2. Standardize outcome codes and denominators for every metric.
3. Enable built-in Spring AI/Micrometer instrumentation.
4. Add custom business counters, timers, and gauges.
5. Collect usage metadata to attribute tokens and cost by operation.
6. Build baselines by model, collection, workload, and time of day.
7. Design appropriate static, anomaly, or SLO burn-rate alerts.
8. Assign severities, owners, routing, and runbooks.
9. Test alerts against historical data and simulated incidents.
10. Deploy dashboards with trace links and context manifest references.
11. Monitor false positives, alert fatigue, and time to remediate.
12. Review thresholds after releases or provider/model changes.

Start with a few high-impact alerts: retrieval backend errors, evidence coverage drops, ingestion freshness breaches, and cost-per-successful-answer anomalies. Once baselines stabilize, expand gradually per workload.

## 38. Pre-Release Checklist

- Retrieval, ingestion, and cost have clear SLIs/SLOs or targets.
- Offline retrieval quality is measured using query datasets with relevance labels.
- Online proxies are not misinterpreted as Recall@K or Precision@K.
- `NO_MATCH`, `FILTERED_BY_ACL`, `RETRIEVAL_ERROR`, and `TIMEOUT` are separated.
- Metrics exist for candidates, authorized results, evidence coverage, and citation validity.
- Ingestion has per-stage metrics, queue age, throughput, and dead-letter counts.
- Freshness is measured from source receipt to retrieval visibility.
- Cost is broken down by operation, model/provider, and workload.
- Cost per successful answer and budget guardrails are in place.
- Model prices and usage schedules are versioned.
- Metric labels use only bounded-cardinality value sets.
- Raw queries, document IDs, and user IDs are excluded from metric labels.
- Alerts include severity, owner, action, runbook, and recovery condition.
- Thresholds are calibrated using baselines and sample counts.
- Appropriate time windows, hysteresis, and grouping are configured.
- Dashboards exist for retrieval, ingestion, and cost.
- Alert rules are tested against spikes, sustained failures, and recovery.
- Routing and escalation are verified.
- Telemetry does not expose prompts, documents, or secrets.
- Alert fatigue is reviewed post-incident and on a regular schedule.

RAG alerting is valuable when it connects technical signals to their impact on evidence, corpus freshness, and cost per useful outcome. Spring AI and Micrometer provide the instrumentation foundation for models, embeddings, and vector stores; applications add business metrics for evidence coverage, ingestion freshness, and cost attribution. When outcomes are clearly classified, thresholds are grounded in baselines/SLOs, and alerts carry owners and runbooks, operations teams can spot degradation early and fix the right layer instead of reacting blindly by increasing `topK`, raising concurrency, or downgrading models.

## References

- [Spring AI — Observability](https://docs.spring.io/spring-ai/reference/observability/index.html)
- [Spring Boot — Metrics and Monitoring](https://docs.spring.io/spring-boot/reference/actuator/metrics.html)
- [Micrometer — Meter Registry](https://docs.micrometer.io/micrometer/reference/concepts/registry.html)
- [Micrometer — Timers](https://docs.micrometer.io/micrometer/reference/concepts/timers.html)
- [Prometheus — Alerting Rules](https://prometheus.io/docs/prometheus/latest/configuration/alerting_rules/)
- [Prometheus — Alertmanager](https://prometheus.io/docs/prometheus/latest/alertmanager/)
- [Google SRE — Alerting on SLOs](https://sre.google/workbook/alerting-on-slos/)
