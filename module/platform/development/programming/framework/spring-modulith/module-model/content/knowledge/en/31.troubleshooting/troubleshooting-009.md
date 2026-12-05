# Additional Rules Trigger Unexpected Errors

When running `ApplicationModules.verify()`, Spring Modulith checks rules regarding application module boundaries. However, the output may include additional violations that the team did not realize were enabled. One common cause is having the jMolecules ArchUnit integration library on the classpath. When this library is present, Spring Modulith can automatically run jMolecules DDD verification rules alongside core module rules.

In addition, a project may register its own ArchUnit rules or architectural rules from other libraries. Those additional rules can detect violations involving aggregates, entities, value objects, layering, or hexagonal architecture. Therefore, do not assume every violation reported by `ApplicationModules.verify()` is an inter-module dependency error.

In `SPRING_MODULITH_MODULE_MODEL`, this lesson helps identify the source of additional rules, distinguish them from core Spring Modulith verification, inspect the classpath and `VerificationOptions`, read diagnostics accurately, and decide whether to keep, adjust, or intentionally disable additional rules.

## 1. Why do unexpected violations appear?

An architecture test is often written very concisely:

~~~java
import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModularityTests {

    @Test
    void verifiesModuleStructure() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
~~~

Looking at the test, you might think it checks only module cycles, internal package access, and `allowedDependencies`. In practice, the outcome also depends on verification configuration and the classpath the test runs with.

Common causes include:

- The jMolecules ArchUnit library was added directly or transitively to the test classpath.
- An integration dependency pulled in ArchUnit or another rule set.
- The project defined a custom `ArchRule` and passed it to `VerificationOptions`.
- A separate ArchUnit test ran in the same test task and failed, leading the team to mistake its source for Spring Modulith.
- Tests and runtime use different dependency graphs, triggering different rule sets.
- A library version upgrade changed how rules are registered or evaluated.

The key point is to classify violations by source before editing code. A DDD rule might require an aggregate to reference only entities belonging to that aggregate; that is a domain model rule, not a module dependency rule.

## 2. The three core Spring Modulith rules

`ApplicationModules.verify()` checks the core application module constraints:

| Rule | What it protects | Violation example |
|---|---|---|
| No dependency cycles between modules | The module graph must be directed and acyclic | `order → inventory → catalog → order` |
| Access only exposed API packages of other modules | Consumers must not reference internal packages of closed providers | `order` imports `inventory.internal.InventoryRepository` |
| Use only permitted dependencies when an allowlist is declared | Consumers may depend directly only on permitted modules or named interfaces | `order` permits `inventory` yet references `payment` |

These are module structure rules. They can run alongside additional verifications, yet should be recognized separately when reading errors.

## 3. jMolecules ArchUnit can activate extra DDD rules

jMolecules provides annotations and interfaces for expressing DDD concepts such as aggregate roots, entities, value objects, identifiers, and repositories. The `jmolecules-archunit` library provides ArchUnit rules to verify architectural relationships involving those concepts.

Spring Modulith offers optional integration with jMolecules ArchUnit. When the right library is on the classpath, `VerificationOptions.defaults()` can include jMolecules verifications; `ApplicationModules.verify()` and `detectViolations()` apply these additional verifications by default.

Examples of DDD issues that can be detected:

- An entity must declare the aggregate root it belongs to.
- An aggregate root may reference only entities belonging to its own aggregate.
- Aggregate roots and entities should reference other aggregates via associations/identifiers rather than direct references to internals.
- Value objects should not depend on identifiables/entities in ways that violate the corresponding DDD rule.

Specific rule details depend on the resolved jMolecules ArchUnit version. Read the documentation and Javadoc for that exact version rather than assuming all rules behave identically across versions.

Note: using jMolecules DDD annotations and automatically running ArchUnit verification are two separate things. Annotations describe the model; the corresponding ArchUnit library supplies the checking rules. Seeing jMolecules annotations in source code alone is not enough to conclude all extra rules are active.

## 4. Do not confuse DDD rules with all jMolecules architecture rules

jMolecules ArchUnit can provide several rule groups, such as:

- DDD rules for aggregates, entities, value objects, and associations.
- Layered architecture rules.
- Hexagonal architecture rules.
- Onion architecture rules.

Spring Modulith automatically integrates the DDD verifications described in its documentation when the right library is present. Do not assume every layered, hexagonal, or onion rule runs automatically just because `jmolecules-archunit` is on the classpath.

Architectural rules such as hexagonal or layered typically need to be explicitly selected and registered via `VerificationOptions` or run as separate ArchUnit tests. Confirm which rules are actually invoked in the project before changing packages or annotations to make tests pass.

## 5. Distinguish the source of violations

When a test fails, start by classifying the messages:

| Clue | Likely source | What to inspect |
|---|---|---|
| Module cycle, dependency to internal package, dependency not allowed | Spring Modulith core verification | Consumer, provider, package, and `allowedDependencies` |
| Aggregate/entity/value object relationship | jMolecules DDD ArchUnit rules | DDD annotations/interfaces, ownership, and associations |
| Layer access or adapter/port direction | Registered ArchUnit/jMolecules architecture rule | Layer stereotypes and reference direction |
| Rule with a project-defined name | Custom `ArchRule` | Rule condition and matched packages/classes |
| Another test with `@ArchTest` | Standalone ArchUnit test | Test class, rule field, and rule description |

A single composite exception can contain violations from multiple groups. Do not fix all of them in the same way, such as adding `allowedDependencies` or switching a module to `OPEN`.

## 6. Inspect the dependency graph before investigating source code

When violations appear unexpectedly after adding a library, compare the dependency graph before and after the change.

With Gradle:

~~~bash
./gradlew dependencyInsight --dependency jmolecules-archunit --configuration testRuntimeClasspath
~~~

Inspect other jMolecules dependencies:

~~~bash
./gradlew dependencies --configuration testRuntimeClasspath
~~~

With Maven:

~~~bash
mvn dependency:tree -Dincludes=org.jmolecules
~~~

Note:

- Dependencies may be added directly or transitively.
- An artifact may appear only on the test classpath.
- Versions may be managed by a BOM or overridden.
- Test runtime and production runtime classpaths can differ.
- Removing an artifact may drop automatic rules, yet can also remove annotations, integrations, or other behavior the application relies on.

Do not remove a dependency solely because it turns a test red. First determine what brought the dependency in and whether the project intentionally uses jMolecules concepts.

## 7. Check default `VerificationOptions`

Spring Modulith provides `VerificationOptions` to customize additional verifications.

~~~java
import org.springframework.modulith.core.VerificationOptions;

VerificationOptions options = VerificationOptions.defaults();
~~~

`defaults()` builds the default verification configuration and includes jMolecules verifications if they are present on the classpath.

`VerificationOptions` and the `verify(options)` / `detectViolations(options)` overloads were introduced in Spring Modulith 1.4. If the project uses an older version, consult the Javadoc for that exact release before copying these customization examples.

Consequently, the exact same test snippet can yield different outcomes when:

- The classpath previously lacked `jmolecules-archunit`.
- A new dependency pulled in `jmolecules-archunit`.
- Test configuration changed.
- A BOM upgraded the library version and rule behavior changed.

When investigating, check both the code calling `verify()` and the `VerificationOptions` passed into it. If no options are passed, default behavior depends on the classpath.

## 8. Add rules while preserving default rules

If a project wants to add its own ArchUnit rules while keeping default verifications, use `andAdditionalVerifications()`.

The example below illustrates a rule restricting a domain package to depend only on domain packages, Java types, and a designated shared package:

~~~java
import org.junit.jupiter.api.Test;
import com.tngtech.archunit.lang.ArchRule;
import org.springframework.modulith.core.ApplicationModules;
import org.springframework.modulith.core.VerificationOptions;

import static com.tngtech.archunit.lang.syntax.ArchRuleDefinition.classes;

class ModularityTests {

    @Test
    void verifiesModulesAndDomainDependencies() {
        ArchRule domainRule = classes()
                .that().resideInAPackage("..domain..")
                .should().onlyDependOnClassesThat()
                .resideInAnyPackage(
                        "..domain..",
                        "java..",
                        "..shared..");

        VerificationOptions options = VerificationOptions.defaults()
                .andAdditionalVerifications(domainRule);

        ApplicationModules.of(ShopApplication.class).verify(options);
    }
}
~~~

The rule above is only an example. Adjust package patterns to match your project structure and verify that allowed dependencies truly belong to the chosen architectural contract.

`andAdditionalVerifications()` keeps default additional verifications and appends the new rule. This is the right option when you want to extend checks without accidentally dropping default rules discovered from the classpath.

## 9. Understand the difference between `andAdditionalVerifications` and `withAdditionalVerifications`

These two methods have similar names yet different semantics:

| Method | Behavior |
|---|---|
| `andAdditionalVerifications(rule)` | Adds new rules alongside default additional verifications |
| `withAdditionalVerifications(rule)` | Redefines the additional verification set; default additional verifications are replaced |
| `withoutAdditionalVerifications()` | Disables additional verifications registered by default |
| `defaults()` | Builds default options, including jMolecules verifications if on the classpath |

Example:

~~~java
VerificationOptions options = VerificationOptions.defaults()
        .andAdditionalVerifications(domainRule);
~~~

This snippet preserves default additional rules and adds `domainRule`.

By contrast:

~~~java
VerificationOptions options = VerificationOptions.defaults()
        .withAdditionalVerifications(domainRule);
~~~

This snippet replaces the default additional verification set with `domainRule`. If jMolecules DDD verifications were included by `defaults()`, they will no longer be in the additional rule set run with these options.

This is an easy source of confusion: a team adds a custom rule and inadvertently drops the default additional rules, or assumes `withAdditionalVerifications()` appends when it actually replaces.

## 10. Temporarily disable additional verifications to isolate the issue

When you suspect an error comes from an additional rule, you can run a comparison once with additional verifications disabled:

~~~java
import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;
import org.springframework.modulith.core.VerificationOptions;

class VerificationDiagnosticTests {

    @Test
    void checksCoreModuleRulesWithoutAdditionalVerifications() {
        VerificationOptions options = VerificationOptions.defaults()
                .withoutAdditionalVerifications();

        ApplicationModules.of(ShopApplication.class).verify(options);
    }
}
~~~

If the test passes with these options yet fails with `defaults()`, that is useful evidence that the violation lies in the additional verification group. This is an isolation step, not proof that the violation is wrong or can be ignored.

`withoutAdditionalVerifications()` disables only additional verifications registered by default. Core module rules—such as dependency cycles, encapsulation, and `allowedDependencies`—remain Spring Modulith's responsibility.

Production architecture tests should not permanently use options that disable all additional checks solely to turn the pipeline green. If the team decides not to apply a rule, document the rationale and exception scope clearly.

## 11. Use `detectViolations` for detailed investigation

`verify()` throws an exception when violations exist. When you need to analyze or filter results before deciding to fail, use `detectViolations()`:

~~~java
import org.springframework.modulith.core.ApplicationModules;
import org.springframework.modulith.core.VerificationOptions;

var modules = ApplicationModules.of(ShopApplication.class);
var violations = modules.detectViolations(VerificationOptions.defaults());
~~~

`Violations` provides APIs for processing the error set, including filtering violations and calling `throwIfPresent()` for remaining errors.

An example illustrating how to exclude only a clearly identified exception:

~~~java
modules.detectViolations(VerificationOptions.defaults())
        .filter(violation -> !isDocumentedTemporaryException(violation))
        .throwIfPresent();
~~~

`isDocumentedTemporaryException()` is a project-defined predicate; its condition must identify the exact approved violation, with an owner and expiration date. Do not filter by a broad string or suppress all violations from a package, because that can hide new errors as well.

In most projects, it is better to fix the rule or the offending source code rather than maintaining a long-lived ignore list.

## 12. Example: jMolecules DDD rule detects an aggregate reference

Suppose code models aggregates and entities using jMolecules types:

~~~java
import org.jmolecules.ddd.types.AggregateRoot;
import org.jmolecules.ddd.types.Entity;
import org.jmolecules.ddd.types.Identifier;

interface OrderId extends Identifier {
}

interface OrderLineId extends Identifier {
}

interface Order extends AggregateRoot<Order, OrderId> {
}

interface OrderLine extends Entity<Order, OrderLineId> {
}
~~~

In the type-based model, `OrderLine` explicitly declares that it belongs to the `Order` aggregate root. If an entity is declared as belonging to another aggregate, or an aggregate references an entity outside its scope, jMolecules DDD verification can report a violation.

This is not an error caused by the `order` module depending on the `inventory` module. It is an error concerning aggregate modeling and relationships between DDD building blocks.

When addressing it:

1. Identify which rule reported the error.
2. Check aggregate root and entity ownership.
3. Check generic type parameters and identifiers.
4. Check whether cross-aggregate references should switch to `Association` or IDs.
5. Read the jMolecules documentation for the exact version to understand rule semantics.

Do not fix a DDD error by adding a module identifier to `allowedDependencies`; the two rules inspect two different aspects.

## 13. Example: Hexagonal or Layered rules do not appear automatically

A project may use annotations or stereotypes to mark ports, adapters, application services, and domain services. The team wants to verify that the domain does not depend on adapters.

That is an additional architectural rule. Spring Modulith cannot automatically infer every layered/hexagonal variant a project wants to enforce merely from having jMolecules on the classpath.

You can:

- Register the corresponding `ArchRule` via `VerificationOptions`.
- Use jMolecules ArchUnit rule factories if that version provides a suitable rule.
- Write a dedicated ArchUnit test with a clear name and description.

When using jMolecules architecture rule APIs, check the Javadoc for your exact version. Some overloads may be deprecated or change options across releases.

## 14. Distinguish classpath-driven errors from source-driven errors

When an additional rule starts failing after a dependency change, do not rush to alter the domain model. Compare the before and after states:

| Question | If the answer is yes |
|---|---|
| Is there a new `jmolecules-archunit` dependency in test runtime? | Inspect automatically added jMolecules DDD rules |
| Did the BOM or jMolecules version change? | Read release notes and rule semantics of the new version |
| Are there new custom `VerificationOptions`? | Check `withAdditionalVerifications` / `andAdditionalVerifications` |
| Was a new ArchUnit test added? | Identify tests independent from `ApplicationModules.verify()` |
| Do CI and local environments use different classpaths? | Synchronize dependency configurations and profiles |
| Did violations appear only after adding DDD annotations? | Inspect the rule analyzing those annotations/interfaces |

If source code did not change yet tests began failing immediately after a dependency update, the classpath and rule registration are the first two places to investigate.

## 15. Read ArchUnit diagnostics

ArchUnit typically describes the violated rule, the inspected classes, and the dependency or field/method reference that failed the condition. Read the full description instead of looking only at the first class name.

When reading diagnostics, identify:

- The rule name or description of the expected condition.
- Classes matched by the `that()` clause of the rule.
- The dependency/reference rejected by the rule.
- Source location if provided by ArchUnit.
- Whether the rule comes from jMolecules, a custom `ArchRule`, or Spring Modulith core.

For example, an error may say an entity directly references another aggregate root. That points to domain modeling. If an error says a consumer module references a provider's internal package, that is a Spring Modulith encapsulation violation.

Do not edit the mentioned class before identifying the rule. The same class can appear in multiple distinct violations.

## 16. Check differences between test and runtime

Tests typically have their own `testRuntimeClasspath`. Runtime verification at application startup relies on the runtime classpath and the `VerificationOptions` received by runtime auto-configuration.

This can create discrepancies:

- Tests have `jmolecules-archunit`, whereas production runtime does not.
- Production runtime includes an integration artifact that tests lack.
- Tests construct custom `VerificationOptions`, whereas runtime uses defaults.
- Customizations exist only in test sources.

When tests fail while startup succeeds, or vice versa, compare the actual classpaths and verification configuration. Do not assume both environments execute the exact same set of rules.

If the same rule must apply in both tests and runtime, move the required configuration into production configuration using APIs supported by your Spring Modulith version, and verify behavior via both tests and startup tests.

## 17. Decide whether to keep, fix, or remove an additional rule

After identifying a rule's source, evaluate what it means:

| Situation | Action |
|---|---|
| The rule protects a DDD invariant the project genuinely follows | Fix the domain model to comply |
| The rule reflects an agreed architectural decision | Keep the rule and fix offending source code |
| The rule does not fit the architecture the project chose | Do not register that rule or configure options intentionally |
| The rule is too strict for the current migration stage | Narrow scope or record a narrow exception with owner and expiration |
| The rule duplicates another check | Choose one clear check source to avoid duplicate diagnostics |
| The rule was pulled in unintentionally via a transitive dependency | Identify the dependency owner; adjust dependency graph after evaluating impact |

Do not remove a rule solely because it uncovers many violations. If the rule reflects a genuine architectural decision, those errors may represent long-standing issues that simply were not checked automatically before.

## 18. Manage exceptions in a controlled way

If a violation cannot be fixed immediately, the exception must stay narrowly scoped:

- Specify the exact exempted rule and class/reference.
- Record the business or technical reason.
- Assign an owner.
- Link an issue or remediation plan.
- Set a review expiration date.
- Do not suppress all violations of a module or package.

When using `detectViolations().filter(...)`, the predicate must exclude only the recorded exception. A filter based on a broad package prefix can mask new violations introduced in the future.

Prefer separating temporary migration tests from tests guarding stabilized modules. Do not let exceptions become the permanent default without review.

## 19. Workflow for diagnosing additional rules causing errors

When `ApplicationModules.verify()` unexpectedly fails, proceed in order:

1. **Read all violations.** Do not stop at the stack trace or first line.
2. **Classify the source.** Spring Modulith core, jMolecules DDD, custom ArchUnit, or standalone test.
3. **Inspect the classpath.** Check the compile/test/runtime dependency trees.
4. **Check versions.** Verify the actual jMolecules and Spring Modulith versions.
5. **Inspect options.** Confirm whether `defaults()`, `withAdditionalVerifications()`, `andAdditionalVerifications()`, or `withoutAdditionalVerifications()` is used.
6. **Isolate.** Run a comparison with additional verifications disabled in a temporary diagnostic test.
7. **Read source references.** Locate the offending class, field, method, or aggregate relationship.
8. **Evaluate architecturally.** Determine whether the rule aligns with the project's design decisions.
9. **Fix or adjust the rule.** Keep valuable rules; drop inapplicable rules only with a clear reason.
10. **Re-run full verification.** Confirm both core module rules and expected additional rules execute.
11. **Compare environments.** Ensure CI, tests, and runtime have consistent dependencies and options.

## 20. Common misconceptions

| Misconception | Accurate understanding |
|---|---|
| Every violation from `verify()` is a module dependency error | It may be a jMolecules DDD or additional ArchUnit rule |
| Having `jmolecules-ddd` alone runs all ArchUnit rules automatically | Annotations/model and ArchUnit verification are separate components |
| Having `jmolecules-archunit` runs all Hexagonal/Layered/Onion rules automatically | Spring Modulith automatically integrates DDD verifications; other architecture rules need appropriate registration |
| `withAdditionalVerifications()` appends rules | It replaces the default additional verification set |
| `andAdditionalVerifications()` drops default rules | It preserves defaults and adds the new rule |
| `withoutAdditionalVerifications()` disables all module verification | It disables default additional verifications, not core module rules |
| Passing when additional rules are disabled means the violation is a false positive | It only proves the error belongs to additional rules; evaluate the rule and source code |
| Removing jMolecules dependencies is always the right fix | Doing so may break DDD modeling, integrations, or other features |
| CI and runtime definitely run the same rule set | Classpaths and `VerificationOptions` may differ |
| It is safe to ignore all violations in a package | Broad filters easily hide new errors and reduce verification value |

## 21. Checklist before changing verification rules

- [ ] Determined whether the violation belongs to Spring Modulith core or an additional rule.
- [ ] Read the full rule description and source reference.
- [ ] Checked `jmolecules-archunit` in the test/runtime dependency graph.
- [ ] Distinguished the `jmolecules-ddd` annotation library from ArchUnit verification integration.
- [ ] Checked jMolecules version and release notes.
- [ ] Confirmed the actual `VerificationOptions` passed in.
- [ ] Understood the difference between `defaults()`, `andAdditionalVerifications()`, `withAdditionalVerifications()`, and `withoutAdditionalVerifications()`.
- [ ] Used `detectViolations()` to investigate when needed.
- [ ] Filtered only narrow exceptions with an owner and expiration date.
- [ ] Did not disable core module verification to mask errors.
- [ ] Synchronized classpaths and options across CI, tests, and runtime as required.
- [ ] Re-ran all expected verifications after fixing.

## 22. Conclusion

Additional rules can trigger unexpected violations when the classpath changes or when a project registers extra ArchUnit verifications. Spring Modulith integrates optionally with jMolecules ArchUnit and can automatically run DDD verifications when the matching library is present. Hexagonal, Layered, Onion, or custom `ArchRule` checks must be identified and registered via corresponding configuration; do not assume all jMolecules rules run automatically.

Distinguish the three core module rules from additional verifications, inspect the dependency graph and library versions, and read diagnostics to pinpoint the rule and source reference. `VerificationOptions` lets you keep default rules, add new rules, replace the additional rule set, or disable the additional group for isolation. Disabling rules is only a diagnostic tool or an intentional architectural decision; never use it to hide violations the team does not yet understand. Once the source is accurately identified, the team can fix the domain model, refine custom rules, or remove unnecessary integrations while keeping core module boundaries protected.

## References

- [Spring Modulith — Verifying Application Module Structure](https://docs.spring.io/spring-modulith/reference/verification.html)
- [Spring Modulith — VerificationOptions API](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/core/VerificationOptions.html)
- [Spring Modulith — ApplicationModules API](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/core/ApplicationModules.html)
- [jMolecules — Concepts and DDD model](https://github.com/xmolecules/jmolecules)
- [jMolecules Integrations — ArchUnit rules](https://github.com/xmolecules/jmolecules-integrations/tree/main/jmolecules-archunit)
