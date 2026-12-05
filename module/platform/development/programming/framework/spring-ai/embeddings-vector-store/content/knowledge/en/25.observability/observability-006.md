# Setting Up Alerts for Latency, Ingestion Errors, and Stale Data

## Context

In the `SPRING_AI_EMBEDDINGS_VECTOR_STORE` module, a Spring AI application uses `EmbeddingModel` to convert text into vectors and `VectorStore` to store and search content by semantic similarity. A system can still return HTTP 200 while service quality has degraded: queries take several seconds, the ingestion pipeline continuously drops documents, or the vector store has not received the latest document versions. If you only monitor process health and request counts, these problems may be detected too late.

Operational alerts should focus on signals that directly affect users and knowledge freshness. This lesson guides you through building alerts across three categories:

- **Latency:** embedding duration, vector search duration, and total request duration exceeding targets.
- **Ingestion errors:** rejected documents or chunks, parsing failures, embedding call failures, vector write errors, or growing backlogs.
- **Stale data (freshness):** last successful sync too old, processing watermarks lagging behind, or partitions failing to advance.

The examples use Spring Boot Actuator, Micrometer, and Prometheus. Metric names in the examples are custom application-defined metrics; align names, units, labels, and semantics across code, Prometheus, and dashboards. Thresholds are illustrative and must be calibrated to your SLOs, ingestion schedules, and actual data characteristics.

## 1. Defining Signals and Alert Objectives

Before writing rules, define what each alert detects and what the recipient must do when it fires. A good alert has four properties:

1. Measurable through a reliable signal.
2. Tied to a concrete impact, such as slow queries or missing new documents.
3. Configured with thresholds and time windows that distinguish real incidents from brief spikes.
4. Assigned to an owner or team with an initial remediation guide.

Do not create alerts for every exception or every metric. Too many low-value alerts cause on-call engineers to ignore critical ones. Distinguish alerts requiring immediate action (pages) from alerts for investigation during business hours (tickets or notifications).

### 1.1. Defining SLIs and SLOs

An SLI (Service Level Indicator) is a metric reflecting actual quality. An SLO (Service Level Objective) is the target set for that metric over a time window.

Examples:

| Dimension | SLI | Illustrative SLO |
|---|---|---|
| Query latency | p95 vector search duration | 95% of queries under 1 second over the evaluation window |
| Ingestion reliability | Document ingestion failure rate | Failure rate below 1% over 30 minutes |
| Freshness | Lag from source update time to processed watermark | Data arrives within 15 minutes of source emission |
| Backlog | Number of documents awaiting processing | Backlog does not exceed threshold for an extended duration |

These numbers are only examples illustrating how to define targets. For a nightly scheduled ingestion workload, alerting on stale data after 15 minutes is inappropriate. Conversely, a knowledge base supporting near-real-time operations may need tighter thresholds.

SLOs should reflect user needs and data contracts. Alerts fire when signals indicate an objective is being breached or is about to be breached, rather than on a transient outlier.

### 1.2. Distinguishing the Three Signal Types

- **Metrics:** used to track trends and compute rates, percentiles, backlogs, or data age.
- **Logs:** explain where a specific ingestion or query failed and with which error code.
- **Traces:** show whether time was spent in parsing, embedding, vector writing, querying, or another downstream service call.

Metrics typically trigger alerts; logs and traces help investigate root causes. Never put document text, user questions, or vectors into metric labels.

## 2. Measuring Latency in the Embedding and Retrieval Pipeline

A RAG or semantic search request may pass through multiple steps:

~~~text
HTTP request
   |
   v
Validate / normalize query
   |
   v
EmbeddingModel
   |
   v
VectorStore similarity search
   |
   v
Post-filter / authorization
   |
   v
Response
~~~

Measuring each step separately helps pinpoint where latency originates. If you only measure total HTTP duration, you cannot tell whether delays come from the embedding provider, the database, filtering, or application logic.

Useful metrics:

| Metric | Meaning | Meter Type |
|---|---|---|
| `rag_embedding_call_duration_seconds` | Duration of embedding model calls | Timer/histogram |
| `rag_vector_search_duration_seconds` | Duration of VectorStore searches | Timer/histogram |
| `rag_query_pipeline_duration_seconds` | Total query processing duration | Timer/histogram |
| `rag_embedding_requests_total` | Model call count by outcome | Counter |
| `rag_vector_search_requests_total` | Search count by outcome | Counter |

With a Micrometer Timer, Prometheus receives histogram series such as `_bucket`, `_count`, and `_sum` when histograms are properly configured. The p95 percentile can be computed from histogram buckets. Enable histograms on timers used for percentile alerting; client-side percentiles cannot substitute for histograms aggregated across multiple instances.

### 2.1. Recording Timers with Micrometer

Example measuring vector search duration:

~~~java
@Service
public class MeasuredVectorSearch {

    private final VectorStore vectorStore;
    private final MeterRegistry meterRegistry;

    public MeasuredVectorSearch(
            VectorStore vectorStore,
            MeterRegistry meterRegistry) {
        this.vectorStore = vectorStore;
        this.meterRegistry = meterRegistry;
    }

    public List<Document> search(SearchRequest request) {
        Timer.Sample sample = Timer.start(meterRegistry);
        String outcome = "success";

        try {
            return vectorStore.similaritySearch(request);
        }
        catch (RuntimeException ex) {
            outcome = "error";
            throw ex;
        }
        finally {
            sample.stop(Timer.builder("rag.vector.search")
                .description("Time spent searching the vector store")
                .tag("outcome", outcome)
                .publishPercentileHistogram()
                .serviceLevelObjectives(
                    Duration.ofMillis(250),
                    Duration.ofMillis(500),
                    Duration.ofSeconds(1),
                    Duration.ofSeconds(2))
                .register(meterRegistry));
        }
    }
}
~~~

This example illustrates measuring an application boundary. In production code, you can create the Timer once during bean initialization and reuse it instead of re-registering on every call. If tags such as backend or operation are needed, use only bounded values. Never attach arbitrary query text, document IDs, request IDs, or tenant IDs to tags.

Measure embedding model call time separately. If `VectorStore` embeds queries internally, place instrumentation at the adapter or rely on appropriate Spring observations so you do not double-count a single call. If the application invokes `EmbeddingModel` directly and passes vectors onward, wrap that model call with a Timer.

### 2.2. Choosing Percentiles and Time Windows

Average latency easily hides a subset of very slow requests. p95 represents the threshold within which 95% of requests complete; p99 is valuable for high-traffic systems or strict requirements. Display p50, p95, and p99 on dashboards, but alert only on percentiles tied to clear actions.

A p95 alert typically requires:
- A window long enough to capture a representative sample, such as 5 minutes.
- A `for` duration to avoid firing on a brief spike.
- A minimum traffic condition so percentiles are not computed from just a few requests.
- Grouping by service or operation, never by individual request.

For low-traffic systems, use maximum duration or the percentage of requests exceeding a threshold over a longer window instead of relying solely on p95.

## 3. Monitoring Ingestion Errors and Pipeline Health

An ingestion pipeline typically includes:

~~~text
Source / upload / connector
          |
          v
Validate and parse
          |
          v
Normalize and chunk
          |
          v
EmbeddingModel
          |
          v
VectorStore.add / update / delete
          |
          v
Commit watermark and report success
~~~

A document can fail at any stage. Counting only HTTP errors misses background job failures or documents rejected before entering the pipeline.

### 3.1. Classifying Errors

Classify errors by stage and stable root cause:

| Stage | Example Errors | Initial Action |
|---|---|---|
| Validate | Unsupported format, missing required field, empty file | Check source contract and notify sender |
| Parse | Corrupt file, parser timeout, text extraction failure | Inspect file, parser, and size limits |
| Chunk | Content exceeds limit, unprocessable structure | Check preprocessing and chunker settings |
| Embedding | Timeout, rate limit, auth failure, wrong vector dimension | Check provider, retry policy, model spec |
| VectorStore | Connection lost, incompatible schema, write error | Check database, migrations, dimensions, and capacity |
| Commit/state | Vector written successfully but source state not updated | Check transactions, idempotency, and checkpoints |

Separate input data errors (permanent/rejected) from retryable infrastructure errors. A malformed file usually will not succeed after retries; a provider timeout often recovers. Mixing them into a single rate makes it hard for operators to know whether to fix data or restore services.

### 3.2. Counting Ingestion Outcomes

Create Counters for processed documents by outcome:

~~~java
@Component
public class IngestionMetrics {

    private final MeterRegistry registry;

    public IngestionMetrics(MeterRegistry registry) {
        this.registry = registry;
    }

    public void recordSuccess(String dataset) {
        Counter.builder("rag.ingest.documents")
            .tag("dataset", dataset)
            .tag("outcome", "success")
            .register(registry)
            .increment();
    }

    public void recordFailure(String dataset, String stage, String reason) {
        Counter.builder("rag.ingest.documents")
            .tag("dataset", dataset)
            .tag("outcome", "failure")
            .tag("stage", stage)
            .tag("reason", reason)
            .register(registry)
            .increment();
    }
}
~~~

Values for `dataset`, `stage`, and `reason` must come from a bounded, predefined vocabulary. Examples of reasons include `invalid_format`, `parse_timeout`, `provider_rate_limit`, and `vector_store_unavailable`. Never use exception messages as labels because they can contain private data and create unbounded cardinality.

In pipelines with retries, decide whether Counters track attempts or final document outcomes. You can maintain two separate metrics: processing attempts and final document success/failure counts. If a document retries three times and then succeeds, the final failure rate should reflect success; the retry metric still signals that the system is under pressure.

### 3.3. Tracking Backlogs and Job Age

Error rates do not detect a stalled queue that stops consuming without completing jobs to produce errors. Therefore, monitor:
- Number of queued jobs.
- Age of the oldest pending job.
- Number of jobs retrying or routed to a dead-letter queue.
- Intake rate versus processing rate.
- Elapsed time from source submission to completed vector write.

A steadily growing backlog can indicate under-resourced workers, embedding provider throttling, or a slow VectorStore. A large backlog that drains quickly may not require paging; job age exceeding SLA is usually a stronger signal.

## 4. Measuring Data Freshness

Freshness is the time elapsed from when source data is created or updated until that version becomes retrievable in the system. Define the timestamp being measured carefully. Job start time does not prove data is in the VectorStore; record the watermark only after all required steps finish.

Two workload patterns are common:

- **Scheduled batch:** for example, syncing documents hourly. Track the timestamp of the last successful run and compare against the expected schedule plus a grace period.
- **Streaming or continuous ingestion:** track event-time watermarks or partition lag. The metric should reflect the newest source data fully processed.

### 4.1. Recording Successful Update Timestamps

For batch jobs, maintain a gauge holding the timestamp of the latest completed ingestion per dataset:

~~~java
@Component
public class DatasetFreshness {

    private final AtomicLong lastSuccessEpochSeconds =
        new AtomicLong(0);

    public DatasetFreshness(MeterRegistry registry) {
        Gauge.builder(
                "rag.dataset.last_success_timestamp",
                lastSuccessEpochSeconds,
                AtomicLong::get)
            .description("Unix timestamp of the last completed dataset ingestion")
            .tag("dataset", "knowledge-base")
            .register(registry);
    }

    public void markCompleted(Instant completedAt) {
        lastSuccessEpochSeconds.set(completedAt.getEpochSecond());
    }
}
~~~

In production deployments, update state only after vector writes and checkpoints commit successfully. With multiple instances, an in-memory gauge on a single instance cannot represent the entire dataset; read the timestamp from durable state or emit the metric from a unified source. Never update the success timestamp merely because a job started.

For streaming, track processed watermarks per partition. Lag is computed from current time to each partition's watermark. If one partition stalls, the aggregate metric must reflect the slowest partition rather than only the most recent one.

### 4.2. Defining Schedules and Grace Periods

Suppose source data syncs every 30 minutes. An alert can trigger when the last successful update is older than 45 minutes, combining the 30-minute interval and a 15-minute grace period. If jobs can run long, factor in normal processing time as well.

Do not apply the same freshness threshold to every dataset. For example:
- Policy documents updated daily can tolerate data ages of several hours.
- Product catalogs may require updates within minutes.
- Streaming event data may require watermarks lagging no more than a short interval.
- Datasets without updates on holidays need calendar or maintenance window support.

A dataset with no new changes is not necessarily stale. Distinguish "source has no new data" from "pipeline failed to process new data." Monitor a source heartbeat or source watermark to verify whether upstream activity signals are arriving.

## 5. Prometheus Alert Examples

The examples below assume the application exports the described metrics:
- `rag_vector_search_duration_seconds_bucket` is the search latency histogram.
- `rag_ingest_documents_total` is a counter by dataset and outcome.
- `rag_dataset_last_success_timestamp_seconds` is a gauge holding the Unix timestamp of the last completed ingestion.
- `rag_ingest_partition_watermark_timestamp_seconds` is a gauge holding the processed watermark by dataset and partition.

Actual Prometheus metric names must match your active exporter. If Micrometer names are transformed or suffixed differently, inspect `/actuator/prometheus` before deploying rules.

### 5.1. Vector Search p95 Latency Alert

~~~yaml
groups:
  - name: rag-latency
    rules:
      - alert: RagVectorSearchP95High
        expr: |
          histogram_quantile(
            0.95,
            sum by (le, service) (
              rate(rag_vector_search_duration_seconds_bucket[5m])
            )
          ) > 1.5
          and
          sum by (service) (
            rate(rag_vector_search_duration_seconds_count[5m])
          ) > 0.5
        for: 10m
        labels:
          severity: warning
        annotations:
          summary: "Vector search p95 latency is high"
          description: "Service {{ $labels.service }} has p95 vector search latency above 1.5 seconds for 10 minutes."
          runbook: "Check vector store latency, database load, index health and query filters."
~~~

In this example, the alert fires only when p95 stays above 1.5 seconds continuously for 10 minutes with sufficient traffic. Tune thresholds to match your SLO. If the metric lacks a `service` label, remove it from the aggregation clauses.

Create a separate alert for embedding provider latency when called directly by the application. This separates slow providers from slow vector stores.

### 5.2. Ingestion Failure Rate Alert

~~~yaml
groups:
  - name: rag-ingestion
    rules:
      - alert: RagIngestionFailureRateHigh
        expr: |
          (
            sum by (dataset) (
              rate(rag_ingest_documents_total{outcome="failure"}[5m])
            )
            /
            clamp_min(
              sum by (dataset) (
                rate(rag_ingest_documents_total[5m])
              ),
              0.001
            )
          ) > 0.05
          and
          sum by (dataset) (
            rate(rag_ingest_documents_total[5m])
          ) > 0.01
        for: 10m
        labels:
          severity: warning
        annotations:
          summary: "Ingestion failure rate is high"
          description: "Dataset {{ $labels.dataset }} has an ingestion failure rate above 5%."
          runbook: "Inspect failure stage and reason, provider errors, parser logs and vector store health."
~~~

This rule uses a ratio to avoid firing on a single failure during very low traffic. For low-volume datasets, use absolute failure counts or per-batch alerts instead of rates. Ensure the Counter increments exactly once per final document outcome if the ratio is meant to represent document failure rate.

### 5.3. Stale Batch Dataset Alert

~~~yaml
groups:
  - name: rag-freshness
    rules:
      - alert: RagDatasetNotUpdated
        expr: |
          time() - rag_dataset_last_success_timestamp_seconds{dataset="knowledge-base"} > 5400
        for: 10m
        labels:
          severity: critical
        annotations:
          summary: "Knowledge base has not been updated"
          description: "The last completed ingestion for knowledge-base is older than 90 minutes."
          runbook: "Check scheduler, source availability, ingestion queue and the last successful checkpoint."
~~~

This rule assumes the dataset updates frequently enough that 90 minutes is abnormal. For daily schedules, raise the threshold and add an appropriate grace period. You can define separate rules per dataset with distinct SLAs.

### 5.4. Lagging Partition Watermark Alert

~~~yaml
groups:
  - name: rag-stream-freshness
    rules:
      - alert: RagIngestionWatermarkLagHigh
        expr: |
          time() -
          min by (dataset) (
            rag_ingest_partition_watermark_timestamp_seconds
          ) > 900
        for: 10m
        labels:
          severity: warning
        annotations:
          summary: "An ingestion partition is behind"
          description: "At least one partition in dataset {{ $labels.dataset }} has a watermark older than 15 minutes."
          runbook: "Identify the delayed partition, inspect consumer lag and retry/dead-letter queue."
~~~

`min by (dataset)` selects the oldest watermark among partitions emitting metrics, allowing a single stalled partition to trigger the alert. However, if a partition stops emitting metrics altogether, the aggregation will not automatically detect a missing series. Add a companion alert for expected partitions lacking telemetry, or monitor heartbeats/consumer membership.

### 5.5. Missing Telemetry Alert

A freshness alert will never fire if the timestamp metric stops being exported. Monitor metric presence or scrape status, for example:

~~~yaml
- alert: RagFreshnessMetricMissing
  expr: absent(rag_dataset_last_success_timestamp_seconds{dataset="knowledge-base"})
  for: 5m
  labels:
    severity: critical
  annotations:
    summary: "Freshness metric is missing"
    description: "No last-success timestamp is available for knowledge-base."
    runbook: "Check application scrape target, metric registration and dataset instrumentation."
~~~

This is a meta-observability alert. It distinguishes "stale data" from "missing measurement." Pair it with a target-down scrape alert to confirm Prometheus is scraping the application.

## 6. Defining Input Error and Backlog Alerts

Beyond overall failure rates, track recurring input data error types. For instance, a new parser release might suddenly fail to read PDFs. Overall failure rate shows something is wrong, while `stage` and `reason` labels pinpoint the failing area.

You can define a dedicated metric for validation rejections:

~~~java
Counter.builder("rag.ingest.rejected")
    .tag("dataset", dataset)
    .tag("reason", "unsupported_format")
    .register(meterRegistry)
    .increment();
~~~

Illustrative rule for input rejections:

~~~yaml
- alert: RagInputRejectionsDetected
  expr: |
    sum by (dataset, reason) (
      increase(rag_ingest_rejected_total[10m])
    ) >= 10
  for: 2m
  labels:
    severity: warning
  annotations:
    summary: "Many input documents were rejected"
    description: "Dataset {{ $labels.dataset }} rejected at least 10 documents for reason {{ $labels.reason }} in 10 minutes."
    runbook: "Review source format, schema changes and recent parser/validator deployments."
~~~

Absolute thresholds make sense when a burst of malformed files is abnormal. For datasets with varying traffic, use ratios or per-dataset thresholds. Individual validation errors may be expected when users upload unsupported files; alert only when rates or counts exceed normal baselines.

If the pipeline uses a queue, export gauges such as `rag_ingest_queue_depth` and `rag_ingest_oldest_message_age_seconds`. Example rule:

~~~yaml
- alert: RagIngestionBacklogOld
  expr: rag_ingest_oldest_message_age_seconds > 900
  for: 10m
  labels:
    severity: warning
  annotations:
    summary: "Ingestion queue contains old work"
    description: "The oldest pending ingestion message is older than 15 minutes."
    runbook: "Check worker capacity, provider rate limits and vector store availability."
~~~

A rising queue depth for a few minutes can be normal during bulk imports. Oldest job age reflects processing SLA breaches more directly. Combining both—rapidly growing backlog plus job age above threshold—yields a stronger signal than either metric alone.

## 7. Alert Severity Tiers and Avoiding Alert Fatigue

Not every issue warrants waking someone up. Tier severities appropriately:

| Severity | Examples | Routing Channel |
|---|---|---|
| Critical / page | Critical dataset un-updated past SLA; search largely broken | Immediate on-call page |
| Warning | Sustained p95 increase; elevated ingestion failure rate while pipeline still runs | Operations notification/ticket |
| Info | Single retry, policy-based file rejection, minor cache miss increase | Dashboard or log |

Use `for` to require sustained conditions before firing. Use `keep_firing_for` if supported and needed to prevent flapping when metrics briefly recover. Do not set `for` so long that alerts arrive after users have suffered prolonged impact.

Every alert should include:
- A concise name and description identifying the affected dataset/service.
- Current value, threshold, and breach duration.
- A runbook with first-step checks.
- An owner or receiving team.
- Severity and routing labels.

Use Alertmanager or an equivalent platform to group related alerts sharing a root cause, deduplicate notifications, and apply silences during maintenance windows. Never send one notification per failed document; group by dataset, stage, or reason. Still keep correlation IDs in per-document logs for investigation.

## 8. Investigation Dashboards

Dashboards should let on-call engineers answer three questions quickly: are users impacted, which pipeline stage is stuck, and which data is stale?

A dashboard for Spring AI embeddings/vector stores can include:

| Section | Recommended Panels |
|---|---|
| Query service | Request rate, error rate, p50/p95/p99 latency |
| Embedding provider | Request count, latency, timeouts, rate limits, token usage |
| Vector store | Search latency, operation errors, connection pool, database/index health |
| Ingestion | Document success/failure counts, rejected inputs by reason, stage duration |
| Queue | Queue depth, oldest message age, retry and dead-letter counts |
| Freshness | Last successful update, watermark lag by dataset/partition |
| SLO | Error budget burn, percentage of requests meeting latency objective |

Dashboards should share the same labels and definitions as alert rules. Panels can drill down from a dataset to logs/traces via trace ID or correlation ID. Avoid high-cardinality metric labels; detailed identifiers belong in logs or traces.

## 9. Testing Alerts Before Production Rollout

Untested alerts can have wrong metric names, wrong units, or never fire. Before enabling paging, verify:

1. Metrics appear on the scrape endpoint with the expected names, units, and labels.
2. Histograms have enough bucket resolution around latency alert thresholds.
3. Counters increment accurately across success, rejected, and failure outcomes.
4. Freshness timestamps update only after data commits to the vector store.
5. Stopping updates for a dataset or partition transitions the freshness rule from pending to firing on schedule.
6. Resuming updates automatically resolves the alert.
7. Missing metrics or down scrape targets are detected independently.
8. Alerts include owner, severity, and runbook, and route to the right channel.
9. Maintenance windows and silences do not mask incidents persisting beyond maintenance.
10. Labels contain no query text, document content, secrets, or high-cardinality IDs.

You can use Prometheus rule unit testing with `promtool test rules` to verify trigger conditions and firing durations with synthetic data. Put alert rules and their test files into CI so metric or expression changes never silently break alerts.

Freshness tests should simulate both scenarios: legitimate periods with no new source data, and new data present in the source that the pipeline fails to process. Distinguish them to prevent false positives.

## 10. Incident Runbooks for the Three Failure Modes

### Rising Latency

1. Inspect overall and per-stage p95/p99: embedding, vector search, post-filter.
2. Check request rate, error rate, and concurrent request count.
3. If embedding is slow, inspect provider latency, rate limits, retries, and networking.
4. If vector search is slow, inspect database load, connection pool, indexes, query filters, and topK size.
5. Check recent changes to models, chunking, indexes, or configuration.
6. After remediation, confirm p95 returns within target and the alert resolves.

### Rising Ingestion Errors

1. Group by stage and reason; separate data errors from infrastructure errors.
2. Inspect logs using job and document correlation IDs.
3. Check parser behavior, file formats, size limits, and source schemas.
4. Check embedding provider health, rate limits, and dimensions.
5. Check VectorStore, migrations, database connections, and transactions.
6. Confirm retries do not produce duplicate vectors or documents; process dead-letter queues safely.
7. Replay a sample set of documents and verify final ingestion status.

### Stale Data

1. Identify the dataset, expected update schedule, and corresponding freshness SLA.
2. Check source heartbeats, scheduler triggers, and the latest job execution.
3. Inspect queue depth, oldest message age, and per-partition watermarks.
4. Determine whether jobs are queued, retrying, dead-lettered, or wrote vectors without committing checkpoints.
5. Check source access permissions, parser errors, embedding provider health, and vector store status.
6. After recovery, verify new data is retrievable via a representative query.
7. Advance watermarks only after confirming changes have been persisted successfully.

Never manually advance a watermark just to silence an alert. Watermarks must reflect data actually processed and retrievable; falsifying them makes dashboards report healthy status while data remains stale.

## 11. Common Alert Design Mistakes

- **Monitoring only HTTP status:** background jobs and per-document ingestion failures may not show up in API error rates.
- **Monitoring only average latency:** tail latency can breach SLOs while averages stay low.
- **Skipping per-stage measurements:** difficult to isolate whether the embedding provider or vector store caused the slowdown.
- **Alerting on a single error:** creates noise during normal retries or policy-based input rejections.
- **Failing to separate retryable and permanent errors:** infinite retries swell backlogs and mask root causes.
- **Measuring job start time instead of completion:** freshness appears current even when vectors were never written.
- **Taking the newest watermark across all partitions:** one stalled partition gets hidden by healthy ones.
- **Omitting missing-metric alerts:** freshness rules cannot detect when instrumentation stops emitting metrics.
- **Using content or arbitrary IDs as labels:** leaks data and causes cardinality explosion.
- **Omitting runbooks and owners:** alerts fire with no clear next steps.
- **Using identical thresholds across all datasets:** differing update schedules and criticality cause false alarms or late detection.

## 12. Hands-On Exercise

Implement a minimal alerting suite for a staging environment:

1. Add Timers for embedding duration, vector search duration, and total pipeline duration; enable histograms on timers needed for p95.
2. Add Counters for succeeded, failed, and rejected ingested documents; use bounded `stage`/`reason` vocabularies.
3. Add backlog and oldest-job-age metrics if the pipeline uses a queue.
4. Record completed ingestion timestamps and per-partition watermarks if processing streams.
5. Write Prometheus rules for p95 latency, ingestion failure rate, freshness lag, and missing metrics.
6. Set thresholds based on SLOs, source update frequency, and grace periods.
7. Build a dashboard covering query service, provider, vector store, ingestion, and freshness.
8. Author runbooks for all three incident types and route alerts to the appropriate owners.
9. Use simulated data to trigger each alert; verify pending, firing, and resolved states.
10. Write a report documenting metrics, formulas, thresholds, `for` durations, severities, owners, and remediation actions.

### Completion Criteria

- Latency is measured at every critical step with appropriate percentiles.
- Input errors are distinguished from parser, provider, and vector store errors.
- Counters accurately reflect counting units and final outcomes.
- Freshness is anchored to when data is genuinely retrievable.
- Batch schedules and streaming watermarks have separate thresholds.
- Alerts cover stalled backlogs and lagging partitions.
- Alerts fire when critical metrics disappear.
- Alert rules are verified against sample data.
- Every alert specifies an owner, severity, runbook, and target channel.
- No sensitive data or high-cardinality labels appear in metrics.

Once complete, the operations team can detect slow queries, failing ingestion, and stale knowledge early, and immediately know which component to inspect to restore service. Review alerts periodically alongside traffic, SLOs, and source update schedules so they continue accurately reflecting system impact.
