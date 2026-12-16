# Correlating Metrics, Logs, Configuration, and Software Versions

## Objective

A chart showing rising p99 latency, a log recording timeouts, and a deployment that just changed versions may all appear in the same experiment. Yet without proving they belong to the same test run, the same service, the same time interval, and the same configuration, the team only has three disconnected fragments. A reliability report must link these signals to answer what happened, which component was affected, which conditions produced the outcome, and whether another team can reproduce the test.

Correlating evidence means tying metrics, logs, traces, fault events, effective configuration, software versions, and environment state into a single traceable experiment context. A conclusion such as “database latency caused queue backlogs after deploying a new build” requires an evidence path: which build was running, which configuration was active, what load was generated, when the fault started, which metrics shifted, which traces show slow calls, and which logs confirm errors.

This lesson belongs to the **Reporting and Evaluation** chapter of the **VALIDATION_TESTING_TYPE_RELIABILITY_TEST** module. It guides how to design experiment identifiers, synchronize timelines, correlate metrics/logs/traces, capture configuration and software versions, preserve evidence provenance, verify data quality, and build an auditable report. The goal is turning test outputs into a consistent engineering dossier trustworthy enough for root-cause analysis, cross-run comparisons, and reliability decisions.

## 1. Why Correlate Different Types of Evidence?

Each observation source answers a different part of the picture:

- **Metrics** show values and trends over time: error ratios, latency, throughput, queue age, and resource saturation.
- **Logs** record contextual events: timeouts, retries, state transitions, exceptions, and transaction outcomes.
- **Traces** connect spans of a single request or workflow across multiple services and dependencies.
- **Configuration** shows how the system was instructed to operate: timeouts, retries, pool sizes, replica counts, feature flags, and routing policies.
- **Software version** shows which code and artifacts actually ran: build, commit, image digest, schema, and dependency versions.
- **Workload and fault records** show what load was generated, which fault was activated, and when.
- **Topology and environment** describe placement, counts, and relationships across instances, zones, replicas, and dependencies.

When sources are uncorrelated, teams easily draw wrong conclusions. For example, elevated database query latency metrics might belong to another cluster; timeout logs might come from an older build; repository configs might differ from effective runtime configs; traces might drop spans due to sampling. Correlation exposes such discrepancies before attributing root cause.

### From Signals to Conclusions

An evidence chain can be structured as follows:

~~~text
Experiment ID
    |
    +--> Workload profile and fault timeline
    |
    +--> Build / image / dependency versions
    |
    +--> Config snapshot and topology
    |
    +--> Metric time series
    |
    +--> Trace ID / span ID
    |
    +--> Log event / transaction ID
    |
    v
Analyze within the same time window and scope
    |
    v
Conclusion + limitations + traceable evidence
~~~

Every link needs an explicit key or join rule. Do not rely on two charts having similar shapes or two logs occurring near the same time to claim they belong to the same request or root cause.

## 2. Establishing Shared Identifiers for an Experiment

Start with a unique Experiment ID for every campaign and run. This ID appears in manifests, fault schedules, load generators, dashboard annotations, log contexts, and the final report.

Distinguish identifier levels:

| Identifier | Scope | Purpose |
|---|---|---|
| Experiment ID | A testing campaign | Groups related runs and requirements |
| Run ID | One specific execution | Separates baseline, fault run, recovery run, and reruns |
| Phase ID | One stage within a run | Marks warm-up, baseline, fault, recovery |
| Service/Component ID | Measured component | Binds signals to a service or dependency |
| Instance ID | Specific running unit | Separates pod, process, node, or worker |
| Trace ID | One request/workflow | Connects spans across services |
| Span ID | One operation in a trace | Identifies a specific call |
| Request/Transaction ID | One business operation | Reconciles state and side effects |
| Fault ID | One fault injection | Links fault actions and effective durations |
| Config/Build ID | One config or artifact | Identifies running version |

An Experiment ID does not replace a Trace ID. Experiment IDs group campaign-level evidence; Trace IDs connect steps of a single request. Run IDs prevent mixing data across multiple executions in the same experiment.

### Identifier Formatting and Rules

Identifiers should:
- Be unique within storage scope.
- Contain no secrets or personal data.
- Propagate cleanly across logs, metric annotations, and artifact metadata.
- Remain immutable across sources within the same run.
- Be searchable and automatically reconcilable.
- Never be used as metric labels if doing so creates excessive cardinality.

Readable naming example:

~~~text
Experiment: REL-2026-041
Run: REL-2026-041-R03
Phase: REL-2026-041-R03-FAULT-02
Fault: FI-DB-LATENCY-02
Build: order-api@sha256:...
Config: cfg-order-api-7f3a...
~~~

Illustrative values are not mandatory conventions. Teams should adopt a unified schema and document it in the experiment dossier.

## 3. Creating a Manifest for Every Run

A run manifest is the source record describing a run's conditions. It tells readers which run the data belongs to, who executed it, what changed, and where to locate supporting evidence.

### Recommended Fields

| Group | Fields to Store |
|---|---|
| Identity | Experiment ID, Run ID, owner, objective, timestamps |
| Scope | Service, component, dependencies, environment, region |
| Workload | Profile ID, arrival rate, concurrency, request mix, dataset |
| Fault | Fault ID, fault type, target, start/end times, status |
| Software | Build ID, commit, image digest, runtime, and dependency versions |
| Configuration | Config version, effective config digest, feature flags |
| Topology | Instance count, zone, replicas, workers, connection pools |
| Observability | Metric source, log index, trace backend, sampling policy |
| Time | Clock source, timezone, timestamp precision |
| Outcome | SLIs/SLOs, stop conditions, run outcome, known limitations |
| Evidence | Links or locators to dashboards, queries, artifacts, and reports |

The manifest should be initialized prior to execution and updated with actual observed states afterward. Distinguish planned values from observed values; never record an intended configuration as if it were confirmed applied.

### Manifest Example

~~~yaml
experiment_id: REL-2026-041
run_id: REL-2026-041-R03
phase_set:
  - baseline
  - fault
  - recovery
service:
  name: order-api
  environment: staging
  region: region-a
workload:
  profile_id: checkout-mix-v4
  target_rate_per_second: 250
  concurrency_limit: 80
fault:
  fault_id: FI-DB-LATENCY-02
  type: dependency-latency
  target: order-database
software:
  build_id: order-api-build-1842
  commit: 8f3c...
  image_digest: sha256:...
configuration:
  config_version: order-api-config-72
  effective_digest: sha256:...
observability:
  metric_source: metrics-prodlike
  log_dataset: reliability-run-logs
  trace_dataset: reliability-run-traces
outcome:
  status: completed
  limitations:
    - one replica was excluded from the test
~~~

The manifest serves as an index and provenance record. Do not embed full logs, traces, or secrets inside the manifest; store locators and checksums pointing to properly managed artifacts.

## 4. Linking Metrics to Experiment ID and Run ID

Metrics are typically aggregated by time and labels such as service, environment, region, instance, route, or status class. To correlate metrics with an experiment, use annotations, event markers, run metadata, or low-cardinality labels.

### Fields to Include

- Service and component.
- Environment and region/zone.
- Build version or release ID.
- Config version or short config digest.
- Workload profile.
- Experiment/Run ID if the metric backend handles it safely.
- Phase marker or fault state.
- Instance/replica when per-node analysis is needed.

Do not attach Trace ID, Request ID, Transaction ID, or user ID as labels on standard time-series metrics. Per-request unique values cause severe cardinality explosion, inflating storage costs and potentially overloading the metrics system. Store detailed IDs in logs or traces; keep metric dimensions bounded.

### Phase Annotations

Mark timestamps for:
- Workload start.
- Warm-up end.
- Baseline window start/end.
- Fault applied and removed.
- Failover start/end.
- Recovery confirmed.
- Workload stop.
- Cleanup completion.

Annotations should include Run ID, Phase ID, Fault ID, and timestamp. When viewing dashboards, analysts can align metric curves on the exact same timeline as experiment events.

### Choosing Metric Resolution

Resolution must be fine enough to capture the events under analysis. A metric scraped every minute can miss a 10-second spike. Conversely, overly high resolution increases storage volume and cost.

Specify:
- Scrape/collection interval.
- Aggregation window.
- Retention.
- Downsampling policy.
- Counter reset handling.
- Histogram bucket configuration.
- Missing sample and stale sample policies.

When comparing two runs, confirm identical resolution and aggregation rules or explicitly note differences. Never compare p99 values computed from different histogram bucket layouts as if they were equivalent.

## 5. Linking Logs to Metrics and Traces

Logs capture granular event details. Useful logs for reliability analysis typically carry timestamp, service, instance, severity, event type, and required correlation IDs.

### Recommended Log Fields

~~~json
{
  "timestamp": "2026-12-10T03:15:22.481Z",
  "level": "ERROR",
  "service": "order-api",
  "environment": "staging",
  "instance_id": "order-api-7d9f",
  "build_id": "order-api-build-1842",
  "experiment_id": "REL-2026-041",
  "run_id": "REL-2026-041-R03",
  "phase_id": "REL-2026-041-R03-FAULT-02",
  "trace_id": "trace-example",
  "span_id": "span-example",
  "request_id": "req-example",
  "dependency": "order-database",
  "event": "dependency_timeout",
  "duration_ms": 1200,
  "error_class": "timeout"
}
~~~

The example illustrates schema, not real data. Field names may vary across systems; consistent semantics and propagation matter most.

### Structured Logging

Prefer structured logs for field-based querying. Avoid free-form messages like “database slow” lacking dependency, duration, request context, and concrete error class.

Log:
- Operation start/end when measuring duration.
- Timeouts, retries, and circuit breaker transitions.
- Queue enqueue/dequeue/ack/dead-letter events.
- Transaction commits/rollbacks or undetermined outcomes.
- Config reloads and version changes.
- Instance startup, readiness, liveness, and shutdown.
- Fault activation/removal if that component owns reporting it.

Do not log full payloads or credentials. Retain only minimal data needed for diagnosis and reconciliation.

### Pivoting from Metrics to Logs

An investigation workflow:
1. Pick the service, route, and time window exhibiting anomalous metrics.
2. Narrow by instance, zone, build, or phase.
3. Query log events within that exact time window and scope.
4. Extract Trace IDs or Request IDs from the logs.
5. Open traces to inspect paths across dependencies.
6. Cross-reference fault timelines and config versions.
7. Verify business outcomes using transaction IDs where applicable.

Never treat nearby timestamps as the sole join key. Many requests run concurrently; correlation IDs are required to link events accurately.

## 6. Linking Distributed Traces to Requests and Dependencies

Traces map a request's or workflow's path across multiple services. Each span represents an operation, usually containing parent-child links, start/end timestamps, status, and attributes.

### What Traces Should Show

- Request entering the gateway and first service.
- Downstream calls.
- Connection or pool wait durations if instrumentation supports it.
- Database queries or broker operations.
- Retry attempts and timeouts.
- Fallbacks or circuit breaker short-circuits.
- Queue publish/consume when trace context propagates across messages.
- Final journey outcome.

Traces identify which component spent time. For example, rising API latency could stem from application processing, connection pool waits, database queries, or retries. Aggregate metrics alone rarely separate these factors.

### Context Propagation

Trace context must propagate across:
- HTTP headers.
- RPC metadata.
- Message headers.
- Background job contexts.
- Async callbacks or event handlers.

When a service drops context, traces fragment into disconnected pieces. Request IDs or message IDs can still link them, but note the limitation.

### Sampling and Missing Traces

Sampling controls cost yet can drop rare error traces. Document:
- Sampling policy and rate.
- Tail-based sampling rules if enabled.
- Rules retaining error or high-latency traces.
- Trace ingestion loss.
- Dropped spans or exporter queue overflows.

Never infer from a missing trace that a request did not happen. The trace may have been sampled out or dropped. Metrics and logs must still provide independent evidence.

### Trace IDs Are Not Metric Labels

Trace IDs belong in logs/traces and can be surfaced as links from dashboards to the trace backend. Never create a separate time series per Trace ID. Keep roles distinct: metrics for aggregate trends, traces for single-request paths, logs for detailed events.

## 7. Linking Intended Configuration to Effective Configuration

Configurations in repositories, templates, or deployment manifests may not match what runs in memory. At runtime, overrides can arrive via environment variables, secret stores, control planes, feature flag services, command-line flags, or dynamic configuration.

Reports must distinguish:

- **Declared configuration:** configuration defined in source or templates.
- **Deployed configuration:** configuration pushed into deployment.
- **Effective configuration:** actual values the process uses at measurement time.
- **Dynamic changes:** configuration updates occurring mid-run.

Saving only repository YAML files can miss a timeout or retry override applied directly in the environment.

### Capturing Effective Configuration

Depending on the system, you can:
- Export effective configuration via a protected admin endpoint.
- Record config versions from the control plane.
- Log config reload events.
- Create checksummed snapshots.
- Record feature flag states and versions.
- Capture runtime bounds such as pool sizes, timeouts, and concurrency.
- Document configuration sources and precedence order.

Never capture secrets, tokens, private keys, or sensitive values. To prove secret versions, store version/identifier references rather than secret values.

### Config Digests

Compute a digest from normalized configuration after stripping or redacting secrets. Digests allow comparing two configurations without exposing sensitive contents.

When generating digests:
- Normalize key ordering and value serialization.
- Document which fields were removed or redacted.
- Do not substitute digests for full snapshots when deep investigation is needed.
- Store snapshots in access-controlled storage.
- Tag digests with service, instance group, timestamp, and Config ID.

If dynamic configuration changes mid-run, record each version with its effective timestamp. One run may span multiple config versions; never assign a single digest if state changed.

## 8. Linking Software Versions and Executable Artifacts

Version labels like `2.4.1` or `latest` may be insufficient to pinpoint running code. Link to immutable artifacts.

### Recommended Software Metadata

- Repository and commit SHA.
- Build ID or pipeline run ID.
- Release/version.
- Container image digest or artifact checksum.
- Runtime version and base image.
- Dependency lockfile or manifest.
- Schema/migration version.
- Feature flag version.
- Build provenance and SBOM if provided by pipelines.
- Build and deploy timestamps.
- Deployment revision or rollout ID.

### Tags vs. Digests

Image tags can be moved or reused. Digests identify exact artifact contents and provide stronger traceability. Reports should record both human-readable tags and immutable digests.

Example:

~~~yaml
software:
  service: order-api
  release: 2.8.0
  commit_sha: 8f3c1a...
  build_id: pipeline-1842
  image: registry.example/order-api:2.8.0
  image_digest: sha256:abc...
  runtime: java-21
  schema_version: order-schema-17
  dependency_manifest: deps-lock-2026-12
~~~

Values are illustrative. Never rely on the `latest` tag as sole evidence.

### Verifying Actual Versions Across All Instances

Rollouts can enter mixed states: some instances run the new build while others still run the old build. Reading version metadata from a single instance can misattribute outcomes.

Collect:
- Build/image digest per instance.
- Replica/zone membership.
- Timestamp each instance began serving traffic.
- Rollout status.
- Schema versions and compatibility.
- Request counts per build if safely measurable.

When multiple versions serve simultaneously within a window, stratify metrics and traces by build. State explicitly whether the run was a canary or mixed-version test.

## 9. Tying Configuration and Versions to the Experiment Timeline

A configuration or software change may be a root cause or a confounder. The timeline must record when values actually took effect, not merely when an operator clicked deploy.

### Milestones to Preserve

- Build created and artifact resolved.
- Deployment started and completed.
- New instances ready and receiving traffic.
- Config version loaded.
- Feature flag toggled.
- Workload started and reached steady state.
- Fault applied/removed.
- Circuit breakers or failover changed state.
- Recovery confirmed.
- Cleanup completed.

### Distinguishing Control Plane Time from Data Plane Time

A deploy command can finish at the control plane before every instance runs the new build. A config store may report a new version before processes reload it. A fault controller may report removing a rule while sidecars retain stale rules.

Record all four:
- Time change was requested.
- Time control plane acknowledged.
- Time instances received the change.
- Time actual behavior was observed.

This distinction is critical when analyzing propagation delays, rollouts, and fault removal.

## 10. Synchronizing Time Across Sources

Correlating metrics, logs, and traces depends on timestamps. If node clocks drift, timelines may make causes appear after effects or child trace spans appear before parent spans.

### Factors to Record

- Standard timezone, preferring UTC timestamps in artifacts.
- Clock synchronization source.
- Estimated clock offset per host/instance.
- Event time and ingestion time timestamps.
- Timestamp precision.
- Late-arriving event handling rules.
- Monotonic clock used for durations where available.

Event time is when an event actually occurred; ingestion time is when the observability system received the record. The two can diverge significantly when collectors or networks lag.

### Checking Clock Skew

Before and after a run:
- Check clock sync status on participating nodes.
- Record estimated offsets.
- Compare timestamps of a single event observable across layers.
- Verify parent/child ordering in traces.
- Flag intervals with untrusted timestamps.

Never alter raw timestamps in artifacts to make timelines look neat. If correction is needed, preserve raw timestamps, document offsets, and add a separate normalized timestamp field.

## 11. Linking Fault Events to Observational Evidence

Each fault injection requires a Fault ID, target, parameters, effective timestamps, and cleanup results. This separates experiment-induced errors from background noise or unrelated faults.

### Required Fault Record Fields

| Field | Meaning |
|---|---|
| Fault ID | Unique identifier |
| Run/Phase ID | Execution and phase |
| Target | Service, node, dependency, or route |
| Fault type | Latency, packet loss, process stop, resource pressure... |
| Parameters | Intensity, duration, scope |
| Requested time | Command issuance time |
| Effective time | When fault actually took effect |
| Removed time | When fault was cleared |
| Verification | Evidence fault was applied and removed |
| Owner | Responsible person or automation |

Attach Fault IDs to annotations and event logs. If metrics cannot carry Fault ID labels due to cardinality, use event markers or external metadata joined by time and target.

### Separating Injected Faults from Natural Failures

Unplanned failures can occur during a run. Record separately:
- Deliberately injected faults.
- Failures triggered by system response to the fault.
- Unrelated background failures.
- Manual operator actions.
- Other configuration or topology changes.

Do not automatically blame every post-fault error on the fault. Require evidence via timeline, target, traces, and control runs.

## 12. Ensuring Observability Data Completeness and Consistency

A report may look complete while actually missing samples or dropping logs under overload. Audit data quality before relying on it as evidence.

### Checking Metrics

- Are there gaps in time series?
- Did counters reset due to process restarts?
- Did histogram buckets change across runs?
- Were labels renamed or did cardinality spike anomalously?
- Did aggregations drop failing instances?
- Were scrapers/exporters overloaded?
- Did downsampling hide spikes under analysis?

### Checking Logs

- Were logs dropped or delayed in ingestion?
- Did log sampling change?
- Is the field schema stable?
- Are timestamps valid?
- Were logs duplicated by retries/forwarding?
- Did redaction strip necessary correlation fields?
- Did the log pipeline back up during the fault window?

### Checking Traces

- Does sampling policy cover errors and high latency?
- Were spans missing or dropped?
- Did context propagation break across queues or async boundaries?
- Are parent-child timestamps consistent?
- Did exporters back up or drop data?
- Were duplicate traces emitted by retries or instrumentation?

### Data Quality Status

Each source can be rated:
- **Complete:** satisfies all run requirements.
- **Partial:** partially missing, with missing scope known.
- **Unavailable:** unusable.
- **Unknown:** completeness unverified.

If a key metric or trace source is Partial, the report must state conclusion limits. Never convert missing data gaps into zeroes or assume zero events occurred.

## 13. Linking SLIs/SLOs to Source Data

SLIs are computed from observational data; reports must expose the exact formulas and generating sources.

For example, request success ratio may be:

\[
SLI_{\mathrm{success}} =
\frac{\text{Good logical requests}}
{\text{Eligible logical requests}}
\]

Document:
- How good requests are defined.
- Which eligible requests enter the denominator.
- Whether retry attempts count separately or collapse per logical request.
- How timeouts and cancellations are classified.
- Which counter sources supply numerators/denominators.
- Measurement interval and missing-sample handling.
- Query or dashboard version calculating the SLI.

### Source Metrics and Derived SLIs

An SLI may derive from multiple metrics or events. Archive the exact query, expression, dashboard version, or code revision used. If formulas change, prior and subsequent runs cannot be compared directly without recomputing from raw data.

For latency, specify whether percentiles apply to logical requests or attempts, histogram aggregation method, and window. For task completion, specify when a task counts as completed and how retries are handled.

### SLOs and Error Budgets

Connect SLIs to SLO targets and evaluation windows. A metric outperforming baseline may still breach SLO; a metric worse than baseline may still meet SLO. Reports should show both:
- Delta relative to baseline.
- SLO compliance status.

If the run is an intentional fault injection, specify which SLOs are expected to hold, which may degrade within test bounds, and which stop conditions protect the environment.

## 14. Preserving Provenance and Integrity of Evidence

Reliability evidence can inform release approvals, architecture changes, or risk reviews. Readers must know where artifacts came from, when they were collected, and whether they changed after collection.

### Provenance

Each artifact should record:
- Artifact ID.
- Experiment ID and Run ID.
- Generating source.
- Collection timestamp.
- Schema/tool version.
- Query or extraction method.
- Collecting person/automation.
- Checksum or digest where appropriate.
- Classification and retention.

### Integrity

Checksums detect file modification after storage. Checksums do not prove content accuracy, yet verify artifacts were not tampered with outside process.

Good workflow:
1. Collect artifacts from identified sources.
2. Store originals in appropriately access-controlled storage.
3. Compute checksums.
4. Record checksums and locators in the manifest.
5. Produce separate redacted or extracted copies for reporting as needed.
6. Maintain links between originals and report extracts.

Never edit original logs directly to strip secrets or polish data. Produce sanitized derivatives with clear provenance while retaining originals per security policy.

### Chain of Custody

For high-stakes evidence, record who collected, transferred, and analyzed it, and when. This establishes accountability and catches handling errors. Strictness depends on organizational risk and audit requirements.

## 15. Security and Privacy When Correlating Data

Metrics, logs, and traces can contain sensitive details:
- Access tokens, cookies, API keys, or authorization headers.
- Emails, phone numbers, addresses, or user identifiers.
- Request/response bodies.
- SQL queries or business payloads.
- Hostnames, topology, and internal details.
- Payloads holding customer data.

Collect only data needed for reliability goals. Apply masking/redaction prior to broader artifact sharing. Enforce:
- Role-based access control.
- Encryption in transit and at rest.
- Time-bound retention.
- Audit logs for artifact access.
- Secret scanning or checks before export.
- Secure deletion upon retention expiry.
- Separation of raw artifacts and shared copies.

Never embed secrets in Experiment IDs, metric labels, or artifact names. Never use user IDs as metric labels. When correlating synthetic test users, use synthetic identifiers or tokenization per approved rules.

## 16. Practical Example: Investigating Elevated p99 After Deployment

Suppose after a rollout, p99 for an order creation API jumps from 450 ms to 1.8 seconds and timeouts climb. The team must determine whether the change came from the new build, retry config, database, or workload.

### Run Profile

- Experiment ID: REL-2026-041.
- Run ID: REL-2026-041-R03.
- Service: order-api.
- Old build: order-api-build-1838.
- New build: order-api-build-1842.
- New config version: order-api-config-72.
- Workload profile: checkout-mix-v4.
- Fault ID: FI-DB-LATENCY-02.
- Phases: baseline, rollout, fault, recovery.

### Evidence Chain

1. Dashboard annotations show p99 began rising right after the new build started receiving traffic.
2. Per-build metrics show instances on the new build had higher connection pool wait times.
3. Structured logs record acquisition timeouts against `order-database`.
4. Traces show connection wait times climbing before queries were sent.
5. Effective config snapshots show max pool size and timeouts differed from baseline.
6. Build manifest confirms actual image digests and dependency versions.
7. Fault timeline shows database latency injection started after p99 had already risen.
8. A fault-free control run using the new build/config still exhibits high pool wait times.

From this evidence, the team has grounds to associate the config or build change with pool wait prior to fault injection. The subsequent fault compounded the issue. Looking only at p99 charts and timeout logs could have misattributed everything to the database fault.

### Bounded Conclusion

The report should record:
- Which build/config showed evidence of involvement.
- Metrics and traces supporting the conclusion.
- Affected time window and instances.
- Workload or topology differences.
- Any missing or sampled sources.
- Need for a control run isolating build vs. config if both changed simultaneously.

Never conclude the build is the sole root cause if build and config changed together without a control run.

## 17. Workflow for Investigating an Anomalous Metric

A repeatable workflow keeps analysis consistent across teams:

~~~text
Detect anomalous metric
          |
          v
Select Experiment ID / Run ID / phase
          |
          v
Identify service, instance, build, and config
          |
          v
Open logs in the same time window and scope
          |
          v
Extract Trace ID / Request ID / Transaction ID
          |
          v
Follow trace across dependencies and queues
          |
          v
Cross-reference fault events and config timeline
          |
          v
Check data quality and control runs
          |
          v
Write conclusion, limitations, and evidence links
~~~

### Questions to Answer

- Does the metric match the right service, environment, and run?
- Which build/config was actually effective?
- Did the event begin before or after the fault?
- Which instances were affected and which were unaffected?
- Do traces reveal the path and wait durations?
- Do logs confirm the same request/transaction?
- Was workload equivalent to baseline?
- Was telemetry complete inside the fault window?
- Do control runs or independent evidence corroborate it?
- Does the conclusion stay within what data proves?

If a key question cannot be answered, record it as a limitation or a hypothesis requiring verification.

## 18. Structure of a Traceable Report

A reliability report should combine a summary with paths to underlying evidence.

### Minimum Contents

1. Objectives, hypothesis, and scope.
2. Experiment ID, Run ID, and phases.
3. Workload, dataset, and fault timeline.
4. Topology and environment.
5. Build, image digest, dependency, and schema versions.
6. Config version and effective config digest.
7. SLIs/SLOs and calculation formulas.
8. Metrics before/during/after fault.
9. Illustrative logs/traces for key events.
10. Data quality and sampling limitations.
11. Outcomes, evidenced causes, and unconfirmed hypotheses.
12. Risks, next actions, and owners.
13. Evidence index, locators, and checksums.

### Sample Evidence Index

~~~yaml
experiment_id: REL-2026-041
run_id: REL-2026-041-R03
artifacts:
  - artifact_id: METRIC-01
    type: dashboard-export
    source: metrics-backend
    scope: order-api
    phase: fault
    locator: dashboards/REL-2026-041-R03
    quality: complete
  - artifact_id: LOG-02
    type: structured-log-query
    source: log-store
    scope: order-api
    phase: fault
    locator: queries/REL-2026-041-R03-timeouts
    quality: partial
  - artifact_id: TRACE-03
    type: trace-set
    source: trace-backend
    scope: checkout-journey
    phase: fault
    locator: traces/REL-2026-041-R03
    quality: complete
  - artifact_id: CONFIG-01
    type: effective-config
    source: runtime-config-export
    scope: order-api
    phase: baseline-and-fault
    locator: configs/order-api-config-72
    quality: complete
  - artifact_id: BUILD-01
    type: build-provenance
    source: release-pipeline
    scope: order-api
    phase: all
    locator: builds/order-api-build-1842
    quality: complete
~~~

Locators are illustrative internal paths. In actual reports, use links or identifiers accessible to authorized readers. Never copy sensitive data into the evidence index.

## 19. Common Pitfalls

**Saving only dashboard screenshots.** Screenshots cannot be re-queried or audited for calculation logic. Save queries, time ranges, sources, and data exports where needed.

**Omitting Run IDs.** Baseline and fault runs easily bleed together. Issue separate IDs for each execution and phase.

**Using timestamps as the sole join key.** Multiple requests run concurrently and clocks can drift. Pair correlation IDs with timestamps.

**Using Trace IDs as metric labels.** Explodes cardinality. Keep trace IDs in traces/logs and link from dashboards.

**Archiving only repository configs.** Runtime overrides may differ. Capture effective config versions/digests and application timestamps.

**Archiving only software tags.** Tags can move. Record commits, build IDs, and artifact digests.

**Failing to distinguish change request time from effective time.** Control plane and data plane can diverge. Record when rollouts/configs actually reach instances.

**Ignoring sampling and data loss.** Missing traces or logs skew conclusions. Report data quality per source.

**Pooling multiple builds in one metric.** Results can mask version differences. Stratify by build during mixed-version windows.

**Blaming every post-fault error on the fault.** Errors may have started earlier or stemmed from other changes. Use timelines, control runs, and independent evidence.

**Putting secrets or personal data into artifacts.** Reports can leak sensitive data. Redact, restrict access, and enforce retention.

**Concluding beyond evidence.** Correlation does not prove causation. Clearly separate observations, inferences, hypotheses, and limitations.

## 20. Checklist for Correlating Metrics, Logs, Configuration, and Versions

- [ ] Experiment ID, Run ID, and Phase ID are unique and propagated consistently.
- [ ] Workload, faults, environment, and topology are documented in the manifest.
- [ ] Build ID, commit, image digest, and dependency versions are saved.
- [ ] Config version and effective config snapshots/digests are recorded with timestamps.
- [ ] Metrics include service, environment, instance/build scope, and phase annotations.
- [ ] Metrics avoid unique IDs causing high cardinality.
- [ ] Logs include timestamps, event types, service, instance, and correlation IDs.
- [ ] Trace context propagates across HTTP/RPC/message/async boundaries.
- [ ] Sampling policies and trace/log losses are explicitly documented.
- [ ] Fault IDs link to targets, parameters, and effective durations.
- [ ] Clock sources, timezones, skew, and event/ingestion times are distinguished.
- [ ] SLIs specify formulas, query versions, denominators, and data sources.
- [ ] Data quality of metrics, logs, and traces is evaluated.
- [ ] Artifacts include provenance, locators, access control, and checksums where appropriate.
- [ ] Secrets and personal data are redacted per policy.
- [ ] Conclusions separate observed facts, inferences, and hypotheses.
- [ ] Reports trace cleanly from conclusions back to evidence sources.
- [ ] Others have sufficient manifests and conditions to reproduce or audit the run.

Correlating metrics, logs, configuration, and software versions gives every reliability conclusion clear context and provenance. When Experiment IDs and Run IDs connect sources, timestamps are synchronized, effective configs and executable artifacts are captured accurately, and data quality is audited, teams can explain incidents, isolate fault impacts from other changes, and reproduce tests with traceable evidence.
