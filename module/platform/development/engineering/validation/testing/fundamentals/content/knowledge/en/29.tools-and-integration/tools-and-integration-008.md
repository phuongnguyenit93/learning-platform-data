# Role of IDEs, CI, and Execution Environments in Interpreting Results

> **Chapter: Tools and Integration** · Module **VALIDATION_TESTING_FUNDAMENTALS**  
> A test that passes on a developer's machine yet fails in CI does not automatically mean CI is broken or the product has a defect. Test results are shaped by how the IDE launches tests, build commands, JDKs, dependencies, environment variables, data, clocks, timezones, resource quotas, and concurrency levels. Containers package part of the environment, yet do not guarantee everything matches; real runtimes still involve configurations, permissions, networks, and external services. Accurate interpretation requires knowing where tests ran, with which tools, versions, and conditions, while capturing enough evidence to compare runs. This lesson guides you through distinguishing local, IDE, CI, container, and runtime contexts, spotting sources of divergence, and establishing reproducible recordkeeping.

## 1. Learning Objectives

After this lesson, learners will be able to:

1. Explain the roles of IDEs, build tools, CI runners, containers, and runtimes during test execution.
2. Distinguish a test result from its environment and how the test was launched.
3. Compare local terminals, IDEs, CI, containers, and deployed runtimes across factors that alter outcomes.
4. Inspect JDK/JVM, build tools, dependency graphs, and compiler/test runner configurations.
5. Identify the impact of environment variables, secrets, profiles, and feature flags.
6. Analyze failures that surface only under parallelism or altered resource limits.
7. Control clock, timezone, locale, filesystem, and network assumptions.
8. Collect test evidence and metadata to reproduce, compare, and classify failures.
9. Apply a structured diagnostic workflow when local, IDE, CI, and runtime outcomes diverge.
10. Avoid jumping to conclusions from a single run or from “works on my machine.”

## 2. How Tools and Environments Affect Results

Test outcomes depend on far more than source code alone. One run can be modeled as:

\[
\text{Result} = f(\text{code},\text{test},\text{toolchain},\text{config},
\text{data},\text{runtime},\text{resources},\text{timing})
\]

This is a mental model: identical code and tests can still yield different outcomes if JDK, dependencies, configuration, or timing differ.

### 2.1. Components to Distinguish

| Component | Role | Examples |
| --- | --- | --- |
| IDE | Authors code, configures projects, and launches tests | IntelliJ IDEA, Eclipse, VS Code |
| Build tool | Resolves dependencies, compiles, tests, and packages | Gradle, Maven |
| Test runner | Discovers and executes tests | JUnit, TestNG, pytest |
| Local environment | Developer's machine and local setup | Locally installed JDK, env vars, local database |
| CI system | Automates pipeline execution per commit/build | Runners, agents, jobs, caches, and artifacts |
| Container | Packages filesystem, processes, and dependencies at config level | Docker image |
| Runtime | Execution environment for app/tests post-build | JVM, OS, network, database, services |
| External dependency | External systems called during tests | Payment sandbox, identity provider, message broker |

An IDE is typically a control interface. Pressing Run may invoke a JDK, classpath, working directory, and environment different from standard build commands. CI may invoke the same Gradle wrapper yet run on a different runner with different environment variables and concurrency. Containers fix an image yet still share the host's kernel, CPU, clock, and network.

### 2.2. A Result Only Has Meaning Within Its Run Scope

Instead of recording “tests passed,” record:

- Which tests and test version?
- Which commit/build?
- Launched by which command or run configuration?
- Which JDK and build tool versions?
- Which environment/profile?
- Executed sequentially or in parallel?
- Which dependencies were real, mocked, faked, or sandboxed?
- At which moment and observation point was the result checked?

Without these facts, comparing local and CI runs rests on guesswork.

## 3. Comparing Local, IDE, CI, Container, and Runtime Contexts

| Execution context | Common characteristics | Differences that can affect tests | Evidence to capture |
| --- | --- | --- | --- |
| Local terminal | Uses local shell and installed toolchains | Default JDK, `PATH`, working directory, leftover files | Command, versions, filtered env, logs |
| IDE | Maintains own run configs and project model | IDE/project JDK, classpath, VM options, env, working dir | Run configuration, test output, IDE/build versions |
| CI runner | Shared or ephemeral agent machine | Image, cache, secrets, resource quotas, parallel workers | Job ID, runner image, pipeline logs, artifacts |
| Container | Packaged image and filesystem | Image tag, mounts, user, network, timezone, CPU/memory limits | Image digest, container config, logs |
| Deployed runtime | Configuration near or matching production | Runtime version, secrets, feature flags, service topology, data | Release/build ID, config version, traces/metrics |

### 3.1. Local Terminal

Developer machines frequently have:

- Multiple installed JDKs or build tool versions.
- Pre-populated dependency caches.
- Personal configuration files.
- Already-running databases, caches, or containers.
- Environment variables set in shell profiles.
- Data or files left behind from earlier runs.

A locally passing test may inadvertently depend on cached dependencies, undocumented environment variables, or stale data absent in CI.

### 3.2. IDE

An IDE can execute tests in two ways:

- Delegating execution to the project's build tool.
- Using the IDE's built-in runner with custom settings.

Settings to inspect:

- Project SDK and module SDK.
- JRE selected for test run configurations.
- VM options and system properties.
- Environment variables.
- Working directory.
- Classpath/module path.
- Test filters and test discovery.
- Whether build/run actions delegate to Gradle/Maven or use the IDE runner.

If the IDE invokes JUnit directly while CI runs a Gradle task with a forked JVM, the two runs can differ in classpath, lifecycle, JVM arguments, and test ordering.

### 3.3. CI Runner

CI builds its environment from pipeline definitions:

- Runner/agent and image.
- Checkout depth and source revision.
- Dependency caches.
- JDK/build tools.
- Environment variables and secrets.
- Test shards, workers, and retry policies.
- Service containers such as databases or brokers.
- Timeouts, CPU/memory quotas, and artifact retention.

A CI failure can stem from a product defect, test defect, pipeline misconfiguration, resource starvation, or unavailable dependencies. Classify using evidence rather than dismissing it as a “CI issue.”

### 3.4. Containers

Containers help pin:

- Base images and OS packages.
- JDK/runtime versions.
- Dependencies baked into the image.
- Users and filesystem permissions.
- Working directories and entrypoints.

Yet containers do not isolate everything automatically:

- Kernel and aspects of OS behavior come from the host.
- CPU/memory quotas and scheduling depend on the host/runtime.
- Networking, DNS, port mappings, and external services can differ.
- Volume mounts can inject host files.
- Clocks/timezones may be configured or inherited.
- Image tags can mutate unless pinned by digest.

### 3.5. Deployed Runtime

The deployed runtime can differ from test environments in:

- JVM/OS or runtime patch versions.
- Memory, CPU, thread pools, and connection pools.
- Secrets, feature flags, and configuration profiles.
- Network topology, DNS, TLS, and identities.
- Database schemas and data volume.
- Caches, queues, schedulers, and background workers.
- Observability sampling and log levels.

Passing in CI does not prove production behavior when critical conditions diverge. Document how representative the test environment actually is.

## 4. JDK, JVM, and Build Tool Versions

Toolchain versions can alter compilation, classloading, test execution, and dependency resolution.

### 4.1. Distinguishing JDK and JVM

- **JDK:** the development kit, including compiler and runtime tools.
- **JVM:** the virtual machine executing Java bytecode.
- **Java language level:** syntax/language features accepted by the compiler.
- **Target bytecode:** bytecode version emitted by compilation.
- **Runtime version:** actual JVM executing the app or tests.

A project may compile with a newer toolchain while targeting older bytecode; conversely, an IDE might compile with a different JDK than CI. Verify both the compiler toolchain and the test-executing JVM.

### 4.2. Common JDK Differences

- APIs present in a newer JDK yet absent from the target runtime.
- Garbage collection or memory behavior shifts.
- TLS, certificate store, and security defaults.
- Charset/locale/timezone defaults.
- Reflection/module access warnings or errors.
- Compiler diagnostics or annotation processing differences.
- Native library compatibility.

Never assume matching major versions guarantee identical behavior. Record exact vendor and build versions when diagnosing runtime-sensitive failures.

### 4.3. Checking Versions from Terminal

Example commands:

```bash
java -version
javac -version
./gradlew --version
./gradlew test
```

On Windows, the wrapper is typically `gradlew.bat`; on Unix-like systems, run `./gradlew`. Using the repository wrapper controls the Gradle version, though it does not guarantee matching JDKs automatically.

### 4.4. Toolchains and Project SDKs

Projects should declare a deliberate JDK/toolchain instead of relying on each machine's default JDK:

```kotlin
java {
    toolchain {
        languageVersion.set(JavaLanguageVersion.of(21))
    }
}
```

This is a Gradle Kotlin DSL example. Choose the version matching project requirements. Configure IDEs, local terminals, and CI to respect that toolchain.

## 5. Dependency Versions and Resolution

Two machines can share identical source code yet resolve different classpaths.

### 5.1. Why Dependencies Diverge

- Versions declared as ranges or dynamic versions.
- Lockfiles/lock states unused or out of sync.
- Stale dependency caches.
- Different repositories/mirrors.
- Transitive dependencies resolving differently.
- Different plugin/build script versions.
- Mutable snapshot dependencies or overwritten artifacts.

### 5.2. Direct and Transitive Dependencies

A module declares library A, which pulls in B and C. If B's version shifts, test behavior can change even without editing B directly in build files.

Best practices:

- Pin versions per project policy.
- Use dependency locking/version catalogs where appropriate.
- Inspect `dependencyInsight`/dependency trees when conflicts arise.
- Save build scans or resolved dependency reports when supported.
- Never treat caches as the source of truth for dependencies.

### 5.3. Inspecting the Dependency Tree

```bash
./gradlew dependencies
./gradlew dependencyInsight --dependency junit
```

Exact configuration and task names depend on the build. The goal is inspecting actual resolved versions rather than trusting a single declaration line.

### 5.4. Test Runner and Plugin Versions

JUnit, Gradle Test, Maven Surefire/Failsafe, or related plugins affect:

- Test discovery.
- Parallel execution.
- Forked JVMs.
- Lifecycle and setup/teardown.
- Retries/quarantine.
- Report formats.

If the IDE uses its built-in runner while CI uses a build plugin, check whether both share the same engine, extensions, and lifecycle.

## 6. Environment Variables, Profiles, and Secrets

Environment variables control endpoints, profiles, feature flags, credentials, locales, and application behavior.

### 6.1. Variables Commonly Affecting Tests

- `APP_ENV`, `SPRING_PROFILES_ACTIVE`, or equivalent profile selectors.
- `DATABASE_URL` and connection options.
- `API_BASE_URL` or service endpoints.
- `FEATURE_*` flags.
- `TZ`, `LANG`, `LC_ALL`.
- `JVM_OPTS`, `JAVA_TOOL_OPTIONS`.
- Proxy, truststore, and certificate paths.
- Timeouts, retry counts, and worker counts.

Exact variable names depend on the application. Never assume every project uses identical conventions.

### 6.2. Different Profiles Alter Logic

Examples:

- Local uses a fake payment gateway.
- CI uses a payment sandbox.
- Production uses the real provider.
- A feature flag is enabled only on staging.
- Local profiles disable email sending or schedulers.

A test passing locally may never exercise code paths executed in CI or runtime. Record profile and dependency modes in reports.

### 6.3. Secrets and Credentials

CI may inject secrets from a secret store while local runs read personal config files. Authentication or authorization failures can result from:

- Missing or expired secrets.
- Different scopes/roles.
- Missing certificates.
- Endpoints pointing to the wrong environment.
- Clock skew invalidating tokens early or late.

Never print secrets, tokens, or passwords into logs. When collecting evidence, record only secret reference names/versions or permitted status flags—never raw values.

### 6.4. Recording Configuration Safely

Safe to record:

- Profile name.
- Names of relevant environment variables.
- Non-sensitive values.
- Secret references/versions where permitted.
- Config artifact hashes or fingerprints when needed.

Never dump all environment variables into bug reports or CI artifacts if credentials might leak.

## 7. Parallelism, Threads, and Execution Order

Tests passing sequentially may fail when run in parallel.

### 7.1. Sources of Divergence

- Tests writing to the same record, file, or cache key.
- Shared mutable fixtures.
- Global state or singletons.
- Contended ports or network resources.
- Tests sharing accounts or mailboxes.
- Undersized database connection pools.
- Background jobs mutating state concurrently with tests.
- Test runners sharding suites and altering execution order.

### 7.2. Distinguishing Layers of Parallelism

- Parallel test methods inside one JVM/process.
- Multiple forked JVMs/processes.
- Multiple CI workers/containers.
- Multiple concurrent jobs/pipelines.
- Concurrent requests within a single concurrency test.

Each layer has a different shared-state boundary. Static variables are shared within one JVM yet isolated across processes; external databases or caches can remain shared across all workers.

### 7.3. Investigation Steps

1. Run the failing test in isolation.
2. Run the suite sequentially.
3. Run the suite in randomized order if supported.
4. Run in parallel with low worker counts, then ramp up.
5. Log worker ID, test ID, and resource namespaces.
6. Audit shared fixtures, databases, files, caches, queues, and cleanup.

If a test fails only under parallelism, resist disabling parallelism permanently. Hunt down contended state or concurrency defects; serialize only when an exclusive resource truly cannot be isolated and document the reason.

### 7.4. Parallelism Changes Resource Pressure

Running many tests concurrently can:

- Exhaust connection pools.
- Trigger provider rate limits.
- Raise latency or cause timeouts.
- Exhaust memory/CPU.
- Cause lock contention.
- Starve schedulers or background workers.

A CI timeout may indicate resource saturation rather than an assertion bug. Correlate metrics with runner quotas.

## 8. Clocks, Timezones, Locales, and Calendars

System time affects tokens, deadlines, business dates, schedulers, and assertions.

### 8.1. Timezone Differences

A developer's machine may use `Asia/Ho_Chi_Minh`, while containers/CI run in `UTC`. The same instant can format to different calendar dates across midnight boundaries.

Example:

- Event stored at `17:30 UTC`.
- In `UTC+7`, that is `00:30` the next day.
- Assertions comparing dates in local timezone can diverge from CI.

Store and exchange instants in UTC when contracts specify instants; convert timezones only for display or explicit business calendars.

### 8.2. Clock Skew and Execution Timing

Distributed systems can exhibit clock skew affecting tokens, signatures, certificates, and event ordering. Record timestamps and timezones; use trace/sequence metadata rather than relying purely on wall clocks to infer ordering.

### 8.3. Locale and Charset

Locales influence:

- Decimal and thousands separators.
- Date formatting.
- String collation/sorting.
- Case conversion.
- Localized error messages.

Default charsets affect file reading/writing. Specify encodings explicitly in tests when contracts demand them instead of relying on machine defaults.

### 8.4. Controlling Clocks in Tests

Avoid calling the system clock directly inside business rules. Pass timestamps or inject a `Clock` so tests can supply deterministic instants:

```java
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;

Clock fixedClock = Clock.fixed(
    Instant.parse("2026-12-14T10:00:00Z"),
    ZoneOffset.UTC
);
```

This is a Java example. Tests can verify behavior before, right at, and after boundaries without waiting in real time.

## 9. Resources, Filesystems, and Networks

### 9.1. CPU and Memory

CI runners/containers often have lower CPU quotas or memory limits than local laptops, causing:

- Slower execution.
- More frequent garbage collection.
- Different thread scheduling.
- Timeouts.
- OOM-killed processes.

Capture CPU/memory limits and exit codes when investigating. Do not merely bump timeouts if the root cause is a resource leak or contention.

### 9.2. Filesystems and Working Directories

IDEs may run from a module directory while Gradle/CI run from the repository root or another working directory. Relative paths can point to different files or fail to resolve.

Other differences:

- Filesystem case sensitivity.
- File permissions and user IDs.
- Line endings.
- Temporary directories.
- Volume mounts.
- Path separators.
- File encodings.

Prefer explicit resource paths, test-managed temporary directories, and explicit encodings.

### 9.3. Networks and External Services

- Local runs reach services on `localhost`; containers have isolated network namespaces.
- CI may traverse proxies or firewalls.
- DNS/service discovery differs.
- TLS truststores differ.
- Provider sandboxes may rate-limit or behave unstably.
- Ports may already be occupied.

Never hardcode local network assumptions into integration tests. Record endpoint identities (never secrets), network modes, and dependency statuses.

### 9.4. Resource Lifecycle

Tests must release:

- Temporary files.
- Sockets/servers.
- Database connections.
- Threads/executors.
- Containers.
- Subscriptions/queue consumers.
- External sandbox resources.

Failed cleanup can break subsequent tests or exhaust CI agents. Run cleanup in `finally`/teardown hooks and report cleanup failures.

## 10. Container Reproducibility and Container Limitations

Containers package fairly consistent environments, yet must be pinned and documented properly.

### 10.1. Pin Images

Mutable tags like `latest` can point to new contents over time. For reproducible builds, record image digests or immutable versions per project policy.

### 10.2. Record Container Configuration

Record:

- Image name and digest.
- Entrypoint/command.
- User ID/group.
- Working directory.
- Mounted volumes.
- Environment profile (without exposing secrets).
- CPU/memory limits.
- Network mode.
- Port mappings.
- Timezone and locale.

### 10.3. Containers Do Not Equal Production Parity

Test containers can still differ from production runtimes in:

- Kernel/architecture.
- Resource limits.
- Orchestration and service topology.
- Secret injection.
- Storage/network policies.
- Autoscaling and load.
- Observability configuration.

When risks depend on these factors, supplement container tests with staging/system tests or production-safe observability/canaries per governance.

## 11. Interpreting Differences Across IDE, Local, and CI

Before drawing conclusions, identify the first difference between two runs.

| Symptom | Likely areas to check | Priority evidence |
| --- | --- | --- |
| IDE passes, terminal fails | IDE JDK, runner, working dir, VM options | Run config, command, versions |
| Local passes, CI fails | JDK/dependencies/config/resources/parallelism | CI image, dependency report, env profile, job logs |
| CI passes, runtime fails | Runtime config, topology, data, permissions, traffic | Deployment version, config fingerprint, traces/metrics |
| Container passes, host fails | Mounts, user, OS, filesystem, network | Image digest, mounts, UID, host details |
| Sequential passes, parallel fails | Shared state, resource contention, races | Worker IDs, test order, resource IDs |
| UTC passes, local timezone fails | Date boundaries, locales, clocks | `TZ`, timestamps, clock injection |
| JDK A passes, B fails | APIs, compiler, JVM behavior, dependency compatibility | JDK vendor/version, stack traces |
| Times out only in CI | CPU/memory quotas, queueing, external rate limits | Resource metrics, test duration, dependency latency |

### 11.1. Compare Using One Variable at a Time

Do not change JDK, dependencies, timezone, and worker count all at once and re-run. If the outcome flips, you will not know which factor mattered.

Vary one controlled factor at a time:

1. Hold code/build constant, vary JDK.
2. Hold JDK constant, vary dependency resolution.
3. Hold toolchain constant, compare environment/profile.
4. Hold config constant, vary parallelism.
5. Hold the above constant, inspect timezone/clock.

When multiple factors interact, build a small comparison matrix rather than guessing randomly.

### 11.2. Reproducing Inside the CI Container

If the pipeline publishes its image and commands, run the exact image digest and command in an authorized local environment. Compare:

- Source revision.
- JDK and Gradle/Maven versions.
- Dependency lock/resolution.
- Filtered environment variables.
- Volumes and working directory.
- CPU/memory limits.
- Parallel workers.

Reproducing close to CI narrows differences, though it still cannot replicate shared CI runners or external services completely.

## 12. Evidence and Metadata to Collect

Test results require sufficient metadata to pinpoint exact run conditions.

### 12.1. Metadata Checklist

| Group | Fields to record |
| --- | --- |
| Source | Commit SHA, branch, build number, artifact/image digest |
| IDE | IDE name/version, project SDK, run configuration |
| Build | Gradle/Maven wrapper version, task/command, plugins |
| Runtime | JDK vendor/version/build, JVM options, OS/architecture |
| Dependencies | Lockfile/version catalog, resolved dependency report |
| Config | Profile, relevant environment variable names, feature flags |
| Execution | Test IDs, runner, fork count, worker count, order/seed |
| Time | UTC timestamp, timezone, locale |
| Resources | CPU/memory limits, disk, connection pool, container limits |
| Services | Dependency identity/version, health, endpoint class |
| Result | Pass/fail/blocked, first attempt, retries, duration |
| Evidence | Console logs, test reports, stack traces, trace IDs, artifacts |

### 12.2. Run Manifest Example

```yaml
run_id: CI-2026-12-14-0042
source:
  commit: 8f31a2c
  artifact: checkout-service:2.8.1
toolchain:
  jdk: "21.0.x"
  gradle_wrapper: "8.x"
execution:
  command: "./gradlew test"
  workers: 4
  retry_policy: "disabled"
environment:
  profile: "qa"
  timezone: "UTC"
  locale: "en_US"
resources:
  cpu_limit: "2"
  memory_limit: "4Gi"
result:
  passed: 90
  failed: 2
  blocked: 1
```

This illustrates structure rather than a mandatory schema. Replace shorthand like `21.0.x` with exact project versions when reproducing failures. Never include secrets or credentials in manifests.

### 12.3. Evidence to Preserve

- Executed command and exit code.
- Full test report, not just summary lines.
- Stack traces and filtered logs.
- CI job/run ID.
- Build artifact/image digest.
- Dependency resolution report when versions are suspect.
- Secret-free environment/config fingerprint.
- Test data/seed/worker IDs.
- Screenshots/traces/network captures for UI/API tests.

### 12.4. Protecting Evidence

Never attach:

- Passwords, access tokens, cookies, private keys.
- Secret environment variables.
- Unnecessary personal data.
- Sensitive production payloads without authorization.

Redact before sharing and restrict access to raw evidence per policy. You may log secret reference names or provisioning status flags, never secret values.

## 13. Investigation Workflow: Passes Locally, Fails in CI

1. **Confirm identical source:** compare commit SHAs, generated code, and artifacts.
2. **Compare commands:** do the IDE runner, terminal command, and CI task match?
3. **Compare toolchains:** JDK vendor/version, Gradle/Maven wrapper, compiler target.
4. **Compare dependencies:** resolved graph, lock state, plugins, and test engines.
5. **Compare configurations:** profiles, environment variables, feature flags, and secret references.
6. **Compare execution:** test order, worker/fork counts, retries, and test selection.
7. **Compare runtime:** OS, architecture, timezone, locale, filesystem, and network.
8. **Compare resources:** CPU/memory, database pools, file descriptors, and timeouts.
9. **Reproduce close to CI:** use identical image/command/non-sensitive config if possible.
10. **Isolate the cause:** change one factor at a time and preserve evidence per run.
11. **Fix and verify:** run targeted tests, relevant suites, and the standard pipeline.

Never start by bumping timeouts, disabling parallelism, or swapping JDKs without evidence. Those changes can bury the real root cause.

## 14. Worked Practice: Test Passes in IDE Yet Fails in CI

### 14.1. Symptom

A developer runs a coupon expiration test in the IDE and sees it pass. CI runs the same test and fails on the expiration date.

### 14.2. Hypotheses

- IDE uses the local machine timezone; CI uses UTC.
- The test reads the real system clock.
- JDK versions differ.
- CI runs tests in parallel using a shared fake clock.
- Test runners use different working directories or configs.

### 14.3. Evidence Collected

| Metadata | IDE | CI |
| --- | --- | --- |
| Source commit | `8f31a2c` | `8f31a2c` |
| JDK | `21.0.x` | `21.0.x` |
| Timezone | `Asia/Ho_Chi_Minh` | `UTC` |
| Workers | `1` | `4` |
| Test command | IDE JUnit runner | Gradle `test` |
| Actual | Coupon valid | Coupon expired |

### 14.4. Varying One Variable at a Time

1. Matching commit and JDK lower the likelihood of toolchain drift.
2. Timezone mismatch stands out as a prime hypothesis to test.
3. Inspect whether the test uses `LocalDate`/`LocalDateTime` or the system clock.
4. Run CI tests sequentially to check whether parallelism plays any role.
5. Inject a fixed UTC `Clock` into the business logic.
6. Re-run with the exact same instant in both IDE and CI.

### 14.5. Illustrative Conclusion

If a test computes `LocalDate` using the default timezone, the same instant can fall on two different calendar dates. The durable fix is defining the business timezone in requirements, using explicit `Clock`/`ZoneId`, and testing boundaries. Merely switching CI's timezone to make tests pass masks a hidden dependency if production runs in another timezone.

## 15. Worked Practice: Passes Sequentially Yet Fails in Parallel CI

### 15.1. Symptom

A test creates a user with `test@example.test`. When run alone it passes; when CI runs across multiple workers, runs intermittently hit duplicate key errors or other tests sign in to the wrong account.

### 15.2. Hypotheses

- Multiple workers use the same hardcoded email.
- Database fixtures are shared.
- One test's cleanup deletes another test's data.
- Tests share caches/sessions.

### 15.3. Evidence

- Worker ID and test ID.
- Redacted email/user ID or test namespace.
- Database unique constraint error.
- Test ordering and timestamps.
- Cleanup logs.

### 15.4. Remediation

- Generate unique identifiers per test/run.
- Scope namespaces by worker.
- Restrict cleanup to IDs created by that test.
- Avoid shared mutable fixtures.
- Keep a dedicated integration test verifying the unique constraint itself.

Do not turn off parallelism by default. If a test genuinely checks contention on one account, design an explicit concurrency scenario with its own oracle.

## 16. Writing a Test Environment Contract

Projects can define a standard environment contract to curb discrepancies:

- JDK vendor and version.
- Build tool wrapper.
- Dependency locking/version catalog.
- Test runner and plugins.
- OS/container base image and digest.
- Locale/timezone.
- Profiles and feature flags.
- Database/broker versions.
- Minimum CPU/memory.
- Parallelism/retry policies.
- Data seeding/cleanup rules.
- Artifact/evidence retention.

### 16.1. Environment Documentation Elements

| Section | Contents |
| --- | --- |
| Purpose | Which test types the environment supports |
| Provisioning | How it is created and configured |
| Versions | Toolchain and service versions |
| Configuration | Profiles, non-sensitive env variables |
| Data | Seeds, namespaces, and cleanup |
| Execution | Commands, worker counts, and timeouts |
| Observability | Logs, traces, metrics, and artifact storage |
| Limitations | Differences from runtime/production |

An environment contract aligns developers, CI owners, and QA on shared assumptions. Version it and update it whenever toolchains or dependencies change.

## 17. Common Mistakes

| Anti-pattern | Consequence | Improvement |
| --- | --- | --- |
| “IDE passes so CI is wrong” | Overlooks run-config differences | Compare commands, JDK, env, and test runners |
| “CI failure must be a product bug” | Could be toolchain/resource/config | Collect metadata and classify |
| Recording only major Java version | Misses vendor/build/runtime differences | Record full versions and toolchains |
| Using dynamic dependency versions | Irreproducible builds | Pin/lock versions and save resolved graphs |
| Dumping all environment variables | Risks exposing secrets | Log only filtered, relevant variables |
| Relying on default timezone | Machine-dependent results | Specify UTC/`ZoneId` per contract |
| Disabling parallelism to stay green | Masks shared state or race conditions | Investigate ownership and contention |
| Bumping timeouts endlessly | Masks resource leaks or slow dependencies | Measure latency, define SLAs, find root causes |
| Mutable container tags | Same tag serves different bytes | Pin digests and record image metadata |
| Archiving only CI summary lines | Lacks investigative evidence | Save full reports, logs, traces, and artifacts |
| Using mocks to claim real runtime works | Exceeds evidence scope | Add integration/system tests |
| Omitting test selection records | Unfair comparisons across builds | Record suite versions and test IDs |

## 18. Practice Exercises and Reference Answers

### Exercise 1 — IDE Passes, CI Fails

Tests pass when clicking Run in the IDE yet fail under Gradle in CI.

**Question:** List at least six factors to compare before editing code.

**Suggested Answer:** Source commit, IDE run configuration/test runner, JDK vendor/version, Gradle wrapper/plugins, resolved dependencies, working directory/classpath, environment/profile, test selection, parallel workers, timezone/locale, and resource limits.

### Exercise 2 — Different JDKs

Local runs JDK 21, CI runs JDK 17. Tests compile locally yet CI reports a missing API.

**Question:** Is this a test bug?

**Suggested Answer:** Likely a toolchain mismatch. Identify the project's target JDK and bytecode version; align toolchains across IDE, local, and CI, or adjust code to match the compatibility contract. Record full versions and re-run using the standard toolchain.

### Exercise 3 — Dependency Drift

Without source edits, today's build fails after a transitive library changed.

**Question:** What evidence is needed?

**Suggested Answer:** Dependency locks/resolved graphs, repository metadata, plugin versions, build caches, and build scans. Pin/lock versions per policy; inspect actual resolved artifacts rather than only direct declarations.

### Exercise 4 — Different Secrets/Profiles

Local uses a fake payment provider; CI uses a sandbox and gets HTTP 401.

**Question:** What must be distinguished?

**Suggested Answer:** Provider mode, endpoint, credential reference/version, role/scope, certificates, profile, and network. Do not print secrets; check credential provisioning status and redacted request metadata. Do not conclude payment logic is broken when the provider rejected authentication.

### Exercise 5 — Parallel Failure

The suite passes with worker count 1 yet fails with worker count 6.

**Question:** Which causes should be examined?

**Suggested Answer:** Shared database rows, mutable fixtures, global state, file/cache keys, queues, account quotas, connection pools, and race conditions. Record worker/resource IDs; run tests in isolation, shuffled, and under controlled parallelism.

### Exercise 6 — Timezone

Tests report different expiration dates between a `UTC+7` laptop and a `UTC` container.

**Question:** Fix the test or the machine configuration?

**Suggested Answer:** Identify the business timezone and instant in the contract. Inject explicit `Clock` and `ZoneId`; test before, at, and after boundaries. Do not just switch the container's timezone if doing so masks an implicit default dependency.

### Exercise 7 — Irreproducible Container

Tests pass in a local container yet fail in CI using the same image tag.

**Question:** Can we conclude the environments are identical?

**Suggested Answer:** No. Compare image digests, host architecture/kernel, mounts, UIDs, networks, CPU/memory limits, environment variables, secrets, service containers, and parallelism. Identical tags do not guarantee identical image bytes.

### Exercise 8 — Timeout Evidence

CI tests time out, yet the log contains only “Test failed.”

**Question:** What evidence must be added?

**Suggested Answer:** Full test reports/stack traces, test durations, executed commands, worker IDs, CPU/memory metrics, thread dumps where helpful, dependency latency/health, timeout configs, build/image digests, and correlation traces. Redact credentials before archiving/sharing.

## 19. Cross-Environment Result Interpretation Checklist

### Toolchain

- [ ] Record JDK vendor/version/build and test-executing JVM.
- [ ] Record Gradle/Maven wrapper and plugin versions.
- [ ] Confirm IDE uses the matching project SDK/run configuration.
- [ ] Check dependency resolution/lock state.

### Configuration

- [ ] Record profiles and relevant feature flags.
- [ ] Compare endpoint/dependency modes.
- [ ] Verify secret references/credential states without exposing values.
- [ ] Record timezone, locale, and encoding.

### Execution and Resources

- [ ] Record commands, test selection, runners, and retry policies.
- [ ] Record worker/fork counts and test order/seeds where applicable.
- [ ] Check CPU/memory, connection pools, and timeouts.
- [ ] Check filesystems, users/permissions, mounts, and networks.
- [ ] Confirm resource cleanup and lifecycles.

### Evidence and Conclusions

- [ ] Commit/build IDs and artifact/image digests present.
- [ ] Full test reports, logs/traces, and exit codes present.
- [ ] Evidence linked to test IDs/run IDs.
- [ ] No exposed secrets or sensitive data.
- [ ] Product defects, test defects, toolchain/config issues, and environment issues separated.
- [ ] Limitations documented whenever test environments differ from deployed runtimes.

---

## Key Takeaways

IDEs, local terminals, CI, containers, and runtimes are distinct execution contexts; identical source code never guarantees identical outcomes if JDKs, dependencies, runners, profiles, environment variables, parallelism, clocks, timezones, resources, or networks differ. When a test fails, compare source and command first, then toolchains, dependencies, configuration, execution modes, runtimes, and resources—varying one controlled factor at a time. Containers improve reproducibility yet cannot erase host or topology differences. Capture run IDs, commits, versions, image digests, test reports, logs/traces, and filtered configurations while protecting secrets. **A test result is interpreted accurately only when you know the conditions under which it was produced, what was observed, and what evidence limitations remain.**
