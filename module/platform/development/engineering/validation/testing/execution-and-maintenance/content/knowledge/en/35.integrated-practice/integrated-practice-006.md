# Investigating a CI-Only Test Failure with Complete Evidence

A test passing repeatedly on a developer machine but failing in CI is an investigation trigger, not a reason to immediately increase timeouts or rerun until green. CI may use a different runtime, timezone, data, dependencies, configuration, resource limits, and parallelism level than a local machine. Tests can also depend on execution order, shared state, or background worker timing. Without preserving evidence from the first failure, each rerun can erase traces of the conditions that triggered the failure.

The goal of the investigation is to connect **a specific failure** to the exact source revision, artifact, test invocation, environment, data, and dependency state; and from there test hypotheses via controlled experiments. The final conclusion must distinguish product defects, test defects, flaky behavior, infrastructure failures, and artifact/configuration mismatches. After fixing, it must be demonstrated that the test reproduces the old scenario, passes on the new artifact, and does not break related behavior.

## 1. Practice Scenario and Investigation Objectives

Suppose test `checkout.expired-voucher.rejects-at-midnight` passes on the developer's machine but fails in CI. The CI report logs:

```text
Test: checkout.expired-voucher.rejects-at-midnight
Expected: VOUCHER_EXPIRED
Actual:   CHECKOUT_ACCEPTED
Run:      ci-2026-1211-1842
Attempt:  1
Commit:   8f1a2d7c4e...
```

The test checks a voucher expiring on the current date. The developer's machine runs in timezone `Asia/Ho_Chi_Minh`; the CI runner runs in UTC. Production code calls `LocalDate.now()` without passing a `Clock` or `ZoneId`. If execution occurs around UTC midnight, the two environments can observe two different calendar dates. However, this is still only a hypothesis. Evidence on timestamps, timezone, input fixtures, commit, and runtime must be collected before concluding.

The investigation needs to answer:

1. Did CI run the exact expected commit and artifact?
2. Which test, invocation, and assertion failed?
3. What were the input conditions and data of the failing run?
4. How does the CI environment differ from local in relevant ways?
5. Does the failure reproduce consistently, appear only under parallel execution, or depend on timing?
6. Which hypotheses are supported or refuted by evidence?
7. After the fix, can the exact failure scenario and regression scope be verified?

## 2. Investigation Principle: Preserve Evidence Before Rerunning

The first failure is usually the most valuable piece of evidence. A rerun may execute on a different worker, with altered data, warm caches, recovered dependencies, or at a different time of day. Therefore:

- Preserve the original CI run, raw test report, stdout/stderr, and artifacts before rerunning.
- Record run ID, job ID, test case ID, invocation ID, attempt ID, and timestamp.
- Record source commit, build ID, package/image digest, and deployment revision if applicable.
- Save environment manifest, config revision, feature flags, and dependency versions; redact secrets.
- Record fixture/seed, test order, worker ID, concurrency, and observed data.
- Create a separate rerun with a new ID and link it to the initial failure.

Do not overwrite the old report with the rerun's report. Do not simultaneously change timeout, fixture, concurrency, and code and then claim the root cause was found based on a passing result.

## 3. Classifying Failures Before Choosing a Fix

A test failing in CI can belong to one of the following categories:

| Category | Typical Indicator | Required Evidence |
|---|---|---|
| Product regression | Assertion receives actual violating requirement/contract. | Sourced expected, actual, source/artifact identity, and trace/logs. |
| Test defect | Incorrect fixture, assertion, selector, or setup. | Test design, test data, stack trace, and contract. |
| Flaky behavior | Same conditions produce different outcomes across attempts. | Attempt history, seed, timing, worker, and dependency state. |
| Environment mismatch | Runtime, timezone, locale, OS, or resources differ from local. | Environment manifest and controlled comparison. |
| Infrastructure failure | Worker lost, service unavailable, network or storage error. | Runner/infra logs, health checks, resource metrics. |
| Artifact/config mismatch | CI ran the wrong build, dependency, or flag. | Commit, build ID, digest, lockfile, and config revision. |
| Test selection/reporting defect | Test filtered out, run twice, or results not collected. | Planned manifest, executed list, and raw report. |

Do not conclude "CI flaky" solely because it passes locally. If CI fails consistently with the same input and artifact, that may be a deterministic regression triggered by the environment. If a test fails and passes on rerun under the same conditions, investigate non-determinism and preserve the first-attempt result.

## 4. Pinpointing the Exact Test and Failing Invocation

First, locate the failure at the test invocation level rather than relying solely on the pipeline summary.

Collect at minimum:

- Stable test case ID and framework test ID/node ID.
- Test name, class/module, file path, and parameterized data case.
- CI run ID, workflow/job/step ID, worker/shard ID.
- Invocation ID and attempt ID; mark first attempt vs. retry.
- Test start/end timestamps, duration, and timeout phase.
- Raw result: failed assertion, error, timeout, cancelled, skipped, or not-run.
- Stack trace, expected/actual, and assertion location.
- Test selection/filter expression and list of planned tests.

If the test is parameterized, record the specific input case. If the test ran via shards, record the shard assignment. If the report contains only the method name, inspect the raw runner report to identify the exact invocation.

### 4.1. Reconciling Planned and Executed Tests

The pipeline may report a suite failure while the test under investigation never ran; or a test ran twice due to retry orchestration. Reconcile the test manifest against the actual report:

- Which tests were selected?
- Which tests started and finished?
- Which tests were skipped, filtered, cancelled, or missing results?
- Were any tests retried? Retried by the runner or by the workflow?
- Did the report aggregator merge attempts improperly?

`NOT_RUN` or `MISSING_RESULT` is not `PASSED`. Without a valid result, there is no evidence the test was verified.

## 5. Locking the Exact Source, Build, and Artifact

A test report is only meaningful when knowing which code actually ran.

Record:

| Identity | Example | Purpose |
|---|---|---|
| Source revision | Git commit SHA | Identifies source code. |
| Change reference | PR/merge request/issue ID | Links change to defect. |
| Build ID | CI build UUID/number | Identifies pipeline creating artifact. |
| Package version | `2.18.0-rc.3` | Identifies published package. |
| Artifact digest | SHA-256/container digest | Identifies immutable artifact content. |
| Dependency lock | Lockfile checksum/SBOM | Identifies resolved dependencies. |
| Deployment ID | Release/deploy revision | Identifies deployed artifact. |
| Config revision | Config/flag version | Identifies configuration affecting behavior. |

Do not rely solely on a branch name or mutable tag like `latest` as evidence. Branches can move; tags can point to a different image. If local runs a source tree while CI runs a built package, the two may not execute the same content.

### 5.1. Verifying Build Provenance

Check the actual checkout commit, build logs, dependency lockfile, compiler/runtime, and artifact digest. Verify caches did not serve a stale package and the build did not pull the wrong artifact from a prior job.

If tests run in a container, record the image digest and base image version. If tests run against a package, save the package checksum. Reruns must be recorded as new runs and clearly state which artifact they used.

### 5.2. Checking Config and Feature Flags

Two runners with the same image digest can still exhibit different behavior due to environment variables, feature flags, secret scopes, endpoints, or config maps. Save necessary sanitized key/values, config revision, and flag states. Do not write secrets, tokens, or credentials into the evidence bundle.

## 6. Collecting Evidence from CI

An evidence bundle should contain enough data for another person to reconstruct the failure without relying on the investigator's memory.

| Evidence | Content | Question Answered |
|---|---|---|
| Test report | Raw JUnit XML/JSON, status, duration, assertions, parameters | Which test failed and where? |
| Runner log | Command, filters, worker, setup/teardown, stdout/stderr | How did the test actually run? |
| Application log | Correlation ID, errors, state transitions | What did the application do? |
| Distributed trace | Spans, services, latency, dependencies | Which service slowed down or errored? |
| Environment manifest | OS, runtime, timezone, locale, CPU/memory | How does CI differ from local? |
| Artifact metadata | Commit, build, digest, lockfile | Is it the right version? |
| Test data manifest | Fixture ID, seed, schema, namespace | What data did the test use? |
| Infrastructure telemetry | Worker health, disk, memory, network, queues | Did the runner/dependency have issues? |
| Screenshot/video | UI state, browser console/network | What did the UI display at failure time? |
| Rerun record | New attempt, changed conditions, and results | Is the failure deterministic? |

### 6.1. Keeping Raw Evidence and Metadata

Save the original report before aggregators transform statuses. Record checksums, artifact URIs, timestamps, and retention policies. If reports are aggregated, retain links to the raw reports of each shard/attempt.

### 6.2. Logs Must Have Correlation

Attach test case ID, run ID, invocation ID, attempt ID, and correlation ID to the log context where appropriate. For async jobs or message consumers, save job ID/message ID and trace ID. Without correlation, logs from another test can be mistaken for the cause of the failure.

### 6.3. Capturing State Before Cleanup

If the failure involves a database, queue, filesystem, or container, capture necessary state before teardown deletes fixtures. Collect only minimal, sanitized data while respecting environment access permissions.

## 7. Comparing CI and Local Environments

Do not assume "same code" means "same environment." Create a manifest and compare by category.

| Category | Information to Compare |
|---|---|
| OS/architecture | Linux/Windows, kernel, CPU architecture, container base image. |
| Runtime/toolchain | JDK/Node/Python, compiler, test runner, browser/driver. |
| Time | UTC offset, timezone database, system clock, locale. |
| Dependency | Lockfile, resolved versions, plugins, native libraries. |
| Resource | CPU/memory quotas, disk, file descriptors, thread/process limits. |
| Data | Database engine/version, schema migrations, seed, collation, isolation. |
| Network | DNS, proxy, TLS, service endpoints, rate limits, firewalls. |
| Config | Environment variables, feature flags, config revision. |
| Execution | Test command, filters, sharding, parallelism, retries, worker count. |

Do not compare with a single statement like "local uses Windows, CI uses Linux" and conclude the OS is the cause. Identify which specific difference explains the actual result and verify it with a controlled experiment.

### 7.1. Timezone and Locale

Tests for expiration dates, calendars, number formatting, currency, and strings can depend on default timezone/locale. Log timestamps with explicit timezones and the runner's system zone. For business logic, prefer injecting `Clock`/`ZoneId` and deterministic fixtures instead of relying on the machine clock.

### 7.2. Runtime and Dependencies

Newer runtimes can alter behavior around encoding, TLS, reflection, garbage collection, or scheduling. Unpinned dependencies may resolve differently between local and CI. Compare lockfiles, plugin versions, and the actual runtime, not just dependency declaration files.

### 7.3. Resource Limits and Concurrency

CI runners may have CPU/memory limits, shared hosts, or run multiple shards. This can expose overly tight timeouts, race conditions, lock contention, pool exhaustion, and missing cleanup. Collect resource metrics and worker concurrency during the same run.

## 8. Inspecting Data, Fixtures, and Shared State

A test can pass locally because the database is clean, yet fail in CI because leftover data from a previous run or another worker exists.

Check:

- Does the test create its own data or rely on pre-existing records?
- Are IDs fixed and shared across multiple workers?
- Do queries filter properly by test namespace/correlation ID?
- Does the fixture depend on another test running beforehand?
- Does cleanup run completely when assertions fail?
- Do async workers still read fixtures after teardown deletes data?
- Does transaction rollback cover worker threads/connections?
- Does the test depend on ordering or shared static state?

### 8.1. Creating Dedicated Namespaces

Each invocation should own its own namespace or IDs for customers, orders, messages, files, and object storage keys. If using a random seed, record the seed in the report. Do not use fixed IDs on a shared CI database when tests run in parallel.

### 8.2. Cleanup in the Right Order

Stop spawning new tasks, wait for or cancel running tasks within a deadline, close subscriptions/connections, and only then delete data owned by the test. Cleanup must delete only resources owned by the test and should be idempotent.

### 8.3. Checking Transaction Boundaries

Transaction rollback on the test thread does not automatically roll back transactions opened by background workers. If the test sends a message and a worker writes to the database, use explicit fixture namespaces and cleanup on both sides.

## 9. Investigating Timing, Async, and Race Conditions

Tests failing only under high CI load often tempt people to raise timeouts. First determine what the test is waiting on and which task has not completed.

Collect:

- Start/end timestamps of each phase: setup, action, wait, assertion, teardown.
- Awaited condition, deadline, poll interval, and final state.
- Job/message ID, attempt, queue lag, and worker status.
- Thread dumps or active tasks on timeout.
- CPU, memory, connection pool, lock waits, and disk I/O.
- Test ordering and concurrency level.

Replace fixed `sleep` calls with condition waits or completion signals. Polling should only read state; do not place side effects inside callbacks that run multiple times. Timeouts must be large enough for actual SLO/latency while remaining bounded with useful diagnostics.

### 9.1. Testing Sequential vs. Parallel Runs

Run the same test on the same artifact and fixture:

1. Standalone with one worker.
2. In the suite with parallelism disabled.
3. With normal CI concurrency.
4. With controlled higher concurrency if needed to reproduce.

If it fails only in parallel, prioritize checking shared data, static mutable state, shared ports/files, locks, and resource contention. Do not default to serializing the entire suite as a fix; identify the conflicting resource or state.

### 9.2. Repeated Runs with Attempt Tracking

Repeat the same test to measure stability, ensuring each attempt has its own ID. Preserve first failure, seed, worker, and conditions. If the first attempt fails and subsequent ones pass, record a flaky signal; do not erase the initial failure from the report.

## 10. Checking External Dependencies and Network

CI may run in a different network segment than local. A test calling external services may encounter slow DNS, different TLS certificates, proxies, rate limits, or unstable sandboxes.

Check:

- Actual endpoints and DNS resolution.
- TLS/certificate chain and system time.
- Proxy/firewall/network policies.
- Service health/readiness and dependency versions.
- Rate limits, quotas, sandbox accounts, and account data.
- Request/response metadata, latency, and correlation IDs.
- Timeouts at client, proxy, gateway, and server.

If the dependency is outside test scope, use a controlled fake/stub to reduce variance. If the goal is an integration/contract test, keep the real dependency using a stable sandbox, isolated data, and recorded versions. Do not turn integration tests into unit tests just to make the pipeline green.

## 11. Controlled Investigation Procedure

Follow the steps below. Each step must produce clear evidence or a clear decision.

### Step 1: Preserve the First Failure

Download raw reports, logs, traces, environment metadata, and artifact references. Record test/run/invocation/attempt IDs. Do not rerun before saving evidence.

### Step 2: Confirm the Exact Target

Verify source SHA, build ID, artifact digest, dependency lockfile, deployment/config revision, and test selector. Confirm the test actually ran on the expected artifact.

### Step 3: Identify the Failure Phase

Distinguish setup, test action, assertion, wait/timeout, teardown, runner, and report aggregation. Read the raw stack trace and last observed state.

### Step 4: Compare CI vs. Local

Create an environment diff. Prioritize differences related to the failure: timezone for date tests, locale for formatting, concurrency for races, runtime/dependencies for behavior, resources/network for timeouts.

### Step 5: Write Refutable Hypotheses

Each hypothesis should state:

- What observation makes the hypothesis plausible?
- If true, what result will appear?
- If false, what result will refute it?
- What minimal experiment distinguishes this hypothesis from other causes?

### Step 6: Reproduce in an Equivalent Environment

Use the same commit, artifact/container digest, dependencies, fixtures, config, and command. If an identical CI environment cannot be created, document the remaining differences.

### Step 7: Change One Variable at a Time

Vary timezone, parallelism, seed, resource limits, or dependencies one by one. Do not change multiple factors at once, as you will lose the ability to attribute the cause.

### Step 8: Identify Root Cause and Classify

There must be evidence explaining the failure, not just a workaround that makes the test pass. Record the root cause, contributing factors, and remaining unknowns.

### Step 9: Fix and Create Regression Protection

Fix code/test/infra at the right boundary. Add a regression test reproducing the scenario, ensuring it fails on the buggy state if possible and passes after the fix.

### Step 10: Verify the Fix and Close the Investigation

Run the test standalone, in the suite, at appropriate concurrency, and on the new artifact. Run regression per blast radius, verify report identity, and save evidence. Close the defect when verification criteria are met.

## 12. Experiment Matrix to Distinguish Hypotheses

Intentionally vary one factor and record results. Example:

| Experiment | Held Constant | Variable Changed | Meaningful Outcome |
|---|---|---|---|
| A. Baseline | Commit, artifact, fixture, config | Run in exact CI environment | Confirms whether failure reproduces. |
| B. Serial | Same artifact and fixture | Parallelism = 1 | Passing suggests shared state/race/resource contention. |
| C. Timezone | Same artifact, data, command | CI zone vs. local zone | Differing results support the timezone hypothesis. |
| D. Fixed clock | Same test scenario | Inject fixed clock/instant | Stabilizing results shows test depended on system clock. |
| E. Resource | Same artifact and workload | Different resource quotas | Differences support resource pressure hypothesis. |
| F. Dependency | Same artifact and test input | Pinned dependency version/endpoint | Isolates dependency/network impact. |
| G. Repeat | Same conditions | Multiple attempts with distinct IDs | Measures failure variability and flaky behavior. |

Not every experiment needs to run. Pick the test with the highest discriminating power based on initial evidence. Stop once root cause is sufficiently proven and the fix is verified.

## 13. Complete Investigation Example: Timezone Altering Expiration Date

### 13.1. Initial Evidence

CI fails on the expired voucher test. Raw report shows expected `VOUCHER_EXPIRED`, actual `CHECKOUT_ACCEPTED`. The test ran at `2026-12-11T00:30:00+07:00`, equivalent to `2026-12-10T17:30:00Z`. The fixture sets `expiresOn = 2026-12-10` under the business timezone rule `Asia/Ho_Chi_Minh`.

Environment manifest:

| Attribute | Local | CI |
|---|---|---|
| Commit | `8f1a2d7c4e...` | `8f1a2d7c4e...` |
| JDK | 21 | 21 |
| Default timezone | `Asia/Ho_Chi_Minh` | `UTC` |
| Locale | `vi_VN` | `en_US` |
| Database schema | 117 | 117 |
| Test data | Fixture `voucher-exp-10` | Fixture `voucher-exp-10` |
| Test command | Surefire selected test | Surefire selected test |

Commit, runtime, schema, and fixture match; timezones differ. This makes the timezone hypothesis worth testing, though we still must verify that the code uses the default timezone.

### 13.2. Inspecting Code and Contract

The code currently uses:

```java
LocalDate today = LocalDate.now();
boolean expired = voucher.expiresOn().isBefore(today);
```

The business rule specifies expiration dates are evaluated in the selling market's timezone. Using the host's default timezone causes the same instant to yield a different `today`. The test was unintentionally relying on the runner's machine timezone.

### 13.3. Confirmatory Experiment

Run the same test and fixture inside the same container/artifact:

- Set timezone `Asia/Ho_Chi_Minh`: test passes.
- Set timezone `UTC`: test fails at the instant mentioned above.
- Inject fixed instant and business zone into the service: result stabilizes per business rule.

The experiment changed a single variable on the same artifact/data. Results support the timezone hypothesis; the root cause is logic using host default timezone instead of the defined business timezone.

### 13.4. Fixing at the Right Boundary

Inject a `Clock` configured with the business rule zone:

```java
public final class VoucherExpiryService {
    private final Clock clock;

    public VoucherExpiryService(Clock clock) {
        this.clock = clock;
    }

    public boolean isExpired(Voucher voucher) {
        LocalDate businessToday = LocalDate.now(clock);
        return voucher.expiresOn().isBefore(businessToday);
    }
}
```

Initialize the production clock with the explicitly configured zone:

```java
Clock businessClock = Clock.system(ZoneId.of("Asia/Ho_Chi_Minh"));
```

In tests, use a fixed clock:

```java
Clock fixedClock = Clock.fixed(
    Instant.parse("2026-12-10T17:30:00Z"),
    ZoneId.of("Asia/Ho_Chi_Minh")
);
```

Tests should verify boundaries before, on, and after the expiration date. Inclusive/exclusive rules must come from requirements; the example uses `isBefore`, meaning the voucher remains valid throughout `expiresOn` and expires the next day. If the business rule defines otherwise, both expected and implementation must reflect that rule.

### 13.5. Verification After Fix

- Run the regression test with fixed clock against the buggy version and confirm it catches the bad behavior if the baseline can be run.
- Run on the new artifact and verify the result follows the business timezone.
- Run the same test with default timezone UTC and `Asia/Ho_Chi_Minh`; business outcome must not depend on host timezone.
- Run before/on/after expiration date tests, timezone boundary tests, and related checkout API tests.
- Confirm artifact digest and CI report match the exact version.
- Save evidence along with commit, build, fixture, instant, and zone.

## 14. Second Example: Test Failing Only Under Parallel Execution

A test creates a customer with email `ci-test@example.test` and checks that registration succeeds. Local standalone execution passes; CI runs multiple workers and occasionally receives `EMAIL_ALREADY_EXISTS`.

Evidence shows two invocations on different workers using the same email against the same shared database. One test's cleanup deletes the customer while the other test is reading it. This is shared test data and a cleanup race, not a reason to retry registration.

Verification steps:

1. Record invocation ID, worker ID, fixture email, and database record timestamps.
2. Run sequentially: failure disappears.
3. Run in parallel: two invocations create the same email and reproduce the conflict.
4. Change email per test namespace/UUID: test stabilizes under parallel execution.
5. Verify cleanup deletes only records owned by the invocation.

The fix is to create isolated fixtures, query by invocation ID, and clean up by owner. If email uniqueness is a business invariant, keep the assertion checking uniqueness; do not change expected to "registration may fail randomly."

## 15. Commands and Controlled Reruns

Exact commands depend on the build tool and CI config. With Maven Surefire, example running one test:

```bash
./mvnw -B -Dtest=VoucherExpiryServiceTest#rejectsExpiredVoucher test
```

Running a related suite/module:

```bash
./mvnw -B -pl checkout-service -am verify
```

Notes:

- Use the exact checkout/commit and JDK as CI.
- Use the exact sanitized profile/config.
- If CI uses a container, run the same image digest or pinned image version.
- Do not add `-DskipTests`, and do not change filters outside experiment goals.
- Save command, exit code, stdout/stderr, and reports.
- Every rerun must have a new run/attempt ID and record the changed variable.

To test timezone on Unix-like environments, set the variable for a single test process:

```bash
TZ=UTC ./mvnw -B -Dtest=VoucherExpiryServiceTest test
TZ=Asia/Ho_Chi_Minh ./mvnw -B -Dtest=VoucherExpiryServiceTest test
```

Do not assume every JVM/library reads the `TZ` variable identically across all containers. Log `ZoneId.systemDefault()` from the test process itself and inspect the runtime image. In production code, inject `Clock`/`ZoneId` so behavior does not rely on implicit host settings.

## 16. Evidence Bundle and Investigation Report Template

A bundle can be organized by run ID:

```text
evidence/ci-2026-1211-1842/
  manifest.yml
  test-results/
    raw-junit.xml
    selected-tests.txt
  logs/
    runner.log
    application.log
  traces/
    trace-reference.json
  environment/
    ci-manifest.json
    local-manifest.json
  data/
    fixture-manifest.json
  experiments/
    timezone-utc.json
    timezone-business-zone.json
  screenshots/
    failure-state.png
```

Example manifest:

```yaml
investigation_id: QA-1842
initial_failure:
  run_id: ci-2026-1211-1842
  job_id: checkout-regression-linux
  test_case_id: checkout.expired-voucher.rejects-at-midnight
  invocation_id: inv-1842-01
  attempt_id: attempt-1
  status: FAILED
source:
  revision: 8f1a2d7c4e...
  build_id: ci-build-1842
  artifact_digest: sha256:<full-digest>
environment:
  os_image: ubuntu-24.04
  jdk: 21
  timezone: UTC
  locale: en_US
  config_revision: cfg-117
test_data:
  fixture_id: voucher-exp-10
  seed: 1842
evidence:
  test_report: test-results/raw-junit.xml
  runner_log: logs/runner.log
  environment_manifest: environment/ci-manifest.json
  local_manifest: environment/local-manifest.json
hypothesis:
  name: host-default-timezone
  status: CONFIRMED
  supporting_experiment: experiments/timezone-business-zone.json
root_cause: Application used host default timezone instead of business timezone.
fix:
  change_reference: PR-1842
  verification_run: ci-2026-1211-1907
  result: PASSED
```

Values are illustrative. Use full digests and real URIs/checksums in reports. Do not record credentials or sensitive payloads. If root cause is unconfirmed, use status `UNCONFIRMED` and note missing evidence.

### 16.1. Investigation Report Should Follow This Structure

- **Impact:** which tests/gates/releases are affected?
- **Observed failure:** expected, actual, timestamp, and run.
- **Identity:** source, build, artifact, environment, and test IDs.
- **Evidence:** report/log/trace/data/resource metadata.
- **Hypotheses:** each hypothesis and supporting/refuting evidence.
- **Root cause:** proven cause and contributing factors.
- **Fix:** code/test/infra changes and rationale.
- **Verification:** fail-before-fix test if applicable, pass-after-fix, regression scope.
- **Limitations:** parts not reproduced or not checked.
- **Follow-up:** owner, defect, action, and due date.

## 17. Distinguishing Workarounds from Root-Cause Fixes

A change that makes the pipeline pass does not necessarily address the cause.

| Common Workaround | Why It Is Insufficient | Sustainable Fix to Aim For |
|---|---|---|
| Increase sleep/timeout | Can mask races or incomplete services. | Wait for condition/event, check dependencies and deadlines. |
| Run entire suite sequentially | Hides shared state and loses concurrency. | Isolate fixtures/resources; serialize only un-isolatable resources. |
| Retry multiple times | Masks flakiness and first failures. | Preserve attempt history, find variance cause. |
| Remove test from suite | Loses evidence and risk coverage. | Fix test/infra; temporary quarantine with owner/expiry if needed. |
| Change expected to match actual | Can legitimize a product regression. | Verify contract and fix right implementation/test. |
| Increase entire runner resources | Can mask leaks or contention. | Measure resources, find leaks/parallelism and bound properly. |
| Pin runner timezone | Can mask logic relying on default zone. | Inject business clock/zone and test multiple timezones. |

Workarounds can reduce impact during investigation, but residual risk, owner, and resolution deadline must be documented. Do not report root cause fixed if only a workaround exists.

## 18. When to Open a Product Defect, Test Defect, or Infra Issue?

Create records matching ownership and cause:

- **Product defect:** actual violates requirements/contract; link test evidence and source/artifact.
- **Test defect:** improper fixture, assertion, synchronization, selector, or cleanup; preserve test ID and failure history.
- **Infrastructure issue:** runner, network, service dependency, storage, or resources failed to meet expectations; attach run/worker/infra evidence.
- **Build/config issue:** artifact, dependency, feature flag, or deployment did not match expectations.
- **Flaky investigation:** same conditions produce unstable outcomes; save attempts and quarantine status if applied.

One investigation may spawn multiple related issues if both a product defect and a test harness defect exist. Avoid dumping everything into one ownerless "CI flaky" ticket.

## 19. Criteria for Confirming an Investigation Is Complete

Close an investigation only with sufficient supporting evidence:

- [ ] First failure and raw evidence are saved.
- [ ] Exact test, invocation, attempt, and failure phase are identified.
- [ ] Source revision, build ID, and artifact digest are verified.
- [ ] Environment/config/dependency/data differences are documented.
- [ ] Key hypotheses are tested or explicitly marked undetermined.
- [ ] Root cause is supported by evidence, not just a workaround.
- [ ] Fix has owner/change reference and appropriate regression test.
- [ ] Test ran on the exact new artifact and report is linked.
- [ ] Blast-radius regression scope ran or has an approved exception.
- [ ] Skips, retries, infra errors, and missing results are reported separately.
- [ ] Evidence bundle has URIs/checksums and contains no secrets.
- [ ] Remaining limitations and follow-ups are clearly documented.

If not reproducible on the buggy version, record `BASELINE_NOT_REPRODUCED`; if evidence is insufficient, record `INCONCLUSIVE`. Do not flip these statuses to `VERIFIED` solely because a rerun passed.

## 20. Anti-Patterns to Avoid

| Anti-Pattern | Consequence | Appropriate Practice |
|---|---|---|
| Rerunning before saving evidence | Loses state and logs of first failure. | Preserve reports/logs/traces before rerun. |
| Reading only pipeline summary | Unknown which invocation/attempt failed. | Open raw test report and selected-test manifest. |
| Relying on branch name | Cannot identify exact source. | Save commit SHA/build ID/digest. |
| Comparing local and CI by gut feel | Changes without testable hypotheses. | Create environment manifest/diff. |
| Changing multiple variables in one rerun | Unknown which change had effect. | Change one factor per experiment. |
| Increasing sleep to turn green | Masks timing/race, increases runtime. | Condition wait or completion signal. |
| Running serially and declaring fixed | May merely dodge a shared-state bug. | Re-verify concurrency and isolate data. |
| Retrying until pass | Masks flaky or infra failures. | Preserve first attempt and classify every attempt. |
| Putting secrets into log bundles | Creates security risk. | Redact and use credential-safe metadata. |
| Closing investigation with only a workaround | Root cause remains. | Record residual risk, owner, and follow-up. |

## 21. Practice Checklist for a CI-Only Failure

### Preservation and Identification

- [ ] Saved raw report, stdout/stderr, logs, and traces of the first failure.
- [ ] Recorded test case ID, framework ID, invocation ID, attempt ID, and worker.
- [ ] Recorded run/job/step ID, timestamp, test command, and filters.
- [ ] Recorded commit SHA, build ID, package/image digest, and dependency lock.

### Environment and Data

- [ ] Recorded OS/runtime/toolchain, timezone, locale, and resource limits.
- [ ] Recorded redacted config/feature flags and config revision.
- [ ] Recorded fixture ID, seed, namespace, schema, and dependency versions.
- [ ] Compared local/CI via manifest rather than guesswork.
- [ ] Checked test ordering, parallelism, shared state, and cleanup.

### Investigation and Verification

- [ ] Identified failure phase and expected/actual.
- [ ] Wrote refutable hypotheses.
- [ ] Ran controlled experiments changing one variable at a time.
- [ ] Kept rerun/attempt results separate.
- [ ] Identified root cause or explicitly recorded `INCONCLUSIVE`.
- [ ] Created regression test and verified on artifact containing the fix.
- [ ] Ran regression scope and saved the evidence bundle.

## 22. Maintaining Investigation Workflows in CI/CD

Standardize evidence bundles in the pipeline so every failure has raw test reports, run/attempt IDs, commit/build/artifact identity, environment manifest, and log references. Reporters should emit stable test case IDs alongside framework ID, invocation, and attempt. Orchestrators must preserve planned/executed test lists, retry history, and worker/shard assignments.

For critical suites, save an environment manifest per run and log config/feature flag revisions. Collect resource metrics and trace correlation for integration/asynchronous tests. Configure appropriate retention so evidence remains available when defects surface late; apply redaction before storing artifacts.

Track metrics such as CI-only failure rate, first-attempt pass rate, flaky invocation rate, missing-result rate, triage time, time-to-root-cause, and percentage of investigations with complete evidence. Do not use these metrics to assign individual blame; use them to find weaknesses in test design, environments, observability, and orchestration.

A good investigation ends with a verifiable explanation: which test failed, on which artifact, under which conditions, why those conditions produced the failure, and what evidence confirms the fix. When evidence is collected systematically, CI-only failures become opportunities to improve determinism and traceability across the entire testing process.
