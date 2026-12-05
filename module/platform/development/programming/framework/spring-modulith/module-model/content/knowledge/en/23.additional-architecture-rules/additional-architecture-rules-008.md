# Evaluating the Cost of Running Additional Rules

Spring Modulith allows adding ArchUnit rules to `ApplicationModules.verify()` via `VerificationOptions`. These rules help verify architecture at the class and package levels—for instance, ensuring the domain does not depend on infrastructure or adapters follow the dependency direction of Hexagonal Architecture. As the number of rules grows, verification time may also increase. Teams therefore need to understand where the cost comes from, how to measure it properly, and how to optimize while preserving important architectural constraints.

The cost of a verification run is not merely the number of rules. Module model size, the number of imported classes, predicate breadth, the number of dependency types to analyze, and how many times tests invoke verification all affect execution time. A simple rule over a narrow scope can be cheaper than multiple complex rules scanning the entire codebase.

## 1. Understand what contributes to verification time

An architecture test typically has two main phases:

1. **Building the module model:** `ApplicationModules.of(ShopApplication.class)` analyzes packages and bytecode to build the model of application modules, types, and dependency relationships.
2. **Running verification:** `verify()` checks Spring Modulith's module rules and the additional verifications configured via `VerificationOptions`.

This can be represented simply:

```text
ApplicationModules.of(...)
        |
        v
Import and build Java type model
        |
        v
ApplicationModules.verify(options)
        |
        +--> Spring Modulith module rules
        |
        +--> Default jMolecules verifications (if integrated)
        |
        +--> Additional project-registered ArchRules
        |
        v
Verification results / violations
```

Distinguishing these two phases is crucial. If the test is slow due to importing an overly broad root package, adding or removing an ArchRule may not address the largest cost. Conversely, if the model is built quickly yet one rule scans many type relationships, that specific rule should be examined.

`ApplicationModules` analyzes code structure without starting a full Spring `ApplicationContext`. Thus, do not confuse architecture test duration with `@SpringBootTest` startup time. If a test starts the entire application, that startup time is a separate cost that must be measured independently.

## 2. Factors affecting cost

| Factor | Why it increases time | Signs to watch for |
| --- | --- | --- |
| Overly broad root package scope | Many classes and packages are included in the type model | Model contains packages outside the application or internal libraries not needing verification |
| Large number of classes | ArchUnit has many types and dependency relations to analyze | Model import time grows alongside codebase size |
| Broadly scoped rules | Predicates must evaluate many classes or dependency edges | Global rules run slower than rules selecting only needed packages |
| Multiple overlapping rules | The same set of types/dependencies is traversed repeatedly by multiple rules | Time increases when adding similar rules even if each rule is simple |
| Complex conditions | Checking hierarchies, annotations, generics, or deep dependencies requires extra analysis | Custom rules run slower than simple predicate rules |
| Repeated verification calls | Each call may re-run checks on the same model | Multiple test classes calling `verify()` with the same options |
| jMolecules integration on classpath | Default integrated verifications may be added | Timing changes after adding jMolecules artifacts to the test classpath |

There is no fixed timing formula applicable to every project. A useful heuristic is viewing cost as scaling with the size of the checked type set, the number of dependency relations rules inspect, and how often rules execute. This is a mental model for finding bottlenecks, not a promise about implementation complexity.

## 3. Separate model creation cost from rule execution cost

When measuring, record the time to create `ApplicationModules` separately from the time to run `verify(options)`. Simple diagnostic example:

```java
package com.acme.shop;

import org.springframework.modulith.core.ApplicationModules;
import org.springframework.modulith.core.VerificationOptions;

class VerificationTimingSample {

    void measure() {
        long modelStarted = System.nanoTime();
        ApplicationModules modules = ApplicationModules.of(ShopApplication.class);
        long modelNanos = System.nanoTime() - modelStarted;

        VerificationOptions options = VerificationOptions.defaults();

        long verificationStarted = System.nanoTime();
        modules.verify(options);
        long verificationNanos = System.nanoTime() - verificationStarted;

        System.out.printf(
                "model=%d ms, verification=%d ms%n",
                modelNanos / 1_000_000,
                verificationNanos / 1_000_000
        );
    }
}
```

This is an exploratory measurement to identify which phase warrants attention. A single run is insufficient to draw conclusions because the JVM has warm-up, JIT compilation, filesystem caches, and background load. Run multiple iterations under identical conditions, discard warm-up runs, and compare medians or timing distributions.

If `model` accounts for most of the time, review the root package, classpath, and imported type count. If `verification` dominates, check the number of rules, predicate breadth, and how many times `verify()` is called.

## 4. Measure the incremental cost of a rule

To see how much a new rule slows down verification, compare the same module model with two option sets:

Suppose `domainMustNotDependOnAdapters` is an `ArchRule` declared earlier:

```java
var baseline = VerificationOptions.defaults();

var candidate = VerificationOptions.defaults()
        .andAdditionalVerifications(domainMustNotDependOnAdapters);
```

`baseline` retains the default additional verifications. `candidate` keeps the default rules and adds the new rule. As a result, the difference mainly comes from the added rule rather than accidentally comparing two unrelated verification sets.

You can reuse the same `ApplicationModules` instance in the measurement:

```java
ApplicationModules modules = ApplicationModules.of(ShopApplication.class);

// Run warm-up before recording measurements.
modules.verify(baseline);
modules.verify(candidate);

long baselineStarted = System.nanoTime();
modules.verify(baseline);
long baselineNanos = System.nanoTime() - baselineStarted;

long candidateStarted = System.nanoTime();
modules.verify(candidate);
long candidateNanos = System.nanoTime() - candidateStarted;

long addedCostNanos = candidateNanos - baselineNanos;
```

This snippet illustrates isolating relative cost. For rigorous measurement, repeat across multiple rounds, alternate baseline/candidate order, or use separate JVM forks to reduce JIT and execution-order effects. Do not use a negative delta or an unusually fast run to conclude a rule has zero cost.

If you want to evaluate a new rule against strictly core verifications, you can try `withoutAdditionalVerifications()` in a diagnostic measurement. However, that baseline omits default additional verifications such as jMolecules integration if present. Do not treat that result as representative of actual CI configuration if CI still runs the default rules.

## 5. Narrow rule scope before optimizing conditions

A rule typically starts by selecting the set of classes subject to verification. If a predicate selects every class in the application, ArchUnit must inspect a larger set than necessary. Specify concrete source and target packages.

For example, a broad rule:

```java
import static com.tngtech.archunit.lang.syntax.ArchRuleDefinition.noClasses;

import com.tngtech.archunit.lang.ArchRule;

ArchRule noDomainToInfrastructure = noClasses()
        .should().dependOnClassesThat()
        .resideInAPackage("..infrastructure..");
```

This rule applies the condition to all imported classes. If the intent is only controlling the domain of the `order` module, restrict the source package:

```java
import static com.tngtech.archunit.lang.syntax.ArchRuleDefinition.noClasses;

import com.tngtech.archunit.lang.ArchRule;

ArchRule orderDomainMustNotDependOnInfrastructure = noClasses()
        .that().resideInAPackage("com.acme.shop.order.domain..")
        .should().dependOnClassesThat()
        .resideInAnyPackage(
                "com.acme.shop.order.infrastructure..",
                "com.acme.shop.order.adapter.."
        );
```

The second rule expresses the exact scope needing protection. It avoids applying `order`'s domain constraint to unrelated packages. Still, narrowing scope is only valid when it reflects the intended architecture; do not restrict packages to hide violations elsewhere.

For a rule shared across multiple modules, you can declare patterns along a uniform namespace, such as `..domain..` and `..adapter..`. Ensure patterns do not inadvertently skip modules with different package layouts.

## 6. Avoid registering redundant overlapping rules

Some rules may repeat the same check under different names:

Suppose the three `ArchRule` instances below were defined separately according to project policies:

```java
var options = VerificationOptions.defaults()
        .andAdditionalVerifications(
                domainMustNotDependOnAdapters,
                domainMustNotDependOnInfrastructure,
                domainMustNotDependOnPersistence
        );
```

If rules share the same source scope and have overlapping target scopes, the same group of dependencies may be evaluated multiple times. Check whether they can be expressed with one clearer rule:

```java
ArchRule domainMustNotDependOnTechnicalAdapters = noClasses()
        .that().resideInAPackage("..domain..")
        .should().dependOnClassesThat()
        .resideInAnyPackage(
                "..adapter..",
                "..infrastructure..",
                "..persistence.."
        );
```

Merging rules should only be done when the conditions carry the same architectural meaning and diagnostics remain clear enough. If three rules represent three independent architectural decisions, keeping them separate can make error messages and ownership easier to understand. The goal is eliminating redundant checks, not minimizing rule count at all costs.

## 7. Reuse the module model and option set

If multiple tests in the same architecture test suite rebuild `ApplicationModules` and run the same rule set, model import costs can repeat. You can place the shared model and options at the test class or test fixture level:

```java
package com.acme.shop;

import static com.tngtech.archunit.lang.syntax.ArchRuleDefinition.noClasses;

import com.tngtech.archunit.lang.ArchRule;
import org.jmolecules.archunit.JMoleculesArchitectureRules;
import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;
import org.springframework.modulith.core.VerificationOptions;

class ArchitectureTests {

    private static final ArchRule domainMustNotDependOnAdapters = noClasses()
            .that().resideInAPackage("..domain..")
            .should().dependOnClassesThat()
            .resideInAPackage("..adapter..");

    private static final ApplicationModules MODULES =
            ApplicationModules.of(ShopApplication.class);

    private static final VerificationOptions OPTIONS =
            VerificationOptions.defaults()
                    .andAdditionalVerifications(
                            JMoleculesArchitectureRules.ensureHexagonal(),
                            domainMustNotDependOnAdapters
                    );

    @Test
    void verifiesArchitecture() {
        MODULES.verify(OPTIONS);
    }
}
```

This example illustrates creating the model and options once within the same test class. If split across multiple test classes or test tasks, check whether the framework/test runner actually shares instances; do not assume automatic caching across JVMs or classloaders. Reusing one `ApplicationModules` object within the same suite avoids rebuilding the model multiple times, though each `verify()` call still executes the configured verifications.

Therefore, a centralized architecture test is usually easier to manage than calling `verify()` in every business test. Business tests should focus on behavior; the architecture suite is responsible for running the intended architectural rule set.

## 8. Choose the right `VerificationOptions`

The different ways of configuring options directly affect how many rules run:

| API | Effect | When to use |
| --- | --- | --- |
| `defaults()` | Uses default additional verifications; may include matching jMolecules integration on the classpath | Standard configuration for most architecture tests |
| `andAdditionalVerifications(rules…)` | Keeps default additional verifications and adds new rules | When expanding coverage |
| `withAdditionalVerifications(rules…)` | Replaces default additional verifications with the passed-in set | Only when intentionally managing the entire additional rule set |
| `withoutAdditionalVerifications()` | Disables default additional verifications | Diagnostics or special configurations with clear justification |

Do not use `withAdditionalVerifications()` just to reduce runtime if doing so accidentally drops jMolecules checks the team still needs. Similarly, do not use `withoutAdditionalVerifications()` as the default CI configuration simply because it runs faster. Time optimization must preserve the architectural constraints the project commits to.

## 9. Pay attention to default verifications from jMolecules

When corresponding jMolecules dependencies are on the classpath, Spring Modulith may integrate jMolecules' default verifications into `VerificationOptions.defaults()`. Consequently, verification time can change after the team adds jMolecules artifacts, even without changing test code.

Check:

- Which dependency brings `jmolecules-archunit` onto the test classpath.
- Whether DDD annotation artifacts are actually being used.
- Whether the team needs the integrated default verifications.
- Whether any Hexagonal, Layered, or Onion presets are additionally registered.
- Whether a rule is running both via defaults and via manual registration.

Do not remove a dependency solely to reduce runtime if that dependency provides annotations or rules the project needs. If you want to isolate jMolecules' impact, set up a controlled comparison and record the option set for each run.

## 10. Package exclusion can lower cost but also reduces coverage

`ApplicationModules.of(applicationClass, ignoredPredicate)` can exclude certain types from module inspection. Narrowing the import scope can reduce the number of classes rules must evaluate. However, exclusions also reduce how much architecture is verified.

Example:

```java
import com.tngtech.archunit.core.domain.JavaClass;
import org.springframework.modulith.core.ApplicationModules;

ApplicationModules modules = ApplicationModules.of(
        ShopApplication.class,
        JavaClass.Predicates.resideInAPackage("com.acme.shop.generated..")
);
```

Only exclude code clearly identified as outside architectural scope, such as auto-generated code not belonging to business modules. Do not exclude `database`, `persistence`, or a slow module just because it lengthens verification if those packages contain dependencies the team needs to govern.

An overly broad exclusion can drop dependency edges, preventing rules from seeing references the team wants to detect. When using predicates, document the reason, scope, and owner of the ignored area; maintain separate tests if that area still requires verification by other means.

## 11. Measuring locally and in CI

A measurement workflow can follow these steps:

1. Run the current architecture test and record total duration.
2. Separate `ApplicationModules` creation time from `verify(options)` time if locating bottlenecks.
3. Record the number of rules, options, and jMolecules dependencies on the classpath.
4. Add one rule at a time and re-measure under the same conditions.
5. Repeat multiple times, discard warm-up runs, and compare medians instead of relying on a single run.
6. Track both runtime and rule coverage to know whether optimizations sacrifice checks.

In local development, you can run architecture tests standalone for fast feedback. In CI, still run the full agreed verification suite on every change affecting architecture. If tasks must be split, ensure every mandatory rule still executes in branch-protection pipelines.

Do not compare timings between two runs if JDK, heap, worker count, cache state, classpath, or execution machine differ without noting the differences. Build caching can shorten total task time, but that does not mean the ArchRule itself ran faster.

## 12. Keep diagnostics clear when optimizing

An optimization can reduce runtime yet make results harder to act on. For example, combining many rules into one giant predicate can make violation messages unclear about which architectural decision was broken.

Balance three factors:

- **Time:** rules do not scan unrelated packages and do not run redundantly.
- **Coverage:** all critical dependencies and layer boundaries remain checked.
- **Diagnostics:** when tests fail, developers know which module, type, and rule to inspect.

If two rules share the same scope yet represent two distinct policies, keeping them separate may be better. If multiple rules truly overlap and error messages remain clear after merging, merging can reduce dependency traversal passes.

## 13. Common misconceptions

| Claim | Accurate understanding |
| --- | --- |
| `verify()` duration depends only on rule count | Module model size, dependency edge count, predicate breadth, and invocation count also matter |
| Adding rules always increases runtime at the same rate | Rules with different scopes and conditions have different costs |
| Calling `ApplicationModules.of()` once makes all verifications free | Reusing the model avoids re-importing; each `verify()` call still runs the rules |
| `withAdditionalVerifications()` is a safe way to speed up | It replaces the default additional verification set and may accidentally drop coverage |
| `withoutAdditionalVerifications()` disables all module verification | It only disables additional verifications; core module rules still run |
| Excluding slow packages is always a good optimization | Exclusions can hide dependencies and reduce coverage |
| A single `System.nanoTime()` measurement suffices for comparison | Warm-up, multiple runs, and consistent conditions are needed |
| `verify()` should be called in every business test | A focused architecture suite avoids repeatedly running the same rule set |

## 14. Summary

The cost of running additional rules in Spring Modulith comes from building the module model, the number of analyzed types and dependency relations, the breadth/complexity of ArchRules, and how often verification is invoked. Measure `ApplicationModules.of()` and `verify(options)` separately to pinpoint bottlenecks accurately.

To optimize, narrow predicates to packages needing protection, eliminate redundant rules when they genuinely test the same policy, reuse the module model within the same architecture test suite, and avoid calling `verify()` repeatedly across business tests. Compare `VerificationOptions.defaults()` against options extended with `andAdditionalVerifications()` to estimate incremental cost. Only use `withAdditionalVerifications()` or `withoutAdditionalVerifications()` when intentionally modifying the additional rule set and after evaluating coverage.

Finally, do not trade architectural boundaries for a few seconds of build time. A slow rule protecting a critical dependency may be worth keeping; what needs removal is redundant checking, overly broad scope, or unnecessary repeated execution. Put the chosen rule set into CI and monitor both runtime and coverage across changes.

## References

- [Spring Modulith Reference — Verifying Application Module Structure](https://docs.spring.io/spring-modulith/reference/verification.html)
- [Spring Modulith API — `VerificationOptions`](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/core/VerificationOptions.html)
- [Spring Modulith API — `ApplicationModules`](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/core/ApplicationModules.html)
- [ArchUnit User Guide — Performance and Architecture Rules](https://www.archunit.org/userguide/html/000_Index.html)
