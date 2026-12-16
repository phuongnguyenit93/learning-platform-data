# Keeping Run Configurations Reproducible on a Local Machine

## 1. Why is a CI-only integration test failure hard to fix?

An integration test verifies learner course enrollment: an HTTP API writes an enrollment to PostgreSQL, an outbox publisher emits `EnrollmentCreated` to Kafka, a consumer updates a projection in Redis, and the system calls a WireMock-stubbed HTTP dependency. In CI, the test fails:

```text
EnrollmentWorkflowIT.shouldPublishOneEnrollmentEvent
Expected: 1
Actual:   0
CI job:   integration-shard-3
```

The developer runs `./gradlew test` locally and everything passes. That does not prove CI is wrong, because the two commands may actually **run different test suites in different environments**. CI may invoke `:backend:integrationTest`, filter to a shard, enable JUnit parallelism, use Java 21, launch brokers via Testcontainers, enforce UTC, pass a fixed seed, and activate the `integration-ci` profile. Locally, `test` may run only unit tests, Docker may be unready, or the Spring context may target a different dependency.

To debug effectively, the first question is not "How do I rerun the test?" but:

> **What exact command, source revision, configuration, resources, and initial state did CI actually run, and which conditions must my local machine recreate for a valid comparison?**

This lesson belongs to the **CI and Reporting** chapter of the `VALIDATION_TESTING_SCOPE_INTEGRATION_TEST` module. The module teaches how to design integration tests verifying real interactions across APIs, services, databases, messaging, and external dependencies, practicing JUnit, Spring TestContext, Testcontainers, fixtures, transactions, and data isolation for stable CI suites.

**Keeping run configurations reproducible** means preserving an *execution contract* detailed enough for someone else to rerun the **exact test set** in an **equivalent environment**, observe the same failure boundaries, and compare outcomes. It does not mean cloning every OS variable verbatim or promising identical thread/network interleavings.

### Learning Objectives

After this lesson, you will be able to:

1. Distinguish **replaying the same command**, **recreating the environment**, **recreating data**, and **reproducing concurrency schedules**.
2. Record commands, Gradle tasks, test selectors, tags, flags, shard manifests, JDK/Gradle versions, commits, and resource profiles as an execution record.
3. Ensure `-P`, `-D`, and environment variables reach the **test worker JVM**, not merely the Gradle daemon.
4. Rerun a test class or entire shard on Windows PowerShell and Linux/macOS shells without accidentally changing scope.
5. Keep Testcontainers, PostgreSQL/Kafka/Redis, and WireMock consistent in lifecycle, namespaces, and endpoints across CI and local runs.
6. Preserve random seeds, UTC/locale, `Clock`, fixture IDs, and key timestamps without leaking secrets.
7. Use JUnit XML, CI logs, container logs, and manifests to diagnose CI-only failures.
8. Identify clearly what is reproducible vs. what requires explicit control (schedulers, races, retries, network faults).

## 2. Four levels of reproducibility

| Level | What is preserved? | What can you conclude? | What remains unproven? |
| --- | --- | --- | --- |
| **Command** | Executable, arguments, test filters, working directory | Runs the same task/selectors if builds match | Whether dependencies/environment match |
| **Code and environment** | Commit, JDK, Gradle wrapper, dependency/container versions, Spring profile | Near-equivalent runtime and dependencies | Whether fixtures and timers match |
| **Data and conditions** | Seed, fixture snapshot/IDs, database schema, broker offsets, feature flags | Recreates many preconditions | Whether thread scheduling matches |
| **Event ordering** | Controlled barriers, fault timelines, virtual schedulers, request order | Reproduces specific interleavings | That all execution schedules are safe |

A test generating `UUID.randomUUID()` every run can reuse the same command and commit yet differ in data IDs. A concurrency test issuing two parallel requests may fail only on a rare interleaving; repeating the command does not force that schedule. State these **reproducibility limits** openly rather than skipping command capture.

### Reproducibility is not "copy command and see green"

When a local run passes, at least three explanations exist:

- The bug was fixed or code sits at a different commit.
- The local run missed cases or used a different profile/dependency, bypassing the failing path.
- The failure involves timing, races, load, or infrastructure not reproduced locally.

A solid reproduction report therefore demands **proof the test was actually discovered and executed**, not merely Gradle exit code 0.

## 3. Execution contract: minimum details to record

An integration run should capture the following fields (a **suggested schema**, not a mandatory format of any specific CI provider):

| Category | Fields to record | Why |
| --- | --- | --- |
| Source | Repository/revision, commit SHA, dirty state, submodule version | Prevent running mismatched code |
| Build | Gradle wrapper version, build task path, JDK vendor/version, toolchain | Prevent compile/runtime drift |
| Command | Working directory, executable, **argument array**, shell type | Avoid quoting/escaping bugs |
| Selection | Test class/method selectors, tags, shard index, shard manifest hash | Prove which tests had to run |
| Test runtime | JUnit parallel config, Gradle forks, seed, timeout, timezone, locale | Recreate scheduling and policies |
| Application | Spring profiles, feature flags, business `Clock` config | Recreate code paths |
| Infrastructure | Docker/Testcontainers availability, image refs, topology, readiness | Recreate external dependencies |
| Data | Fixture recipe/version, namespace, migration revision, resource ownership | Avoid stale data interference |
| Results | XML files, exit code, failed tests, timestamps, logs/artifacts | Provide comparison oracle |
| Security | **Secret variable names** and provisioning source—never values | Prevent credential leaks |

Never store only a flat `./gradlew ...` string, discarding working directory, shell, selectors, and environment. Every element needs explicit semantics, especially across PowerShell and Bash.

## 4. Sample execution record for a CI failure

Illustrative artifact:

```yaml
schemaVersion: 1
runId: ci-298-shard-3
source:
  commit: "abc123def456"
  branch: "feature/enrollment"
  workingTree: "clean"
build:
  wrapper: "./gradlew"
  task: ":backend:integrationTest"
  javaRuntime: "Temurin 21"
selection:
  shardIndex: 3
  shardCount: 4
  manifestArtifact: "shard-3-class-list.txt"
  manifestSha256: "<calculated manifest checksum>"
  failedTest: "com.example.it.EnrollmentWorkflowIT.shouldPublishOneEnrollmentEvent"
execution:
  arguments:
    - ":backend:integrationTest"
    - "--tests"
    - "com.example.it.EnrollmentWorkflowIT"
    - "-PitProfile=integration-ci"
    - "-PrunSeed=41852"
    - "-PjunitParallel=true"
    - "--stacktrace"
  gradleMaxWorkers: 2
  testMaxParallelForks: 1
  junitParallelEnabled: true
  timezone: "UTC"
  locale: "en-US"
dependencies:
  postgresImage: "<pinned-image-reference>"
  kafkaImage: "<pinned-image-reference>"
  redisImage: "<pinned-image-reference>"
  dockerAvailability: "available"
  springContextProfile: "integration-ci"
fixtures:
  namespace: "it-ci298-s3"
  migrationRevision: "<known revision>"
  seed: 41852
report:
  junitXmlArtifact: "junit-shard-3"
  containerLogArtifact: "containers-shard-3"
  exitCode: 1
secrets:
  suppliedBy: "CI secret store"
  recordedValues: false
```

**Values above are illustrative.** Never assume your real project defines `:backend:integrationTest`, `integration-ci`, or those exact images and properties. Wherever a value is unknown, record `unknown`/`unavailable` rather than fabricating it.

### Why store an argument array?

Shells differ in quoting, escaping, and expansion rules. Arguments containing spaces, wildcards, or special characters flattened into one string can be misparsed on replay. Reports can additionally display a **copyable command** per OS, while keeping the canonical source as executable + argument list.

## 5. Preserving the exact commit and source state

A test can fail on commit A and pass on commit B with the exact same command. When reproducing:

1. Check out the exact CI commit (plus matching submodules or generated sources).
2. Verify the working tree holds no edits affecting the build.
3. Invoke the repository's Gradle wrapper instead of a globally installed `gradle`.
4. If CI consumed build artifacts from an upstream step, verify artifact checksums match the commit.
5. For build-time generated code, record generator versions/inputs and re-run generation.

Example **read-only inspection** commands locally:

```bash
git rev-parse HEAD
git status --short
./gradlew --version
```

On Windows PowerShell:

```powershell
git rev-parse HEAD
git status --short
.\gradlew.bat --version
```

`git status --short` may reveal local modifications; never discard uncommitted work just to reproduce a bug. Grab the exact commit SHA from CI and **check it out in a separate worktree or clone** to preserve current work.

### Gradle wrapper is an anchor, not the whole environment

`./gradlew`/`gradlew.bat` pins the Gradle distribution per wrapper properties. It **does not guarantee** identical JDKs, plugin resolution, dependency graphs, Docker images, or environment variables. Improve reproducibility via Java toolchains, dependency locking/verification, immutable artifact repositories, and pinned container image digests per policy.

## 6. JDK, Gradle, dependency, and image versions

Differences that affect integration tests:

- Java 17 vs. Java 21: threading behavior, TLS/providers, timezone databases, module access, GC, and libraries.
- Gradle/plugin versions: test discovery, filtering, reporting, and dependency resolution.
- Spring Boot/Spring TestContext, JUnit Jupiter, Testcontainers, Kafka clients: API and lifecycle shifts.
- PostgreSQL 15 vs. 16: SQL features, planner/transaction behavior, extensions.
- Kafka/RabbitMQ versions: message timing, broker configs, startup readiness.
- Container tag `postgres:16-alpine` can be updated over time; tags are not immutable digests.

**Recommendation:** when strict reproduction matters, pin container images by digest or internal registry policy and log the exact digest CI pulled. Never invent fake digests. Similarly, use Gradle dependency locking and verification where appropriate, while avoiding blind version edits during triage.

### Gradle JVM vs. test worker JVM

A project can run Gradle on one JDK while compiling and running tests under another via Java toolchains. Record **both** when they differ. `./gradlew --version` reports only part of the picture; inspect Gradle toolchains, test task launchers, and JVM logs to verify which JDK ran the tests.

## 7. The exact command matters more than familiar task names

In Gradle projects, `test` and `integrationTest` **do not run the same tests by default**:

- `test` is typically the Java/JVM plugin's default test task.
- `integrationTest` is typically added via a custom source set or the JVM Test Suite plugin.
- Other projects name tasks `componentTest`, `contractTest`, or `:service:test`.
- Tags, JUnit conditions, Gradle filters, and build profiles can filter tests further.

If CI ran `:backend:integrationTest`, local replay must run **that exact task**. Never run `./gradlew test` and treat it as equivalent.

Command example **assuming the task exists** on Linux/macOS:

```bash
./gradlew :backend:integrationTest \
  --tests 'com.example.it.EnrollmentWorkflowIT' \
  -PitProfile=integration-ci \
  -PrunSeed=41852 \
  -PjunitParallel=true \
  --stacktrace \
  --info
```

On Windows PowerShell, a single-line command avoids line-continuation pitfalls:

```powershell
.\gradlew.bat :backend:integrationTest --tests "com.example.it.EnrollmentWorkflowIT" -PitProfile=integration-ci -PrunSeed=41852 -PjunitParallel=true --stacktrace --info
```

This is a command template, not a command executed on this repository. Substitute `backend`, class, profile, and seed with **values recorded from CI**. Add `--no-daemon` if CI used it or when investigating daemon state; note daemon differences in your report.

## 8. Selecting the exact class, method, tag, or shard

Gradle `--tests` filters test class/method patterns on a `Test` task:

```bash
# Single class (plus all test methods discovered inside it):
./gradlew :backend:integrationTest \
  --tests 'com.example.it.EnrollmentWorkflowIT'

# Single explicitly named method:
./gradlew :backend:integrationTest \
  --tests 'com.example.it.EnrollmentWorkflowIT.shouldPublishOneEnrollmentEvent'
```

Watch out for nested, parameterized, or dynamic tests with complex names/display names; Gradle filter behavior depends on Gradle and JUnit versions. When unsure whether a test ran, verify **actual executed counts and JUnit XML** rather than exit codes alone.

### Tags differ from --tests

JUnit Jupiter `@Tag("integration")` annotations are evaluated by JUnit Platform filtering—not automatically activated just by naming a Gradle task `integrationTest`. A task might configure:

```kotlin
import org.gradle.api.tasks.testing.Test

tasks.named<Test>("integrationTest") {
    useJUnitPlatform {
        includeTags("integration")
        // May also call excludeTags(...) per project policy.
    }
}
```

When CI applies tag filters, local commands must invoke a task/property wiring the exact filters. **Never assume** passing `-Ptags=integration` takes effect unless the build script reads that project property.

### Shard manifests

When a CI shard executes 40 classes, "rerunning the whole shard" differs from "rerunning the failed method":

- **Single-method reproduction:** fast, isolates logic/fixture bugs.
- **Single-class reproduction:** preserves `@BeforeAll`/`@AfterAll` and sibling methods.
- **Full-shard reproduction:** recreates cross-class interference, context caching, and resource pressure.
- **Full-suite reproduction:** exposes multi-shard/worker contention, possibly requiring multiple JVMs or runners.

When failures surface only inside a full shard, preserve the original manifest instead of shrinking immediately; narrow down deliberately afterward.

## 9. Understanding -P, -D, and environment variables in Gradle

This is a classic source of silent divergence.

| Mechanism | Example | Where does the value go? |
| --- | --- | --- |
| Gradle project property | `-PrunSeed=41852` | Readable by Gradle build logic via `providers.gradleProperty` |
| JVM system property for Gradle | `-Dexample=...` | Gradle's own JVM; **not forwarded automatically to forked test JVMs** |
| OS environment variable | `SPRING_PROFILES_ACTIVE=...` | Process environment; inherited by Gradle/test workers unless overridden |
| `Test.systemProperty` | `systemProperty("it.run.seed", "...")` | Test worker JVM |
| `Test.environment` | `environment("APP_MODE", "test")` | Test worker process environment |
| Spring profile | `spring.profiles.active=...` | Spring runtime only if actually passed to the test JVM |

If the CLI passes `-PrunSeed=41852` without the Gradle task mapping it into `systemProperty("it.run.seed", ...)`, `System.getProperty("it.run.seed")` inside the test sees nothing. Similarly, `-Dspring.profiles.active` on the Gradle daemon does not automatically reach the forked test worker.

### Gradle Kotlin DSL example forwarding properties to the test JVM

```kotlin
import org.gradle.api.tasks.testing.Test

tasks.named<Test>("integrationTest") {
    useJUnitPlatform()

    val profile = providers.gradleProperty("itProfile")
        .orElse("integration")
    val seed = providers.gradleProperty("runSeed")
    val parallel = providers.gradleProperty("junitParallel")
        .orElse("false")

    systemProperty("spring.profiles.active", profile.get())
    systemProperty(
        "junit.jupiter.execution.parallel.enabled",
        parallel.get()
    )

    if (seed.isPresent) {
        systemProperty("it.run.seed", seed.get())
    }

    systemProperty("user.timezone", "UTC")
}
```

This illustrates **how mapping works**. Both the `integrationTest` task and these properties must exist in the build; it will not work out of the box in an unconfigured repo. Note `junitParallel` toggles only `enabled`; reproducing exact modes, class strategies, and thread counts requires forwarding those JUnit parallel properties too. When security applies, never echo secrets from project/system properties.

## 10. Reproducing JUnit parallelism, Gradle forks, and worker counts

CI might enable:

```properties
junit.jupiter.execution.parallel.enabled=true
junit.jupiter.execution.parallel.mode.default=concurrent
junit.jupiter.execution.parallel.mode.classes.default=concurrent
junit.jupiter.execution.parallel.config.strategy=fixed
junit.jupiter.execution.parallel.config.fixed.parallelism=4
```

Alongside Gradle task settings:

```kotlin
import org.gradle.api.tasks.testing.Test

tasks.named<Test>("integrationTest") {
    maxParallelForks = 2
    forkEvery = 0
}
```

Here:

- `maxParallelForks=2` can launch two worker JVMs.
- Each JVM runs JUnit tests concurrently per its strategy and mode.
- Separate CI shards add yet another layer of concurrency.
- Gradle's `--max-workers=1` limits Gradle build workers, **not JUnit parallelism inside a JVM**.

When failures occur only under CI concurrency, running locally with `-PjunitParallel=false` removes the trigger. Record the entire concurrency topology in the execution record. You can lower parallelism intentionally **to diagnose**, provided reports note that the run wasn't equivalent to CI.

## 11. Spring profiles, feature flags, and config precedence

Applications read configurations from:

- `application.yml` and `application-integration.yml`.
- Environment variable `SPRING_PROFILES_ACTIVE`.
- JVM system property `spring.profiles.active`.
- `@TestPropertySource`, `@DynamicPropertySource`, and overrides.
- Feature flags or server endpoint settings injected by test infrastructure.

Recording `profile=integration` is insufficient if CI injects 10 extra variables altering retries, topics, schemas, or timeouts.

**Capture effective configuration** for properties influencing tests:

| Category | Examples | Must match on replay? |
| --- | --- | --- |
| Spring profiles | `integration-ci` | Usually yes |
| Timeouts/retries | `catalog.timeout=500ms`, max attempts | Yes when testing resilience |
| DB migrations/schema | Flyway enabled, schema name | Yes |
| Topics/consumer groups | Kafka event topics, listener groups | Yes, with isolated local namespaces |
| Redis cache config | Key prefix, TTL, cache manager | Yes |
| Feature flags | Enrollment policy enabled | Yes |
| Security policy | JWT validator, test auth mode | Yes, without copying secrets |
| HTTP stub mappings | WireMock scenarios/delays | Yes |
| Locale/timezone | UTC, tenant zone | Yes when time-dependent |

Avoid copying the entire CI environment, which mixes unrelated and sensitive variables. Export an **intentional allowlist**, recording secret variable names and providers without their values.

## 12. Cross-platform: Bash vs. Windows PowerShell

Linux/macOS uses `./gradlew`; Windows PowerShell uses `.\gradlew.bat`. Beyond the executable name, watch for:

- **Environment variables:** Bash `export NAME=value`; PowerShell `$env:NAME = "value"`.
- **Line continuation:** Bash uses trailing `\`; PowerShell uses backticks, though single-line commands are safer.
- **Quoting rules:** Bash single quotes block expansion; PowerShell single/double quotes expand differently.
- **Path separators:** `/` vs. `\`, especially when passing root paths to the app.
- **Docker networking:** Linux CI and Docker Desktop/WSL2 differ in hostnames and mapped ports.
- **File locking:** Windows refuses to delete files still held open by a process.
- **Line endings/encoding:** Windows PowerShell 5.1, PowerShell 7, and Bash differ in default encodings.

Controlled environment setup in Bash:

```bash
export SPRING_PROFILES_ACTIVE=integration-ci
export APP_TEST_RUN_ID=local-repro-001

./gradlew :backend:integrationTest \
  --tests 'com.example.it.EnrollmentWorkflowIT' \
  -PrunSeed=41852
```

In PowerShell:

```powershell
$env:SPRING_PROFILES_ACTIVE = "integration-ci"
$env:APP_TEST_RUN_ID = "local-repro-001"

.\gradlew.bat :backend:integrationTest --tests "com.example.it.EnrollmentWorkflowIT" -PrunSeed=41852
```

**Both are templates only.** In PowerShell, `$env:...` persists in the current session and child processes; restore prior values afterward so later commands aren't polluted. Use a clean terminal session/worktree for reproduction. For timezones, set `user.timezone` on the **test JVM** and inject `java.time.Clock` explicitly rather than expecting `TZ=UTC` to behave identically across OSes/JVMs.

## 13. Docker/Testcontainers: never copy CI network addresses locally

Testcontainers assigns dynamic mapped ports. In CI:

```text
Kafka bootstrap in container network: kafka:9092
PostgreSQL service alias: postgres
Testcontainers mapped host port: 32789
```

On Docker Desktop, endpoints differ completely. Copying `jdbc:postgresql://postgres:5432/test` from CI into a local machine fails even when local containers are healthy.

Keep the **dependency provisioning mechanism** identical instead:

1. Ensure the local Docker engine is running.
2. Let Testcontainers pull the exact image versions used in CI.
3. Let the app read host/port via container APIs or `@DynamicPropertySource`/`@ServiceConnection`.
4. Wait for readiness, migrations, and listener assignment.
5. Never hardcode mapped ports, CI runner hostnames, or ephemeral IPs.
6. Log **resource identity and image version**, never credentials.

### @DynamicPropertySource example

```java
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.testcontainers.containers.PostgreSQLContainer;

class DatabaseIntegrationSetup {

    static final PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine");

    static {
        postgres.start();
    }

    @DynamicPropertySource
    static void database(DynamicPropertyRegistry registry) {
        registry.add("spring.datasource.url", postgres::getJdbcUrl);
        registry.add("spring.datasource.username", postgres::getUsername);
        registry.add("spring.datasource.password", postgres::getPassword);
    }
}
```

This skeleton explains endpoint wiring. Inside a real `@SpringBootTest` class, coordinate **container lifecycles and the Spring context cache**: static per-class containers stopped while cached contexts hold the `DataSource` break later classes. Align config with your JUnit extension/Testcontainers version and lifecycle owner.

### Reuse and stale state

Reusing containers across runs leaves behind rows, Kafka topics, Redis keys, and migration history. If CI runs ephemeral containers while local enables reuse, runs are non-equivalent. Document reuse policies; to reproduce clean state, use fresh namespaces or disposable environments without wiping unrelated local data.

## 14. Reproducing fixtures and transactions, not just dependency versions

An HTTP integration test can fail purely due to data:

- Course is `CLOSED` in CI vs. `OPEN` locally.
- Test A and Test B share `studentId=student-1`, triggering duplicate keys under parallelism.
- Fixtures were seeded inside a `@Transactional` test method and left uncommitted; HTTP server threads cannot read them.
- Kafka consumers still hold old offsets/groups or topics contain leftover records.
- Redis holds stale keys or TTLs expired before assertions ran.
- Background workers/outbox retries from an earlier test are still running.

**Execution records should log fixture recipes/versions and namespace strategies**, never dumping production DBs by default. When snapshots are required, use synthetic data, redact any real user info, and protect artifacts.

### Transaction boundaries are part of reproduction

`@Transactional` on a JUnit test thread rolls back at test end and **cannot roll back** committed side effects made by HTTP server threads or Kafka consumers. Local replays must preserve:

1. Fixtures seeded inside **committed** transactions prior to requests.
2. Real APIs or events triggered with unique operation IDs.
3. Async completion/barrier waits per contract.
4. DB queries executed on independent connections/transactions.
5. Owner-scoped cleanup after workers stop.

If local runs H2 while CI runs PostgreSQL Testcontainers, locking, SQL semantics, migrations, and transaction isolation diverge sharply. Debug database integration against **the same database engine** as CI whenever possible.

## 15. Reproducing shard failures: save the manifest, not just the failed class

When a test fails only inside shard 3, sibling classes may be interfering. Execution records must preserve:

```text
runId=ci-298
shardIndex=3
shardCount=4
planVersion=planner-5
classes:
  com.example.it.EnrollmentWorkflowIT
  com.example.it.KafkaConsumerIT
  com.example.it.CacheProjectionIT
  com.example.it.BrokerRecoveryIT
executionOrder:
  unspecified/concurrent
```

**Never record `executionOrder` as fixed when JUnit/Gradle executes in parallel.** Listing classes in a manifest does not force the scheduler into that order.

Three rerun levels:

| Level | What is kept? | When to use |
| --- | --- | --- |
| Failed method | Single class + method selector | Isolate pure logic |
| Failed class | Whole class + lifecycle hooks | Check cross-method fixture leaks |
| Full shard | Full manifest, task, parallel settings, resources | Detect cross-class interference and pressure |

If the full shard fails while the failed class passes alone, that is strong evidence of shared state or resource pressure—**never conclude** the product is bug-free. Narrow down via binary search (*test bisect*), preserving seeds and scheduler configs in reports.

## 16. Preserving seeds properly and understanding random-replay limits

Tests generating random data need an explicitly passed seed:

```java
import java.util.Random;

String rawSeed = System.getProperty("it.run.seed");
long seed = rawSeed == null
        ? 41852L
        : Long.parseLong(rawSeed);

Random random = new Random(seed);
int enrollmentCount = random.nextInt(1, 20);
```

This shows deterministic test-data generation, not production code defaults. Given identical algorithms, seeds, call sequences, and fixtures, outputs repeat. However, when parallel tests share one JVM-wide `Random`, call orders drift, making a shared seed insufficient. Use a **per-test-owner random generator** whose seed is deterministically derived from the run seed plus a stable test ID.

### Randomized test frameworks

- Property-based testing tools manage their own replay seeds; record the exact framework-reported seed and replay flags.
- JUnit test ordering can be randomized via framework/test orderers; record the order seed when supported.
- Testcontainers mapped ports, random UUIDs, and broker scheduling are **not** controlled by this Java `Random`.
- Never use a fixed seed to generate colliding business IDs across two CI shards; include per-job/per-test namespaces wherever uniqueness is required.

Recording seeds is essential, yet **never guarantees concurrency timing was reproduced**.

## 17. Clocks, timezones, retries, and network time are two separate layers

At least two "clocks" operate:

- **Application business time:** an injected Spring `Clock` calculating `expiresAt`, token TTLs, and course deadlines.
- **Real dependency time:** PostgreSQL `now()`, Kafka retention, Redis TTLs, RabbitMQ TTLs, HTTP socket timeouts, Testcontainers health checks, Docker startup, and JUnit worker scheduling.

Advancing a `MutableClock` in test code does not speed up brokers or sockets. Reactor's `VirtualTimeScheduler` advances stream timers while still waiting on real I/O.

When replaying CI test deadlines:

1. Record Spring `Clock` configs, timezones, locales, and fixed-time fixtures.
2. Record timeouts, retries, and backoffs across HTTP clients, DBs, brokers, and the test harness.
3. Avoid casually changing timeouts locally while reproducing failures.
4. If a test relies on `Thread.sleep` near thresholds, suspect flakiness in the test rather than command differences.
5. For async events, await explicit state/offset/marker boundaries instead of fixed millisecond sleeps.

### Time in PostgreSQL

PostgreSQL's `now()`/`CURRENT_TIMESTAMP` freezes at transaction start, whereas `clock_timestamp()` returns wall time at statement execution. If a CI test holds a long transaction expecting `now()` to advance, reproduction gets confusing. Log transaction scopes and real SQL, not just the application's fake `Clock`.

## 18. Never embed secrets in a copyable "replay command"

A real security pitfall: commands and environment logs land in CI artifacts, chat threads, terminal histories, and issue trackers. Data that must **never be recorded verbatim**:

- Real database usernames/passwords, API tokens, OAuth tokens, JWTs.
- Private certificates/keys, signed S3 URLs.
- Real customer emails, phone numbers, account IDs, or private fixture dumps.
- CI provider secrets, cloud access keys, Docker registry passwords.
- Unfiltered environment variable dumps.

Record **secret variable names**, never values:

```yaml
requiredSecretNames:
  - TEST_DB_PASSWORD
  - TEST_PROVIDER_API_KEY
secretValuesRecorded: false
secretSource: "local secret manager or CI vault"
```

Locally, inject via a secret manager or local env injection. If tests must reach real external dependencies, use sandbox accounts and synthetic data—preferring Testcontainers and WireMock wherever boundaries can be isolated.

Similarly, avoid enabling `--debug` or dumping all env vars to investigate without weighing secret exposure. Build scans may upload metadata/logs to external services; use them strictly per organizational privacy policies.

## 19. Writing a replay recipe with explicit preconditions

Alongside the machine-readable execution record, CI reports should offer a concise guide:

```text
Failure: EnrollmentWorkflowIT.shouldPublishOneEnrollmentEvent
Commit: abc123def456
CI job: integration-shard-3
Runner: Linux x86_64, JDK 21, Docker available
Gradle task: :backend:integrationTest

1. Check out the exact commit in a clean worktree.
2. Start Docker and verify Testcontainers works.
3. Use the repository's Gradle wrapper.
4. Apply profile integration-ci, seed 41852,
   JUnit parallel config, and Gradle forks matching CI.
5. Run the failed class via the saved command.
6. If the class passes, run the entire shard 3 manifest.
7. Compare JUnit XML, container logs, broker offsets,
   fixture IDs, and dependency metrics.
8. Document any factors that could not be recreated locally.
```

**Not every parameter copies literally.** CI may run Linux while laptops run Windows; dynamic Testcontainers hosts/ports will differ, yet **dependency types, image versions, wiring mechanisms, and preconditions** must align. Never require developers to alter system clocks or wipe global Docker state on laptops just to "match CI."

| Component | How to check | If different from CI |
| --- | --- | --- |
| Commit | `git rev-parse HEAD` | Never draw conclusions from a different build |
| Gradle | `./gradlew --version` | Always use the wrapper |
| JDK | `java -version` and test toolchain | Compare compiler vs. test runtime |
| Docker | `docker info` or daemon check | Testcontainers may fail to launch |
| Spring | Effective profiles/flags | Execution may take different code paths |
| DB/broker | Image refs and readiness | Never hardcode CI hostnames |
| Test selection | JUnit executed count/XML | 0 tests proves nothing |
| Fixtures | Namespace, migrations, committed data | Prevent leftover state |
| Parallelism | JUnit strategy, forks, jobs | Races may vanish |
| Clock/retries | UTC, TTLs, retry policy | Time boundaries shift |

## 20. Replaying on Windows PowerShell

The example below assumes the repository defines `:backend:integrationTest`. Quote paths containing spaces and substitute the **actual working directory from the execution record**.

```powershell
Set-Location "D:\Learning Platform\learning-platform-data"

git rev-parse HEAD
git status --short
.\gradlew.bat --version
docker info

$oldProfile = $env:SPRING_PROFILES_ACTIVE
$oldRunId = $env:APP_TEST_RUN_ID

try {
    $env:SPRING_PROFILES_ACTIVE = "integration-ci"
    $env:APP_TEST_RUN_ID = "local-replay-001"

    .\gradlew.bat :backend:integrationTest --tests "com.example.it.EnrollmentWorkflowIT" -PitProfile=integration-ci -PrunSeed=41852 -PjunitParallel=true --stacktrace --info
}
finally {
    if ($null -eq $oldProfile) {
        Remove-Item Env:\SPRING_PROFILES_ACTIVE -ErrorAction SilentlyContinue
    } else {
        $env:SPRING_PROFILES_ACTIVE = $oldProfile
    }
    if ($null -eq $oldRunId) {
        Remove-Item Env:\APP_TEST_RUN_ID -ErrorAction SilentlyContinue
    } else {
        $env:APP_TEST_RUN_ID = $oldRunId
    }
}
```

This is an illustrative recipe, **not a command executed against this repository**. Never assume root paths, tasks, or classes exist; pull them from CI artifacts. Restoring environment variables afterward prevents polluting subsequent commands in the same shell.

`-PitProfile` and `-PrunSeed` reach the test JVM only when build scripts map them via `Test.systemProperty`/`Test.environment` or an explicit project convention. Verify effective configs rather than assuming CLI flags suffice.

### Replaying on Linux/macOS Bash

```bash
git rev-parse HEAD
git status --short
./gradlew --version
docker info

SPRING_PROFILES_ACTIVE=integration-ci \
APP_TEST_RUN_ID=local-replay-001 \
./gradlew :backend:integrationTest \
  --tests 'com.example.it.EnrollmentWorkflowIT' \
  -PitProfile=integration-ci \
  -PrunSeed=41852 \
  -PjunitParallel=true \
  --stacktrace --info
```

In Bash, prefixing environment variables typically scopes them to that single invocation. When setting both `SPRING_PROFILES_ACTIVE` and project profile properties, confirm they do not conflict. Set Java timezones on the **test JVM** via `Clock`/`ZoneId` or `user.timezone`; never expect `TZ=UTC` to share identical semantics across OSes and JVMs.

### Diagnostic flags vs. baseline runs

- `--info` and `--stacktrace` aid failure visibility.
- `--rerun-tasks` forces Gradle to re-execute tasks when suspecting stale cached/up-to-date results, yet **alters run conditions**.
- `--no-build-cache` disables the build cache without disabling all up-to-date checks.
- `--no-daemon` changes the Gradle daemon lifecycle; note if differing from CI.
- `--max-workers=1` caps Gradle worker threads, **without** disabling JUnit method parallelism by default.
- `--debug` risks exposing sensitive data and shifting timings; never enable routinely.

Change one variable at a time when diagnosing to preserve attribution.

## 21. Capturing the invocation from CI before tests start

A recipe reconstructed **after** failure easily goes wrong if flags shifted. Have CI emit an execution artifact immediately prior to the test phase:

```text
Run ID: ci-298
Workdir: repository root
Task: :backend:integrationTest
Test selectors: immutable shard-3 manifest
Java test runtime: JDK 21
Profile: integration-ci
Seed: 41852
JUnit: concurrent / fixed=4
Gradle forks: 1
Container image refs: recorded
Secret values: never recorded
```

Illustrative GitHub Actions snippet (the repo must define matching tasks, provider permissions, and report paths):

```yaml
- name: Integration shard
  env:
    RUN_SEED: "41852"
    TEST_CLASS: "com.example.it.EnrollmentWorkflowIT"
    SPRING_PROFILES_ACTIVE: "integration-ci"
  run: |
    echo "task=:backend:integrationTest"
    echo "selector=$TEST_CLASS"
    echo "seed=$RUN_SEED"
    echo "profile=$SPRING_PROFILES_ACTIVE"

    ./gradlew :backend:integrationTest \
      --tests "$TEST_CLASS" \
      -PitProfile=integration-ci \
      "-PrunSeed=$RUN_SEED" \
      -PjunitParallel=true \
      --stacktrace

- name: Upload integration test results
  if: always()
  uses: actions/upload-artifact@v4
  with:
    name: integration-results
    path: backend/build/test-results/integrationTest/*.xml
```

At scale, avoid hardcoding selectors; let a CI planner generate the shard class manifest at the exact commit so every job pulls the **same immutable artifact**. Stamp reports with manifest checksums/versions so later reruns never inadvertently pull modified lists.

Passing passwords or tokens on command lines exposes them in logs and process listings. **Never print or store secret values** inside execution artifacts, even when CI masking is enabled.

## 22. Artifacts needed for evidence-backed reproduction

- JUnit XML with failed testcase IDs, stack traces, and durations.
- Invocation record: executable, args, workdir, shell, exit code.
- Commit SHA, Gradle wrapper, test JVM toolchain, profiles, and flags.
- Shard manifest, planned/discovered/executed tests, and counts.
- Container image refs and scoped startup/readiness/stop logs.
- Spring TestContext profile, context reuse stats, and redacted property values.
- Database migration/schema revision and fixture namespace.
- Kafka topic/group/partition/offset/`eventId` or RabbitMQ queue/binding details where relevant.
- `requestId`, `traceId`, `operationId`, and timestamps tying boundaries together.
- CI runner CPU/RAM, Docker metrics, DB connection pool stats, and broker lag if available.

JUnit XML alone omits Spring configs, container versions, and seeds; execution records and logs **complement** XML rather than replacing it.

**Never upload** database dumps containing learner data, tokens, signed storage URLs, or Kafka payloads with sensitive data. Use synthetic fixtures and organizational masking policies.

### Report completeness

The CI aggregator must verify which shards were planned, started, finished, failed, timed out, or cancelled. Summing only XML files that happen to exist ignores cancelled shards and produces false greens. Reproducible test runs preserve both **required test counts** and failed/missing artifact records.

## 23. CI vs. local difference matrix

When local passes, build a comparison matrix instead of writing off CI as flaky:

| Property | CI failure | Local replay | Consequence |
| --- | --- | --- | --- |
| Commit | `abc123` | `abc123` | Same code |
| Task | `:backend:integrationTest` | `:backend:test` | **Different test suite** |
| Test JDK | 21 | 17 | Different runtime |
| Spring profile | `integration-ci` | `test` | Different beans/timeouts |
| Database | PostgreSQL 16 container | H2 | Different SQL/locking |
| Kafka | Testcontainers broker | Mock producer | Real broker unverified |
| Parallel mode | Fixed 4 | Disabled | Race may vanish |
| Seed | 41852 | Random | Different inputs |
| Fixture | Committed, unique namespace | Shared demo IDs | Different preconditions |
| Kafka group | Unique group | Old group | Offset visibility differs |
| Gradle forks | 2 | 1 | Different concurrency |
| Docker resources | 4 vCPU, 8 GiB | 12 vCPU, 32 GiB | Different contention |

This is an **illustrative table**, not verified project config. Resolve discrepancies altering code paths or invariants (task, profile, database, broker, seed) before investigating speed or load gaps.

## 24. Positive controls: proving reproduction hits real dependencies

A local replay can "pass" merely because the test bypassed real dependencies. Establish **positive controls** at each boundary:

- **PostgreSQL:** fixtures commit before HTTP server threads read; an independent transaction sees the expected rows/schema.
- **Kafka:** the producer actually emits a marker/event, and an assigned observer sees the exact `eventId`.
- **RabbitMQ:** exchanges, queues, and bindings are valid, and test-managed consumers receive messages.
- **Redis:** the real service/cache adapter reads/writes the expected key namespace, not just the test calling `RedisTemplate`.
- **WireMock:** the application gateway hits the exact `WireMockServer`, leaving an entry in its request journal.
- **Filesystem/object store:** workers write to the test's storage root/object prefix rather than finding stale files from an earlier run.

If an observer misses the positive control, a negative assertion ("no event arrived") proves nothing. Tests must fail setup or mark insufficient evidence rather than passing.

### Awaiting asynchronous boundaries

```mermaid
sequenceDiagram
    participant J as JUnit
    participant API as Enrollment API
    participant DB as PostgreSQL + outbox
    participant K as Kafka
    participant C as Consumer

    J->>API: POST enroll (operationId)
    API->>DB: Commit enrollment + outbox
    API-->>J: HTTP 201
    DB->>K: Publisher sends EnrollmentCreated
    K->>C: Consumer receives record
    C->>DB: Commit projection
    J->>DB: Await terminal state / observable barrier
    DB-->>J: Projection committed
    J->>DB: Assert final business invariant
```

HTTP 201 can arrive before publishing and consumer commits finish. Waiting only for the HTTP response is insufficient, while `Thread.sleep(500)` depends on runner speed. Use Awaitility with realistic deadlines, terminal job states, or contract-defined producer/consumer watermarks.

## 25. Reproducing race conditions requires controlling interleavings

Saving commands and seeds does not force the OS scheduler to interleave two threads identically to CI. Example:

```text
CI failure:
  request A: SELECT enrollment -> absent
  request B: SELECT enrollment -> absent
  request A: INSERT + COMMIT
  request B: INSERT -> duplicate/conflict

Local pass:
  request A: SELECT, INSERT, COMMIT
  request B: SELECT -> already exists, returns idempotent response
```

Same fixtures and seed, different interleavings. To reproduce reliably:

1. Use `CountDownLatch` or `CyclicBarrier` to fire concurrent requests together.
2. For check-then-insert bugs, introduce a test-profile synchronization seam **at the read/write boundary** where safe.
3. Control transaction isolation, lock ordering, and SQL boundaries when probing lost updates or deadlocks.
4. For network races, insert Toxiproxy/a test proxy to inject targeted latency or faults.
5. Capture thread names, timestamps, request/operation IDs, SQLSTATE, constraint names, and outbox event IDs.
6. Run stress loops with **fresh fixtures per iteration**, logging failing seeds/schedules/evidence.
7. Await futures with finite timeouts and release barriers inside `finally` to prevent self-inflicted deadlocks.

Start latches increase overlap probability without **proving** two DB transactions hit the exact same statement simultaneously. One green local run never invalidates a race proved in CI.

## 26. Classify bugs across four layers before fixing

| Layer | Question | Evidence |
| --- | --- | --- |
| **Source/task** | Exact commit, task, methods/tags/shard? | Git SHA, Gradle command, JUnit executed count |
| **Environment/config** | Matching JDK, Spring profile, container versions, properties? | Toolchains, effective configs, image refs |
| **Data/dependency** | Committed fixtures, DB/schema, broker offsets/groups, Redis keys? | SQL, `eventId`, topic/group, cache journal |
| **Timing/resources** | Differing retries, thread overlap, CPU/DB pool/broker load? | Timelines, Awaitility, pool metrics, barriers |

If a test fails because a `@Transactional` test thread never committed fixtures for the HTTP server thread, fix test setup/transaction boundaries—not business services. If the producer emitted two logical events or the DB recorded two rows for one unique business key under a verified interleaving, that points to a product defect.

**Never alter production code just to satisfy a local run using a different task or database** than CI.

### When full local reproduction is impossible

A laptop may lack Docker privileges, CPU cores, or external sandboxes. Report honestly:

```text
REPRO_STATUS=PARTIAL
MATCHED=commit, Gradle task, test class, JDK, seed
NOT_MATCHED=Kafka broker topology, CI worker concurrency
LOCAL_OUTCOME=PASS (class-only)
CI_OUTCOME=FAIL (full shard)
CONCLUSION=Not sufficient to dismiss original failure
NEXT_DIAGNOSTIC=Run full shard on comparable runner;
                compare consumer assignment and DB pool
```

This is a sound engineering conclusion. "Unable to reproduce locally" never means "no bug exists."

## 27. Common anti-patterns

| Anti-pattern | Why it breaks reproducibility | Replacement |
| --- | --- | --- |
| Logging "run tests" without command | Hides task, filters, and flags | Record executable + arguments + workdir |
| Calling global `gradle` | Differs from wrapper version | `./gradlew`/`gradlew.bat` |
| Swapping `integrationTest` for `test` | Runs a different suite | Keep the exact task path |
| Passing `-Pseed` unmapped | Gradle properties do not auto-forward to test JVMs | `Test.systemProperty`/`Test.environment` |
| Recording only `parallel=true` | Drops JUnit modes/threads, Gradle forks, CI jobs | Full execution topology |
| Recording only the failed method | Loses shard cross-talk | Save full shard manifest |
| Ignoring executed test counts | 0 tests looks like success | Validate discovery, XML, and executed counts |
| Copying CI JDBC/Kafka hosts | Docker network/mapped ports differ locally | Testcontainers dynamic properties |
| Running H2 locally vs. PostgreSQL in CI | Diverges in SQL, transactions, and locking | Same DB engine and major version |
| Reusing stale Kafka/Redis state | Leftover offsets, caches, retries | Owner-scoped namespaces and cleanup |
| Changing seeds without logging | Alters test inputs | Save seed and test owner ID |
| Printing entire environment | Leaks secrets | Non-secret allowlist + secret names |
| Changing OS-wide timezone | Pollutes unrelated processes | `Clock`, `ZoneId`, and test JVM flags |
| Raising timeouts to turn green | Masks resource/race bugs | Completion evidence, metrics, real deadlines |
| Enabling `--debug` unconditionally | Risks data leaks and shifts timing | Targeted redacted logs |
| Skipping upload on failures | Loses crucial evidence | `always` artifact uploads |
| Assuming local pass means CI is wrong | Local likely ran different scope/env | Difference matrix + positive controls |

## 28. Hands-on exercise: reproducing an EnrollmentCreated CI failure locally

### Context

CI ran `EnrollmentWorkflowIT` in shard 3/4. The HTTP API returned 201 and PostgreSQL committed enrollment and outbox rows, yet Awaitility timed out after 10 seconds because the consumer never updated the projection. CI used JDK 21, Testcontainers Kafka/PostgreSQL, seed 41852, Spring profile `integration-ci`, and JUnit parallelism `fixed=4`.

A developer ran `.\gradlew.bat test` on Windows and saw PASS. Your task is to design a **replay recipe and evidence report**.

### Steps

1. Record CI's commit SHA, branch, and working-tree state.
2. Save the task path, test selectors, tags, shard index/count, and class manifest.
3. Align Gradle wrapper, test JVM toolchain, and Spring dependency versions.
4. Capture JUnit parallel mode/strategy, fixed thread count, and Gradle forks.
5. Capture seed, timezone, effective Spring profile, and retry/timeout configs.
6. Capture Testcontainers images, Docker availability, PostgreSQL schema, and Kafka topic/group.
7. Build an execution record with an argument array and environment allowlist, **with zero secrets**.
8. Locally, run the failing class via `integrationTest`; check JUnit XML to confirm tests actually executed.
9. Confirm the Kafka observer was assigned and received a positive control marker.
10. Confirm DB fixtures commit before HTTP requests and query after worker transactions.
11. If the class passes alone, replay the full shard manifest under CI-equivalent concurrency.
12. Compare consumer assignments, Kafka lag, Hikari pools, and Docker CPU/RAM if failure appears only under load.
13. Keep the same seed and operation IDs while generating fresh fixtures per stress iteration.
14. Add synchronization barriers if needed to trigger the failing interleaving.
15. Summarize **achieved reproduction level**, remaining deltas, and concrete evidence.

### Given–When–Then

| Given | When | Then |
| --- | --- | --- |
| CI failure records exact command | Running class locally | Class is genuinely discovered and executed |
| Local ran only `test` | Comparing with CI `integrationTest` | Scope mismatch exposed |
| `-PrunSeed` unmapped to test JVM | Test reads seed | Fallback default usage detected |
| Local JDK differs from CI | Comparing toolchains | Mismatch logged |
| Dynamic Docker port differs | Testcontainers boots | App resolves endpoint dynamically |
| Kafka observer unready | Triggering operation | Fails setup rather than false green |
| Class passes yet shard fails | Running full manifest | Investigates inter-test interference |
| Same seed yet rare race | Testing with barriers/stress | Captures timeline and SQL evidence |
| Image tag drifted | Checking digests | Dependency drift flagged |
| XML lacks expected test | Validating execution | Incomplete run rejected |
| Secrets reside in vault | Generating replay recipe | Secret values omitted |
| Shard cancelled | Aggregating reports | CI refuses false pass |

### Self-assessment questions

1. Why does `./gradlew test` fail to prove `integrationTest` ran?
2. Beyond a command string, what must you record to replay reliably in PowerShell?
3. Does `-PrunSeed=123` automatically populate `System.getProperty("it.run.seed")` in the test worker?
4. Does `--max-workers=1` disable JUnit method parallelism?
5. How can a Spring profile alter Kafka, DB, or HTTP client behavior?
6. Must local Docker mapped ports match CI's port numbers? What *must* match?
7. Why is a container tag not an immutable binary artifact?
8. When must you keep the full shard manifest instead of just the failing method?
9. Does a random seed fully control thread scheduling?
10. Why do negative Kafka tests require positive observer controls?
11. How do you distinguish uncommitted fixtures from unready consumers?
12. If executed tests = 0, what does exit code 0 prove?
13. Which items must never appear inside replay artifacts?
14. When adding `--rerun-tasks`, what must the report disclose?
15. Why must JUnit XML upload even when tests fail?
16. Does passing locally with a different JDK and profile refute a CI failure?
17. When are concurrency barriers needed instead of blind repeated runs?
18. What evidence distinguishes product duplicate bugs from fixture collisions?
19. How should shard manifests bind to commits and plan versions?
20. If a laptop lacks Docker, how should you report the reproduction level?

## 29. Checklist for making a CI run reproducible

- [ ] Executable, arguments, working directory, shell type, and exit code are recorded.
- [ ] Commit SHA, dirty state, and source/build artifacts are recorded.
- [ ] Gradle wrapper, exact task path, and class/method/tag filters are used.
- [ ] Shard index/count, immutable manifest, plan version, and checksum are saved.
- [ ] Planned, discovered, and executed tests are reconciled; 0 or unexpectedly missing tests fail.
- [ ] Gradle `-P`/`-D`/environment variable forwarding to the test JVM is verified.
- [ ] JUnit parallel mode/strategy/threads, Gradle forks, and CI concurrency are logged.
- [ ] Test JDK/toolchain, Gradle, plugin, and dependency versions are known.
- [ ] Effective Spring active profiles, feature flags, timeouts, and retries are captured.
- [ ] Testcontainers image refs/digests, startup/readiness, and reuse policies are recorded.
- [ ] CI hostnames and mapped ports are never hardcoded during local replay.
- [ ] PostgreSQL, Kafka, and Redis isolate schemas, topics, groups, and cache prefixes by namespace.
- [ ] Committed fixtures, transaction boundaries, and cleanup ownership are explicit.
- [ ] Random seeds, `Clock`, timezone/locale, and scheduling limits are captured by scope.
- [ ] Producer/consumer completion and positive controls have concrete evidence.
- [ ] Valid replay commands exist for both Bash and PowerShell with proper quoting/env handling.
- [ ] Secrets never appear in commands, logs, manifests, JUnit XML, or artifacts.
- [ ] JUnit XML, container logs, and failure traces are collected even on shard fail/cancel.
- [ ] Local vs. CI differences are documented honestly; `PARTIAL` is never claimed as `FULL`.
- [ ] Failed methods, classes, full shards, and full suites can be run in escalating scope.
- [ ] Conclusions separate product bugs, harness issues, resource contention, and timing races.

## 30. Summary

**Keeping run configurations reproducible locally means preserving an execution contract, not just saving a Gradle command.** That contract binds the exact commit, Gradle task/filters, JUnit parallel configuration, Java toolchain, Spring profile, Docker/Testcontainers setup, fixtures, random seeds, transaction boundaries, and diagnostic artifacts. Missing even one critical parameter can make a green local run mean nothing more than executing the wrong tests or environment.

For integration tests spanning APIs, services, PostgreSQL, messaging, and external dependencies, emit machine-readable execution records, provide PowerShell and Bash replay recipes, verify actual test execution, preserve shard manifests, and include positive controls. Combining JUnit XML, container logs, resource metrics, and post-commit evidence turns a mysterious "CI-only failure" into a testable hypothesis with a structured verification workflow—stabilizing the suite without ever masking real races or integration defects.
