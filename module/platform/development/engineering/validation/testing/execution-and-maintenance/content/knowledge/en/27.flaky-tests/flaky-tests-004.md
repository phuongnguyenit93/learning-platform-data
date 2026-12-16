# Controlled Repeated Execution to Collect Evidence

A test passing on re-run does not prove the previous failure is gone. Results can change due to seeds, test ordering, data state, workers, timing, system load, or dependencies. Simply clicking Retry until green can mask the initial failure and leave the true failure probability unknown.

Controlled repeated execution is a targeted experiment: define which factors are held constant, which factor is varied, how many runs are required, and what evidence must be saved per run. Each run needs its own identifier, clear command and configuration, preserved first-attempt outcome, and sufficient logs and artifacts for comparison.

## 1. Purpose of Repeated Execution

Repeated runs help answer one or more questions:
- Does the failure recur when holding source, data, seed, and configuration constant?
- Does the failure depend on the seed or random data?
- Does the test fail only when run after another specific test?
- Does the test fail only when multiple workers or threads execute concurrently?
- Do results differ between the same JVM and a fresh process?
- Do failures cluster on a specific runner, OS, JDK, or dependency version?
- What is the observed failure rate over a planned number of runs?
- What evidence shows that a recent change reduced flakiness?

The goal is not simply generating as many runs as possible. The goal is choosing a run count and set of conditions sufficient to test a hypothesis, then storing traceable results.

### 1.1. Distinguishing Rerun, Retry, and Repeated Execution

| Concept | Behavior | Risk When Used for Investigation |
|---|---|---|
| Rerun | Re-running a test or job after the previous run ended | May use fresh data, process, or environment |
| Test runner retry | Framework automatically re-runs failing tests within the same execution/job | Can mask first-attempt failures if only final results are checked |
| Application retry | Code retries a request/operation on error | Can alter side effects or data state |
| Controlled repeated execution | Planned creation of multiple runs/attempts with dedicated metadata | Requires managing run counts, inputs, and artifacts |
| Stress/load run | Increasing load or concurrency to expose resource bugs | No longer a simple repeated measurement if load varies multiple factors |

A test passing after retry must still be recorded as fail-then-pass. Do not merge it into a clean pass. For evidence collection, store each run as a separate execution so you know exactly which run failed, which passed, and which condition changed.

## 2. Defining the Experiment Before Running

Before repeating runs, write down a testable question and hypothesis.

Examples:
- Hypothesis A: The test is flaky only in parallel runs due to shared fixtures.
- Hypothesis B: The test depends on randomly generated data; certain seeds create boundary states.
- Hypothesis C: Failures appear when running in the same JVM after many tests because static state is not reset.
- Hypothesis D: Timeouts occur only on runners experiencing CPU contention.
- Hypothesis E: A service responds slowly intermittently, causing the test to exceed its deadline.

Each hypothesis should specify:
1. Factors held constant.
2. The single variable changed in the experiment.
3. The test or scenario executed.
4. Number of runs and rationale for choosing that count.
5. Metrics/evidence used for evaluation.
6. Stopping condition or next step.

Do not change seed, worker count, dependency versions, and timeouts simultaneously. If the outcome changes, you will not be able to identify which factor caused the difference.

### 2.1. Controlled Variable Matrix

| Category | Examples | Control Method |
|---|---|---|
| Source | Commit, patch, generated source | Pin commit and save diff |
| Command | Module, test selector, profile | Save full command line |
| Test data | Fixtures, snapshots, seeds | Reset or create dedicated namespace |
| Config | Timeouts, retries, feature flags | Save redacted resolved config |
| Runtime | JDK, OS, browser, build tool | Pin versions/image digests |
| Dependencies | Database, API, broker, services | Record versions and state |
| Ordering | Test order, randomized order | Save sequence list and seed |
| Parallelism | Workers, thread pools, shards | Record exact concurrency |
| Time | Clock, timezone, locale | Fix where appropriate or record |
| Infrastructure | Runner, CPU/RAM, network | Record runner type and resource metrics |

Pin inputs as far as practically possible. If an external dependency cannot be pinned, record its observed version or state and treat it as an uncontrolled factor.

## 3. Preserving the First Failure

Before the first repeated run, freeze evidence from the failing attempt:
- Original test report and exit code.
- Console logs, application logs, and service logs.
- Stack trace, assertion message, and test ID.
- Screenshots, videos, traces, or network evidence if available.
- Test Run ID, Test Execution ID, Attempt ID, worker, and shard.
- Commit SHA, branch, staged/unstaged diff, and relevant untracked files.
- Command, working directory, profile, and JVM arguments.
- Data seed, order seed, fixture revision, and pre-test data state.
- Runtime, dependency versions, and runner metadata.

Do not let reruns overwrite the first attempt's report. Create separate directories per run and attempt. If the pipeline uploads only final artifacts, ensure the first attempt is saved before proceeding.

### 3.1. Using Distinct Identifiers per Run

A possible convention:
 
```text
experiment_id: flaky-ORDER-1042
test_run_id: run-20261211-001
execution_id: OrderServiceTest.createsOrder
attempt_id: attempt-01
worker_id: worker-2
seed: 1042
mode: same-seed-parallel
```

The values above are illustrative. In a real system, every run must have a unique Test Run ID and Attempt ID. `experiment_id` links runs belonging to the same experiment; `attempt_id` distinguishes individual executions.

## 4. Running Identical Inputs to Check Stability

This is the most basic experiment: keep source, command, data, seed, configuration, dependencies, and execution mode identical; only create new runs.

The goal is checking whether the failure repeats under identical conditions. If the test fails consistently with the same assertion, it may be a deterministic regression or a fixture always generating a failing condition. If it alternates between fail and pass, you have evidence of instability, though an uncontrolled varying factor still needs to be found.

### 4.1. Same-Seed Runs

Holding the seed reproduces identical random data or random ordering, provided the test harness actually uses that seed. Log both the passed-in seed and the actual seed reported by the test; an ignored property can cause runs to fall back to different default seeds.

Multiple runs with the same seed are useful for checking:
- Seed-independent race conditions.
- Shared state across executions.
- Dependency timing.
- Resource contention.
- Process/JVM lifecycle.
- Test stability given identical input.

The same seed does not guarantee the entire environment is identical. Clocks, networks, scheduling, CPU load, and service state can still vary.

### 4.2. Fresh Process vs. Same Process

Two repetition modes answer different questions:

| Mode | How It Runs | Can Detect |
|---|---|---|
| Fresh process each time | Launches a new JVM/runner per attempt | Process startup, config, and environment dependencies |
| Same JVM, repeated test | Runs the same test multiple times inside one process | Static state, caches, ThreadLocal, and resource leaks |
| Same suite, repeated test class | Loops the suite or class for multiple iterations | State accumulating across tests |
| Same worker, multiple tasks | Keeps worker alive across tasks | Inter-task lifecycle and cleanup bugs |
| Fresh runner each time | Routes attempts to different runner instances | Differences across hosts or images |

If a failure appears only on the 5th iteration inside the same JVM, launching a fresh JVM per run can hide cumulative state issues. Conversely, if a failure occurs only at startup, repeating a test method in the same process tests the wrong condition.

## 5. Varying One Variable to Find Triggering Conditions

Once you have a same-input baseline, pick one factor to test and vary it in isolation.

Examples:
- Keep seed fixed, change worker count from 1 to 4.
- Keep worker count fixed, change order seed.
- Keep data snapshot fixed, use fresh processes instead of reusing a JVM.
- Keep everything fixed, switch runner image or JDK.
- Keep source and data fixed, switch dependency sandbox.
- Keep concurrency fixed, vary timeout to check if failures are deadline-driven.

| Experiment | Variable Changed | Factors Held Constant |
|---|---|---|
| Baseline | None | All recorded inputs |
| Seed sweep | Data/order seed | Source, config, workers, dependencies |
| Parallel check | Worker/thread count | Seed, fixture, source, and dependencies |
| Order check | Test order | Source, data, config, and worker count |
| Process lifecycle | Fresh JVM vs. reused JVM | Test, data, seed, and runtime |
| Environment comparison | Runner/OS/JDK | Source, command, data, and config |
| Dependency comparison | Service version or sandbox | Source, test, seed, and runner |

When a variable changes, record old/new values and rationale. Never use results from an experiment that changed multiple factors to claim a single root cause.

## 6. Checking Seeds and Random Data

If a test uses random input, log the seed to reproduce specific cases. Then separate two goals:
- **Replay seed:** Re-run the exact failing seed to verify reproducibility.
- **Seed sweep:** Run multiple different seeds to probe the input space that triggers failures.

Example:
 
```text
baseline_seed = 1042
replay_seeds = [1042, 1042, 1042]
sweep_seeds = [1043, 1044, 1045, 1046, 1047]
```

Do not treat the list above as a fixed rule; choose seed counts based on cost and the rarity of the condition being sought. For property-based testing, save both the seed and the shrunk counterexample if provided by the framework. A shrunk counterexample usually clarifies the failure condition far better than the initial random payload.

### 6.1. Verifying the Seed Actually Applied

- Log the seed at the start of the test run.
- Confirm the property/environment variable is read by the test harness.
- Check whether the test framework maintains separate seeds for order and data.
- Record the data-generation algorithm and random library version.
- Record test ID alongside seed if seeds are derived per test.
- Verify that replay runs generate identical inputs.

If the test does not log the effective seed, passing a seed on the command line does not prove the test used it.

## 7. Checking Test Order and Shared State

A test may pass alone yet fail after another test because the preceding test skipped cleanup, mutated static state, wrote shared data, or left messages in a queue.

Experiment:
1. Run the failing test alone using baseline settings.
2. Re-run the entire suite with the same order and seed.
3. Save the list of tests that ran before the failing test.
4. Run the suspected sequence in exact order.
5. Test controlled order inversions.
6. Narrow down preceding tests using delta debugging.
7. Inspect fixtures, static fields, caches, ThreadLocal, databases, and external resources.

If the test fails only after one specific test, save both tests and the data state between them. Running the failing test alone may fail to recreate the leftover state produced by its predecessor.

## 8. Checking Concurrency and Race Conditions

To uncover race conditions, hold data constant and step up concurrency under control. For instance, run with 1, 2, and 4 workers; do not jump straight from 1 to 32 because you will obscure the threshold where failures begin.

At each level, record:
- Worker count and thread pool size.
- Shard assignment and test order.
- Concurrent request/task count.
- Database connections, lock waits, and queue depth.
- CPU, memory, network, and service latency.
- Failure count, timeouts, and first-attempt results.

Parallel tests require isolated data and resources. If all workers write to the same customer, file, or queue, failures may be test interference rather than a production race condition. Document clearly which resources are shared and which have dedicated namespaces.

### 8.1. Stepping Up Load Incrementally

Example matrix:
 
| Level | Workers | Purpose |
|---|---:|---|
| W1 | 1 | Sequential baseline |
| W2 | 2 | Check low-level contention |
| W4 | 4 | Check common concurrency level |
| W8 | 8 | Check resource limits if environment permits |

This is an example, not a default prescription. Choose steps suited to runner and dependency capacity. Stop scaling up if services overload or the experiment threatens shared environments.

## 9. Choosing Run Counts Based on Detection Probability

No fixed repetition count fits every test. If failures are rare, 5 runs may be insufficient. If a test fails reliably, only a few runs confirm repeatability. Choose run counts based on target detection probability and execution cost.

Assume each independent run has failure probability p. The probability of observing at least one failure in n runs is:

```text
P(at least one failure) = 1 - (1 - p)^n
```

To achieve detection confidence C of observing at least one failure:

```text
n >= ln(1 - C) / ln(1 - p)
```

For example, for a 95% chance of observing at least one failure:
- If the true failure probability is 10%, roughly 29 runs are needed.
- If the true failure probability is 5%, roughly 59 runs are needed.
- If the true failure probability is 1%, roughly 299 runs are needed.

This calculation assumes independent Bernoulli trials with constant probability p across runs. In practice, consecutive runs can correlate via shared runners, caches, databases, load, or test ordering. Thus, these numbers serve as planning guidance, not a guarantee of catching rare failures.

### 9.1. When Zero Failures Are Observed

If n runs finish with zero failures, you cannot conclude the failure probability is 0. The approximate 3/n rule gives a 95% upper bound on failure probability when observing 0 failures in n independent runs:
 
```text
Approximate 95% upper bound = 3 / n
```

| Zero-Failure Runs | Approximate 95% Upper Bound |
|---:|---:|
| 10 | 30% |
| 30 | 10% |
| 100 | 3% |
| 300 | 1% |

For example, 30 consecutive passes are not enough to conclude the test has a failure rate below 1%. Results show only that no failure appeared in the observed sample; inference limits depend on independence assumptions and the test environment.

### 9.2. Reporting Observed Rates

If x failures occur in n runs:
 
```text
observed_failure_rate = x / n
observed_pass_rate = (n - x) / n
```

For example, 4 failures in 50 runs corresponds to an 8% observed failure rate. Always report both numerator and denominator, not just "8% flaky." With small samples or correlated runs, uncertainty is large. A Wilson interval or exact binomial interval can express the confidence range; never treat a point estimate as a universal fixed probability across environments.

### 9.3. Budgeting Runs

If each run averages t minutes, n runs consume roughly n × t worker-minutes for a single worker, excluding setup and queuing. With multiple workers, wall-clock time drops while resource cost rises.

Budget according to:
- Test and setup duration.
- Available runners/workers.
- Load dependencies can sustain.
- Storage for logs and artifacts.
- Target failure detection probability.
- Investigation timeline and defect severity.

Do not launch hundreds of runs against a shared environment if doing so creates load or side effects. Dedicated sandboxes, stubs, or replay fixtures can support parts of an experiment, provided differences from real environments are clearly documented.

## 10. Repeated Execution Commands and Isolated Artifact Storage

Every run needs a distinct output path. PowerShell example for a Maven test:
 
```powershell
$experimentId = "flaky-order-1042"
$testSelector = "OrderServiceTest#createsOrder"
$runCount = 10

for ($i = 1; $i -le $runCount; $i++) {
    $attemptId = "attempt-{0:D2}" -f $i
    $runDir = Join-Path "artifacts/$experimentId" $attemptId
    New-Item -ItemType Directory -Force -Path $runDir | Out-Null

    $startedAt = Get-Date -Format o
    & ./mvnw -pl order-service "-Dtest=$testSelector" test *>&1 |
        Tee-Object -FilePath (Join-Path $runDir "console.log")
    $exitCode = $LASTEXITCODE
    $finishedAt = Get-Date -Format o

    [pscustomobject]@{
        ExperimentId = $experimentId
        AttemptId = $attemptId
        StartedAt = $startedAt
        FinishedAt = $finishedAt
        ExitCode = $exitCode
        TestSelector = $testSelector
    } | ConvertTo-Json |
        Set-Content -Encoding utf8 (Join-Path $runDir "manifest.json")
}
```

This is an illustrative template. Real projects should add source revision, seed, runner, config reference, and test report path. Ensure each run resets fixtures or uses an isolated namespace per test design. Without data resets, repetitions may no longer share equivalent conditions.

Bash example:
 
```bash
experiment_id="flaky-order-1042"
test_selector="OrderServiceTest#createsOrder"
run_count=10

for i in $(seq 1 "$run_count"); do
  attempt_id=$(printf 'attempt-%02d' "$i")
  run_dir="artifacts/$experiment_id/$attempt_id"
  mkdir -p "$run_dir"

  started_at=$(date -u +%Y-%m-%dT%H:%M:%SZ)
  ./mvnw -pl order-service "-Dtest=$test_selector" test \
    > "$run_dir/console.log" 2>&1
  exit_code=$?
  finished_at=$(date -u +%Y-%m-%dT%H:%M:%SZ)

  printf '%s\n' \
    "attempt_id=$attempt_id" \
    "started_at=$started_at" \
    "finished_at=$finished_at" \
    "exit_code=$exit_code" \
    "test_selector=$test_selector" \
    > "$run_dir/manifest.txt"
done
```

These shell loops run each attempt in a separate build process. Add seed, fixture reset, tool versions, and artifact collection tailored to your harness. To keep the same JVM across multiple invocations, design a different test harness and document it explicitly as a same-process experiment.

### 10.1. Gradle Example

Running a test class:
 
```bash
./gradlew :order-service:test \
  --tests "com.example.order.OrderServiceTest" \
  --rerun-tasks
```

`--rerun-tasks` forces Gradle to execute the task for that invocation; it is not a command to retry individual failing tests. To obtain independent attempts, invoke the build in an outer loop and save separate artifacts. If using a retry plugin, document plugin settings, retry count, and per-attempt outcomes.

### 10.2. Separating Automatic Retries from Experiments

Retry plugins help detect fail-then-pass and keep pipelines running, but reports must be configured to retain each attempt. Inside an experiment, prefer separate runs per iteration so that:
- Each run has its own log, report, and exit code.
- Each iteration can reset fixtures.
- A single variable can be varied and tagged in metadata.
- Final passing results cannot mask earlier failures.

If runner retries must be used, save both raw attempt results and final job status.

## 11. Controlling Data and Side Effects Between Runs

Repeating a test can create duplicate data, send messages multiple times, or alter shared state. Before running, verify:
- Is the test idempotent?
- Does it create records, orders, payments, emails, or messages?
- Does cleanup run after failures?
- Can fixtures be safely reset?
- Is a namespace keyed by experiment/attempt used?
- Are there real dependencies with irreversible side effects?

Prioritize:
1. Dedicated database/schema for the experiment or run-scoped namespace.
2. Seeded fixtures with explicit teardown.
3. Stubs/sandboxes for external side effects where appropriate.
4. Snapshot restores before each attempt if exact initial state is needed.
5. Verifying cleanup and record/message counts after every iteration.

Never use production accounts or trigger real side effects just to increase run counts. When testing dependencies with side effects, use sandboxes and stay within approved run budgets.

## 12. Recording Results and Categorizing Failures

Every attempt should capture a minimum record:

| Field | Content |
|---|---|
| Experiment ID | Groups runs belonging to the same experiment |
| Test Run ID | Pipeline/run identifier |
| Attempt ID | Specific execution attempt |
| Source revision | Commit and patch |
| Test selector | Test/class/suite executed |
| Seed/order | Data seed and test order seed |
| Environment | Runner, OS, JDK, build tool |
| Parallelism | Worker, shard, thread count |
| Data | Fixture revision, snapshot, or namespace |
| Result | PASS/FAIL/ERROR/TIMEOUT/ABORTED |
| Failure signature | Assertion, exception, stack, or timeout point |
| Duration | Queue/setup/execution/teardown if available |
| Evidence | Reports, logs, traces, screenshots, and checksums |

Categorize failures by signature:
- Same assertion and same data.
- Same exception but different stack trace.
- Timeout on the same dependency.
- Timeouts at varying locations.
- Setup/teardown failure.
- Runner/infrastructure failure.
- Skipped or undiscovered test.

Two failures with the same exit code do not necessarily share the same cause. Compare failure signatures, stacks, test state, and dependency evidence.

## 13. Analyzing Experiment Results

A summary table should show both counts and conditions:
 
| Condition | Attempts | Failures | Observed Failure Rate | Notes |
|---|---:|---:|---:|---|
| Same seed, 1 worker | 30 | 0 | 0% | No failures observed in sample |
| Same seed, 4 workers | 30 | 4 | 13.3% | Signs of concurrency sensitivity |
| Varying seeds, 1 worker | 30 | 2 | 6.7% | Possible data/seed dependency |
| Same JVM, 10 iterations | 10 | 3 | 30% | Needs check for cumulative state |

These numbers are hypothetical examples, not empirical data. Do not compare rows as independent groups if they shared correlated runners, databases, or time windows. Store raw results so others can recompute metrics.

### 13.1. Signals from Results

- Fails consistently under identical conditions: check for regressions or consistently failing inputs.
- Fails sporadically with the same seed: examine timing, races, resources, or dependencies.
- Fails only with certain seeds: inspect data boundaries and shrink counterexamples.
- Fails only in parallel execution: check shared state, locks, database contention, and test isolation.
- Fails only in the same JVM: check static state, caches, ThreadLocal, and cleanup.
- Fails only on one runner: check OS, image, CPU, clock, filesystem, and network.
- Fails only after another test: check order dependency and fixture leakage.
- Failure rate rises with load: check capacity, timeouts, and retry amplification.

Signals guide investigation; they do not prove root cause on their own. Evidence from stack traces, logs, data state, and dependency metrics is still required.

## 14. Reducing Noise and Avoiding False Conclusions

### 14.1. Keep Conditions Sufficiently Stable

- Use the same commit and toolchain.
- Pin container image digests.
- Use explicit snapshot/fixture revisions.
- Record resolved config and secret reference versions.
- Record actual seed and test order.
- Record worker count and runner metadata.
- Fix clocks if goals allow.
- Measure dependency and runner load during each attempt.

Networks and scheduling cannot be fully controlled. Document uncontrolled variables and qualify conclusions accordingly.

### 14.2. Avoid Shared Resources Between Experiments and Other Workloads

Running an experiment repeatedly can warm databases, alter caches, or build queue backlogs. Running alongside other CI jobs introduces noise. Isolate namespaces and monitor resource contention. If isolation is impossible, log competing workloads and avoid treating observed rates as stable intrinsic properties of the test.

### 14.3. Do Not Stop as Soon as a Test Passes

If a test has rare failures, a few passes do not prove flakiness is gone. Specify run counts upfront or use a pre-agreed sequential stopping rule. Never keep running until you hit the desired outcome and stop there; that introduces selection bias.

If you must stop early due to cost or infrastructure risk, record the reason and sample count collected. Conclusions must reflect sample limitations.

## 15. Evaluating Effectiveness After Fixing a Flaky Test

To verify a fix, compare before and after under the same protocol:
- Same test selector and corresponding source context.
- Same run count or same detection-probability target.
- Same seed set or seed distribution.
- Same concurrency and runner class.
- Same fixtures and dependency versions.
- Same first-attempt failure classification rules.

An expanded condition set can verify the fix was not merely tuned to one seed. If failures previously appeared at 4 workers, post-fix verification must re-test at 4 workers and related levels.

Do not compare 100 pre-fix runs against 5 post-fix runs and claim the rate dropped dramatically. Reports must state sample sizes and confidence intervals or sample limitations.

## 16. Stopping Conditions and Next Steps

Stop the experiment when:
- The predetermined run count is reached.
- Enough failures have been observed to identify signatures and conditions.
- Dependencies or runners risk overload.
- Side effects exceed safe limits.
- Evidence is sufficient to move to deeper analysis.
- One variable shows clear correlation and warrants a dedicated confirmation experiment.

After stopping:
1. Package the manifest and raw attempt results.
2. Check for missing or overwritten artifacts.
3. Compute failure rates and state denominators explicitly.
4. Classify conditions with and without failures.
5. Document supported hypotheses and refuted hypotheses.
6. Choose the follow-up experiment or proceed to fixing the fault.
7. Preserve original evidence for auditability.

## 17. Sample Manifest for a Repeated-Run Experiment

A manifest helps others understand the protocol and reproduce identical conditions:
 
```yaml
experiment:
  id: flaky-order-1042
  objective: detect-concurrency-sensitive-failure
  test_selector: OrderServiceTest.createsOrder
  planned_attempts: 30

source:
  revision: 4f2a8d1
  working_tree_clean: true

execution:
  command: "./mvnw -pl order-service -Dtest=OrderServiceTest#createsOrder test"
  jdk: "21"
  worker_count: 4
  process_mode: fresh-jvm
  data_seed: 1042
  order_seed: 8831

environment:
  runner_image: "test-runner@sha256:..."
  database_snapshot: "snapshot-ref-1042"
  config_reference: "ci-test-config-v12"

results:
  attempts_completed: 30
  failures: 4
  passes: 26
  failure_signature: "inventory assertion mismatch"
  artifacts_path: "artifacts/flaky-order-1042/"
```

Values illustrate the structure only. Actual manifests must be generated from observed data; never fabricate commits, image digests, seeds, or failure signatures before running. If an attempt is aborted, record its status separately and do not count it as a pass.

## 18. Common Mistakes

| Mistake | Consequence | Prevention |
|---|---|---|
| Clicking Retry until pass | Masks first-attempt failures | Save every attempt and initial result |
| Not fixing seeds | Cannot reproduce failing inputs | Log and replay seeds |
| Running one seed and declaring all random paths safe | Leaves other seeds unexplored | Separate replay seeds from seed sweeps |
| Changing multiple variables at once | Cannot pinpoint the cause | Change one variable per experiment |
| Running only the test in isolation | Misses order/shared-state failures | Re-run original sequence or suite |
| Using only fresh processes | Misses in-JVM leaks/cumulative state | Add same-process repetitions |
| Scaling concurrency too fast | Overloads dependencies and adds noise | Step up concurrency gradually |
| Not resetting fixtures | Attempts run under different conditions | Restore snapshots or use isolated namespaces |
| Sharing artifact paths | Overwrites evidence | Dedicated directories per attempt |
| Reporting percentages only | Obscures sample size | Report failures/attempts and statistical limits |
| Treating 0 failures as non-flaky | Overstates certainty beyond evidence | State upper bounds and assumptions |
| Running until desired result appears | Selection bias | Pre-define run counts or stopping rules |
| Ignoring competing workloads | Confuses environment load with code bugs | Record runner/dependency metrics |

## 19. Controlled Repeated-Run Checklist

**Experiment design**
- [ ] Specific question and hypothesis defined.
- [ ] Fixed variables and varied variable identified.
- [ ] Run count chosen by target detection probability and budget.
- [ ] Stopping conditions defined before execution.

**Inputs and environment**
- [ ] Source revision and patches recorded.
- [ ] Command, selector, profile, and runtime version saved.
- [ ] Data seed, order seed, and fixture revision recorded.
- [ ] Resolved config and secret references stored securely.
- [ ] Dependencies, runner, OS, and concurrency recorded.
- [ ] Data/side effects isolated or reset between attempts.

**Execution and evidence**
- [ ] Each attempt has a unique Test Run ID/Attempt ID.
- [ ] First-attempt failure preserved.
- [ ] Logs, reports, and artifacts stored in non-overwriting paths.
- [ ] Exit codes, start/end times, and durations captured.
- [ ] Raw results kept for all attempts, including skipped/aborted.
- [ ] Metadata links attempts back to the parent experiment.

**Analysis**
- [ ] Reported failures/attempts and observed failure rate.
- [ ] Sample limits and independence assumptions stated.
- [ ] Failure signatures and conditions compared across groups.
- [ ] Zero failures not conflated with non-flaky proof.
- [ ] Post-fix results use a comparable protocol.
- [ ] Evidence bundle and manifest archived for traceability.

Controlled repeated execution turns ad-hoc retries into analyzable evidence. Hold inputs constant to confirm repeatability, then vary one factor at a time—such as seed, ordering, process mode, or concurrency—to locate triggering conditions. Size run counts by detection probability and cost, report both failures and total attempts, preserve first-attempt results, and store isolated artifacts per run. Teams can then evaluate flakiness with data, steer investigations accurately, and validate fixes without obscuring initial failures.
