# Running Equivalence Tests, Detecting Missing Data, and Preparing Rollback

Migrating from Jaeger v1 to Jaeger v2 must not be judged merely by whether new processes start or the Query UI loads. A migration is trustworthy only when the new system ingests traces, persists data, serves queries, and represents span relationships according to agreed operational criteria. Simultaneously, operations teams must be able to detect missing data at every stage and revert to the legacy processing path if canary or production cutover fails criteria.

Jaeger v2 changes packaging and pipeline configuration around the OpenTelemetry Collector architecture. Equivalence testing should therefore compare observable behavior across ingest, processing, storage, and query boundaries rather than demanding identical internal configs or byte-for-byte identical responses. The goal is preserving properties users and downstream systems depend on: traces arrive, critical spans remain intact, queries return accurate results, latency stays within budget, and data loss is observable.

## 1. Defining Equivalence Criteria Before Testing

Before standing up Jaeger v2 in parallel, specify what must remain unchanged and what is permitted to change. Without explicit criteria, teams easily declare success after opening a few traces in the UI.

Criteria categories should include:

| Group | What to Verify | Evidence |
|---|---|---|
| Ingest | Traces accepted at target rate and acceptable error rate | Receiver counters, exporter results, trace fixtures |
| Data fidelity | Trace ID, span ID, parent/child relations, timestamps, and metadata preserved | Golden trace comparisons |
| Processing | Sampling, filtering, enrichment, and batching behave as expected | Pipeline metrics and test cases |
| Storage | Data persists, honors retention, and reads back cleanly | Backend health, get-by-ID, search |
| Query | Search, trace detail, and service/operation metadata work | API/UI tests |
| Performance | Throughput, latency, queues, and resources within budget | Load tests and dashboards |
| Reliability | Restarts, backend slowdowns, and retries cause no unexpected data loss | Controlled failure injection |
| Operations | Alerts, runbooks, access controls, and rollback are ready | Checklists and drills |

Set quantitative thresholds before testing, such as fixture retrieval success rate, allowable span-count variance, p95 query latency, exporter failure rate, and time to detect data loss. Exact thresholds must match your organization's SLOs, current traffic, and storage requirements; never apply one generic threshold to all environments.

## 2. Establishing a Baseline from Jaeger v1

The baseline serves as reference data for comparing against Jaeger v2. Collect baseline metrics over a representative window covering normal hours, peak hours, and known error scenarios.

Record:

- Active Jaeger v1 versions and Agent/Collector/Query configs.
- Active ingest protocols and traffic share per protocol.
- Spans received, exported successfully, retried, dropped, and errored per stage where metrics exist.
- Throughput in spans/s and bytes/s.
- Export latency, query latency, and storage write latency.
- Queue sizes, consumer lag, and CPU/memory utilization.
- Sampling rules and retained trace percentages.
- Retention, index patterns, templates, and storage capacity.
- Common queries: service, operation, time range, tags, and trace ID.
- Business-critical trace types or traces used in incident investigations.

Do not collect averages alone. Percentiles (p50/p95/p99), traffic bursts, and backend slowdowns often expose limits hidden by averages.

## 3. Building a Repeatable Golden Traces Suite

Golden traces are sample traces with known structure and expected outcomes. They validate data fidelity after every configuration or version change.

A sample suite should include:

- Single-service trace with one server span.
- Multi-service trace with clear parent-child chains.
- Trace containing both client and server spans for the same call.
- Trace with error status and exception event.
- Trace carrying Resource, Instrumentation Scope, and Span attributes.
- Trace containing links or messaging spans.
- Long-duration trace with nested spans.
- Trace spanning multiple services/resources.
- Traces near sampling or filtering boundaries.
- Traces with varied timestamps to test time-range queries.

For each fixture, store trace ID, span ID set, parent span IDs, operation names, span kinds, start/end times, statuses, and key attributes. Keep fixtures in formats supported by test tooling and strip any personal data or secrets from the corpus.

If sending identical trace IDs to both systems, keep storage backends separate. Avoid writing both v1 and v2 to the same storage index without explicit anti-overwrite and deduplication design.

## 4. Comparing Data Semantically Rather Than by Raw Counts

Identical total span counts do not prove two systems are equivalent. One system may ingest every span yet lose parent relationships, statuses, or resource attributes.

For each golden trace, compare:

| Field | How to Verify |
|---|---|
| `trace_id` | Same trace identifier in the test system |
| `span_id` | Span ID set matches fixture |
| `parent_span_id` | Parent/child tree reconstructs cleanly |
| `name` and `kind` | Operation and span kind match |
| `start/end time` | Timestamps and durations fall within acceptable tolerance |
| `status` | Errors/success represented accurately |
| `attributes` | Critical keys/values preserved |
| `events` | Exceptions and investigative events present |
| `links` | Asynchronous relationships preserved |
| `Resource/Scope` | Service identity and instrumentation context preserved |

Normalize fields that differ in representation across APIs before comparing. For instance, Jaeger v1 and v2 may structure some metadata differently; compare meaning, not character-for-character JSON serialization.

Clearly specify which fields must match strictly and which may legitimately transform—such as standardized resource attributes or operation names emitted by newer instrumentation. Every exception must be documented and approved by the data owner.

## 5. Testing Ingest via Workload Replay

Workload replay injects a controlled telemetry stream into the new pipeline to measure behavior under repeatable conditions. Use fixtures, sanitized traffic captures, or workload generators approximating production distributions.

During replay:

1. Use an isolated environment and isolated storage.
2. Record send rates in spans/s and bytes/s.
3. Send baseline, burst, and error workloads sequentially.
4. Monitor receiver accepted/refused, processor errors, and exporter failures.
5. Wait for the defined pipeline flush window.
6. Query fixture trace IDs and compare span-level fields.
7. Repeat while ramping load up to target capacity.

Replaying identical trace IDs multiple times may overwrite records or create duplicates depending on storage adapters and document IDs. Use fixture namespaces or fresh trace IDs per run when measuring throughput without skewing results.

Never replay unredacted production data containing sensitive fields if not cleared under data policies. Never run overload tests in production simply to locate breaking points by filling storage.

## 6. Comparing Ingest and Pipeline Processing

Jaeger v1 and Jaeger v2 may organize receivers, processors, and exporters differently. Build a functional mapping table rather than attempting a literal copy of old configs.

Check these questions:

- Are all client-used protocols supported on the new ingest path?
- Do receivers share matching semantics for batches, metadata, and errors?
- Do processors alter ordering or attribute handling?
- Where are sampling and filtering placed?
- Do batch timeouts and sizes shift end-to-end visibility latency?
- Do exporter retries and queue overflows behave acceptably?
- Are partial failures surfaced in metrics/logs?

In Jaeger v2, available components depend on the distribution and Collector build. Do not assume every Collector receiver/exporter is bundled in the binary. Confirm components and schemas for your exact version before treating a pipeline as equivalent.

## 7. Testing Sampling and Filtering

Sampling is a common reason trace counts differ between versions. Comparing raw span counts without accounting for sampling policies leads to false conclusions.

Build dedicated test cases:

- Traces guaranteed to be retained by rules.
- Traces expected to be dropped.
- Error traces prioritized for retention if designed by policy.
- Slow traces exceeding tail sampling thresholds if applicable.
- Multi-service traces checking decision consistency.
- Incomplete traces or traces missing root spans.

Record sampling decisions in the SDK/Collector and where processors apply sampling. Head sampling at the SDK drops traces before Jaeger sees them; tail sampling in the Collector can wait for complete data before deciding. Shifting where sampling executes between v1 and v2 can change retained trace counts even under identical workloads.

Do not diagnose lower trace rates as data loss if sampling policies changed intentionally. Conversely, never use sampling to explain away missing golden traces that are supposed to be forcibly retained.

## 8. Observing Missing Data Across Every Boundary

To detect trace loss, measure telemetry at multiple checkpoints rather than looking solely at the Query UI.

A reference model:

~~~text
Application / SDK
      |
      | spans created / sampled
      v
OTLP receiver
      |
      | accepted / refused
      v
Processors
      |
      | filtered / transformed
      v
Exporter queue
      |
      | enqueued / retry / dropped
      v
Storage backend
      |
      | write success / rejection
      v
Query service
      |
      | get-by-ID / search result
      v
Operator verification
~~~

Each boundary can alter counts:

- SDK sampling may skip exporting traces.
- Broken context propagation can fragment traces.
- Receivers can reject malformed requests or batches.
- Processors can filter or drop spans.
- Queues can fill up or lose buffered data on restart if memory-only.
- Exporters can exhaust retries or hit partial writes.
- Storage can reject documents or delay search indexing.
- Queries can filter wrong time ranges, tenants, or index patterns.
- Retention can purge older data.

To isolate issues, record counts entering and leaving each stage wherever components expose metrics. If you only have receiver accepted and Query result counts, you cannot tell which hop dropped data; add instrumentation or identifiable trace fixtures.

## 9. Distinguishing Data Loss from Unqueryable Data

A trace missing from the UI is not necessarily lost. It may be persisted yet unsearchable, excluded by query filters, or outside retention/index scope.

Distinguish these states:

| State | Indicator | Next Check |
|---|---|---|
| Not exported | SDK/Collector never sent the trace | Sampling, SDK exporter, and network |
| Receiver refused | Refused/error counters rising | Protocol, payload, auth, rate limits |
| Queued | Queue occupancy/lag rising | Worker throughput and backend health |
| Export failed | Retries/errors/drops rising | Storage responses, TLS, mappings, and permissions |
| Written but not searchable | Get-by-ID or backend doc exists, search misses it | Refresh/indexing lag and aliases |
| Excluded by query filter | Trace exists but search conditions miss it | Timezone, service, tags, and tenant |
| Expired retention | Old data purged from indices/archives | Lifecycle and archive retrieval |
| Truly lost | Absent downstream after flush window, unrecoverable | Cross-check counters, logs, and fixtures |

Treat get-by-trace-ID and search-by-service/time as separate checks. If get-by-ID succeeds while search returns nothing, investigate metadata indices, mappings, and query filters instead of assuming the trace was lost.

## 10. Designing Canary or Shadow Traffic

Canary routes a portion of live traffic through Jaeger v2 before full cutover. Shadow traffic mirrors telemetry copies to the new system to observe behavior without altering primary query paths.

A typical strategy:

1. Start with golden fixtures in a test environment.
2. Move a low-risk service group to v2.
3. Alternatively, mirror a controlled telemetry percentage to v2.
4. Keep v1 as the primary serving system during comparison.
5. Compare ingest rates, exporter errors, span completeness, and query latency.
6. Increase canary share across approved milestones.
7. Cut over only after observing peak hours and failure scenarios.

Shadow copying can double telemetry volume, raising network and storage costs. If sending identical traces to both backends, use two independent storage backends with zero cross-writes. Where PII or sensitive data exists, mirrored data must still obey access and retention policies.

Canarying by service or namespace is typically easier to validate than random percentage splits when verifying business flows. Pick traffic splitting matching your routing capabilities.

## 11. Comparing Query APIs and Investigation Experience

After confirming ingestion, test real operator read workflows:

- Fetch trace by ID.
- Search by service and operation.
- Search by time range.
- Filter by duration, status, and indexed attributes.
- List services and operations.
- Dependency graphs if used by the deployment.
- Open trace details and render timelines.
- Inspect events, links, resources, and instrumentation scopes.

Jaeger v1 and v2 may differ in APIs, response models, or UI behavior. Test integrated clients, dashboard links, and automations calling legacy APIs. Never assume endpoints or protobuf contracts stay identical solely because both systems bear the Jaeger name.

Evaluate results against investigative goals: can operators locate the same trace, see key spans, and pinpoint slow services? If UI changes are intentional and valid, document differences rather than forcing identical layouts.

## 12. Measuring Performance Under Equivalent Conditions

Performance comparisons require comparable workloads, durations, and resources. Document CPU/memory allocations, replica counts, backend capacity, index settings, networking, and sampling.

Metrics to monitor:

- Ingest spans/s and bytes/s.
- Receiver refused requests and processing errors.
- Export success/failure, retries, and queue occupancy.
- Storage write latency and rejections.
- Query p50/p95/p99 by request type.
- CPU, memory, GC/runtime, and restart counts.
- Backend heap, disk, shard health, and rejected searches.
- Consumer lag if Kafka buffering is used.

Never compare v1 on a large cluster against v2 on tiny resources and blame version differences. Record infrastructure gaps and normalize results per resource/traffic unit when appropriate.

## 13. Defining Canary Stop Conditions

Before scaling traffic up, define unambiguous stop thresholds. Examples:

- Mandatory fixture trace missing spans.
- Exporter drops or permanent failures exceeding threshold.
- Monotonically growing queues failing to catch up.
- p95 query latency breaching budget over a defined window.
- Storage backend rejections or unhealthy shards.
- Ingest error rate elevated above baseline.
- Signs of cross-tenant access or exposed sensitive data.
- Alerts/metrics unable to detect data loss.

Thresholds should include evaluation windows and noise filters to avoid rolling back on trivial spikes. However, severe data integrity or security bugs should trigger an immediate halt without waiting out statistical windows.

Document who holds authority to halt canaries, who approves rollback, and communication channels during the change window. Never leave rollback decisions dependent on someone lacking operational access.

## 14. Preparing Rollback Before Cutover

Rollback is only viable if the legacy system remains ready to serve. Before formal cutover:

- Retain working Jaeger v1 configs and pinned images/versions.
- Retain source storage or restorable snapshots.
- Retain legacy credentials, certificates, and network paths.
- Confirm clients/SDKs can repoint back to legacy endpoints.
- Record DNS, routing, config revisions, and cutover timestamps.
- Keep v1 dashboards and alerts active during the rollback window.
- Save copies of v2 configs before and after changes.
- Decide how to handle traces written exclusively to v2 after cutover.

Never delete the v1 backend or historical indices right after v2 takes traffic. Maintain them throughout the approved rollback window while managing retention and cost.

## 15. Limitations of Dual-Write and Data Rollback

Writing concurrently to v1 and v2 aids comparison but does not guarantee consistency. The two pipelines may differ in sampling, retries, queues, and storage mappings. One side succeeding while the other fails is a normal partial-success case requiring monitoring.

If v2 ingests new traces and you later revert to v1, traces created during the v2 window will be absent from v1 storage. Switching endpoints back does not backfill those traces. Decide upfront:

- Accept the data gap and document the impacted window.
- Export/replay missing traces into the legacy system using tested tooling.
- Maintain read-only access to v2 throughout the transition window.
- Or run a parallel storage strategy with designed reconciliation.

Replaying may create duplicates or alter timestamps/metadata depending on tooling. Execute replay only with clear record identification and idempotency semantics.

## 16. Rollback Runbook

A concise runbook should list concrete steps in order:

1. Trigger rollback per threshold breach or incident commander decision.
2. Halt traffic ramp-up to Jaeger v2.
3. Switch ingest endpoints/routing back to v1 using prepared configs.
4. Confirm v1 receivers accept traces again and exporter/storage paths work.
5. Verify v1 Query using golden trace IDs and live new traces.
6. Keep v2 running as needed to investigate or read data written during the canary.
7. Record rollback start/end timestamps and any potential data-gap window.
8. Reconcile queues, retries, offsets, and exporter failures on both sides.
9. Do not purge v2 data until reconciliation and retention decisions are approved.
10. Document root cause, evidence, and remediation gates before the next attempt.

Routing revert order varies across clients, gateways, DNS, and deployments. Rehearse the runbook in staging before production to measure propagation delays and verify required administrative permissions.

## 17. Common Errors When Comparing v1 and v2

| Symptom | Possible Cause | Remediation |
|---|---|---|
| v2 receives fewer spans than v1 | Different sampling/filtering or receiver mapping | Compare policies and per-stage counters |
| Trace has all spans but broken tree | Parent context or span ID mutated/lost | Compare `parent_span_id` and propagation |
| v2 writes cleanly yet UI shows nothing | Wrong query index pattern, refresh, or filters | Use get-by-ID; check aliases and query config |
| Trace ID exists but lacks events/attributes | Different serialization, processors, or mappings | Diff golden traces field by field |
| Divergent trace counts during dual-write | Retries, sampling, or duplicate semantics | Compare fixture IDs and delivery behavior |
| v2 queue climbs continuously | Backend throughput lower than ingest | Check workers, storage capacity, and retries |
| v2 Query slower | Different indices/shards/resources or query behavior | Use identical workloads and analyze backend metrics |
| Dropped traces go unnoticed | Missing pipeline boundary metrics | Add counters/logs and golden fixtures |
| Post-rollback missing recent traces | Traces written only to v2 post-cutover | Reconcile/replay or keep v2 read-only |
| Dashboard alerts misfire post-migration | Metric names/labels/semantics changed | Update queries and verify alerts with fixtures |

## 18. Migration Acceptance Checklist

Before closing the migration, confirm:

- [ ] Golden trace corpus ran cleanly on both v1 and v2.
- [ ] Mandatory span fields compared and passed criteria.
- [ ] Ingest, processor, exporter, and storage errors are observable.
- [ ] Sampling/filtering behaviors verified.
- [ ] Search and get-by-ID work on historical traces.
- [ ] Service/operation metadata and query filters work.
- [ ] Performance meets budget under representative and burst loads.
- [ ] Canary ran for the approved observation window.
- [ ] Stop thresholds and rollback authority defined.
- [ ] v1 configs, storage, and credentials remain recoverable.
- [ ] Plan ready to retain or reconcile post-cutover data.
- [ ] Dashboards, alerts, runbooks, and access controls updated.
- [ ] Business and operational owners signed off on results.

## 19. Best Practices

- Define equivalence criteria before deploying v2.
- Capture a v1 baseline including throughput, latency, errors, queues, and query behavior.
- Build golden traces with explicit trace IDs and span-level expectations.
- Compare data semantics rather than byte-for-byte serialization.
- Replay workloads in isolated environments while controlling duplicates.
- Measure across boundaries to pinpoint losses at SDK, receiver, processor, queue, exporter, or storage.
- Distinguish unsearchable traces from truly lost traces.
- Verify sampling/filtering and component availability for your Jaeger v2 distribution.
- Use canary/shadow traffic with isolated storage and appropriate access controls.
- Define stop thresholds, rollback owners, and rollback windows before cutover.
- Retain v1 and source data throughout the rollback window.
- Prepare reconciliation for traces written exclusively to v2.
- Rehearse rollback and verify both ingest and query after reverting.

## 20. Summary

Migrating Jaeger v1 to v2 must be validated through observable data and system behavior, not merely Ready process statuses. Golden traces and workload replays validate ingest, processing, span relationships, attributes, queries, and performance. Boundary metrics distinguish sampling, filtering, queue backlogs, exporter failures, storage rejections, and search indexing delays.

Canary or shadow traffic enables gradual adoption while keeping the legacy system available for recovery. Before cutover, establish stop thresholds, rollback decision-makers, retained v1 configs/storage, and handling for v2-only traces. Close the migration only when both historical and new traces are readable, critical data has no unexpected gaps, performance meets budget, and the rollback runbook is tested.