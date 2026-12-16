# Upgrading JDK, Frameworks, Drivers, and Test Support Libraries

A testing system depends on many software layers: JDK and runtime, build tools, test frameworks, browsers, drivers, assertion/mock libraries, database drivers, containers, and simulation services. When one component is upgraded, others may change behavior in response. A new JDK can expose bytecode or reflection incompatibilities; a new framework can alter discovery and lifecycle; a new browser driver can shift render timing or locators; a test support library can change APIs, transitive dependencies, or security defaults.

Upgrading the test platform is a managed change to the execution environment and toolchain. The goal is to preserve the ability to compile, run tests, reproduce results, and trace defects throughout the transition. Explicitly define before/after versions, compatibility matrices, regression evidence, CI/CD impact, and how to revert if the change introduces risk.

## 1. Scope of Components to Manage

A test pipeline typically includes these layers:

| Component | Examples | Upgrade Risks |
|---|---|---|
| JDK/runtime | JDK vendor, Java version, JVM flags | Compiler, API, module access, TLS, GC, or runtime behavior changes |
| Build tool | Maven, Gradle, wrapper, and plugins | Dependency resolution, task graph, compiler/test worker, or cache changes |
| Test framework | JUnit, TestNG, Mockito integration, runners | Discovery, lifecycle, extension, assertion, or parallel execution changes |
| Browser | Chrome, Firefox, Edge, Safari | DOM, CSS, rendering, security policy, and timing changes |
| Browser driver | ChromeDriver, GeckoDriver, EdgeDriver, Selenium | Protocol, capabilities, session setup, and compatibility changes |
| Test libraries | Mockito, AssertJ, Hamcrest, WireMock, REST Assured | API, strictness, matcher, serialization, or default behavior changes |
| Test infrastructure | Testcontainers, database drivers, embedded servers | Image, startup, networking, transaction, or resource lifecycle changes |
| CI/runtime image | Container images, OS packages, runners | Certificates, fonts, timezones, browsers, system libraries, or resource limit changes |

Do not treat a component as independent simply because it has its own version. For instance, upgrading the JDK may force upgrading Maven/Gradle plugins; upgrading Selenium can affect driver management; upgrading a browser may require a compatible driver; upgrading JUnit may require updating Surefire or Gradle test engine configurations.

## 2. Distinguishing Commonly Confused Java Versions

In Java projects, "Java version" can refer to several distinct things:

- **JDK used to build:** the compiler and bytecode-producing toolchain.
- **JDK used to run tests:** the JVM launching test workers and frameworks.
- **Target API/bytecode level:** the lowest Java version the artifact is allowed to target.
- **JDK used to run the application:** production runtime or deployment environment.
- **IDE vs. CI JDK:** these can differ if toolchains are not configured explicitly.

For example, building with JDK 21 while passing `--release 17` produces an artifact targeting Java 17, provided sources and dependencies are compatible. However, tests may still run on JDK 21 if CI configures that runtime. This means compile compatibility and runtime compatibility must be verified separately.

Record exact JDK vendor/build, `java -version`, compiler release, and test worker runtime. Never write just "Java 21" in reports because distributions, patch levels, and JVM flags can differ.

## 3. Inventory and Baseline Before Upgrading

Before modifying dependencies, establish a baseline from the current configuration. This separates pre-existing failures from new regressions introduced by the upgrade.

Collect at a minimum:

- JDK vendor, version, build, JVM flags, and timezone.
- Maven/Gradle version, wrapper, compiler plugin, and test runner plugin.
- JUnit/TestNG version, test engine, Mockito, and assertion libraries.
- Selenium/client version, browser version, driver version, and capabilities.
- Database engine/driver, Testcontainers, WireMock, and service images.
- OS/container image digest, CPU/RAM quotas, fonts, certificates, and locale.
- Dependency tree, lockfile, or version pinning mechanism.
- Test list, discovered test count, pass/fail/skip/error counts, retries, and durations.
- Representative artifacts: reports, logs, traces, screenshots, and build manifests.

Run the baseline multiple times if the suite has flaky tests. Record p50/p95 durations, first-attempt pass rate, retry counts, failures by browser/OS, and per-stage timing. One green run is insufficient to conclude the current platform is stable.

### Sample Inventory Table

| Group | Current Version | Target Version | Owner | Key Checks |
|---|---|---|---|---|
| JDK | 17.x | 21.x | Build/platform | Compile, runtime, module access |
| Gradle wrapper | 8.x | Per JDK support matrix | Build/platform | Plugins, dependency resolution, test workers |
| JUnit | 5.x | Selected target version | Test platform | Discovery, lifecycle, extensions |
| Selenium | 4.x | Selected target version | UI automation | Sessions, capabilities, waits |
| Browser | Pinned Chrome stable | Pinned target version | CI/browser | Rendering, downloads, security |
| Mockito | 5.x | Selected target version | Test owners | Inline mocks, strictness, extensions |

Versions in this table only illustrate how to record an inventory, not current version recommendations. Target versions must follow each tool's official support matrix and project requirements.

## 4. Building a Compatibility Matrix

Before upgrading, define which combinations are supported. A simple matrix may cover:

| Axis | Values to Consider |
|---|---|
| JDK | Lowest supported JDK, target JDK, newer JDK if needed |
| Build tool | Maven/Gradle wrapper and corresponding plugins |
| Framework | Test framework, engine, extensions, and assertion libraries |
| Browser/driver | Browser channel/version and driver/client version |
| OS/image | Linux/Windows/macOS or CI container images |
| Execution mode | Sequential, parallel workers, sharded, and headless/headful |
| Dependencies | Databases, queues, mock servers, and service containers |

You do not need to run every combination on every pull request. Choose a small matrix for daily gates and a full matrix for nightly or release gates. However, every advertised supported combination must have at least one suitable automated verification path.

Verify compatibility against official vendor documentation, release notes, and compatibility matrices. If a framework only supports a newer JDK starting at a specific release, do not upgrade the JDK alone and hope tests keep running. Likewise, do not upgrade a browser while leaving an old driver with unknown compatibility.

## 5. Planning Upgrades Layer by Layer

A practical sequence:

1. Lock in the goal: security, platform support, new APIs, performance, or dropping EOL dependencies.
2. Check compatibility matrices and release notes for affected components.
3. Create an upgrade branch and save the pre-change baseline.
4. Upgrade build tools/wrappers and plugins required to support the target JDK.
5. Configure JDK toolchains and compiler release explicitly.
6. Upgrade test frameworks/engines and fix discovery/lifecycle configuration.
7. Upgrade mock, assertion, HTTP, database, and container libraries in small batches.
8. Upgrade Selenium/browsers/drivers as a compatible set.
9. Run tests from unit to integration, UI, and CI matrix.
10. Compare results, durations, flaky rates, and artifacts against the baseline.
11. Pilot on a branch or canary pipeline before broad rollout.
12. Record decisions, version changes, known issues, and rollback plans.

The exact order does not always have to follow those steps. If a new framework requires a higher JDK, upgrade the JDK and build tool beforehand or within a single controlled change. The rule is keeping each step scoped small enough to isolate root causes when errors occur.

## 6. Upgrading the JDK and Configuring Toolchains

### 6.1. Using Toolchains to Avoid Host JDK Dependence

Build tools should select the JDK explicitly. With Gradle Kotlin DSL:

```kotlin
java {
    toolchain {
        languageVersion.set(JavaLanguageVersion.of(21))
    }
}

tasks.withType<JavaCompile>().configureEach {
    options.release.set(17)
}

tasks.test {
    useJUnitPlatform()
}
```

This example uses JDK 21 as the toolchain while compiling for a Java 17 API/bytecode target. Choose such a setup only if that matches real support targets. If the project requires Java 21, set `release` accordingly. Verify separately which JDK the test task uses if multiple toolchains or custom test tasks exist.

With Maven, set compiler release and manage plugin versions explicitly:

```xml
<properties>
  <maven.compiler.release>17</maven.compiler.release>
  <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
</properties>
```

`maven.compiler.release` controls language level, bytecode, and standard Java APIs allowed during compilation. The JDK running Maven/tests must still be chosen in toolchains or CI config. Do not confuse compiler release with runtime version.

### 6.2. Checking Runtime Changes

When upgrading the JDK, focus on:

- Removed, deprecated, or behavior-changed APIs.
- Restricted reflection and package/module access.
- TLS, certificate stores, cipher suites, and connections to test services.
- Default charset, encoding, locale, and timezone.
- Garbage collection, memory footprint, startup, and thread scheduling.
- Removed or renamed JVM flags.
- Annotation processors, bytecode enhancement, and reflection-heavy libraries.
- Native libraries, agents, profilers, and coverage tools.

`InaccessibleObjectException`, `IllegalAccessError`, `UnsupportedClassVersionError`, or TLS errors may surface after upgrading. Triage them by module, dependency, or runtime before adding JVM access-opening flags. Do not scatter `--add-opens` broadly as a permanent fix if libraries offer newer compatible versions.

### 6.3. Checking Build and Test Workers

Run at minimum:

- Compilation of production and test sources.
- Test discovery to confirm test counts and engines did not shift unexpectedly.
- A representative unit test on the new runtime.
- Integration tests using databases/containers and TLS.
- Tests involving reflection, annotation processors, agents, or native dependencies.
- Memory/timeout and parallel worker checks.

If compilation passes while test workers run on an unexpected older or newer JDK, results do not represent the target setup. Log `java.home` and `java.version` in test logs or CI metadata to verify the actual runtime.

## 7. Upgrading Test Frameworks and Test Engines

Test frameworks govern discovery, lifecycles, assertions, extensions, parallel execution, and reporting. Upgrading a framework can stop tests from being discovered even when source compiles cleanly.

Verification steps:

- Identify the main framework and active test engines.
- Check compatibility across APIs, engines, extensions, and build plugins.
- Verify annotations and lifecycle hooks are still recognized.
- Test parameterized tests, dynamic tests, nested tests, and test factories.
- Test exception assertions, timeout assertions, and assumptions.
- Verify test tags/filters, include/exclude patterns, and shard selection.
- Test parallel execution and shared-state isolation.
- Compare total discovered test count against the baseline.

### Example: Migrating JUnit 4 to JUnit Jupiter

JUnit 4 and JUnit Jupiter use different annotations and extension models. A simple test converts as follows:

```java
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;

class PriceCalculatorTest {
    private PriceCalculator calculator;

    @BeforeEach
    void setUp() {
        calculator = new PriceCalculator();
    }

    @Test
    void appliesDiscount() {
        assertEquals(900, calculator.discountedPrice(1000, 10));
    }
}
```

When migrating a large suite, review `@Before`/`@After` to `@BeforeEach`/`@AfterEach`, `@BeforeClass`/`@AfterClass` to `@BeforeAll`/`@AfterAll`, `@RunWith` to appropriate extensions, and rules to Jupiter extensions or APIs. Verify static lifecycle method and test instance lifecycle semantics; do not blindly search-and-replace annotation names.

If JUnit 4 and Jupiter must run together during migration, configuring the Vintage engine can help if versions are compatible. Plan to remove the legacy engine once migration completes to avoid carrying unneeded dependencies.

## 8. Checking Mockito and Assertion Libraries

Upgrading Mockito or assertion libraries can affect mock creation, mocking final/static members, strictness, matchers, exceptions, and overload resolution.

Check:

- How Mockito extensions or sessions are initialized.
- Whether strict stubbing and unused stubbing expose redundant setup.
- Whether mocking final classes/methods or static methods needs an inline mock maker.
- Whether matchers illegally mix raw values and matchers.
- Whether default answers and deep stubbing changed.
- Whether `clear`, `reset`, and `restore` match intended purpose and scope.
- Whether assertion libraries changed collection, exception, or null comparisons.

Do not disable strictness globally just to make old tests pass. Inspect each unused stubbing, inaccurate matcher, or mock setup that fails to reflect the scenario. If tests mock static/final types extensively, consider redesigning boundaries or injecting collaborators instead of relying heavily on specialized mocking mechanisms.

## 9. Upgrading Selenium, Browsers, and Drivers

UI automation coordinates multiple versions: Selenium client, browser binary, driver, and Grid/node images. Upgrading a single piece alone can prevent sessions from starting or alter browser interaction.

### 9.1. Managing Browser/Driver Pairs

Record precisely:

- Selenium client/binding version.
- Browser product, channel, and version.
- Driver version if managed manually.
- Grid/server version and browser node image.
- OS/architecture and headless/headful mode.
- Capabilities, arguments, download paths, and proxies.

Selenium Manager in modern Selenium versions can assist in detecting/downloading matching drivers. If using it, verify caching, network permissions, proxies, and binary accessibility in CI. If pinning drivers manually, ensure compatibility with the browser and store binary/image digests. Avoid fetching unpinned `latest` on every run so the same commit does not receive different drivers on different days.

### 9.2. UI Behavior Changes to Verify

- Session creation, capabilities, and browser options.
- Locator strategies, shadow DOM, and accessibility trees.
- Navigation, page load strategies, and network idle assumptions.
- Explicit waits, stale elements, and element interactability.
- Downloads/uploads, file choosers, and permissions.
- Headless rendering, viewports, fonts, and screenshots.
- Certificates, proxies, authentication, and cross-origin policies.
- Grid session queues, node capacity, and browser cleanup.

A new browser can change rendering speed or animation handling. Tests using fixed sleeps frequently become flaky after upgrades. Switch to explicit condition waits and save browser logs/traces to isolate differences.

### 9.3. Example Explicit Wait with Selenium

```java
WebDriverWait wait = new WebDriverWait(driver, Duration.ofSeconds(10));

WebElement saveButton = wait.until(
    ExpectedConditions.elementToBeClickable(By.id("save-profile"))
);
saveButton.click();

WebElement status = wait.until(
    ExpectedConditions.visibilityOfElementLocated(By.id("save-status"))
);
assertEquals("Đã lưu", status.getText());
```

This example uses explicit waits for interactability and terminal state. It is more stable than `Thread.sleep`, though timeouts must still be measured and set per actual latency. Always close drivers/contexts in teardown even when assertions fail.

## 10. Upgrading Test Support Libraries

Supporting libraries often bring transitive dependencies and can change APIs or defaults.

| Group | Examples | Things to Check |
|---|---|---|
| HTTP mock/server | WireMock, MockWebServer, REST Assured | Port allocation, request matching, JSON mapping, TLS |
| Database | JDBC drivers, embedded DBs, migration tools | SQL dialect, transactions, pools, timezone, collation |
| Containers | Testcontainers, Docker client | Image compatibility, startup waits, networking, cleanup |
| Serialization | Jackson, JSON-B, XML libraries | Naming, nulls, date/time, enums, and unknown fields |
| Assertions | AssertJ, Hamcrest | Matchers, collection ordering, exceptions, and numeric comparisons |
| Coverage/agents | JaCoCo, bytecode agents | Bytecode versions, instrumentation, and test workers |
| Logging | SLF4J, Logback, bridges | Binding conflicts, log capture, and test output |

When upgrading libraries, inspect the dependency tree for shifted transitive versions. A direct upgrade may pull in a different logging, JSON parser, or HTTP client version. Resolve conflicts with explicit dependency management rather than adding arbitrary exclusions.

## 11. Dependency Management and Avoiding Version Drift

Unpinned dependencies can cause two builds from the same commit to resolve different graphs. This makes bugs hard to reproduce and causes CI behavior to drift over time.

Recommended practices:

- Maven `dependencyManagement` or BOMs for unified version management.
- Gradle version catalogs and dependency constraints.
- Gradle dependency locking for configurations requiring reproducibility.
- Committed wrappers with reviewed versions.
- Pinned container image tags/digests aligned with update policies.
- Dependency verification/checksums where required by process.
- Dependency tree reports and SBOMs for supply chain traceability.

Example enabling Gradle dependency locking:

```kotlin
dependencyLocking {
    lockAllConfigurations()
}
```

Then generate/update lock state using the command appropriate for the Gradle version and project workflow, e.g., running the relevant tasks with `--write-locks`. Commit the generated lockfiles. Gradle dependency locking does not replace version catalogs; the two mechanisms complement each other.

With Maven, use BOMs, `dependencyManagement`, Maven Wrapper, and Enforcer rules to control version convergence. Maven does not have built-in lockfiles modeling Gradle dependency locking identically; apply appropriate version management processes and repository policies.

## 12. Inspecting Transitive Dependencies and Conflicts

Before and after upgrading, export the dependency tree. Look for:

- A library appearing at multiple versions.
- Framework modules out of sync with the same release train.
- Missing or duplicate engines/providers.
- Conflicting logging bindings.
- Bytecode agents or annotation processors not supporting the new JDK.
- Dependencies pulling in CVEs or incompatible licenses.
- Old test libraries still pulled in via plugins.

In Gradle, `dependencies` and `dependencyInsight` locate version sources. In Maven, `dependency:tree` shows dependency paths. Document why any transitive dependency is overridden or excluded so future upgrades do not accidentally drop an important constraint.

Never upgrade only direct dependencies and ignore the transitive graph. Tests may compile against a new API yet load a different runtime version from a plugin or test engine, causing `NoSuchMethodError`, `ClassNotFoundException`, or `LinkageError`.

## 13. Post-Upgrade Verification Workflow

Execute from narrow to broad scope and record discovered test counts at every step.

1. **Resolve dependencies:** verify repositories, checksums, lockfiles, and dependency trees.
2. **Compile:** compile production and test sources with the target JDK.
3. **Discovery:** confirm exact test counts, engines, tags, and test filters.
4. **Unit:** run the unit suite, checking assertions and mock behavior.
5. **Integration:** run database, HTTP mock server, container, and transaction tests.
6. **UI:** run the browser/driver matrix, explicit waits, downloads, screenshots, and Grid.
7. **Parallel:** run with realistic worker counts, checking shared state and cleanup.
8. **Full CI:** run the pipeline on supported runners/images.
9. **Repeatability:** run multiple iterations to catch newly introduced flakiness.
10. **Performance:** compare durations, memory, startup, and resource usage against the baseline.

If a layer fails, classify the failure before proceeding. For example, a compile error differs from zero test discovery; a browser session failure differs from a failed assertion; a timeout from an overloaded service differs from a wait API change.

## 14. Post-Upgrade Test Matrix

A matrix can be selected according to support scope:

| Job | JDK | Framework/Driver | Scope | Goal |
|---|---|---|---|---|
| Unit baseline | Lowest supported JDK | Target framework | Unit suite | Compile/runtime compatibility |
| Unit target | Target JDK | Target framework | Full unit suite | Logic regression and discovery |
| Integration | Target JDK | Target DB/container/client | Integration suite | Wiring, transactions, serialization |
| UI Chromium | Target JDK | Selenium + pinned Chrome/driver | Smoke and UI regression | Sessions, locators, waits, rendering |
| UI Firefox/WebKit if supported | Target JDK | Matching driver/browser | Browser matrix | Engine and platform differences |
| Parallel CI | Target JDK | Production CI configuration | Sharded test suite | Races, isolation, and capacity |
| Compatibility canary | Newer JDK/browser | Preview/candidate versions | Representative test subset | Early detection of upcoming changes |

Not every project uses every browser or JDK. The matrix must reflect committed supported platforms rather than expanding scope arbitrarily. Canaries can start non-blocking, but detected issues must be triaged and tracked.

## 15. Classifying Failures During Upgrades

| Symptom | Possible Failure Category | Investigation Path |
|---|---|---|
| Compile reports missing API | Source/API incompatibility | Release notes, compile release, and dependency versions |
| `UnsupportedClassVersionError` | Bytecode/runtime mismatch | Actual process JDK and class file versions |
| `NoSuchMethodError`/`LinkageError` | Dependency graph conflict | Dependency tree, plugin classpath, and classloaders |
| Tests not found | Engine/discovery/filter change | Test engines, annotations, naming patterns, and plugins |
| Lifecycle hooks misbehave | Framework migration issue | Annotations, extensions, instance lifecycles, and ordering |
| Mocks stop working | Mock maker/agent/strictness change | Mockito version, inline mock maker, and extension setup |
| Browser session fails to start | Browser/driver/capabilities mismatch | Browser version, driver version, Grid nodes, and logs |
| UI flakiness spikes | Timing/rendering/locator shifts | Traces, explicit waits, browser version, and runner load |
| TLS/HTTP failures | Certificates, TLS policy, or HTTP client | Trust store, proxies, ciphers, endpoints, and dependencies |
| Slow tests or OOM | Runtime, worker, or resource shift | Heap, GC, CPU/RAM quotas, parallelism, and profilers |

Do not lump every post-upgrade failure into "the new framework is broken." Identify the first layer that diverges, compare version graphs, and reproduce in a minimal job.

## 16. Controlled Upgrades via Canaries and Rollout

For wide-impact changes, roll out in stages:

- **Canary branch:** run an experimental branch on the new CI without replacing the default pipeline.
- **Non-blocking matrix:** run the new JDK/browser/framework in parallel to gather failures.
- **Pilot module:** migrate a representative module or test group first.
- **Blocking gate:** once criteria are met, switch part of the gates to the new configuration.
- **Full rollout:** migrate remaining jobs, update docs, and retire old configurations on schedule.

Canaries require an owner and a time limit. Never maintain two parallel configurations indefinitely because that increases maintenance cost and lets pipelines diverge with no clear accountability.

For high-risk changes, retain the ability to re-run the old pipeline via saved wrappers, images, or branches/tags. Do not delete old images or lockfiles before confirming the new configuration is stable.

## 17. Managing CI/CD and Caches After Upgrading

Upgrading the JDK or frameworks typically alters CI images, cache keys, and artifacts. Verify:

- Runner images have the exact JDK vendor/version and browser binaries.
- Maven/Gradle wrappers are used instead of unexpected pre-installed versions.
- Cache keys include JDK, OS, lockfiles, and elements affecting dependencies.
- Old caches do not hold bytecode or dependencies built under another runtime.
- Test workers receive the right JVM flags and environment variables.
- Browsers/drivers are pinned, or Selenium Manager operates within network policy.
- Artifacts/reports match the format expected by dashboards and quality gates.
- Matrix jobs have appropriate concurrency to avoid overloading databases and Grids.

When upgrading, consider targeted cache clearing or cache-namespace rotation. Do not wipe organization-wide caches if only one project is affected. Monitor cache hit/miss rates and restore times to measure pipeline impact.

## 18. Security and Dependency Updates

Upgrades may aim to remediate CVEs or remove EOL libraries. Here, balance urgency with compatibility:

- Identify whether the vulnerability sits in a direct or transitive dependency.
- Inspect advisories, patched versions, and impact scope.
- Prefer minor patch releases when appropriate; still check release notes and regressions.
- Verify checksums, repository sources, and provenance if supported by the pipeline.
- Update SBOMs or dependency inventories.
- Never downgrade to a vulnerable version to restore a pipeline without an explicit risk review and decision.
- If a temporary workaround is needed, record owner, expiry, and re-upgrade plan.

Not all dependency alerts carry equal risk. Evaluate exploitability, runtime reachability, dependency path, and whether the library ships in production or runs only in tests. Even test-only dependencies can impact CI runners and the software supply chain.

## 19. Rollback Plan

Before rollout, define rollback triggers. Examples:

- Test discovery drops abnormally or an engine fails to run.
- Failure/flaky rates exceed agreed thresholds.
- Browser sessions become unstable or Grid stops responding.
- Pipeline duration, memory, or resource usage exceeds budget.
- Builds are non-reproducible or dependency graphs are uncontrolled.
- Security issues or incompatibilities affect supported scope.

Rollback steps may include:

1. Revert dependency/plugin versions or lockfiles to a known-good commit.
2. Switch back to saved CI images/JDK/browser/driver versions.
3. Restore runner configs, JVM flags, and cache namespaces.
4. Run smoke tests on the old configuration to confirm pipeline health.
5. Preserve logs and artifacts from the failed upgrade for investigation; never delete evidence.
6. Open a follow-up ticket documenting rollback rationale and retry conditions.

If the change mutated test data or schemas, rolling back dependencies will not automatically restore data. Reverse migrations or clean environments per a separate plan are required. For test-framework-only changes, data risk is typically lower, though plugin and report formats still need verification.

## 20. Recording Decisions and Traceability

Each upgrade should leave a concise record so others understand rationale and outcomes:

- Components and old/new versions.
- Upgrade rationale and reviewed compatibility/release-note sources.
- Config, plugin, lockfile, and CI image changes.
- Executed tests/jobs, environments, and commits.
- Discovered, pass/fail/skip/error, and retry counts.
- Before/after p50/p95 durations, resource usage, and flaky rates.
- Encountered failures, workarounds, known issues, and limitations.
- Reviewers, rollout owner, and go/no-go decision.
- Canary, rollout, and rollback results if applicable.

Link records to PRs/commits, builds, CI runs, and artifacts. If a test turns flaky after a browser upgrade, the team needs the exact browser/driver version and the build containing the change. Complete metadata separates product regressions from toolchain shifts.

## 21. Example JDK and Selenium Upgrade Plan

Suppose a team needs to move test automation from JDK 17 to JDK 21 while updating Selenium and browser images.

| Step | Change | Required Evidence |
|---|---|---|
| 1 | Record JDK 17, Selenium, browser/driver, and CI image baseline | Version manifest, test report, durations, and flaky rate |
| 2 | Check build plugin and Selenium compatibility | Compatibility matrix, release notes, dependency tree |
| 3 | Update build wrapper/plugins and configure JDK toolchain | Production/test sources compile cleanly |
| 4 | Run unit/integration on JDK 21 | Discovery count and regression outcomes |
| 5 | Update Selenium and browser/driver as a pair | Session creation, capabilities, UI smoke, and traces |
| 6 | Run browser matrix and parallel CI | Results by browser, worker, shard, and retry |
| 7 | Compare performance and stability | p50/p95, resource metrics, flaky rate |
| 8 | Canary then rollout | Run ID, build ID, approval, and rollback reference |

If UI tests fail after step 5 while unit/integration remain passing, isolate browser/driver, Grid, capabilities, and timing before blaming the JDK. If all Java tests fail at worker startup, inspect the actual JDK, JVM flags, agents, and dependency classpath.

## 22. Test Platform Upgrade Checklist

- [ ] Version inventory exists for JDK, build tools, frameworks, browsers/drivers, and libraries.
- [ ] Pre-upgrade baseline records test counts, pass/fail/retries, durations, and artifacts.
- [ ] Vendor compatibility matrices and release notes are checked.
- [ ] Build JDK, compiler release, and test worker runtime JDK are distinguished.
- [ ] Wrappers, plugins, toolchains, and CI images are explicitly pinned.
- [ ] Dependency trees, BOMs/version catalogs, and lock states are reviewed.
- [ ] Test discovery and test engines show no unintended drops.
- [ ] Lifecycles, extensions, mock behavior, and assertions are verified.
- [ ] Browsers/drivers/Selenium/Grid are compatible with recorded version metadata.
- [ ] Unit, integration, UI, parallel, and full CI tests all have appropriate evidence.
- [ ] Cache keys and artifact/report formats are updated if needed.
- [ ] Security advisories and transitive dependencies are evaluated.
- [ ] Canary, go/no-go criteria, and rollback plan exist.
- [ ] Old versions and baseline artifacts remain accessible during transition.
- [ ] PR, commit, build, CI run, and rollout decisions are linked for traceability.

Upgrading the JDK, frameworks, drivers, and test support libraries is a foundational change requiring a baseline, compatibility matrix, and post-transition evidence. When versions are pinned, each layer is tested within appropriate scope, failures are triaged by layer, and rollouts have a fallback path, teams can modernize test tooling while keeping results stable, reproducible, and trustworthy.
