# Aligning Local Execution Conditions with the CI Environment

**Chapter:** CI/CD  
**Module Scope:** `VALIDATION_TESTING_STRATEGY`

A test can pass on a developer's machine yet fail in the Continuous Integration (CI) system. This phenomenon is commonly summarized as "it works on my machine." The root cause may lie in runtime versions, configuration, data, operating system, access permissions, networking, resources, execution order, or how the pipeline provisions the environment. If the team only re-runs the test without comparing conditions, failures can keep recurring and erode confidence in CI results.

Aligning local conditions with CI is the practice of identifying factors that can affect test outcomes, recording them across both environments, and narrowing meaningful discrepancies. The goal is not making both environments 100% identical. The goal is ensuring conditions tied to the behavior under test are controlled, reproducible, and sufficiently comparable for results to be meaningful.

This lesson covers inventorying environments, standardizing commands, comparing runtimes and configurations, controlling data and dependencies, reproducing CI failures locally, and designing pipelines that emit diagnostic evidence. It also distinguishes intentional environment variations from unintended drift.

After this lesson, learners can:

- Explain why the exact same test can yield different outcomes between a local machine and CI.
- List conditions that must be compared based on testing goals.
- Standardize runtimes, dependencies, execution commands, configuration, and data.
- Spot differences in operating systems, filesystems, locales, timezones, permissions, networking, and resources.
- Reproduce CI failures in a controlled local environment.
- Classify failures stemming from product code, tests, configuration, environments, or pipelines.
- Design reports and artifacts that make test runs traceable.
- Maintain required parity while preserving intentional multi-environment matrix checks.

## 1. Why Can Local and CI Outcomes Differ?

A local machine and a CI runner may check out the exact same commit yet operate under different conditions. Personal machines accumulate state over days: cached dependencies, set environment variables, leftover database records, running background processes, or outputs from previous builds. CI runners are typically freshly provisioned or recycled per platform policy, with their own working directories, permissions, and resource limits.

Common differences include:

- **Tool versions:** differing JDK, compiler, build tool, browser, driver, or library versions.
- **OS and architecture:** Windows, Linux, macOS; x86-64 vs. ARM; differing path handling and permissions.
- **Configuration:** differing environment variables, config files, profiles, feature flags, or defaults.
- **Data and state:** local machines hold stale data or caches; CI uses blank databases or fresh seeds.
- **External dependencies:** CI has differing proxies, DNS, firewalls, quotas, or network paths.
- **Resources:** runners have less CPU, RAM, disk space, or tighter time limits than developer workstations.
- **Concurrency:** CI executes multiple tests or jobs in parallel, exposing data and resource contention.
- **Time:** differing timezones, locales, clocks, execution times, and event ordering.
- **Permissions and security:** differing process users, read/write permissions, certificates, and secrets.
- **Commands and test scope:** developers run a single test class, whereas CI runs a different profile, tag, or the full suite.

A passing local run only proves the test passed under the specific local conditions used. It does not prove the same commit will pass across every runner or supported configuration.

### 1.1. Distinguishing Environment from Inputs

Test outcomes depend on both environment and inputs. For example, a payment test may fail in CI because:

- CI uses a different test account.
- Seed data lacks the payment method the test expects.
- The sandbox is rate-limited.
- Secrets are withheld from external pull requests.
- Parallel tests collide over a shared order.

Looking solely at "payment rejected," a team might mistake a data or config error for a business-logic bug. Record versions, non-sensitive configs, data identifiers, and dependency health at execution time.

### 1.2. Not Every Difference Should Be Eliminated

Some differences are deliberate testing targets. For instance, a project supporting Windows and Linux must run on both operating systems to catch compatibility bugs. There, the pipeline should use an environment matrix rather than forcing every job onto one OS.

Conversely, if a unit test aims to verify pricing rules, accidentally depending on the runner's timezone is noise that must be removed. Distinguish intentional differences in the test matrix from uncontrolled drift.

## 2. Defining Comparison Scope

You do not need to compare every detail of two machines. Start from the test type, verified behavior, and failure under investigation.

### 2.1. Comparing by Test Layer

| Test Layer | Typically Critical Conditions |
|---|---|
| Unit test | JDK/runtime, dependencies, locale, timezone, seed, static state, and test config |
| Component test | Component config, fakes/stubs, files, permissions, and local data |
| Integration test | Database, broker, containers, schemas, networking, credentials, and startup order |
| API/contract test | Endpoints, API versions, headers, tokens, data, and timeouts |
| UI/E2E test | Browser, driver, resolution, fonts, locale, session state, data, and environment speed |
| Performance test | CPU, RAM, workers, runner caps, network, background load, and representative data |
| Security test | Permissions, secrets, certificates, network policies, identities, and security config |

Higher layers generally carry more environment dependencies. Still, even unit tests can diverge if they read system clocks, files, locales, or environment variables directly.

### 2.2. Defining Comparable Runs

Two runs should only be compared when essential factors align. Record at minimum:

- Tested commit or revision.
- Test version and built source.
- Command, task, profile, and test filters.
- Runtime, build tool, and dependency lock/resolution.
- Operating system, architecture, and image/container if any.
- Configuration, feature flags, and environment profile.
- Dataset or dataset identifier.
- Worker count, concurrency level, and timeouts.
- Execution timestamp and dependent-service status.

If commits differ, dependencies updated, or datasets shifted, differing results may not be environmental. Pin or record these variables before concluding.

## 3. Inventorying Environment Conditions

An inventory table establishes a shared baseline. You need not collect secrets or full machine dumps—record only relevant attributes safe to share.

### 3.1. Information Categories to Record

| Category | Example Attributes | How to Verify |
|---|---|---|
| Source | Commit, branch, working tree status | Git revision and build status |
| Operating system | Name, version, architecture | Runner metadata or OS commands |
| Runtime | JDK, JVM, Node, or other runtime | Executable version and runtime properties |
| Build tool | Gradle/Maven and wrapper version | Repository wrapper and version output |
| Dependencies | Resolved versions, lockfile, repositories | Dependency report / build logs |
| Container | Image and digest/tag, container runtime | Image config and runner metadata |
| Configuration | Profile, env vars, feature flags | Variable names and masked/present status |
| Data | Dataset, migrations, seeds, initial state | Dataset ID and setup logs |
| Dependencies (services) | Database, broker, APIs, sandbox | Sanitized endpoints, versions, and health checks |
| Resources | CPU, RAM, disk, workers, timeouts | Runner metadata and job config |
| Time | UTC timestamp, timezone, locale | Logs and process properties |
| Permissions | User, group, file permissions, credential scope | Runner config and access checks |

### 3.2. Comparison Table Template

| Attribute | Local | CI | Meaningful Difference? | Action |
|---|---|---|---|---|
| JDK | 21 | 21 | No | Keep uniform |
| Operating system | Windows | Linux | Yes | Check path and filesystem compatibility |
| Timezone | Asia/Ho_Chi_Minh | UTC | Potentially | Pin in test or verify timezone rules |
| Concurrency | 1 worker | 4 workers | Yes | Check shared data and race conditions |
| Database | Stale existing data | Fresh database | Yes | Standardize migrations and seeds |

This is an illustrative example. Populate real values from the investigated run. Evaluate "Meaningful Difference?" against the test's objective rather than treating every difference as an error.

### 3.3. Collect Only Necessary Information

Never place tokens, passwords, private keys, cookies, personal data, or sensitive payloads into comparison tables. For environment variables, log variable names, presence, config source, and secret type—never the raw values. Strip credentials and sensitive query params from endpoints.

## 4. Standardizing Runtimes and Build Tools

Runtime version drift is a frequent cause of CI-only failures.

### 4.1. Use Explicitly Declared Runtime Versions

For Java projects, compare:

- JDK version running the build.
- Compiler version and `--release` or toolchain target.
- Actual JVM version of the test process.
- Gradle/Maven and build plugin versions.
- Browser/driver versions for UI tests.

The JDK running Gradle need not match the target bytecode version. Distinguish the build runtime from the toolchain compiling and executing tests.

### 4.2. Prefer Repository Wrappers and Configurations

If the project provides a Gradle Wrapper or Maven Wrapper, use it to pin the build tool version. This eliminates dependence on globally installed versions on workstations or runners.

Example:

```bash
./gradlew clean test
```

On Windows:

```powershell
.\gradlew.bat clean test
```

Follow the project's documented build commands. Do not substitute a different local Gradle/Maven installation just because it happens to be pre-installed.

### 4.3. Lock and Verify Dependencies

Dependencies can drift when builds resolve version ranges or repositories serve updated artifacts. To improve reproducibility:

- Use dependency locking or strict version management.
- Commit lockfiles and required wrapper files.
- Avoid dynamic version ranges in critical builds.
- Track which repositories and mirrors CI uses.
- Ensure caches do not mask missing dependencies or serve wrong artifacts.
- Log dependency resolution trees when investigating.

Never clear caches as a knee-jerk first step. Caches may either expose or hide a bug; compare cached runs against clean runs to isolate the cause.

### 4.4. Compare JVM Flags and Process Environments

Heap size, encoding, locale, timezone, system properties, and agents can differ between local machines and CI. Inspect flags passed directly to the test process, not just the terminal launching the build.

For instance, a test assuming a default UTF-8 charset can pass locally yet fail on a differently configured runner. Specify encoding explicitly in application code, tests, and file-handling tools where appropriate.

## 5. Standardizing Commands and Test Scope

A common source of divergence is local runs and CI executing different tasks.

### 5.1. Use Identical Tasks and Test Filters

A developer may run a single test class while CI runs the entire suite. A test passing standalone can still fail alongside others due to static state, shared data, ordering, or concurrency.

During investigation, run incrementally across layers:

1. The specific failing test.
2. The test group or module containing it.
3. The full suite matching CI.
4. The exact concurrency settings and profile CI uses.

If failure occurs only at step 3 or 4, focus on cross-test interactions, shared state, and resources.

### 5.2. Establish a Canonical Command

Teams should define canonical build/test commands in project docs or shared scripts. Pipelines and developers invoke the exact same tasks, flags, and profiles when reproducing identical behavior.

Illustrative example:

```bash
./gradlew clean test
```

If CI separates steps like integration or contract tests, canonical commands must expose those tasks explicitly. Never assume `test` runs every verification layer automatically.

### 5.3. Log Commands and Variants

In logs or reports, capture:

- Exact command executed.
- Tasks, tags, profiles, and filters.
- JVM arguments and non-sensitive environment variables.
- Whether caching was active.
- Worker counts and retry policies.
- Working directory and runner type.

When commands grow complex, store them in version-controlled scripts or configs to eliminate manual copy-paste drift.

## 6. Comparing Configuration and Environment Variables

Configuration dictates which services the application calls, which rules execute, and which features toggle on. Local defaults often differ from pipeline-injected settings.

### 6.1. Separate Configuration from Secrets

Divide configuration into:

- **Non-sensitive configuration:** profile, timezone, locale, credential-free internal endpoints, feature flags, and timeout caps.
- **Secrets:** passwords, tokens, API keys, private keys, cookies, or credentials.

Both require explicit management, yet secrets must come from secret stores or CI secure mechanisms. Never commit secrets to repositories or print them to logs.

### 6.2. Validate Mandatory Variables

Applications should fail fast with clear messages when mandatory configuration is missing. Avoid silently falling back to production endpoints or unsafe defaults if an environment variable is unset.

Check presence without revealing values:

```bash
if [ -z "${TEST_API_BASE_URL:-}" ]; then
  echo "TEST_API_BASE_URL is required"
  exit 1
fi
```

Never use similar commands to print tokens or secrets. In PowerShell, check variables and log only presence/absence without printing secret contents.

### 6.3. Compare Profiles and Feature Flags

For instance, local runs might use profile `test` while CI accidentally runs `staging`. Profiles can differ across:

- Databases and seed data.
- Email or messaging behavior.
- Enabled/disabled features.
- Timeouts and retries.
- Authentication setups.

Log active profiles and relevant flags in reports. Where differences are intentional, tests must assert behavior aligned with that specific profile.

### 6.4. Avoid Workstation-Specific Config

Never rely on config files residing only on one developer's machine, manually exported variables, or personal home-directory credentials. Every setting needed to reproduce tests must live in version control or be supplied via controlled environment injection.

## 7. Comparing Data and Service State

Tests often pass locally because the database retains data from prior runs. CI uses clean databases, exposing missing migrations or incomplete setup.

### 7.1. Start from a Clean State

Verify tests run cleanly against fresh databases or schemas. Pipelines should include steps to:

1. Boot data services.
2. Apply migrations in order.
3. Load required seeds or fixtures.
4. Verify readiness.
5. Execute tests.
6. Clean up data or tear down environments per policy.

Never rely on pre-existing manually created records. If a test requires baseline data, build repeatable setup steps.

### 7.2. Verify Schema Versions and Migrations

Compare database versions, schemas, extensions, collations, and migration states. A test can pass against an older database yet fail on CI's fresh schema. Test both upgrade paths from supported versions and clean-install paths if required by the product.

### 7.3. Isolate Data Across Tests and Workers

Parallel tests can mutate the same account, record, or single-use code. Use per-test/run identifiers, transactions, or dedicated namespaces. Where fixtures must be shared, define explicit ownership and lifecycles.

### 7.4. Verify Readiness, Not Just Process Boot

A container or service process can be running before it is ready to serve requests. Use health checks or verify explicit conditions—database connectivity, completed migrations, and ready endpoints. Fixed sleeps never guarantee readiness.

### 7.5. Clean Up After Tests

Tests must clean up even when assertions fail. Leftover data makes subsequent tests pass or fail depending on order. In shared environments, scope resources by namespace or unique IDs so cleanup never deletes another job's resources.

## 8. OS, Filesystem, and Path Differences

Tests touching files or processes frequently uncover Windows vs. Linux differences.

### 8.1. Case Sensitivity

Some filesystems distinguish `Config.json` from `config.json`, while default environments elsewhere ignore case. Mismatched-case imports or paths work locally yet fail on Linux runners.

Keep filenames, packages, resources, and code paths strictly consistent. If the product supports multiple OSes, test across a suitable matrix.

### 8.2. Path Separators

Windows commonly uses `\\`, while Linux/macOS use `/`. Use language path APIs rather than manual string concatenation.

Java example:

```java
Path report = Paths.get(outputDirectory, "reports", "result.json");
```

Never hardcode root directories tied to a workstation path. Use configured working directories or framework-managed temp directories.

### 8.3. File and Execute Permissions

Linux runners may require executable bits on scripts. CI user read/write permissions can also differ from local accounts. Check required permissions without over-granting access.

### 8.4. Line Endings and Encoding

CRLF vs. LF, BOMs, or default charsets affect scripts, fixtures, and data parsing. Configure `.gitattributes`, explicit encodings, and consistent file readers. Never rely on machine-default charsets.

### 8.5. Locale and Timezone

Date formatting, decimal separators, string sorting, and error messages vary by locale. Timestamps shift with runner timezones.

Tests should pin locale/timezone explicitly whenever those are not under test. If verifying internationalization or timezones is the goal, build an intentional test matrix and log exact values.

## 9. Networking and Dependent Services

CI runners often sit behind distinct proxies, firewalls, DNS, certificate stores, and egress rules. Local connectivity success does not guarantee CI reaches the same endpoints.

### 9.1. Inspecting DNS, Proxies, and TLS

When requests fail, pinpoint whether errors occurred during name resolution, TCP connect, TLS handshake, authentication, or response handling. Never log secrets or full sensitive headers when enabling debug logs.

### 9.2. Comparing Endpoints and Environments

Confirm local and CI hit the same environment tier: local service, test environment, sandbox, or production. Use approved test endpoints per policy and verify configuration before triggering side effects.

### 9.3. Timeouts, Retries, and Quotas

Slower runners expose overly tight timeouts. Sandboxes enforce rate or request quotas. Separate timeouts caused by application code, runners, networks, or external providers.

Bound retries strictly to appropriate transient errors. Never blindly retry operations with side effects such as payments or notifications. Preserve attempt 1 diagnostics.

### 9.4. Keep Flaky Public Services Out of Unit Tests

Unit tests must not require internet access. Use stubs/fakes for logic; isolate sandbox or live-service contract/integration tests into separate suites with proper retry and environment policies.

## 10. Resources, Parallelism, and Stability

CI often provisions fewer resources than workstations while running multiple jobs concurrently.

### 10.1. CPU and Memory

CPU or RAM starvation slows tests, triggers timeouts, spikes GC pauses, or leads to OS OOM kills. Log runner capacities and heap caps. Avoid sizing timeouts against faster personal laptops.

### 10.2. Disk Space and Temporary Files

Build caches, artifacts, and test outputs can fill disks during long jobs. Use dedicated temp paths, clean up files along lifecycle boundaries, and log free disk space on write failures.

### 10.3. Concurrency Levels

CI may run test classes, workers, or jobs concurrently, surfacing:

- Shared static state or singletons.
- Shared test datasets.
- Colliding network ports or filenames.
- Exhausted external service quotas.
- Lock and transaction contention.

During debugging, run sequentially to gauge concurrency effects, then ramp worker counts gradually. Passing sequentially does not prove concurrency safety—test explicitly under CI's parallel configuration.

### 10.4. Wait Conditions and Flaky Tests

Never fix CI failures merely by bumping timeouts. When awaiting async state, poll observable conditions up to a clear deadline. Log the last step, timestamps, and dependency states on timeout.

### 10.5. Caches and Reused Workspaces

Caches speed runs yet can hide missing dependencies or retain stale artifacts. Reused workspaces can carry files from prior jobs. Clarify:

- Which caches are shared and by what keys.
- Which artifacts are reused.
- Which steps require cleaning.
- Which data must be generated fresh.
- How cached vs. clean runs are compared when debugging.

Avoid purging all caches on every run needlessly; that slows pipelines and masks cache-key flaws. Key caches on lockfiles, runtimes, and build configs.

## 11. Using Containers for Consistency

Containers package runtimes, system libraries, and tools to shrink local-vs-CI differences.

### 11.1. Benefits

- Identical base images and system dependencies.
- Standardized paths and process environments inside containers.
- Reduced reliance on host pre-installed software.
- Easier runner reproduction when images and configs are versioned.

### 11.2. Containers Do Not Make Environments Identical

Differences still remain across:

- Host kernels and operating systems.
- CPU architectures and instruction sets.
- Networking, DNS, proxies, and certificates.
- CPU/RAM/disk limits.
- Volume mounts and file permissions.
- Runtime secrets, environment variables, and configuration.
- Services outside the container.

Containers eliminate several drift sources without removing the need for alignment checks.

### 11.3. Pin Images and Versions

Use explicitly versioned images; for strict reproducibility, pin by digest. Avoid floating tags like `latest` in critical pipelines without controlled update governance.

### 11.4. Share Container Configs Between Local and CI

When projects provide Dockerfiles or dev containers, use matching images, mounts, and configs when reproducing bugs. Never bake secrets into images or build layers—inject secrets securely at runtime.

## 12. Process for Reproducing CI Failures Locally

When a test fails on CI yet passes locally, reproduce methodically without changing multiple variables at once.

### 12.1. Preserve CI Evidence

Gather:

- Commit SHA and checkout state.
- Command/task/profile and executed test list.
- Runtime, build tool, OS, and image.
- Non-sensitive configuration and mandatory variable names.
- Data identifiers, migrations, and seeds.
- Worker counts, timeouts, retries, and execution duration.
- Test logs, application logs, traces, screenshots, and artifacts.
- Dependency health, quotas, and runner resource metrics.

Never start by re-running before saving attempt 1 logs. Reruns may fail to reproduce initial conditions.

### 12.2. Check Out the Exact Revision

Ensure local work inspects the exact commit CI ran. Avoid uncommitted edits or differently resolved dependencies. If local changes exist, stash or reproduce on a clean checkout as appropriate.

### 12.3. Run the Exact Command and Filters

Match task, profile, tags, system properties, and concurrency. If CI runs the full suite, run the group and full suite after running standalone to catch cross-test interactions.

### 12.4. Simulate CI Conditions Step by Step

Change one group at a time:

1. Match JDK and build wrapper.
2. Match dependencies and lockfiles.
3. Match profile, non-sensitive env vars, and feature flags.
4. Use equivalent databases/containers and seeds.
5. Pin locale, timezone, and encoding if relevant.
6. Match worker counts and timeouts.
7. Run inside the CI container/image if available.
8. Verify networking, sandboxes, and quotas against test endpoints.

Varying one factor at a time isolates which difference matters. Changing JDK, database, and workers together may turn the test green without revealing what fixed it.

### 12.5. Reproduce on Equivalent Runners or Images

Whenever possible, run the exact CI container or runner image locally. If failures depend on runner-specific networking or permissions, create a tightly scoped diagnostic CI job with extra logging—without loosening permissions or printing secrets.

### 12.6. Confirm Root Cause and Add Controls

Once found:

- Fix code, tests, configuration, or pipeline at the true source.
- Add regression tests for the triggering condition where suitable.
- Retain necessary logs or evidence.
- Re-verify under triggering conditions and across related suites.
- Confirm quality gates were not weakened or faults masked by retries.

## 13. Classifying Failures by Origin

Not every CI-only failure is a CI bug. Classify from evidence.

| Category | Common Signs | Investigation Direction |
|---|---|---|
| Product defect | Wrong business outcome, reproducible under triggering conditions | Inspect logic, data, traces, and requirements |
| Test defect | Broken assertion, setup, cleanup, or locator | Review test code and oracle |
| Configuration error | Differing profile, endpoint, feature flag, or missing mandatory var | Compare configs and check defaults |
| Data error | Missing seeds, duplicate data, migration, or stale state | Spin up clean environment and verify setup |
| Infrastructure failure | Runner, network, DNS, disk, CPU, or backing service unavailable | Check platform status and health checks |
| Compatibility defect | OS, runtime, charset, timezone, or filesystem mismatch | Reproduce on matrix and standardize APIs |
| Flaky / race condition | Outcome shifts with timing, ordering, or concurrency | Preserve attempts, seeds, workers, and timelines |
| Pipeline error | Wrong command, skipped step, missing artifact, or bad job order | Audit workflow config and job dependencies |

Failures can span categories. A missing test cleanup is a test defect that triggers data errors in the next job. Log both root cause and contributing factors instead of slapping on a generic "CI flaky" label.

## 14. Designing Pipelines That Support Parity Checks

Pipelines should ease reproduction and emit sufficient diagnostic evidence on failure.

### 14.1. Declare Environments Explicitly

Declare runtime versions, images, build tools, profiles, required variables, timezones, and locales wherever they affect results. Avoid relying on implicit runner defaults.

### 14.2. Run Preflight Checks Before Tests

Include suitable preflight checks:

- Confirm runtime and build tool versions.
- Check presence of mandatory config variables.
- Verify test endpoints and health checks.
- Confirm databases are migrated and seeded.
- Verify directory permissions and required disk space.
- Log worker counts and resource caps.

Preflight steps should fail with actionable messages if prerequisites are missing—without printing secrets.

### 14.3. Keep Execution Commands Consistent

Pipelines should invoke version-controlled wrappers or project scripts. Intentional per-environment flag variations should be declared explicitly and logged.

### 14.4. Preserve Reports and Artifacts

Depending on test layer, store:

- Test reports showing per-test statuses.
- Scrubbed build and application logs.
- Traces, screenshots, or videos as needed.
- Commit SHA, image, and runtime versions.
- Dataset/seed IDs and migration versions.
- Execution durations, retry counts, and retry reasons.
- Preflight outcomes and dependency health.

Set appropriate retention and access controls. Filter or secure artifacts before upload if they may contain sensitive data.

### 14.5. Do Not Hide Failures with Infinite Retries

Retries fit clearly defined transient infrastructure errors. Pipelines must retain attempt 1 results, cap retry counts, and classify final states properly. Never convert a failing test into a clean pass just because a rerun happened to succeed.

## 15. Example Pipeline Configuration with Preflight and Artifacts

The YAML below is a conceptual illustration, independent of any specific CI vendor. Adjust field names and syntax to your actual platform.

```yaml
test-job:
  image: project-test-image:21
  variables:
    TZ: UTC
    LANG: C.UTF-8
  steps:
    - name: Record build context
      run: ./ci/record-context.sh
    - name: Validate required configuration
      run: ./ci/preflight.sh
    - name: Run regression tests
      run: ./gradlew --no-daemon clean test
    - name: Publish test reports
      if: always()
      artifacts:
        paths:
          - build/reports/tests/
          - build/test-results/
```

This example highlights three points: explicit environment declaration, preflight validation before tests, and artifact publication even on failure. In real setups, pin images per policy, inject secrets safely, and keep sensitive data out of artifacts.

### 15.1. Java Preflight Example

Record runtime versions without exposing secrets:

```bash
java -version
./gradlew --version
git rev-parse HEAD
```

For environment metadata, log only approved non-sensitive variables. Never run `env`, `printenv`, or full config dumps inside jobs holding secrets.

### 15.2. Recording Dependency Status

Preflight checks can hit health endpoints, query database versions, or inspect migration states. Log concise summaries like "database ready," schema version, and endpoint aliases instead of dumping raw responses containing sensitive payloads.

## 16. Investigation Example: Test Failing Only on Linux Runners

Suppose a test reading fixture `TestData/Customer.json` passes on Windows yet fails on CI Linux with a file-not-found error.

### 16.1. Collect Evidence

- Identical commit and test class.
- Local machine runs Windows; CI runner runs Linux.
- The repository fixture is named `testdata/customer.json`.
- The test references `TestData/Customer.json`.

### 16.2. Identify the Meaningful Difference

Local filesystems may be case-insensitive, whereas standard Linux filesystems are case-sensitive. Thus the mismatched path resolves on Windows yet fails on CI.

### 16.3. Fix and Verify

Fix the test path or rename the resource to match exactly. Re-run on both Windows and Linux. If both OSes are supported, retain both in the CI matrix to prevent regressions.

Another example: a test failing only in parallel might stem from two workers writing the same temp file. The fix is per-test/run temp directories—not permanently capping workers.

## 17. Maintaining Appropriate Parity

Local and CI environments do not need to match on every attribute. Decide what must be standardized, what needs intentional diversity, and what can safely differ.

### 17.1. Standardize Factors Affecting Determinism

Typically standardize:

- Runtime and build tool versions.
- Dependencies and resolution behavior.
- Commands, tasks, profiles, and test flags.
- Encoding and locale/timezone settings when not under test.
- Migrations and dataset creation.
- Required backing-service configurations.
- Timeout, retry, and result-collection rules.

### 17.2. Test Diversity Intentionally

Certain dimensions belong across multiple configurations:

- Supported operating systems and CPU architectures.
- Supported runtime versions.
- Product-supported locales and timezones.
- Browsers, devices, or viewport resolutions.
- Concurrency levels and load profiles.
- Database or broker versions in the compatibility matrix.

Place these variants explicitly inside a CI matrix rather than letting environments shift silently between runs.

### 17.3. Build Reproducible Development Environments

Options include dev containers, Docker Compose, bootstrap scripts, build wrappers, and setup docs. The goal is letting developers approximate CI locally without replicating full production infrastructure.

Bootstrap scripts must pin versions, handle errors clearly, and avoid downloading or running untrusted scripts. Inject secrets separately through secure mechanisms.

### 17.4. Re-Evaluate When Pipelines Change

Changing runner images, JDKs, build plugins, concurrency levels, or cache strategies constitutes an environment change that can alter test outcomes. Run representative checks, compare reports, and update docs.

## 18. Common Pitfalls

### 18.1. Assuming CI Is Always Wrong When Local Passes

CI may be exposing genuine bugs via clean environments, tighter permissions, or parallel execution. Reproduce and classify before dismissing results.

### 18.2. Running Only the Failing Test in Isolation

Isolated tests may pass once separated from cross-test interactions. Run the surrounding group and full suite matching CI concurrency.

### 18.3. Unknowingly Relying on Local Caches or State

Local caches and stale state mask missing setup steps. Verify on a clean checkout with fresh data.

### 18.4. Dumping All Environment Variables for Debugging

Logs can leak tokens, passwords, or personal data. Record only variable names, presence, and approved non-sensitive values.

### 18.5. Raising Timeouts to Mask Root Causes

Longer timeouts slow pipelines without fixing race conditions, deadlocks, or unready services. Await observable conditions within sensible bounds.

### 18.6. Chasing Identical Environments While Dropping Compatibility Matrices

If a product targets multiple OSes or runtimes, running a single image misses compatibility regressions. Standardize stable baselines while testing supported variations via matrices.

### 18.7. Retrying Until Green

Unbounded retries hide attempt 1 failures and overlook rare bugs. Preserve attempt histories and restrict retries by failure category.

### 18.8. Failing to Report Untested Scope

If CI skips integration tests because a sandbox is unavailable, reports must mark `blocked` and residual risk explicitly. Never report full-suite pass when slices never ran.

## 19. Checklist for Comparing Local and CI Conditions

When a test produces differing results, check:

- [ ] Identical commit and clean source state.
- [ ] Identical command, task, profile, and test scope.
- [ ] Identical runtime, build tool, and dependency versions.
- [ ] Operating system, architecture, and filesystem noted.
- [ ] Relevant config and feature flags compared without exposing secrets.
- [ ] Locale, timezone, encoding, and clocks controlled where needed.
- [ ] Equivalent database, schema, migrations, seeds, and data state.
- [ ] Endpoints, credential scopes, networking, DNS, TLS, and quotas verified.
- [ ] File permissions, working directories, and runner resources reviewed.
- [ ] Worker counts, parallelism, timeouts, and retries compared.
- [ ] Caches and reused workspaces do not mask missing setup steps.
- [ ] Attempt 1 logs, traces, reports, and artifacts preserved.
- [ ] Failure classified by product, test, config, data, infrastructure, or pipeline.
- [ ] Verified root cause fixed with appropriate regression coverage.
- [ ] Intentional differences captured in the environment matrix.

## 20. Conclusion

Aligning local conditions with CI helps teams understand why identical changes yield differing outcomes and makes testing reproducible. Compare revisions, commands, runtimes, dependencies, configuration, data, operating systems, clocks, permissions, networking, resources, and concurrency according to test goals.

When CI fails, preserve first-attempt evidence, reproduce on the exact revision, and vary one factor at a time under control. Standardize factors needing stability; use matrices to test intentional compatibility variations; and manage configs, data, and secrets through secure mechanisms. A strong pipeline does more than run tests—it records enough context for developers to understand results, isolate root causes, and fix bugs without masking quality signals.
