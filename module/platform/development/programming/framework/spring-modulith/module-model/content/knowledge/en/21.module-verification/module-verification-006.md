# detectViolations() Returns the Violation Collection

When verifying the architecture of a Spring Modulith application, a team may need to see all existing errors to render reports, classify issues, or handle them by group. In that case, `ApplicationModules.detectViolations()` returns a `Violations` object containing the detected violations, instead of halting execution with an exception immediately at the call like `verify()`.

`detectViolations()` separates two concerns: detecting architectural problems and deciding how the application handles the results. You can check whether violations exist, retrieve the list of messages, filter a subset of interest, or explicitly throw an exception if you want fail-fast checking.

## 1. From the Module Model to Verification Results

Spring Modulith builds the application module model from the application's packages and metadata. That model contains modules, exposed APIs, internal packages, and dependencies between modules.

For example, an e-commerce application has these modules:

~~~text
com.acme.shop
├── ShopApplication.java
├── order
│   └── internal
│       └── PlaceOrderService.java
├── inventory
│   ├── InventoryManagement.java
│   └── internal
│       └── StockRepository.java
└── payment
    ├── PaymentManagement.java
    └── internal
        └── PaymentRepository.java
~~~

Architectural rules may require:

- Modules only access exposed APIs of other modules.
- Dependencies must comply with the `allowedDependencies` list.
- Modules do not form dependency cycles.
- Internal packages are not improperly referenced by other modules.

When checking the model, Spring Modulith may detect multiple violations. `detectViolations()` collects them so the program can inspect the results before deciding the next step.

## 2. Calling detectViolations()

Build the model from the application class and call the method:

~~~java
import org.springframework.modulith.core.ApplicationModules;
import org.springframework.modulith.core.Violations;

class ModuleArchitectureReport {

    void inspect() {
        ApplicationModules modules =
                ApplicationModules.of(ShopApplication.class);

        Violations violations = modules.detectViolations();

        if (violations.hasViolations()) {
            violations.getMessages().forEach(System.err::println);
        } else {
            System.out.println("No architectural violations detected.");
        }
    }
}
~~~

`ApplicationModules.of(ShopApplication.class)` builds the module model from the application. `detectViolations()` runs the configured verification steps and returns a `Violations` object.

This object is always returned. When there are no errors, it represents an empty violation collection. Therefore, use `hasViolations()` to check its state rather than relying on whether the method returns `null`.

## 3. What Does Violations Contain?

`Violations` is a result type in package `org.springframework.modulith.core`. It extends `RuntimeException` while providing methods to read and process the error collection.

| Method | Purpose |
| --- | --- |
| `hasViolations()` | Indicates whether the result set contains at least one violation |
| `getMessages()` | Returns the list of messages for all violations |
| `getMessage()` | Returns the aggregated message of the object |
| `filter(Predicate<Violation>)` | Creates a `Violations` collection containing only violations matching the predicate |
| `throwIfPresent()` | Throws the `Violations` object itself if the collection contains at least one violation |

Each filtered element has type `Violation`. This type represents an individual violation and provides:

- `getMessage()` to retrieve the message.
- `hasMessageContaining(String)` to check whether the message contains a given substring.

Example reading all messages:

~~~java
Violations violations =
        ApplicationModules.of(ShopApplication.class).detectViolations();

for (String message : violations.getMessages()) {
    System.out.println(message);
}
~~~

`getMessages()` is useful when logging, generating CI reports, or displaying a list of errors in an internal tool. Message contents help developers identify which modules, types, or dependencies need attention.

## 4. Distinguishing detectViolations() and verify()

Both methods perform architectural verification, yet serve different result-handling styles:

| Criterion | `detectViolations()` | `verify()` |
| --- | --- | --- |
| Return value | Returns `Violations` | Returns `ApplicationModules` if verification succeeds |
| When violations exist | Returns the error collection for programmatic handling | Throws an exception |
| When no violations exist | Returns an empty collection | Completes normally |
| Reading messages | Accessible via `getMessages()` | Messages are inside the exception if verification fails |
| Filtering errors before handling | Provides `filter(...)` | Does not return a collection to filter at the call site |
| Repeated calls | Always executes verification | Only executes if not previously verified |

Example using `verify()` for direct checking:

~~~java
ApplicationModules.of(ShopApplication.class).verify();
~~~

If violations exist, this call throws an exception and a test typically fails right there.

Example using `detectViolations()` to decide how to handle results:

~~~java
Violations violations =
        ApplicationModules.of(ShopApplication.class).detectViolations();

if (violations.hasViolations()) {
    // You can log, filter, display, or convert them into an exception.
}
~~~

A notable difference is that `detectViolations()` always re-runs the checks. Per the API, `verify()` runs checks if they have not already been run before. This is useful when you want to proactively retrieve fresh results in a reporting or diagnostic workflow.

## 5. Filtering Violations with filter()

Sometimes a report contains many errors across multiple modules. You can filter errors whose messages mention a specific module or package.

Example:

~~~java
Violations allViolations =
        ApplicationModules.of(ShopApplication.class).detectViolations();

Violations inventoryViolations = allViolations.filter(
        violation -> violation.hasMessageContaining("inventory")
);

if (inventoryViolations.hasViolations()) {
    inventoryViolations.getMessages().forEach(System.err::println);
}
~~~

`filter()` accepts a `Predicate<Violation>` and returns a new `Violations` instance containing only matching elements. The original object can still be used to view the full results.

You can filter by another message fragment:

~~~java
Violations packageViolations = allViolations.filter(
        violation -> violation.getMessage().contains(".internal.")
);
~~~

In practice, error messages are diagnostic data. Do not build long-term business logic around exact wording or formatting of messages, as wording can change across versions. Use message filtering to assist reporting and investigation; core architectural rules should still be expressed through module configuration and corresponding tests.

## 6. Throwing an Exception Only When Needed

After collecting or filtering violations, you can explicitly stop execution using `throwIfPresent()`:

~~~java
ApplicationModules modules =
        ApplicationModules.of(ShopApplication.class);

Violations violations = modules.detectViolations();

violations.throwIfPresent();
~~~

If the collection has violations, `throwIfPresent()` throws the `Violations` object itself. If empty, the method completes normally.

This approach is useful when you want to perform additional logging or reporting before failing the test:

~~~java
Violations violations =
        ApplicationModules.of(ShopApplication.class).detectViolations();

if (violations.hasViolations()) {
    violations.getMessages().forEach(System.err::println);
}

violations.throwIfPresent();
~~~

When used in CI, the test still fails if errors exist, while logs can already contain the message list for the team to address.

## 7. Filtering Before Throwing an Exception

You may want a check step to focus only on a specific group of violations. For example, a secondary report only tracks dependencies reaching into `internal` packages:

~~~java
Violations internalAccessViolations =
        ApplicationModules.of(ShopApplication.class)
                .detectViolations()
                .filter(violation ->
                        violation.hasMessageContaining(".internal."));

internalAccessViolations.throwIfPresent();
~~~

This only makes the thrown collection contain the violations matching the filter. Other violations remain in the original result if you kept a reference to it.

Do not use filters to accidentally ignore architectural errors in your main test. If a test's goal is to ensure the whole application respects module boundaries, call `throwIfPresent()` on the full result set. Filtering is only appropriate when the check scope is clearly defined and out-of-scope errors are handled in another step.

## 8. Writing Architecture Tests with Violations Results

A simple test can assert that the application has no violations:

~~~java
import static org.assertj.core.api.Assertions.assertThat;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModularityTests {

    @Test
    void reportsNoArchitecturalViolations() {
        var violations =
                ApplicationModules.of(ShopApplication.class).detectViolations();

        assertThat(violations.hasViolations()).isFalse();
    }
}
~~~

If you want the test to fail with Spring Modulith's built-in exception, you can write:

~~~java
import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModularityTests {

    @Test
    void verifiesModuleBoundaries() {
        ApplicationModules.of(ShopApplication.class)
                .detectViolations()
                .throwIfPresent();
    }
}
~~~

The second test uses `detectViolations()` to retrieve results and then turns them into a test failure if the collection is non-empty. This approach allows adding logs or reports before calling `throwIfPresent()`.

For a test verifying a filter, set up an intentional architectural scenario in a fixture or use results from a dedicated test model. Do not break production packages just to manufacture errors for a test.

## 9. Customizing Verification Scope with VerificationOptions

`ApplicationModules` provides the overload `detectViolations(VerificationOptions)` to run checks according to configured options:

~~~java
import com.tngtech.archunit.lang.ArchRule;
import org.springframework.modulith.core.ApplicationModules;
import org.springframework.modulith.core.VerificationOptions;

import static com.tngtech.archunit.lang.syntax.ArchRuleDefinition.noClasses;

class CustomModuleVerification {

    void verify() {
        var modules = ApplicationModules.of(ShopApplication.class);

        ArchRule noLegacyClasses = noClasses()
                .should().resideInAPackage("..legacy..");

        var options = VerificationOptions.defaults()
                .andAdditionalVerifications(noLegacyClasses);

        var violations = modules.detectViolations(options);
        violations.throwIfPresent();
    }
}
~~~

`VerificationOptions.defaults()` creates the default option set and includes jMolecules checks if that library is on the classpath. The example above appends a custom ArchRule using `andAdditionalVerifications(...)`.

`withAdditionalVerifications(...)` specifies a custom set of additional checks replacing the default set; `withoutAdditionalVerifications()` disables the additional checks registered by default. Choose the configuration matching your project's scope and keep the rule set consistent between local development and CI.

When customization is unnecessary, default `detectViolations()` is sufficient. Do not add options merely to make an existing violation disappear; identify the root cause and fix the corresponding boundary or dependency.

## 10. Example CI Reporting Workflow

An architectural check step can follow this flow:

~~~text
Initialize ApplicationModules
          |
          v
Call detectViolations()
          |
          v
Check hasViolations()
      /         \
    No          Yes
     |           |
     v           v
Report PASS   Call getMessages()
                 |
                 v
             Log/report
                 |
                 v
           throwIfPresent()
                 |
                 v
             Test fails
~~~

Code example:

~~~java
import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;
import org.springframework.modulith.core.Violations;

class ArchitectureReportTest {

    @Test
    void printsAllModuleViolationsBeforeFailing() {
        Violations violations =
                ApplicationModules.of(ShopApplication.class).detectViolations();

        if (violations.hasViolations()) {
            System.err.println("Architectural violations detected:");
            violations.getMessages().forEach(System.err::println);
        }

        violations.throwIfPresent();
    }
}
~~~

Log output can be archived by CI so developers can inspect violations after a build fails. For custom reporting systems, `getMessages()` can be transformed into JSON payloads or display lists; that formatting is the responsibility of the integration tool.

## 11. Limitations to Understand Correctly

`detectViolations()` helps collect results from Spring Modulith's verification rules, but it is not an analyzer for every possible error in an application.

- It checks module structure and dependencies against the configured model and options.
- It does not prove business logic is correct.
- It does not replace Spring application context tests, database integration tests, or API tests.
- It does not automatically fix packages, dependencies, or metadata.
- It does not guarantee all runtime issues will be detected.
- `Violation` content is mainly presented via messages; do not treat wording as stable error codes for driving business logic.

If jMolecules or other verification integrations are present on the classpath, additional rules may run under default settings. When you need precise scope control, review `VerificationOptions` and the documentation for the exact Spring Modulith version your project uses.

## 12. Common Misconceptions

**Assuming `detectViolations()` returns `null` when there are no errors.** The method always returns `Violations`. Use `hasViolations()` to determine whether the collection is empty.

**Assuming `detectViolations()` throws an exception as soon as it finds an error.** The method collects results. The program can read and filter them first; `throwIfPresent()` is what throws if the collection is non-empty.

**Assuming `verify()` and `detectViolations()` are identical.** Both execute verification, but their result handling and behavior on repeated invocations differ.

**Only reading `getMessage()` and ignoring the error list.** `getMessages()` makes it easier to process each message individually for logging and reporting.

**Filtering out all unwanted errors so tests always pass.** Filtering only makes sense when the check scope is intentionally narrowed. If a test is meant to protect the entire architecture, address the full set of violations.

**Treating error messages as a stable business API.** Messages are produced for diagnostics. Do not rely on exact phrasing or formatting across versions.

**Assuming architectural checks replace all other tests.** Modules may comply with dependency rules while still containing business bugs, configuration mistakes, or integration errors. Combine the appropriate types of tests.

## 13. Checklist for Using detectViolations()

- [ ] Build the model with `ApplicationModules.of(...)` using the appropriate application class or root package.
- [ ] Call `detectViolations()` to execute checks and collect results.
- [ ] Use `hasViolations()` to check whether errors exist.
- [ ] Use `getMessages()` to read all messages.
- [ ] Use `filter(...)` when reporting a clearly scoped subset of errors.
- [ ] Call `throwIfPresent()` if you need to turn a non-empty collection into an exception.
- [ ] Use the overload accepting `VerificationOptions` when the project needs custom rules.
- [ ] Avoid relying on message text as stable error codes.
- [ ] Keep architecture tests in CI to detect violations early.

## 14. Conclusion

`ApplicationModules.detectViolations()` allows an application to run architectural checks and receive results as a `Violations` collection. From that result, teams can check `hasViolations()`, read `getMessages()`, filter with `filter(...)`, and explicitly throw an exception via `throwIfPresent()`.

Use `detectViolations()` when you need control over error reporting and handling. Use `verify()` when you want a direct fail-fast check. Either way, the goal remains bringing module rules into automated tests so invalid dependencies, internal package access, or other architectural violations are caught before changes go further.

## References

- [Spring Modulith — Verifying Application Module Structure](https://docs.spring.io/spring-modulith/reference/verification.html)
- [Spring Modulith — `ApplicationModules` API](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/core/ApplicationModules.html)
- [Spring Modulith — `Violations` API](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/core/Violations.html)
- [Spring Modulith — `Violation` API](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/core/Violation.html)
- [Spring Modulith — `VerificationOptions` API](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/core/VerificationOptions.html)
