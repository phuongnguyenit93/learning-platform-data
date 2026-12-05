# Troubleshooting

## Runtime verification fails while test verification does not run

A Spring Boot application may fail to start because Spring Modulith detects an architectural violation, while the team does not see the `ApplicationModules.verify()` test running in CI results. Both can happen together because **runtime verification and test verification are triggered at different times and by different mechanisms**.

Runtime verification is enabled inside the application via runtime support and its configuration. Test verification runs only when a test is discovered and executed by the build tool. Thus, an application startup error does not prove that the JUnit test ran; conversely, not seeing the test in logs does not mean runtime verification is off.

### 1. Distinguish the two mechanisms before investigating

Spring Modulith can verify the application module model in two ways:

| Mechanism | How it is triggered | When | Goal |
|---|---|---|---|
| Runtime verification | `spring-modulith-runtime` present and `spring.modulith.runtime.verification-enabled` enabled | During application startup | Prevent the application from starting with a rule-violating module structure |
| Test verification | A test calls `ApplicationModules.of(Application.class).verify()` | When JUnit runs tests | Catch violations during builds and pull requests |

Runtime verification does not automatically generate a JUnit test. Nor does test verification automatically enable the runtime verifier in the application context. If the team configures only one of the two mechanisms, results from the other will not appear at all.

For example, runtime configuration:

```yaml
spring:
  modulith:
    runtime:
      verification-enabled: true
```

To activate the runtime verifier, the application needs `spring-modulith-runtime` on the runtime classpath:

```kotlin
dependencies {
    runtimeOnly("org.springframework.modulith:spring-modulith-runtime")
}
```

Meanwhile, test verification requires a real test method executed by JUnit:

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

These are two independent triggers. A project can enable both: CI catches violations before merge, while the runtime verifier provides an extra safety net at application startup.

### 2. Confirm the error actually comes from RuntimeApplicationModuleVerifier

Before changing configuration, read the full log and identify the first exception causing the failure. A line reading `Application run failed` is not enough to conclude the cause is Spring Modulith.

Look for signs such as:

- `RuntimeApplicationModuleVerifier` in the stack trace or logs.
- Messages related to verification, application modules, dependency cycles, or internal package access.
- An exception thrown during Spring Boot application context initialization.

If the stack trace points to a database error, missing bean, misconfiguration, or failed migration, it may be a different startup error. Do not disable runtime verification to deal with an unrelated error.

Once you confirm the verifier is the source of the failure, record the following before making changes:

1. Commit SHA and active Spring Boot profile.
2. Resolved Spring Boot and Spring Modulith versions.
3. Whether `spring-modulith-runtime` is on the runtime classpath.
4. Effective value of `spring.modulith.runtime.verification-enabled`.
5. List of violating modules and dependencies cited in the exception.

This information helps distinguish a real structural violation, a profile-specific configuration issue, or a runtime environment differing from CI.

### 3. Why might test verification not run?

If CI does not show `ModularityTests`, check step by step from source set to test engine.

| Cause | Symptom | Resolution |
|---|---|---|
| Test placed in wrong directory | File does not belong to test source set | Place under `src/test/java` or configured source set |
| Class name not recognized by build tool | Test class skipped by include/exclude patterns | Use a standard name like `ModularityTests` or configure discovery explicitly |
| Missing JUnit 5 engine or JUnit Platform config | Tests compile, yet no test engine executes them | Check JUnit dependencies and test task configuration |
| Gradle not using JUnit Platform | JUnit Jupiter tests do not run as expected | Configure `useJUnitPlatform()` |
| Old Maven Surefire or incompatible plugin config | Maven reports no tests found or does not run Jupiter | Check Surefire version/config and JUnit provider |
| Test is `@Disabled`, tag-filtered, or excluded | Test exists in source, yet absent from the run | Inspect annotations, tags, and build arguments |
| CI runs only another task or module | Test exists in project, yet current task omits it | Verify the right module and test task are invoked |
| Test compilation fails before discovery | Build stops at `compileTestJava` or `testCompile` | Fix compilation errors before evaluating discovery results |

In Gradle, JUnit Platform configuration typically looks like:

```kotlin
tasks.test {
    useJUnitPlatform()
}
```

In Maven, confirm the project uses JUnit Jupiter and a Surefire version supporting JUnit Platform. Do not add plugins or dependencies mechanically before reviewing existing dependency management.

### 4. Run the test in isolation to check discovery

When you need to check whether the test is discovered, run that exact class directly with the build tool.

Gradle:

```bash
./gradlew test --tests "com.acme.ModularityTests" --info
```

Maven:

```bash
./mvnw -Dtest=ModularityTests test
```

Inspect the output to determine:

- Did the test class compile?
- Did the test engine pick up the class?
- Were any test methods executed?
- Was the test skipped or excluded by a filter?
- Was `verify()` called before the test finished?

If the build tool reports `No tests found` or 0 tests executed, fix discovery first. If the test runs and fails, test verification is confirmed to work; then investigate the violations or differences between the tested model and the runtime model.

### 5. Verify both environments analyze the same application

A verification test is meaningful only when it analyzes the same root package and source scope as the actual application.

For example, if the `@SpringBootApplication` class is `com.acme.Application`, the test should call:

```java
ApplicationModules.of(Application.class).verify();
```

Avoid choosing a configuration class in a subpackage as the starting point merely because it is convenient to import. Different starting points can lead to different package scopes and detected modules.

When the test runs and passes while the runtime verifier fails, compare:

| Factor | Test | Runtime | What to confirm |
|---|---|---|---|
| Application class | Class passed to `ApplicationModules.of(...)` | Application class recognized by runtime support | Same root package and same application |
| Dependency version | Test runtime classpath | Application runtime classpath | Not resolving two different Spring Modulith versions |
| Compiled classes | Test source set output | Packaged runtime output | Same commit and no stale artifacts |
| Module detection | Test config and metadata | Runtime config and metadata | Same detection strategy and package markers |
| Profile/configuration | Test profile if any | Deployment profile | Not confusing the static model with profile-based bean creation |

`ApplicationModules.verify()` inspects source structure. It does not boot the application context or simulate all profile-based bean selection. If a runtime failure relates to module structure, verify that tests and runtime use the same application class, library version, source artifacts, and metadata.

### 6. Check the property and runtime dependency

A common error is having the property in YAML while `spring-modulith-runtime` is absent from the runtime classpath. In that case, no runtime auto-configuration exists to perform verification.

Version note: runtime verification via `spring.modulith.runtime.verification-enabled` is provided in Spring Modulith 2.x versions. If the application still uses the 1.x line, consult the documentation for that exact version to check support before adding the property; do not assume an unrecognized property enables the verifier.

Verify two conditions separately:

**Dependency:** `spring-modulith-runtime` must be packaged or resolved onto the application's runtime classpath. If declared as `runtimeOnly`, it will not appear on the compile classpath yet must still be present when running the application.

**Property:** the effective value of `spring.modulith.runtime.verification-enabled` must be `true` in the running profile. An `application-local.yml` file may enable the property locally while production does not load that profile; or environment variables and command-line flags may override YAML values.

When you need to verify configuration, inspect Spring Boot's condition evaluation report by enabling debug during a diagnostic run or inspecting bound configuration in the application context. Do not dump the entire Environment or secrets into CI logs; collect only the relevant properties and dependencies.

### 7. Distinguish passing tests from tests that did not run

These two states are often confused when skimming abbreviated build logs:

| Outcome | Meaning | Next action |
|---|---|---|
| Test executed and passed | `verify()` ran and found no violations in the tested model | Compare application class, versions, and metadata if runtime still fails |
| Test executed and failed | Test verification works and found violations or an exception | Read violation details and fix the structure |
| Test skipped | Test was discovered yet skipped | Find tags, conditions, `@Disabled`, or skip configuration |
| Zero tests / no tests found | Test was not discovered or task excludes it | Fix source set, naming, engine, or task selection |
| Test task not invoked | Pipeline never ran the test step | Add the right task to the workflow and required status checks |

Only the first status proves test verification executed successfully. A green build that skipped architecture tests produces no evidence that module boundaries are valid.

### 8. Configure CI so architecture tests are never missed

Keep `ModularityTests` in the default test suite and run it on every pull request. With Gradle, workflows should run `./gradlew test` rather than only a compilation task. If CI runs a custom task, check whether it depends on `test` or the module's corresponding test task.

You can enable detailed logs while diagnosing:

```bash
./gradlew test --tests "com.acme.ModularityTests" --info
```

After confirming discovery, keep log verbosity reasonable in everyday pipelines so logs stay concise. Mark the test job as a required check so pull requests cannot merge if the job has not run or has failed.

Do not rely on runtime verification as the sole check. The runtime verifier protects application startup, yet errors might surface only after deployment. Test verification brings the same rules into the pre-merge feedback loop and lets reviewers inspect results directly on the pull request.

### 9. Diagnostic decision tree

```mermaid
flowchart TD
    A[Runtime verification fails] --> B{Stack trace has RuntimeApplicationModuleVerifier?}
    B -->|No| C[Investigate other startup error]
    B -->|Yes| D{Was ModularityTests executed?}
    D -->|No| E[Check source set, JUnit engine, naming, and CI task]
    D -->|Yes and failed| F[Read violations and fix module graph/API]
    D -->|Yes and passed| G[Compare Application class, version, metadata, and artifacts]
    E --> H[Run test class alone to confirm discovery]
    H --> D
    G --> I[Align configuration and analysis scope]
    F --> J[Re-run tests and startup verification]
    I --> J
```

### 10. Checklist before closing the incident

- [ ] Confirmed the exception actually originates from the runtime verifier.
- [ ] Checked `spring-modulith-runtime` on the runtime classpath.
- [ ] Checked the effective value of `spring.modulith.runtime.verification-enabled`.
- [ ] `ModularityTests` sits in a source set executed by the build tool.
- [ ] JUnit engine and Gradle/Maven test configuration are set up properly.
- [ ] Logs prove the test method executed rather than merely compiled or got skipped.
- [ ] Tests and runtime use the same application class, dependency versions, and detection strategy.
- [ ] Violations were fixed at the relevant modules, APIs, or dependencies.
- [ ] CI runs architecture tests on pull requests and records the result as a required check.

When runtime verification fails yet test verification does not appear, first verify whether the test is actually discovered and executed. Only then compare the model between test and runtime. Separating the two mechanisms helps teams avoid misconfiguring settings, uncover missed tests, and ensure architectural rules are checked both before merge and at application startup.

### References

- [Spring Modulith — Runtime Support and Verification](https://docs.spring.io/spring-modulith/reference/runtime.html)
- [Spring Modulith — Verifying Application Module Structure](https://docs.spring.io/spring-modulith/reference/verification.html)
- [Spring Modulith — Testing Application Modules](https://docs.spring.io/spring-modulith/reference/testing.html)
- [Gradle — Testing in Java Projects](https://docs.gradle.org/current/userguide/java_testing.html)
- [JUnit 5 — User Guide](https://junit.org/junit5/docs/current/user-guide/)
