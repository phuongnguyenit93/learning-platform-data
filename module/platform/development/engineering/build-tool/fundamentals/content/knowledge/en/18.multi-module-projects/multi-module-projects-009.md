# Which Verification Scope Does Changing One Module Affect?

In a multi-module Java project, a change often begins in a single module, yet its impact can spread to other modules. If `app` uses `domain`'s API, a change in `domain` can prevent `app` from compiling or cause it to behave incorrectly even though `app`'s source code was untouched. Conversely, modifying only an internal detail that does not affect `domain`'s contract may require a smaller verification scope.

Therefore, after each change you need to determine the **change impact scope** and select the corresponding verification steps. Running tests only in the edited module can miss failures in consumers. Running the entire build for every change can waste time and slow down feedback. The goal is to verify all relationships that could be affected, based on the dependency graph, the type of change, and the risk level.

## 1. Changed Modules and Consuming Modules

A module typically provides a slice of functionality or an API to other modules. A module that uses it is called a consumer. These relationships form a dependency graph.

For example:

```text
                 :app
                   |
                   v
               :service
                   |
                   v
                :domain
                   ^
                   |
             :batch-worker
```

In the diagram, `:service` and `:batch-worker` depend on `:domain`; `:app` depends on `:service`. If `:domain` changes, the direct consumers are `:service` and `:batch-worker`. The transitive consumer is `:app`, because it depends on `:service`, which in turn depends on `:domain`.

When a module changes, look along the reverse direction of dependencies to find modules that may be impacted:

- **Dependency/prerequisite:** a module used by the module under consideration.
- **Direct dependent:** a module that directly depends on the module under consideration.
- **Transitive dependent:** a module that depends through one or more intermediate modules.
- **Affected set:** the set of modules, tasks, and tests to review because the change may affect them.

Not every dependent is guaranteed to break. The dependency graph helps identify the relevant region; the kind of change and API contracts determine how deeply you need to verify.

## 2. Why Testing Only the Edited Module May Not Be Enough

Suppose `domain` has a class:

```java
package com.example.domain;

public class Order {
    public String getNumber() {
        return "A-100";
    }
}
```

`service` uses that API:

```java
package com.example.service;

import com.example.domain.Order;

public class OrderService {
    public String displayNumber(Order order) {
        return order.getNumber();
    }
}
```

If `getNumber()` is renamed to `number()` in `domain` without keeping the old method, tests inside `domain` can still pass. Yet `service` no longer compiles because it still calls `getNumber()`.

This is a failure at the boundary between modules. To catch it, you must compile at least the affected consumers, then run their relevant tests.

Another scenario: the API still compiles, yet its semantics change. `getNumber()` previously returned a normalized order code; after the change it returns an unnormalized value. The consumer may still compile, while business logic or integration tests fail. Thus, verification is not just compilation; behavior must also be considered.

## 3. Classifying the Change Before Choosing Verification Scope

The type of change is a key factor in estimating the affected area.

| Change Type | Example | Scope to Consider |
|---|---|---|
| Internal implementation change | Optimizing a private algorithm, adjusting conditions inside a method | Tests of the changed module; consumer tests according to behavioral risk |
| Public API change | Renaming a method, changing parameter types, return types, or visibility | Compiling and testing direct/transitive consumers that use the API |
| API semantic change | Keeping signature while changing calculation rules or thrown errors | Module unit tests, consumer tests, relevant contract/integration tests |
| Dependency change | Upgrading a library version or changing scope | Compiling/testing modules using the dependency and consumers affected by API/metadata |
| Resource/configuration change | Renaming files, config keys, schemas, or templates | Testing places reading the resource, deployment modules, and integration tests |
| Generated code change | Modifying schemas, generators, or annotation processors | Generator tasks, compiling generated sources, and consumers of the generated API |
| Test/build logic change | Editing test framework, convention plugins, tasks, or compiler options | Modules subject to that configuration; possibly the entire build |
| Shared contract change | REST schema, event, database migration, or message format | Producers, consumers, integration/contract tests, and related deployments |

A single change can belong to multiple categories. For example, changing a BOM version is both a dependency change and potentially a change to public APIs exposed by library modules.

## 4. Distinguishing Implementation Details from Public APIs

Not every change inside a module carries the same impact.

### Implementation Detail Change

For example:

```java
public class PriceCalculator {
    public Money calculate(Order order) {
        return applyDiscount(order);
    }

    private Money applyDiscount(Order order) {
        // Internal algorithm change here.
        return order.total();
    }
}
```

If only `applyDiscount` is modified without altering the signature or contract of `calculate`, consumers may not need recompilation for API compatibility. However, consumer behavior could change, so test the module and consumers relying on that result at an appropriate level.

### Public API Change

If the signature changes:

```java
// Before
public Money calculate(Order order)

// After
public CalculationResult calculate(Order order, PricingContext context)
```

consumers may require source code updates. The verification scope must cover modules calling this API, both directly and transitively if the API passes through intermediate layers.

### Public APIs Can Be Exposed Through Dependencies

With Gradle `java-library`, `api` and `implementation` express which dependencies belong to the library's compile API. If a type from a dependency appears in a public signature, consumers may need that dependency on their compile classpath.

For example:

```groovy
plugins {
    id 'java-library'
}

dependencies {
    api 'com.google.guava:guava:33.3.1-jre'
    implementation 'com.fasterxml.jackson.core:jackson-databind:2.17.2'
}
```

If the public API returns Guava's `ImmutableList`, Guava is part of the compile API and may need to be declared with `api`. If Jackson is used only internally in the implementation, it can stay in `implementation`.

When dependency scopes or exposed types change, a consumer's compile classpath can change even if the consumer's source code was untouched. Therefore, build metadata changes must also be included in impact analysis.

## 5. Building the Impact Scope from the Dependency Graph

Before running verification, determine:

1. Which module was modified directly?
2. Which modules does that module depend on?
3. Which modules depend directly on it?
4. Are there transitive consumers receiving its API or behavior through intermediate modules?
5. Was any shared build logic, plugin, resource, or contract modified?
6. Do any external systems or deployment modules consume this artifact?

Example dependency graph:

```text
                 :web-app
                    |
                    v
                 :orders
                 /     \
                v       v
           :domain   :persistence
                ^       ^
                 \     /
                :batch
```

If `:domain` changes, `:orders` and `:batch` are direct consumers. `:web-app` is a transitive consumer via `:orders`. `:persistence` may not depend on `:domain` in the diagram, yet if both share an external schema or contract, that relationship still needs attention.

The dependency graph only describes declared build relationships. It does not automatically discover runtime relationships through databases, message brokers, config files, or external systems. Developers must supplement it with knowledge of system architecture and contracts.

## 6. Verification Scope by Layers

Verification can be organized into layers from nearest to farthest.

### Layer 1: Verifying the Changed Module

- Compile main source code.
- Run unit tests.
- Check relevant resources and generated sources.
- Run static analysis or module-specific checks if required.

This is the baseline scope for most changes.

### Layer 2: Verifying Direct Consumers

Compile directly dependent modules to catch signature, classpath, resource, or dependency metadata errors. If API behavior changed, run tests of those consumers.

### Layer 3: Verifying Transitive Consumers

If public APIs or behavior pass through multiple layers, extend verification to transitively dependent modules. Not every small implementation change requires running every transitive consumer, but shared contract or API changes usually call for a broader scope.

### Layer 4: Integration and System Verification

Run integration tests, contract tests, end-to-end tests, or smoke tests covering paths that exercise the changed functionality. This layer is especially important when changes affect databases, HTTP APIs, events, message schemas, or deployment configuration.

### Layer 5: Full Build or Release Verification

Applies when changing shared build logic, toolchains, plugins, dependency platforms/BOMs, repository configuration, packaging, or broad contracts. This may require a full build, the entire test suite, package verification, and checks on final artifacts.

```text
Changed module
      |
      v
Compile + unit tests
      |
      v
Direct consumers
      |
      v
Transitive consumers
      |
      v
Integration / contract / E2E
      |
      v
Full build / release verification
```

Not every change needs to pass through every layer. Choose where to stop based on impacted contracts and risk level.

## 7. Selecting Verification Scope by Change Type

The following table suggests a planning baseline; adapt it to the actual architecture.

| Change | Edited module | Direct consumers | Transitive consumers | Integration/Full build |
|---|---|---|---|---|
| Edit private method, keep contract | Compile + unit tests | Based on behavioral risk | Usually selective | If logic is critical or has side effects |
| Change public method signature | Compile + unit tests | Compile + tests | Compile/test along API path | Usually needs relevant integration tests |
| Change public method semantics | Unit + contract tests | Behavioral tests | Tests along affected paths | Should run suitable integration/E2E tests |
| Add implementation-only dependency | Compile + tests | Runtime check if dependency affects behavior | Per actual graph | When runtime/packaging changes |
| Change `api` dependency or public type | Compile + tests | Compile + tests | Along propagated API | Usually integration verification |
| Change resource key or schema | Resource tests | Consumers reading resource | Transitive consumers | Should run integration tests |
| Edit shared convention plugin | Modules applying plugin | All modules using convention | Depends on applied plugins | Usually needs representative or full build |
| Upgrade shared BOM/platform | Modules using dependencies | Consumers of affected APIs | Per graph | Usually needs full verification |
| Edit database migration | Migration module | Data access modules | Related services | Needs integration tests against matching database |

## 8. Verifying in a Gradle Multi-Project Build

Gradle represents project dependencies in its build model. Example `settings.gradle`:

```groovy
rootProject.name = 'commerce'
include 'domain', 'service', 'app'
```

`service/build.gradle`:

```groovy
dependencies {
    implementation project(':domain')
}
```

`app/build.gradle`:

```groovy
dependencies {
    implementation project(':service')
}
```

The relationships are:

```text
:app -> :service -> :domain
```

### Running Verification for the Changed Module

```bash
./gradlew :domain:check
```

The `check` task of project `:domain` typically aggregates checks registered by applied plugins, including tests if standard Java configuration is used. It can also run `:domain`'s required prerequisite tasks.

### Running Compilation/Tests of Consumers

```bash
./gradlew :service:compileJava :service:test
./gradlew :app:compileJava :app:test
```

These commands check the direct consumer and the next consumer in the example. You can combine tasks in one invocation:

```bash
./gradlew :domain:check :service:check :app:check
```

This tells Gradle to run the `check` tasks of the three selected projects. Gradle resolves prerequisites according to the task graph.

### An Important Point: Dependency Tasks Do Not Automatically Run Consumers

When running:

```bash
./gradlew :domain:build
```

Gradle builds `:domain` and its required dependencies. This command does not automatically run `:service:test` or `:app:test` just because those projects depend on `:domain`.

Project dependency relationships primarily state that a consumer needs a producer's artifact. The task graph is constructed from the requested tasks and their prerequisites; it does not automatically expand outward to all reverse-dependent projects. Therefore, to verify consumers, you must explicitly request consumer tasks or use a workflow/CI step that identifies affected projects.

### Viewing Dependencies of a Configuration

```bash
./gradlew :service:dependencies --configuration compileClasspath
```

This command shows which dependencies `:service` receives on its compile classpath. To see where a specific dependency comes from:

```bash
./gradlew :service:dependencyInsight \
  --dependency domain \
  --configuration compileClasspath
```

For project dependencies, the output helps trace the dependency path and selected variant/version in the Gradle model. Exact configuration names may vary depending on plugins and project types.

### Inspecting the Task Graph Before Running

```bash
./gradlew :domain:check :service:check :app:check --dry-run
```

`--dry-run` displays the tasks that would be considered without executing their actions. This is a quick way to check the scope of tasks added to the graph. It does not prove tests will pass and does not automatically discover every affected consumer.

## 9. Verifying in a Maven Multi-Module Reactor

The Maven reactor manages modules declared in the root POM and orders builds according to relationships between them.

Example root `pom.xml`:

```xml
<packaging>pom</packaging>

<modules>
    <module>domain</module>
    <module>service</module>
    <module>app</module>
</modules>
```

`service` declares a dependency on `domain`, and `app` declares a dependency on `service`.

### Selecting Modules with `-pl`

```bash
mvn -pl domain test
```

`-pl` (*projects list*) selects projects/modules to build in the reactor. This command tells Maven to run the `test` goal for the selected module, though if the module needs a reactor artifact not yet built or installed, you may need an additional option to include prerequisites.

### Adding Dependency Modules with `-am`

```bash
mvn -pl domain -am verify
```

`-am` (*also make*) tells Maven to include projects that the selected module depends on in the reactor build. This expands toward dependencies/prerequisites.

### Adding Dependent Modules with `-amd`

```bash
mvn -pl domain -amd verify
```

`-amd` (*also make dependents*) tells Maven to include projects that depend on the selected module in the reactor build. This expands toward consumers.

### Combining Dependencies and Dependents

```bash
mvn -pl domain -am -amd verify
```

Combining both options expands the reactor to relevant prerequisites and dependents. The final scope depends on the selected module, reactor relationships, and Maven configuration. Inspect the reactor log to confirm which projects were actually included in the build.

For an API change in `domain`, `-amd` is especially useful because it verifies consuming modules. If those modules need other prerequisites in the reactor, add `-am` so Maven has all required inputs.

## 10. Distinguishing the Dependency Graph from the Test Dependency Graph

A module may depend on `domain` at compile/runtime without every test in `domain` automatically running when testing consumers.

For example:

```text
:app:test
   |
   +--> needs artifact from :service
             |
             +--> needs artifact from :domain
```

When running `:app:test`, Gradle needs the appropriate prerequisite artifacts. That does not mean `:domain:test` or `:service:test` necessarily runs. Each project's test task is a separate task and runs only when included in the task graph.

Therefore, to run unit tests across the whole chain, request them explicitly:

```bash
./gradlew :domain:test :service:test :app:test
```

Maven `verify` on a reactor runs the lifecycle for the modules included in the reactor, so you must select the right module set using `-pl`, `-am`, and `-amd`.

## 11. Public API Changes Require Broader Verification Than Internal Implementation Details

Consider an example where `domain` changes an API:

```java
// Old version
public Order findById(String id)

// New version
public Optional<Order> findById(OrderId id)
```

Potential impacts:

- `service` fails to compile because it passes `String` instead of `OrderId`.
- `service` compiles after updating, yet handles missing orders differently than before.
- `app` may not call `domain` directly, yet is affected through changes in `service`.
- Test fixtures, mocks, or test data builders using the old signature need updating.
- Other modules in the repository may use the API through test dependencies or plugins not obvious from the main compile graph.

Therefore, a public API change should trigger:

1. Compiling the module providing the API.
2. Compiling direct consumers.
3. Compiling transitive consumers on affected API paths.
4. Running unit tests of related modules.
5. Running contract/integration tests for business flows using the API.
6. Confirming published or packaged artifacts have correct metadata/APIs.

If the API is used by projects outside the repository, consider compatibility tests or checking representative consumers; the internal dependency graph cannot list external consumers.

## 12. Internal Implementation Changes May Need a Narrower Scope

Suppose you only optimize a private method in `domain` without changing public signatures, persistence data, or contract-defined results. The baseline scope may include:

- Compiling `domain`.
- Running unit tests of `domain`.
- Running tests of key consumers if the new logic could affect behavior.
- Running integration tests if the change touches I/O, transactions, concurrency, or significant performance characteristics.

Do not assume every `private` change is safe. A private algorithm can alter public outputs, stored data, processing order, or timing. Verification scope should be based on impacted behavior, not just the `private` modifier.

## 13. Resource and Configuration Changes Can Affect Consumer Runtime

Not every change shows up in the Java public API.

For example, `domain` supplies a schema or configuration file:

```text
domain/src/main/resources/
└── order-statuses.json
```

`service` reads the file by a fixed path. If it is renamed to `statuses.json`, `service` can still compile while failing at runtime because the resource is missing.

Changes to watch out for:

- Renaming or moving resources.
- Changing keys in `application.yml` or properties files.
- Changing JSON/XML/Avro/Protobuf schemas.
- Changing templates, message bundles, or SQL migration files.
- Changing default values or configuration resolution rules.

Verification scope should include modules reading the resource, modules packaging the resource, runtime consumers, and corresponding integration tests. Compile-only checks are not enough to catch these issues.

## 14. Generated Source and Annotation Processor Changes

A module can generate source code from schemas or annotation processors. Changing generator inputs can alter the generated API.

```text
schema / annotations
        |
        v
    generator task
        |
        v
generated Java source
        |
        v
     compile module
        |
        v
   downstream consumers
```

If the generator renames methods or data types in generated code, consumers can break even though hand-written Java files did not change.

Verification scope should include:

- Running the code generation task.
- Checking that outputs are updated and no orphaned old files remain.
- Compiling the module containing generated code.
- Compiling/testing consumers using the generated API.
- Running integration/contract tests if the schema is a boundary between components.

If only the generator's implementation changed without changing its output, still test the generator and a few representative builds to confirm stability.

## 15. Dependency or Platform Version Changes

Upgrading a library in a module can impact:

- The compile API exposed by the module.
- Runtime behavior.
- Transitive dependencies and selected versions.
- Service providers, reflection, or serialization.
- Packaging and artifact size.
- Other modules using the same platform/BOM.

If the change is confined to one module, inspect the compile/runtime classpaths of that module and related consumers. If changing a root BOM/platform or shared platform module, the scope can extend to every module importing that platform.

Gradle:

```bash
./gradlew :service:dependencies --configuration compileClasspath
./gradlew :service:dependencies --configuration runtimeClasspath
```

Maven:

```bash
mvn -pl service dependency:tree
```

After upgrading versions, run module and consumer tests and inspect the dependency graph to catch version conflicts or evicted dependencies.

## 16. Shared Build Logic Changes Can Affect the Entire Build

A change in the root build, `buildSrc`, an included build, or a convention plugin can affect many modules even without editing their source code.

For example:

- Changing compiler arguments or Java toolchain.
- Changing test framework or test task configuration.
- Changing repositories or dependency resolution rules.
- Changing JAR/WAR packaging behavior.
- Editing a convention plugin applied by many modules.
- Upgrading the Gradle wrapper or shared Maven plugin versions.
- Changing annotation processor or generated source configuration.

In these cases, the affected set is determined by the projects applying that logic, not merely the project containing the build logic file. If a convention plugin is used by all Java modules, verify a representative subset or all impacted modules depending on risk.

## 17. Contracts Outside the Dependency Graph

A module may have no direct project dependency on a consumer yet still exchange data through:

- REST/HTTP APIs.
- Message queues or event streams.
- Database schemas.
- File exchanges or object storage.
- Shared caches or protocols.
- Scheduled batch jobs and downstream systems.

For instance, the `orders` module renames the `orderNumber` field to `reference` in a JSON response. Another service in the repository may not be declared as a Gradle project dependency because it runs as an independent deployment. The dependency graph will not detect that relationship.

For contract changes, verification scope must rely on architectural producer/consumer lists, schema registries, API contracts, or deployment maps. Check backward compatibility, phased rollout safety, and running consumer versions.

One way to reduce risk is using contract tests to confirm providers still satisfy consumer expectations, and consumer-driven contract tests when systems have multiple independent integrators.

## 18. Verification Scope by Risk Level

Not every change of the same type carries the same risk. You can classify them:

| Risk Level | Indicators | Suggested Scope |
|---|---|---|
| Low | Internal refactoring, no behavioral or dependency change | Compile and unit tests of changed module |
| Medium | Implementation change affecting results, resources, or internal dependencies | Changed module, key direct consumers, relevant integration tests |
| High | Public API, schema, database, event, or shared dependency change | Direct/transitive consumers, contract/integration tests, and appropriate full build |
| Very High | Global build logic, toolchain, release plugin, or shared platform change | All affected projects, clean/CI builds, and representative release verification |

This is a planning guideline, not an automated label. A private method handling money or security validation can carry high risk despite a small code diff. Conversely, a documentation edit may require no test runs at all.

## 19. Do Not Confuse Incremental Builds with Verification Scope

Gradle and Maven can skip certain work when inputs have not changed or results are restored from cache. That saves time, but it does not determine which consumers need to be verified.

**Incremental builds** answer the question: which tasks need to re-execute based on inputs/outputs and build state.

**Change impact analysis** answers the question: which modules, contracts, and behaviors could be affected by a change.

**Test selection** answers the question: which tests need to run to provide adequate evidence.

These three concepts work together, not as replacements for each other. A task can be marked `UP-TO-DATE` while consumer tests still need to run because the behavior those tests verify may be affected. Conversely, a full build may run many tasks without proving every external integration test was executed.

## 20. Designing CI Around Change Scope

CI can use changed files, the dependency graph, and module metadata to pick appropriate jobs. A pipeline can be structured in tiers:

```text
Pull request
    |
    v
Identify changed modules/files
    |
    v
Classify changes and find dependents
    |
    v
Compile + unit test relevant modules
    |
    v
Compile/test affected consumers
    |
    v
Contract/integration tests by risk
    |
    v
Full verification on main branch or release
```

Several principles:

- If you cannot determine the affected set with certainty, broaden the scope rather than skipping potentially affected consumers.
- Changes to shared build logic or version platforms usually require a wide scope.
- Keep periodic or main-branch full verification to catch defects missed by selective testing.
- Record which modules and tests were selected so reviewers know what CI verified.
- Do not treat a passing selective job as proof that the entire system was tested.

## 21. Example: Editing `domain` in a Gradle Build

Suppose the build has:

```text
commerce/
├── settings.gradle
├── domain/
├── service/
├── batch-worker/
└── web-app/
```

Dependencies:

```text
web-app -> service -> domain
batch-worker -> domain
```

### Case A: Editing a Private Method in `domain`

Minimum run:

```bash
./gradlew :domain:check
```

If the method affects logic used by `service` and `batch-worker`, add tests for those two consumers:

```bash
./gradlew :service:test :batch-worker:test
```

If the logic flows through endpoints in `web-app`, additionally run integration tests or relevant tests in `web-app`.

### Case B: Changing the Public API of `domain`

Run:

```bash
./gradlew :domain:check \
  :service:compileJava :service:test \
  :batch-worker:compileJava :batch-worker:test \
  :web-app:compileJava :web-app:test
```

This command requests compilation/testing of known direct and transitive consumers in the diagram. If there are separate integration test tasks, invoke those as well.

### Case C: Editing a Convention Plugin Applied to All Java Modules

Do not run only `:domain:check`. Identify every project applying the convention plugin and run representative checks or the full build, for example:

```bash
./gradlew check
```

If the root's `check` does not aggregate projects the way the project expects, verify the root configuration or invoke tasks per project. The actual task graph is the proof of the executed scope.

## 22. Example: Editing `domain` in a Maven Reactor

Suppose the reactor has `domain`, `service`, `batch-worker`, and `web-app`.

Run the changed module with its prerequisites:

```bash
mvn -pl domain -am verify
```

Run the changed module with its dependents:

```bash
mvn -pl domain -amd verify
```

Combine both dependencies and dependents:

```bash
mvn -pl domain -am -amd verify
```

Maven builds the selected projects in reactor order. Check the logs to confirm which modules were included and which goals ran. If you only want compile or test instead of the full `verify` lifecycle, choose the goal matching the required verification level.

If a consumer module is not in the same reactor, Maven cannot include it automatically with `-amd`. Build the consumer repository separately or use a cross-repository pipeline.

## 23. Steps to Plan Verification for a Change

A practical workflow:

1. **Read the diff scope.** Identify which sources, resources, tests, build scripts, schemas, and dependencies changed.
2. **Identify impacted contracts.** Public API, events, database, resource paths, configuration keys, or build conventions?
3. **Find consumers.** Use Gradle/Maven dependency graphs and architectural knowledge to list direct/transitive consumers.
4. **Classify risk.** Assess impact on compilation, runtime, data, and deployment.
5. **Select verification layers.** Module unit tests, consumer compile/tests, integration/contract tests, or full build.
6. **Run close verification first.** Start with the changed module, then expand to consumers and integration.
7. **Inspect the task graph/logs.** Confirm the required tasks were genuinely included and executed or validly cached.
8. **Record evidence.** Save commands, modules, test reports, commits, and results.
9. **State limitations explicitly.** If a consumer or integration environment could not be run, clearly note what remains unverified.

## 24. Common Misconceptions

| Misconception | Accurate Understanding |
|---|---|
| Only test whichever module was edited | Consumers can be impacted by the edited module's API, behavior, resources, or metadata. |
| Gradle automatically runs every project that depends on the built project | Gradle runs requested tasks and prerequisites; consumer tasks must be requested explicitly. |
| `:domain:build` verifies the entire application | It builds `domain` and its prerequisites, without automatically testing every dependent. |
| Every `private` change is low risk | Private implementations can change public behavior, persisted data, or timing. |
| Consumer compiling successfully means behavior is right | Behavioral tests and integration/contract tests are needed when semantics change. |
| The dependency graph shows every system relationship | Database, HTTP, messaging, and deployment relationships may sit outside the build graph. |
| Maven `-am` and `-amd` are the same | `-am` adds prerequisites; `-amd` adds dependents. |
| Incremental builds automatically pick all needed tests | Incremental task execution does not replace change impact analysis or test selection. |
| Running a full build once proves every environment works | Matching toolchains, configurations, and deployment environments must be checked. |

## 25. Checklist for Determining Verification Scope

Before concluding a change is verified, check:

- Which modules and files changed?
- Is the change implementation, public API, resource, dependency, generated code, or build logic?
- Which modules are direct consumers?
- Are there transitive consumers or consumers outside the repository?
- Are any database, HTTP, event, or message contracts affected?
- Has consumer compilation been checked?
- Which unit tests and integration/contract tests need to run?
- Do any modules use a shared convention plugin, BOM, or toolchain that just changed?
- Does the actual task graph / reactor include the modules needing verification?
- Which reports/logs prove the steps ran?
- What remains unverified and why?

## 26. Team Practice Principles

Verification scope should be determined from the relationship between the change and the components that consume it. For a narrow implementation change, checking the module and affected behaviors may suffice. For public API, dependency metadata, resource contract, or schema changes, expand to direct and transitive consumers. For shared build logic or version platform changes, the scope is usually much wider and may require full verification.

The dependency graph provides a starting point for finding related modules, while runtime architecture and external contracts must also be considered. Gradle and Maven provide commands to select modules and expand scope along dependencies/dependents; developers must understand each tool's expansion direction and verify which tasks actually executed.

A good verification report states clearly which changes were checked, which modules/tests ran, and what remains out of scope. That helps reviewers assess risk based on evidence while keeping build time proportional to the change's impact.
