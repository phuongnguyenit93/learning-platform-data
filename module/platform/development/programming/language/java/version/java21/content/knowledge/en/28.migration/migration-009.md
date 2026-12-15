# Separating Runtime Upgrades from Adopting Pattern Matching or Virtual Threads

Upgrading an application to Java 21 involves multiple types of changes with different risk levels. Changing the JDK that runs the application affects runtime behavior, libraries, builds, security, and deployment environments. Refactoring code to pattern matching or virtual threads changes how the program is written and executed. If everything is done at once, determining the root cause becomes difficult when tests fail or performance shifts.

A controllable roadmap is to upgrade the runtime first while keeping behavior and code structure as unchanged as possible, and only afterward adopt individual Java 21 features as needed. Each phase should have its own baseline, acceptance criteria, and rollback capability. This approach also remains valid when later upgrading from Java 21 to newer JDKs.

## Learning Objectives

After this lesson, you can:

- Distinguish runtime/toolchain upgrades from source code modernization toward new Java features.
- Establish a baseline before changing the JDK and define compatibility scope.
- Configure builds explicitly using toolchains and `--release`.
- Audit dependencies, agents, native libraries, reflection, and runtime behavior.
- Deploy Java 21 before changing pattern matching or concurrency models.
- Refactor selected code paths to pattern matching for `switch`, record patterns, or virtual threads in a controlled manner.
- Re-measure throughput, percentile latency, error rates, and resource usage after each phase.
- Design rollouts, canaries, and rollbacks without mixing multiple sources of change.

## 1. Two Independent Axes of Change

### 1.1. Runtime Upgrade

Upgrading the runtime means the application is built and run on a newer JDK. For Java 21, typical work includes:

- Selecting a suitable Java 21 vendor and update build.
- Updating CI images, build tools, compiler toolchains, and runtime/container images.
- Verifying compatibility of libraries, frameworks, drivers, agents, and native libraries.
- Checking default changes in charsets, TLS, security providers, GC, JIT, and reflection.
- Re-running functional, integration, security, and performance tests on the new runtime.

The goal of this phase is to preserve business behavior while changing the execution environment.

### 1.2. Source Code Modernization

Once the runtime is stable, appropriate source code changes can be selected:

- Pattern matching for `switch` to express type-based dispatch clearly.
- Record patterns to destructure record components within type checks.
- Virtual threads to organize many blocking tasks with lower thread overhead on suitable workloads.
- Sequenced Collections or other Java 21 APIs where code has corresponding needs.

These changes are not mandatory merely because the runtime was upgraded. Each requires technical justification, dedicated tests, and measurements demonstrating benefit.

```mermaid
flowchart TD
    A[Baseline on current JDK] --> B[Upgrade build and runtime to JDK 21]
    B --> C[Compatibility and performance testing]
    C --> D{Runtime stable?}
    D -- No --> E[Investigate and fix compatibility]
    E --> C
    D -- Yes --> F[Select one source code feature]
    F --> G[Scoped refactor and dedicated tests]
    G --> H[Re-measure and roll out]
    H --> I{Criteria met?}
    I -- No --> J[Roll back that source change]
    I -- Yes --> K[Keep change and pick next step]
```

Separating the two axes clarifies whether a regression stems from the new runtime or from logic/concurrency changes.

## 2. Establishing a Baseline Before Upgrading the Runtime

Before modifying builds or source code, record the current state. The baseline serves as the reference point after switching JDKs.

### 2.1. Recording the Environment

Capture the following details:

- JDK vendor, version, build, and CPU architecture.
- JVM flags, heap size, GC, and container CPU/memory limits.
- Build tool and plugin versions.
- Frameworks, dependencies, JDBC drivers, native libraries, and Java agents.
- Base images, OS images, timezone, locale, and TLS/certificate configurations.
- How the application runs locally, in CI, in staging, and in production.

Do not record only `java -version` on a developer machine. Build daemons, test forks, container runtimes, and production processes may use different JDKs.

### 2.2. Recording Behavior and Performance

Select representative scenarios and capture:

| Category | Required Baseline |
|---|---|
| Functionality | Business outputs, API contracts, serialization, and produced data |
| Performance | Throughput, p50/p95/p99 latency, error/timeout rates |
| JVM | Heap occupancy, allocation rate, GC pauses/CPU, thread counts |
| Resources | CPU, memory, file descriptors, sockets, and connection pools |
| Operations | Startup time, shutdown time, readiness, health checks, and logs |
| Security | TLS handshakes, certificates, providers, disabled algorithms |

Compare under identical workloads, datasets, warm-up times, and infrastructure settings. A single run is insufficient to conclude a performance regression.

## 3. Identifying the Exact JDK Used to Build and Run

Build JDK, compile target, and runtime JDK are three related but distinct concepts.

- **Build JDK:** the JDK running Maven/Gradle and the compiler.
- **Compile release:** the Java version permitted for source code and the target bytecode/API version.
- **Runtime JDK:** the JDK actually executing the application.

To build a Java 21 application and run on Java 21, configure both the toolchain and release 21 explicitly.

### 3.1. `--release` and Bytecode Version

Example with `javac`:

```bash
javac --release 21 -d out src/com/example/Main.java
```

`--release 21` configures source language level, target bytecode, and the permitted Java SE API set for release 21. It prevents accidentally calling APIs present only in newer JDKs while producing artifacts targeting Java 21.

Java 21 class files use major version 65. Runtimes older than Java 21 cannot execute class-file version 65. Therefore, if the production runtime is still Java 17, merely installing JDK 21 on the build server does not turn the artifact into a Java 21 application.

Do not use `-source` and `-target` alone as a full substitute for `--release` when platform API enforcement is needed. If an older runtime must still be supported, select the matching `--release` and clearly recognize that the runtime move to Java 21 has not yet happened.

### 3.2. Maven

Example compiler release configuration:

```xml
<properties>
    <maven.compiler.release>21</maven.compiler.release>
</properties>
```

Ensure Maven Compiler Plugin and related plugins support JDK 21. If builds run across multiple hosts, use Maven Toolchains to select the compiler JDK consistently rather than depending on an arbitrary `JAVA_HOME` on CI agents.

### 3.3. Gradle

Declare the Java toolchain in Gradle Kotlin DSL:

```kotlin
java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(21)
    }
}

tasks.withType<JavaCompile>().configureEach {
    options.release = 21
}
```

Toolchains select the JDK for compile/test tasks per the build configuration. Verify that the Gradle wrapper and plugins in use support Java 21, and confirm test tasks actually run under the intended runtime.

### 3.4. Verifying the Artifact

In the pipeline, log `java -version`, compiler details, and test runtime. Verify that the artifact was built with the proper release, then run that exact artifact inside the Java 21 image. Avoid building an artifact in one environment and accidentally deploying a different artifact from cache or an older pipeline.

## 4. Verifying Compatibility Before Changing Source Code

Upgrading the JDK can expose issues in dependencies or environmental assumptions even when source code has not changed.

### 4.1. Dependencies and Frameworks

List critical components:

- Web frameworks, dependency injection, and persistence.
- JDBC drivers, database clients, messaging clients.
- JSON/XML serialization and validation libraries.
- Logging, metrics, tracing, and APM agents.
- Bytecode generation, mocking, and coverage tools.
- Native/JNI libraries and libraries invoking OS APIs.

Check each component's Java 21 support matrix, then upgrade incompatible dependencies in a controlled change. Do not upgrade every dependency to its latest version simultaneously if the current goal is isolating runtime risk.

### 4.2. JDK Internals and Reflection

Legacy applications or libraries may access internal JDK packages or use deep reflection into unopened modules. Inspect dependencies with analysis tools such as:

```bash
jdeps --jdk-internals application.jar
```

The results locate references to internal APIs that should be replaced with public APIs or supported libraries. If `--add-opens` is used temporarily to run, document the module/package, owning dependency, and removal plan. Do not treat broad module opening as a long-term solution.

Do not rely on the legacy `--illegal-access` option to fix reflection. That setting is not a current compatibility fix. Update libraries or move to supported APIs.

### 4.3. Runtime Default Changes

Differences to check when moving from older JDKs to Java 21:

- The default charset has been UTF-8 since JDK 18; code relying on the host's default charset may read/write data differently. Specify charsets explicitly at file, network, and protocol boundaries.
- TLS, certificates, disabled algorithms, and security providers may differ by JDK/security update.
- Timezone databases, locale data, and formatting behavior can change with JDK-bundled data.
- JIT, GC, and class loading can alter startup, throughput, or latency even with unchanged source.
- Container detection and CPU/memory limits can affect how the JVM sizes resources.

Test with realistic data, especially legacy-encoded files, timestamps, internal certificates, and connections to external services.

### 4.4. Java Agents and Operational Tools

Verify that profilers, APMs, coverage tools, and mocking frameworks are compatible with JDK 21. JEP 451 causes HotSpot JDK 21 to warn when agents are loaded dynamically; to verify the application does not rely on dynamic agent loading, run test JVMs with `-XX:-EnableDynamicAgentLoading`. Required agents should be declared transparently at startup via tool-supported mechanisms.

Do not confuse disallowing dynamic agent loading with disabling the entire Attach Mechanism. Change attach policies only when operationally required and after checking impacts on diagnostic tools.

## 5. Phase A: Upgrading the Runtime Without Changing Source Code

Once you have a baseline and verified dependencies, create a change branch focused solely on the runtime.

Typical steps include:

1. Update the JDK in CI/build images and toolchains.
2. Update the compiler release to 21 if the target artifact is Java 21.
3. Update the test JVM, integration tests, and test runners.
4. Update the runtime/container image to Java 21.
5. Keep existing business logic and concurrency structures unchanged.
6. Run unit, integration, contract, security, and smoke tests.
7. Run load tests and compare against the baseline.
8. Deploy to canary/staging and monitor error rates, latency, GC, and resource usage.

If tests fail, classify issues by compile, linkage, dependency, runtime behavior, security, environment, or performance. Resolve compatibility issues before refactoring source code to new features.

### 5.1. Exit Criteria for the Runtime Phase

This phase is complete when:

- Artifacts run on JDK 21 as configured.
- Critical business flows and contracts do not change unexpectedly.
- Required dependencies and agents operate properly on the new runtime.
- No new errors occur in charsets, TLS, serialization, or reflection.
- Startup, shutdown, and health checks meet operational criteria.
- Throughput, p95/p99, and error rates remain within agreed thresholds.
- A rollback path to the prior image/runtime is ready in case of rollout incidents.

After the runtime stabilizes, cut a separate release milestone. This allows subsequent pattern or virtual-thread changes to be evaluated independently.

## 6. Phase B: Adopting Pattern Matching Where Clearly Beneficial

Pattern matching for `switch` and record patterns are finalized features in Java 21. They can make type-dispatch logic clearer, especially when domain models use sealed hierarchies or records.

### 6.1. Migrating `instanceof` Chains to Pattern Matching

Legacy code often repeats type checks and casts:

```java
static String describe(Object value) {
    if (value instanceof String) {
        String text = (String) value;
        return "text: " + text;
    }
    if (value instanceof Integer) {
        Integer number = (Integer) value;
        return "number: " + number;
    }
    return "other";
}
```

Pattern variables can simplify this. Note that pattern matching for `instanceof` was finalized in Java 16; this is an established technique usable in Java 21 code rather than a new Java 21 feature:

```java
static String describe(Object value) {
    if (value instanceof String text) {
        return "text: " + text;
    }
    if (value instanceof Integer number) {
        return "number: " + number;
    }
    return "other";
}
```

This is a localized refactor requiring no architectural or concurrency changes. Re-check variable scope and `null` branches: `instanceof` evaluates to `false` on `null`, so a previous fallback branch may have handled `null`. Preserve that behavior during refactoring.

### 6.2. Using Pattern Matching for switch

When multiple branches dispatch by type, pattern switches can reduce `if/else` chains:

```java
static String describe(Object value) {
    return switch (value) {
        case null -> "null";
        case String text -> "text: " + text;
        case Integer number when number >= 0 -> "positive: " + number;
        case Integer number -> "integer: " + number;
        default -> "other";
    };
}
```

In Java 21, guards in pattern switches use the `when` keyword. Pattern ordering matters: placing a broader pattern before a narrower pattern can make the later pattern unreachable/dominated and fail compilation.

In particular, check `null` handling carefully with pattern switches. If the selector is `null` and no `case null` is present, `switch` can throw `NullPointerException`; `default` does not automatically handle `case null`. When converting from `if/else instanceof`, write tests for `null` and every supported type.

### 6.3. Using Record Patterns

Record patterns allow checking a record type and deconstructing its components in one branch:

```java
record Point(int x, int y) {}

static int manhattanDistance(Object value) {
    if (value instanceof Point(int x, int y)) {
        return Math.abs(x) + Math.abs(y);
    }
    return -1;
}
```

Or combined with pattern switch:

```java
static String describePoint(Object value) {
    return switch (value) {
        case Point(int x, int y) -> "Point(" + x + ", " + y + ")";
        case null -> "null";
        default -> "not a point";
    };
}
```

Use record patterns only when the record's components are actually the data being processed. Do not convert every DTO or invent records purely to use new syntax; domain model design must continue prioritizing immutability, contracts, and business meaning.

### 6.4. Leveraging Sealed Hierarchies with Intentional Exhaustiveness

With a `sealed` hierarchy, the compiler can verify whether a switch expression covers all permitted subtypes:

```java
sealed interface PaymentResult permits Paid, Declined {}
record Paid(String receiptId) implements PaymentResult {}
record Declined(String reason) implements PaymentResult {}

static String message(PaymentResult result) {
    return switch (result) {
        case Paid(String receiptId) -> "Paid: " + receiptId;
        case Declined(String reason) -> "Declined: " + reason;
    };
}
```

When the hierarchy evolves, the compiler can force handling code to account for new subtypes. This aids change detection, though you should inspect API boundaries, deserialized data, and module versions if subtypes can be extended elsewhere.

### 6.5. Pattern Refactor Checklist

- Preserve the original precedence of conditions.
- Write tests for `null`, specific subtypes, and unsupported values.
- Check `when` guards and pattern order to avoid dominance issues.
- Verify switch expressions are exhaustive according to domain rules.
- Preserve existing exceptions and fallback outputs if they are part of the contract.
- Refactor only areas that gain readability or exhaustiveness checking.
- Run relevant tests and benchmarks after changes.

## 7. Phase C: Migrating Suitable Workloads to Virtual Threads

Virtual threads are finalized in Java 21. They suit applications with many concurrent tasks frequently waiting on I/O or blocking operations. Virtual threads reduce the cost of maintaining large task counts compared to one-platform-thread-per-task models in many workloads.

Virtual threads do not make CPU-bound computation run faster, nor do they increase the capacity of databases, remote services, or connection pools.

### 7.1. Keep the Task Model, Swap Executors Carefully

Example running each task on a virtual thread:

```java
try (ExecutorService executor = Executors.newVirtualThreadPerTaskExecutor()) {
    Future<Order> order = executor.submit(() -> loadOrder(orderId));
    Future<Customer> customer = executor.submit(() -> loadCustomer(customerId));

    return combine(order.get(), customer.get());
}
```

Try-with-resources invokes `close()` when exiting the block; the executor stops accepting new tasks and waits for submitted tasks to finish per the `ExecutorService` contract. For long-lived services, the executor should be managed by the service lifecycle rather than created and closed per request.

Before migrating, decouple executor creation from business logic so it can be tested and rolled out independently. Do not automatically replace every `newFixedThreadPool()` with a virtual-thread-per-task executor; some legacy pools intentionally throttle resource usage or protect downstream dependencies.

### 7.2. Do Not Pool Virtual Threads

Virtual threads are designed to be created per task, not held in a small pool for reuse. When concurrency needs bounding, constrain scarce resources or the number of operations reaching a dependency.

Example using a semaphore to limit calls to an external service:

```java
private final Semaphore remoteSlots = new Semaphore(100);

Result callRemote(Request request) throws InterruptedException {
    remoteSlots.acquire();
    try {
        return remoteClient.call(request);
    } finally {
        remoteSlots.release();
    }
}
```

If the remote client or connection pool already enforces an appropriate limit, avoid adding redundant semaphores. The goal is protecting downstream capacity, not capping the total count of virtual threads.

### 7.3. Audit ThreadLocal and Context Propagation

Virtual threads are still Java `Thread` instances, so `ThreadLocal` works within the scope of a virtual thread. However, if an application creates huge numbers of virtual threads, having each thread hold large objects or expensive resources can significantly inflate memory footprint.

- Do not use `ThreadLocal` to cache connections or pooled resources per virtual thread.
- Do not store large request bodies or unbounded caches in thread-local contexts.
- Clear temporary context in `finally` blocks when APIs/frameworks require cleanup.
- Propagate context across executor boundaries using an explicit propagation mechanism; do not assume every `ThreadLocal` propagates automatically.

### 7.4. Check Pinning and Native Calls for the Target Runtime

On Java 21, a virtual thread can be pinned to its carrier thread when blocking inside a `synchronized` block or a native/foreign call. Starting in JDK 24, JEP 491 eliminates pinning solely from blocking inside `synchronized`; native/foreign calls must still be evaluated per runtime and library. If a Java 21 workload is impacted, use JFR or runtime diagnostics to locate call sites and measure impact.

Do not mechanically convert every `synchronized` block into a `ReentrantLock`. First check whether the code blocks inside monitors and inspect the target runtime. Newer JDKs improved monitor pinning behavior, so do not apply Java 21-specific constraints across every current release.

### 7.5. Which Workloads Should Keep Platform Threads?

Virtual threads are typically helpful for blocking-heavy workloads. For CPU-bound tasks, the number of concurrent workers should correspond to CPU capacity and workload characteristics; a bounded platform-thread pool may remain a better fit.

Evaluate using data:

- If tasks mostly wait on sockets/databases and concurrent request counts are high, test virtual threads.
- If tasks are primarily CPU computation, do not expect virtual threads to increase throughput.
- If a dependency has a low connection limit, enforce concurrency limits at the dependency boundary.
- If native libraries or drivers impose thread-specific constraints, check their contracts before switching.
- If tasks depend on thread affinity or special thread-local state, test separately.

## 8. Do Not Bundle Preview Features into Production Migration

Java 21 includes several APIs/features in preview status for that release. Preview features require `--enable-preview` at both compile time and runtime for the corresponding JDK; preview APIs/syntax can change or be withdrawn in later releases.

When upgrading a production runtime, distinguish clearly:

- Finalized features in Java 21 such as pattern matching for `switch`, record patterns, virtual threads, and sequenced collections.
- Preview features in Java 21 such as Structured Concurrency or Scoped Values as of Java 21.

Do not pull preview features into a runtime upgrade simply because they exist in JDK 21. If experimentation is needed, use a separate branch/prototype, evaluate the feature's status on the current target JDK, and do not treat preview APIs as stable production contracts.

## 9. Structuring Changes for Easy Review and Rollback

Split work into independent changes:

| Change | Scope | Review Criteria |
|---|---|---|
| Build/toolchain | JDK compiler, `--release`, plugins, and CI | Artifact targets the right release; reproducible build |
| Runtime deployment | JDK image, JVM flags, startup/shutdown | Smoke/integration tests and telemetry pass |
| Dependency compatibility | Frameworks, drivers, agents, native libraries | Support matrix and integration tests pass |
| Pattern refactor | One module or one hierarchy | Contracts, null behavior, exhaustiveness, and tests pass |
| Virtual threads | One suitable workload or endpoint | Throughput, p95/p99, error rate, and resource usage meet targets |

Do not mix JDK upgrades, major dependency upgrades, pattern refactors, and concurrency rewrites into one giant commit. For reviews or rollbacks, each change should clearly show its motivation, before/after behavior, and test evidence.

### 9.1. Feature Switches for Concurrency Changes

If the architecture allows, decouple executor selection from business code:

```java
interface TaskExecutorFactory {
    ExecutorService create();
}

final class PlatformTaskExecutorFactory implements TaskExecutorFactory {
    @Override
    public ExecutorService create() {
        return Executors.newFixedThreadPool(32);
    }
}

final class VirtualTaskExecutorFactory implements TaskExecutorFactory {
    @Override
    public ExecutorService create() {
        return Executors.newVirtualThreadPerTaskExecutor();
    }
}
```

This illustrates isolating the executor policy. A real factory needs clear ownership and lifecycle management; do not create a new executor on every factory call if a service expects a long-lived executor. Implementations can be selected via configuration to enable quick canarying and rollback.

## 10. Testing and Comparing After Each Phase

### 10.1. Functional and Compatibility Tests

- Unit and integration tests on JDK 21.
- Contract tests for APIs, serialization, and message schemas.
- Encoding tests with UTF-8 data and supported legacy data.
- TLS/certificate tests and database/message broker connectivity tests.
- Agent startup, monitoring, tracing, and shutdown tests.
- Null, sealed subtype, and pattern guard tests when refactoring switches.
- Cancellation, timeout, context propagation, and resource cleanup tests when adopting virtual threads.

### 10.2. Performance Tests

Run identical workloads and compare:

| Metric | Question |
|---|---|
| Throughput/goodput | Does completed work volume increase or decrease? |
| p50/p95/p99 latency | Does tail latency degrade? |
| Error/timeout rate | Are there new timeout, rejection, or race errors? |
| CPU | Do JIT, GC, or synchronization increase CPU consumption? |
| Heap/allocation/GC | How do allocation rate, live set, and GC overhead change? |
| Threads/queues | Are queues growing, threads leaking, or pools saturating? |
| Downstream | Are connection pools, DBs, and remote services overloaded? |

JMH is suited for comparing small code snippets once a hotspot is identified. End-to-end load tests evaluate overall system capacity and user experience. Do not use JMH microbenchmark results to extrapolate production API RPS gains.

### 10.3. Canary and Rollback

Deploy the Java 21 runtime to a small subset of instances first. Monitor health, error rates, p95/p99, GC, CPU, memory, and downstream pools. Only after the runtime stabilizes should scoped source code changes be enabled.

Rollback must specify the previous artifact and runtime, JVM configuration, schema/data compatibility, and traffic-shifting procedure. If incompatible data formats or contracts were introduced, a simple binary rollback may be insufficient; design data migrations for bidirectional compatibility.

## 11. Example Release-by-Release Roadmap

A project currently running on JDK 17 could structure its roadmap as follows:

**Release A — Java 21 Runtime:** update CI/toolchain, necessary dependencies, and production images; keep existing `instanceof` logic, executors, and platform threads. Run tests and load tests against the baseline.

**Release B — Pattern Modernization:** convert a sealed or record-based hierarchy to pattern switch/record patterns. Keep public APIs unchanged, test null and every subtype branch, and benchmark only if that code path is performance-sensitive.

**Release C — Virtual Thread Pilot:** select one I/O-bound endpoint with a measurable workload. Swap the executor policy in a narrow scope while keeping database/remote service bounds, and verify context propagation and cancellation.

**Release D — Evidence-Based Expansion:** expand pattern/virtual-thread usage only when data demonstrates improved maintainability or capacity without violating SLOs. Remove legacy code paths after rollout stabilizes and the rollback window closes.

This roadmap is an example; the exact number and sequence of releases depend on application size, compliance requirements, and deployment capabilities.

## 12. Common Migration Mistakes

| Mistake | Consequence | Prevention |
|---|---|---|
| Upgrading the JDK only on developer machines | CI/production still runs a different runtime | Declare toolchain and runtime image explicitly |
| Building on JDK 21 without locking release | May accidentally use APIs newer than target runtime | Use `--release` matching the target |
| Upgrading runtime and refactoring source together | Hard to isolate causes of regressions | Split into independent phases |
| Updating all dependencies simultaneously | Hard to tell which change broke behavior | Upgrade in controlled compatibility batches |
| Ignoring charset/TLS/security defaults | Bugs appear only on real data or environments | Test encoding, certificates, and protocols |
| Converting every `if/instanceof` to switch | Can alter null or fallback behavior | Refactor per hierarchy and test boundaries |
| Replacing every thread pool with virtual threads | Can overload databases or external services | Bound scarce resources at the right layer |
| Pooling virtual threads | Runs counter to the intended usage model | Use virtual-thread-per-task |
| Skipping ThreadLocal/context cleanup | Data leaks or memory growth | Capture/restore/clear per lifecycle |
| Evaluating virtual threads by thread count alone | Misses throughput and tail latency behavior | Measure end-to-end workload and downstream systems |
| Treating preview APIs as final APIs | Risk of breaking changes in later JDKs | Check feature status on the target runtime |

## 13. Java 21 Migration Checklist

**Before upgrading the runtime**

- Record current JDK/vendor/build, JVM flags, dependencies, and runtime image.
- Capture functional, throughput, p50/p95/p99, error rate, and resource baselines.
- Verify Java 21 support for build tools, frameworks, drivers, agents, and native libraries.
- Scan JDK internals and deep reflection; plan removal of unnecessary `--add-opens`.
- Check charset, TLS, certificates, timezone, locale, and container limits.

**When upgrading the runtime**

- Configure toolchain and `--release 21` if targeting Java 21 artifacts.
- Verify the build JVM, test JVM, and production JVM.
- Run unit, integration, contract, security, and smoke tests.
- Run load tests on JDK 21 with workloads equivalent to the baseline.
- Execute canary rollouts and prepare runtime/image rollback.

**When modernizing source**

- Choose one specific feature and narrow code scope.
- For patterns: test `null`, guards, subtypes, fallbacks, and exhaustiveness.
- For virtual threads: pick blocking workloads, keep downstream limits, and test cleanup/cancellation/context.
- Do not pool virtual threads or assume they increase dependency capacity.
- Do not include preview features in production migrations without evaluating their status on the target JDK.
- Re-measure throughput, latency percentiles, error rates, and resource usage.

## 14. Design Principles

- Treat runtime upgrades and source code modernization as independently deployable decisions.
- Upgrade the runtime first with minimal code changes to establish a stable Java 21 baseline.
- Use toolchains and `--release` to keep builds reproducible.
- Verify dependencies, agents, native libraries, charsets, TLS, and reflection before production rollout.
- Adopt pattern matching where it clarifies domain logic or strengthens exhaustiveness checking.
- Adopt virtual threads where workloads are blocking and concurrency benefits; enforce limits at dependencies.
- Measure performance with identical workloads and compare throughput, p95/p99, error rates, and resources.
- Separate commits, releases, and rollbacks for each group of changes.
- Verify final/preview status of features on the target JDK rather than relying only on the release that first introduced them.

Upgrading the runtime establishes the foundation for running on Java 21; pattern matching and virtual threads are follow-on modernization options. By deploying each change independently with clear baselines and measurement criteria, teams know the exact benefits, risks, and causes behind every behavioral difference.

## References

- [Oracle — JDK 21 Migration Guide](https://docs.oracle.com/en/java/javase/21/migrate/): runtime, API, and tooling changes and preparation steps for moving to JDK 21.
- [Oracle — `javac` Command, Java SE 21](https://docs.oracle.com/en/java/javase/21/docs/specs/man/javac.html): `--release`, source level, and target bytecode.
- [Oracle — Java Toolchains, Maven](https://maven.apache.org/guides/mini/guide-using-toolchains.html): selecting a consistent JDK toolchain for Maven builds.
- [Gradle — Java Toolchains](https://docs.gradle.org/current/userguide/toolchains.html): configuring the JDK used for compile/test tasks.
- [JEP 441 — Pattern Matching for switch](https://openjdk.org/jeps/441): finalized pattern switch in Java 21.
- [JEP 440 — Record Patterns](https://openjdk.org/jeps/440): finalized record patterns in Java 21.
- [JEP 444 — Virtual Threads](https://openjdk.org/jeps/444): finalized virtual threads in Java 21 and usage model.
- [JEP 491 — Synchronize Virtual Threads without Pinning](https://openjdk.org/jeps/491): monitor pinning changes introduced in JDK 24.
- [JEP 451 — Prepare to Disallow the Dynamic Loading of Agents](https://openjdk.org/jeps/451): dynamic agent loading warnings in JDK 21.
- [Oracle — `jdeps` Command, Java SE 21](https://docs.oracle.com/en/java/javase/21/docs/specs/man/jdeps.html): analyzing dependencies and JDK internal APIs.
