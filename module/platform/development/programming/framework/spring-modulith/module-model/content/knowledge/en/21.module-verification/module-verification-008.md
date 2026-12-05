# verify() Running Once vs. detectViolations()

This lesson belongs to the **Verification** chapter of the **SPRING_MODULITH_MODULE_MODEL** module. Spring Modulith helps model application modules in a Spring Boot application and verify whether package structure, public APIs, and dependency relationships follow the chosen architectural rules.

Both `ApplicationModules.verify()` and `ApplicationModules.detectViolations()` run architectural checks, yet they differ in result handling and execution policy. **`verify()` avoids re-running verification on the same instance once it has already been executed; `detectViolations()` always runs verification and returns a `Violations` object so the team can read, filter, or decide whether to throw.**

## 1. Two Methods Serve Two Different Needs

Usually, a team wants an architecture test to fail immediately when violations are detected. In that case, `verify()` is the concise choice:

~~~java
import org.springframework.modulith.core.ApplicationModules;

ApplicationModules.of(Application.class).verify();
~~~

If you need to collect results for analysis, print messages, filter approved cases, or decide when to throw an error, use `detectViolations()`:

~~~java
import org.springframework.modulith.core.ApplicationModules;
import org.springframework.modulith.core.Violations;

ApplicationModules modules = ApplicationModules.of(Application.class);

Violations violations = modules.detectViolations();

if (violations.hasViolations()) {
    violations.getMessages().forEach(System.out::println);
}
~~~

The difference is not that one method verifies architecture while the other does not. Both run the verifications configured for the application module model. The difference lies in `verify()` using a run-once-per-instance policy, while `detectViolations()` always re-runs and returns a result that can be processed further.

## 2. verify() Runs Once on the Same ApplicationModules Instance

The Javadoc describes `verify()` as executing the applicable verifications unless they have already been executed previously. That means the run-once behavior is tied to the specific `ApplicationModules` instance in use.

Example:

~~~java
ApplicationModules modules = ApplicationModules.of(Application.class);

modules.verify(); // Runs verification for the first time.
modules.verify(); // Does not re-run on the same instance.
~~~

This usage fits when the same model object is shared across multiple test snippets or helpers and the team does not want to repeat the cost of architectural analysis.

Understand the exact scope of this policy:

- It is not a global flag causing the entire JVM to check only once.
- Creating a new instance via `ApplicationModules.of(...)` creates a new model object; calling `verify()` on that new instance can execute verification.
- Calling `detectViolations()` still re-runs verification, even if `verify()` was previously called on that instance.
- `verify()` throws an exception if violations are detected; when there are no violations, it returns an `ApplicationModules` instance to allow method chaining.

Therefore, do not interpret "runs once" as "each application is checked only once over its lifetime." Think of it as avoiding repeated execution on the same model after verification has already occurred.

## 3. detectViolations() Always Executes Verification

Unlike `verify()`, the `detectViolations()` method is designed to always run verifications and return `Violations`.

~~~java
import org.springframework.modulith.core.ApplicationModules;
import org.springframework.modulith.core.Violations;

ApplicationModules modules = ApplicationModules.of(Application.class);

Violations first = modules.detectViolations();
Violations second = modules.detectViolations();
~~~

Both calls execute verification. Each `Violations` result describes the violations detected in its corresponding run.

This is useful when the team needs to:

- Explicitly re-run checks.
- Collect the list of violations without immediately throwing an exception.
- Print or log messages to assist diagnostics.
- Filter certain reviewed and approved violations.
- Combine verification results with custom test assertion logic.

If you only need to ensure there are no violations, you can call `throwIfPresent()` on the result:

~~~java
ApplicationModules.of(Application.class)
        .detectViolations()
        .throwIfPresent();
~~~

This runs verification and throws the `Violations` object itself if the result is non-empty.

## 4. What Does the Violations Object Provide?

`Violations` is a result type used to aggregate and report architectural violations. It is also a runtime exception, so you can throw it when the team wants a test or workflow to fail.

Commonly used methods:

| Method | Purpose |
|---|---|
| `hasViolations()` | Checks whether any violations were detected. |
| `getMessages()` | Retrieves the list of violation messages as `List<String>`. |
| `getMessage()` | Retrieves the aggregated message. |
| `filter(Predicate<Violation>)` | Creates a result containing only violations matching the predicate. |
| `throwIfPresent()` | Throws `Violations` if violations remain in the result. |

Example collecting and displaying all messages:

~~~java
Violations violations = ApplicationModules.of(Application.class)
        .detectViolations();

if (!violations.hasViolations()) {
    System.out.println("No module architecture violations found.");
} else {
    violations.getMessages().forEach(message ->
            System.err.println("Architecture violation: " + message)
    );
}
~~~

This lets the team see multiple errors in a single run and clearly understand the source module, target module, or package involved before deciding how to fix them.

## 5. verify() Fits Standard Architecture Tests

In most projects, the goal of an architecture test is to fail the build if modules violate their designed boundaries. Therefore, `verify()` is usually the most readable option:

~~~java
import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModularityTests {

    @Test
    void verifiesApplicationModuleStructure() {
        ApplicationModules.of(Application.class).verify();
    }
}
~~~

If violations exist, the test fails with details from the exception. The team can address root causes by:

- Removing invalid dependencies.
- Moving shared types to a public API or an appropriate named interface.
- Updating `allowedDependencies` when a dependency relationship is intentional.
- Breaking cycles between modules.
- Adjusting package/module detection if boundaries are not being recognized accurately.

There is no need to check `hasViolations()` manually after `verify()`, because the method already embodies a fail-fast policy by throwing an exception when violations are detected.

## 6. detectViolations() Fits Diagnostics and Result Handling

When cleaning up a legacy codebase, a team may want to view all violations before deciding how to proceed. `detectViolations()` lets you separate two steps: running checks and handling results.

Example:

~~~java
import org.springframework.modulith.core.ApplicationModules;
import org.springframework.modulith.core.Violations;

class ModuleArchitectureReport {

    Violations inspect() {
        return ApplicationModules.of(Application.class)
                .detectViolations();
    }

    void printReport() {
        Violations violations = inspect();

        if (violations.hasViolations()) {
            violations.getMessages().forEach(System.out::println);
        }
    }
}
~~~

You can use these results to:

- Generate a summary report in tests.
- Print messages per run.
- Count violations before and after a refactoring effort.
- Categorize messages by module or content.
- Throw errors only after applying a team-agreed filtering policy.

Keep in mind that collecting results does not mean accepting every violation. If this is a CI test, you still need a clear condition to fail the build when unapproved violations remain.

## 7. Filtering Violations Intentionally

`Violations.filter(...)` returns a new result set containing only violations matching the predicate. Teams can keep non-exempt violations and then call `throwIfPresent()`.

For example, during a migration, a team temporarily approved a violation whose message contains a specific reference code:

~~~java
ApplicationModules modules = ApplicationModules.of(Application.class);

modules.detectViolations()
        .filter(violation ->
                !violation.getMessage().contains("LEGACY-ARCH-001"))
        .throwIfPresent();
~~~

The predicate above keeps violations that do not contain `LEGACY-ARCH-001`. If any other violations remain, `throwIfPresent()` throws an exception.

In practice, filtering by a message fragment can be brittle if wording changes across versions. Keep the exemption scope narrow, and record the reason and review date. Never filter out all results just to make a test pass.

A solid exemption rule should answer:

- Which violation is temporarily approved?
- Who is responsible for resolving it?
- Why can it not be fixed immediately?
- When must the exemption be removed?
- Will new violations still fail the test?

## 8. Combining with VerificationOptions

Both `verify()` and `detectViolations()` have overloads accepting `VerificationOptions`. These options allow customizing which verifications apply, such as adding architectural rules or altering the default verification set.

Example:

~~~java
import org.springframework.modulith.core.ApplicationModules;
import org.springframework.modulith.core.VerificationOptions;

VerificationOptions options = VerificationOptions.defaults();

ApplicationModules modules = ApplicationModules.of(Application.class);

modules.verify(options);

// Or collect results with the same options:
var violations = modules.detectViolations(options);
~~~

When using options, make sure tests and reports apply the same rule set if your goal is comparing results. If two runs use different configurations, the count or types of violations may differ because the verification policy changed.

The `VerificationOptions` overload `verify(options)` also follows the rule of not re-running on the same instance once verification has already been executed. `detectViolations(options)` still always runs.

## 9. Comparing the Two Methods

| Criterion | `verify()` | `detectViolations()` |
|---|---|---|
| Does it run verification? | Yes, if the instance has not done so previously. | Always runs. |
| Return value | `ApplicationModules` when no violations exist. | `Violations`. |
| When violations exist | Throws an exception. | Returns the violation collection; does not throw until `throwIfPresent()` is called. |
| Result handling | Suits tests requiring valid architecture and failing on violations. | Lets you read messages, inspect, filter, and process. |
| Calling again on same instance | Does not re-run if previously verified. | Re-runs on every call. |
| Use cases | Standard architecture tests, CI. | Diagnostics, reporting, controlled exemption filtering. |

You can remember the difference in two sentences:

- `verify()`: checks and fails immediately if the model violates rules, while avoiding repeated checks on the same instance.
- `detectViolations()`: runs checks on every call and hands control of handling the violation set to your code.

## 10. Avoiding Misconceptions About Caching and Code Changes

The fact that `verify()` does not re-run on the same instance is not a file-watching or automatic model-refresh mechanism. `ApplicationModules` is a model built from the classes and packages loaded when it was created.

If the team modifies code and needs to re-check it, ensure the build/test process has recompiled the relevant classes and constructed a model reflecting the new code. Within a single test run, do not assume an old instance automatically detects filesystem changes.

Practical guidelines:

- Create a new instance when rebuilding the model from fresh classpath/build output.
- Use `detectViolations()` when you want to explicitly re-run verification on the current instance.
- Do not use stale results to conclude that newly changed code is valid.
- Keep each test focused and avoid sharing mutable state across unrelated tests.

## 11. Workflow for Choosing a Method in Tests and CI

1. **Define the goal.** If you only need to guard architecture and fail on errors, prefer `verify()`.
2. **Need to inspect details?** Use `detectViolations()` to retrieve the `Violations` object.
3. **Read the results.** Inspect `hasViolations()`, `getMessages()`, or `getMessage()`.
4. **Have approved exemptions?** Use `filter(...)` with a narrow condition, documented reason, and owner.
5. **Keep enforcement for remaining errors.** Call `throwIfPresent()` after filtering so the test still fails when violations remain.
6. **Need custom rules?** Pass the same `VerificationOptions` to the chosen method.
7. **Integrate into CI.** Run architecture tests regularly so package or dependency changes are caught early.

## 12. Verification and Reporting Test Examples

A test using `verify()` for a fail-fast policy:

~~~java
import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModuleVerificationTests {

    @Test
    void moduleStructureMustBeValid() {
        ApplicationModules.of(Application.class).verify();
    }
}
~~~

A test using `detectViolations()` to check and display messages:

~~~java
import static org.junit.jupiter.api.Assertions.assertFalse;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;
import org.springframework.modulith.core.Violations;

class ModuleViolationReportTests {

    @Test
    void reportsModuleViolations() {
        Violations violations = ApplicationModules.of(Application.class)
                .detectViolations();

        assertFalse(
                violations.hasViolations(),
                () -> violations.getMessage()
        );
    }
}
~~~

Both tests verify module structure. The first relies on the exception thrown by `verify()`; the second explicitly retrieves the results and supplies the message to a JUnit assertion.

## Key Takeaways

`verify()` executes verification if the `ApplicationModules` instance has not already been verified; if violations exist, it throws an exception. `detectViolations()` always executes verification and returns `Violations`, allowing you to read messages, filter results, or call `throwIfPresent()` according to your team's policy.

Use `verify()` for standard architecture tests and CI. Use `detectViolations()` when you need diagnostics, reporting, or controlled exemption handling. When you need to verify again after code changes, construct a new model from updated build output or call `detectViolations()` on the current instance rather than expecting `verify()` to re-run.

## References

- [Spring Modulith — Verifying Application Module Structure](https://docs.spring.io/spring-modulith/reference/verification.html)
- [Spring Modulith — ApplicationModules API](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/core/ApplicationModules.html)
- [Spring Modulith — Violations API](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/core/Violations.html)
- [Spring Modulith — Violation API](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/core/Violation.html)
