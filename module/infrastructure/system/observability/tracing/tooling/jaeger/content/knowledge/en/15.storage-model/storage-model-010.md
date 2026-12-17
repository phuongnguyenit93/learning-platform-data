# Retention, TTL, and Data Lifecycle Management Responsibilities

Jaeger stores traces so operations teams can investigate completed requests, compare behavior across services, and pinpoint causes of errors or latency. Trace data holds concrete value after a request completes, yet keeping it indefinitely inflates storage capacity, index costs, backup durations, and the footprint of sensitive data requiring protection. Therefore, systems need explicit retention policies and TTL mechanisms suited to the backend.

Retention is the duration or rule determining how long data is kept. TTL (Time To Live) is the time-based expiration mechanism applied to data by a storage or processing component. The two concepts are related yet distinct: retention is a system-level lifecycle policy, whereas TTL is typically one implementation mechanism at a specific layer. The query time range in the Jaeger UI is not retention either; the time-range filter only bounds queries and never deletes old data.

This lesson belongs to module **OBSERVABILITY_TRACING_TOOLING_JAEGER**. It focuses on designing trace retention, understanding TTL behavior across storage types, sizing capacity, assigning responsibilities across applications, Collectors, Jaeger, and storage platforms, and verifying that data expires and is deleted as expected.

## 1. Distinguishing Retention, TTL, and Query Lookback

Three settings are frequently confused:

| Concept | Question It Answers | Effect |
|---|---|---|
| Retention policy | Which data is kept and for how long? | Defines the intended lifecycle of traces |
| TTL | When does a record or object expire? | Auto-expiration mechanism inside storage or caches |
| Query lookback/time range | Over what time window is the user searching? | Restricts query scope; does not delete data |

For example, an organization may specify that production traces are kept for 14 days. The storage backend applies a TTL or lifecycle policy to expire data after that period. An operator opens the Jaeger UI and searches the last 2 hours. These three values serve different purposes: the 14-day retention does not change just because the UI shows 2 hours, and a 30-day query lookback cannot recover traces already deleted by storage.

### 1.1. Retention Is Not Sampling

Sampling decides which traces are sent to the backend. Retention decides how long stored traces remain.

- Head sampling drops traces right at the SDK or agent before export.
- Tail sampling selects traces after the Collector receives spans and has fuller outcome context.
- Retention applies to data already written to storage or managed by a storage tier.

If a trace was dropped by sampling, increasing retention cannot make it appear. Conversely, shortening retention is not a way to reduce spans exported from applications; it only expires stored data sooner.

### 1.2. Retention Is Not a Capacity Limit

A backend can fill up before reaching the expiration day if ingest rates exceed forecasts. A 30-day retention does not guarantee the system holds enough disk for 30 days; you must estimate write rates, span sizes, index overhead, replication, and growth rates.

Trace limits in memory storage or queue limits in the Collector are not retention policies either. Those bounds trigger evictions or drops under overload even when data has not reached expiration age.

### 1.3. TTL Does Not Necessarily Free Physical Disk Immediately

When TTL expires, the backend may mark data as expired or omit it from query results. Physical space reclamation may happen afterward via compaction, segment merges, tombstone cleanup, or scheduled index deletion.

Therefore, distinguish among:

- Data logically expired.
- Data no longer returned by queries.
- Physical disk space reclaimed.
- Copies in backups or archives also expired.

Do not promise that a record vanishing from the UI means its bytes have been wiped from every storage device.

## 2. Trace Lifecycle in Jaeger v2

A trace passes through multiple layers before being stored and expired:

~~~mermaid
flowchart TD
    A["Application creates spans"] --> B["SDK sampler and exporter"]
    B --> C["OTLP receiver"]
    C --> D["Collector / Jaeger v2 pipeline"]
    D --> E["Storage exporter"]
    E --> F[("Trace storage")]
    F --> G["Jaeger Query / UI"]
    F --> H["Backup or archive (if configured)"]
    F --> I["Retention / TTL / lifecycle"]
    H --> J["Archive retention"]
    I --> K["Expiration and cleanup"]
    J --> L["Archive expires per separate policy"]
~~~

Key stages:

1. **Span creation:** application instruments operations and attaches Resource, attributes, events, and status.
2. **Sampling:** SDK or agent decides whether the trace is exported.
3. **Ingestion:** Collector or Jaeger OTLP receiver accepts the data.
4. **Pipeline processing:** processors may batch, enrich, filter, or apply other policies.
5. **Storage:** exporter writes traces to the configured backend.
6. **Querying:** Jaeger Query reads data to serve the UI or API.
7. **Backup/archive:** if configured by the organization, data is backed up or copied to another tier.
8. **Expiration:** TTL or lifecycle policies expire data.
9. **Cleanup:** backend reclaims physical resources via its own mechanism.

Jaeger v2 uses an OpenTelemetry Collector-based architecture and storage extensions. Storage, query, and pipeline configurations depend on the release and deployed backend. Do not assume all Jaeger v2 images share identical storage backends or TTL syntax. Read the configuration and documentation of the exact running version. [Jaeger v2 — Architecture](https://www.jaegertracing.io/docs/2.23/architecture/).

## 3. Designing a Trace Retention Policy

Retention should be set by usage purpose and cost rather than picking an arbitrary number for all data.

### 3.1. Classification by Environment

An illustrative starting policy for discussion:

| Environment | Illustrative Retention | Purpose |
|---|---:|---|
| Local development | 1 day | Inspect instrumentation and recent errors |
| CI/test | 1–3 days | Investigate failed tests and short-term regressions |
| Staging | 3–7 days | Pre/post-release verification |
| Production | 7–30 days | Incident investigation and short-term trends |
| Approved archive | Per dedicated policy | Retain selected datasets for special needs |

These numbers are examples only—not Jaeger defaults or legal advice. Pick realistic durations based on incident detection times, response windows, audit needs, storage budget, sampling, and data sensitivity.

### 3.2. Classification by Data Type

Not every observability dataset needs the same retention:

- **Trace spans:** used to investigate requests and dependencies.
- **Service/operation metadata:** may be stored separately or derived from traces; understand how the backend manages metadata.
- **Dependency data:** may be aggregated separately and carry a lifecycle distinct from raw spans.
- **Metrics:** typically have retention managed by Prometheus or a metrics backend.
- **Logs:** have retention managed by the log backend.
- **Collector queues/buffers:** hold data briefly for retries or processing.
- **Backups/archives:** carry independent retention schedules and do not automatically follow primary storage TTL.

If traces are retained for 14 days while backup snapshots are kept for 90 days, copies still exist in backups after expiring from primary storage. Overall policy must explicitly cover copies, archives, and deletion workflows.

### 3.3. Tying Retention to Operational Goals

Questions to answer before picking retention:

- How long after occurrence are incidents typically detected?
- How much time does the on-call team need to investigate?
- Are traces used for audits or strictly debugging?
- Does sampling reduce the odds of capturing traces for rare events?
- Can logs/metrics compensate once traces expire?
- Does the data contain sensitive details or personal identifiers?
- Does storage have enough capacity for the target retention during peak hours?

Retention that is too short can cause traces to expire before an incident is noticed. Retention that is too long inflates cost and expands the scope of sensitive data under governance. Balance both sides and revisit after gathering real usage data.

## 4. TTL Across Storage Backend Types

How TTL is enforced depends on the backend. Never apply one configuration template blindly across all storage types.

### 4.1. Elasticsearch and OpenSearch

With index-based backends, data is typically written into indexes following the deployment's naming and rollover strategy. Retention can be implemented via lifecycle policies or index management tools that delete indexes exceeding age thresholds.

Items to verify:

- Which indexes contain spans and metadata.
- Which indexes contain service/operation or dependency data if stored separately.
- Whether rollover policies trigger on age, size, or document count.
- Whether index age is measured from index creation or data write time.
- Whether lifecycle policies apply to all related indexes or only one pattern.
- Whether replicas, snapshots, and backups maintain separate retention schedules.

Deleting indexes by age is an index-level operation. A newly created index that also receives older data may not behave like per-span TTL. If strict per-record expiration by age is required, check how Jaeger writes data and what lifecycle mechanisms the backend supports.

Do not delete indexes with broad wildcards without verifying patterns, as you risk deleting other data or active indexes. Test policies on staging and verify queries after rollover/deletion.

### 4.2. Cassandra

Cassandra supports TTL on table writes. Upon TTL expiration, data expires logically and is purged via tombstones/compaction per storage settings.

Points to understand:

- TTL can be applied at write time or via table defaults depending on schema and client configuration.
- TTLs for span records and metadata tables may differ.
- Expired data does not immediately shrink disk usage.
- Tombstones and compaction affect read/write performance.
- Account for `gc_grace_seconds`, repairs, and Cassandra operational routines per backend docs.

Verify how the active Jaeger storage extension passes TTL and which tables receive it. Never alter TTL directly on live schemas or tables without checking migrations, write behavior, and Jaeger release compatibility.

### 4.3. Kafka and Intermediate Queues

Kafka can serve in telemetry architectures as a transport layer or buffer. Kafka topic retention governs how long messages stay in Kafka—not how long traces stay in Jaeger storage.

Example:

- Kafka keeps messages for 2 days so Collectors/backends can replay.
- Jaeger storage keeps traces for 14 days for operator queries.
- Backup storage keeps snapshots on its own schedule.

These three intervals are independent. If consumers fall behind Kafka retention, unconsumed messages can drop from topics before reaching Jaeger. Once Jaeger stores a trace, Kafka expiring the message does not delete the trace from Jaeger.

### 4.4. Memory and Local Storage

Memory storage serves demos or testing. Data can be lost on process restart and evicted when capacity limits are exceeded. Trace-count or memory limits are not equivalent to durable multi-day retention.

Local embedded storage, when used in a deployment, depends on filesystems, volumes, backups, and how the process manages data. In Kubernetes, data on container filesystems is lost on Pod recreation unless backed by a proper persistent volume.

Do not use memory storage as proof that production retention policies work. Test against the real backend and active volume/index/table lifecycles.

## 5. Calculating Required Capacity for Retention

Retention directly drives required storage capacity. A basic estimate starts from average ingest rate and stored data size:

\[
D_{\text{raw/day}} =
R_{\text{spans}} \times S_{\text{stored-span}} \times 86{,}400
\]

Where:

- \(R_{\text{spans}}\): spans stored per second.
- \(S_{\text{stored-span}}\): average size of a span after encoding or backend-specific estimation.
- 86,400: seconds per day.

Storage capacity over the retention period:

\[
D_{\text{retention}} =
D_{\text{raw/day}} \times T_{\text{days}} \times F_{\text{overhead}}
\]

\(F_{\text{overhead}}\) represents indexes, metadata, replication, compression, and backend overhead. Measure this value from real storage rather than applying one universal multiplier across all backends.

### 5.1. Estimation Example

Suppose the system stores an average of 5,000 spans/second, stored size is 1.5 KB/span, and retention is 14 days. Daily raw data:

\[
5{,}000 \times 1.5 \text{ KB} \times 86{,}400
\approx 648 \text{ GB/day}
\]

Over 14 days, raw data is approximately:

\[
648 \times 14 = 9{,}072 \text{ GB}
\]

This is not final disk capacity. Factor in compression, indexes, replicas, metadata, temporary compaction space, and headroom. The 1.5 KB/span figure is also an assumption; spans with many attributes/events can be significantly larger.

### 5.2. Use Real Metrics Instead of Estimates Alone

Measure:

- Hourly and daily span ingest rates.
- Average document/record size.
- Daily storage growth.
- Index sizes and replica overhead.
- Compaction/merge throughput.
- Backup size.
- Peak traffic and bursts.
- Sampled trace ratios and stored span percentages.

Retention sizing must use spans actually reaching storage, not application request counts. One request can spawn many spans; a trace can be sampled; spans can be dropped upstream of storage.

### 5.3. Headroom and Alert Thresholds

Do not operate storage near 100% capacity. Reserve headroom for bursts, index rollovers, compaction, repairs, snapshots, and growth. Set alerts at thresholds matching actual growth rates—such as early warnings when capacity or daily growth exceeds agreed budgets.

When storage nears full, do not abruptly slash retention in production without assessing ongoing incident investigations. Execute changes through a controlled process, log timestamps, and confirm the backend applies the new policy.

## 6. TTL in the Collector vs. Jaeger Retention

The Collector can hold data in queues, batch buffers, or processor state. These durations are short and serve transmission/aggregation—not long-term trace retention.

Examples:

| Component | TTL/Timeout Encountered | Purpose |
|---|---|---|
| Batch processor | Batch timeout | Wait for more spans to export in batches |
| Sending queue | Retry window or queue limit | Wait for backend recovery |
| Tail sampling | Decision wait | Wait for enough spans before deciding keep/drop |
| Servicegraph connector | TTL for pending span pairs | Pair client/server spans arriving close together |
| Jaeger storage | Trace data retention/TTL | Retain traces for multi-day querying |
| Kafka topic | Message retention | Keep messages in intermediate buffer |

These durations do not substitute for one another. For instance, the servicegraph connector keeping span pairs for a few seconds does not mean Jaeger keeps traces for only a few seconds. A 15-second tail-sampling `decision_wait` is not a 15-second retention.

When reading configs, always identify which component owns each TTL field and which object expires. A field named `ttl` inside a connector does not apply to the storage backend.

## 7. Sampling, Filtering, and Retention Act Sequentially

A trace can be dropped at several stages:

1. SDK head sampler declines to export the trace.
2. Collector filter or tail sampler drops the trace.
3. Exporter fails to send because queues fill or retries expire.
4. Jaeger pipeline accepts the trace, yet the storage write fails.
5. Storage writes successfully, and later retention/TTL expires the data.
6. Query lookback misses the trace timestamp or UI filters exclude it.

Each scenario demands different diagnostics. If a trace is absent due to sampling, changing TTL fixes nothing. If a trace was stored and later deleted by retention, raising sampling will not bring old data back.

When investigating "missing traces", trace metrics/logs stage by stage to determine whether the trace was never stored, dropped mid-pipeline, unqueryable, or expired.

## 8. Data Lifecycle Management Responsibilities

Retention is not merely a storage config task. Clear ownership is needed so policies are enforced and verifiable.

| Role | Primary Responsibilities |
|---|---|
| Application team | Instrument only needed data; set service identities; avoid collecting secrets/PII; understand sampling |
| Observability/platform team | Design pipelines, storage, default retentions, capacity, and alerts |
| Storage/database team | Operate TTL/lifecycles, indexes, compaction, replication, backups, and restores |
| Security/privacy | Define data classification, access controls, deletion rules, and compliant retention durations |
| SRE/on-call | Monitor ingest/storage, investigate errors, verify needed data stays within retention |
| Service owner | Confirm tracing needs, costs, and retention periods fitting the service |

One team can hold multiple roles, yet final accountability for each decision must be explicit. For example, the platform team may configure index lifecycles, while service owners supply traffic forecasts and use cases, and security/privacy confirms which data may be retained.

### 8.1. Policy Ownership

Every policy should define:

- Policy name and applicable scope.
- Data type or backend.
- Retention duration.
- Enforcement mechanism (TTL, index lifecycle, topic retention, backup expiry).
- Responsible owner.
- How policy enforcement is verified.
- Exceptions and approval workflow.
- Next review date.

Never leave retention values buried inside Helm values or database schemas without documented ownership. Across upgrades, operators need to know which exact field governs lifecycle.

### 8.2. Retention Change Workflow

When modifying retention:

1. Document current retention and active policies/backends.
2. Identify affected data scope.
3. Estimate capacity impact and time for the new policy to take effect.
4. Check backup/archive impacts and data deletion requirements.
5. Test on staging or sample indexes/tables.
6. Review with storage, platform, and security/privacy owners as required.
7. Roll out changes in a controlled manner.
8. Inspect old data, new data, and storage metrics.
9. Update documentation, dashboards, and review schedules.

Reducing retention can expire data sooner and make it unqueryable after cleanup. Increasing retention requires verifying storage capacity and aligning backup policies.

## 9. Backups, Archives, and Data Deletion

### 9.1. Backups Are Not Primary Retention

Backups protect recoverability; retention dictates how long active data remains queryable. Both policies must be designed together.

For example, primary storage keeps 14 days while snapshots are kept 60 days. After a trace expires from primary, a copy can still live inside snapshots. When data deletion is required, specify how backups are handled under organizational policies and platform capabilities.

### 9.2. Archives Require Separate Access Paths and Expiration

If certain traces must be kept longer, do not blindly extend retention for all traffic. Build a controlled archive workflow moving only an approved subset of data to another storage tier.

An archive must specify:

- Selection criteria for traces.
- Format and readability.
- Encryption and access permissions.
- Retention period.
- Restoration or retrieval process.
- Expiration deletion mechanism.

Jaeger UI does not automatically query arbitrary archives. If data leaves the Jaeger backend, provide a dedicated workflow or tool to read it back.

### 9.3. On-Demand Deletion and Sensitive Data

Traces can contain sensitive information if instrumentation logs improper fields. First, keep sensitive data out of pipelines using allowlists, redaction, or filters. Shorter retention reduces exposure windows, but does not replace collection controls.

If a dataset must be deleted, identify all relevant backends, indexes/tables, replicas, backups, and archives. Deleting from the Jaeger UI or dismissing a query result does not purge data from storage. Deletion by ID depends on the backend and supported APIs; consult release-specific docs and execute through approved procedures.

## 10. Deploying and Operating on Kubernetes

In Kubernetes, Jaeger and storage backends can run as Deployments, StatefulSets, or external managed services. Configure retention at the right layer:

- Jaeger v2 ingests and writes traces per storage extension.
- Collectors handle retries, queues, and sampling before sending.
- Storage backends enforce TTL or lifecycles.
- Backup controllers or storage platforms manage snapshots.
- Prometheus/Grafana track capacity and expiration health.

### 10.1. Persistent Storage

If the backend stores data on volumes, verify:

- PersistentVolumeClaims have appropriate storage classes and capacities.
- Volumes survive Pod rescheduling.
- Snapshots are backend-consistent.
- Volume expansion workflows are supported.
- Compaction or index merges have temporary workspace.
- Pod termination does not interrupt cleanup or backups.

Never keep data requiring durability on ephemeral container filesystems. For external clusters, verify networking, TLS, authentication, and the service's backup policy.

### 10.2. Monitoring Storage Metrics

Build dashboards for:

- Total capacity and utilization ratio.
- Daily storage growth rate.
- Ingest spans/second and write failures.
- Index counts/sizes or equivalent table metrics.
- TTL expirations or lifecycle deletions if exposed by the backend.
- Compaction/merge backlogs.
- Snapshot/backup successes and restore tests.
- Query latency and query errors.

Set alerts ahead of critical capacity thresholds. Combine capacity alerts with growth rates to project time remaining before disk exhaustion.

### 10.3. Changing Storage Retention During Rollouts

Do not roll out TTL changes across production without knowing whether the backend applies new policies retroactively or only to new writes. Some engines stamp TTL on write; others act per index or table; behavior on existing data varies.

In staging, write traces before and after changing policy, wait past the expiration mark, and inspect queries and the backend. For asynchronous deletion mechanisms, watch both logical visibility and physical disk usage.

## 11. Hands-On: Verifying Retention End-to-End

The goal is proving new traces are stored, queryable within the retention window, and expired per policy.

### Step 1: Record the Policy

Document:

- Active backend.
- TTL/lifecycle mechanism.
- Target retention duration.
- Affected indexes/tables/topics or patterns.
- Jaeger query lookback.
- Backup/archive policies.

### Step 2: Generate Identifiable Test Traces

Send test requests with an easily identifiable `service.name` and non-sensitive attributes. Record the TraceId and creation timestamp. Never use real user data.

### Step 3: Confirm Storage

Open the Jaeger UI and find the TraceId. Confirm spans, Resource, and timestamps. Check storage metrics/logs to confirm data was written.

### Step 4: Verify Before Expiration

Within the retention window, search traces using an appropriate time range. Distinguish query filter issues from data missing in storage.

### Step 5: Verify Expiration

In a test environment, use a short retention so you do not have to wait days. Once past expiration and backend cleanup finishes, querying the test trace returns no results. If the backend exposes TTL cleanup metrics/logs, verify them.

### Step 6: Verify Backups/Archives

If backups exist, verify copies follow their own policies. If full purge is required, verify how backups and archives expire or are deleted per organizational procedures.

### Step 7: Verify Recoverability

Test restoring a backup into an isolated environment and confirm data recovers cleanly. Restore testing also proves backups are actually readable rather than merely created without error.

Never use a live production trace supporting an active incident to test short TTLs or index deletion. Conduct tests with synthetic data and an isolated backend.

## 12. Troubleshooting Retention and TTL Failures

| Symptom | Possible Cause | Investigation Path |
|---|---|---|
| Old traces remain findable | TTL unapplied, lifecycle job did not run, or query reads unpurged index | Check backend policy and cleanup schedule |
| Traces vanish early | Wrong TTL units, timezone/age math mismatch, or index deleted early | Check configs, write timestamps, and audit logs |
| UI finds no traces yet storage still has data | Query lookback/filters or query service reading wrong backend | Widen time range, check query config and storage |
| Storage fills before retention ends | High ingest, large spans, index/replica overhead, or stalled policy | Measure growth, check index lifecycle and capacity |
| Disk usage does not drop after TTL | Cleanup/compaction has not run or async reclamation | Check tombstones, merges, segments, and disk metrics |
| Traces remain in backups after primary expires | Independent backup retention | Inspect snapshot lifecycle and deletion workflow |
| Collector reports drops and Jaeger lacks traces | Full queue, expired retries, or exporter errors | Check Collector queue/retries and Jaeger receiver |
| Only old traces from one index vanish | Inconsistent pattern or rollover policy | Check index templates and policy attachment |
| Cassandra data expires yet disk stays large | Tombstones/compaction have not reclaimed physical space | Check compaction and Cassandra operations |
| Traces lost after Pod restart | Memory or ephemeral storage | Confirm durable backend and persistent volumes |

### 12.1. Distinguishing Query Failure from Expiration

When traces are missing, try:

1. Confirm TraceId and request timestamp.
2. Select a time range covering creation time.
3. Remove service/operation filters to avoid over-filtering.
4. Confirm the query service points to the right storage backend.
5. Check whether the backend still holds the corresponding record/index.
6. Check TTL/lifecycle policies and cleanup execution times.

If the backend retains data while Jaeger cannot query it, the problem lies in query configuration, mappings, index patterns, or backend errors. If the backend holds no data and audits/metrics confirm expiration policy execution, retention handled the trace.

### 12.2. Measuring Actual Cleanup Timing

TTL can invalidate a record at expiration while physical cleanup runs later. Measure:

- When the record reaches TTL age.
- When queries stop returning the record.
- When backend cleanup completes.
- When physical disk space drops.

These milestones verify whether policies work logically and meet capacity goals. Do not rely on instantaneous disk usage as the sole metric to verify TTL.

## 13. Data Lifecycle Management Principles

- Define retention around investigation needs, cost, and data classification.
- Document policies explicitly for traces, metrics, logs, queues, backups, and archives.
- Distinguish storage TTL from query lookback, sampling, and processor timeouts.
- Use expiration mechanisms matching the deployed backend and Jaeger release.
- Estimate capacity from real span ingest and track storage growth.
- Reserve headroom for bursts, replicas, compaction, snapshots, and growth.
- Never assume TTL expiration equates to immediate physical byte erasure.
- Never use memory storage or ephemeral volumes for data requiring durability.
- Ensure backups/archives have explicit separate retentions and access controls.
- Assign owners for policy definition, implementation, verification, and exceptions.
- Test policies in staging before changing production.
- Use synthetic test traces to verify writing, querying, and expiration.
- Monitor write failures, cleanup jobs, capacity, and query health.
- Record versions, configs, and next retention policy review dates.

## 14. Completion Checklist

- [ ] Distinguished retention policy, TTL, query lookback, and sampling.
- [ ] Understood logical TTL expiration vs. physical disk reclamation.
- [ ] Identified the exact Jaeger v2 storage backend in use.
- [ ] Identified retention mechanisms per index/table or storage object.
- [ ] Distinguished Kafka retention, Collector queue TTL, and Jaeger storage retention.
- [ ] Documented retention policies by environment and data type.
- [ ] Sized capacity from span ingest and retention.
- [ ] Factored in indexes, replicas, backups, compaction, and headroom.
- [ ] Assigned owners for policy, storage, backups, and privacy.
- [ ] Defined separate lifecycles and deadlines for backups/archives.
- [ ] Tested short retention on synthetic data in staging.
- [ ] Verified traces are written, queried, and expired properly.
- [ ] Inspected cleanup/compaction and physical capacity.
- [ ] Set alerts for storage growth, write failures, and cleanup failures.
- [ ] Prepared retention change and rollback procedures.
- [ ] Avoided confusing expired traces with sampled or failed-export traces.

## References

- [Jaeger v2 — Architecture](https://www.jaegertracing.io/docs/2.23/architecture/)
- [Jaeger v2 — Storage Configuration](https://www.jaegertracing.io/docs/2.23/deployment/configuration/)
- [OpenTelemetry Collector — Resiliency](https://opentelemetry.io/docs/collector/resiliency/)
- [Elasticsearch — Index lifecycle management](https://www.elastic.co/guide/en/elasticsearch/reference/current/index-lifecycle-management.html)
- [OpenSearch — Index State Management](https://opensearch.org/docs/latest/im-plugin/ism/index/)
- [Apache Cassandra — Expiring data with TTL](https://cassandra.apache.org/doc/latest/cassandra/developing/cql/dml.html#ttl)
- [Apache Kafka — Topic configuration](https://kafka.apache.org/documentation/#topicconfigs)
- [Prometheus — Storage](https://prometheus.io/docs/prometheus/latest/storage/)
