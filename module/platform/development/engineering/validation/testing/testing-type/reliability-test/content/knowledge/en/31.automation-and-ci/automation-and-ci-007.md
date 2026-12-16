# Preserving Logs, Metrics, and Final State as Artifacts

A reliability test can run for tens of minutes, inject faults into dependencies, observe failover, and verify recovery. If the runner exits and temporary logs vanish, metrics live only on short-retention dashboards, or final status goes unsaved, the team cannot explain why the run passed or failed. A result holds operational value only when its evidence remains retrievable after the CI job ends.

Therefore, pipelines must collect and store **logs, metrics, traces, run metadata, and final status** as an artifact bundle tied to the same run ID. Artifacts must enable anyone to determine which version ran, which faults were injected, what workload ran, what happened, how outcomes were classified, and what evidence backs the conclusion.

Within module `VALIDATION_TESTING_TYPE_RELIABILITY_TEST`, preserving evidence supports evaluating SLI/SLO, dependency faults, overload, soak tests, fault injection, failover, and recovery against RTO/RPO. This lesson focuses on designing CI collection so evidence survives test failures, cancellations, and runner crashes.

## 1. Why Store Evidence as Artifacts

Console logs typically live only for the job's retention window. Metrics pushed to an observability backend may be rolled up or aged out; traces may be sampled; final status may reduce to a red X in the CI UI. Those signals help during live monitoring, yet often fail during post-mortem investigation days later or cross-run comparisons.

Artifacts are durable outputs bound to a single execution. For reliability tests, artifacts typically include:

- **Run manifest:** identity, timestamps, versions, config, topology, workload, and fault profile.
- **Logs:** logs from test runner, services, fault injector, load generator, collector, and recovery procedures.
- **Metrics:** time series, histograms, aggregates, SLI/SLO calculations, and resource states.
- **Traces:** traces/spans for failing requests, slow requests, failover, and recovery.
- **Event timeline:** milestones for baseline, fault start/end, detection, failover, service restore, and data reconciliation.
- **Data validation:** transaction/event reconciliation results, invariants, and RPO checks.
- **Final status:** test result, pipeline status, exit codes, stop conditions, and conclusion rationale.
- **Artifact manifest/checksums:** file list, sizes, formats, hashes, and storage metadata.

Preserving evidence enables root-cause reconstruction, regression comparisons, conclusion audits, and post-incident reviews. Artifacts also separate product bugs from test-harness or CI-infrastructure errors.

## 2. Separating Test Result from CI Job Status

Never use a single status field to represent everything that happened. There are at least three status layers:

1. **Test result:** conclusion of the reliability scenario, e.g., `PASS`, `FAIL`, or `INCONCLUSIVE`.
2. **Execution status:** how the test runner actually ended, e.g., `COMPLETED`, `TIMED_OUT`, `CANCELLED`, or `CRASHED`.
3. **Pipeline/job status:** whether the CI job and post-processing steps succeeded, e.g., `SUCCESS`, `FAILED`, `CANCELLED`, or `ARTIFACT_UPLOAD_FAILED`.

These three layers can diverge. A test can result in `FAIL` while the runner and artifact upload complete cleanly; the pipeline can be marked failed to block release. A test canceled before gathering sufficient data may be `INCONCLUSIVE` while the CI job is `CANCELLED`. If a test result was recorded yet artifact upload fails, the pipeline cannot claim complete evidence was preserved.

| Test Result | Execution Status | Pipeline Status | Interpretation |
|---|---|---|---|
| PASS | COMPLETED | SUCCESS | Scenario passed and evidence saved |
| FAIL | COMPLETED | FAILED | Reliability criterion breached; logs/metrics must still be uploaded |
| INCONCLUSIVE | CANCELLED | CANCELLED | Insufficient data to conclude; save partial evidence and cancellation reason |
| INCONCLUSIVE | CRASHED | FAILED | Runner crashed before concluding; keep partial artifacts and crash status |
| Determined PASS/FAIL | COMPLETED | FAILED | Test concluded, yet post-processing or artifact upload failed |

Never convert `INCONCLUSIVE` into `PASS` merely because the pipeline found no errors. Equally, do not blame the product with `FAIL` when the true cause was a broken load generator or collector; store execution status and validity evidence.

## 3. Using One Shared Run ID to Link All Artifacts

Each test run needs a unique identifier, such as `reliability-run-20261210-0042`. Generate this ID before starting workload and pass it to every telemetry-emitting component.

Related identifiers carry distinct scopes:

| Identifier | Scope | Links Together |
|---|---|---|
| `test_run_id` | Entire CI/reliability test run | Manifest, logs, metric annotations, trace attributes, status, and artifact index |
| `scenario_id` | One scenario within the run | Fault type, workload, and acceptance criteria |
| `attempt_id` | One execution attempt | Distinguishes test-run retries or independent runs |
| `fault_id` | One fault event | Injector logs, timeline, metrics, and traces inside the fault window |
| `trace_id` / `span_id` | One request and its execution spans | Links traces to logs and metric exemplars |
| `request_id` / `transaction_id` | One business operation or transaction | Reconciles outcomes, duplicates, and missing writes |

Never use `trace_id` as a run ID: a single run spans many requests and traces. Also avoid adding per-request unique IDs as labels on every metric, which explodes cardinality. Use run IDs in manifests/logs/traces and annotations or exemplars to jump from metrics to traces.

Generate metadata before execution and keep it immutable throughout the test. On re-run, mint a new `attempt_id` linked to the parent run or pipeline ID so evidence never mixes across attempts.

## 4. Designing a Structured Artifact Bundle

A clear directory layout makes evidence searchable without reading giant raw logs:

```text
reliability-run-20261210-0042/
  manifest.json
  final-status.json
  artifact-index.json
  checksums.sha256
  logs/
    test-runner.log
    fault-injector.jsonl
    load-generator.log
    service-events.jsonl
    collector.log
  metrics/
    raw-timeseries.ndjson
    summary.json
    slo-evaluation.json
  traces/
    trace-index.json
    selected-traces.json
  timeline/
    events.jsonl
    recovery-timeline.json
  validation/
    transaction-reconciliation.json
    data-invariants.json
    rto-rpo.json
```

This layout is a suggestion; adapt it to volume, telemetry backends, and storage policies. If metrics live in an external time-series system, artifacts should store exact queries, time ranges, labels, snapshots/exports, or immutable references sufficient for retrieval. Saving only a dashboard URL fails once dashboards or underlying data expire.

Include an `artifact-index` listing every file, data type, size, format, checksum, and description. Consumers can then detect missing artifacts and identify gaps in generated evidence.

## 5. Collecting Logs Even When Tests Fail

A reliability failure frequently terminates the test process abnormally. Place collection in a post-processing step configured to run after both success and failure, and attempt execution on cancellation as far as the CI provider supports.

Log sources to consider:

- Test runner: parameters, assertions, exceptions, test cases, and exit code.
- Load generator: offered load, requests sent, delayed requests, achieved throughput, and generator errors.
- Fault injector: targets, `fault_id`, start/end timestamps, intensity, and injection outcomes.
- Service/container: dependency errors, retries, circuit breakers, failovers, restarts, and recovery events.
- Telemetry collector: scrape/export errors, dropped spans/logs, buffer overflows, and backend connection state.
- Data validation: transaction IDs, reconciliation outcomes, missing/duplicate records, and invariant violations.
- CI runner/orchestrator: timeouts, cancellations, signals, container exits, and resource exhaustion.

Use structured logs with UTC timestamps carrying `test_run_id`, `scenario_id`, service/version, and correlation IDs where present. Avoid saving only truncated console output; keep original log files where feasible alongside a quick-read summary.

### Collecting in Post-Processing Blocks

Pipelines typically offer constructs like `always`, `finally`, `post`, or dependent teardown jobs. Syntax varies across CI providers, yet the principle holds: collection must run whether tests pass or fail. Verify actual behavior under cancellation, timeouts, and runner crashes; never assume hooks execute when a runner host drops dead.

Platform-neutral pseudocode:

```yaml
steps:
  - name: Run reliability scenario
    action: execute-test

  - name: Collect logs, metrics and final state
    run_when: always_after_test_step
    action: export-evidence

  - name: Upload evidence bundle
    run_when: always_after_test_step
    action: upload-artifacts
```

This describes logic, not runnable syntax for a specific CI provider. Map `run_when` to your platform's post-step mechanism and test cancel/timeout paths.

## 6. Preserving Metrics Sufficient to Reconstruct Events

An end-of-test dashboard screenshot rarely suffices for reliability analysis. Keep time series or re-analyzable exports covering the entire baseline, fault, and recovery windows.

Commonly needed metrics:

- Request rate, error rate, success rate, and p95/p99 latency.
- Offered arrival rate, achieved throughput, and generator scheduling delay.
- Retry counts, timeouts, connection resets, and circuit breaker states.
- Queue depth, oldest message age, enqueue/dequeue rates, and drain rate.
- CPU, memory, disk/network I/O, and worker/connection pool utilization.
- Replication lag, data age, replica/leader state, and quorum events.
- Recovery duration, service restore timestamp, and data reconciliation status.

For histograms, store bucket/count/sum data or distribution-preserving exports rather than single pre-aggregated percentile numbers. Document units, sampling intervals, labels, and SLI formulas. If observability storage has short retention, export the relevant time window before retention purges it.

Do not emit unbounded high-cardinality labels indiscriminately. Stick to stable labels like service, region, endpoint, status class, and scenario type. Link `test_run_id` via annotations, metadata, or exemplars if supported.

## 7. Retaining Traces and Linking Logs to Traces

Traces explain why a specific request slowed or failed across services. For reliability tests, retain:

- Traces for errors, timeouts, and requests exceeding latency thresholds.
- Representative baseline traces for comparison with fault/recovery.
- Traces of requests traversing failovers or dependency fallbacks.
- Traces tied to reconciled transactions or suspected drops/duplicates.
- Trace contexts across asynchronous message producers and consumers.

Log `trace_id` and `span_id` in structured logs. Set `test_run_id`, `scenario_id`, and `fault_id` in appropriate resource/span attributes. When tracing uses sampling, store sampling policy and dropped span counts. For key tests, temporarily raise sampling within bounded scope and duration while watching telemetry overhead.

Never store full request payloads if they contain personal data, credentials, or sensitive fields. Keep safe IDs, operation types, dependencies, and error states sufficient to correlate evidence sources.

## 8. Recording Final State Explicitly

Create a `final-status` file for every run, even when tests end inconclusively. Do not record merely `passed: true/false`; capture outcomes and context.

Suggested fields:

- Run/pipeline/job ID, scenario, attempt, and start/end times.
- Test result: `PASS`, `FAIL`, or `INCONCLUSIVE`.
- Execution status: `COMPLETED`, `TIMED_OUT`, `CANCELLED`, or `CRASHED`.
- Pipeline status and exit codes of key steps.
- Acceptance criteria, observed values, and breached criteria.
- Fault-injection status and proof the fault took effect.
- SLI/SLO, RTO/RPO, and data reconciliation results.
- Conclusion rationale, stop conditions, and data limitations.
- Uploaded artifact list and any upload errors.

JSON example:

```json
{
  "test_run_id": "reliability-run-20261210-0042",
  "scenario_id": "dependency-failover",
  "attempt_id": "attempt-01",
  "test_result": "FAIL",
  "execution_status": "COMPLETED",
  "pipeline_status": "FAILED",
  "exit_code": 1,
  "fault_verified": true,
  "acceptance": {
    "checkout_success_rate": "PASS",
    "end_to_end_p99": "FAIL",
    "data_invariants": "PASS"
  },
  "recovery": {
    "service_restored": true,
    "rto_result": "PASS",
    "rpo_result": "PASS"
  },
  "artifact_upload": "SUCCESS",
  "reason": "p99 exceeded the approved threshold during the fault window"
}
```

This illustrates structure only. Production systems should enforce consistent schemas, enums, full timestamps, and actual measured values rather than shorthand labels when auditing is required.

### Do Not Let Upload Steps Mask Original Exit Codes

A common bug occurs when artifact upload runs after tests and overwrites the test exit code. Save each step's exit code separately, keep `test_result` independent, and compute pipeline status per policy. If tests `FAIL` and upload succeeds, test result remains `FAIL`. If tests `PASS` yet mandatory upload fails, the pipeline may mark `FAILED` for missing evidence without flipping `test_result` to `FAIL` when no product bug occurred.

## 9. Collecting on Cancel, Timeout, or Runner Crash

`always`/`finally` hooks generally run only while the runner stays alive and CI still orchestrates the job. If a runner loses power, a container gets hard-killed, or workspaces vanish, post-steps may never fire.

To reduce evidence loss:

- Stream logs and telemetry off-runner in real time during execution rather than writing only local files.
- Flush logs periodically and at critical phase transitions; avoid buffering everything until exit.
- Emit `phase_started`, `fault_started`, `fault_ended`, and `recovery_verified` events immediately upon occurrence.
- Use out-of-process sidecar collectors or services where architecture permits; monitor heartbeats and drops.
- Write periodic checkpoints or partial manifests so interrupted runs are identifiable.
- Run an independent post-processor to detect runs lacking final status and record accurate execution status.
- Keep local files until upload confirmation; perform bounded retries with checksums to catch transfer corruption.

If a runner crashes before writing final status, an external reconciler can record `INCONCLUSIVE` with `execution_status: CRASHED`, explicitly noting the status was inferred from CI events/heartbeats. Never fabricate `PASS` or `FAIL` without evidence.

## 10. Artifact Integrity and Immutability

Artifacts can end up incomplete, corrupted, or altered post-upload. To ensure integrity:

1. Enumerate files once collection finishes.
2. Compute hashes/checksums per file and record them in the artifact index.
3. Upload artifacts alongside the manifest and checksums.
4. Verify file counts, sizes, and hashes post-upload where backend supports it.
5. Store artifacts with restricted access; use versioning, object lock, or immutable retention for audit needs.
6. Never overwrite artifacts from prior runs; give each attempt its own namespace.
7. Log upload status, storage reference, and confirmation timestamp.

Checksums detect byte changes against reference values; they do not independently prove who created the artifact. When provenance matters, enforce pipeline identity controls, write permissions, manifest signing, or provenance metadata per organizational policy.

## 11. Security and Privacy of Evidence

Logs, traces, and metrics can leak sensitive data even when meant solely for debugging: URLs with query tokens, authorization headers, emails, phone numbers, payment payloads, or raw SQL queries.

Before persisting artifacts:

- Redact credentials, tokens, cookies, private keys, and secrets before writing or uploading.
- Exclude personal data or production payloads unless justified and properly controlled.
- Prefer synthetic data, fake IDs, and minimal payloads.
- Scope artifact read access by project/role; avoid public links or long-lived access tokens.
- Encrypt in transit and at rest per platform policy.
- Set retention by purpose: short-term debugging, regression trends, or audit/DR evidence.
- Audit downloads or sharing of sensitive artifacts.
- Keep secrets out of manifests, filenames, metric labels, and error messages.

Redaction must preserve correlation. For example, replace emails with a stable test identifier so logs link to transactions without exposing raw values. Inspect logs from the application, test runner, fault injector, and load generator alike; auxiliary tools can leak secrets too.

## 12. Retention, Volume, and Retrievability

Reliability tests generate substantial telemetry, especially during soak or high-load runs. Do not keep everything forever, yet never delete evidence before investigations or comparisons finish.

Design retention by data tier:

| Artifact | Content | Applicable Policy |
|---|---|---|
| Final status and run manifest | Conclusions, versions, configs, run ID | Retain longer than raw logs for history lookup |
| Summary metrics/SLOs | Percentiles, error rates, throughput, RTO/RPO | Retain long enough for trend and regression analysis |
| Raw metrics | Detailed time series | Retention tuned to storage volume and triage needs |
| Detailed logs/traces | Events, spans, and errors | Shorter retention or controlled sampling |
| Data reconciliation | Invariant outcomes, IDs, discrepancies | Per organizational audit and data policies |
| Artifact index/checksums | File inventory and integrity hashes | Retain alongside final status to validate bundles |

Document retention classes, expiration dates, and retention rationale. For massive datasets, retain summaries and selected traces/logs longer while keeping raw telemetry over a shorter window. Ensure summaries retain metadata pointing back to original artifacts while still within retention.

Artifact names should embed or link project, run ID, scenario, and attempt. Avoid generic names like `latest.zip`, which later runs overwrite and break traceability.

## 13. CI Workflow for Collecting and Uploading Evidence

A reliability pipeline can follow this flow:

```mermaid
flowchart TD
    A[Create run manifest] --> B[Start log/metric/trace collection]
    B --> C[Run baseline and workload]
    C --> D[Inject fault and observe]
    D --> E[Run recovery and data validation]
    E --> F[Write test result and execution status]
    F --> G[Export logs, metrics, traces and timeline]
    G --> H[Redact and validate artifact set]
    H --> I[Generate index and checksums]
    I --> J[Upload and verify durable storage]
    J --> K[Finalize pipeline status]
```

The crucial ordering is starting collection before workload and faults, and running upload after data can be exported. Record final status even on test failure. The pipeline should finish only once artifact storage status is settled.

Recommended steps:

1. Create `test_run_id` and manifest; record commit, image digest, config revision, topology, workload, and fault plan.
2. Start log/metric/trace collectors; verify heartbeats and write permissions.
3. Run tests; stamp phases and fault events with timestamps and IDs.
4. Capture test results, exit codes, SLI/SLO, RTO/RPO, and data reconciliation.
5. In an always-run post-step, flush/close exporters, export data, and collect runner logs.
6. Redact sensitive fields, check artifacts are non-empty, and generate summaries.
7. Generate artifact index/checksums and upload to durable storage.
8. Verify upload; record storage references and upload status in final status.
9. Compute pipeline status from both test results and artifact requirements while preserving component statuses.

## 14. Practical Example: Fault Injection Causing Test Failure

Suppose CI runs a scenario adding latency to Inventory Service. The runner drives checkout workload, the fault injector logs `fault_id`, services emit logs and traces, and collectors export metrics. During the fault window, p99 breaches the threshold; tests exit non-zero.

A well-designed pipeline still executes post-processing:

- Collect runner logs showing which assertion failed and the exit code.
- Collect fault-injector logs proving latency hit the right service for the right duration.
- Export metrics across baseline, fault, and recovery showing p99, error rate, retries, and queues.
- Save traces of slow requests and logs sharing `trace_id`/`test_run_id`.
- Save reconciliation outcomes confirming whether duplicate reservations or payments occurred.
- Record `test_result: FAIL`, `execution_status: COMPLETED`, `pipeline_status: FAILED`, and p99 breach reason.
- Generate checksums, upload the artifact bundle, and verify retrievability.

With successful upload, the failed run retains complete investigation evidence. If the collector dropped data preventing impact evaluation, final status must reflect `INCONCLUSIVE` or evidence limitations—never turn missing error visibility into `PASS`.

## 15. Sample Manifest and Final Status

The template below illustrates linking metadata, statuses, and artifacts. Field names can adapt to your CI schema while keeping semantics consistent.

```yaml
reliability_ci_artifact:
  test_run_id: reliability-run-20261210-0042
  pipeline:
    provider: approved-ci-provider
    pipeline_id: pipeline-reference
    job_id: job-reference
    attempt_id: attempt-01
  source:
    commit: approved-commit
    application_image_digest: approved-image-digest
    config_revision: approved-config-revision
  scenario:
    scenario_id: inventory-latency
    workload_profile: approved-workload
    fault_id: inventory-fault-01
  timestamps:
    started_at: approved-utc-timestamp
    fault_started_at: approved-utc-timestamp
    fault_ended_at: approved-utc-timestamp
    finished_at: approved-utc-timestamp
  result:
    test_result: FAIL
    execution_status: COMPLETED
    pipeline_status: FAILED
    exit_code: 1
    reason: approved-threshold-exceeded
  recovery:
    service_restored: true
    rto_result: PASS
    rpo_result: PASS
    reconciliation: PASS
  artifacts:
    - path: logs/test-runner.log
      sha256: checksum-value
    - path: metrics/summary.json
      sha256: checksum-value
    - path: timeline/recovery-timeline.json
      sha256: checksum-value
  upload:
    status: SUCCESS
    storage_reference: immutable-artifact-reference
    retention_class: approved-retention
```

Values above are illustrative placeholders. Keep credentials and sensitive data out of manifests. If a file was not produced, record status `missing` with reason in the artifact index rather than pretending the bundle is complete.

## 16. Verifying Artifact Completeness Before Job Exit

A final validation check should ask:

- Do manifest and final status exist for the exact `test_run_id`?
- Do runner, load-generator, and fault-injector logs exist if those components ran?
- Do metrics cover all baseline, fault, and recovery windows?
- Are the event timeline and recovery markers present?
- Is validation/reconciliation data present if required by the scenario?
- Does every file have valid size, readable format, and checksum?
- Does the artifact index accurately record missing files, empty files, and exporter errors?
- Is upload confirmed and the storage reference accessible under expected permissions?
- Does final status distinguish test result, execution status, and pipeline status?

Validation should not demand files irrelevant to a scenario. Instead, the manifest declares required artifacts per scenario: a simple timeout test might omit transaction reconciliation, whereas database failover tests mandate data evidence and RTO/RPO.

## 17. Common Mistakes

- **Saving only console logs.** Loses time-series metrics, traces, and data state needed to explain results.
- **Uploading only on test pass.** `FAIL` runs need evidence most.
- **Relying on `always` hooks without testing cancel/crash.** Abrupt runner loss skips post-processing.
- **Omitting a shared run ID.** Logs, metrics, and traces from different runs get mixed up.
- **Saving only dashboard screenshots.** Impossible to re-query data or recompute percentiles.
- **Letting upload overwrite test exit codes.** Confuses test outcome with artifact-handling status.
- **Skipping checksum or upload verification.** Files end up missing or corrupted despite reported upload completion.
- **Skipping redaction before saving.** Artifacts leak tokens, secrets, or personal data.
- **Overly short or missing retention rules.** Evidence disappears before investigation or regression comparisons.
- **Writing final status too early.** Marks `PASS` before data reconciliation or uploads finish.

Preserving logs, metrics, and final state as artifacts turns a reliability test run into auditable evidence. Every bundle needs a shared identifier, scenario-appropriate data, separated test/execution/pipeline statuses, checksums, access controls, and explicit retention. Above all, collection and upload must be engineered to survive test failures and interruptions so teams can triage defects, verify SLI/SLOs, measure recovery, and make decisions backed by retrievable data.
