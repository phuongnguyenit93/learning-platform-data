# Reading Violation Messages and Locating the Root Cause

When `ApplicationModules.verify()` fails, the violation message is the clue for identifying which module creates an invalid dependency, which module is referenced, and which type or package introduces that relationship. Reading diagnostics accurately helps you fix the exact dependency edge or API boundary causing the error, instead of relaxing architectural rules just to make the test pass.

In Spring Modulith, a violation can usually be broken down into three parts: **consumer** (the module creating the reference), **provider** (the module owning the referenced type), and **reference** (the specific type/package connecting the two modules). For dependency cycles, you must trace across multiple edges until the path returns to the starting module. Message formatting can vary across versions of Spring Modulith, ArchUnit, and test runners; therefore, read the module, class, and package names in the diagnostic rather than relying on a fixed message format.

In `SPRING_MODULITH_MODULE_MODEL`, knowing how to read verification errors helps pinpoint the root cause at the right architectural layer: dependency cycles, internal package access, or dependencies outside the `allowedDependencies` whitelist.

## 1. Starting from Where `verify()` Fails

Typically, the architecture check is placed inside a JUnit test:

```java
import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModularityTests {

    @Test
    void verifiesModuleStructure() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

When the model violates rules, `verify()` throws an aggregated violations error and fails the test. The IDE or build report typically displays a stack trace, violation messages, and the test location calling `verify()`.

One thing to keep in mind: the stack trace line pointing to `ModularityTests.verifiesModuleStructure()` is usually just where the check was invoked. It is rarely the source line creating the invalid dependency. To find the root cause, read the diagnostic section describing the involved modules and types.

A quick reading workflow:

1. Identify the violation type or phrase describing the broken rule.
2. Note the consumer module and provider module.
3. Note the fully qualified class name or package appearing in the message.
4. Locate where the consumer references the provider's type.
5. Compare that reference against the API package, Named Interface, and whitelist.

## 2. Distinguishing Test Failure Location from Root Cause Location

An error report usually contains several layers of information:

| Information | Meaning | Is it the direct root cause? |
|---|---|---|
| Test method name | The test running `verify()` | No; it is only the check trigger point |
| Stack trace of `verify()` | Call path leading to the error | Usually not; mainly indicates where the check was called |
| Consumer module name | Module creating the dependency | An important clue |
| Provider module name | Module owning the referenced type | The second important clue |
| Class or package name | Type or package involved in the violation | Usually the closest clue to locate source code |
| Rule description | Cycle, internal access, or disallowed dependency | Determines the kind of root cause to address |

For example, the stack trace may point to the line:

```java
ApplicationModules.of(ShopApplication.class).verify();
```

Yet the actual dependency may come from a constructor in `PlaceOrderService`, a field, a parameter type, or an interface implemented by that class. Use the type name in the diagnostic to trace back to the reference in source code.

## 3. Identifying the Three Common Violation Groups

Before opening the IDE or searching the entire repository, classify the diagnostic:

| Violation group | Clue to look for | First question |
|---|---|---|
| Dependency cycle | Sequence of modules forming a loop or cycle message | Which path returns to the starting module? |
| Internal package access | Consumer references an unexposed sub-package | Is the target type in an API package or Named Interface? |
| Disallowed dependency | Consumer creates a direct dependency outside its whitelist | Has that module or named interface been declared in `allowedDependencies`? |

A single error may belong to multiple groups simultaneously. For example, `order` might both access `inventory.internal` and hold a dependency on `inventory` not listed in its whitelist. In that case, fix both the API scope and the corresponding dependency rule.

## 4. Reading an Internal Package Access Error

Suppose the diagnostic indicates that module `order` references a type in `inventory.internal`. The example below is an illustrative phrasing, not a fixed message format across all versions:

```text
Module 'order' depends on non-exposed type
'com.example.shop.inventory.internal.InventoryRepository'
```

Break down the details:

- `order` is the consumer: the module whose source code creates the reference.
- `inventory` is the provider: the module owning the target type.
- `inventory.internal` is the target package: an unexposed sub-package.
- `InventoryRepository` is the concrete type to locate in source.

Example offending reference:

```java
package com.example.shop.order.internal;

import com.example.shop.inventory.internal.InventoryRepository;

class PlaceOrderService {

    private final InventoryRepository repository;

    PlaceOrderService(InventoryRepository repository) {
        this.repository = repository;
    }
}
```

If `inventory` is a closed module, the `internal` sub-package does not become part of the API simply because `InventoryRepository` is declared `public`. Java visibility and module encapsulation are two separate rule layers.

### How to Trace to the Source Reference

From the fully qualified class name in the diagnostic:

1. Open the `InventoryRepository` class to verify its declared package.
2. Search for imports of `com.example.shop.inventory.internal.InventoryRepository` in the consumer module.
3. Check fields, constructor parameters, method parameters/return types, generic types, `extends`, `implements`, annotation attributes, and static imports referencing that type.
4. Identify which package/module the consumer class belongs to.
5. Check whether the target package is exposed via `@NamedInterface` or whether the provider is an `OPEN` module.

If the consumer only needs stock-checking capability, the usual fix is to depend on a public interface such as `InventoryAvailability` in the `inventory` root package while keeping the repository inside the provider.

## 5. Reading a Dependency Outside `allowedDependencies` Error

Suppose `order` declares:

```java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = "inventory"
)
package com.example.shop.order;
```

Yet a class in `order` directly references `PaymentProcessing` belonging to the `payment` module. The diagnostic may describe an unauthorized dependency, for example:

```text
Module 'order' depends on module 'payment',
but only 'inventory' is allowed.
```

This is an illustrative message to help recognize the meaning. Actual wording may vary. How to read it:

- Consumer: `order`.
- Provider: `payment`.
- Direct dependency: `order → payment`.
- Current whitelist: only allows `inventory`.

Locate the reference to the type belonging to `payment` in `order`'s source. Then decide:

- If the dependency is intentional, add the proper identifier or named interface to `allowedDependencies`.
- If the dependency should not exist, switch the consumer to an API of a module it is already permitted to use or refactor responsibilities.
- If only part of an API is needed, use `payment::processing` instead of broadly allowing the whole module.

The whitelist controls direct dependencies. A module appearing at the end of a transitive dependency path does not need to be listed if the consumer does not directly reference that module.

## 6. Distinguishing Whitelist Errors from Encapsulation Errors

These two errors are easily confused because both involve dependencies between two modules, yet they check two different conditions.

| Question | `allowedDependencies` | Encapsulation |
|---|---|---|
| What does it check? | Which modules/interfaces is the consumer allowed to depend on? | Has the provider exposed the package containing the referenced type? |
| Where is it declared? | Consumer's root package | Provider's package metadata or provider's module type |
| Valid example | `order` is allowed to depend on `inventory` | `InventoryAvailability` resides in the root API package `inventory` |
| Violation example | `order` references `payment` without `payment` in its whitelist | `order` imports `inventory.internal.InventoryRepository` while provider is closed |

A dependency can pass the whitelist yet still violate encapsulation. For example, `order` is allowed to depend on `inventory`, yet imports `inventory.internal.InventoryRepository`. In that case, the whitelist permits the provider module, while the target package remains unexposed.

Conversely, a provider may expose a Named Interface, yet the consumer must still declare the corresponding dependency if it uses a whitelist. Both sides must align.

## 7. Reading a Dependency Cycle Error

A cycle diagnostic may list the participating modules or the edges forming the cycle. Read following the arrow order rather than just looking at the set of module names.

Illustrative example:

```text
order → inventory → catalog → pricing → order
```

The edges mean:

1. `order` references a type in `inventory`.
2. `inventory` references a type in `catalog`.
3. `catalog` references a type in `pricing`.
4. `pricing` references back to a type in `order`.

To find the root cause, trace each edge back to its corresponding source reference. Do not assume the last edge reported is the only wrong edge; the entire loop is the structure to address. Choose which edge to remove based on business ownership and the referenced contract.

### Cycle Tracing Table

| Edge | Consumer | Provider | Reference to locate |
|---|---|---|---|
| `order → inventory` | `order` | `inventory` | Inventory API used by order |
| `inventory → catalog` | `inventory` | `catalog` | Product lookup type |
| `catalog → pricing` | `catalog` | `pricing` | Pricing contract |
| `pricing → order` | `pricing` | `order` | Order context type referenced in reverse |

After identifying the reference creating an unreasonable edge, consider passing data through an API, moving the contract to the module owning that responsibility, or using events in the right direction. Merely renaming packages or switching a module to `OPEN` does not remove dependency edges.

## 8. Finding Source References Effectively

When the diagnostic gives a fully qualified class name, you can use IDE search capabilities or code search tools to pinpoint the reference.

Example type name to search for:

```text
com.example.shop.inventory.internal.InventoryRepository
```

Places to check in the consumer:

- Direct `import` statements.
- Fields or properties typed with the provider type.
- Constructor or setter parameters.
- Method parameters and return types.
- Generic type arguments such as `List<ProviderType>` or `Optional<ProviderType>`.
- Superclasses, implemented interfaces, or nested types.
- Annotations with attributes referencing a provider type.
- Static imports or constants declared in the provider.

Not every dependency shows up as an injected field. A method signature or interface inheritance can also create a cross-module reference. Therefore, if no constructor injection is found, widen the search to all type usages.

If the diagnostic names only a package instead of a class, search for any types in that package imported or referenced by the consumer. If the diagnostic names a consumer class, start from that class and trace to provider types.

## 9. Diagnostics Do Not Always Include Source Line Numbers

`ApplicationModules.verify()` analyzes the type and dependency model. Diagnostics may state only module, class, and package names without always providing line numbers like a compiler error.

Distinguish them:

| Message type | Usually points to | How to locate source |
|---|---|---|
| Java compiler error | File and line that failed to compile | Open the exact line reported by the compiler |
| Spring context startup error | Bean or dependency injection point that failed to initialize | Read the root cause in the `Caused by` chain and open the related constructor/configuration |
| Modulith architecture violation | Module, type, or package creating an invalid architectural relationship | Search for the source reference from consumer to provider |
| Test assertion failure | Failed test method and assertion | Read the assertion; if calling `verify()`, read the violations section underneath |

If the IDE only navigates to the `verify()` line, that is normal. Use the class/package names in the diagnostic to find the actual reference site.

## 10. A Single Diagnostic May Contain Multiple Violations

`verify()` can report multiple violations in a single run. Do not treat all of them as independent errors without grouping them by root cause.

For example, a class in `order` references both `inventory.internal.InventoryRepository` and `payment.PaymentProcessing`, while the whitelist only allows `inventory`. Both an encapsulation error and a disallowed dependency error may appear.

Create a tracking table:

| Consumer | Provider | Reference | Violation type | Decision |
|---|---|---|---|---|
| `order` | `inventory` | `InventoryRepository` | Internal package access | Switch to `InventoryAvailability` API |
| `order` | `payment` | `PaymentProcessing` | Dependency not allowed | Confirm business need; if valid, add to whitelist/interface |

After fixing one root cause, re-run verification. A single change can eliminate multiple diagnostic lines or uncover another violation previously hidden behind an earlier error.

## 11. Reading Errors Related to Named Interfaces

If the consumer declares:

```java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = "inventory::spi"
)
package com.example.shop.order;
```

yet the provider has not annotated the `spi` package, or the declared name does not match, verification may report an invalid dependency on a named interface.

Check the provider side:

```java
@org.springframework.modulith.NamedInterface("spi")
package com.example.shop.inventory.spi;
```

Cross-check four elements:

1. Is the module identifier before `::` accurate?
2. Does the name after `::` match the `@NamedInterface` value?
3. Is the annotation inside `package-info.java` of the right package?
4. Does the type referenced by the consumer actually belong to the exposed package?

If the consumer needs the root package API, the dependency must reference the appropriate module identifier. If a named interface is needed, both provider and consumer must declare matching names and scopes.

## 12. Checking the Impact of Detection and Exclusions

Before concluding that a dependency absent from diagnostics is valid, confirm that the relevant types and modules are included in the model under verification.

Results depend on:

- The root class passed to `ApplicationModules.of(...)`.
- The active detection strategy.
- Compiled package metadata present on the classpath.
- Additional root packages if configured by the application.
- Ignored predicates used to exclude classes or packages from inspection.

For example, if a class is excluded by an ignored predicate, references from that class may not appear in verification output. That does not mean the dependency was fixed; it means that class does not participate in the current inspection scope.

Review exclusion scope whenever diagnostics appear to miss an edge you know exists in source. Exclude generated or legacy code only when there is a clear justification and the scope is sufficiently narrow.

## 13. Do Not Fix Errors by Mechanically Relaxing Rules

Some changes can silence a specific message while weakening the architecture:

| Quick workaround | Risk | Better resolution |
|---|---|---|
| Switching provider to `OPEN` | Exposes all packages of the module | Expose the root API package or required Named Interface |
| Adding `**` or broad wildcards | Consumer gets access to more APIs than needed | Declare the exact module/interface used |
| Adding every module to `allowedDependencies` | Whitelist stops reflecting real boundaries | Permit only intentional direct dependencies |
| Excluding an entire business package | Diagnostic disappears while dependency remains in code | Fix the reference or limit exclusions to out-of-scope code |
| Moving a class to another package without changing owner | May only hide location without fixing business relationship | Determine which module owns the contract and proper dependency direction |

The goal is making dependencies reflect actual business responsibilities, not simply shortening error reports.

## 14. Workflow for Handling a Verification Failure

You can apply the following workflow whenever an architecture test reports errors:

1. **Read the entire diagnostic.** Do not stop at the first line or the test stack trace.
2. **Classify the violation.** Cycle, internal access, whitelist, or Named Interface.
3. **Note consumer and provider.** Use the module names from the message.
4. **Find the reference.** Use the fully qualified type or package to search imports, fields, signatures, and inheritance.
5. **Check metadata.** Inspect `@ApplicationModule`, `@NamedInterface`, `allowedDependencies`, and module type.
6. **Clarify architectural intent.** Is the dependency genuinely needed? Who owns the contract?
7. **Choose the smallest root-cause fix.** Fix the reference, expose the right API, or adjust the whitelist intentionally.
8. **Re-run verification.** Confirm the old error is gone and no new violations were introduced.
9. **Run other relevant tests.** Context tests verify bean wiring; unit/integration tests verify business behavior.
10. **Document exceptions if any.** Especially for open modules or exclusion predicates.

## 15. Common Misconceptions

| Misconception | Accurate understanding |
|---|---|
| The `verify()` stack trace line is the offending source line | That is usually just where the test invokes verification; look for consumer and target type in the diagnostic. |
| Every failure is a dependency cycle | Classify cycles, internal access, and out-of-whitelist dependencies separately. |
| A `public` type cannot cause an encapsulation error | A `public` type in an unexposed sub-package can still violate module boundaries. |
| Adding the provider to the whitelist opens internal packages | Whitelisting and API exposure are two independent conditions. |
| Transitive modules must be in `allowedDependencies` | The whitelist governs direct dependencies of the consumer. |
| Diagnostics always contain source line numbers | They may mention only module, class, or package names; locate references via IDE/search. |
| One diagnostic line equals one independent cause | Multiple violations can stem from a single reference or design decision. |
| Excluding a class removes its dependency from the application | The class is only omitted from inspection; source and bytecode still exist. |
| Switching a module to `OPEN` fixes every error | Open does not resolve cycles and does not replace whitelists. |

## 16. Diagnostic Reading Checklist

- [ ] Read the full violations output, not just the stack trace.
- [ ] Identify which test method calls `ApplicationModules.verify()`.
- [ ] Record the described violation type.
- [ ] Identify the consumer module and provider module.
- [ ] Record the target fully qualified class name or package.
- [ ] Locate references across imports, fields, constructors, method signatures, and inheritance.
- [ ] Verify whether the provider exposes the root API package or an appropriate Named Interface.
- [ ] Check the consumer's `allowedDependencies` whitelist.
- [ ] If it is a cycle, trace all edges until returning to the starting module.
- [ ] Check detection strategy, classpath, and ignored predicates if results look unusual.
- [ ] Fix the architectural root cause instead of relaxing rules just to make tests pass.
- [ ] Re-run verification and relevant runtime tests.

## 17. Conclusion

Reading violation messages from `ApplicationModules.verify()` starts with identifying the violated rule type, then pinpointing the consumer, provider, and type/package creating the reference. Stack traces usually point only to where verification was called; module names and fully qualified class names in the diagnostic are the clues that lead back to the actual source code.

For internal access, check whether the package is exposed. For disallowed dependencies, compare direct references against `allowedDependencies`. For dependency cycles, trace the entire directed path until it returns to the starting module. After fixing, re-run verification and add context or business tests as needed. This practice preserves Spring Modulith's core goal: protecting module boundaries through clear contracts and intentional dependencies.

## References

- [Spring Modulith — Verifying Application Module Structure](https://docs.spring.io/spring-modulith/reference/verification.html)
- [Spring Modulith — Fundamentals: Application Modules](https://docs.spring.io/spring-modulith/reference/fundamentals.html)
- [Spring Modulith — `ApplicationModules` API](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/core/ApplicationModules.html)
- [Spring Modulith — `Violations` API](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/core/Violations.html)
