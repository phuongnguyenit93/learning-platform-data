# Sharing Options Across Tests

When a project has multiple architecture tests, each test may need to run the same set of rules to validate the module structure. If each test creates its own configuration, rules easily drift: one test checks an extra constraint, while another forgets to enforce it. Spring Modulith provides `VerificationOptions` to consolidate additional checks into a reusable configuration.

Since Spring Modulith 1.4, `ApplicationModules` supports both `verify(VerificationOptions)` and `detectViolations(VerificationOptions)`. You can declare the options once in test source code and pass the same configuration into multiple tests.

## 1. Distinguishing Module Checks and Options

`ApplicationModules.of(Application.class)` reads the package structure from the application class and builds the application modules model. When calling `verify()`, Spring Modulith checks core constraints such as:

- Modules do not have circular dependencies on each other.
- A module only accesses exposed APIs of other modules; internal package access is detected according to module rules.
- If a module declares `allowedDependencies`, dependencies must follow the allowed list.

If the jMolecules library is present on the classpath, Spring Modulith can also apply the additional architectural checks provided by that integration. `VerificationOptions` lets you customize that additional check group and register project-specific ArchUnit rules.

The key point to remember is that options supply additional verification policy for the verification run. They do not replace building the module model and do not turn core module boundary rules into an optional separate rule set.

## 2. Declaring a Shared Configuration

Place the configuration in test source code, in a package easily accessible to architecture tests. The example below defines a rule that classes in the `web` package must not depend directly on the `persistence` package:

```java
package com.example.architecture;

import static com.tngtech.archunit.lang.syntax.ArchRuleDefinition.noClasses;

import com.tngtech.archunit.lang.ArchRule;
import org.springframework.modulith.core.VerificationOptions;

public final class ModulithVerification {

    private static final ArchRule WEB_MUST_NOT_DEPEND_ON_PERSISTENCE =
            noClasses()
                    .that().resideInAPackage("..web..")
                    .should().dependOnClassesThat()
                    .resideInAPackage("..persistence..");

    public static final VerificationOptions OPTIONS =
            VerificationOptions.defaults()
                    .andAdditionalVerifications(WEB_MUST_NOT_DEPEND_ON_PERSISTENCE);

    private ModulithVerification() {}
}
```

`OPTIONS` is initialized once when the helper class is loaded. All tests using this same constant will run the same policy. The example rule only illustrates how to attach ArchUnit to the verification suite; replace the `web` and `persistence` packages with your application's actual structure.

We use `andAdditionalVerifications(…)` to append the project's rule to the default additional checks. This preserves the default jMolecules checks if they are enabled on the classpath.

## 3. Using the Same Options in Multiple Tests

Each test creates `ApplicationModules` from the application class and passes the shared configuration into `verify(…)`:

```java
package com.example.architecture;

import com.example.Application;
import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ApplicationArchitectureTests {

    @Test
    void applicationModulesFollowTheSharedPolicy() {
        ApplicationModules.of(Application.class)
                .verify(ModulithVerification.OPTIONS);
    }
}
```

A test in another class can use that exact same configuration:

```java
package com.example.order;

import com.example.Application;
import com.example.architecture.ModulithVerification;
import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class OrderArchitectureTests {

    @Test
    void applicationModulesFollowTheSamePolicy() {
        ApplicationModules.of(Application.class)
                .verify(ModulithVerification.OPTIONS);
    }
}
```

If tests are located in different packages, the helper class and the `OPTIONS` constant need appropriate visibility, such as `public`. In the examples above, place `Application` in the application's root package and add the right package imports in each test class.

Sharing options ensures all tests enforce the same rule set. When policy changes, you update one place instead of finding and editing every `verify()` call.

## 4. Choosing the Right Configuration Method

`VerificationOptions` has four commonly used configuration methods. They have different meanings:

| Method | Meaning | When to Use |
|---|---|---|
| `defaults()` | Creates default options, including jMolecules checks if the corresponding libraries are on the classpath. | Start from Spring Modulith's default configuration. |
| `andAdditionalVerifications(…)` | Adds `ArchRule`s to the default additional checks group. | Want to add custom rules while keeping the default additional checks. |
| `withAdditionalVerifications(…)` | Defines the additional checks group to run and replaces the default group. | Want to specify the entire group of additional checks yourself. |
| `withoutAdditionalVerifications()` | Disables the additional checks group registered by default. | Only use when intentionally wanting to drop those additional checks. |

For example, the following two configurations are not equivalent:

```java
// Keep default additional checks and add a custom rule.
VerificationOptions keepDefaults = VerificationOptions.defaults()
        .andAdditionalVerifications(myArchitectureRule);

// Use only the passed-in rule, replacing the default additional checks group.
VerificationOptions replaceDefaults = VerificationOptions.defaults()
        .withAdditionalVerifications(myArchitectureRule);
```

The methods above adjust the additional checks group. When calling `ApplicationModules.verify(options)`, Spring Modulith still performs its module structure verification process.

## 5. When You Need to Read Results Instead of Stopping Immediately

`verify(options)` throws an error when violations are detected. If you want to receive a `Violations` object to filter or process results first, use `detectViolations(options)`:

```java
var violations = ApplicationModules.of(Application.class)
        .detectViolations(ModulithVerification.OPTIONS);

violations.throwIfPresent();
```

`detectViolations(…)` always performs verification every time it is called. Meanwhile, `verify(…)` only performs verification if verification has not already been run on that `ApplicationModules` instance. Therefore, if you need to re-run the same model with different options to compare results, use `detectViolations(…)` or create a new model instance for each verification run.

## 6. Notes When Sharing Options

- Initialize the configuration in a test helper class and keep it immutable once tests start using it. Do not continue calling option-modifying methods after sharing that constant.
- If different tests need different rule sets, create separate configurations for each purpose. Do not conditionally add rules based on test execution order into a shared options instance.
- Use `andAdditionalVerifications(…)` when you want to keep default additional checks. Use `withAdditionalVerifications(…)` when intentionally replacing them.
- `VerificationOptions` has been available since Spring Modulith 1.4. Check your dependency version if the IDE cannot find this class or method.
- The examples use ArchUnit, so tests need ArchUnit on the test classpath. The dependency is usually already provided when using the corresponding Spring Modulith test starter; otherwise, declare the appropriate dependency according to your project setup.

## 7. Hands-on Exercise

1. Create the `ModulithVerification` helper class in the test source set.
2. Declare an `ArchRule` reflecting a real project convention, such as interface-layer classes not calling repositories directly.
3. Create `VerificationOptions` from `defaults()` and add the rule with `andAdditionalVerifications(…)`.
4. Have at least two test classes call `ApplicationModules.of(Application.class).verify(ModulithVerification.OPTIONS)`.
5. Temporarily introduce a violating dependency to confirm both tests detect the error, then restore the source code.

The expected outcome is that all architecture tests share a single verification policy. When the policy changes, all tests receive the same update and you no longer have to maintain scattered configurations.

## References

- [Verifying Application Module Structure – Spring Modulith](https://docs.spring.io/spring-modulith/reference/verification.html)
- [VerificationOptions API](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/core/VerificationOptions.html)
- [ApplicationModules API](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/core/ApplicationModules.html)
