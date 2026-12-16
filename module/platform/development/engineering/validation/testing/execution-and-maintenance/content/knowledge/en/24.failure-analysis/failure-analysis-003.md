# Reproducing Failed Tests with Saved Commands, Data, and Configurations

A test is truly useful only when the team can understand why it failed and reproduce the conditions that caused the error. Rerunning a test via a Retry button sometimes makes the failure vanish, yet it does not prove the cause is gone. The rerun might use a different commit, mutated data, a new seed, a different test order, different config, or a recovered dependency.

To reproduce a failure, preserve three input groups: **execution command**, **data state**, and **environment configuration**. You must also record the source revision, tool versions, dependencies, test selection, seed, execution order, and evidence from the initial failure. When these inputs are stored under a single Test Run ID, the team can reconstruct the same conditions and distinguish genuine regressions from environmental or non-deterministic glitches.

## 1. What Does Reproducing a Failure Mean?

Reproducing a failure means re-executing the same test under sufficiently equivalent conditions to observe the same failure behavior. The goal is not necessarily to replicate identical timestamps, process IDs, or absolute log ordering; the goal is to preserve every factor that influences the outcome.

A reliable reproduction must answer:
- Which source code ran?
- Which command launched the test and which test selector was applied?
- What initial data did the test receive?
- Which configuration and feature flags were active?
- Which runtime, build tool, dependency, and service versions were used?
- With what seed, order, and concurrency did the test run?
- Did the failure occur in an assertion, timeout, setup, teardown, or infrastructure?
- What evidence confirms the new run matches the original failure?

Not every failure reproduces immediately. A race condition may occur only under parallel execution; a timing bug may depend on clock or network behavior; a data bug may require a state snapshot captured before the test mutated records. Therefore, distinguish **reproducing the same conditions**, **recreating the same symptom**, and **identifying the root cause**. These are three distinct levels of evidence.

## 2. Distinguishing Regressions, Flaky Tests, and Environment Failures

| Failure Type | Common Signals | Verification Method |
|---|---|---|
| Regression | Starts appearing after a source/config/dependency change; repeats consistently with the same inputs | Compare good and bad revisions; run the same test and data |
| Flaky test | Same revision and configuration, yet results vary across runs | Save all attempts, seeds, order, workers, and timing |
| Environment failure | Depends on runner, network, quotas, services, or system resources | Compare environments, service health, and resource metrics |
| Data-dependent failure | Occurs only with a specific database state, fixture, or payload | Restore snapshot/seed and inspect pre-test data |
| Order-dependent failure | Occurs only after another test or in a specific sequence | Save execution order and rerun the relevant test chain |
| Concurrency failure | Occurs only with multiple workers/threads | Preserve concurrency, sharding, and resource sharing from the failing run |
| Time-dependent failure | Involves dates/times, timezones, clocks, or deadlines | Fix the clock and record timezone/locale |
| External dependency failure | API, broker, database, or sandbox returns abnormal errors | Save endpoint/version/correlation ID and dependency health state |

A test passing on a second run does not automatically prove the first failure was a false positive. The second run may have encountered different data state or missed the race window. Keep reports and artifacts from every attempt for comparison.

## 3. Preserving Evidence Immediately Upon Failure

Before clicking rerun, save the failure evidence:
- Full console output, exit code, and run timestamps.
- Original test report, including test name, exception, assertion, and stack trace.
- Logs from the application, test server, database, broker, and related dependencies.
- Sanitized screenshots, videos, browser traces, network traces, or request/response logs if available.
- Test Run ID, Test Execution ID, Attempt ID, worker, and shard.
- Commit SHA, branch, working tree status, and uncommitted patches.
- Execution command, working directory, and passed arguments.
- Seed, test order, worker count, thread count, and retry policy.
- Pre-test data snapshot or initialization script.
- Resolved configuration, runtime versions, and dependency versions.

Do not let subsequent runs overwrite reports or logs from the first run. Each attempt needs its own directory, e.g., keyed by Test Run ID and Attempt ID. If the pipeline retains only the final artifact, fix artifact retention before investigating deeply, as initial evidence may already be lost.

### 3.1. Recording the Source Revision

These Git commands identify the exact source code executed:

```bash
git rev-parse HEAD
git branch --show-current
git status --short
git diff --cached --binary
git diff --binary
```

`HEAD` is insufficient if the working tree contains uncommitted changes. Save both staged and unstaged patches; if untracked files affect tests, save them with appropriate metadata. Store patches in an evidence store with proper access controls. Never include secrets, personal configuration files, or sensitive data in patch artifacts.

If tests ran from a merge commit, pull request merge ref, or generated source, record the exact revision checked out by CI. Do not use a branch name as the sole identifier since branches move.

### 3.2. Recording Tool Versions

Example:

```bash
java -version
./mvnw -version
./gradlew --version
```

On Windows, use `mvnw.cmd` and `gradlew.bat` accordingly. Also record OS/architecture, JDK vendor/version, build tool wrapper version, and container image digest if applicable. Wrappers pin build tool versions; the JDK still needs to be recorded separately.

## 4. Saving the Exact Execution Command

The command itself is part of the test input. Two commands targeting the same test class with different profiles, system properties, or environment variables can behave differently.

Save:
- Invoked executable: Maven wrapper, Gradle wrapper, JUnit Console Launcher, or internal script.
- Working directory.
- Test selector: class, method, tag, package, or module.
- Profile and build task.
- System properties, environment variables, and JVM arguments.
- Test framework options, retry count, timeout, and parallelism.
- Exit code and start/end timestamps.

### 4.1. Maven Examples

Run a single test class:

```bash
./mvnw -pl service-module \
  -Dtest=OrderServiceTest \
  -DfailIfNoTests=false \
  test
```

Run a single method as supported by the provider:

```bash
./mvnw -pl service-module \
  -Dtest=OrderServiceTest#createsOrder \
  test
```

Method selection syntax depends on the Surefire/Failsafe version and test provider. Save the exact command from CI and check the report to confirm which tests actually ran. Do not alter the test selector when attempting initial reproduction.

### 4.2. Gradle Examples

Run a test task and select a class:

```bash
./gradlew :service-module:test \
  --tests "com.example.order.OrderServiceTest" \
  --info
```

Select a single method:

```bash
./gradlew :service-module:test \
  --tests "com.example.order.OrderServiceTest.createsOrder"
```

Gradle may spawn multiple test workers or use a daemon. Record the task path, test filter, worker count, JVM arguments, and retry plugins. If CI runs an aggregate task, save the task graph or full command line rather than just the module name.

### 4.3. Do Not Truncate Commands When Saving Evidence

The following habits lose critical information:
- Saving only the test class name while dropping module and profile.
- Saving the build command while omitting system properties.
- Saving a wrapper script name without its input arguments.
- Recording a modified command after the failure and treating it as the original.
- Using an alias or internal script without recording the script version.

Store the original command line and the reproduction command line in separate fields. If changes are made to isolate the failure, document every change and its rationale.

## 5. Saving Test Data in a Restorable State

A test can depend on data present before execution begins. Saving only the input payload is insufficient if outcomes depend on multi-table relationships, sequences, transaction states, or data managed by other services.

Data metadata should include:
- Fixture/test data version or seed script revision.
- Database engine/version and schema migration level.
- Snapshot ID or instructions to recreate database state.
- Involved records/IDs and their relationships.
- Pre-test state and data expected to be modified by the test.
- Clock/timezone if data involves dates/times.
- Sanitized test tenant, account, or namespace.
- Dependency data such as messages, cache, object storage, or search indices.

### 5.1. Prefer Reproducible Fixtures

Example seed script:

```sql
INSERT INTO customers (id, email, status)
VALUES ('CUS-TEST-1042', 'customer-1042@example.test', 'ACTIVE');

INSERT INTO products (id, sku, available_quantity)
VALUES ('SKU-TEST-008', 'TEST-008', 20);
```

This example illustrates synthetic test data. In real systems, ensure identifiers do not collide across workers or runs. Construct namespaces from Test Run ID, Test Execution ID, and Attempt ID, and tag records for traceability and cleanup.

Fixtures should provide:
1. Explicit setup that can be executed repeatedly per defined rules.
2. Deterministic input values.
3. Post-setup state verification.
4. Ownership-scoped teardown that deletes only test-owned data.
5. Logged fixture version and used namespace.

### 5.2. Snapshots and Seed Scripts Serve Different Purposes

| Storage Approach | Best Suited When | Limitations |
|---|---|---|
| Seed script | Small data, clear structure, fast recreation needed | Must preserve all relationships and initialization order |
| Database snapshot | Large, complex states hard to script | Dependent on engine/version and storage capacity |
| Sanitized export | Need near-realistic data reproduction | Must scrub personal data and secrets |
| API fixture setup | Data must be created via business flows | Service-dependent and potentially slow |
| Recorded interaction/stub | Failure involves dependency contracts | Does not prove behavior of the real dependency |

Snapshots should be taken right before the test or before the failing step. A snapshot taken after the test has mutated data may not reproduce the initial state.

### 5.3. Preserving State After Failure

If a test mutates data and then fails, teardown may erase the evidence. During investigation:
- Record whether teardown executed.
- Save query results or a snapshot prior to cleanup if needed.
- Retain the fixture in an isolated namespace temporarily according to policy.
- Do not disable cleanup globally, as that leaks data to other workers.
- After saving evidence, restore the environment so the next reproduction starts from the same state.

Never use production databases or real personal data for reproduction. Use synthetic data or datasets processed under data protection policies.

## 6. Saving the Effective Configuration

Configuration comes from many sources: default files, profiles, environment variables, system properties, secret stores, feature flags, and CLI arguments. Saving only config files in the repository may miss the final effective values actually used by the test.

A reproduction config record should include:
- Active profile/environment.
- Resolved values of configurations affecting the test.
- Feature flags and configuration version.
- JVM arguments, heap size, and system properties.
- Timeouts, retries, concurrency, and test ordering.
- Locale, timezone, encoding, and clock.
- Target endpoints/service discovery values.
- Browser, driver, and runtime versions for UI tests.

Do not store plaintext secrets. Instead, record traceable secret reference names, versions, or secret identifiers in authorized systems. Retrieve secrets for reproduction via approved security mechanisms.

### 6.1. Inspecting Environment Variables

In PowerShell:

```powershell
Get-ChildItem Env: |
  Sort-Object Name |
  Select-Object Name
```

List only variable names if secret filtering is not yet in place. Never dump all environment values into CI logs, as this can expose tokens or credentials. For necessary variables, store non-sensitive values or managed references/versions.

### 6.2. Configuration Precedence

When a value can come from multiple sources, record which source won. Example:
- `application-test.yml` provides the default timeout.
- The `ci` profile overrides the endpoint.
- An environment variable overrides connection pool size.
- The command line sets the seed.
- The secret store supplies runtime credentials.

Without knowing which source took effect, two runs can look identical in files while running with different configurations. Log the secret-scrubbed resolved configuration at test startup.

## 7. Saving Seeds, Test Order, and Concurrency

Failures dependent on randomness or execution order often disappear when rerunning a single test method in isolation.

Record:
- Run seed and per-test seed if applicable.
- Randomized test order seed.
- Actual list of tests in execution order.
- Shard assignment and worker ID.
- Worker count, thread pool size, and concurrency limits.
- Test runner retry/rerun counts.
- Attempt number and rerun reason.

If a failure appears only in a full suite run, save the suite command and test order. Running one method in isolation can bypass state produced by preceding tests.

### 7.1. Distinguishing Data Seeds from Order Seeds

A random data generation seed and a test-order shuffling seed are separate parameters. A run may use identical data with a different test order, or the same order with different payloads.

```text
run_seed = 20261211
data_seed = 1042
order_seed = 8831
worker_count = 4
runner_attempt = 1
```

These values are illustrative examples. When reproducing, preserve the exact seed tied to the failure. If a test derives its seed from its test ID, save both the derivation formula and the input test ID.

### 7.2. Reproducing Order-Dependent Failures

Workflow:
1. Rerun the full suite with the exact revision, data, seed, and worker count.
2. If the failure occurs, save the list of tests that executed before the failing test.
3. Run the relevant test sequence in the exact same order.
4. Incrementally drop preceding tests via delta debugging to pinpoint the test creating the faulty state.
5. Verify the failing test still reproduces with that fixture and initial state.
6. Create an independent regression test, or document the order dependency explicitly if that sequence is a business requirement.

Do not change multiple variables at once. Reducing workers, changing seeds, and resetting the database together makes it impossible to tell which factor eliminated the failure.

## 8. Saving Dependency and Environment Details

Tests may depend on:
- Database engine, version, extensions, and schema.
- Message broker, topics/queues, and delivery semantics.
- API/service versions, endpoints, and feature flags.
- Container image digests and architecture.
- Browser, browser driver, and OS.
- DNS, proxy, certificates, and network policies.
- Cache state, object storage, and search indices.
- Locale, timezone, system clock, and encoding.

Prefer exact versions or immutable image digests over mutable tags. When using shared services, record deployment/build IDs and access timestamps. When a dependency is an external sandbox, record correlation IDs and health state at failure time.

### 8.1. Choosing Between Real Dependencies and Stubs

Use real dependencies when the failure involves integration protocols, transactions, networking, or service behavior. Use stubs or recorded interactions when isolating client logic or reliably reproducing specific error responses.

A stub can reproduce a specific response, but it does not prove how the real dependency behaved. State explicitly whether the test used a real service, sandbox, mock, or replay fixture so readers understand the scope of conclusions.

### 8.2. Clocks and Timezones

Failures can depend on:
- Times near midnight or date rollovers.
- Daylight saving time in applicable timezones.
- Clock skew between runner and service.
- Expired tokens or records.
- Scheduled jobs or real-time deadlines.

Save the timezone, locale, clock source, and start timestamp. For tests with controllable clocks, use a fixed clock for time logic; for integration tests requiring real clocks, record timestamps and inter-service clock drift.

## 9. Controlled Failure Reproduction Workflow

Execute in sequence so each step remains comparable:

1. **Freeze evidence.** Save reports, logs, artifacts, and metadata from the first failing attempt.
2. **Restore source.** Check out the exact commit and apply any uncommitted patches.
3. **Prepare toolchain.** Use the exact JDK, build wrapper, plugins, and container images.
4. **Restore data.** Restore the snapshot or run the exact fixture revision.
5. **Restore configuration.** Apply the exact profile, resolved config, feature flags, and secret references.
6. **Restore dependencies.** Align services, brokers, databases, and sandboxes to equivalent versions/states.
7. **Restore execution.** Use the exact command, selector, working directory, seed, order, and concurrency.
8. **Execute a tracked run.** Assign a new Test Run ID linked to the original failure.
9. **Compare results.** Match assertions, exceptions, stack traces, data, and timelines.
10. **Vary one parameter at a time.** If it fails to reproduce, change only one factor per try and log results.
11. **Minimize conditions.** Reduce the test sequence or dataset while preserving the failure.
12. **Verify after fix.** Rerun the saved reproduction inputs and related regression suite.

A reproduction run should create a new evidence bundle rather than modifying the original bundle. Link a parent failure ID so reviewers know which failure the run targets.

## 10. Example: Reproducing an Order-Creation Test Failure

Suppose CI reports `OrderServiceTest.createsOrder` failed due to an incorrect inventory count. A single local passing run is not sufficient to close the issue.

### 10.1. Input Package to Save

| Category | Values to Record |
|---|---|
| Source | Commit SHA, branch, dirty patch |
| Test | Module, class/method, framework/provider |
| Command | Full Maven/Gradle command |
| Data | Customer, product, stock snapshot, fixture revision |
| Config | Profile, currency, timezone, feature flags |
| Runtime | JDK, OS, container image |
| Dependency | Database version, schema migration, service build |
| Randomness | Data seed, order seed |
| Parallelism | Worker count, shard, and thread count |
| Evidence | Report, SQL query results, application logs, correlation ID |

### 10.2. Restoring and Rerunning

Example command:

```bash
./mvnw -pl order-service \
  -Dtest=OrderServiceTest#createsOrder \
  -Dspring.profiles.active=ci \
  -Dtest.seed=1042 \
  test
```

This is an example; property names must match your actual test harness. If the test originally ran inside a suite with four workers, running a single method is a subsequent isolation step; first retry the matching suite/concurrency to verify the original failure.

### 10.3. Comparing Results

Verify:
- Inventory count before and after the test.
- Order ID and order status.
- Number of requests received by the service.
- Transaction commit/rollback.
- Whether tests share the same customer/product namespace.
- Whether another test updates stock concurrently.
- Whether the assertion failure matches the first attempt.

If the reproduction fails with the same assertion and equivalent data state, the failure is reproduced at the behavioral level. Seeing only a similar stack trace on different input data is not enough to prove the same cause.

## 11. When a Failure Cannot Be Reproduced

Failure to reproduce does not mean the defect does not exist. A key condition may have been missed, or the original environment may have changed.

Use this checklist table:

| Possibility | How to Check |
|---|---|
| Wrong source revision | Compare commit SHA and dirty patches |
| Different command | Compare CLI command, task selector, profile, and working directory |
| Data changed | Restore pre-test snapshot and fixture revision |
| Different secrets/config | Compare secret reference versions and resolved config |
| Dependency redeployed | Compare service build, endpoint, and schema |
| Different test order | Save execution order and tests preceding the failure |
| Different concurrency | Match worker count, shard assignment, and thread pool |
| Seed not passed | Inspect runtime properties and logged effective seed |
| Different clock/timezone | Compare clock source, timezone, and timestamps |
| Retries masked the failure | Check the first attempt and individual rerun reports |
| Infrastructure changed | Compare runner image, CPU/RAM, network, and quotas |

If un-reproduced, clearly report which conditions were restored, which remain missing, and all attempts made. Never label a failure a false positive solely because it passed on a personal machine.

## 12. Narrowing a Failure by Varying One Variable

Once you have a reproducible failure, narrow the scope to find the cause:
- Keep command fixed; change only the data snapshot.
- Keep data fixed; change only concurrency.
- Keep concurrency fixed; run serially to test for race conditions.
- Keep source fixed; change only the dependency version.
- Keep everything fixed; change the seed to test random data sensitivity.
- Run related tests before/after to uncover order dependencies.

For each trial, record:
- Variable changed and old/new values.
- Variables held constant.
- Test Run ID and Attempt ID.
- Outcome, report, and artifacts.
- Observation on which condition made the failure appear or vanish.

This prevents false conclusions caused by changing multiple factors simultaneously.

## 13. Packaging Evidence So Others Can Rerun

An evidence bundle can be structured as follows:

```text
failure-<run-id>/
  manifest.yml
  source/
    revision.txt
    working-tree-status.txt
    patch.diff
  execution/
    command.txt
    tool-versions.txt
    runtime.txt
    test-order.txt
    seed.txt
  config/
    resolved-config-redacted.yml
    feature-flags.yml
    secret-references.txt
  data/
    fixture-version.txt
    snapshot-reference.txt
    setup-script.sql
    pre-test-state.txt
  dependencies/
    service-versions.yml
    container-digests.txt
  reports/
    test-report.xml
    console.log
    application.log
  artifacts/
    screenshots/
    traces/
    diagnostics/
  checksums.txt
```

This structure is an example. Not every artifact type is needed for every failure; retain relevant evidence sufficient to reconstruct conditions. The manifest should list which artifacts exist, which could not be captured, and why.

### 13.1. Example Manifest

```yaml
failure_id: CI-ORDER-1042
test_run_id: run-20261211-001
attempt_id: attempt-1
source:
  commit: 4f2a8d1
  dirty: false
execution:
  command_file: execution/command.txt
  test_selector: OrderServiceTest.createsOrder
  data_seed: 1042
  order_seed: 8831
  worker_count: 4
runtime:
  java: "21.0.x"
  build_tool: "Maven Wrapper"
data:
  fixture_revision: "order-fixtures-12"
  snapshot_reference: "snapshot-ref-1042"
result:
  status: FAILED
  failure_type: ASSERTION
```

These values only illustrate the schema. Real manifests must reflect observed run values without guessing. If a field is unavailable, record `unknown` or `omitted` with a reason rather than fabricating values.

### 13.2. Verifying Bundle Integrity

Generate checksums for evidence files to detect tampering or corruption after collection:

```bash
sha256sum reports/test-report.xml reports/console.log execution/command.txt
```

On Windows, you can use:

```powershell
Get-FileHash reports/test-report.xml -Algorithm SHA256
Get-FileHash reports/console.log -Algorithm SHA256
```

Store checksums in the manifest or a checksums file. Never edit the original report; if redaction is needed, store the original in a restricted zone and create a separate sanitized copy for sharing.

## 14. Data Security When Storing and Sharing

Evidence can contain internal source code, paths, endpoints, customer records, tokens, or sensitive configuration. Therefore:
- Never store plaintext secrets in command logs, manifests, or resolved configs.
- Avoid real production data whenever synthetic data can be used.
- Database snapshots must have personal data scrubbed per policy.
- Restrict artifact permissions to investigating teams.
- Encrypt in transit and at rest when supported by the platform.
- Enforce retention limits and purge per procedure.
- Never commit evidence bundles into the repository.
- Distinguish original vs. redacted copies clearly.
- Never attach dumps, traces, or raw request bodies to public tickets.

When reproduction requires secrets, use secret references/versions and grant access through a secret manager. Never copy secrets into a manifest for convenience.

## 15. Role of Timeouts, Retries, and Diagnostics in Reproduction

Timeouts and retries are part of execution configuration and can alter failure behavior:
- Too-short timeouts cause false failures under high runner load.
- Too-long timeouts hide stalled tests.
- Application-layer retries resend requests and mutate state.
- Test runner reruns may run against mutated fixtures.
- CI job retries may rerun both setup and the suite.
- Diagnostics like thread dumps, heap dumps, or JFR can pause processes or increase I/O.

Record timeout values, retry counts, retry reasons, and every attempt. When capturing thread/heap dumps, log PIDs and timestamps, but do not treat dumps as substitutes for the commands/data/config needed to rerun the test. Diagnostics supplement process-state evidence; the reproduction bundle supplies the inputs to recreate the failure.

## 16. Criteria for Confirming Reproduction

Evaluation can follow three levels:

| Level | Criteria | Conclusion |
|---|---|---|
| Level 1: same conditions | Revision, command, data, config, dependencies, and execution mode match | Equivalent reproduction environment |
| Level 2: same behavior | Test fails with the same assertion/exception or described symptom | Failure reproduced |
| Level 3: same cause | Evidence points to the same code path, state transition, or dependency condition | Root cause substantiated |

If Level 1 is met yet the test passes, the failure has not reproduced. If Level 2 is met under different inputs, the symptom was recreated without proving identical conditions. At Level 3, document supporting evidence and tested counter-conditions for peer review.

## 17. Reporting and Handoff Workflow

A reproduction report should contain:

| Field | Content |
|---|---|
| Failure ID | Link to issue or original CI run |
| Original run | First Test Run ID and Attempt ID |
| Source | Commit SHA and working tree state |
| Command | Full command, working directory, and selector |
| Data | Snapshot/fixture revision, namespace, and pre-test state |
| Config | Profile, redacted resolved config, and feature flags |
| Runtime | OS, JDK, build tool, and dependency versions |
| Execution | Seed, order, shard, worker count, and retry policy |
| Reproduction result | Pass/fail, assertion/exception, and attempt |
| Evidence | Reports, logs, traces, snapshot references, and checksums |
| Conclusion | Reproduced, symptom-only, not reproduced, or inconclusive |
| Follow-up | Cause, owner, fix, and regression coverage |

Example conclusions:
- **Reproduced:** same commit, command, fixture revision, config, and concurrency; test fails with the same assertion.
- **Symptom reproduced:** test timed out similarly, but endpoint and data differed; root cause still needs verification.
- **Not reproduced:** restored known inputs, yet test passed; service state from original run is missing.
- **Inconclusive:** initial report lacked seed and snapshot, so full conditions could not be reconstructed.

## 18. Common Mistakes and Prevention

| Mistake | Consequence | Prevention |
|---|---|---|
| Simply clicking Retry | Loses initial conditions | Save evidence of the first attempt |
| Recording only commit SHA | Misses dirty patches or generated sources | Save working tree status and patches |
| Saving only test class | Runs wrong module/profile/selector | Save the full command line |
| Saving only payload | Misses database state and data relations | Save snapshot or fixture revision |
| Saving config files without resolved config | Unknown effective values | Log resolved config and override sources |
| Omitting seeds/order | Cannot reproduce random/order dependencies | Save data seed and order seed separately |
| Running serially when failure occurred in parallel | Masks race conditions | Reproduce concurrency before isolating |
| Rerunning on test-mutated data | Different results or duplicate side effects | Restore fresh snapshot/namespace |
| Writing secrets into artifacts | Credential leakage | Use secret references and redaction |
| Keeping only the last report | Loses the initial failure | Store artifacts per attempt |
| Changing multiple variables at once | Cannot pinpoint decisive factor | Vary one parameter at a time and log |
| Concluding false positive when un-reproduced | Closes real defect prematurely | Record missing conditions and evidence level |

## 19. Test Failure Reproduction Checklist

**Source and command**
- [ ] Commit SHA, branch, and working tree status captured.
- [ ] Uncommitted patch saved if original source was dirty.
- [ ] Full command line, working directory, and test selector recorded.
- [ ] JDK, build wrapper, plugin, and test provider versions recorded.
- [ ] Exit code, timestamps, and report from the first attempt captured.

**Data and config**
- [ ] Fixture revision, seed script, or snapshot reference saved.
- [ ] Pre-test data state and dedicated namespace documented.
- [ ] Database, schema, and dependency versions recorded.
- [ ] Profile, resolved config, feature flags, and timeouts recorded.
- [ ] Secrets referenced via secret manager, never stored in plaintext.

**Execution and dependencies**
- [ ] Data seed and order seed recorded if randomness is used.
- [ ] Test order, shard, worker count, and concurrency captured.
- [ ] Retry/rerun counts and status per attempt saved.
- [ ] Service endpoints/versions, container digests, and dependency states captured.
- [ ] Timezone, locale, and clock context noted where relevant.

**Evidence and conclusion**
- [ ] Artifacts from the first failing run preserved untouched.
- [ ] Each reproduction run has its own Test Run ID / Attempt ID.
- [ ] Manifest, checksums, and link to original failure included.
- [ ] Sufficient logs, reports, and data states available for comparison.
- [ ] Conclusion distinguishes reproduced, symptom-only, not reproduced, and inconclusive.
- [ ] After fix, exact reproduction bundle and regression suite rerun.

Reproducing a test failure requires preserving the exact command, data, and configuration that generated the fault. Source revisions, dependencies, seeds, ordering, and concurrency provide the context explaining why the same test can yield different results. By saving per-attempt evidence, reconstructing initial state, and varying only one parameter at a time during investigation, teams can confirm failures with evidence, uncover causes, and turn those failures into repeatable regression tests.
