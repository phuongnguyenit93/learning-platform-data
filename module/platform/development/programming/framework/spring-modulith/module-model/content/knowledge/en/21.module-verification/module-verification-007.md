# `throwIfPresent()` and When to Fail the Pipeline

Spring Modulith can detect multiple architectural violations in a single check. To control how results are handled, the API provides `ApplicationModules.detectViolations()` and the `Violations` result type. The `throwIfPresent()` method throws the `Violations` object itself if at least one violation remains.

The key distinction is that detecting violations and failing the build are two separate steps. `detectViolations()` collects results; `filter()` lets you retain the violations to act on; `throwIfPresent()` turns remaining results into an exception. When this call sits inside a test executed by CI and the exception is not swallowed, the test fails and the pipeline can stop before packaging or deploying artifacts.

## Objectives

After this lesson, you will be able to:

- Explain the roles of `ApplicationModules.detectViolations()` and `Violations.throwIfPresent()`.
- Distinguish `verify()` from `detectViolations()`.
- Read the list of messages with `getMessages()` and check results with `hasViolations()`.
- Use `filter()` to apply controlled transition exceptions.
- Place architectural checks at the right stage so pull requests or CI fail when violations remain.
- Distinguish report-only mode, build-blocking gate mode, and application startup verification.
- Avoid accidentally turning the pipeline green by catching or ignoring exceptions.

## How Are Architectural Verification Results Represented?

`ApplicationModules` models application modules and executes the configured architectural checks. Default rules include:

- The dependency graph between modules has no cycles.
- Modules only access types of other modules through exposed API packages; internal package access is rejected, except for open modules.
- If `allowedDependencies` is declared, a module may only depend on the permitted modules or named interfaces.
- If jMolecules ArchUnit is on the classpath, the corresponding additional architectural rules may also run.

When violations are detected, Spring Modulith needs to provide details so the team can identify the module, package, or dependency causing the problem. The API has two main usage patterns:

```java
ApplicationModules.of(Application.class).verify();
```

`verify()` runs checks and throws an exception if violations are detected. This is the concise form when every violation must fail the test.

When you need to inspect, filter, or process results before deciding to fail, use:

```java
var violations = ApplicationModules.of(Application.class)
    .detectViolations();

violations.throwIfPresent();
```

`detectViolations()` returns a `Violations` object even when no violations exist. This object holds detected architectural errors and lets you process the results before throwing an exception.

## What Does `throwIfPresent()` Do?

`Violations` is a result type extending `RuntimeException`. It both stores the violation set and can be thrown as an exception. The method:

```java
violations.throwIfPresent();
```

behaves as follows:

- If there are no violations, the method completes normally.
- If at least one violation remains, the method throws the `Violations` object itself.
- The exception carries aggregated details so test frameworks and logs display the failure cause.

Because this is an unchecked exception, no `throws` clause is needed in the method signature. However, if the call is inside a test, the exception must propagate out so JUnit marks the test as failed.

## Distinguishing `verify()` and `detectViolations()`

Both methods run verification rules, yet serve two different control styles:

| API | Return value | Behavior on violation | When appropriate |
|---|---|---|---|
| `verify()` | Returns `ApplicationModules` on success | Throws an exception immediately | Every violation must block |
| `detectViolations()` | Returns `Violations` | Does not throw on detection alone; caller decides | Need to inspect messages, filter, or report |
| `Violations.throwIfPresent()` | `void` | Throws `Violations` if violations remain | Finalize the fail decision after processing |

One API difference is that `verify()` only runs verifications if they have not previously run on that instance. `detectViolations()` always re-runs verifications every time it is called. This is useful when you need fresh results in a processing flow.

If you do not need custom filtering or result collection, `verify()` is the simpler choice. `detectViolations()` paired with `throwIfPresent()` is useful when the team needs precise control over which violations are temporarily accepted before deciding to fail.

## Reading Messages Before Failing the Test

`Violations` provides methods to inspect results:

- `hasViolations()` returns `true` if violations remain.
- `getMessages()` returns the list of messages for all violations.
- `getMessage()` returns the aggregated exception message.
- `filter(Predicate<Violation>)` creates a new `Violations` containing only violations matching the predicate.

For example, printing all messages before throwing:

```java
var violations = ApplicationModules.of(Application.class)
    .detectViolations();

if (violations.hasViolations()) {
    violations.getMessages().forEach(System.err::println);
}

violations.throwIfPresent();
```

This snippet still fails the test when violations exist. Printing messages only helps CI logs display causes clearly; it does not alter the build-blocking decision.

If you need reporting without blocking yet, you can call `detectViolations()` and output `getMessages()` to logs or reports without calling `throwIfPresent()`. Document clearly that this is observation mode; the pipeline can still pass even while architectural violations exist.

## Filtering Violations During Migration

In a legacy codebase, a team may need time to resolve existing dependencies. `filter()` lets you keep the violations that should still fail the test while excluding temporarily approved exceptions from the result.

Illustrative example:

```java
var violations = ApplicationModules.of(Application.class)
    .detectViolations()
    .filter(violation -> !violation.hasMessageContaining(
        "known legacy dependency during migration"
    ));

violations.throwIfPresent();
```

The predicate above keeps violations that do not contain the designated exception message. If only temporarily accepted violations remain, `throwIfPresent()` completes normally. Other violations still fail the test.

This is a transitional mechanism, not a way to ignore checks permanently. Message-based filtering can be sensitive to wording changes across versions. Keep the condition very narrow, and record the reason, owner, and removal deadline. Do not filter on broad keywords such as generic package names or module names, as that can mask new errors.

Whenever possible, fix the boundary and remove the exception early. If the team cannot explain exactly what a filtered violation represents, do not put it into the allowlist.

## Placing `throwIfPresent()` in an Architecture Test

A common approach is creating a dedicated test for module structure:

```java
import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModuleVerificationTests {

    @Test
    void failsWhenArchitecturalViolationsRemain() {
        ApplicationModules.of(Application.class)
            .detectViolations()
            .throwIfPresent();
    }
}
```

When there are no violations, the test passes. When violations remain, `throwIfPresent()` throws `Violations`; JUnit records the test failure and the build tool returns a non-zero exit code if the test task executes.

If no custom result handling is needed, the test can be shorter:

```java
@Test
void verifiesModuleStructure() {
    ApplicationModules.of(Application.class).verify();
}
```

Both approaches work well for establishing an architectural gate in CI. Choose the first when you need to filter exceptions or intentionally print messages; choose the second when every violation must be rejected.

## When Should the Pipeline Fail?

For checking boundaries between modules, the right place is usually the test/verification stage of a pull request, before artifacts are published or deployed.

```mermaid
flowchart LR
    Compile[Compile] --> Tests[Unit and integration tests]
    Tests --> Architecture[Module verification]
    Architecture --> Package[Package artifact]
    Package --> Publish[Publish]
    Publish --> Deploy[Deploy]
```

In practice, the architecture test can run alongside the test suite in the `Tests` step. The diagram highlights the logical position of the gate: CI must run tests before allowing release steps to proceed.

Example with Gradle:

```bash
./gradlew check
```

With the standard Java plugin, the `check` task depends on `test` and configured verification tasks. Ensure the architecture test resides in a source set/task executed by `check`.

Example with Maven:

```bash
mvn verify
```

The `verify` lifecycle passes through preceding phases, including `test`. Check Surefire/Failsafe and profile configurations to be sure the architecture test is not skipped.

The pipeline only fails if all of the following conditions hold:

1. The test containing `verify()` or `throwIfPresent()` actually runs.
2. At least one violation remains after applying any filter.
3. The exception is not caught and ignored.
4. The build task or CI job treats test failures as blocking errors rather than allowing failure.
5. Package, publish, and deploy steps depend on the verification job succeeding.

If a test is disabled, a task is skipped, a profile omits tests, or CI allows the job to fail, violations may fail to block the pipeline even though the test code is correct.

## Example: Distinguishing Report-Only from a Blocking Gate

Suppose a team is migrating `orders` and `inventory` to a one-way dependency. The team wants to record all violations during the first few pull requests to estimate effort, then switch to blocking mode.

**Reporting phase:**

```java
@Test
void reportsCurrentArchitectureViolations() {
    var violations = ApplicationModules.of(Application.class)
        .detectViolations();

    violations.getMessages().forEach(System.err::println);
}
```

This test does not fail just because violations exist, because it neither calls `throwIfPresent()` nor asserts an empty result. It is suitable for surveying current state, not for acting as a gate.

**Blocking phase:**

```java
@Test
void blocksNewArchitectureViolations() {
    ApplicationModules.of(Application.class)
        .detectViolations()
        .throwIfPresent();
}
```

Once switched to a gate, all remaining violations fail the test. If a temporary baseline is needed, filter only the reviewed violations and track the remaining count separately.

Do not write a test that only checks `detectViolations()` returns a non-`null` object. The API always returns `Violations`; that assertion does not prove the architecture is valid.

## Do Not Swallow the Exception

The following code defeats pipeline blocking:

```java
try {
    ApplicationModules.of(Application.class)
        .detectViolations()
        .throwIfPresent();
} catch (RuntimeException exception) {
    System.err.println(exception.getMessage());
    // Test continues and may pass.
}
```

If the goal is to fail the test, do not catch the exception just to log it. If you need extra logging, log before calling `throwIfPresent()` or rethrow the exception after handling.

Another case is using `assertThrows(Violations.class, …)` inside a gate test. That assertion makes sense when testing violation-detection behavior itself; however, inside an application architecture guard test, it would mark the test as passing when violations occur. Choose assertions according to the test's intent.

## Does Startup Verification Replace the CI Gate?

Spring Modulith supports runtime verification through the `spring-modulith-runtime` artifact. Setting `spring.modulith.runtime.verification-enabled` can enable verification at application startup on supported versions.

Startup verification helps detect structural issues in a runtime environment, but it does not replace architecture tests in CI. Waiting until an application starts in staging or production to catch violations lets errors pass through earlier build and release steps.

Use CI tests as the primary gate. Runtime verification is an additional safeguard when appropriate for your application's configuration and Spring Modulith version.

## Checklist for Designing an Architecture Gate

Before requiring the pipeline to block on violations, verify:

- [ ] The test uses the exact `Application.class` or root package of the application.
- [ ] The test uses the same module detection and metadata as the application.
- [ ] If using `detectViolations()`, results are handled explicitly.
- [ ] `throwIfPresent()` is called after any filter step and is never caught and ignored.
- [ ] Every temporary exception has a reason, scope, owner, and removal condition.
- [ ] The architecture test task is wired into `check`, `verify`, or a required CI job.
- [ ] CI does not skip tests and does not allow the verification job to fail.
- [ ] Package, publish, and deploy run only after the gate succeeds.
- [ ] Logs show enough messages for developers to pinpoint violations.

## Self-Assessment Exercise

A project has the following test:

```java
@Test
void checksModules() {
    var violations = ApplicationModules.of(Application.class)
        .detectViolations();

    violations.getMessages().forEach(System.err::println);
}
```

The pipeline still passes even though the log shows three violations. The team wants to ignore only one approved legacy dependency during migration, while the two new violations must fail the pull request.

Answer the following:

1. Why does the current test not fail even though `detectViolations()` finds three violations?
2. Which method turns the remaining violations into an exception?
3. Which violations should `filter()` retain to ignore only the legacy dependency?
4. Why should you avoid filtering on an overly broad package keyword?
5. What needs to be configured in Gradle/Maven and CI so the test genuinely blocks package or deploy steps?

An illustrative implementation:

```java
@Test
void blocksAllViolationsExceptApprovedLegacyDependency() {
    ApplicationModules.of(Application.class)
        .detectViolations()
        .filter(violation -> !violation.hasMessageContaining(
            "approved legacy dependency"
        ))
        .throwIfPresent();
}
```

The predicate retains the two violations that do not match the exception, so `throwIfPresent()` throws an exception and the test fails. Once the legacy dependency is fixed, remove the filter condition so the gate verifies the entire architecture.

## Conclusion

`detectViolations()` collects verification results; `filter()` narrows the active violation set; `throwIfPresent()` throws `Violations` when the result remains non-empty. Place this call in a test enforced by CI to fail pull requests before packaging or deployment. Reporting without throwing will not automatically block the pipeline. Keep migration exceptions tightly scoped, never swallow exceptions, and maintain the architectural gate in your regular build workflow.

## References

- [Spring Modulith Reference — Verifying Application Module Structure](https://docs.spring.io/spring-modulith/reference/verification.html)
- [Spring Modulith API — `ApplicationModules`](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/core/ApplicationModules.html)
- [Spring Modulith API — `Violations`](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/core/Violations.html)
- [Spring Modulith API — `Violation`](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/core/Violation.html)
