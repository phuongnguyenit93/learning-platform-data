# Choosing Options Based on Project Goals

When using Spring Modulith, calling `ApplicationModules.of(Application.class).verify()` already checks the core constraints of module structure. In a real project, the team may need additional project-specific architectural rules, such as requiring interface classes not to directly access the persistence layer or requiring code to follow hexagonal architecture. In that case, you select `VerificationOptions` based on the project's verification goals.

The goal of this lesson is to know when to keep the default configuration, when to add or replace extended checks, and when to collect violations for controlled handling. The `VerificationOptions` and `ApplicationModules.verify(VerificationOptions)` APIs have been available since Spring Modulith 1.4.

## 1. Starting from Default Structural Rules

Before customizing, you need to understand what `verify()` already protects. Spring Modulith checks the following main constraints:

- No dependency cycles between application modules. The module dependency graph must be a directed acyclic graph.
- Modules may only reference the public API of other modules. Accessing types in internal packages of another module is rejected; there is an exception for modules declared as open via Spring Modulith's mechanism.
- If a module declares `allowedDependencies`, its dependencies must be in the allowed list.

In addition to these structural rules, Spring Modulith can run additional jMolecules checks when the corresponding jMolecules libraries are on the classpath. This is the group of extended checks that depend on classpath configuration.

If the project's goal is simply to preserve module boundaries, public APIs, and intended dependency directions, start with the default configuration:

```java
import org.springframework.modulith.core.ApplicationModules;

class ModularityTests {

    void verifyModuleStructure() {
        ApplicationModules.of(Application.class).verify();
    }
}
```

Place this call in an architecture test executed in CI. When a violation is detected, `verify()` throws an exception to fail the test and help the team fix the root cause before merging changes.

You do not need to create `VerificationOptions` just to enable module cycle checking, internal package access checks, or `allowedDependencies`. These are the foundational structural rules Spring Modulith already enforces.

## 2. Distinguishing Appending, Replacing, and Disabling Extended Checks

`VerificationOptions` customizes the extended check group registered by default, such as jMolecules checks when the library is present. Three important options have different meanings:

| API | Behavior | When to Choose |
|---|---|---|
| `VerificationOptions.defaults()` | Creates the default configuration; includes jMolecules checks if the corresponding libraries are on the classpath. | When you want to use the default behavior explicitly before adjusting it. |
| `andAdditionalVerifications(...)` | Keeps default extended checks and registers additional `ArchRule`s. | The project wants to keep existing checks while enforcing custom rules. |
| `withAdditionalVerifications(...)` | Uses the passed `ArchRule` list in place of the default registered extended check group. | The project actively manages its own extended check suite and wants to replace the default suite. |
| `withoutAdditionalVerifications()` | Disables the extended checks registered by default. | Only use when the team has assessed the impact and has a clear reason to drop that check group. |

An easy point of confusion is that `withAdditionalVerifications` has "Additional" in its name, yet its behavior replaces the default extended checks. If you want to keep default checks and append custom rules, use `andAdditionalVerifications`.

The options above do not remove Spring Modulith's core module structure checks. Disabling extended checks does not mean disabling all of `ApplicationModules.verify()`.

## 3. Choosing Configuration by Project Goal

### Project Needs a Basic Architectural Guardrail

For a new application or a modular monolith with fairly clear boundaries, first use the parameterless `verify()`. This is easy to read, low-configuration, and helps the team catch critical errors: circular dependencies, internal package access, and disallowed dependencies.

Only extend when the team identifies an additional rule with clear business or technical value. Adding many rules merely to increase check count can make the test suite hard to maintain and produce unhelpful warnings.

### Project Needs to Keep Defaults and Add Custom Rules

Suppose the system has `web` and `persistence` packages. The team wants every class in `web` to go through business classes instead of depending directly on `persistence`. This is a project layering rule, which can be expressed with an ArchUnit `ArchRule`:

```java
import static com.tngtech.archunit.lang.syntax.ArchRuleDefinition.noClasses;

import com.tngtech.archunit.lang.ArchRule;
import org.springframework.modulith.core.ApplicationModules;
import org.springframework.modulith.core.VerificationOptions;

class ModularityTests {

    private static final ArchRule webMustNotAccessPersistence = noClasses()
            .that().resideInAPackage("..web..")
            .should().dependOnClassesThat()
            .resideInAPackage("..persistence..");

    void verifyModuleStructure() {
        var options = VerificationOptions.defaults()
                .andAdditionalVerifications(webMustNotAccessPersistence);

        ApplicationModules.of(Application.class).verify(options);
    }
}
```

In this example, `andAdditionalVerifications` preserves the default extended checks and appends the layering rule. Package patterns in `resideInAPackage` must match the application's actual package structure; adjust `..web..` and `..persistence..` according to your project conventions.

Other custom rules that may fit a team's goals include:

- HTTP interface packages must not directly call data access adapters.
- Business modules must not depend on deployment configuration packages.
- Shared components may only depend on agreed foundation modules.
- External adapters must comply with the chosen dependency direction in hexagonal architecture.

Each rule should describe an explainable architectural decision. If a rule is already protected by Spring Modulith via module boundaries, consider avoiding adding a duplicate check.

### Project Wants to Replace the Default Extended Check Suite

A team may want to use an explicitly chosen set of jMolecules rules, such as hexagonal architecture checks. When the intent is to replace the default extended check group, the configuration can be written as:

```java
import org.jmolecules.archunit.JMoleculesArchitectureRules;
import org.springframework.modulith.core.ApplicationModules;
import org.springframework.modulith.core.VerificationOptions;

class ModularityTests {

    void verifyHexagonalArchitecture() {
        var hexagonal = JMoleculesArchitectureRules.ensureHexagonal();

        var options = VerificationOptions.defaults()
                .withAdditionalVerifications(hexagonal);

        ApplicationModules.of(Application.class).verify(options);
    }
}
```

`withAdditionalVerifications` replaces the default registered extended check group with the `hexagonal` rule above. Therefore, choose it when the team genuinely wants to manage the extended check suite this way. If the goal is to keep all default checks and add hexagonal checks, switch to `andAdditionalVerifications(hexagonal)`.

The `JMoleculesArchitectureRules` type and `ensureHexagonal()` method are only usable when the project has declared the jMolecules ArchUnit dependency that provides them. If the dependency is not present yet, add the proper library and version compatible with your project's Spring Modulith before compiling the example.

### Project Needs to Disable Automatic Extended Checks

In some legacy projects, the classpath may contain libraries that automatically activate extended checks even though the team is not ready to enforce those rules. If you have evaluated the impact and decided to disable just the extended check group, you can use:

```java
var options = VerificationOptions.defaults()
        .withoutAdditionalVerifications();

ApplicationModules.of(Application.class).verify(options);
```

Only choose this approach when the team clearly understands which checks are disabled and has an appropriate replacement plan if they protect an important architectural decision. In projects requiring long-term architectural control, prefer fixing the classpath or explicitly configuring the rule set so a dependency cannot accidentally alter verification results.

## 4. Choosing `verify()` or `detectViolations()`

The next goal is deciding how to handle verification results:

| Need | Suitable API | Result |
|---|---|---|
| Want to check and fail the test immediately on violations | `verify()` or `verify(options)` | Throws an exception when violations are detected. |
| Want to obtain the violation list to classify, log, or filter approved exceptions | `detectViolations()` or `detectViolations(options)` | Returns `Violations` for further processing. |
| Want to always re-run checks when evaluating a different set of options | `detectViolations(options)` | Executes checks on every call. |

`verify()` and `verify(options)` run checks unless verification has already been performed on that `ApplicationModules` instance. By contrast, `detectViolations()` and `detectViolations(options)` always run checks. Therefore, when a check flow needs to test multiple configurations or collect results repeatedly, `detectViolations(options)` expresses the intent more clearly.

For example, during the migration of a legacy system, a team wants to collect violations before deciding whether to block the build. You can retrieve the results and handle reviewed exceptions:

```java
var violations = ApplicationModules.of(Application.class)
        .detectViolations(options);

violations
        .filter(violation -> !isApprovedTemporaryException(violation))
        .throwIfPresent();
```

`isApprovedTemporaryException` is a project-defined function to identify exceptions with an owner, reason, and resolution deadline. Do not filter out violations merely to turn the build green; every exception must be recorded and revisited.

## 5. Decision-Making Process

You can use the following workflow when designing an architecture check suite for a project:

```mermaid
flowchart TD
    A[Identify verification goal] --> B{Only core module rules needed?}
    B -->|Yes| C["Use ApplicationModules.verify()"]
    B -->|No| D{Keep default additional checks?}
    D -->|Yes| E["Use defaults().andAdditionalVerifications(...)"]
    D -->|No, want to replace| F["Use defaults().withAdditionalVerifications(...)"]
    D -->|No, want to disable| G["Use defaults().withoutAdditionalVerifications()"]
    C --> H{Need to process violation list?}
    E --> H
    F --> H
    G --> H
    H -->|No, need fail-fast| I["Call verify(options)"]
    H -->|Yes, need to classify or filter| J["Call detectViolations(options)"]
```

This workflow helps the team answer three questions before writing configuration:

1. Does the rule to verify already belong to Spring Modulith's core structural checks?
2. If it is an extended check, does the team want to keep, replace, or disable the checks registered by default?
3. When violations occur, should the build fail immediately or does the team need to retrieve the list for controlled handling?

## 6. Organizing Configuration for Consistent CI

As the rule set grows, consolidate the configuration into a shared method or architecture test class. Tests should not arbitrarily create different `VerificationOptions` sets without reason, because the same commit could be evaluated against inconsistent standards.

For example, you can extract option creation into a method:

```java
static VerificationOptions projectVerificationOptions() {
    return VerificationOptions.defaults()
            .andAdditionalVerifications(webMustNotAccessPersistence);
}
```

Then use the same configuration in the architecture test:

```java
@Test
void applicationModulesShouldRespectArchitecture() {
    ApplicationModules.of(Application.class)
            .verify(projectVerificationOptions());
}
```

To ensure CI provides reliable feedback, the team should:

- Run architecture checks along with the project's automated testing lifecycle.
- Name rules after the forbidden behavior or the architectural decision they protect.
- Explain the reason whenever replacing or disabling default extended checks.
- Review temporary exceptions and remove them once the root cause is fixed.
- Check jMolecules dependencies on the classpath when verification results change unexpectedly.

## 7. Common Selection Mistakes

| Inappropriate Choice | Consequence | How to Adjust |
|---|---|---|
| Creating options for every project when only module boundaries need checking | Increases configuration without increasing verification value | Start with the default `verify()`. |
| Using `withAdditionalVerifications` when wanting to keep default extended checks | Default checks are replaced | Use `andAdditionalVerifications`. |
| Disabling extended checks because of a hard-to-fix error | May skip important architectural rules | Identify the error source, fix dependencies, or intentionally add a replacement rule set. |
| Calling `verify()` and expecting subsequent calls on the same instance to re-run with different options | Checks may not execute again | Use `detectViolations(options)` when execution is needed every time. |
| Filtering out violations without reason, owner, or deadline | Architectural debt becomes hidden | Manage exceptions with an owner and removal plan. |

## 8. Self-Evaluating Your Choice

For an e-commerce modular monolith, the team has declared `allowedDependencies` and wants Spring Modulith to keep checking cycles and internal package access. At the same time, the team wants to forbid the `web` package from depending directly on `persistence`, while keeping all jMolecules checks currently running from the classpath. The appropriate choice is to create `VerificationOptions.defaults()`, call `andAdditionalVerifications` with the `ArchRule` for the layering rule, and pass the options into `ApplicationModules.verify(options)`.

If the team wants to collect all violations to display a report during a transition period, use `detectViolations(options)` and filter only explicitly approved exceptions. If the project only needs core module rules, `ApplicationModules.verify()` remains the concise and appropriate choice.

## References

- [Spring Modulith – Verifying Application Module Structure](https://docs.spring.io/spring-modulith/reference/verification.html)
- [Javadoc – VerificationOptions](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/core/VerificationOptions.html)
- [Javadoc – ApplicationModules](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/core/ApplicationModules.html)
