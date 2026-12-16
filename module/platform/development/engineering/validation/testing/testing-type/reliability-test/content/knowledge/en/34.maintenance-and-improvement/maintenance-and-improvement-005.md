# Verifying Fixes Under Identical Reproduction Conditions

A bug fix is considered effective only when the target failure no longer occurs under the conditions that previously reproduced it, while related capabilities continue functioning properly. If post-fix verification uses lighter load, different data, altered configs, or a changed environment, an outcome showing "no errors" does not prove the fix resolved the root cause.

In reliability testing, verification must reuse the conditions that triggered the failure: the same load profile, input data, configuration, dependencies, fault injection timing or sequence, observation duration, and measurement criteria. The intentional variable being changed is the software version containing the fix. Comparing before and after under equivalent conditions isolates the fix's effect, catches regressions, and produces repeatable evidence.

## 1. Purpose of Post-Fix Re-Testing

When a defect is discovered, the team typically already has a scenario demonstrating the unwanted behavior. That scenario must be preserved as a reproduction test and re-executed after the fix.

Post-fix verification must answer four questions:

1. Does the original defect actually appear on the pre-fix version under the recorded conditions?
2. Under identical conditions, does the fixed version eliminate the faulty behavior per defined criteria?
3. Did the fix break related features, data integrity, or adjacent metrics?
4. Is the evidence strong enough to distinguish the fix's impact from random environmental or load fluctuations?

A single clean post-fix run is only an initial signal. Confidence in the conclusion depends on reproducing the defect pre-fix, holding comparison conditions steady, running enough repetitions, and checking both expected behavior and side effects.

### Distinguishing Reproduction, Fix Verification, and Regression Testing

| Test Type | Primary Question | Result to Prove |
| --- | --- | --- |
| Defect reproduction | What conditions trigger the failure? | Pre-fix version exhibits the reported failure |
| Fix verification | Does the fix resolve the failure under identical conditions? | Post-fix version no longer violates target criteria |
| Regression testing | Did the change break other behaviors? | Related features and SLIs continue passing |
| Fix durability check | Does the failure return over longer durations or cycles? | Fix stays effective across sustained load, time, and relevant cycles |

These test types complement rather than replace each other. A reproduction test proves the issue existed; a post-fix test proves the specific failure path was addressed; regression testing broadens scope to catch unintended side effects.

## 2. Capturing Reproduction Conditions Before Fixing

Reproduction conditions must be captured while the defect is still reproducible. Recording only a vague note such as "service slows down under high load" makes recreating the exact scenario and comparing results difficult.

A reproduction profile should include:

- **Software version:** commit, build ID, image digest, library versions, and runtime version.
- **Configuration:** config revision, timeouts, retries, pools, feature flags, circuit breakers, and effective runtime values.
- **Environment:** machine types, instance counts, regions, OS, container limits, network policies, and infrastructure state.
- **Data:** dataset or snapshot, size, distribution, initial state, and data-generation method.
- **Load profile:** request rate, concurrency, read/write ratio, payload size, ramp-up time, and hold duration.
- **Dependencies:** versions, baseline latency, rate limits, replica states, and simulated faults.
- **Event sequence:** operation order, fault injection timing, wait windows, and recovery steps.
- **Run identifiers:** Run ID, Experiment ID, random seeds, and sample transaction IDs.
- **Failure criteria:** metrics, thresholds, measurement windows, and evidence proving the failure occurred.

Store reusable scripts, test data, and configs alongside checksums or revision IDs. Never include secrets in reports; replace them with secure secret references or descriptions of the required credential types.

For instance, if timeouts appear at 300 requests/second, concurrency 80, p95 database latency 600 ms, and a 2-second client deadline, record all of those parameters. Stating only "300 RPS load" is insufficient because request distribution, hold duration, connection counts, and dependency delays can all determine whether the failure triggers.

## 3. Identifying Controlled vs. Allowed-to-Change Variables

Before-and-after comparisons are meaningful only when factors outside the fix remain equivalent. Distinguish:

- **Primary independent variable:** pre-fix vs. post-fix software version.
- **Controlled variables:** environment, configuration, data, load, dependencies, duration, measurement tools, and execution sequence.
- **Dependent (outcome) variables:** error rate, latency, timeout count, data state, RTO/RPO, or relevant indicators.
- **Confounding variables:** unplanned shifts such as background traffic, autoscaling, cache warm-up, network jitter, or concurrent deployments.

| Factor | How to Keep Equivalent | Why It Matters |
| --- | --- | --- |
| Input data | Use the same snapshot or seed and identical initial state | Different data alters code paths and load distribution |
| Configuration | Use the same config revision and feature flags, except changes required by the fix | Prevents attributing config effects to code |
| Load | Keep the same rate, concurrency, payloads, and duration | Lighter load can mask the defect |
| Dependencies | Keep the same versions, latency, and fault profiles | Changing dependencies can make the failure vanish independently of the fix |
| Infrastructure | Keep instance counts, resources, zones, and limits equivalent | Differing capacity renders results incomparable |
| Measurement | Keep identical metrics, sampling, clocks, and calculations | Changing measurement sources creates artificial deltas |
| Sequence | Repeat the same steps and fault injection timings | Order- or state-dependent defects may fail to trigger otherwise |

Holding everything literally identical is impossible when a fix requires a new build or schema change. Document necessary differences and their reasons explicitly. If a fix bundles code and config changes together, conclusions apply only to that combined package; you cannot attribute the improvement solely to code.

## 4. Structuring Before-and-After Comparisons

A basic comparison workflow:

1. Select the scenario that reproduced the failure and confirm the failure criteria still apply.
2. Restore the environment to the exact same initial state before each run.
3. Run the pre-fix version to confirm the failure reproduces under current test conditions.
4. Capture complete metrics, logs, traces, data states, and timestamps.
5. Deploy the post-fix version into the same environment with controlled configs.
6. Restore identical data and initial state; re-run the exact scenario with the same load and fault profiles.
7. Compare both target metrics and guardrail metrics—not just a single error log.
8. Repeat enough times to assess variance and verify result stability.

Where possible, use two equivalent environments or restorable snapshots to keep prior-run state from leaking into subsequent runs. If running sequentially in one environment, purge temp data, drain queues, reset caches, or restore state via a verifiable procedure.

If the pre-fix run fails to reproduce the defect, the current comparison lacks a reliable baseline. Do not proceed and declare the fix successful merely because the post-fix run also showed no failure. Investigate why reproduction conditions shifted or redesign the scenario.

### Example Comparison Table

| Metric | Pre-Fix | Post-Fix | Criterion |
| --- | ---: | ---: | --- |
| Timeout rate | Record measured value | Record measured value | Does not exceed defined threshold |
| p95 latency | Record measured value | Record measured value | Within SLO |
| Duplicate transactions | Record reconciled count | Record reconciled count | Equals 0 if business rules require |
| Throughput | Record measured value | Record measured value | No degradation beyond allowed margin |
| CPU and memory | Record over same window | Record over same window | No anomalous consumption |

Never enter estimated numbers into the table. Record exact units, windows, denominators, and sources for each value.

## 5. Selecting Criteria That Prove Fix Effectiveness

Criteria must verify both that the target failure disappears and that adjacent properties remain intact.

### Primary Criteria

Indicators tied directly to the reported defect. Examples:

- Timeout rate drops below threshold under the same load profile.
- Circuit breaker opens within target time when the dependency fails.
- In-flight requests drain within deadline during shutdown.
- Zero lost acknowledged messages or duplicate business side effects.
- RTO/RPO meet targets after fixing recovery workflows.

### Guardrail Criteria

A fix can eliminate one failure by degrading functionality or shifting errors elsewhere. Therefore, also measure:

- Throughput and latency of normal requests.
- CPU, memory, connection pools, queue depth, and retry rates.
- Data integrity and business invariants.
- Fallback behavior, error responses, and client retry behavior.
- Impact on endpoints, tenants, or request cohorts outside the original defect.

For example, a timeout fix might reduce hung requests by failing all slow requests faster. Measuring only hung requests makes the fix look good; also measuring timely success rate may reveal user experience did not improve.

### Stability Criteria

For cumulative or periodic defects, run long enough to verify:

- Do resource levels climb steadily across cycles?
- Do queues drain completely after faults end?
- Do caches, tokens, leases, or connections behave properly after expiration/renewal?
- Does the failure return after multiple retries, reconnects, or failovers?

## 6. Controlling Randomness and Run-to-Run Variance

Some defects do not appear in every run. Thread-schedule race conditions, network-jitter timeouts, or replica bugs triggered only by specific write orderings may occur intermittently. In these cases, one clean run is insufficient to prove the fix resolved the bug.

Ways to increase confidence:

- Repeat the scenario multiple times with the same seed to verify repeatability.
- Then run across a controlled set of different seeds to check sensitivity to ordering or data.
- Report failure counts out of total runs rather than only a final pass/fail flag.
- Compare latency and error-rate distributions, not just single averages.
- Inspect background load and generator resources to rule out bottlenecks outside the SUT.
- Use identical warm-up intervals and cache states across runs.

For rare defects, multiple iterations or targeted fault injection may be needed to hit the triggering condition. Base iteration counts on observed frequency, risk, and desired confidence. If the pre-fix defect could not be reproduced during controlled runs, there is no strong basis to credit the fix for its absence.

When comparing versions sequentially over time, background load or infrastructure conditions can drift between runs. Use parallel equivalent environments or alternate control runs in a controlled order when feasible. Record all discrepancies and never discard unfavorable runs without a proven technical cause.

## 7. Example: Verifying a Timeout Fix Under Slow Dependencies

Suppose an ordering API intermittently times out when the database responds slowly. Investigation reveals unbounded retries hold connections and inflate waiting requests.

**Pre-fix reproduction conditions:**

- Exact image and configuration of the buggy release.
- Dataset of fixed size and distribution.
- Load of 250 requests/second, concurrency 60, held for 20 minutes post-warm-up.
- Test database injected with additional latency following a saved profile.
- Client deadlines, database timeouts, and metrics explicitly recorded.
- Target failure is timeout rate exceeding threshold, connection pool exhaustion, or p95 breaching SLO.

**Fix:** cap retry attempts, apply backoff, and ensure total retry duration stays within the request deadline.

**Post-fix verification:**

1. Reuse the dataset, config, load, and fault profile.
2. Run the pre-fix version to confirm the failure still reproduces.
3. Run the post-fix version from an equivalent initial state.
4. Compare timeouts, p95/p99, retry counts, pool utilization, and throughput.
5. Reconcile order counts to ensure zero lost or duplicate transactions.
6. End fault injection, reduce load, and verify backlogs return to baseline.

If timeouts drop while duplicate orders rise, the fix fails. If both timeouts and pool utilization drop, throughput stays within bounds, data remains valid, and outcomes repeat consistently, you have solid evidence that the fix works under the tested conditions.

## 8. Example: Verifying a Failover or Recovery Fix

Suppose when a database node stops, the application switches to a replica, yet some write requests lose outcomes or produce duplicate records.

Reproduction profile must record:

- Node counts, topology, primary/replica roles, and initial replication lag.
- Read/write rates, concurrent transactions, and transaction types.
- How the node is stopped, fault injection timing, and fault hold duration.
- Client timeouts, retry policies, idempotency keys, and primary-election mechanism.
- RTO/RPO criteria, confirmed transaction counts, and invariants to verify.

After fixing, repeat the exact topology, data, load, and node-stop timing. Verify detection time, role switchover, request success, indeterminate transactions, lost/duplicate data, and time until service meets criteria. If the fix required altering topology or failover config, treat that as part of the change package and check compatibility.

Do not check only that a dashboard marks the replica healthy. Query sample transactions, reconcile data, and verify exclusive write authority to rule out split-brain.

## 9. Distinguishing an Effective Fix from a Masked Defect

Some changes make failures vanish from the original scenario without fixing the root cause:

- Reducing load or disabling the feature triggering the failure.
- Raising timeouts so requests do not fail within the observation window while holding resources longer.
- Excluding or filtering failed requests from SLI denominators.
- Increasing retries to hide transient errors while creating downstream load amplification.
- Adding fallbacks that return default stubs ignoring real data.
- Lowering log/metric verbosity so failures go unrecorded.
- Altering test data or seeds so the buggy code path is no longer reached.

To catch masking, compare user-facing behavior, data correctness, and resource usage together. Verify the test retains detection power by running a control against the pre-fix version under identical conditions. Keep an appropriate negative control where possible: scenarios unrelated to the fix must continue behaving as expected.

If the fix changes criteria or measurement methods, version the criteria and explain the impact. Never adjust thresholds after inspecting results merely to turn a fail into a pass.

## 10. When the Pre-Fix Failure Cannot Be Reproduced

Sometimes the original defect no longer manifests even on the old version—due to shifted data, dependency state, timing, seeds, background load, or environment changes. When this happens:

1. Check whether config revisions, images/builds, data, and initial states match.
2. Check whether the generator produces full target load and holds the exact profile.
3. Check whether the fault injector targeted the right scope, intensity, and duration.
4. Check whether metrics/logs have complete coverage and valid timestamps.
5. Compare infrastructure, dependency versions, caches, replicas, and background tasks.
6. Search old timelines or failure evidence for missing trigger conditions.
7. Restore missing conditions or build a more deterministic scenario.

If reproduction still fails, classify fix verification as **inconclusive** for that defect. Other passing checks may still be reported, but never claim the root cause is resolved simply because the failure did not appear.

## 11. Checking Regression Scope

Fixes often affect more code paths than the original bug. Select regression scope based on root cause, modified components, and related contracts.

Examples:

- Fixing retries requires checking timeouts, idempotency, circuit breakers, rate limits, and dependency load.
- Fixing connection pools requires checking reconnects, graceful shutdown, pool exhaustion, and performance under load.
- Fixing failover logic requires checking replica lag, write authority, consistency, RTO/RPO, and old-node reintegration.
- Fixing queue handling requires checking ack/nack, retries, dead-letters, deduplication, and backlogs.
- Fixing config reload requires checking defaults, failed reloads, last-known-good fallback, and out-of-sync instances.

Regression checks can combine unit/integration tests for targeted logic, end-to-end tests for business flows, and soak/fault tests for time-dependent behavior. Not every minor change warrants running every long-duration test, but direct risks introduced by the fix must be covered.

## 12. Evaluating Outcomes and Decisions

Classify outcomes according to pre-defined criteria:

| Result | Condition | Action |
| --- | --- | --- |
| PASS | Defect reproduces pre-fix; post-fix meets all criteria; required regressions pass; sufficient evidence | Record fix as effective within tested scope |
| FAIL | Post-fix still reproduces defect or breaches primary/guardrail criteria | Preserve evidence, analyze cause, and continue fixing |
| INCONCLUSIVE | Baseline failed to reproduce, conditions differed, or evidence is missing | Restore conditions, improve instrumentation, or re-run |
| BLOCKED | Required environment, data, permissions, or dependencies could not be provisioned | Log unmet preconditions and reschedule |

A fix may pass a specific scenario without being proven across all loads or environments. Scope claims strictly to tested conditions. For example, verifying at 250 requests/second does not justify claiming verification at 1,000 requests/second.

## 13. Evidence to Preserve

Every verification run should retain:

- Defect/ticket ID and description of original behavior.
- Run IDs, pre-fix and post-fix versions, and commit/build/image digests.
- Config revisions, environment details, infrastructure, and dependency versions.
- Datasets/snapshots, seeds, load profiles, and reproduction scripts.
- Fault profiles, start/end timestamps, and recovery states.
- Criteria, thresholds, measurement windows, and metric calculations.
- Before/after metrics, logs, traces, timelines, and correlation IDs.
- Data, transaction, queue, and business invariant verification results.
- Iteration counts, failure counts, and any invalid runs.
- Unplanned differences, limitations, and decision rationale.
- Next actions, owners, and remaining verification criteria.

Preserve raw evidence from both pre-fix and post-fix runs. Never overwrite prior results with new runs; link them via Run IDs and versions. Reports must contain enough detail for someone else to reconstruct the setup and audit the comparison.

## 14. Fix Verification Checklist

- [ ] Original defect has a clear reproduction scenario and measurement criteria.
- [ ] Pre-fix version reproduces the failure in the current control run.
- [ ] Data, load, configuration, dependencies, infrastructure, and duration are kept equivalent.
- [ ] Necessary changes introduced by the fix are explicitly documented.
- [ ] Post-fix version runs the exact same scenario under identical controlled conditions.
- [ ] Primary metrics prove the target defect no longer violates criteria.
- [ ] Guardrail metrics, data, and related functionality do not degrade beyond bounds.
- [ ] Sufficient repetitions were run given variance and risk.
- [ ] Fault injection, load generators, and telemetry are verified working properly.
- [ ] Regression testing covers code paths affected by the fix.
- [ ] If baseline failed to reproduce or evidence is lacking, conclusion is recorded as INCONCLUSIVE.
- [ ] Before/after evidence, Run IDs, and versions are saved for reproducibility.

Verifying fixes under identical reproduction conditions turns "looks fixed" into auditable engineering proof. When baselines reproduce, controlled variables stay steady, and primary plus guardrail criteria are measured together, teams can accurately judge fix effectiveness and catch regressions or untested limits early.
