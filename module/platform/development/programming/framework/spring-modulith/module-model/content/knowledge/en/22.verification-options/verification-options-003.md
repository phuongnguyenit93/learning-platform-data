# Disabling or Changing Built-in Verification

Spring Modulith provides module model checking through `ApplicationModules`. Calling `verify()` checks core architectural rules: the module graph has no cycles, modules only access API packages of other modules, and dependencies must be in the allow-list if a module declares one. If jMolecules ArchUnit is on the classpath, Spring Modulith can also run additional verifications from that library.

When you need to change how verification works, distinguish Spring Modulith's core rules from the group of additional verifications. `VerificationOptions` adjusts the additional group; the `detectViolations()` API allows selectively handling violations. These mechanisms have different scopes and are not ways to make a cyclic module graph valid.

## 1. Default Verification Is Invoked Explicitly

An architecture test typically looks like this:

```java
package com.acme.shop;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModularityTests {

    @Test
    void verifiesModuleStructure() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

`ApplicationModules.of(ShopApplication.class)` builds the model from the application's root package. `verify()` executes the built-in checks and throws an error if violations are detected. When the test fails, violation details help identify the source module, target module, and offending relationship.

You should place this test in the test source set and run it in CI. That way, changes introducing invalid dependencies are caught during source checks before artifacts are released.

## 2. Temporarily Not Running Verification

Because verification is invoked explicitly, a test that does not call `verify()` will not execute Spring Modulith's built-in checks:

```java
package com.acme.shop;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModuleInspectionTests {

    @Test
    void inspectsModulesWithoutRunningVerification() {
        ApplicationModules modules = ApplicationModules.of(ShopApplication.class);

        // Intentionally do not call modules.verify().
    }
}
```

This is the difference between building the model and verifying the model. `ApplicationModules.of(…)` builds the module model; `verify()` is what executes the built-in rule set. If you omit `verify()`, the test above no longer guarantees the module graph complies with architectural rules. Omitting the call only affects that test; if the project has another verification mechanism, such as checks in runtime support or a separate test, that mechanism can still run.

In some situations, a team may need to pause running architecture tests to investigate an issue or perform a major refactoring. Manage that at the test runner or CI level, documenting the reason and when it will be re-enabled. Do not silently delete the test or remove the `verify()` call because subsequent changes will lose protection.

## 3. Passing VerificationOptions When Calling verify

Spring Modulith provides `VerificationOptions` to represent options used during verification. You can pass options explicitly into `verify(…)`:

```java
package com.acme.shop;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;
import org.springframework.modulith.core.VerificationOptions;

class ModularityTests {

    @Test
    void verifiesModuleStructureWithExplicitOptions() {
        ApplicationModules modules = ApplicationModules.of(ShopApplication.class);

        modules.verify(VerificationOptions.defaults());
    }
}
```

`VerificationOptions.defaults()` creates the default options. Since Spring Modulith 1.4, the API provides methods to change the additional verifications group:

```java
var options = VerificationOptions.defaults()
        .withoutAdditionalVerifications();

ApplicationModules.of(ShopApplication.class).verify(options);
```

`withoutAdditionalVerifications()` disables the additional verifications registered by default, such as jMolecules rules when that library is on the classpath. This method does not disable Spring Modulith's three core rules: cycle checking, API access, and allowed dependencies.

If you want to replace the default additional verifications group with a custom group, use `withAdditionalVerifications(…)`. If you want to keep the default group and add new rules, use `andAdditionalVerifications(…)`:

```java
var hexagonal = JMoleculesArchitectureRules.ensureHexagonal(VerificationDepth.STRICT);

var replaceDefaults = VerificationOptions.defaults()
        .withAdditionalVerifications(hexagonal);

var extendDefaults = VerificationOptions.defaults()
        .andAdditionalVerifications(hexagonal);

ApplicationModules.of(ShopApplication.class).verify(replaceDefaults);
ApplicationModules.of(ShopApplication.class).verify(extendDefaults);
```

The jMolecules example requires the corresponding jMolecules ArchUnit dependency and the `JMoleculesArchitectureRules`, `VerificationDepth` imports from that library. If the library is not on the classpath, the default jMolecules verifications are not activated either. `withAdditionalVerifications(…)` replaces the default additional group; `andAdditionalVerifications(…)` appends rules to that group.

Do not invent system property names or assume there is a global flag like `verification.enabled=false`. `VerificationOptions` controls the additional verifications group; to adjust core module rules, edit the corresponding module metadata or architectural contract.

## 4. Intentionally Filtering Violations with detectViolations

Normally, `verify()` throws an exception when any architectural violation exists. If you need to handle or ignore certain specific violations during a transition period, use `detectViolations()` to retrieve the violation set, filter it, and only then decide whether to throw an error:

```java
var violations = ApplicationModules.of(ShopApplication.class)
        .detectViolations()
        .filter(violation -> shouldFailBuild(violation));

violations.throwIfPresent();
```

`shouldFailBuild(…)` here is a project-defined predicate: it returns `true` for violations that should still fail the test. Restrict exemptions to exact known violations, accompanied by a reason and removal deadline. Do not filter on overly broad message substrings because a wording change could cause the ignore rule to behave unexpectedly.

You can pass `VerificationOptions` into `detectViolations(…)` just like with `verify(…)`. This is useful when you want to control additional verifications while also processing violation results according to project policy.

## 5. Changing Architectural Rules Instead of Hiding Errors

Many cases that look like they need verification disabled actually happen because the module model does not yet accurately describe the architectural intent. In those cases, update the module's metadata or contract so the rules accurately reflect the design.

**Allow an intentional dependency.** If `orders` truly needs the API of `inventory`, declare the dependency in `package-info.java` of `orders`:

```java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = "inventory"
)
package com.acme.shop.orders;
```

If only a Named Interface is needed, declare the exact name, for example `inventory::api`. This clarifies the allowed relationship instead of skipping dependency checks.

**Expose the contract that needs to be shared.** If another module needs a sub-package, mark that package with `@NamedInterface` and only allow consumers to depend on the appropriate named interface. Do not open all internal packages just to make the test pass.

**Adjust module detection when package structure differs from default conventions.** If the modules' root packages are not organized according to the default structure, provide an appropriate `ApplicationModuleDetectionStrategy`. A detection strategy changes how Spring Modulith recognizes modules; it is not a switch to skip verification.

**Exclude only code outside the architectural scope.** If certain technical classes truly do not belong to the model under verification, you can use an exclusion predicate when creating `ApplicationModules`. Choose a narrow enough package pattern so business classes are not missed. Exclusion keeps matching classes outside the inspection scope, so document the reason clearly.

## 6. Distinguishing VerificationOptions, Module Metadata, and Exclusion

These mechanisms solve different problems:

| Mechanism | Role | When to Use |
|---|---|---|
| `VerificationOptions` | Replaces, extends, or disables the additional verifications group | When you need to adjust additional rules, e.g., jMolecules integration |
| `detectViolations()` | Returns the violation set for filtering before throwing | When you need to exempt specific identified violations during a transition period |
| `@ApplicationModule` and `allowedDependencies` | Describes architecturally allowed dependency relationships | When a dependency between two modules is intentional and must be declared |
| `@NamedInterface` | Specifies which sub-package is exposed API | When consumers should only use a specific group of contracts |
| `ApplicationModuleDetectionStrategy` | Determines which packages are recognized as modules | When the package structure does not match default detection |
| Exclusion predicate | Excludes matching classes from inspection scope | When specific technical code falls outside the scope to verify |

Do not use one mechanism in place of another. For example, `allowedDependencies` does not turn an internal package into public API; `@NamedInterface` does not permit an undeclared dependency; exclusion does not fix an incorrect dependency relationship.

## 7. Keeping the Architecture Test Valuable in CI

When changing verification options or adjusting how tests run, ensure CI still runs architecture checks on the right source set and artifacts to be released.

A minimal test configuration can keep the `verify()` call in a dedicated test class:

```java
package com.acme.shop;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModuleArchitectureTests {

    @Test
    void applicationModulesMustBeValid() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

Name the test to make clear it is an architecture gate. If CI has multiple test groups, you can tag or group it to run separately, but the pipeline protecting the main branch must still execute this test group. When a step temporarily skips tests, track re-enabling it and do not treat that build as fully verified architecturally.

When the test fails, prioritize fixing the root cause: adjust the API, Named Interface, allow-list, dependency direction, or detection strategy. Only change verification options when there is a specific reason and you understand which checks are affected.

## 8. Process for Choosing How to Adjust

When an architecture test fails, follow this sequence:

1. Read the full violation message and identify the failing rule.
2. Check whether the offending dependency or package matches architectural intent.
3. If the dependency is valid, declare it with `allowedDependencies` and expose the proper API via the root package or a Named Interface.
4. If Spring detects the module base package incorrectly, adjust the detection strategy.
5. If a group of classes truly lies outside the verification scope, consider a narrowly scoped exclusion predicate.
6. Only change `VerificationOptions` when customizing the verification run is needed and you have confirmed the API in your version.
7. Re-run the architecture test and related tests; confirm CI still executes this check.

Do not drop all verification just because one dependency has not been described properly. Disabling checks can allow cycles, internal package access, or unintended dependencies to persist unnoticed over the long term.

## 9. Self-Check Exercise

For the `com.acme.shop` application, choose the appropriate mechanism for each case:

| Scenario | Mechanism to Consider | Reason |
|---|---|---|
| Want to verify default architectural rules in CI | `ApplicationModules.verify()` | Activates the built-in verification suite |
| Want to disable default additional verifications from the classpath | `VerificationOptions.defaults().withoutAdditionalVerifications()` | Preserves Spring Modulith's core rules |
| Want to replace default additional verifications with custom rules | `withAdditionalVerifications(…)` | Replaces the default additional group |
| Want to add rules to the default additional verifications group | `andAdditionalVerifications(…)` | Keeps the default group and extends verification |
| Want to filter specific violations before failing the test | `detectViolations().filter(…).throwIfPresent()` | Only exempts violations identified by the predicate |
| A dependency on `inventory` is valid and should be explicitly noted | `allowedDependencies` | Describes allowed dependencies |
| Consumer only needs the `inventory.api` package | `@NamedInterface` and corresponding allow-list | Exposes a narrowly scoped contract |
| Business package is not detected under default structure | `ApplicationModuleDetectionStrategy` | Adjusts how modules are detected |
| A specific technical package is outside inspection scope | Exclusion predicate | Skips only the selected classes |
| Want to pause running the architecture test during an investigation | Controlled test runner/CI configuration | Verification is an explicit call in the test |

Create an architecture test that calls `verify()`, then try changing an intentional dependency using `allowedDependencies`. Observe the difference between properly declaring the relationship and skipping verification. Finally, check the pipeline again to make sure the architecture test still runs in the regular CI flow.
