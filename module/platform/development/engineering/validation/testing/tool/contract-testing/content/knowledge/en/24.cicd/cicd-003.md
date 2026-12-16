# Separating Contract Tests into Gradle Tasks or Test Suites

A Spring Boot project may run unit tests in a few seconds, whereas Pact consumer tests, Pact provider verification, and Spring Cloud Contract generated tests may require initializing a Spring context, test databases, stub servers, or calling a Pact Broker. If all of them sit inside a single `test` task, even a tiny service edit forces waiting on the entire contract suite; conversely, if tasks are split without managing dependencies and CI clearly, unit tests may stay green while contract tests never run.

Gradle supports organizing contract tests at multiple levels: using JUnit tags/filters in the same source set, creating dedicated `Test` tasks reusing test classes, or creating separate source sets/test suites to isolate dependencies, classpaths, and lifecycles. The choice depends on execution cost, dependencies, required environments, and how CI needs to orchestrate them.

This lesson belongs to the **CI/CD** chapter of the **ENGINEERING_VALIDATION_TESTING_TOOL_CONTRACT_TESTING** module. The practical scope is contract testing in Java/Spring with Pact, Pact Broker, and Spring Cloud Contract: consumer interaction tests, provider verification, generated tests/stubs, contract versioning, and integrating checks into pipelines.

**Goal:** design Gradle tasks/test suites so unit tests, Pact consumer tests, Pact provider tests, and SCC provider tests can run independently; understand the task graph, dependencies, reports, test selection, and how CI invokes the right gates. Separating tasks does not change contract semantics: each suite must still verify the real interactions needing protection.

## 1. Why separate contract tests from unit tests?

A build typically contains multiple test types with different characteristics:

| Test type | Scope | Typical cost | Environment |
|---|---|---|---|
| Unit test | Single class/component, mocked dependencies | Low | JVM |
| Slice test | A Spring slice like MVC/JPA | Medium | Spring test context |
| Pact consumer test | Production HTTP client against Pact mock server | Medium | JVM, mock server |
| Pact provider verification | Provider application handling pact interactions | Medium/high | Spring context, fixtures, DB/test doubles |
| SCC generated provider test | Provider satisfying contract sources | Medium/high | Spring/HTTP target and test data |
| End-to-end | Multiple real services | High | Integrated environment |

If everything runs inside the `test` task, developers struggle to pick a fast, appropriate verification layer. When separated, the pipeline can:

- Run unit tests on every commit for fast feedback.
- Run consumer contract tests when client adapters or interactions change.
- Run provider verification when the provider, contracts, or relevant dependencies change.
- Run deployment compatibility gates before release.
- Store reports per suite to identify which side owns a failure.

However, **separating tasks does not mean removing contract tests from release gates**. If a task runs only when developers remember to invoke it, CI may publish unverified artifacts.

## 2. Three levels of organization in Gradle

| Level | Structure | When appropriate |
|---|---|---|
| 1. Test filtering | One source set, tasks select JUnit tags or class patterns | Dependencies are similar, need to split execution time |
| 2. Separate `Test` tasks | One source set, multiple Gradle `Test` tasks running different groups | Want separate CI commands/reports while sharing classpath |
| 3. Separate source set/test suite | Source set with dedicated source directories, configurations, compile/runtime classpaths | Contract tests need different dependencies, fixtures, or lifecycle |

Start with the simplest level that meets your needs. There is no need to create multiple source sets if you only need to run a `pact-consumer` tag separately. Conversely, if provider verification requires heavy database/test runtime dependencies that unit tests do not need, a separate source set makes the build graph clearer.

## 3. How do Gradle tasks and source sets differ?

A **source set** describes a group of source code and resources to compile, along with its compile/runtime classpaths. For example:

- `src/main/java`: application code.
- `src/test/java`: default unit/integration tests.
- `src/contractTest/java`: contract tests in a dedicated source set.

A **task** is an action in the build graph. A task of type `Test` runs compiled test classes on the test runtime classpath, applies the test framework, and emits reports.

Therefore:

- One source set can be executed by multiple `Test` tasks with different filters.
- A `Test` task does not have to use the source set named `test`.
- A separate source set does not automatically guarantee tests will run; explicit tasks and wiring are required.
- A task can depend on the compile/test classes tasks of that source set.

```mermaid
flowchart TD
    A[Source set: contractTest] --> B[compileContractTestJava]
    A --> C[processContractTestResources]
    B --> D[contractTestClasses]
    C --> D
    D --> E[Test task: contractTest]
    E --> F[JUnit / Pact / SCC verification]
    F --> G[Test reports]
```

Compile/classes task names are generated by the Gradle Java plugin based on the source set. The `Test` task running the suite is usually registered explicitly via `tasks.register` with type `Test`.

## 4. Level 1: using JUnit tags to filter contract test groups

If contract tests currently live in `src/test/java` and share dependencies with unit tests, JUnit 5 tags are a straightforward approach.

Consumer test example:

```java
@Tag("pact-consumer")
@ExtendWith(PactConsumerTestExt.class)
@PactTestFor(providerName = "pricing-service")
class PricingClientPactTest {
    // Consumer interactions and tests calling the real HTTP client.
}
```

Provider verification:

```java
@Tag("pact-provider")
@Provider("pricing-service")
class PricingProviderPactTest {
    // Provider states, target, and verification context.
}
```

SCC generated tests can be categorized separately if your project's test generation/plugin supports attaching tags or choosing class patterns. Do not manually edit generated files just to add tags; changes must go through contract sources, base classes, or supported plugin configuration.

Gradle Kotlin DSL:

```kotlin
tasks.register<Test>("pactConsumerTest") {
    description = "Run Pact consumer contract tests"
    group = "verification"

    useJUnitPlatform {
        includeTags("pact-consumer")
    }

    shouldRunAfter(tasks.named("test"))
}

tasks.register<Test>("pactProviderTest") {
    description = "Run Pact provider verification tests"
    group = "verification"

    useJUnitPlatform {
        includeTags("pact-provider")
    }

    shouldRunAfter(tasks.named("pactConsumerTest"))
}
```

These two tasks share the default `test` source set and test runtime classpath. `includeTags` restricts which tests execute. `shouldRunAfter` only orders tasks when both are present in the graph; it **does not make one task depend on the other**.

### 4.1. Running each group

```bash
./gradlew test
./gradlew pactConsumerTest
./gradlew pactProviderTest
```

Each command invokes only the corresponding task. To run multiple tasks in one pass:

```bash
./gradlew test pactConsumerTest pactProviderTest
```

Gradle builds the task graph and applies ordering constraints. If provider verification requires the consumer to publish first, declare explicit dependencies/orchestration in CI; `shouldRunAfter` alone does not guarantee pact publication happened.

### 4.2. When are tags enough?

Tags are suitable when:

- Using the same JUnit version and test runtime.
- Consumer/provider dependencies are nearly identical.
- You only need test group selection, not compile isolation.
- No separate source/resources directories are needed.
- CI wants independent reports per group.

If all tests boot a Spring context and pull the same heavy dependencies, tags do not significantly shrink compile/runtime classpaths. In that case, a separate source set may make more sense.

## 5. Level 2: registering multiple `Test` tasks on the same source set

You can have a `contractTest` task running all contract tests and two specialized tasks filtering by tag. Example:

```kotlin
val contractTests = tasks.register<Test>("contractTest") {
    description = "Run all contract tests"
    group = "verification"

    useJUnitPlatform {
        includeTags("contract")
    }
}

val pactConsumerTests = tasks.register<Test>("pactConsumerTest") {
    description = "Run Pact consumer tests"
    group = "verification"

    useJUnitPlatform {
        includeTags("pact-consumer")
    }
}

val pactProviderTests = tasks.register<Test>("pactProviderTest") {
    description = "Run Pact provider verification"
    group = "verification"

    useJUnitPlatform {
        includeTags("pact-provider")
    }
}
```

This example assumes tests carry both the `contract` tag and the appropriate sub-tag. If `contractTest` runs all contract tests while the two specialized tasks also re-run subsets, invoking all three will cause **duplicate execution**. Pick one clear orchestration model:

- Use one umbrella `contractTest` task to run everything.
- Or invoke only the specialized tasks.
- Or create an aggregate task that only depends on the specialized tasks, without registering another `Test` task running the same tests.

### 5.1. Aggregate task does not run tests itself

A grouping task can use the `verification` group or another group per convention. If the aggregate task is purely a lifecycle task, it uses `dependsOn` for the `Test` tasks:

```kotlin
val contractVerification = tasks.register("contractVerification") {
    group = "verification"
    description = "Run all contract verification suites"

    dependsOn(
        pactConsumerTests,
        pactProviderTests
    )
}
```

The aggregate task only orchestrates. It has no test classes of its own and produces no separate report; reports belong to the child tasks.

### 5.2. Avoiding reverse dependencies and task cycles

Never configure:

- `pactConsumerTest dependsOn contractVerification`.
- `contractVerification dependsOn pactConsumerTest`.

That relationship creates a cycle. Only the aggregate task depends on child tasks; child tasks do not depend on the aggregate. Gradle requires a DAG (directed acyclic graph) for scheduling.

## 6. Level 3: creating a separate source set for contract tests

When a contract suite needs its own classpath or resources, create a `contractTest` source set.

Kotlin DSL example in `build.gradle.kts`:

```kotlin
plugins {
    java
}

val contractTestSourceSet = sourceSets.create("contractTest") {
    compileClasspath += sourceSets.main.get().output
    runtimeClasspath += output + compileClasspath
}

configurations[
    contractTestSourceSet.implementationConfigurationName
].extendsFrom(
    configurations.testImplementation.get()
)

configurations[
    contractTestSourceSet.runtimeOnlyConfigurationName
].extendsFrom(
    configurations.testRuntimeOnly.get()
)

dependencies {
    add(
        contractTestSourceSet.implementationConfigurationName,
        "org.junit.jupiter:junit-jupiter"
    )
    add(
        contractTestSourceSet.implementationConfigurationName,
        "au.com.dius.pact.consumer:junit5:<pact-version>"
    )
}

val contractTest = tasks.register<Test>("contractTest") {
    description = "Run isolated contract tests"
    group = "verification"

    testClassesDirs = contractTestSourceSet.output.classesDirs
    classpath = contractTestSourceSet.runtimeClasspath

    useJUnitPlatform()
    shouldRunAfter(tasks.named("test"))
}
```

This is an illustrative baseline configuration for the Gradle Java plugin and Kotlin DSL. Dependency coordinates must match the Pact JVM modules/versions your project uses. If the suite only runs consumer tests, choose the consumer dependency; if running provider verification, choose the corresponding provider module. Do not pull in both modules out of convenience if unnecessary.

The source set creates configurations such as `contractTestImplementation`, `contractTestCompileOnly`, and `contractTestRuntimeOnly`, along with compile/resources tasks. Extending from `testImplementation` and `testRuntimeOnly` reuses common test dependencies; specialized dependencies are added separately.

### 6.1. Source directories

With the `contractTest` source set, Gradle looks by default at:

```text
src/
  main/
    java/
    resources/
  test/
    java/
    resources/
  contractTest/
    java/
    resources/
```

Packages can be organized by role:

```text
src/contractTest/java/
  com/example/checkout/contract/
    consumer/
      PricingClientPactTest.java
    provider/
      PricingProviderPactTest.java
    scc/
      GeneratedContractSupport.java

src/contractTest/resources/
  contracts/
  fixtures/
```

This exact layout is not mandatory. What matters is that the source set has a clear scope, generated sources are not placed into manual source directories, and unnecessary build outputs are not committed.

### 6.2. Why must the classpath be configured?

If a custom source set lacks application classes or test runtime dependencies, tests may fail to compile or fail to find Spring/Pact/JUnit at runtime.

- `compileClasspath` must contain application outputs and needed compile dependencies.
- `runtimeClasspath` must contain compiled test outputs, application outputs, and runtime dependencies.
- The `Test` task must use the source set's exact `testClassesDirs` and `classpath`.
- Shared dependencies can inherit from `test` configurations.
- Dependencies solely for the Pact provider or database fixtures should be placed into the contract configurations.

Do not merely create a task named `contractTest` and point it at unit test `testClassesDirs`; that only renames a task without isolating the suite.

## 7. Splitting Pact consumer and provider into two source sets when needed

In the contract testing module, consumer and provider may need different dependencies:

| Suite | Role | Specialized dependencies |
|---|---|---|
| Pact consumer | Generate pact from client interactions | Pact consumer JUnit 5, HTTP client, mock target |
| Pact provider | Verify pact against provider app | Pact provider JUnit 5, Spring Boot test, fixtures/database |
| SCC provider | Generated tests from contract DSL | Spring Cloud Contract plugin and generated test support |
| SCC consumer | Consume stub artifact | Stub Runner and test client |

If a single shared source set forces a consumer module to pull in database/provider dependencies, create separate source sets such as `pactConsumerTest` and `pactProviderTest`. Each source set needs its own task and explicit dependencies.

The task creation pattern can be abstracted with a helper, but do not build complex abstractions before at least two suites genuinely share structure. Gradle build scripts are also code that needs to stay readable and maintainable.

### 7.1. One task per source set

Conceptual example:

```kotlin
fun registerContractTestTask(
    taskName: String,
    sourceSet: SourceSet
) = tasks.register<Test>(taskName) {
    group = "verification"
    testClassesDirs = sourceSet.output.classesDirs
    classpath = sourceSet.runtimeClasspath
    useJUnitPlatform()
}

val pactConsumerTestSource = sourceSets.create("pactConsumerTest")
val pactProviderTestSource = sourceSets.create("pactProviderTest")

val pactConsumerTest = registerContractTestTask(
    "pactConsumerTest",
    pactConsumerTestSource
)

val pactProviderTest = registerContractTestTask(
    "pactProviderTest",
    pactProviderTestSource
)
```

This is an illustrative skeleton; compile classpaths, configuration inheritance, and dependencies must be added per source set as shown previously. A source set and a `Test` task can share the same string name without Gradle assuming they are the same object.

### 7.2. Splitting source sets has a cost

Every source set adds compile tasks, configurations, and lifecycle overhead to maintain. If there are only a few contract tests, creating three source sets can make the build script harder to follow than the benefit justifies. Start with tags or a single dedicated source set; split further only when real classpath, fixture, or execution isolation is needed.

## 8. Using the Gradle JVM Test Suite plugin as an option

Gradle provides a JVM Test Suite model to declare test suites and targets instead of manually assembling every source set/task. This approach is helpful when the project uses a Gradle version supporting the relevant API and wants unified suite management.

Directional example:

```kotlin
testing {
    suites {
        val contractTest by registering(JvmTestSuite::class) {
            useJUnitJupiter()

            dependencies {
                implementation(project())
                implementation("au.com.dius.pact.consumer:junit5:<pact-version>")
            }

            targets {
                all {
                    testTask.configure {
                        shouldRunAfter(tasks.named("test"))
                    }
                }
            }
        }
    }
}
```

This illustrates the Test Suites API; verify the project's Gradle version, imports, Java plugin, and dependency declaration conventions. Do not mix Test Suite DSL with manual custom source sets without understanding the source/dependency model the plugin creates.

### 8.1. Choosing Test Suite or custom source set?

| Criterion | JVM Test Suite | Custom source set + Test task |
|---|---|---|
| Suite declaration | Structured DSL | Manual source set/configuration/task setup |
| Classpath customization | Follows suite/dependencies model | Direct control |
| Multiple filter tasks in one suite | May require extra configuration | Easy to register multiple `Test` tasks |
| Gradle compatibility | Depends on Gradle API version | Common, flexible Java plugin model |
| Clarity | Good when project already uses Test Suites | Good when fine-grained control is needed |

No single option fits every repository. Keep one consistent organization style within a module so developers do not have to learn multiple parallel models.

## 9. Separating Pact consumer and Pact provider using JUnit tags

Even when using a separate source set, tags remain useful to select a subset within the suite.

Example:

```java
@Tag("pact-consumer")
class PricingClientPactTest {
    // Generates Pact from consumer behavior.
}

@Tag("pact-provider")
class PricingProviderPactVerificationTest {
    // Verifies provider against Pacts fetched from Broker.
}

@Tag("scc-provider")
class PricingGeneratedContractSupportTest {
    // Support/helper test if project has manual tests for SCC.
}
```

A filter task:

```kotlin
tasks.register<Test>("pactConsumerTest") {
    testClassesDirs = contractTestSourceSet.output.classesDirs
    classpath = contractTestSourceSet.runtimeClasspath

    useJUnitPlatform {
        includeTags("pact-consumer")
    }
}
```

A similar task can be created for `pact-provider`. When using tags, standardize naming conventions and ensure generated tests are selected properly. If the SCC plugin generates test classes without desired tags, use plugin-supported source set/task integration or test class patterns; do not modify generated sources after every generation run.

## 10. Separating tasks does not mean auto-publishing Pacts

Pact consumer tests can generate pact files. Publishing to the Pact Broker is a separate step that must run after consumer tests succeed and use the exact consumer application version/branch.

Illustrative task graph:

```mermaid
flowchart TD
    A[compilePactConsumerTest] --> B[pactConsumerTest]
    B --> C{Consumer tests pass?}
    C -->|No| X[Stop: do not publish]
    C -->|Yes| D[publishPact]
    D --> E[Provider verification]
    E --> F[publishVerificationResult]
    F --> G[can-i-deploy]
```

A Gradle task can invoke the publish CLI/plugin task, though integration details depend on the Pact Broker CLI, plugin, and CI conventions. If publishing occurs in a separate pipeline stage, configure explicit stage dependencies. Do not use `finalizedBy` to publish pacts regardless of test pass/fail unless the publish task checks upstream results itself.

### 10.1. Version must come from the build artifact

The consumer version should tie to the commit/build/artifact per team policy. Do not use mutable branch names like `main` as the application version. When retrying publish for the same artifact, the version can be reused; when rebuilding creates a new artifact, follow version policy and preserve provenance.

### 10.2. Branch metadata is separate information

Branch helps the Broker/selectors pick suitable pacts, but does not replace the immutable application version. Gradle can receive branch/commit from the CI environment; avoid hardcoding branches in build scripts because the same script runs across multiple branches.

## 11. Provider verification task must run the exact provider build

Pact provider verification needs to start or target the exact provider application, prepare provider states, select pacts, and publish verification results with the provider version. Separating tasks lets CI invoke the provider suite independently:

```kotlin
tasks.register<Test>("pactProviderTest") {
    description = "Verify provider against consumer pacts"
    group = "verification"

    testClassesDirs = contractTestSourceSet.output.classesDirs
    classpath = contractTestSourceSet.runtimeClasspath

    useJUnitPlatform {
        includeTags("pact-provider")
    }

    systemProperty(
        "pact.provider.version",
        providers.gradleProperty("providerVersion")
            .orElse("local")
            .get()
    )
}
```

The example only illustrates passing a property; property names and how Pact JVM reads versions must match the module/version in use. The `local` default is only appropriate for local exploratory runs; CI must supply the real immutable provider version. Never publish verification under a default version if it does not map to the artifact.

### 11.1. Provider states require stable fixtures

Provider tests may require a database, test container, or downstream fake. Those fixtures should be initialized via test lifecycle/provider state support, independent of test execution order. Separating tasks does not isolate state by itself; reset data and avoid two suites writing concurrently to one shared database.

### 11.2. Do not substitute green unit tests for provider verification

If `test` passes while `pactProviderTest` did not run, the build has no new provider contract evidence. CI release gates must require the appropriate provider verification task, or rely on valid compatibility evidence managed by the Broker according to version/content policy.

## 12. Spring Cloud Contract generated tests in Gradle

The SCC plugin can generate provider tests from Groovy/YAML contract sources and create stub mappings. Depending on plugin version/configuration, generated tests may integrate into the default source set/test lifecycle or a dedicated configuration.

When separating SCC provider tests:

1. Identify which source set the SCC plugin puts generated sources into under the current version/config.
2. Choose the plugin-supported mechanism to place generated output/test sources.
3. Ensure the compile task runs after the generation task.
4. Create a `Test` task running the exact generated classes with the provider test runtime.
5. Run that task in CI before publishing stub artifacts/provider releases.

**Do not guess generation task names or output directories from another plugin version.** Task names and defaults can change between Spring Cloud Contract releases. Use tasks/configurations supported by the documentation for your project's version; never edit generated files by hand.

### 12.1. Generated tests and the `test` source set

If the plugin integrates generated tests into `test`, there are two operational approaches:

- Keep them in `test` and use tags/class filters if the plugin permits.
- Configure the plugin/source set so outputs are compiled/run by a dedicated contract test task, if supported by the version.

If no supported separation mechanism exists, keep SCC generated tests in the default `test` task and create an explicit CI stage for the provider build. **A separate task name is not an end in itself**; the goal is that the suite runs, produces reports, and acts as a gate.

### 12.2. Publish stubs after provider tests pass

Stub artifacts must be generated from contract sources and versioned consistently. Do not publish a release stub artifact as proof of provider support if generated provider tests fail. Preview artifacts can exist for early development, but need channel/version naming and policy so consumers do not confuse them with verified release artifacts.

## 13. Separate test reports and results per suite

Each `Test` task should produce easy-to-find reports and logging. Gradle `Test` tasks generate XML/HTML reports named by task by default; CI configuration must collect reports from all suites, not just `test`.

A basic configuration:

```kotlin
tasks.withType<Test>().configureEach {
    useJUnitPlatform()

    testLogging {
        events("failed", "skipped")
        exceptionFormat = org.gradle.api.tasks.testing.logging.TestExceptionFormat.FULL
    }
}
```

If some tasks use a different framework or need different JUnit settings, do not blindly apply global configuration; configure per appropriate task or suite.

When the pipeline fails, reports should help distinguish:

- Pact consumer mismatch against the mock server.
- Pact provider verification mismatch.
- SCC generated provider test failure.
- Fixture/database startup failure.
- Broker authentication/network/publish failure.
- Task omitted from the graph or skipped.

**Task SUCCESS does not mean all contract interactions were verified** if filters excluded tests, the task was skipped, or result publication failed.

## 14. Wiring tasks into `check` and `build`

The Gradle Java plugin has lifecycle tasks like `check` and `build`. You can decide which contract suites belong in default verification.

Example adding a contract suite to `check`:

```kotlin
tasks.named("check") {
    dependsOn(contractTest)
}
```

Then `check` runs `contractTest`, and `build` typically depends on `check` by Java plugin convention. This helps when every developer/CI run must execute the suite before considering the build complete.

If contract tests require Docker, DB containers, or Broker access, attaching everything to `check` can make the local feedback loop too slow or environment-dependent. You can keep the task separate and enforce it in CI release stages:

```yaml
stages:
  - compile
  - unit-test
  - contract-consumer
  - contract-provider
  - compatibility-gate
  - deploy
```

This is a conceptual pipeline structure; YAML syntax must be translated to your actual CI system. Never let the release/deploy stage skip contract tasks just because those tasks are not attached to `check`.

### 14.1. `dependsOn` vs `shouldRunAfter`

| Mechanism | Meaning |
|---|---|
| `dependsOn(task)` | Task depends on the other task; the dependency is added to the graph |
| `shouldRunAfter(task)` | If both are already in the graph, hints to run afterward |
| `mustRunAfter(task)` | Stronger ordering constraint when both are present in the graph |
| `finalizedBy(task)` | Runs finalizer after the task; does not imply the prior task passed |

For example, `pactProviderTest.shouldRunAfter(pactConsumerTest)` does not ensure consumer tests run. If provider verification requires a published pact, the pipeline must have a real task dependency or stage dependency.

## 15. Selecting suites by change scope

Not every change needs to run every suite in the local loop. CI can use change detection to optimize, while release gates must preserve full evidence.

| Change | Minimum suites to consider |
|---|---|
| Internal business logic edit not altering interactions | Unit/integration; provider contract if response behavior could change |
| HTTP client adapter edit | Pact consumer tests |
| Request/response DTO edit | Consumer contract and relevant provider verification |
| Controller/serialization edit | Provider verification/SCC generated tests |
| Pact matcher/interaction edit | Consumer pact generation and provider verification |
| SCC contract source edit | SCC generation, provider tests, consumer Stub Runner |
| Upgrading Spring/Jackson/Pact/SCC dependencies | Affected contract suites, as serialization/tool behavior may change |
| Changing provider state/fixtures | Provider contract tests |
| Preparing deployment | Compatibility gate per version/environment |

Gradle task separation lets CI pick the right suites without rewriting test code. However, change-based skipping must be transparent: which tasks were skipped, why, and which release gates remain mandatory.

## 16. Caching, parallel execution, and test isolation

Gradle can run tasks/tests in parallel or reuse outputs. Contract suites often have side effects or environment dependencies, so configure carefully.

### 16.1. Parallel tests

If provider tests share the same database/schema or a fixed port, parallel execution can cause collisions. Ensure:

- Separate test data per test/worker.
- Random ports instead of hardcoded ones.
- Transaction/reset strategies.
- Broker/test environment isolation.
- Bounded parallel forks when fixtures are not thread-safe.

Do not disable parallelism across the entire build if only one suite has a shared resource; limit it on the specific task or tests where appropriate.

### 16.2. Build cache and up-to-date checks

Gradle can mark a task `up-to-date` when inputs/outputs have not changed. This works well for purely deterministic tests, whereas provider verification depends on Broker state, deployed pacts, credentials, or environments that can change outside file inputs. Do not declare a task cacheable/up-to-date if results must re-run based on external state Gradle does not track.

Conversely, do not force every test to always re-run by disabling caching project-wide. Identify which inputs genuinely affect outcomes and configure tasks accordingly.

### 16.3. Secrets and environment

Pact Broker tokens, database credentials, and endpoints should never be committed to `build.gradle.kts`. Pass them from the CI secret store or environment providers; avoid printing values to logs. Never put secrets into task input/output cache keys if doing so leaks information.

## 17. Example task graph for separated consumer/provider

Suppose a project uses one dedicated contract source set and tags to distinguish tests. Tasks can be structured as:

```mermaid
flowchart TD
    A[compileContractTest] --> B[contractTestClasses]
    B --> C[pactConsumerTest]
    B --> D[pactProviderTest]
    B --> E[sccProviderTest]
    C --> F[contractVerification]
    D --> F
    E --> F
    F --> G[release compatibility stage]
```

This is a conceptual task graph. In a real build, `compileContractTest` and `contractTestClasses` are source set tasks; `pactConsumerTest`, `pactProviderTest`, and `sccProviderTest` are `Test` tasks filtering classes/tags; `contractVerification` is a grouping lifecycle task.

If `sccProviderTest` uses generated outputs from another source set, add a dependency from the compile task to the plugin generation task via official API/plugin configuration. Never invent dependencies based on guessed task names.

## 18. Common Gradle mistakes when splitting suites

**Creating a task with no test classes.** `testClassesDirs` points to the wrong source set or generation did not run. Confirm the task uses the right outputs.

**Classpath missing main outputs.** Tests cannot find application classes. Add `main` outputs and appropriate runtime dependencies.

**Dependencies only in `testImplementation`.** Custom source sets do not automatically inherit all test dependencies. Extend configurations deliberately or declare them separately.

**Task not using JUnit Platform.** JUnit 5 tests are skipped or undiscovered. Configure `useJUnitPlatform`.

**Wrong tag filter.** Task succeeds while executing zero tests. CI should record test counts/reports and treat empty suites as suspicious configurations to investigate.

**`shouldRunAfter` used as a dependency.** The consumer publish task does not run yet provider verification starts anyway. Use real task dependencies or pipeline stage dependencies.

**Aggregate task runs tests twice.** An umbrella task runs the whole suite while also depending on filter tasks that re-run the same tests. Pick one orchestration model.

**Generated sources edited by hand.** The next SCC generate run overwrites them. Edit the contract/base class/plugin configuration instead.

**Provider verification runs with a fake version.** The Broker records results under the wrong application version. CI must pass the immutable provider version of the artifact under test.

**Publishing Pacts despite consumer test failure.** The publish task must run only after successful test results and use the current build's pact artifacts.

**Contract suite omitted from the release pipeline.** Local tasks exist, but deployments bypass them. Put the task or compatibility gate into the mandatory release workflow.

**Over-splitting source sets.** Build scripts become hard to read and increase configuration overhead. Split only when real classpath/source isolation is required.

## 19. Exercise: designing Gradle for `checkout` and `pricing`

A `checkout-service` repository has:

- 250 unit tests running in a few seconds.
- 8 Pact consumer tests using the `RestClient` HTTP client.
- No provider verification in `checkout` since `checkout` is a consumer.
- SCC Stub Runner tests downloading the `pricing-service` stub.
- CI must run unit tests on every commit, consumer contract tests at the integration stage, and a release gate before deployment.

A `pricing-service` repository has:

- Unit tests and repository tests.
- Pact provider verification with pacts from the Broker.
- SCC generated provider tests from contract sources.
- Stub artifacts published only when required provider tests pass.

### 19.1. Design requirements

1. Should `checkout` use tags, separate tasks, or a separate source set?
2. Should Pact consumer and SCC Stub Runner tests be split into two tasks?
3. Does `pricing` provider need separate source sets for Pact and SCC?
4. Should `check` depend on the contract suites?
5. Which tasks must the publish stub task depend on?
6. How do you prevent publishing Pacts when consumer tests fail?
7. How do you ensure provider verification runs with the right provider version?
8. If provider tests use Testcontainers, should they run on every local unit test loop?
9. If a contract task reports 0 tests with exit code 0, how is that detected?
10. When the SCC plugin generates test sources, what step must compile/test tasks run after?

### 19.2. Solution guide

| Repository | Recommendation |
|---|---|
| Checkout | A dedicated contract source set if separate dependencies/fixtures are needed; tags suffice if only filtering tests |
| Pact consumer | Task `pactConsumerTest`; runs production adapter against Pact mock server |
| SCC Stub Runner | Task `sccStubTest` or separate tag; pin stub version |
| Pricing provider | Split provider suite if dependencies/DB/fixtures differ from unit tests |
| `check` | Can run only unit/slice tests to keep feedback fast; CI release must still invoke contract gates |
| Publish stubs | Only after generated provider tests and required release gates |
| Publish Pact | Only after consumer Pact tests pass; publish exact consumer version |
| Provider version | Obtain immutable build/artifact version from CI |
| Testcontainers | Run in contract/integration stage if expensive; keep a light suite locally |
| Zero tests | Check test reports/counts and filter config; do not treat a green task as sufficient |
| SCC generation | Compiling generated tests must depend on the generation task configured by plugin/version |

Example task graph for `checkout`:

```text
test
  -> unit/slice tests

pactConsumerTest
  -> compileContractTest
  -> run Pact consumer interactions

sccStubTest
  -> compileContractTest
  -> Stub Runner tests

publishPact
  -> depends on pactConsumerTest PASS
  -> publish Pact for immutable consumer version
```

Example task graph for `pricing`:

```text
test
  -> unit/repository tests

pactProviderTest
  -> provider application + fixtures
  -> verify selected Broker pacts
  -> publish result for immutable provider version

sccProviderTest
  -> generate SCC tests
  -> compile generated tests
  -> run against provider application

publishStubs
  -> depends on required SCC generation/provider verification gates
  -> publish immutable stub artifact
```

Task names are project conventions. Plugins may provide their own task names/lifecycle; configure according to the exact SCC version in use.

## 20. Checklist before bringing Gradle contract suites into CI/CD

- [ ] Identified which tests are unit, Pact consumer, Pact provider, SCC provider, or Stub Runner.
- [ ] Chose tags when only filtering is needed, and separate source sets when classpath/isolation is needed.
- [ ] Every `Test` task uses the right test classes directories and runtime classpath.
- [ ] Custom source sets include application outputs and required dependencies.
- [ ] JUnit Platform is enabled for JUnit 5 suites.
- [ ] Tags/class filters actually discover tests; reports show expected test counts.
- [ ] Dedicated tasks have clear descriptions/groups so developers find them via `gradle tasks`.
- [ ] Aggregate tasks only orchestrate, avoiding dependency cycles or accidental duplicate runs.
- [ ] `dependsOn`, `shouldRunAfter`, `mustRunAfter`, and `finalizedBy` are properly distinguished.
- [ ] Pact publish runs only after consumer tests succeed.
- [ ] Provider verification uses the exact provider artifact/version and publishes results.
- [ ] Pact Broker tokens/secrets are fetched from the CI secret store.
- [ ] SCC generated tests are generated before compile/test per official plugin API.
- [ ] Generated sources are never edited manually.
- [ ] Stub artifacts are pinned/versioned and published after appropriate gates.
- [ ] CI archives reports separately for each `Test` task.
- [ ] Contract tasks are mandatory in the release path, even when not wired into `check`.
- [ ] Testcontainers, databases, and shared fixtures are isolated.
- [ ] Parallel execution does not cause port/data collisions.
- [ ] Verification is not cached/marked up-to-date based on external Broker state Gradle does not track.
- [ ] Change-based optimizations exist without bypassing release compatibility gates.
- [ ] Local builds have clear commands to run each suite individually.
- [ ] CI has clear commands to run all required contract verifications.

**Separating contract tests into Gradle tasks or test suites gives control over execution scope, dependencies, reports, and release gates.** Use JUnit tags when only selecting test groups; use multiple `Test` tasks when needing separate commands/reports; create source sets or JVM Test Suites when needing isolated classpaths and lifecycles. Most importantly, the task graph must ensure consumer Pact tests, provider verification, and SCC generated tests actually run at the right stage with the exact application/stub versions. A green task that runs no tests, publishes no evidence, or is omitted from the release pipeline provides no guarantee of contract compatibility.
