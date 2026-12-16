# Recording Plans, Effective Configurations, and Identifiers for Each Test Run

## Lesson Objectives

A reliability test result is valuable only when the team can explain the exact conditions under which it was produced and trace back the corresponding evidence. A note like "ran fault injection under high load" is not enough to reproduce: you must know which plan was used, what the effective configuration was, which software versions were deployed, when the fault began, which dataset was used, and which logs/metrics/traces belong to that specific run.

Therefore, every test execution needs an archived plan, auditable configuration, and unique identifiers. Together, these form an *experiment record* enabling result comparisons, discrepancy investigations, and proof of post-incident recovery.

After this lesson, you will be able to:

- Distinguish an experiment plan, scenario definition, effective configuration, and an actual execution run.
- Design identifiers for experiments, scenarios, runs, and individual retry attempts.
- Archive plan versions, configurations, software, infrastructure, and input data to reproduce results.
- Record timestamps, fault parameters, background load, SLIs/SLOs, RTO/RPO, and mid-run changes.
- Correlate logs, metrics, traces, reconciliation results, and evidence files with the exact test run.
- Protect sensitive data and detect unplanned configuration drift.

## 1. Why Keep Records for Every Test Run?

In reliability testing, two runs can share the same name yet differ in reality. One uses a newer image, another uses different data; one has 4 replicas, the next drops to 3 due to autoscaling; one injects a fault for 2 minutes, the next for 5 minutes. Saving only the final outcome prevents knowing whether differences came from the system or test conditions.

Complete records enable:

- **Reproduction:** others can rebuild conditions and re-run the same scenario.
- **Comparison:** confirm whether two results share versions, workloads, configurations, and scope.
- **Traceability:** link an alert or data error back to the exact run, scenario, and operation ID.
- **Investigation:** know when a fault actually took effect, which settings were active, and what changed.
- **Recovery proof:** verify incident timestamps, functional stabilization points, data recovery points, and reconciliation evidence.
- **Auditing and handoff:** reviewers can understand data provenance without relying on the operator's memory.

Records should be created at planning time and updated via events throughout the run lifecycle. Recording details only after a test ends risks losing timestamps, actual settings, or deviations that occurred.

## 2. Distinguishing Objects to Archive

Never use a single ID for everything. One experiment can contain multiple scenarios, each scenario can run many times, and a single run can have multiple attempts due to retries or restarts.

| Object | Meaning | Example ID |
|---|---|---|
| Experiment | Overall research objective or question | `REL-EXP-2026-014` |
| Plan version | Locked version of the experiment plan | `REL-EXP-2026-014-P03` |
| Scenario | Specific scenario within the plan | `DEP-LATENCY-01` |
| Run | One execution of a scenario under defined conditions | `RUN-20261210-00127` |
| Attempt | One technical launch or retry within a run | `ATT-02` |
| Operation ID | One business operation tracked end to end | `order-test-000042` |
| Fault event ID | One event applying, modifying, or removing a fault | `FAULT-0003` |
| Artifact ID | One archived evidence file or bundle | `ART-TRACE-0008` |

These IDs are illustrative. Organizations can use UUIDs, ULIDs, or existing identification schemes as long as IDs are unique within defined scope, immutable, and queryable.

### 2.1. Experiment ID

An Experiment ID represents the overall study goal, such as "evaluate isolation when Inventory Service slows down." All scenarios and runs addressing that same question reference the same Experiment ID.

Do not create a new Experiment ID just because a run failed or needed a retry. If the study goal remains unchanged, reuse the Experiment ID and generate new Run/Attempt IDs. When the goal, scope, or hypothesis changes materially, create a new experiment or a new plan version per team conventions.

### 2.2. Scenario ID

A Scenario ID identifies a distinct scenario covering initial state, fault, load, duration, trigger, and evaluation criteria. For example, `DEP-LATENCY-01` might represent adding latency to a dependency; `DEP-ERROR-RATE-02` might represent failing a percentage of dependency requests.

When changing a scenario's goal or structure, bump its version or create a new Scenario ID. Never silently overwrite an old scenario while keeping the old ID, as prior reports will no longer match actual executed conditions.

### 2.3. Run ID and Attempt ID

A Run ID represents one specific execution with a given effective configuration, environment, and time window. If re-running, generate a new Run ID so two runs never overwrite each other.

Attempt ID is used when a run undergoes multiple technical launches, e.g., the runner disconnected and restarted. Define clearly when an attempt continues the same run versus when a new Run ID is mandatory. If initial state or data changed, creating a new Run ID is generally required to avoid mixing non-equivalent conditions.

### 2.4. Operation ID and Fault Event ID

Operation IDs trace a business operation across services, messages, and retries. Include this ID in logs or traces across observable components. Avoid using real personal data as correlation IDs; use non-identifying test IDs.

Fault Event IDs identify individual fault actions: applying a fault, changing intensity, pausing, removing, or rolling back. When a run includes multiple fault events, record each ID and timestamp separately to isolate each event's impact.

## 3. Archiving Experiment Plans and Versions

Plans describe goals, scope, hypotheses, test conditions, and evaluation methods. Lock the plan into an immutable version before starting a run.

### 3.1. Minimum Plan Contents

| Information Group | Required Content |
|---|---|
| Identification | Experiment ID, title, owner, creation date, plan version |
| Objectives | Research question, hypothesis, and risks to verify |
| Scope | Services, dependencies, endpoints, tenants, zones, and environment |
| Scenario | Scenario ID, fault type, injection point, intensity, duration, trigger |
| Workload | Request rate, concurrency, operation ratios, data, and run duration |
| Control variables | Versions, replica counts, resources, caches, configs, and baseline conditions |
| Metrics | Availability, latency, throughput, saturation, correctness/consistency |
| Targets | Agreed SLIs/SLOs, error budgets, or test thresholds |
| Recovery | RTO, RPO, fault removal steps, backlog drain, and data reconciliation |
| Safety | Blast radius, stop conditions, responsible personnel, and recovery plans |
| Evidence | Logs, metrics, traces, reports, snapshots, and artifact storage locations |

### 3.2. Immutable Plan Versions After Start

Once a run starts, store a reference to the exact plan version used. If bugs require editing the plan, create a new version and use it for subsequent runs. Never overwrite an old version to "tidy up" records.

Each plan revision should document:

- Prior version and new version.
- Editor and modification timestamp.
- Reason for change.
- Affected scenarios or criteria.
- Which runs used the old version and which used the new version.

Completed run results must always point to the actual plan version active at execution time, even if the plan is later updated.

### 3.3. Distinguishing Planned vs. Actual

Plans capture expected conditions (*planned*). Run records must capture actual conditions (*actual*). For example, the plan asked for 4 replicas, yet autoscaling kept only 3 replicas during the fault window; never report results as if 4 replicas were present.

Whenever planned differs from actual, record the deviation, discovery time, expected impact, and decision to continue, stop, or invalidate the run. Never alter the plan retroactively to make planned match actual after results arrive.

## 4. Capturing Effective Configuration of a Run

*Effective configuration* is the actual set of values applied during execution after merging defaults, config files, environment variables, runner flags, feature flags, and environment overrides.

Saving only source repository config files is often insufficient. For example, repo config specifies a 2-second timeout, while a test environment variable overrides it to 1 second. Records must reveal the final values the application actually used.

### 4.1. Configuration Groups to Record

- **Application:** image tag/digest, commit SHA, build number, feature flags, and schema version.
- **Infrastructure:** cluster, region, zone, node class, replica count, CPU/memory limits, and autoscaling policy.
- **Dependencies:** logical endpoints, timeouts, deadlines, retries, circuit breakers, pools, and quotas.
- **Workload:** request rate, concurrency, mix, payload size, seed, and duration.
- **Fault injection:** fault type, target, intensity, duration, trigger, event ID, and active status.
- **Data:** dataset version, snapshot ID, schema version, generation method, and initial state.
- **Observability:** agent versions, sampling rates, metric labels, and log/trace configs.

You do not need to copy all infrastructure configs inline if immutable artifact references exist. However, the run record must hold identifiers and versions sufficient to retrieve that exact configuration.

### 4.2. Config Hashing and Drift Detection

Canonicalize effective configuration and compute a hash to identify its contents. Hashes detect whether two runs had differing configs or whether a file changed, though they do not replace storing readable configs and explanatory metadata.

Example record snippet:

```yaml
configuration:
  source_revision: "git:4a2f8c1"
  application_image: "registry.example/order-api@sha256:..."
  deployment_manifest: "artifact://rel-exp-014/deployment.yaml"
  effective_config: "artifact://rel-exp-014/effective-config-redacted.yaml"
  effective_config_sha256: "<sha256-value>"
  environment_snapshot: "artifact://rel-exp-014/environment.json"
```

Values above illustrate referencing patterns. Never write tokens, passwords, private keys, cookies, or secrets into reports, logs, or artifacts. To identify secret versions, store only reference IDs or version IDs that never expose secret values.

### 4.3. Recording Mid-Run Changes

Some systems perform autoscaling, credential rotation, feature flag toggles, or dynamic config updates. Record such changes as timestamped events with before/after values and change sources. If continuous capture is impossible, take snapshots at least at run start, major fault milestones, and run end.

If configuration changes unexpectedly mid-run in ways affecting response variables, flag the run as having a deviation or mark it invalid per rules. Never merge phases with differing configurations into one aggregate outcome unless impacts can be explained.

## 5. Recording Environment, Versions, and Input Data

To reproduce results, you must know which software and environment produced them.

### 5.1. Software Versions

Record commit SHA or revision, build ID, image digest, dependency lockfiles, or key package versions. Mutable tags like `latest` can point to different contents later and are insufficient as immutable identifiers.

For multi-service systems, save every component's version in the run manifest. A test might run a new Order Service against an older Inventory Service; recording only the primary service's version fails to describe the full system.

### 5.2. Infrastructure and Environment Versions

Record environment name, cluster/region/zone, replica counts, resource classes, network policies, service meshes, or platform versions affecting outcomes. In shared environments, include observed competing load or resource constraints.

Avoid exposing sensitive infrastructure identifiers in widely shared documents. Use appropriate internal references and enforce access controls per team policy.

### 5.3. Dataset and Initial State

Record dataset ID or snapshot ID, schema version, record counts, data generation method, generation seed, and key conditions like warm/cold cache. If data mutates during testing, save suitable checkpoints or sequence markers.

For consistency testing, specify the reference transaction set and before/after reconciliation method. Avoid vague descriptions like "test data" when the team cannot identify the exact dataset used.

### 5.4. Random Seeds

Workload generators, fault schedulers, or synthetic data may use random numbers. Recording seeds helps regenerate input sequences in tools supporting deterministic seeds. However, identical seeds do not guarantee distributed systems replay the exact same event ordering if schedulers, networks, or wall-clock timing vary. Record seeds alongside tool versions and relevant runtime conditions.

## 6. Designing Run Lifecycle and States

A run needs a clear lifecycle so observers know whether it is preparing, executing, recovering, or finished.

| State | Meaning | Transition Evidence |
|---|---|---|
| `PLANNED` | Plan and scenario exist | Experiment ID, plan version |
| `PREPARING` | Checking environment, data, and telemetry | Preflight result, baseline readiness |
| `READY` | Start conditions met | Config snapshot, environment check |
| `RUNNING` | Executing workload or fault | Run ID, start timestamp, active scenario |
| `RECOVERING` | Fault removed and verifying recovery | Fault release event, recovery checks |
| `COMPLETED` | Run finished with full evidence archived | End timestamp, artifact manifest, outcome |
| `ABORTED` | Stopped per safety conditions or operational decision | Stop reason, action taken |
| `INVALID` | Actual conditions failed plan or critical evidence missing | Deviation record, invalidation reason |
| `FAILED` | Tool or system failed to finish run as defined | Error details, partial artifacts |

State names can vary across tools. What matters is defining states, transition conditions, and required data per phase. Never mark `COMPLETED` merely because the workload generator stopped; recovery verification and artifact archiving must also finish.

### 6.1. Failed Runs and Re-Runs

If the runner fails before fault injection occurs, mark the run `FAILED` or `ABORTED` per convention. Once a fault has been applied and the system impacted, never delete the run merely because outcomes look unfavorable. Save partial data, log the reason, and create a new Run ID when re-running.

If only one telemetry collector failed, mark the missing evidence source explicitly. Never infer outcomes from remaining data when essential metrics for acceptance criteria are absent.

### 6.2. Timing and Clock Synchronization

Store timestamps in UTC using a consistent format, such as ISO 8601 with a `Z` suffix. Record both wall-clock timestamps and monotonic-clock durations when measuring intervals, since system wall clocks can jump mid-run.

Milestones should include:

- Preparation start and baseline completion.
- Workload start.
- Fault request, activation, intensity changes, and removal.
- Detection, failover, and stable functional restoration.
- Backlog return to threshold and data reconciliation completion.
- Run end and artifact manifest lock.

When multiple hosts have clock skew, record time-sync details or estimated offsets so event order is not misinterpreted.

## 7. Linking Logs, Metrics, Traces, and Artifacts to Run ID

Every piece of evidence must trace back to the right run. A common pattern adds Experiment ID, Scenario ID, and Run ID to metadata or telemetry labels. For individual requests, attach Trace ID and Operation ID where applicable.

### 7.1. Logs

Logs should include timestamp, service, environment, Run ID, Scenario ID, operation/correlation ID, and event type. For fault events, log target, intensity, activation time, and confirmation result.

Do not embed entire configs or sensitive data into logs. Reference artifacts instead and store logs under proper access controls.

### 7.2. Metrics

Metrics can carry run/scenario labels provided cardinality is controlled. Avoid attaching unique Run IDs to every long-lived metric if your metrics backend cannot handle high cardinality. Instead, query by time range and link dashboard or query snapshots in the artifact manifest.

Key metrics include:

- Time-based and request-based availability.
- p50/p95/p99 latency and timeout rates.
- Request rate, completed throughput, and in-flight requests.
- CPU, memory, worker/connection pools, and queue depth/age.
- Retry rate, circuit breaker state, replication lag, and dead-letter count.
- Missing/duplicate transaction counts, convergence time, and reconciliation outcomes.

### 7.3. Distributed Traces

Traces must link spans of an operation across dependencies. Save sample Trace IDs or reference queries alongside Run ID. Document sampling rates, because sampled traces may omit individual requests; never conclude zero errors occurred just because a specific trace was not sampled.

### 7.4. Artifact Manifest

An artifact manifest lists files and data sources belonging to one run. Example:

```yaml
run_id: RUN-20261210-00127
experiment_id: REL-EXP-2026-014
scenario_id: DEP-LATENCY-01
artifacts:
  - id: ART-PLAN-0001
    type: plan
    uri: artifact://REL-EXP-2026-014/plan-v3.yaml
    sha256: "<sha256-value>"
  - id: ART-CONFIG-0002
    type: effective-config
    uri: artifact://REL-EXP-2026-014/RUN-20261210-00127/config-redacted.yaml
    sha256: "<sha256-value>"
  - id: ART-METRICS-0003
    type: metrics-export
    uri: artifact://REL-EXP-2026-014/RUN-20261210-00127/metrics.json
    sha256: "<sha256-value>"
  - id: ART-TRACE-0004
    type: trace-query
    uri: "observability://traces?run_id=RUN-20261210-00127"
```

Paths and hashes above are illustrative. Use actual URIs or IDs from your organization's artifact store. Hashes verify file integrity after archival or handoff.

## 8. Record of a Reliability Test Run

A run manifest connects plan, configuration, environment, fault events, metrics, and outcomes. Use YAML or JSON depending on tooling; what matters is an agreed, automatically validatable schema.

### 8.1. Example Run Manifest

```yaml
experiment:
  id: REL-EXP-2026-014
  title: Order service dependency reliability
  plan_version: 3
  owner: reliability-test-team
scenario:
  id: DEP-LATENCY-01
  version: 2
  objective: Verify isolation when inventory dependency slows
run:
  id: RUN-20261210-00127
  attempt_id: ATT-01
  status: COMPLETED
  started_at: "2026-12-10T02:00:00Z"
  ended_at: "2026-12-10T02:18:30Z"
environment:
  name: isolated-test
  region: test-region-a
  deployment_revision: "git:4a2f8c1"
  services:
    order_api: "registry/order-api@sha256:<digest>"
    inventory_api: "registry/inventory-api@sha256:<digest>"
configuration:
  effective_config_ref: artifact://REL-EXP-2026-014/RUN-20261210-00127/config.yaml
  effective_config_sha256: "<sha256-value>"
  dataset_snapshot: DATASET-ORDERS-2026-12-09-01
  workload_seed: 481516
workload:
  request_rate: 200
  request_rate_unit: requests_per_second
  concurrency: 100
  duration_seconds: 600
fault_events:
  - id: FAULT-0003
    type: added_latency
    target: inventory-service
    intensity: 800ms
    triggered_at: "2026-12-10T02:05:00Z"
    released_at: "2026-12-10T02:10:00Z"
results:
  availability_request: 99.92
  latency_p95_ms: 420
  latency_p99_ms: 780
  completed_throughput_rps: 194
  duplicate_operations: 0
recovery:
  rto_seconds: 210
  rpo_seconds: 0
  backlog_reconciled: true
  end_to_end_verified: true
artifacts_manifest: artifact://REL-EXP-2026-014/RUN-20261210-00127/manifest.yaml
```

Values above are synthetic examples illustrating structure, not real system measurements or recommended thresholds. In real records, SLI values must accompany definitions, measurement windows, numerators/denominators, and measurement sources; RTO/RPO must accompany reference milestones and calculation rules.

### 8.2. Never Confuse Planned Data with Measured Outcomes

Manifests should separate `planned` and `actual` sections whenever deviations exist. For example, `planned_request_rate` is expected load; `actual_request_rate` is observed load. Storing only a single field can mislead readers into thinking the system withstood target load when the generator actually sent only half.

Similarly, separate configured faults from confirmed active faults; planned fault duration from observed impact duration; and target RTO from actual measured RTO.

## 9. Recording SLI/SLO and Recovery Evidence

### 9.1. Availability and Latency

Record SLI formulas, measurement windows, denominators, and exclusion rules. For request-based availability, define valid requests and business success conditions. For time-based availability, store probe sources and sampling resolution.

Latency should record percentiles, units, and request scope. Never store only a single mean when test goals involve tail latency.

### 9.2. Faults and Failover

Every fault event needs an ID, target, intensity, trigger, request timestamp, effective timestamp, and removal timestamp. For failover, record source replica/zone, target replica/zone, detection time, traffic shift time, and end-to-end steady operation time.

### 9.3. RTO and RPO

- **RTO (Recovery Time Objective):** maximum duration the business tolerates for functionality restoration.
- **RPO (Recovery Point Objective):** maximum data-loss interval tolerable, based on valid recovery data points.

Records must store target and actual RTO/RPO separately. For RTO, record incident start and stable end-to-end restoration milestones. For RPO, record the latest fully recovered timestamp or sequence relative to the reference milestone.

### 9.4. Data Consistency

Bind reconciliation results to Run ID and Operation ID. Store issued, committed, published, consumed, and completed operation counts; missing/duplicate record counts; dead-letter message counts; convergence duration; and replay rules. Never archive personal data or sensitive payloads when test IDs and aggregate outcomes suffice.

## 10. Organizing Storage and Record Lookup

A consistent directory layout or artifact repository makes finding all data for an experiment and each run fast. Example:

```text
reliability-experiments/
  REL-EXP-2026-014/
    plan/
      plan-v1.yaml
      plan-v2.yaml
      plan-v3.yaml
    scenarios/
      DEP-LATENCY-01-v2.yaml
    runs/
      RUN-20261210-00127/
        run-manifest.yaml
        effective-config-redacted.yaml
        environment-snapshot.json
        fault-events.jsonl
        metrics/
          availability.json
          latency.json
          saturation.json
        traces/
          trace-query.txt
        logs/
          log-query.txt
        reconciliation/
          data-check.json
        reports/
          result.md
        artifacts-manifest.yaml
```

This layout illustrates organization, not mandatory exact paths. When using object storage or artifact registries, organize by Experiment ID/Run ID prefixes instead of folders. Ensure access controls, retention, and auditability align with organizational policy.

### 10.1. Naming Rules

- Use human-readable IDs unique within defined scope.
- Never embed usernames, emails, phone numbers, or secrets in IDs.
- Use a consistent timestamp format and timezone.
- Never reuse a Run ID for a different execution.
- Keep IDs consistent across reports, dashboards, traces, and artifacts.
- Version the manifest schema so tools can parse historical records.

### 10.2. Retention and Access Control

Not every artifact requires indefinite storage. Set retention based on investigative value, audit requirements, storage size, and data policies. Logs/traces may contain sensitive data, requiring access controls, masking, and expiration policies.

Upon expiration, delete via governed processes and retain minimal metadata if allowed by policy. Never copy artifacts to broadly shared locations merely for convenience if those locations lack matching permissions.

## 11. Operational Workflow for a Test Run

### Before Execution

1. Create or select Experiment ID and lock plan version.
2. Select Scenario ID and scenario version.
3. Generate unique Run ID and record owner, environment, and scheduled time.
4. Verify software versions, infrastructure, dataset, seed, and effective configuration.
5. Confirm telemetry, correlation IDs, stop conditions, and fault removal steps.
6. Run baseline and save reference outcomes.

### During Execution

1. Record timestamps for workload start and every fault event.
2. Confirm the fault took effect on the intended target.
3. Save actual configuration and runtime changes.
4. Correlate metrics, logs, traces, and operation IDs with Run ID.
5. Record deviations, stop conditions, or abort decisions immediately upon occurrence.

### After Execution

1. Remove faults and transition the run to recovery state.
2. Verify end-to-end functionality and dependency states.
3. Monitor backlogs, replication lag, and circuit breakers until stable.
4. Reconcile data and compute RTO/RPO per defined milestones.
5. Finalize results, artifact manifest, hashes, and run status.
6. Generate a new Run ID if re-running; keep prior records for comparison.

## 12. Example: Investigating a Non-Reproducible Result

Suppose two runs of the same scenario yield different results: the first reports p99 at 500 ms, while the second reports p99 at 1,400 ms despite both stating "Inventory latency +300 ms."

The team compares run records:

| Property | Run A | Run B | Potential Impact |
|---|---|---|---|
| Application image | Digest A | Digest B | Logic or dependency client changed |
| Worker count | 8 | 4 | Lower processing capacity |
| Actual request rate | 150 req/s | 260 req/s | Differing load |
| Dataset snapshot | DS-01 | DS-02 | Differing data size/distribution |
| Retry policy | 1 retry | 3 retries | Potentially higher load amplification |
| Fault intensity | +300 ms | +300 ms | Same fault setting under different overall conditions |

Run B is not an equivalent repetition of Run A. Because effective configurations and actual workloads were archived, the team identifies specific discrepancies to check rather than assuming the system varies randomly. To compare identical conditions, launch a new run with standardized configuration and explicitly record controlled variables.

## 13. Common Mistakes

- **Using Scenario name as Run ID:** multiple executions overwrite or mix data together.
- **Not saving plan version:** impossible to know which criteria governed execution time.
- **Saving only raw repo config files:** misses overrides from environment variables, feature flags, or runners.
- **Using mutable tags like `latest`:** cannot pinpoint the exact image executed.
- **Not separating planned from actual:** assuming target load or fault was reached when actual fell short.
- **Omitting fault event timestamps:** prevents linking impact to fault injection time.
- **Merging retries into one run without recording attempts:** obscures intermediate states and incomplete data.
- **Putting secrets into artifacts:** exposes sensitive credentials and complicates backups.
- **Tagging every metric with Run ID without checking cardinality:** can overload the metrics system.
- **Saving only dashboard screenshots:** loses queryability and time-series re-analysis.
- **Marking complete when workload stops:** skips recovery, backlog drain, and data reconciliation.
- **Re-running under the same Run ID:** erases history and mixes old and new results.

## 14. Completion Checklist

- [ ] Experiment ID, plan version, and Scenario ID clearly defined.
- [ ] Each execution carries a unique Run ID; attempts logged separately when needed.
- [ ] Operation ID and Fault Event ID connect business flows to fault events.
- [ ] Plan locked and never overwritten after run start.
- [ ] Effective configuration, hashes, application versions, and environment archived.
- [ ] Dataset/snapshot, schema version, seed, and initial state recorded.
- [ ] Planned separated from actual with all material deviations logged.
- [ ] Timestamps use consistent formatting and cover fault/recovery milestones.
- [ ] Logs, metrics, traces, and artifacts trace cleanly back to the exact Run ID.
- [ ] Secrets stripped or referenced safely; artifact permissions enforced.
- [ ] SLIs/SLOs, reconciliation results, RTO/RPO, and stop conditions saved.
- [ ] Run finalized only after recovery verification and artifact manifest completion.

Archiving plans, effective configurations, and unique identifiers for every test run makes reliability test results traceable and reproducible. When all logs, metrics, traces, fault events, and recovery evidence link to the exact Run ID, teams can compare runs fairly, investigate discrepancies, and prove the system recovered properly in both functionality and data.
