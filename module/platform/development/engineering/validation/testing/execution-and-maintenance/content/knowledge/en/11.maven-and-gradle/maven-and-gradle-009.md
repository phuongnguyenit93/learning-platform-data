# Distinguishing Cached/Reused Results from Fresh Test Execution

When a Maven or Gradle command finishes quickly with a success status, that alone is insufficient to conclude that tests executed in the current run. Build tools can keep existing outputs because tasks have not changed, restore outputs from a build cache, skip tasks per configuration, or recompile only changed slices. These optimizations save time, yet they must be distinguished from actually re-running test methods.

In test operations, reports must show which tests ran in the current invocation, which results were reused, which tests were skipped, and what evidence proves it. Without that distinction, teams may report PASS based on stale reports, miss failures that occur only in the current environment, or misjudge pipeline coverage.

This article focuses on Maven and Gradle: how both tools handle tasks and tests, signs of cache hits or task skips, how to force fresh execution, how to read reports, and how to design CI/CD for traceable results.

## 1. Distinguishing Build Success from Actual Test Execution

A build command can succeed even when zero test methods execute in the current run. Distinguish these concepts:

- **Build success:** requested phases or tasks finished without build-failing errors.
- **Test execution:** the test runner actually launched and executed test methods or invocations.
- **Up-to-date:** the build tool determined current outputs remain valid against declared inputs and skipped re-running the task.
- **Build cache hit:** the build tool restored previously saved outputs instead of executing the task in the current run.
- **Skipped:** a task or test was bypassed due to configuration, conditions, filters, or annotations.
- **No tests discovered:** the runner found no tests matching the selected scope.
- **Dependency cache hit:** the build tool reused downloaded libraries or dependency artifacts; by itself this does not mean test results were cached.

A build can combine dependency caching, partial compilation, and live test execution. Never lump every reuse mechanism under a vague label of "test cache."

## 2. Common Cache and Reuse Mechanisms

| Mechanism | What Is Reused? | Did Tests Run in This Invocation? |
|---|---|---|
| Dependency cache | JARs, plugins, packages, or dependency metadata | Possibly; caching dependencies does not dictate test execution |
| Incremental compilation | Compile outputs for unchanged sources | Tests may still execute |
| Up-to-date check | Task outputs when inputs and outputs are unchanged | That task did not run |
| Build cache | Task outputs saved from an earlier run | Task did not execute if outputs were restored |
| Task/test skip | Tasks or tests excluded by configuration | Skipped portions did not run |
| Test rerun | Re-executing selected tests | Yes, re-ran, possibly across multiple attempts |

What must be verified is both the state of the **test task** and the state of **individual test cases**. A task may execute while some tests are disabled, aborted, or unmatched by selectors. Conversely, report files may exist even when the task did not execute in the current run.

## 3. Gradle: Up-to-Date Checks

Gradle tracks task inputs and outputs. If a task ran previously, its outputs still exist, and Gradle sees unchanged inputs, the task may be marked `UP-TO-DATE`. Gradle then skips running that task's actions in the current build.

Example console output:

~~~text
> Task :compileJava UP-TO-DATE
> Task :test UP-TO-DATE
~~~

`UP-TO-DATE` means Gradle skipped running the task because prior results are deemed still valid. It is not proof that tests just executed and passed in the current run.

Up-to-date checks are reliable only when a task declares all inputs and outputs. If tests depend on state outside the build graph—such as database data, service configuration, feature flags, or sandbox state—without declaring them as inputs, Gradle may judge the task up-to-date even when real conditions changed.

### 3.1. Why Declaring Inputs/Outputs Matters

Suppose tests depend on a dataset version and target environment endpoint. If those values affect test outcomes yet are omitted from task inputs, Gradle will not detect when they change.

Declare properties that affect outcomes:

~~~kotlin
tasks.test {
    inputs.property("testDatasetVersion", providers.gradleProperty("testDatasetVersion"))
    inputs.property("testEnvironment", providers.gradleProperty("testEnvironment"))
}
~~~

This snippet illustrates wiring parameters into task inputs. In practice, supply stable values containing no secrets and verify providers resolve properly in CI. If tests depend on external mutable state that cannot be completely modeled, consider disabling up-to-date reuse for that task.

## 4. Gradle: Build Cache

Gradle's build cache stores task outputs under a key computed from declared inputs. When a cacheable task matches inputs from a previous run and a cache entry exists, Gradle can restore outputs from the local or remote build cache.

Console output may show:

~~~text
> Task :test FROM-CACHE
~~~

`FROM-CACHE` means task outputs came from the build cache. The task did not execute test methods on the current worker in that build. Restored outputs may include reports and result files from the run that originally populated the cache entry.

Not every task is automatically safe to cache. Tests with side effects, external service dependencies, or shared data mutations must be evaluated carefully. Enable caching for test tasks only when inputs/outputs are fully declared, tests are reproducible, and restoring outputs fits pipeline intent. Cacheability behavior can differ across task types, plugins, and Gradle versions.

### 4.1. Local and Remote Build Cache

- **Local build cache:** stores outputs on the current machine or worker; speeds up subsequent runs on the same host.
- **Remote build cache:** allows different workers or machines to reuse outputs stored on a cache server.
- **Cache miss:** no matching entry exists; the task can run unless up-to-date or skipped.
- **Cache disabled:** Gradle neither reads from nor writes to the build cache under current configuration.

Remote caching is especially helpful in CI, though read/write policies must be explicit. Never let untrusted jobs publish cache outputs that release jobs consume without controls. For environment-sensitive tests, cache keys must capture every determinant of outcomes.

## 5. Identifying Gradle Task Outcomes

Common console indicators:

| Indicator | Meaning | Did Tests Execute in This Run? |
|---|---|---|
| No suffix such as UP-TO-DATE | Task typically executed | Possibly; inspect reports and test events |
| UP-TO-DATE | Prior outputs deemed valid | No |
| FROM-CACHE | Outputs restored from build cache | No |
| SKIPPED | Task bypassed due to condition or configuration | No |
| NO-SOURCE | No matching input sources | No test sources executed by that task |
| FAILED | Task executed and failed | May have run partially; inspect reports |
| Task absent | Task not in execution graph or not invoked | No evidence task ran |

When a task runs, the Gradle console typically prints the task name with no cache/skip suffix. However, that alone still does not prove every test case ran: the task could discover zero tests, filter everything out, or encounter disabled tests.

Always pair task outcomes with test reports, discovered test counts, and execution durations.

## 6. Gradle: Forcing Test Tasks to Re-Run

To bypass up-to-date checks and avoid restoring outputs from the build cache, run:

~~~bash
./gradlew test --rerun-tasks --no-build-cache --info
~~~

Selecting a specific test:

~~~bash
./gradlew test \
  --tests "com.acme.orders.OrderApiTest.createsOrder" \
  --rerun-tasks \
  --no-build-cache \
  --info
~~~

Meaning:

- `--rerun-tasks` tells Gradle to re-execute tasks in the execution graph, ignoring up-to-date status.
- `--no-build-cache` disables build cache reads and writes for this invocation.
- `--info` increases logging detail to show why tasks executed or were skipped.

This command can also re-run upstream tasks in the graph, not only tests. On large pipelines, weigh execution cost and target the right tasks. Tasks can still be skipped by predicates such as `onlyIf`, missing sources, or runner skip configurations; check those separately.

Do not rely on `clean` alone to prove tests executed. Deleting local outputs prevents the task from being up-to-date, yet if the task is cacheable and build caching remains enabled, Gradle can still restore outputs from the cache. Check outcomes or use both forced-execution flags above.

## 7. Gradle: Running Tests by Task and Filter

Gradle typically separates unit tests and integration tests into distinct tasks or source sets. Invoke the right task so you do not mistake the `test` task passing for all test suites having run.

Example running a unit test method:

~~~bash
./gradlew test --tests "com.acme.orders.OrderApiTest.createsOrder"
~~~

Running an integration test class:

~~~bash
./gradlew integrationTest --tests "com.acme.orders.OrderApiIT"
~~~

Running both tasks with forced execution:

~~~bash
./gradlew test integrationTest --rerun-tasks --no-build-cache --info
~~~

`integrationTest` is an example name; projects must declare the corresponding task. If filters match zero tests, tasks may still finish with zero executed methods depending on configuration. Inspect reports and counts, and configure pipelines to fail on unintended zero-test runs.

## 8. Gradle: Other Cache Mechanisms Are Not Test Result Caches

Gradle also provides other reuse mechanisms:

- **Dependency cache:** reuses downloaded dependency metadata and artifacts.
- **Configuration cache:** stores build configuration results to shorten the configuration phase.
- **Incremental compilation:** compiles only affected source files.
- **Up-to-date check:** skips tasks when outputs are valid.
- **Build cache:** restores task outputs from cache.

`--no-configuration-cache` disables the configuration cache, yet by itself does not force tests to re-run. `--refresh-dependencies` refreshes dependency checks per Gradle rules rather than forcing test reruns. Do not substitute these flags for `--rerun-tasks` and `--no-build-cache` when verifying fresh test execution.

## 9. Maven: Build Lifecycle and Test Execution

Maven orchestrates builds via lifecycles and plugin goals. In a standard Java project, the Maven Surefire Plugin binds to the `test` phase to run unit tests. Running:

~~~bash
mvn test
~~~

executes preceding phases in the default lifecycle and invokes Surefire per project configuration. Unless skip flags or filters exclude tests, Surefire discovers and runs matching tests.

Maven may report that sources do not need recompilation, e.g.:

~~~text
Nothing to compile - all classes are up to date
~~~

That refers to compilation. It does not mean Surefire reused a test result cache. In normal Maven setups, Surefire still runs tests after the compiler finds no sources needing compilation.

### 9.1. Surefire and Failsafe

- **Surefire:** typically runs unit tests in the `test` phase.
- **Failsafe:** typically runs integration tests in the `integration-test` and `verify` phases.

Example:

~~~bash
mvn test
~~~

runs the lifecycle through the `test` phase, whereas:

~~~bash
mvn verify
~~~

runs preceding phases, including `integration-test` and `verify` if Failsafe is properly configured.

Do not assume `mvn test` ran integration tests. Inspect plugin bindings, profiles, include/exclude patterns, and per-plugin reports.

## 10. Maven: Detecting Skipped Tests

Common Maven skip properties:

| Property | Typical Effect |
|---|---|
| `-DskipTests` | Skips test execution; test sources are usually still compiled |
| `-Dmaven.test.skip=true` | Skips both test compilation and test execution in plugins supporting this property |
| `-DskipITs` | Skips Failsafe integration tests when configured by the project |
| `-Dtest=...` | Selects classes/methods for Surefire; not a cache |
| Plugin/profile skip config | Can skip tests per POM or profile settings |

Evaluate properties together with plugin configurations and active profiles. A command-line property can override a POM property, though custom profiles or plugins may use different property names.

Example skip configuration in Surefire:

~~~xml
<plugin>
    <groupId>org.apache.maven.plugins</groupId>
    <artifactId>maven-surefire-plugin</artifactId>
    <version>PIN_COMPATIBLE_VERSION</version>
    <configuration>
        <skipTests>false</skipTests>
    </configuration>
</plugin>
~~~

This XML snippet illustrates configuring tests not to skip. Projects must pin the plugin version and check active profiles. Do not guess that tests ran solely because the Surefire goal appears in logs.

## 11. Maven: Forcing Tests to Re-Run

To instruct Surefire not to skip tests via the two common skip properties:

~~~bash
mvn -DskipTests=false -Dmaven.test.skip=false test
~~~

To clean Maven outputs before running unit tests:

~~~bash
mvn -DskipTests=false -Dmaven.test.skip=false clean test
~~~

Selecting a single method:

~~~bash
mvn -DskipTests=false -Dmaven.test.skip=false \
  -Dtest=OrderApiTest#createsOrder test
~~~

Running integration tests via Failsafe:

~~~bash
mvn -DskipITs=false verify
~~~

These commands remain subject to profiles, plugin configuration, includes/excludes, and test discovery. Check Surefire/Failsafe logs and reports afterward. If the project installs a Maven build cache extension or custom skip plugin, check its dedicated configuration; Maven core lacks a universal flag pair directly equivalent to Gradle's `--rerun-tasks` and `--no-build-cache`.

## 12. The Maven Local Repository Is Not a Test Result Cache

The Maven local repository, usually in `.m2/repository`, stores downloaded dependencies and plugins. When Maven reuses JARs from the local repository, it avoids re-downloading from remote repositories. That does not mean test results were reused.

Commonly misunderstood commands:

- `mvn -o test` runs offline, using cached local dependencies if requirements are satisfied; it does not automatically skip tests.
- `mvn -U test` forces snapshot/release metadata update checks per Maven policy; it is not a test rerun flag.
- `mvn clean test` deletes build outputs then runs the lifecycle to `test`; it does not clear the local dependency repository.
- `mvn dependency:purge-local-repository` manipulates local dependencies; it is not a standard way to force test methods to re-run.

Do not wipe the local repository just to verify test execution. Doing so slows builds, requires network access, and does not fix skipped tests.

## 13. Maven Build Cache Extension and External Plugins

Traditional Maven core does not provide uniform task outcomes like Gradle's `UP-TO-DATE` or `FROM-CACHE`. However, projects can install the Maven Build Cache Extension or internal plugins to reuse project/lifecycle outputs.

When a cache extension or plugin is enabled, verify:

- Which goals or modules are cached.
- Which sources, dependencies, profiles, properties, and environment inputs belong to the cache key.
- Whether cache entries can contain test reports.
- How logs indicate skipped projects or restored outputs.
- How to disable the cache per documentation of that exact extension/version.
- Whether tests with side effects or external dependencies are excluded from caching.

Do not apply a guessed cache-disabling property across every Maven extension. Flag names and scopes vary by extension. Read startup logs and extension configurations loaded by the project; if undeterminable, explicitly report this as a verification limit.

## 14. Surefire Rerun Failing Tests Is Not a Cache Hit

Surefire can be configured to re-run failing tests using `rerunFailingTestsCount`. This is an in-run retry, not restoring outputs from a build cache.

Configuration example:

~~~xml
<plugin>
    <groupId>org.apache.maven.plugins</groupId>
    <artifactId>maven-surefire-plugin</artifactId>
    <version>PIN_COMPATIBLE_VERSION</version>
    <configuration>
        <rerunFailingTestsCount>2</rerunFailingTestsCount>
    </configuration>
</plugin>
~~~

If a test fails first and passes on retry, reports must preserve the failure and retry history. Never record only the final PASS status and erase flakiness signals. Retries can reduce transient noise, yet they do not prove the root cause was fixed.

With Gradle, retry mechanisms typically come from plugins or additional test framework configuration; do not assume every Gradle `Test` task enables automatic retries by default. Record attempt counts, per-attempt results, and retry reasons.

## 15. Reports Can Be Stale Even When Files Exist

Test reports are written to output directories and can remain from previous runs. Seeing XML or HTML files is not enough to prove tests just ran.

Common locations:

| Build Tool | Unit Test Reports | Integration Test Reports |
|---|---|---|
| Gradle | `build/reports/tests/test` and `build/test-results/test` | Task-dependent, usually under `build/reports` and `build/test-results` by task name |
| Maven Surefire | `target/surefire-reports` | Not the default location for Failsafe |
| Maven Failsafe | Not unit test reports | `target/failsafe-reports` |

When evaluating reports, inspect:

- When files were created or restored.
- Linked Run ID, build ID, or metadata.
- Selectors and test lists inside the report.
- Suite start/end timestamps.
- Test counts, skipped/aborted counts, and per-case statuses.
- Build tool task outcome logs.
- Whether the report belongs to the current commit and environment.

If outputs were restored from cache, reports may reflect an earlier run that created the cache entry. Do not trust standalone file timestamps if build tools or archives do not preserve reliable timestamps. Cross-check against task outcomes and Run IDs.

## 16. Distinguishing Executed Tasks from Executed Test Cases

A test task can execute without running a single test case. Possible causes:

- Filters match no classes or methods.
- No matching test sources or test engines exist.
- All tests are disabled/ignored.
- Tests abort due to assumptions or environment conditions.
- Plugin includes/excludes are misconfigured.
- Integration tests are not invoked in the right lifecycle phase.
- The runner cannot discover tests due to package or classpath issues.

Report separately at each level:

| Level | Question to Answer |
|---|---|
| Build invocation | Which build command was called? |
| Task/goal | Which Gradle task or Maven goal executed? |
| Discovery | How many tests were discovered? |
| Execution | How many test methods/invocations actually started? |
| Result | How many PASSED, FAILED, SKIPPED, ABORTED? |
| Cache/skip | Were any tasks `UP-TO-DATE`, `FROM-CACHE`, or skipped? |

An executed task does not mean the full test plan was verified. Actual test counts must be compared against expected counts for the selector and suite.

## 17. How to Verify a Run Is Truly Fresh

To confirm tests re-ran in the current invocation, collect multiple forms of evidence:

1. **Build log:** task outcome is neither `UP-TO-DATE` nor `FROM-CACHE`; no skip flags bypassed tests.
2. **Run identity:** unique Run ID or CI job ID tied to logs and reports.
3. **Test events:** start/end timestamps of individual tests or suites within the current run.
4. **Reports:** XML/HTML show test counts and results matching selectors.
5. **Environment fingerprint:** commit, JDK, build tool, dependencies, dataset, and config.
6. **Execution evidence:** runner logs or event listeners confirming test methods were invoked.
7. **Comparison:** compare against prior runs to detect stale outputs or cache restores.

Do not rely solely on total command duration. A cache hit can be fast; a real run of a small suite can also be fast. Duration is only a supporting signal.

## 18. Example: Reading Two Gradle Runs

First run:

~~~text
> Task :compileTestJava
> Task :test
BUILD SUCCESSFUL
~~~

If reports record executed tests and the task has no cache/skip suffix, this is evidence the `test` task ran.

Second run, with unchanged inputs/outputs:

~~~text
> Task :compileTestJava UP-TO-DATE
> Task :test UP-TO-DATE
BUILD SUCCESSFUL
~~~

The build succeeded, yet the `test` task did not re-run. Reports may still show results from the previous run.

If the second run prints:

~~~text
> Task :test FROM-CACHE
BUILD SUCCESSFUL
~~~

Test outputs were restored from cache; tests did not run in the current invocation.

To verify freshly:

~~~bash
./gradlew test --rerun-tasks --no-build-cache --info
~~~

Then inspect task logs and fresh reports. If `SKIPPED` or `NO-SOURCE` still appears, investigate skip conditions or test discovery; those flags do not create test sources or override every skip policy.

## 19. Example: Reading Maven Logs and Surefire Reports

A normal Maven run might log:

~~~text
[INFO] --- maven-surefire-plugin:...:test (...) @ orders-service ---
[INFO] Running com.acme.orders.OrderApiTest
[INFO] Tests run: 12, Failures: 0, Errors: 0, Skipped: 0
[INFO] BUILD SUCCESS
~~~

This indicates Surefire ran the test class and reported test counts. Cross-check XML reports in `target/surefire-reports` against the build ID and execution timestamps.

If logs show:

~~~text
[INFO] Tests are skipped.
~~~

then the Surefire goal was invoked, yet test execution was skipped. Check `skipTests`, `maven.test.skip`, profiles, and plugin configuration.

If the compiler logs "Nothing to compile" while Surefire still lists test classes and test counts, compilation was optimized while tests still ran. Do not confuse incremental compilation with test result reuse.

## 20. Configuring CI/CD to Prevent False PASS Reports

Pipelines should specify when output reuse is allowed and when fresh test execution is mandatory.

A policy might include:

- Pull requests: run change-relevant tests and smoke suites per policy.
- Main branch: run regression or mandatory suites; do not cache tests with uncontrolled side effects.
- Nightly: run extended suites; caching can be enabled for pure, reproducible tasks.
- Release candidate: force execution of required tests on the identified build and environment.
- Investigation: re-run specific tests with identical datasets, configuration, and evidence.

With Gradle, jobs requiring fresh execution can use:

~~~bash
./gradlew test --rerun-tasks --no-build-cache --info
~~~

With Maven, unit test jobs can use:

~~~bash
mvn -DskipTests=false -Dmaven.test.skip=false clean test
~~~

If using a Maven cache extension or custom plugin, add steps to check configuration and disable caching per extension documentation. Do not treat `clean` as the sole guarantee.

Pipelines should fail or flag a separate status if discovered test counts equal zero unintentionally. Never allow stale reports or cache restores to count as fresh execution evidence when pipeline criteria require re-running.

## 21. Designing Inputs So Caches Never Mask Changes

Caches are accurate only when cache keys capture every factor affecting outputs. For tests, these factors can include:

- Test sources and production sources.
- Runtime classpath and test framework versions.
- Test filters, tags, and suite selectors.
- JDK, operating system, or architecture if behavior varies.
- Feature flags and application configuration.
- Dataset version, schema version, and seed revision.
- Endpoint or mock service type.
- Locale, timezone, and clock policy.
- Non-sensitive environment variables affecting outcomes.

Never place secrets into cache keys or logs. Use version IDs or safe fingerprints instead of secret values. If tests depend on mutable external service state, declaring only the URL is insufficient to represent service state; explicitly decide whether the test may be cached or must always run.

Never cache tasks with unreproducible side effects or incomplete outputs. For example, tests sending real emails, creating transactions in shared sandboxes, or mutating external systems may not be suitable for result caching.

## 22. Easily Misinterpreted Scenarios

| Observation | Common Misinterpretation | Correct Understanding |
|---|---|---|
| Build SUCCESSFUL | All tests just ran and passed | Build succeeded; inspect task outcomes and test reports |
| Test task `UP-TO-DATE` | Tests ran very fast | Task was not executed in this run |
| Test task `FROM-CACHE` | Tests just ran on another worker in this job | Outputs were restored from a prior cache entry |
| Compiler says Nothing to compile | Maven skipped tests | Only compilation had no work; Surefire can still run |
| XML report exists | Report belongs to the current run | May be a stale report or cached output |
| Surefire goal appears | Tests ran | The goal may have been skipped by configuration |
| Task shows execution logs | Every test case ran | Check discovery, filters, disabled, and aborted tests |
| Rerun test passes | Flaky test is fixed | Only proves the new attempt passed; investigate the failure |

## 23. Verification Checklist Before Publishing Results

~~~markdown
# Test execution versus cache checklist

## Build configuration
- [ ] Identified the actual task/goal invoked
- [ ] Checked Gradle UP-TO-DATE and FROM-CACHE
- [ ] Checked Gradle SKIPPED and NO-SOURCE
- [ ] Checked Maven skipTests and maven.test.skip
- [ ] Checked Failsafe and skipITs if integration tests exist
- [ ] Checked Maven build cache extension/plugin if installed

## Test discovery and execution
- [ ] Selectors, classes, methods, packages, and tags are accurate
- [ ] Discovered test count matches expectations
- [ ] Distinguished disabled, skipped, aborted, and not discovered
- [ ] Evidence confirms test methods actually started in the current Run ID
- [ ] Retries/attempts are recorded separately

## Cache and reports
- [ ] Distinguished dependency cache, configuration cache, and task output cache
- [ ] Verified whether reports were freshly generated or restored from cache
- [ ] Reports linked to commit, build ID, and Run ID
- [ ] Cache input keys capture datasets/configurations affecting outcomes

## Force execution when required
- [ ] Gradle uses --rerun-tasks --no-build-cache when fresh runs are required
- [ ] Maven disables skip flags and checks cache plugin/extension settings
- [ ] Verified logs and reports after running
- [ ] Did not rely solely on clean or build success as proof
~~~

Adapt this checklist to project structure. When multiple modules, tasks, or profiles exist, record explicitly which modules ran and which were omitted.

## 24. Maintaining Integrity of Test Results

Caching is a performance optimization, not quality evidence on its own. Outputs can be reused for pure, immutable tasks with complete inputs. For tests verifying live environment state, datasets, or services, perform real execution and capture evidence for the current run.

Each report should distinguish task executed, `UP-TO-DATE`, `FROM-CACHE`, `SKIPPED`, `NO-SOURCE`, and the number of test methods actually executed. With Maven, distinguish dependency reuse, incremental compilation, Surefire/Failsafe execution, and optional cache plugins. With Gradle, distinguish dependency cache, configuration cache, up-to-date checks, and build cache.

Preserve the traceability chain from **build command -> task/goal -> cache/skip outcome -> test discovery -> test execution events -> reports/evidence -> Run ID and commit**. When this chain is transparent, teams speed up builds while knowing precisely which tests ran, which results were reused, and which areas require fresh verification.
