# Managing Topology, Workloads, and Fault Scenarios via Versioned Configuration

## Lesson Scope

This lesson belongs to module `VALIDATION_TESTING_TYPE_RELIABILITY_TEST` — reliability testing. Its focus is describing environments, loads, and faults using versioned configuration so that a test can be reviewed, reproduced, re-run, and compared across releases.

A reliability test typically comprises multiple components: service cluster topology, external dependencies, test data, workload, fault-injection policies, recovery criteria, and measurement criteria. If these details are scattered across shell commands, dashboards, environment variables, or manual steps, testing teams cannot tell exactly which configuration a run used. When results differ, they also struggle to distinguish software changes from environment changes.

Versioned configuration turns those elements into inspectable, traceable inputs. Every run must link back to the config version, workload version, fault-scenario version, service image or build, baseline data, and measured results. This allows teams to verify SLI/SLOs, long-running soak behavior, fault injection, failover, and post-incident recovery through a single consistent process.

After this lesson, learners will be able to:

- Model topology, dependency relationships, and tested resource scope.
- Describe workloads with arrival rates, distributions, durations, and stop conditions.
- Define fault scenarios with explicit ordering, timing, blast radius, and recovery steps.
- Manage config changes with versioning, reviews, validation, and immutable history.
- Create reproducible test runs traceable to all inputs.
- Evaluate results against invariants, SLI/SLO, RTO/RPO, and recovery evidence.

## 1. Why Use Versioned Configuration?

A test result is meaningful only when the exact conditions that produced it are known. For example, two runs of the same build can yield different failover times because the first had three replicas and the second had two; the first ramped workload smoothly while the second created bursts; or the first severed one network link while the second accidentally severed the management plane as well.

If configuration is not stored alongside results, the report says only "failover took 18 seconds" without answering:

- What topology did the service run on, and how many replicas existed?
- What versions of quorum, timeout, and retry settings were active?
- How many clients did the workload have, how did it ramp, and what was the request mix?
- When did the fault start, which nodes or dependencies were hit, and for how long?
- Was recovery judged by a health check or by successful business operations?
- What data was verified before the fault and reconciled after recovery?
- Which build, image, dataset, and scenario version produced the result?

Versioned configuration makes every run a reconstructible experiment. It also enables pre-run change reviews, early detection of invalid configs, and evidence-based comparisons between two versions.

A practical rule: a test run must reference an immutable configuration snapshot. If a config file is edited after a run, historical results must still point to the old content or the content digest of that snapshot.

## 2. Three Primary Configuration Layers

Configuration should be separated into three layers with clear responsibilities.

### 2.1. Topology

Topology describes components and communication paths in the test environment:

- Services, nodes, replicas, shards, zones, or regions.
- Role of each component: leader, follower, worker, consumer, gateway, or storage.
- Communication paths and dependencies: databases, caches, message brokers, DNS, partner APIs.
- Resource limits: CPU, memory, connection pools, quotas, or storage capacity.
- Failure boundaries: nodes, processes, containers, hosts, zones, network links, or dependencies.
- Recovery policies: restart, reschedule, rejoin, rebuild replica, or restore data.

Topology must explicitly specify the targets fault injection is allowed to affect. For instance, "partition node A" is underspecified without stating which links are partitioned, unidirectional vs. bidirectional, whether storage paths stay open, and whether management channels stay intact.

### 2.2. Workload

Workload describes load generation and observable data characteristics:

- Business operation types and relative weights.
- Number of concurrent clients or workers.
- Request rates, ramp-up, ramp-down, and bursts.
- Payload distributions, request/response sizes, and key access patterns.
- Run duration, iteration counts, and termination conditions.
- Data templates, data generation seeds, and operation ID generation.
- Retries, timeouts, think time, and error handling behavior.

Workloads must represent realistic behavior and be reproducible. If a workload uses randomized data, record the seed and generation algorithm; if it replays captured traces, record the trace version and PII-anonymization rules.

### 2.3. Fault Scenario

Fault scenario describes the incident injected into the environment:

- Fault type: packet loss, delay, partition, process pause, process crash, dependency timeout, quota exhaustion, or storage slowdown.
- Target object and blast-radius scope.
- Start conditions: relative time, metric threshold, or workload state.
- Duration, intensity, and direction of impact.
- Ordering across faults when multiple steps exist.
- Stop conditions and fault-removal procedure.
- Recovery conditions and pass/fail criteria.

A fault scenario must specify both fault injection and fault termination. A scenario stating only "disconnect network" without heal or cleanup steps can leave the environment in an undefined state, corrupting subsequent runs.

| Layer | Question Answered | Example |
|---|---|---|
| Topology | Which components connect to which? | 3 consensus nodes, 1 database, 1 broker |
| Workload | What is the system doing and at what intensity? | 250 requests/second, 70% reads, 30% writes |
| Fault scenario | What fault is injected, where, and for how long? | 300 ms delay on link between leader and one follower for 90 seconds |

The three layers can live in separate files for reusability, but a single test run must pin the exact versions of all three.

## 3. Designing Configuration Structure

The structure should be clear enough for human review and machine validation. Example directory layout for a test suite:

    reliability-suite/
      suite.yml
      topology/
        consensus-three-node.yml
        dependency-chain.yml
      workload/
        steady-mixed-traffic.yml
        burst-and-recovery.yml
      faults/
        leader-network-partition.yml
        dependency-latency.yml
        storage-overload.yml
      schemas/
        suite.schema.json
        topology.schema.json
        workload.schema.json
        fault.schema.json
      baselines/
        service-slo.yml
      README.md

`suite.yml` is the manifest linking all parts:

    apiVersion: reliability.test/v1
    kind: TestSuite
    metadata:
      name: consensus-failover-under-load
      version: 3.2.0
      owner: reliability-team
    spec:
      topology: topology/consensus-three-node.yml
      workload: workload/steady-mixed-traffic.yml
      faults:
        - faults/leader-network-partition.yml
      slo: baselines/service-slo.yml
      duration: 45m
      cleanupPolicy: always

This is an illustrative organization example; actual field names and schemas must conform to the real runner. Avoid mixing topology definitions, workload parameters, credentials, arbitrary shell commands, and uncontrolled cleanup logic in one file.

Sample topology:

    apiVersion: reliability.test/v1
    kind: Topology
    metadata:
      name: consensus-three-node
      version: 2.1.0
    spec:
      nodes:
        - id: node-a
          role: voter
          zone: zone-a
          resources:
            cpu: 2
            memoryMiB: 4096
        - id: node-b
          role: voter
          zone: zone-b
          resources:
            cpu: 2
            memoryMiB: 4096
        - id: node-c
          role: voter
          zone: zone-c
          resources:
            cpu: 2
            memoryMiB: 4096
      services:
        - id: consensus
          replicas: 3
          members: [node-a, node-b, node-c]
        - id: database
          replicas: 1
          durable: true
      links:
        - from: consensus
          to: database
          protocol: tcp
          purpose: commit

Topology must reflect actual dependencies. If gateways, workers, and databases use distinct communication paths, the model must represent all of them so fault scenarios do not accidentally miss a write path.

## 4. Versioning Rules and Change Management

### 4.1. Configuration Versioning

Every configuration should have an identifier and version. Semantic versioning works well if the team defines clear meanings:

- Major: incompatible change to schema or prior interpretation.
- Minor: adds optional capabilities or fields that older runners can safely ignore.
- Patch: edits descriptions or values that do not alter config semantics per team policy.

Do not bump versions mechanically. Changing replica counts, network partitions, load rates, or timeouts can significantly alter test outcomes; they must produce a new traceable config version.

In addition to human-assigned versions, compute a content digest of the canonicalized content. Digests catch cases where a file was modified without bumping its version. When referencing multiple files, the manifest must lock the digest of each constituent file or the digest of a sealed bundle.

### 4.2. Immutable Configuration per Run

When the runner creates a test run, it should:

1. Resolve the manifest and all references.
2. Validate versions and schemas.
3. Save a snapshot of the resolved content.
4. Compute digests for the snapshot and related artifacts.
5. Generate a unique run ID.
6. Execute strictly against that snapshot.
7. Attach the run ID and digests to logs, metrics, traces, and reports.

Never reload a mutable "latest" config branch mid-run. If a file changes while the test runs, early and late phases may use different parameters without any audit trail.

### 4.3. Change Review and Approval

A configuration change can be as risky as a code change. Review workflows should check:

- Affected resource scope and target environments.
- Whether faults could sever management connectivity or destroy data.
- Whether workload exceeds allocated resource limits and quotas.
- Whether duration and stop conditions are reasonable.
- Whether cleanup can run even if the runner fails mid-run.
- Whether the change invalidates SLI/SLO baselines or RTO/RPO measurement.
- Whether results remain comparable to prior baselines or require a new baseline.

Every change must have an owner, rationale, review, and commit history. Configurations used in reports must be stored by immutable commit or artifact ID.

## 5. Schema Validation and Semantic Checks

YAML/JSON syntax checks verify only that a file parses. They do not prove operational validity.

There should be at least three layers of validation:

**Syntax layer:** file parses cleanly, data types are valid, no duplicate keys or malformed structures.

**Schema layer:** required fields are present; enums, types, bounds, and reference structures match. For example, durations must be positive, replicas must be positive integers, and fault types must belong to the runner's supported set.

**Semantic layer:** combined values make operational sense. For example:

- Fault targets must exist in the topology.
- Partitions must reference valid links or node groups.
- Workloads must target services with endpoints defined in topology.
- Total clients and load rates stay within declared quotas.
- Fault duration does not exceed test duration.
- Heal conditions exist and are executable.
- SLOs specify units, measurement windows, and calculation criteria.
- RTO/RPO specify start markers, end markers, and measurement data sources.

An example validation error should pinpoint exact field paths:

    ERROR faults[0].target:
      target "node-z" does not exist in topology.nodes
    ERROR faults[0].duration:
      20m exceeds suite.maxFaultDuration of 10m
    ERROR workload.rate:
      1200 requests/second exceeds declared test quota of 800

Error messages should help authors locate the exact field and understand how to fix it. Runners must not silently replace invalid values with defaults, as that makes results diverge from the reviewed configuration.

## 6. Describing Reproducible Workloads

Workloads should distinguish steady load, ramp load, burst, soak, and recovery load. Each answers a different question.

- **Steady load:** does the system hold SLI/SLO under stable traffic?
- **Ramp load:** where are scaling capacity and saturation thresholds?
- **Burst:** how does the system react to sudden traffic spikes?
- **Soak/long-running:** are there resource leaks, growing backlogs, or degradation over time?
- **Recovery load:** after failover, does the system drain backlogs and return to stability?

A workload must declare at minimum:

- Concurrent client count or arrival-rate model.
- Read/write ratio and request-type distribution.
- Ramp-up, steady, burst, and ramp-down durations.
- Payload sizes, key distributions, and datasets.
- Timeouts, retries, and backoff.
- Seed or trace version to reproduce data.
- Stop conditions on errors or safety-threshold breaches.

Mixed workload example:

    apiVersion: reliability.test/v1
    kind: Workload
    metadata:
      name: steady-mixed-traffic
      version: 1.4.0
    spec:
      target: order-api
      arrivalRate:
        unit: requestsPerSecond
        phases:
          - duration: 5m
            rate: 50
          - duration: 30m
            rate: 250
          - duration: 5m
            rate: 50
      mix:
        - operation: read
          weight: 70
        - operation: write
          weight: 30
      data:
        dataset: orders-small-v5
        seed: 48152
      client:
        timeout: 2s
        retry:
          maxAttempts: 2
          backoff: exponential

If a runner uses a virtual-user model instead of arrival rate, explicitly declare user count, think time, and distribution. Do not directly compare results between the two load models without converting and explaining the differences.

Workloads for recovery testing must retain operation IDs and per-operation outcomes. This separates requests sent, acknowledged, timed out (yet possibly committed), and rejected. That data drives consistency and RPO reconciliation.

## 7. Structuring Fault Scenarios

A solid fault scenario contains:

1. Preconditions: topology and state required before starting.
2. Trigger: condition activating the fault.
3. Target: affected component, link, or dependency.
4. Action: fault type and intensity parameters.
5. Duration: active period or end condition.
6. Observation: metrics/logs/traces to monitor.
7. Recovery: how to heal the fault and restore components.
8. Assertions: invariants and SLOs that must hold.
9. Cleanup: teardown actions regardless of pass, fail, or runner interruption.

Example leader partition scenario:

    apiVersion: reliability.test/v1
    kind: FaultScenario
    metadata:
      name: leader-network-partition
      version: 2.0.0
    spec:
      preconditions:
        leaderCount: 1
        workloadState: steady
      target:
        component: node-a
        links:
          - node-a-to-node-b
          - node-a-to-node-c
      action:
        type: networkPartition
        direction: bidirectional
      trigger:
        after: 10m
      duration: 90s
      recovery:
        action: healPartition
        verify:
          - nodeRejoined
          - replicationCaughtUp
      assertions:
        - noStaleWriteAccepted
        - acknowledgedWritesPreserved
        - rtoWithinObjective

Scenarios must explicitly list which links are severed. If the goal is simulating a leader isolated from quorum while still able to reach storage, the config must keep that storage path intact. If the fault accidentally severs the storage link too, the test fails to verify whether the sink rejects writes from the stale leader.

### 7.1. Single Faults and Compound Faults

Start with single faults to establish baseline responses. Only then combine multiple faults in an intentional sequence, such as:

- Increasing dependency latency before triggering failover.
- Generating burst workload while restarting a replica.
- Partitioning the leader, electing a new leader, then slowing storage while the old node rejoins.
- Building a broker backlog, then recovering consumers under ongoing background load.

Each added fault must have its own hypothesis and invariant. Do not pile simultaneous faults together just to make a scenario "harder", as root causes and reproducibility quickly break down.

### 7.2. Trigger Conditions and Timing

Triggers can rely on relative time, service state, or metrics. State-based triggers reduce dependence on hardcoded startup times, but conditions must include timeouts to avoid waiting forever.

Example: partition the leader only after the workload reaches steady state and p95 latency stays within baseline for at least two minutes. If the condition is not met within the wait window, abort with a setup failure instead of injecting faults into an unhealthy state.

## 8. Safety During Fault Injection Execution

Fault injection can disrupt services or cause data loss. Runners must constrain scope and support emergency stops.

Principles to build into configs and runners:

- Permit targets only within explicitly declared test environments.
- Verify environment labels and resource identities before applying faults.
- Cap intensity, duration, target count, and concurrent faults.
- Enforce a global deadline on the test run.
- Provide a kill switch or abort command independent of the faulted system.
- Always run cleanup in `finally`/finalizer hooks or equivalents.
- Persist applied fault state so faults can be healed after runner restarts.
- Never place credentials, tokens, or secrets directly in config files.
- Disallow arbitrary host shell command fields without strict controls.
- Write audit logs capturing initiator, run ID, target, timestamp, and action.

If cleanup fails, mark the environment dirty and block subsequent runs on the same resources until state is verified. Never treat cleanup failures as harmless warnings.

## 9. Linking Configuration to SLI/SLO, RTO, and RPO

Configuration must specify not only faults, but also result evaluation criteria. Each assertion needs a metric, unit, time window, and threshold.

Illustrative baseline:

    apiVersion: reliability.test/v1
    kind: ReliabilityObjectives
    metadata:
      name: order-api-objectives
      version: 1.1.0
    spec:
      sli:
        availability:
          metric: successful_requests
          denominator: eligible_requests
          window: 5m
        latency:
          metric: request_duration
          percentile: 95
          unit: milliseconds
      slo:
        availability:
          minimum: 99.5
        latency:
          p95Maximum: 300
      recovery:
        rto:
          maximum: 120s
          start: faultInjected
          end: successfulBusinessProbe
        rpo:
          maximumLostAcknowledgedOperations: 0

Numbers illustrate representation format, not universal recommended thresholds. Real targets must come from system SLOs and recovery contracts.

Defining start and end markers is critical. For example, RTO might start at fault injection and end at the first successful valid business operation, though a system may also require backlog drain and stable replication. Ending measurement the instant a new leader is elected ignores data-plane recovery.

For RPO, configs should define how acknowledged operations are identified, such as operation IDs and commit records. A timed-out request did not necessarily fail; it may have committed while the response was lost. Measurements must reconcile ledgers and final state rather than counting only responses received.

Distinguish three assertion categories:

- Safety: no stale writes accepted, no dual-authority commits, no acknowledged data loss beyond RPO.
- Liveness: new leader elected, valid requests succeed again, backlog drains, old nodes rejoin.
- Performance: latency, throughput, and error rates meet SLO thresholds in defined windows.

A run passes only when mandatory assertions are evaluated individually. Passing availability cannot compensate for a violated consistency invariant.

## 10. Long-Running and Stability Testing

Soak configurations should explicitly declare:

- Duration and background load.
- Fault-injection cadence and rest intervals between cycles.
- Maximum number of failovers.
- Required stability window before starting the next fault.
- Cumulative metrics: memory, file descriptors, connections, queue depth, replication lag.
- Data sampling and log retention rules.
- Stop conditions upon invariant violations.

For example, a suite might run steady load for 6 hours and inject a small fault every 30 minutes. After each fault, the runner waits for the service to meet SLOs, reconciles operation IDs, verifies replication lag, and records tokens/terms. The next cycle starts only after recovery conditions pass.

Do not store only full-run averages. A system can have good average latency while backlogs or memory climb steadily. Store time series and percentiles broken down by phase: pre-fault, during fault, failover, recovery, and post-recovery steady state.

When a long-running test stops, the runner must record the final state of every fault, node, and workload generator. This ensures the next run does not accidentally inherit a degraded environment.

## 11. CI: Validating Configuration Before Running Tests

CI can validate configurations before provisioning resources or injecting faults. A typical pipeline:

    1. Checkout commit containing the test suite.
    2. Parse manifest and resolve references.
    3. Validate schemas and semantics.
    4. Check policies, quotas, targets, and secret references.
    5. Compute digests for the resolved configuration.
    6. Provision ephemeral environment and verify topology.
    7. Run fault-free smoke tests.
    8. Run baseline workload.
    9. Execute fault scenario.
    10. Heal fault and run recovery verification.
    11. Collect metrics, logs, traces, and data reconciliation.
    12. Evaluate assertions, generate report, and save artifacts.
    13. Clean up and verify clean environment.

Separate static checks from expensive execution. Parsing, schema validation, policies, and reference checks can run on every pull request. Multi-hour soak tests or heavy fault injection can run on schedules, integration branches, or pre-release gates.

CI results should record:

- Test suite commit SHA.
- Digests of manifest, topology, workload, fault, and objectives.
- Service build/image digest.
- Runner and fault-injector plugin versions.
- Environment ID, actual provisioned topology, and deviations from config.
- Run ID, timestamp, and initiator.
- Logs, metrics, traces, ledgers, and assertion reports.
- Cleanup status.

If a reference points to a mutable branch or tag, CI must resolve it to an immutable commit or digest before execution. Never record results as simply "used latest".

## 12. Detecting Configuration Drift

Configuration drift is the divergence between desired configuration and the actual environment. Drift destroys reproducibility even when repository files remain unchanged.

Examples:

- Topology declares three replicas, but the environment has only two.
- CPU limits differ from reviewed config.
- Leftover network policies remain from a previous run.
- Runner uses a different fault-injector version.
- A dependency points to a new endpoint.
- Timeouts or retries are overridden by environment variables outside the manifest.

Before running tests, the runner should inspect actual environment state and compare it with the resolved config. Every discrepancy must be classified:

- **Blocking drift:** changes impacting experiment validity; do not execute.
- **Allowed variance:** explicitly permitted and bounded differences; must be recorded in run metadata.
- **Informational drift:** does not impact the test but must still be stored for traceability.

Do not silently "auto-fix to match" without logging. If the runner re-provisions the environment, store both desired config and actual post-provision state.

## 13. Managing Data, Secrets, and Sensitive Information

Test configs often need endpoints, credential references, datasets, and environment metadata. Never commit secrets directly in YAML.

Instead:

- Use secret reference names or workload identities.
- Grant least-privilege permissions to runners and revoke after the run.
- Record secret reference versions for traceability, never secret values.
- Mask tokens, headers, personal data, and sensitive payloads from logs.
- Use synthetic or anonymized datasets.
- Store seeds and dataset versions for reproducibility without storing personal data.
- Apply retention policies to traces, logs, and records containing sensitive data.

If data mutates during a run, explicitly document reset, snapshot, and cleanup policies. Consistency tests must distinguish initial data, sent operations, committed operations, and post-recovery state.

## 14. Complete Example: Slow Dependency Under Steady Load

Objective: verify the API preserves SLOs and recovers when a dependency responds slowly.

**Topology**

- `order-api` has two replicas.
- `order-api` calls `inventory-service`.
- `inventory-service` uses a database.
- Metrics and tracing are collected at gateway, service, and database.

**Workload**

- 200 requests/second for 20 minutes.
- 60% reading order status, 40% creating or updating orders.
- Every write operation has an operation ID.
- Client timeout is 2 seconds; max one retry with backoff.
- Dataset uses a fixed seed.

**Fault**

- After 5 minutes of steady load, inject 500 ms latency on the `order-api` to `inventory-service` link.
- Hold the fault for 2 minutes.
- Then remove latency and observe recovery for at least 5 minutes.

**Assertions**

- p95 latency and error rate are evaluated against SLO.
- No operation ID produces duplicate side effects.
- Timeouts are not automatically treated as failed operations; final state must be reconciled.
- Backlogs or in-flight requests return to baseline after healing.
- Metrics and traces show fault start, heal time, and recovery time.
- RTO is computed from declared markers; RPO is checked from the acknowledged-operations ledger.

**Evidence**

- Manifests and digests of all three config layers.
- Run ID and `order-api` build digest.
- Fault-injection timeline.
- Latency, throughput, error rate, and dependency timeout metrics.
- Traces of succeeded, timed-out, and retried requests.
- Operation ID ledger before and after recovery.
- SLI/SLO and RTO/RPO evaluation report.

If the fault increases latency without triggering timeouts, that remains valid data for evaluating degradation. If the runner cannot prove the fault actually applied to the intended link, the run must be marked `INVALID` rather than concluding the service survived the fault.

## 15. Reading and Comparing Results Across Versions

When comparing two runs, lock or record every factor capable of altering outcomes:

| Factor | Evidence to Retain |
|---|---|
| Service build | Commit SHA and image digest |
| Test suite | Commit SHA and manifest digest |
| Topology | Version, digest, and actual topology |
| Workload | Version, digest, seed, or trace ID |
| Fault scenario | Version, digest, and execution timeline |
| Objectives | Version and SLI/SLO, RTO/RPO thresholds |
| Runner | Version, plugins, and runner config |
| Environment | Region/zone, quotas, resources, and drift |
| Dataset | Version, seed, snapshot, or data fixture |
| Result | Run ID, metrics, traces, ledger, and assertions |

If topology or workload changed between runs, the report must highlight those changes. Do not attribute all differences to the service build. To evaluate a single change's impact, vary one primary factor per comparison or design test groups sufficient to isolate the cause.

## 16. Common Mistakes

- **Using "latest" configs:** results become irreproducible when references shift between runs.
- **Validating syntax only:** files parse, yet targets do not exist or faults cannot clean up.
- **Not pinning dependencies:** identical manifests behave differently across runner or injector versions.
- **Mixing secrets into YAML:** leaks credentials via repositories, logs, and artifacts.
- **Omitting seeds or dataset versions:** input data shifts between runs.
- **Omitting communication paths:** faults hit the wrong link or bypass a write path.
- **Missing heal and cleanup:** environments retain active faults after runs finish.
- **Using purely time-based triggers:** faults fire before workloads reach desired states.
- **Skipping drift checks:** real environments diverge from reviewed topology.
- **Measuring only health endpoints:** services report healthy while business operations remain broken.
- **Dropping the operation ID ledger:** impossible to verify acknowledged writes, retries, and RPO.
- **Conflating safety with performance:** meeting latency SLOs does not prove data consistency.
- **Not storing resolved execution config:** source files miss overrides or runner-resolved defaults.

## 17. Implementation Checklist

**Before Running**

- [ ] Manifest has version and owner.
- [ ] Topology describes all nodes, roles, links, and dependencies.
- [ ] Workload defines rate, distribution, duration, and reproducible data.
- [ ] Fault scenario defines preconditions, target, action, duration, recovery, and cleanup.
- [ ] Schema and semantic validation PASSED.
- [ ] All references resolved to pinned versions/digests.
- [ ] Secrets are retrieved via secure references.
- [ ] SLO, RTO, and RPO have definitions, units, and measurement markers.
- [ ] Policy confirms targets belong to permitted test environments.

**During Execution**

- [ ] Run ID and digests are attached to logs, metrics, and traces.
- [ ] Runner records actual topology and configuration drift.
- [ ] Workload reaches the target phase before faults begin.
- [ ] Fault applies to the exact target and intensity.
- [ ] Kill switch and deadline remain functional.
- [ ] Operation IDs and commit states are recorded.
- [ ] Safety, liveness, and performance assertions are evaluated separately.

**After Execution**

- [ ] Fault has been healed.
- [ ] Cleanup is complete and the environment is verified clean.
- [ ] Data is reconciled by operation ID.
- [ ] RTO/RPO are calculated per locked definitions.
- [ ] Config artifacts, metrics, traces, and reports are stored.
- [ ] Results trace back to the build and all input versions.
- [ ] Any variances or test limitations are explicitly documented.

## 18. Sample Test Run Report

| Field | Content |
|---|---|
| Run ID | Unique identifier of the run |
| Objective | Hypothesis and invariants to verify |
| Suite | Version, commit, and digest |
| Topology | Version, digest, actual state, and drift |
| Workload | Version, digest, seed, rate, and duration |
| Fault | Version, target, action, intensity, timing, and duration |
| Service build | Commit SHA and image digest |
| Runner | Version and plugins |
| Objectives | SLI/SLO, RTO/RPO, and calculation methods |
| Safety results | Stale operations, consistency, acknowledged writes, and side effects |
| Liveness results | Failover, recovery, rejoin, and backlog |
| Performance results | Latency, throughput, error rate, and resources |
| Cleanup | PASS/FAIL and environment state |
| Evidence | Logs, metrics, traces, ledgers, and artifacts |
| Conclusion | PASS/FAIL/INVALID per assertion |
| Limitations | Drift, unsimulated conditions, or missing data |

A run can be `INVALID` if a fault failed to target the right resource, config mutated mid-run, or cleanup failed leaving environment state unknown. Distinguish `INVALID` from `FAIL`: `FAIL` means the test was valid and the system missed an assertion; `INVALID` means insufficient basis to conclude.

## Conclusion

Managing topology, workloads, and fault scenarios with versioned configuration makes reliability testing reviewable, reproducible, and traceable. Topology defines the system and failure boundaries; workload describes behavior and intensity; fault scenarios define incidents, trigger conditions, and recovery. Manifests bind these parts into immutable inputs for every run.

For results to hold value, validate syntax, schemas, and semantics; pin every reference by version or digest; detect drift; protect secrets; bound fault-injection scope; and always verify cleanup. Every run must record the build, resolved configuration, workload, fault timeline, SLI/SLO, operation ledger, and RTO/RPO evidence. Teams can then compare runs accurately, investigate changes, and prove the system preserves consistency and recovers within published targets.
