# Handing Over a Test Suite with Hypotheses, Evidence, and Reproducibility Conditions

A reliability test is useful only when others can understand the question it answers, inspect the collected evidence, and re-run it under equivalent conditions. An isolated "pass" or "fail" label reveals nothing about the tested topology, load profile, fault injection method, initial data state, or decision criteria behind the conclusion.

**Handing over a test suite** means assembling a package complete enough for recipients to inspect objectives, reproduce conditions, re-execute scenarios, reconcile outcomes, and understand conclusion boundaries. The package must link falsifiable hypotheses to test design, configurations, data, workloads, fault profiles, acceptance criteria, and raw evidence.

In reliability testing, handover matters enormously because outcomes depend on timing, system state, load, topology, dependency versions, and fault mechanics. One successful failover does not prove all failovers succeed; one long run does not automatically prove leak freedom; one latency chart never replaces data integrity evidence. The test suite must show what was observed, what was inferred, and what remains untested.

## 1. Handing Over So Others Can Verify Conclusions

Test suite recipients were rarely present when tests were designed or executed. They need sufficient information to answer:

- Which risk or requirement does this test verify?
- What is the specific hypothesis and what outcome refutes it?
- Which application versions, configurations, and dependencies were used?
- What are the environment's topology and failure domains?
- How were initial data, workloads, and fault profiles generated?
- Were pass/fail/inconclusive criteria defined upfront?
- Where does raw evidence live and can it be traced to individual runs?
- Is exact replay, equivalent repeatability, or statistical trend reproduction possible?
- Which limitations prevent extrapolating conclusions to production?

A strong package lets recipients audit evidence without asking the original runner for basic details. If critical information exists only in someone's memory, terminal history, or scattered chat messages, the handover package is incomplete.

## 2. Starting with Falsifiable Hypotheses

A hypothesis must state a concrete prediction of system behavior under defined conditions. Saying "the system has good reliability" is too vague to be cleanly falsified.

A testable hypothesis specifies:

1. **Subject:** service, endpoint, dependency, zone, or business flow.
2. **Conditions:** load, topology, versions, data, and initial state.
3. **Test stimulus:** fault type, failover, overload, restart, or run duration.
4. **Predicted outcome:** observable behavior if the design holds.
5. **Thresholds:** SLIs/SLOs, RTO/RPO, resource caps, or data invariants.
6. **Measurement window:** duration and repetition count.

Example:

> When the primary database becomes unavailable while the service receives 300 requests/second, the system must fail over to a new primary; at least 99% of eligible requests continue completing within 60 seconds, zero acknowledged transactions are lost, and all unknown-outcome requests reconcile via operation ID.

This hypothesis specifies conditions, load, event, time threshold, and data requirement. Recipients can point directly to what refutes it: recovery exceeding 60 seconds, success rate below threshold, or acknowledged transactions missing from the source of truth.

### Distinguishing Hypotheses, Objectives, and Passing Criteria

- **Objective:** why testing is needed—for example, verifying recovery after losing the primary.
- **Hypothesis:** prediction of behavior when specific conditions occur.
- **Acceptance criteria:** rules used to judge pass vs. fail.
- **Result:** observed data and conclusion per criteria.

Never alter criteria after seeing results to turn a failed run into a pass. If requirements change, version a new hypothesis/criteria set and run under a new identifier.

## 3. Tracing Requirements to Scenarios and Evidence

Every hypothesis should maintain traceability from requirement to result. Example:

| Element | Example | Handover Content |
|---|---|---|
| Requirement | Service recovers within 60-second RTO | Requirement ID and approval source |
| Risk | Prolonged failover disrupts writes | Impact description and failure mode |
| Hypothesis | 99% of requests recover within 60 seconds | Conditions, load, and thresholds |
| Scenario | Primary loss during active writes | Fault injection and recovery steps |
| SLI | Rate of requests completing within deadline | Numerator, denominator, window definitions |
| Evidence | Timeline, traces, metrics, DB reconciliation | Paths, Run ID, and checksums |
| Conclusion | Pass/fail/inconclusive | Scope and limitations |

Stable IDs for requirements, hypotheses, scenarios, and runs enable cross-document tracing. Avoid generic filenames or titles as sole identifiers if they might change.

## 4. Identifying Test Variables and Controlled Constants

Experimental design must separate intentionally varied factors from controlled constants:

- **Independent variables:** fault type, load level, instance count, timeouts, versions, or configs varied deliberately.
- **Dependent variables:** error rates, latency, recovery time, data loss, queue age, or resource usage.
- **Controlled variables:** dataset, seed, topology, dependency versions, background load, and measurement methods held steady.
- **Confounding factors:** unscheduled batch jobs, scaling events, DNS changes, host contention, or drifting dependency versions.

The handover package must list all of these. Changing code, database image, pool size, and workload simultaneously makes attributing results to code changes impossible.

When intentionally varying multiple factors, use a test matrix or factorial design documenting every combination. Never merge outcomes across distinct combinations into a single aggregate rate if they represent different operating modes.

## 5. Documenting Environmental Conditions

Reproducibility starts with environment description. Record at minimum:

- Environment: local, CI, integration, staging, or dedicated testbed.
- Region/zones, host classes, network paths, and relevant failure domains.
- Replica counts, routing, load balancers, and service discovery.
- CPU/memory limits, storage types, IOPS, or quotas if impactful.
- OS, runtime, JDK, container engine, and orchestration versions.
- Image tags/digests for databases, brokers, caches, and proxies.
- Replication, quorum, timeout, retry, pool, and circuit breaker configurations.
- DNS, TLS, credential types, and required authentication mechanisms.
- Shared services and risk of test cross-impact.

Never include real secrets, passwords, or tokens in the package. Record secret reference names or credential types and the access-granting process for recipients. If security restricts sharing topology or data, note redacted sections and explain how recipients can run in an authorized equivalent environment.

A single database container may suffice to test connection reset handling, yet fail to represent a multi-zone quorum cluster. Environment descriptions must state simulation boundaries and uncovered production properties.

## 6. Locking Versions and Configurations

A run becomes unreproducible if dependency images or configurations drift. The handover package must pin:

- Git commit or source revision.
- Build ID, artifact checksum, or image digest.
- Release/config revision and feature flags.
- Dependency image tags and digests.
- Test framework, script/tool versions, and runtime.
- Schema/migration versions.
- Load generator version and configuration.
- Fault injection tool/version and fault profile.

Image tags can mutate over time; digests identify exact executed contents. Where digest pinning is unavailable, record tag, pull timestamp, and registry source.

Never write "latest version" or "default config" instead of concrete values. When configurations inherit from the environment, export secret-scrubbed snapshots and flag any uncaptured settings.

## 7. Data and Initial State

Reproducibility requires recreating pre-test state, not just restarting processes. Record:

- Fixture or dataset version.
- Record counts, tenant counts, key counts, and data sizes.
- Operation IDs/business keys used for reconciliation.
- Initial transaction, queue, offset, and checkpoint states.
- Cache generation, TTLs, or warm/cold states.
- Database revision, replication lag, and primary/replica roles.
- Data seeding and per-run reset procedures.
- Sensitive data handling rules and retention limits.

If a test requires a specific state—such as a lagging replica or queued backlog—describe how to induce and verify that state before triggering faults. Never write merely "prepare sample data."

### Seeds and Determinism

When workloads or data involve randomness, record seeds and generation algorithms. Seeds reproduce input sequences under identical tools and environments. However, seeds do not make runtime factors deterministic; schedulers, concurrency, network timing, and race conditions still vary across runs.

Document which parts are deterministic vs. stochastic. For race- or timing-sensitive tests, multiple repetitions may be needed rather than expecting millisecond-identical runs.

## 8. Defining Workload and Fault Profiles

Workload specifications must enable recipients to reproduce system pressure:

- Request/message rates and concurrency.
- Read/write ratios and endpoint distributions.
- Payload sizes, hot/cold data skew, and tenant counts.
- Warm-up, steady-state, burst, and ramp-down phases.
- Duration per phase.
- Client timeouts, retries, and deadlines.
- Proportion of valid requests, expected error requests, and exclusion rules.

Fault profiles must specify:

- Fault ID and exact target.
- Injection method: process stop, network block, latency, packet loss, quota, or resource pressure.
- Intensity, start trigger, duration, and stop conditions.
- Affected failure domain.
- How fault activation is independently verified.
- How faults are removed and state restored.
- Safety limits and responsible owners.

Never state merely "inject network failure." Specify which network link is affected, between which client and dependency, exact latency/loss parameters, and evidence proving the fault applied.

## 9. Defining Pass, Fail, and Inconclusive Criteria Upfront

A test suite needs unambiguous decision rules:

| Result | When Applied | Example |
|---|---|---|
| PASS | All hard gates and predefined quantitative criteria succeed | Recovery under RTO, accurate data, SLIs within thresholds |
| FAIL | Mandatory criterion violated with valid evidence | Confirmed transaction lost or RTO exceeded |
| INCONCLUSIVE | Insufficient samples, telemetry, conditions, or environment validity to conclude | Load generator failed or traces dropped during recovery |
| BLOCKED | Cannot start or proceed due to dependencies, infrastructure, or permissions | Environment unavailable or lacking fault injection privileges |

Never fold `INCONCLUSIVE` into `PASS`. A run lacking adequate evidence does not prove compliance. Likewise, never lump all environment failures into product bugs; classify by root cause and retain logs.

Hard gates often cover correctness, data integrity, security, and safety conditions. Latency improvements never compensate for lost data or access-control violations.

## 10. Planning Evidence Before Execution

Predefine required evidence, generating sources, and correlation keys:

| Question | Evidence | Source |
|---|---|---|
| When did the fault start? | Fault event, target, timestamp, profile | Fault controller/proxy |
| How was the service impacted? | Request rate, error rate, latency, traces | Client, gateway, APM |
| Did the dependency recover? | Health, role, replication lag, connection states | Database/broker/cache |
| Was RTO met? | Timeline from start milestone to business flow recovery | Experiment controller and synthetic client |
| Was RPO met? | Pre/post-incident reconciliation of confirmed data | Source of truth and audit logs |
| Were there backlogs or duplicates? | Queue depth/age, message IDs, operation IDs | Broker and application |
| Did resources grow? | Heap/live set, RSS, threads, FDs, disk, pools | Runtime, host, container |
| Is the conclusion reproducible? | Manifest, seed, artifact/config revisions, raw outputs | Test harness and artifact store |

Collect evidence before, during, and after faults. Capturing only end-state dashboards loses timelines and transition causes.

## 11. Separating Raw Data, Processed Data, and Conclusions

Handover packages should separate three layers:

1. **Raw evidence:** logs, traces, metric exports, response records, event timelines, and raw reconciliation datasets.
2. **Derived data:** summary tables, percentiles, confidence intervals, charts, computed metrics, and filtered views.
3. **Interpretation:** conclusions, root-cause explanations, decisions, and limitations.

Never overwrite raw data during filtering or normalization. Save scripts or queries producing derived data along with tool versions and parameters. Whenever records are filtered out, document rules and excluded counts; never silently drop outliers or bad runs.

When rounding numbers for reports, preserve original precision in artifacts and state rounding rules explicitly. Never present charts showing averages alone when objectives govern p95/p99 or recovery time distributions.

## 12. Evidence Integrity and Traceability

Evidence can be renamed, altered, or detached from its run without strong identifiers. Packages can use:

- Unique `Run ID` per execution.
- `Experiment ID` linking runs testing the same hypothesis.
- Artifact manifests listing filenames, sizes, formats, and checksums.
- Timestamps with timezones and clock sources.
- Git commits/config revisions tied to results.
- Access permissions and artifact retention policies.

Checksums like SHA-256 detect post-collection file tampering. Checksums do not verify semantic correctness; they only verify integrity against recorded hashes.

Across multiple timestamp sources, log timezones, clock synchronization, and estimated skew. Use monotonic clocks for intra-process durations; synchronize or explicitly calibrate clocks when correlating events across machines.

Exclude personal data, secrets, or sensitive payloads from artifacts whenever unnecessary. Mask or aggregate where needed while retaining enough detail for invariant checks and tracing. If masking alters data behavior, document the impact.

## 13. Reproducibility Levels and Limitations

Not every test can be replayed identically bit-for-bit. Classify reproducibility level:

| Level | Meaning | Example |
|---|---|---|
| Exact replay | Identical inputs and environment deterministically replay the same event sequence | Replaying event logs or timestamp-controlled request sequences |
| Repeatable setup | Same versions, configs, data, and workload can be rebuilt; results may fluctuate | Soak or load tests on real schedulers/networks |
| Statistical reproduction | Repeated runs under equivalent conditions compare distributions | Failover duration, error rate, recovery success rate |
| Environment-specific reproduction | Reproducible only in authorized environments or specialized topologies | Multi-zone tests or provider-quota tests |

State the appropriate level per scenario. Do not claim exact replay where concurrency, network timing, or external dependencies introduce nondeterminism.

Minimum reproducibility conditions include:

- Environment setup instructions and required permissions.
- Artifact/config versions.
- Dataset/seed and initial state.
- Workload/fault profiles.
- Execution commands or sequences.
- Measurement windows and criteria.
- Collection, verification, and cleanup procedures.

If recipients lack access to the original environment, provide an equivalent execution path or identify steps requiring the environment owner. Never share raw credentials as a shortcut around access controls.

## 14. Example Manifest for a Test Run

A manifest is a machine-readable record of run conditions. The structure below is illustrative; real fields should match your test harness:

```yaml
experiment:
  id: reliability-failover-2026-12
  hypothesis_id: HYP-DB-FAILOVER-01
  run_id: RUN-0042
  title: Database primary failover under write load

software:
  application_commit: "abc1234"
  image_digest: "sha256:..."
  config_revision: "config-27"
  test_harness_version: "2.4.0"

environment:
  name: staging-reliability
  region: region-a
  zones: [zone-a, zone-b]
  application_replicas: 3
  database_topology: primary-replica
  dependency_images:
    database: "postgres:16@sha256:..."

dataset:
  fixture_version: "orders-v5"
  seed: 481516
  initial_revision: "db-revision-9001"
  expected_committed_operations: 5000

workload:
  rate_per_second: 300
  concurrency: 120
  duration: "20m"
  read_write_mix: "30/70"

fault:
  id: FAULT-DB-PRIMARY-01
  type: primary-unavailable
  target: database-primary
  start_condition: steady-state-confirmed
  duration_limit: "90s"
  removal: controlled-failover

acceptance:
  recovery_time_objective: "60s"
  max_error_ratio: 0.01
  acknowledged_data_loss_allowed: 0
  result_rule_version: "criteria-v3"

evidence:
  run_timeline: "evidence/RUN-0042/timeline.json"
  metrics: "evidence/RUN-0042/metrics/"
  traces: "evidence/RUN-0042/traces/"
  reconciliation: "evidence/RUN-0042/reconciliation.csv"
```

Values in this example are not default configurations or universal targets. Handover authors must populate real values and never leave placeholders like `sha256:...` in a completed run's manifest.

## 15. Example: Handing Over an RTO/RPO Failover Test

Suppose a team must verify database failover while the service continues receiving writes. A handover package can be structured as follows:

**Hypothesis**

- When primary becomes unavailable under defined load, the service transitions to a new primary within at most 60 seconds.
- Zero confirmed transactions are lost from the source of truth.
- Unknown-outcome requests reconcile via operation ID.
- Post-failover, error rates and latency return within SLO inside the defined window.

**Design**

- Run three application replicas and a primary/replica database topology.
- Load stably identified fixtures and record initial revision.
- Run read/write workload at defined proportions.
- Wait for steady state, then induce primary outage via an authorized fault controller.
- Record fault, role change, reconnect, and first successful business request timestamps.
- Sustain post-recovery load to verify system stability.

**Evidence**

- Manifest containing commit, image digest, config, topology, dataset, seed, and workload.
- Fault events confirming target and trigger timestamps.
- Metrics/traces broken down by release, instance, and request cohort.
- Database role/replication logs and failover timeline.
- List of client-confirmed operation IDs prior to fault.
- Source-of-truth query results reconciling operation IDs post-fault.
- Report of unknown-outcome requests and resolution outcomes.

**Conclusion**

Conclusions must separate RTO, RPO, SLIs, and integrity. For instance, time until the new primary database is healthy may be shorter than time until the API writes successfully. Only the business milestone defined in criteria evaluates RTO.

If telemetry drops during failover, RTO cannot be inferred from two disconnected timestamps. If clients confirm write success yet records are absent post-recovery, that violates integrity/RPO criteria even if availability recovered.

## 16. Execution Runbook for Recipient Reproducibility

A handover runbook should proceed sequentially:

1. Verify permissions, environment, quotas, and safety limits.
2. Verify artifacts, image digests, and config revisions.
3. Provision dependency topology and await readiness.
4. Load datasets/fixtures and verify initial state.
5. Start telemetry, logs, traces, and client measurement probes.
6. Run workload warm-up and confirm steady state.
7. Trigger faults per defined profile.
8. Monitor recovery, SLIs/SLOs, RTO/RPO, and data invariants.
9. Remove faults, stop workload, and verify stability.
10. Reconcile data, queues, caches, transactions, and resources.
11. Collect artifacts, generate checksum manifests, and record conclusions.
12. Reset or tear down the environment per procedure.

Each step must state entry preconditions, expected outputs, and failure handling. Recipients need to know when to abort, who holds authority to halt faults, and how to recover the environment if a test aborts mid-run.

Do not automatically rerun the entire test after a failure if the first run mutated state. Before rerunning, verify data and dependencies reset cleanly while preserving the initial run's evidence.

## 17. Handling Failed, Flaky, and Rerun Executions

Preserve evidence from failed runs. Never delete bad results or keep only passing reruns.

Classify outcomes:

- **Product failure:** system violated hypothesis/criteria in a valid environment.
- **Test infrastructure failure:** Docker, load generator, telemetry, or test host failed.
- **Invalid setup:** fixture, config, or initial state was incorrect.
- **Flaky/unexplained:** outcomes varied across runs without an identified cause.
- **Inconclusive:** insufficient evidence to conclude.

When rerunning:

- Assign a new Run ID.
- Retain the prior run's Run ID and artifacts.
- Document reasons for rerunning and changes between runs.
- Compare directly only when conditions remain equivalent.
- Never alter acceptance criteria mid-rerun.
- Report total attempts, valid runs, and exclusion reasons.

A test passing only after repeated retries does not prove system stability. If failures occur stochastically, estimate occurrence rates, trigger conditions, and uncertainty instead of discarding failures.

## 18. Handover Package Structure

An auditable layout might look like:

```text
reliability-test-handoff/
  README.md
  hypothesis/
    hypothesis.md
    acceptance-criteria.md
  manifest/
    experiment.yaml
    environment.txt
  runbook/
    setup.md
    execute.md
    recovery-and-cleanup.md
  workload/
    profile.yaml
    data-generator-version.txt
  faults/
    fault-profile.yaml
    safety-limits.md
  evidence/
    RUN-0042/
      timeline.json
      raw/
      metrics/
      traces/
      logs/
      reconciliation/
      derived/
      checksums.sha256
  reports/
    RUN-0042-report.md
    limitations.md
```

This is an illustrative layout; exact directory names are optional. What matters is that recipients easily locate hypotheses, run conditions, raw data, processed outputs, and conclusions. Prevent runs from overwriting each other's identically named artifacts.

## 19. README and Result Report Contents

The README should quickly answer:

- What does this test suite verify?
- What is the latest status and which Run ID serves as reference?
- Which permissions or environments are needed to run it?
- Which document/runbook should recipients open first?
- Where do pass/fail criteria live?
- Where are raw evidence and reports stored?
- What risks or safety limits must recipients know?

Each run report should include:

1. Hypothesis ID, Experiment ID, and Run ID.
2. Date/time, executing person/agent, and environment.
3. Commit, artifact, config, and dependency versions.
4. Data, workload, and fault profile conditions.
5. Event timeline.
6. SLIs/SLOs, RTO/RPO, and integrity criteria.
7. Observed result tables, sample sizes, and calculation methods.
8. Links/paths to raw artifacts alongside checksums.
9. `PASS`/`FAIL`/`INCONCLUSIVE` conclusion and rationale.
10. Limitations, deviations, and next steps.

Conclusions should directly answer the hypothesis. For instance: "Insufficient evidence to confirm RTO breach rate stays under 1% because only four valid failovers occurred; zero data loss confirmed across observed runs." This is far clearer than writing "test nearly passed."

## 20. Recipient Verification Walkthrough

Recipients should be able to perform a concise walkthrough:

1. Read hypotheses and criteria before viewing results.
2. Check whether the manifest is complete and matches artifacts.
3. Verify checksums on evidence files.
4. Read the timeline to understand fault and recovery sequencing.
5. Inspect raw data or queries used to substantiate conclusions.
6. Re-run a representative scenario in an authorized environment.
7. Compare new results against baseline and criteria without expecting identical timestamps if nondeterministic.
8. Record environmental differences and any manual steps.

If recipients cannot re-run tests, they must still be able to audit provenance and integrity of archived evidence. Where permissions or environments are missing, document blockers and owners for next steps.

## 21. Managing Post-Handover Changes

The handover package must be versioned. When code, images, workloads, fault profiles, fixtures, or criteria change, update the manifest and issue a new Run ID.

Rules:

- Never retroactively edit artifacts of a completed run.
- Never modify prior criteria without preserving previous versions.
- Document differences between runs.
- Maintain links between hypotheses, test versions, and reports.
- Enforce raw data retention limits per policy.
- Purge sensitive data or expired artifacts via approved procedures.
- Assign owners responsible for maintaining the test harness, dependency images, and runbooks.

When a test no longer matches current topology or requirements, mark it deprecated and link the replacement test. Prevent recipients from mistaking stale results for evidence supporting a new release.

## 22. Common Handover Pitfalls

- Hypotheses too broad, lacking conditions or falsification thresholds.
- Recording only pass/fail without pre-defined criteria.
- Missing commits, image digests, config revisions, or dataset versions.
- Omitting topology and failure domain descriptions.
- Omitting seeds, workloads, or fault profiles.
- Archiving only aggregated charts while discarding raw evidence.
- Lacking a unified timeline across faults, dependencies, and requests.
- Deleting failed runs after a rerun passes.
- Treating a seed as guaranteeing complete determinism.
- Substituting request counts for independent drill counts when questions govern incident units.
- Conflating dependency RTO with business-flow RTO.
- Skipping pre/post-incident reconciliation of confirmed data.
- Leaking secrets or sensitive data inside handover packages.
- Failing to document limitations between test environments and production.
- Allowing artifacts to be overwritten or lacking checksums/Run IDs.

## 23. Handover Package Completion Checklist

- [ ] Hypothesis specifies clear subject, conditions, stimulus, outcome, and thresholds.
- [ ] Requirements, risks, scenarios, SLIs/SLOs, and evidence share traceable links.
- [ ] Independent, dependent, controlled variables, and confounders documented.
- [ ] Topology, failure domains, and environment described sufficiently to reproduce.
- [ ] Commits, artifact digests, configs, and dependency versions pinned.
- [ ] Datasets, fixtures, seeds, and initial states reproducible.
- [ ] Workload and fault profiles specify intensity, duration, and verification methods.
- [ ] Pass/fail/inconclusive, hard gates, and stop conditions defined upfront.
- [ ] Collection plans for metrics, logs, traces, timelines, and reconciliation ready.
- [ ] Raw evidence preserved untouched; derived data includes generation scripts/methods.
- [ ] Run ID, Experiment ID, timestamps, and checksums enable full provenance.
- [ ] Secrets and sensitive data protected.
- [ ] Reproducibility level and environmental limitations stated clearly.
- [ ] Runbooks cover setup, execution, recovery, cleanup, and error handling.
- [ ] Reruns assign new IDs, preserve prior results, and document reasons.
- [ ] README, reports, and walkthrough enable independent recipient audits.
- [ ] Owners, versions, and retention policies established.

A well-handed-over test suite lets recipients trace from hypothesis to run conditions, from fault to observed behavior, and from raw evidence to conclusion. When versions, data, workloads, criteria, and limitations are documented clearly, reliability test outcomes can be audited and reproduced appropriately. This anchors decisions about SLIs/SLOs, failover, RTO/RPO, and data integrity on traceable evidence rather than an uncontextualized pass/fail label.
