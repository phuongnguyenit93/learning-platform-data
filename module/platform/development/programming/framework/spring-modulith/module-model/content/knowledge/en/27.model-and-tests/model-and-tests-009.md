# Model and Tests

## Keeping Architecture Tests Stable in CI

Architecture tests are only valuable when they produce consistent results on developer machines and in CI. With Spring Modulith, you can turn rules governing module boundaries, public APIs, and dependencies into an automated test using `ApplicationModules.verify()`. Because this test analyzes application structure, it should be designed to be independent of databases, environment configuration, and Spring application context state.

A stable pipeline needs to clearly identify the application's root package, use reproducible dependency versions, run the same verification command on every pull request, and treat violations as failures requiring review in the code change.

### 1. Creating a module structure test

Suppose the application has its startup class in the root package:

```text
com.acme
├── Application.java
├── orders
│   ├── OrderService.java
│   └── internal
├── inventory
│   ├── InventoryApi.java
│   └── internal
└── customers
```

Add a test class calling `ApplicationModules.of(Application.class).verify()`:

```java
package com.acme;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModularityTests {

    @Test
    void verifiesApplicationModuleStructure() {
        ApplicationModules.of(Application.class).verify();
    }
}
```

`Application.class` serves as the starting point for Spring Modulith to identify the application package and analyze application modules. Using the same root class across every environment ensures the verification scope does not change based on working directory, profile, or CI runner.

`verify()` checks the architectural rules known to the Spring Modulith model, including:

- Application modules do not form dependency cycles.
- A module only accesses another module's public API, through the root package or an exposed named interface.
- Dependencies adhere to the `allowedDependencies` list if the module declares that restriction.
- Dependency types recognized by Spring Modulith from source code, including relationships arising through event listeners, are included in the verification process.

When a violation occurs, `verify()` throws an exception containing details of the invalid dependencies. JUnit treats that exception as a test failure, causing the test task to fail so CI can block the pull request.

### 2. Keeping architecture tests environment-independent

`ApplicationModules.of(…)` constructs the model from source types and metadata. A standard structural test does not need to start a Spring `ApplicationContext`. Therefore, avoid attaching runtime dependencies to this test.

A stable test typically exhibits these characteristics:

| Decision | Stable approach | Reason |
|---|---|---|
| Starting point | Pass a fixed `@SpringBootApplication` class | Analyzed package scope stays identical across environments |
| Test input | Use metadata and source code structure | Does not rely on external data or test execution order |
| Spring profiles | Do not select modules based on CI profiles | The static model is not the outcome of profile-based context initialization |
| Databases and external services | Do not connect to databases, brokers, or HTTP services in structural tests | Reduces environment-induced failures and keeps tests fast |
| Outcome | Let violations fail the test | CI can accurately catch changes breaking rules |

For example, avoid writing an architecture test that runs only when an environment variable is set:

```java
// Avoid: the same commit may be verified differently
// depending on the runner machine's environment variables.
@Test
@EnabledIfSystemProperty(named = "RUN_ARCHITECTURE_CHECKS", matches = "true")
void verifiesModulesOnlyWhenEnabled() {
    ApplicationModules.of(Application.class).verify();
}
```

Instead, run this test in the default test suite. If you need to test bean initialization, transactions, or event integration behavior, create a separate integration test. Separating the two goals prevents architectural violations from being masked by an external service being temporarily unavailable.

### 3. Managing reproducible dependencies and versions

Tests must use a Spring Modulith version compatible with Spring Boot and the project's other libraries. Manage versions centrally using the Spring Modulith BOM or the project's dependency management mechanism. Avoid dynamic versions such as `+` or `latest.release`, because two builds might resolve different library sets.

Example Gradle dependencies when versions are managed by a BOM:

```kotlin
dependencies {
    testImplementation("org.springframework.modulith:spring-modulith-core")
    testImplementation("org.junit.jupiter:junit-jupiter")
}
```

If the project uses Spring Boot dependency management, configure the Spring Modulith BOM according to the guide for the Spring Boot version in use. Do not declare an arbitrary Spring Modulith version solely in the test source set.

Ensure the Gradle Wrapper or Maven Wrapper is committed with the project. The wrapper pins the build tool version so local runs and CI execute the exact same Gradle or Maven version. The Java toolchain should also be declared explicitly, matching the JDK version on CI.

Elements that should be pinned in the repository include:

- Compatible Spring Boot and Spring Modulith versions.
- JDK version or Java toolchain.
- Gradle/Maven version via wrapper.
- Dependency locks or dependency management rules if the project needs strict control over library resolution.
- Test task configuration to use the JUnit Platform when the project uses JUnit 5.

Example Gradle configuration:

```kotlin
tasks.test {
    useJUnitPlatform()
}
```

When versions are pinned, an architectural change is less likely to be confused with differences from toolchains or newly resolved dependencies.

### 4. Running architecture tests in CI

Place `ModularityTests` in the standard test source set so the `test` command runs it alongside unit tests. With the Gradle Wrapper, the basic check command is:

```bash
./gradlew test
```

If you want to run only the architecture test when investigating a failure:

```bash
./gradlew test --tests "com.acme.ModularityTests"
```

A minimal GitHub Actions workflow can run the same command on every pull request:

```yaml
name: Build and architecture tests

on:
  pull_request:
  push:
    branches: [ main ]

jobs:
  test:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4

      - uses: actions/setup-java@v4
        with:
          distribution: temurin
          java-version: '21'

      - uses: gradle/actions/setup-gradle@v4

      - name: Run tests
        run: ./gradlew test
```

Adjust the JDK to match the project's Java toolchain. For environments requiring strict supply-chain controls, pin GitHub Actions to audited commit SHAs. You can use the Maven Wrapper instead of the Gradle Wrapper if the project uses Maven; the key point is that CI executes the exact committed wrapper.

Make this job a required status check in branch protection rules. That way, a pull request cannot be merged if the architecture test fails or has not run.

### 5. Separating structural verification from module integration tests

Spring Modulith provides multiple levels of verification. Do not use a heavy integration test as a substitute for structural verification.

| Check type | Tool | Goal | Runtime dependencies |
|---|---|---|---|
| Structural check | `ApplicationModules.verify()` | Boundaries, APIs, dependency cycles, and dependency rules | No application context startup required |
| Module check | `@ApplicationModuleTest` | Bean behavior and interactions within a single module | Starts a Spring context per chosen bootstrap mode |
| Full-application integration check | `@SpringBootTest` | Interactions across multiple components and runtime configuration | May require databases, brokers, or supporting services |

Keep structural checks small and fast:

```java
class ModularityTests {

    @Test
    void verifiesApplicationModuleStructure() {
        ApplicationModules.of(Application.class).verify();
    }
}
```

A module integration test can verify `orders` behavior within module scope:

```java
package com.acme.orders;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.test.ApplicationModuleTest;

@ApplicationModuleTest
class OrdersModuleTests {

    @Test
    void loadsOrdersModule() {
        // Add assertions for orders module behavior.
    }
}
```

`@ApplicationModuleTest` starts a Spring context according to the configured module scope and bootstrap mode. If a test needs dependencies outside the module, explicitly declare how those dependencies enter the context or pick the appropriate bootstrap mode. Avoid turning a structural test into a database-dependent test just to verify a package rule.

### 6. Handling architectural violations intentionally

When a test fails, do not disable the test, catch and ignore the exception, or add conditions so CI always stays green. Inspect the reported dependencies, determine which module is accessing which component, and fix the design or declare the proper contract.

For example, if `orders` needs to call an API in `inventory`, place the required interface in `inventory`'s public package. If the API is organized in its own package, mark a named interface so Spring Modulith recognizes it accurately. If a dependency between two modules is part of an approved design, declare it in `allowedDependencies` on the consuming module and consider whether that contract should be exposed via a named interface.

When a dependency cycle appears, review dependency directions and business responsibilities. For asynchronous communication, you can move to publishing domain events and handling them via listeners if appropriate for the domain. Keep in mind that listeners also create dependency relationships that Spring Modulith can detect; events do not eliminate all architectural relationships.

Every architectural exception should be expressed via clear configuration or API, with documented reasoning and reviewed alongside the change. Do not create a blanket ignore list in tests because doing so defeats the purpose of a required status check.

### 7. Diagnosing CI failures and reproducing locally

When CI reports an architecture test failure, follow these steps in order:

1. Run the exact CI wrapper command locally with the same JDK and build profile.
2. Read the list of violating dependencies reported by `verify()`.
3. Inspect the package of the accessed type, the API package, and the named interfaces of the target module.
4. Check `allowedDependencies` if the module restricts its dependencies.
5. Fix the dependency relationship or update the module contract, then re-run the test.

If local runs pass while CI fails, compare the JDK version, wrapper, dependency lock, commit being built, and compiled source sets. Also check whether CI runs a different profile or task than local execution. For errors suspected to stem from stale build outputs, re-run from a clean state with the wrapper—such as `./gradlew clean test`—after confirming the issue is reproducible.

Do not rely solely on a single passing local run. Required checks must run against the exact commit proposed for merge and preserve test logs so reviewers can inspect the cause of any failure.

### 8. Checklist for a stable pipeline

- [ ] A `ModularityTests` test calls `ApplicationModules.of(Application.class).verify()`.
- [ ] The root application class is specified explicitly and consistently.
- [ ] Structural tests do not require databases, brokers, or optional environment variables.
- [ ] Spring Modulith, Spring Boot, JDK, and build tool versions are managed consistently.
- [ ] CI executes the repository wrapper on pull requests.
- [ ] The architecture test is a required status check.
- [ ] Violations are resolved through design changes or intentional dependency declarations.
- [ ] Module integration tests are organized separately from structural verification.

When maintained this way, architecture tests become a routine part of the pull request lifecycle. Teams catch dependency cycles, internal API accesses, and out-of-contract dependencies early, while CI outcomes remain reproducible and free from unrelated runtime service flakiness.

### References

- [Spring Modulith — Verifying Application Module Structure](https://docs.spring.io/spring-modulith/reference/verification.html)
- [Spring Modulith — Testing Application Modules](https://docs.spring.io/spring-modulith/reference/testing.html)
- [Spring Modulith — Fundamentals](https://docs.spring.io/spring-modulith/reference/fundamentals.html)
- [Spring Boot — Build Systems and Dependency Management](https://docs.spring.io/spring-boot/reference/using/build-systems.html)
- [GitHub Actions — Building and testing Java with Gradle](https://docs.github.com/en/actions/automating-builds-and-tests/building-and-testing-java-with-gradle)
