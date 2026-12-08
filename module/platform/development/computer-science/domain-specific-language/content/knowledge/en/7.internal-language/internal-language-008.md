# Designing Stable APIs

## 1. What Does a Stable API Mean for an Internal Language?

An internal language (internal DSL) is a DSL built using the syntax and capabilities of a host language, typically through a library's functions, classes, data types, and APIs. For example, a rule-configuration DSL in Java might use method chaining so developers can write statements close to business language.

Because an internal DSL relies on the host language's API, DSL users actually depend on a set of programming contracts: method names and signatures, parameter types, return types, calling rules, runtime behavior, and error reporting. If these contracts change arbitrarily, user DSL code may fail to compile, compile yet behave differently, or require edits on every library upgrade.

A **stable API** is one with a clearly defined contract, changes governed by a compatibility policy, and a predictable upgrade path. Stability does not mean the API never changes. It means the development team knows which changes are allowed, which require a new version, and users have time and tooling to migrate.

For instance, an order-processing DSL might be used across multiple modules:

~~~java
RuleSet rules = RuleDsl.ruleSet()
        .rule("review-large-order")
            .when(orderTotal().greaterThan(money("10000000", "VND")))
            .then(markForManualReview())
            .end()
        .build();
~~~

If the library renames `ruleSet()`, alters a return type, or changes the meaning of `greaterThan()`, every dependent program can be affected. Therefore, API design must treat the expressions users write as part of a long-term contract.

## 2. Define the API Surface Before Implementation

The API surface is everything users are permitted to call or depend on. For an internal DSL, this can include:

- Factories and entry points to start a DSL expression.
- Public interfaces, classes, records, enums, and data types.
- Method names, parameters, return types, and generic types.
- Expression-combination rules, execution order, and handling of missing values.
- Exceptions, error codes, and return values.
- Extension mechanisms such as plugins, callbacks, custom functions, or providers.
- Configuration, annotations, and formats used to declare the DSL.

Before writing the API, identify who the users are. A DSL used inside a single module can have a small surface and evolve in lockstep with the application. A DSL used by multiple teams across repositories needs a stricter compatibility policy. If the audience includes non-specialist programmers, the API also needs to prioritize readability, documentation, and error messages.

A useful practice is writing several representative DSL programs for realistic scenarios before designing classes. These examples uncover missing concepts, unnatural names, or overly long call chains. The API should make business intent easy to recognize:

~~~java
RuleDsl.ruleSet()
        .rule("eligible-customer")
            .when(customerIsActive())
            .and(customerHasVerifiedEmail())
            .then(allowCheckout())
            .end()
        .build();
~~~

From this example, you can identify the required concepts: rule set, rule, condition, condition combination, and action. Designing the API from business language prevents internal parser or compiler structures from dictating the DSL's shape.

## 3. Create Clear Entry Points and Limit the Public Surface

An internal DSL should have easy-to-find entry points, consistent naming, and minimal ways to do the same thing. A factory or facade gathers those starting points in one place:

~~~java
public final class RuleDsl {
    private RuleDsl() {
    }

    public static RuleSetBuilder ruleSet() {
        return new DefaultRuleSetBuilder();
    }

    public static RuleBuilder rule(String name) {
        return new DefaultRuleBuilder(name);
    }
}
~~~

Users start from `RuleDsl` without needing to know concrete implementation classes. In this example, `DefaultRuleSetBuilder` and `DefaultRuleBuilder` are internal details; they can change without forcing users to edit code as long as the public contract remains intact.

Prefer exposing interfaces and domain-meaningful value types. Avoid forcing users to depend directly on:

- Internal parser or AST classes.
- Implementation classes prefixed with `Default` or `Internal`.
- ORM entities or database table structures.
- Third-party libraries used solely to implement the DSL.
- Fields and methods meant only for caching, optimization, or debugging.

Once an internal type leaks into an API signature, swapping internal technology becomes a breaking change. If users need to inspect results, expose a small, stable public type containing only necessary information.

## 4. Design Readable, Disciplined Fluent APIs

A fluent API allows chaining multiple calls to build structured expressions. This is a common approach for creating internal DSLs in Java, Kotlin, C#, and many object-oriented languages.

### 4.1. Name Methods Using Domain Language

Method names should express business actions or concepts:

| Cryptic Technical Name | Clearer Domain-Aligned Name |
|---|---|
| `setStatus(3)` | `confirm()` |
| `executeOp(ADD_LINE, data)` | `addLine(product, quantity)` |
| `applyFlag(true)` | `enableAutomaticRenewal()` |
| `process(value)` | `calculateShippingCost(destination)` |

Do not force every call into natural English prose if doing so makes the API verbose or inconsistent. The goal is helping readers understand intent without opening the implementation to guess.

### 4.2. Use Data Types to Express Concepts

A stable API should not use arbitrary strings or integers for everything. Dedicated data types express meaning, validate input, and reduce confusion:

~~~java
import java.math.BigDecimal;
import java.util.Objects;

public record CurrencyCode(String value) {
    public CurrencyCode {
        if (value == null || !value.matches("[A-Z]{3}")) {
            throw new IllegalArgumentException(
                    "Currency code must contain three uppercase letters");
        }
    }
}

public record Money(BigDecimal amount, CurrencyCode currency) {
    public Money {
        Objects.requireNonNull(amount, "amount is required");
        Objects.requireNonNull(currency, "currency is required");
    }
}
~~~

When the API takes `Money`, callers must supply both amount and currency unit. This is far clearer than accepting a `double` without knowing whether it represents VND, USD, or another quantity.

For unit-bearing data, consider dedicated types such as `Duration`, `Percentage`, `Distance`, `CustomerId`, or `OrderId`. Well-named types make contracts readable and let you centralize validation instead of scattering checks across the application.

### 4.3. Use Consistent Return Types

Methods in a fluent chain typically return a builder or an interface describing the next step. Decide clearly which methods:

- Return the builder itself to continue configuration.
- Return the parent builder to close a sub-block.
- Return a finalized immutable domain object.
- Return an execution result.

Example:

~~~java
import java.util.function.Consumer;

public interface RuleSetBuilder {
    RuleSetBuilder rule(String name, Consumer<RuleBuilder> definition);

    RuleSet build();
}

public interface RuleBuilder {
    RuleBuilder when(Condition condition);

    RuleBuilder then(Action action);

    RuleBuilder otherwise(Action action);
}
~~~

In this design, `build()` ends configuration and returns `RuleSet`. Published return types must stay stable because user code may store them in variables, pass them across modules, or implement interfaces.

### 4.4. Avoid Ambiguous Call Chains

A DSL is hard to use if the same method name means different things depending on hidden state, or if readers cannot tell whether a call affects the current rule or the entire rule set.

For example, a name like `add()` could add a rule, condition, or action. Specific names like `addRule`, `and`, `then`, or `otherwise` clarify intent. When using method overloading, overloads should have closely related meanings and avoid ambiguity when passing `null`, lambdas, or literals.

## 5. Use Types to Constrain Invalid Configuration States

A builder may allow calling methods in any order and report errors only at `build()`. For DSLs with a clear workflow, state-typed interfaces can expose only valid operations at each step.

For example, a rule requires a condition and an action before completion:

~~~java
public interface RuleStart {
    RuleWithCondition when(Condition condition);
}

public interface RuleWithCondition {
    RuleReady then(Action action);
}

public interface RuleReady {
    RuleReady otherwise(Action action);

    RuleSetBuilder end();
}

public interface RuleSetBuilder {
    RuleStart rule(String name);

    RuleSet build();
}
~~~

Users write:

~~~java
RuleSet policy = RuleDsl.ruleSet()
        .rule("large-order")
            .when(orderTotal().greaterThan(threshold))
            .then(markForReview())
            .end()
        .build();
~~~

After calling `rule()`, the API exposes only `when()`. Only after `when()` can the user call `then()`. This design shifts part of configuration errors from runtime to compile time.

However, do not create too many state interfaces if the DSL has many optional branches. Complex type machinery makes the API hard to read, increases public type count, and makes adding a new step a major breaking change. Use typed builders for critical sequences while validating independent options inside `build()`.

## 6. Specify Semantics as Part of the Contract

Keeping method names and signatures unchanged is not enough to ensure stability. Users also rely on behavior. If a new version changes calculation rules without changing the API, programs still compile yet produce wrong results.

For every DSL expression, define:

- In what order are conditions evaluated?
- Do expressions short-circuit or always evaluate every branch?
- How are `null`, missing, or unknown values handled?
- Are string comparisons case-sensitive and locale-aware?
- Which rounding rules apply to decimal numbers?
- How are timezones and timestamps interpreted?
- Is an action executed exactly once or can it run again?
- Does the order of rules or actions affect the outcome?

For example, two conditions:

~~~java
isCustomerActive().and(hasCredit())
~~~

may evaluate with short-circuiting: if the customer is inactive, the second condition is not called. If the second condition has side effects, changing evaluation behavior can alter the program even though the expression still compiles.

Likewise, `greaterThan()` must clearly define comparison semantics. For money, require matching currencies and use exact decimals rather than floating-point math. For dates and times, specify whether UTC, tenant timezone, or caller-supplied timezone is used.

These rules should be documented in the API reference and tested with deterministic examples.

## 7. Keep the Public API Independent of Implementation Details

An internal DSL may change its parser, AST structure, expression library, or execution engine. The public API should form a boundary so users do not depend on those internal changes.

For example, users work with `Condition` and `Action`:

~~~java
import java.util.List;
import java.util.Optional;

public interface Condition {
    boolean evaluate(EvaluationContext context);
}

public interface Action {
    void execute(EvaluationContext context);
}

public interface EvaluationContext {
    <T> Optional<T> find(Attribute<T> attribute);
}
~~~

Implementations can translate these interfaces into an AST, optimize expressions, emit bytecode, or execute directly. Users depend only on the public contract.

Do not return an internal AST from a public method unless there is a clear requirement. If you need to support inspecting or displaying expression trees, create a separate inspection model with a published versioning and compatibility policy.

Similarly, do not let exceptions from third-party parser libraries or engines leak directly through the API. Translate them into stable DSL errors while preserving the underlying cause for debugging.

## 8. Managing Change and Version Compatibility

An API can have multiple forms of compatibility:

| Compatibility Type | Meaning | Example Breaking Change |
|---|---|---|
| Source compatibility | User source code still compiles | Renaming a method, removing an overload |
| Binary compatibility | Compiled artifacts still link cleanly | Changing a method descriptor or deleting a public class |
| Behavioral compatibility | Programs keep the same meaning and outcomes | Changing rounding rules or evaluation order |
| Configuration compatibility | Older DSL files or configs still parse properly | Renaming a field or changing value semantics |

A change can preserve source compatibility while breaking behavioral compatibility. For instance, `sortRules()` still exists, yet a new version sorts alphabetically by name instead of preserving declaration order. If order affects outcomes, that breaks the contract.

### 8.1. Classifying Changes

| Change Type | Example | How to Handle |
|---|---|---|
| Compatible addition | Adding a new factory or overload | Can ship in a minor release if it introduces no ambiguity |
| Contract-preserving bug fix | Fixing an implementation bug to restore documented behavior | Document in release notes and regression tests |
| Incompatible change | Removing a method, changing return type, or altering public semantics | Requires a major release or migration mechanism |
| Experimental API addition | Adding an extension not yet committed to long-term support | Mark status and usage scope clearly |

Versioning rules should be published upfront. If a project uses Semantic Versioning, the team must clearly define what constitutes the public API, what is experimental, and what counts as a breaking change.

### 8.2. Be Careful When Adding Methods to Java Interfaces

Adding an abstract method to a public interface can break compilation for user-implemented classes. In some cases, `default` methods let you add behavior without forcing every implementation to update immediately:

~~~java
import java.util.Optional;

public interface Rule {
    String name();

    default Optional<String> description() {
        return Optional.empty();
    }
}
~~~

However, default methods do not automatically solve every compatibility issue. Default behavior must make sense for all existing implementations; potential clashes with same-named methods from other interfaces must be considered; and default methods should not introduce unexpected side effects.

If users do not need to implement an abstraction themselves, publish final classes or factories returning implementations instead of open interfaces. Extension mechanisms should match real needs, because every public interface creates a compatibility commitment toward external implementations.

## 9. Designing Controlled Extension Points

Internal DSLs often need extension via custom functions, operators, validators, or actions. A good extension point needs an explicit contract:

- Input and output types.
- How extensions are registered and identified.
- Rules for handling name collisions.
- API versions supported by extensions.
- Error reporting and resource limits.
- Permissions granted to extensions.

For example, a registry can register functions by name:

~~~java
import java.util.List;
import java.util.Optional;

public interface DslFunction {
    String name();

    Object invoke(List<Object> arguments, EvaluationContext context);
}

public interface FunctionRegistry {
    void register(DslFunction function);

    Optional<DslFunction> find(String name);
}
~~~

In a real system, `Object` can be replaced by a stronger expression type system to validate arguments and results before runtime. This example merely illustrates the extension point and lookup pattern.

Never allow extensions to silently override built-in system functions or register two same-named functions with undefined precedence. Specify namespaces, precedence, and conflict detection. If extensions run external code, authenticate their origin and restrict permissions.

An extension point also requires versioning. Changing the signature of `invoke()` may require a new interface or an adapter so legacy extensions continue working during a transition period.

## 10. Designing Stable Errors and Return Values

Errors are part of the API. Users need to know whether an operation failed due to bad data, an unsatisfied business rule, missing permissions, or an infrastructure fault.

Classify errors using stable types or codes:

~~~java
import java.util.Objects;

public enum DslErrorCode {
    INVALID_EXPRESSION,
    UNKNOWN_FUNCTION,
    TYPE_MISMATCH,
    RULE_NOT_SATISFIED,
    PERMISSION_DENIED,
    EXECUTION_LIMIT_EXCEEDED
}

public final class DslException extends RuntimeException {
    private final DslErrorCode code;

    public DslException(DslErrorCode code, String message, Throwable cause) {
        super(message, cause);
        this.code = Objects.requireNonNull(code);
    }

    public DslErrorCode code() {
        return code;
    }
}
~~~

Applications can branch on error codes, while human-readable messages can improve over time. Discourage programs from matching exact message text, since wording may need editing, translation, or additional detail.

For parsing errors, provide line and column numbers, the relevant source snippet, and fix suggestions where feasible. For runtime errors, include the rule or action identifier and an execution ID for log correlation. Never include secrets or sensitive data in error messages.

## 11. Documenting the API Contract

API documentation should describe both how to call methods and how they behave. For each entry point or key method, document:

- Business purpose.
- Parameters, data types, units, and valid ranges.
- Return type and ownership of the returned object.
- Preconditions before calling.
- Postconditions and possible side effects.
- Handling of `null`, missing values, and defaults.
- Possible exceptions or error codes.
- Thread-safety guarantees.
- Success and failure examples.
- Version introduced, stability status, or deprecation notice.

In particular, clearly distinguish committed public APIs from experimental APIs. Never leave users to deduce contracts from implementation code or a single snippet.

Documentation examples should be compiled and run automatically in CI. When an API signature changes, the build catches stale examples; when behavior changes, tests catch results diverging from the published contract.

## 12. Testing API Stability

API testing should cover multiple layers:

### 12.1. Compile Tests

Keep a suite of sample DSL programs in a test project or separate consumer module. Build them against new library versions to catch signature changes that break user compilation.

### 12.2. Contract Tests

Verify published behaviors: evaluation order, default values, rounding, null handling, exceptions, and outcomes of representative expressions. Tests should verify observable behavior through the API rather than locking onto internal class structures.

### 12.3. Compatibility Tests

Retain sample DSL programs created under previous versions and confirm they still parse or convert under the compatibility policy. For Java libraries, use binary-compatibility checking tools to detect removals or signature changes on public elements.

### 12.4. Golden Tests and Snapshots

For code-generating DSLs or intermediate representations, store expected outputs for key cases. When outputs change, developers must verify whether the change is harmless formatting or a semantic shift.

### 12.5. Extension and Integration Tests

Test user-registered extensions, name collisions, missing dependencies, access permissions, and execution limits. Also verify that the application can distinguish DSL program errors from runtime or infrastructure faults.

A good test suite focuses on what users observe. Tests tightly coupled to private class names, internal call ordering, or AST layouts make refactoring hard without adding meaningful contract confidence.

## 13. Deprecation and Migration

When an API must be replaced, provide a migration path rather than deleting it abruptly:

1. Announce the new API and explain the rationale.
2. Mark the old API as deprecated along with replacement guidance.
3. Where feasible, implement the old API by delegating to the new API to preserve identical behavior.
4. Emit appropriate build or runtime warnings.
5. Provide before-and-after examples or migration tooling for bulk updates.
6. Keep the old API for the announced support window.
7. Remove the old API in a major release per the compatibility policy.

Java example:

~~~java
public interface RuleBuilder {
    RuleBuilder when(Condition condition);

    @Deprecated(since = "2.4", forRemoval = true)
    default RuleBuilder ifCondition(Condition condition) {
        return when(condition);
    }
}
~~~

In this example, `ifCondition()` is kept as a forwarding adapter to `when()`. Documentation should state the planned removal version and replacement path. Do not mark `forRemoval = true` unless a clear removal schedule and plan exist.

For DSL programs stored as files, migration tools can convert old syntax to new syntax. Tooling should display diffs, preserve backups, and flag cases that cannot be migrated automatically.

## 14. Common Design Mistakes

### Exposing Too Many Implementation Classes

Users begin depending on internal constructors, fields, or methods. When implementations change, the team loses freedom to refactor. Expose only sufficient facades and abstractions.

### Leaking Third-Party Library Types

If API signatures directly expose external parser or engine types, upgrading that dependency can become a breaking change for DSL users. Use API-owned domain types at the public boundary when beneficial.

### Using Overly Generic Types

Accepting `Object`, `Map<String, Object>`, or arbitrary strings everywhere makes the API hard to check and error-prone. Use explicit domain types and generics where rules are stable.

### Changing Semantics Without Bumping Versions

An expression that still compiles yet returns different results causes subtle business bugs. Treat behavior as part of the contract, backed by regression tests and release notes.

### Too Many Overloads or Synonymous Names

Multiple near-identical ways to call an API leave users unsure which to choose. Maintain one primary idiom and add overloads only when they express the same behavior more clearly.

### Fluent APIs Allowing Invalid States

If a builder allows calling `build()` when required conditions are missing, errors surface late. Use typed builders for critical sequences or centralized validation at `build()`.

### Uncontrolled Extensions

Extensions can create name collisions, undefined behavior, or unsafe code execution. Enforce namespaces, registration rules, versioning, and permission limits.

### Lacking a Version Support Policy

Without published support windows and deprecation timelines, teams using the DSL cannot plan upgrades. Define supported versions and how legacy programs are handled.

## 15. Process for Designing a Stable API

When starting an internal DSL or preparing to publish an API for multiple teams, follow these steps:

1. **Identify users and scope.** Who writes DSL code, who implements extensions, who operates it, and how many applications depend on it?
2. **Write usage examples first.** Create representative programs covering primary scenarios and failure cases.
3. **List the public API surface.** Identify entry points, public types, signatures, errors, extension points, and configuration.
4. **Define semantics.** Document evaluation order, defaults, units, precision, side effects, and thread-safety.
5. **Hide implementation details.** Place facades or interfaces at the boundary; keep parsers, ASTs, and engines internal unless exposure is needed.
6. **Choose a versioning policy.** Distinguish compatible changes from breaking changes; define how experimental APIs are marked.
7. **Design migration paths.** Specify deprecation rules, support windows, and upgrade instructions.
8. **Write contract tests.** Check compilation, binary compatibility, behavior, and sample programs.
9. **Document thoroughly.** Provide references, examples, an error catalog, and release notes.
10. **Gather feedback before stabilizing.** Test the API with real users before committing to long-term support.

## 16. Conclusion

An API is the contract that internal DSL users depend on. Designing for stability starts from business language and usage examples, defines a clear public API surface, provides intuitive entry points and fluent methods, uses meaningful data types, and keeps parser or engine details behind implementation boundaries.

Stability also encompasses semantics, errors, evaluation order, defaults, extension points, and cross-version compatibility. Versioning policies, contract tests, documentation, and deprecation timelines make API evolution predictable and manageable.

Whenever adding or modifying a DSL method, ask yourself: will existing users have to rewrite code, will old programs still yield the same results, and if migration is needed, do they have clear documentation and adequate time? Answering these questions clearly helps an API serve multiple teams and endure alongside the internal language.
