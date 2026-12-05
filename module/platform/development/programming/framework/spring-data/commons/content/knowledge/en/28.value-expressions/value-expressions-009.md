# Testing expressions when properties, beans, or parameters are missing

## 1. Testing the contract when the context is incomplete

An expression can be syntactically valid yet fail to evaluate in a real context. For example, `orders-${lesson.stage}` requires configuration, `#{@tenantNames.normalize(#tenantId)}` requires a bean and a variable, and `#{#root[0]}` requires a root with an element at index zero.

In the **Value Expressions** chapter of the **SPRING_DATA_COMMONS** module, this lesson focuses on writing tests that accurately identify missing data and the outcomes the application must handle. This knowledge applies to the shared expression infrastructure; when moving into repositories, mappings, or queries, you must still test the integration path of the storage module in use.

A useful test suite must prove both the complete-data case and cases where only one component is missing. If even the complete configuration is broken, an "expects error" assertion may pass for a reason unrelated to what is being tested.

For instance, to test a missing bean, keep the property and parameter valid. If the property is also missing, the expression may fail before any bean lookup occurs, causing the test name and the actual failure cause to disagree.

## 2. Three phases to distinguish

```mermaid
flowchart TD
    A[Application-defined expression string] --> B[Parse]
    B -->|Invalid syntax| C[Parse error]
    B -->|Valid syntax| D[Evaluate with Environment and SpEL context]
    D -->|Unresolvable reference| E[Evaluation error]
    D -->|Value or null returned| F[Check application contract]
    F -->|Missing required value or wrong type| G[Reject at application boundary]
    F -->|Valid| H[Proceed with binding or data processing]
```

`ValueExpressionParser.parse(...)` creates an expression object and can throw `ParseException`. Runtime references are not necessarily resolved during this phase. [ValueExpressionParser API](https://docs.spring.io/spring-data/commons/docs/current/api/org/springframework/data/expression/ValueExpressionParser.html).

`ValueExpression.evaluate(...)` takes a context, returns an `Object` that may be `null`, and can throw `EvaluationException` when evaluation fails. [ValueExpression API](https://docs.spring.io/spring-data/commons/docs/current/api/org/springframework/data/expression/ValueExpression.html).

Therefore, "does not throw an exception" is not a strong enough outcome. An expression retrieving a tenant that returns `null` may evaluate cleanly at the technical level yet still violate the application contract.

| Scenario | Example | Expectation to specify |
| --- | --- | --- |
| Invalid SpEL syntax | `#{1 + }` | Error at parse time |
| Missing required property | `${lesson.stage}` | Error at evaluation time in this lesson's setup |
| Missing property with default | `${lesson.stage:local}` | Receives string `local` |
| Property present with empty value | Property equals `""` | Distinct from a missing property |
| Resolver present but bean missing | `#{@tenantNames}` | Lookup error during evaluation |
| Bean present but resolver missing | `#{@tenantNames}` | Context does not provide a bean lookup mechanism |
| Named variable not set | `#{#tenantId}` | Can return `null`; do not assume an error |
| Missing root array element | `#{#root[0]}` with empty array | Index access error during evaluation |
| Argument exists but is null | `#{#root[0]}` with one null element | Result is null, unlike an empty array |

## 3. Designing machine-independent fixtures

### 3.1. Isolating Environment

`StandardEnvironment` includes system properties and the system environment by default. If a test merely omits `lesson.stage` from its map, that key could still come from the test runner process environment. [StandardEnvironment API](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/core/env/StandardEnvironment.html).

In this lesson's fixture, those two default sources are removed from the **test-local Environment**, and then a single `MapPropertySource` containing declared data is added. This does not mutate global system properties and gives "missing property" a deterministic meaning.

Do not call `System.setProperty(...)` and forget to restore it, as other tests or parallel runs could observe the change. If the goal is to test the application's actual property source precedence, that is a separate integration scenario and must be set up explicitly.

### 3.2. Isolating the bean factory and context

Each fixture creates a fresh `DefaultListableBeanFactory` and a fresh `StandardEvaluationContext`. Beans needed by the test are registered under explicit names. The missing-bean test uses an empty factory that still has a resolver, distinguishing it from the missing-resolver test.

SpEL uses the `@` prefix for bean references when the context has a bean resolver configured. [Spring Framework: Bean References](https://docs.spring.io/spring-framework/reference/core/expressions/language-ref/bean-references.html).

### 3.3. Supplying parameters the exact way under test

This lesson illustrates two ways to supply data: an `Object[]` root to test indexing, and `setVariable` to test named variables. This is a manual fixture, not a full simulation of how Spring Data binds repository parameters.

SpEL uses `#variableName` syntax for variables supplied via the evaluation context. `#root` references the root object of the evaluation. [Spring Framework: Variables](https://docs.spring.io/spring-framework/reference/core/expressions/language-ref/variables.html).

## 4. Sample JUnit test suite

The example uses Java 17, a version of Spring Data Commons with `ValueExpressionParser.create()` (since 3.4), Spring Context, Spring Expression, and JUnit Jupiter. Select compatible Spring versions from your project's dependency management; do not mix arbitrary library versions just to copy the example.

The class below is an in-memory test that neither connects to a database nor boots all of Spring Boot. Tests use `assertThrows` to verify the exception type at the exact operation; JUnit returns the caught exception if you need to inspect its properties further. [JUnit 5: Assertions and expected exceptions](https://docs.junit.org/5.11.4/user-guide/#writing-tests-assertions).

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNotNull;
import static org.junit.jupiter.api.Assertions.assertNull;
import static org.junit.jupiter.api.Assertions.assertThrows;

import java.util.Locale;
import java.util.Map;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.support.DefaultListableBeanFactory;
import org.springframework.context.expression.BeanFactoryResolver;
import org.springframework.core.env.MapPropertySource;
import org.springframework.core.env.StandardEnvironment;
import org.springframework.data.expression.ValueEvaluationContext;
import org.springframework.data.expression.ValueExpression;
import org.springframework.data.expression.ValueExpressionParser;
import org.springframework.expression.EvaluationException;
import org.springframework.expression.ParseException;
import org.springframework.expression.spel.support.StandardEvaluationContext;

public class MissingExpressionInputsTest {

    private static final String COMPOSITE =
            "${lesson.prefix}-#{@tenantNames.normalize(#root[0])}";

    private final ValueExpressionParser parser = ValueExpressionParser.create();

    private record Fixture(
            StandardEnvironment environment,
            StandardEvaluationContext spel,
            DefaultListableBeanFactory beans) {

        ValueEvaluationContext context() {
            return ValueEvaluationContext.of(environment, spel);
        }
    }

    private static Fixture fixture(Map<String, Object> properties, Object root) {
        var environment = new StandardEnvironment();
        environment.getPropertySources().remove(
                StandardEnvironment.SYSTEM_PROPERTIES_PROPERTY_SOURCE_NAME);
        environment.getPropertySources().remove(
                StandardEnvironment.SYSTEM_ENVIRONMENT_PROPERTY_SOURCE_NAME);
        environment.getPropertySources().addFirst(
                new MapPropertySource("expression-test", properties));

        var beans = new DefaultListableBeanFactory();
        var spel = new StandardEvaluationContext(root);
        spel.setBeanResolver(new BeanFactoryResolver(beans));
        return new Fixture(environment, spel, beans);
    }

    public static final class TenantNames {
        public String normalize(String tenant) {
            if (tenant == null || tenant.isBlank()) {
                throw new IllegalArgumentException("Tenant is required");
            }
            return tenant.strip().toLowerCase(Locale.ROOT);
        }
    }

    public static final class TenantInput {
        private final String tenantId;

        public TenantInput(String tenantId) {
            this.tenantId = tenantId;
        }

        public String getTenantId() {
            return tenantId;
        }
    }

    private static String requiredTenant(
            ValueExpression expression, ValueEvaluationContext context) {
        Object value = expression.evaluate(context);
        if (!(value instanceof String tenant) || tenant.isBlank()) {
            throw new IllegalArgumentException("Tenant must be a non-empty string");
        }
        return tenant;
    }

    @Test
    void completeCompositeUsesPropertyBeanAndArgument() {
        var f = fixture(Map.of("lesson.prefix", "orders"),
                new Object[] {"Tenant-A"});
        f.beans().registerSingleton("tenantNames", new TenantNames());

        Object result = parser.parse(COMPOSITE).evaluate(f.context());

        assertEquals("orders-tenant-a", result);
    }

    @Test
    void missingRequiredPropertyFailsAtEvaluation() {
        var f = fixture(Map.of(), new Object[0]);
        ValueExpression expression = parser.parse("${lesson.stage}");

        EvaluationException error = assertThrows(EvaluationException.class,
                () -> expression.evaluate(f.context()));

        assertNotNull(error.getCause());
    }

    @Test
    void missingOptionalPropertyUsesDeclaredDefault() {
        var f = fixture(Map.of(), new Object[0]);

        Object result = parser.parse("${lesson.stage:local}")
                .evaluate(f.context());

        assertEquals("local", result);
    }

    @Test
    void emptyPropertyIsDifferentFromMissingProperty() {
        var f = fixture(Map.of("lesson.stage", ""), new Object[0]);

        Object result = parser.parse("${lesson.stage:local}")
                .evaluate(f.context());

        assertEquals("", result);
    }

    @Test
    void numericPlaceholderReturnsText() {
        var f = fixture(Map.of(), new Object[0]);

        Object result = parser.parse("${lesson.limit:20}")
                .evaluate(f.context());

        assertEquals("20", result);
    }

    @Test
    void configuredResolverCannotFindMissingBean() {
        var f = fixture(Map.of(), new Object[0]);
        ValueExpression expression = parser.parse("#{@tenantNames}");

        assertThrows(EvaluationException.class,
                () -> expression.evaluate(f.context()));
    }

    @Test
    void registeredBeanStillNeedsAResolverInThisContext() {
        var f = fixture(Map.of(), new Object[0]);
        f.beans().registerSingleton("tenantNames", new TenantNames());
        f.spel().setBeanResolver(null);
        ValueExpression expression = parser.parse("#{@tenantNames}");

        assertThrows(EvaluationException.class,
                () -> expression.evaluate(f.context()));
    }

    @Test
    void unknownNamedVariableCanEvaluateToNull() {
        var f = fixture(Map.of(), new Object[0]);

        Object result = parser.parse("#{#tenantId}").evaluate(f.context());

        assertNull(result);
    }

    @Test
    void suppliedNamedVariableHasExpectedValue() {
        var f = fixture(Map.of(), new Object[0]);
        f.spel().setVariable("tenantId", "tenant-a");

        Object result = parser.parse("#{#tenantId}").evaluate(f.context());

        assertEquals("tenant-a", result);
    }

    @Test
    void missingIndexedArgumentFailsAtEvaluation() {
        var f = fixture(Map.of(), new Object[0]);
        ValueExpression expression = parser.parse("#{#root[0]}");

        assertThrows(EvaluationException.class,
                () -> expression.evaluate(f.context()));
    }

    @Test
    void existingNullArgumentIsNotAnOutOfBoundsArgument() {
        var f = fixture(Map.of(), new Object[] {null});

        Object result = parser.parse("#{#root[0]}").evaluate(f.context());

        assertNull(result);
    }

    @Test
    void propertyTypoOnRootFailsAtEvaluation() {
        var f = fixture(Map.of(), new TenantInput("tenant-a"));
        ValueExpression expression = parser.parse("#{#root.tennatId}");

        assertThrows(EvaluationException.class,
                () -> expression.evaluate(f.context()));
    }

    @Test
    void wrongVariableTypeFailsWhenCallingStringMethod() {
        var f = fixture(Map.of(), new Object[0]);
        f.spel().setVariable("tenantId", 42);
        ValueExpression expression = parser.parse("#{#tenantId.toUpperCase()}");

        assertThrows(EvaluationException.class,
                () -> expression.evaluate(f.context()));
    }

    @Test
    void invalidSyntaxFailsBeforeAnyEvaluation() {
        assertThrows(ParseException.class, () -> parser.parse("#{1 + }"));
    }

    @Test
    void requiredTenantRejectsMissingBlankAndWrongType() {
        ValueExpression expression = parser.parse("#{#tenantId}");
        var f = fixture(Map.of(), new Object[0]);

        assertThrows(IllegalArgumentException.class,
                () -> requiredTenant(expression, f.context()));

        f.spel().setVariable("tenantId", "   ");
        assertThrows(IllegalArgumentException.class,
                () -> requiredTenant(expression, f.context()));

        f.spel().setVariable("tenantId", 42);
        assertThrows(IllegalArgumentException.class,
                () -> requiredTenant(expression, f.context()));

        f.spel().setVariable("tenantId", "tenant-a");
        assertEquals("tenant-a", requiredTenant(expression, f.context()));
    }

    @Test
    void parsedExpressionUsesEachContextsOwnVariable() {
        ValueExpression expression = parser.parse("#{#tenantId}");
        var first = fixture(Map.of(), new Object[0]);
        var second = fixture(Map.of(), new Object[0]);
        var missing = fixture(Map.of(), new Object[0]);
        first.spel().setVariable("tenantId", "tenant-a");
        second.spel().setVariable("tenantId", "tenant-b");

        assertEquals("tenant-a", expression.evaluate(first.context()));
        assertEquals("tenant-b", expression.evaluate(second.context()));
        assertNull(expression.evaluate(missing.context()));
    }

    @Test
    void compositeFailsWhenOnlyPropertyIsMissing() {
        var f = fixture(Map.of(), new Object[] {"tenant-a"});
        f.beans().registerSingleton("tenantNames", new TenantNames());
        ValueExpression expression = parser.parse(COMPOSITE);

        assertThrows(EvaluationException.class,
                () -> expression.evaluate(f.context()));
    }

    @Test
    void compositeFailsWhenOnlyBeanIsMissing() {
        var f = fixture(Map.of("lesson.prefix", "orders"),
                new Object[] {"tenant-a"});
        ValueExpression expression = parser.parse(COMPOSITE);

        assertThrows(EvaluationException.class,
                () -> expression.evaluate(f.context()));
    }

    @Test
    void compositeFailsWhenOnlyArgumentIsMissing() {
        var f = fixture(Map.of("lesson.prefix", "orders"), new Object[0]);
        f.beans().registerSingleton("tenantNames", new TenantNames());
        ValueExpression expression = parser.parse(COMPOSITE);

        assertThrows(EvaluationException.class,
                () -> expression.evaluate(f.context()));
    }
}
```

These tests express expectations for the chosen fixture and contract. When adding them to a project, run them against your project's dependency versions to confirm actual behavior. Do not treat the example content as a report that the tests were run in the reader's environment.

## 5. Interpreting missing-property test results

### 5.1. Missing required key

In `missingRequiredPropertyFailsAtEvaluation`, parsing occurs outside the `assertThrows` lambda. This structure proves the expression parsed successfully and the error is expected during evaluation.

The `PlaceholderExpression` implementation linked below calls `Environment.resolveRequiredPlaceholders(...)`; when it encounters `IllegalArgumentException`, it wraps it in `EvaluationException`. That explains why tests at the Value Expression layer catch `EvaluationException`, rather than assuming they directly catch an error from Environment. [PlaceholderExpression source](https://raw.githubusercontent.com/spring-projects/spring-data-commons/main/src/main/java/org/springframework/data/expression/PlaceholderExpression.java).

If the goal is to test `Environment.resolveRequiredPlaceholders(...)` directly, the exception type at that test boundary may differ. Catch the exception of the API you are actually calling rather than treating one lower-layer test as a template for every other layer.

### 5.2. Default values can mask configuration mistakes

`${lesson.stage:local}` is fine if `local` is an application-accepted default. It is not suitable for every property. For example, a tenant or data-store name used to isolate customers typically must be supplied explicitly per system policy.

Tests need both sides: when the property exists, the configured value is used; when missing, the fallback works per contract. If you only test that a missing property gets the fallback, a bug causing the application to always ignore real configuration could go unnoticed.

### 5.3. Empty does not mean absent

The `emptyPropertyIsDifferentFromMissingProperty` test confirms that a key with an empty string value is not automatically replaced with the fallback in this fixture. If the product requires empty strings to be rejected or normalized as well, add checks at the application boundary.

The `PropertyResolver` API distinguishes reading a property, requiring a property, and resolving placeholders. These operations must be tested according to their distinct purposes. [PropertyResolver API](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/core/env/PropertyResolver.html).

Beyond empty strings, consider whitespace-only strings and wrong data types. Property `lesson.limit=abc` may resolve as a normal string yet fail when converting to a number. That is a contract or type-conversion error after the property was found, not a missing property.

## 6. Interpreting missing-bean test results

At least three scenarios should be kept separate:

| Scenario | Fixture state | What the test proves |
| --- | --- | --- |
| No resolver | Bean exists in factory, context has no resolver | Context lacks lookup mechanism |
| Resolver present but bean missing | Resolver points to empty factory | No bean exists under the name requested by the expression |
| Bean exists but wrong method or signature | Bean is found, method does not match the call | Method invocation failure, not a missing bean |

Do not name a test "missing bean" when the cause is a missing resolver. This distinction helps when an expression works in the full application yet fails in a unit test with a manually constructed context.

The sample tests use a simple bean that performs no I/O. That keeps real errors focused on the expression mechanism. If a bean also calls a remote API, tests must separate bean-lookup failures from downstream service failures.

If an application has multiple application contexts or multiple bean factories, a bean existing in another container does not prove the expression's resolver can see it. Integration tests should use the exact container serving the repository or mapper under test.

## 7. Interpreting missing-parameter test results

### 7.1. An unset variable can return null

`unknownNamedVariableCanEvaluateToNull` records the case where `#{#tenantId}` returns null in this lesson's `StandardEvaluationContext`. You should not write a test asserting that every missing variable throws an error.

If you go on to invoke `#{#tenantId.toUpperCase()}` on a missing variable, an error can occur due to invoking a method on null. The two expressions have different contracts even though both reference `tenantId`.

Manual fixtures are not enough to distinguish every "variable not supplied" case from "variable assigned null" via the evaluation result alone. If the application needs to distinguish parameter presence from parameter value, preserve that information in the binding layer or an appropriate input structure.

### 7.2. An empty array differs from an array with a null element

With an `Object[]` root, missing index `[0]` is an indexing error. With an array containing one null element, that slot exists and the expression can return null.

Do not use `new Object[] {null}` to simulate "no arguments" if the goal is to test a missing array element. Likewise, changing argument order in the fixture can cause the expression to read the wrong data while still evaluating successfully.

### 7.3. Validating required data at the application boundary

The example's `requiredTenant` helper checks both type and a non-empty string. Because this is an application-defined contract, tests expect `IllegalArgumentException` from the helper when the value is invalid. It does not pretend that the parser itself enforces tenant rules.

Checking "non-empty string" is also not tenant authorization. A syntactically valid string must still be checked against the caller's identity and permissions.

If you choose to signal business errors with a custom exception, test that exception type and the outer caller's behavior. Do not catch all expression errors and fall back to a default tenant, as a configuration mistake can become a query against another data scope.

## 8. Safe navigation and fallbacks must be tested intentionally

SpEL supports safe navigation `?.` so an operation on a null object can return null instead of throwing; remaining parts of a composite expression may still be evaluated. [Spring Framework: Safe Navigation Operator](https://docs.spring.io/spring-framework/reference/core/expressions/language-ref/operator-safe-navigation.html).

Example expression for an optional display name:

```text
#{#displayName?.trim() ?: 'Guest'}
```

When `displayName` is missing or null, the `trim` call is guarded. When `trim` produces an empty string, Elvis can choose `Guest`. In SpEL, Elvis also treats an empty string as a case that triggers the default branch. [Spring Framework: The Elvis Operator](https://docs.spring.io/spring-framework/reference/core/expressions/language-ref/operator-elvis.html).

An appropriate test table for this expression is:

| `displayName` input | Expected result |
| --- | --- |
| Variable not set | `Guest` |
| `""` | `Guest` |
| `"   "` | `Guest` |
| `" Lan "` | `Lan` |
| Integer instead of string | Error per the example's type contract |

Do not assume safe navigation handles every error. It does not create missing beans, supply non-existent array elements, or turn an integer into a string with a `trim` method.

For a required tenant or configuration determining a data target, a fallback can hide a failure that should halt processing. Tests must ensure fallbacks are used only for explicitly designated optional data.

## 9. Testing composite expressions by removing one dependency at a time

The `COMPOSITE` expression uses property `lesson.prefix`, bean `tenantNames`, and the first argument. The test suite has one complete case and three cases removing only one dependency.

This makes root causes explainable: each test keeps the other two dependencies identical to the passing case. Avoid removing all components at once and guessing which failure should appear first.

When multiple dependencies are missing simultaneously, the first error order may reflect the implementation's evaluation order. Only assert that order if the application truly has a contract depending on it. If the goal is detecting invalid configuration, testing each dependency individually usually yields clearer diagnostics.

Also test the parsed expression across consecutive contexts. The `parsedExpressionUsesEachContextsOwnVariable` test proves that data from a previous invocation is not carried over as the result for a subsequent context missing that data in this example's usage.

This test does not prove every cache implementation or context provider is thread-safe under concurrency. If the application caches results itself, shares mutable contexts, or keeps the tenant in a singleton, test that exact component directly.

## 10. From expression tests to real repository tests

The tests above exercise the parser, resolver, and manual context. They do not test how repository parameter names are discovered, helpers are published, queries are rewritten, or values are bound to the store.

Spring Data provides `QueryMethodValueEvaluationContextAccessor` to create providers based on query method parameter metadata. This shows that the repository context has integration pieces beyond a manually constructed `StandardEvaluationContext`. [QueryMethodValueEvaluationContextAccessor API](https://docs.spring.io/spring-data/commons/docs/current/api/org/springframework/data/repository/query/QueryMethodValueEvaluationContextAccessor.html).

When writing integration tests, use the exact data module and binding syntax the module supports. Do not feed a raw query string containing `:#{...}` or `?#{...}` into a manual parser and treat it as a complete repository test.

An integration test suite can include:

1. Calling the repository with complete properties and beans; verifying returned data or query parameters match the contract.
2. Booting a configuration missing a required property; observing whether failure happens at bootstrap, first call, or another point per module and setup.
3. Removing a bean or extension actually used by the query; verifying the error traces back to the missing dependency.
4. Passing null or invalid values into a repository method when the signature permits it; clarifying the responsibilities of validation, expressions, and binding.
5. Checking declared parameter names and how the build supplies name metadata; do not confuse variables manually set in fixtures with actual parameter names.
6. With reactive repositories, ensuring the publisher is subscribed in tests to observe errors raised upon subscription, rather than only testing publisher creation.

Omitting a Java argument when calling a method with fixed parameters directly is a compile-time error. Therefore, the "missing root element" scenario in unit tests does not mean Java lets you invoke a repository missing an argument. It tests a context or binding contract that infrastructure may produce.

Do not claim all expression errors occur at application startup. Some values are only evaluated when used; test at the point where the application relies on that value.

## 11. Writing strong, maintainable assertions

### 11.1. Assert on the exact operation that fails

Separate parsing from evaluating in runtime-data error tests. In syntax error tests, invoke only parsing inside the lambda. This layout prevents a test from passing due to an error in a different phase.

Avoid `assertThrows(Exception.class, ...)`: too many unrelated failures satisfy the assertion. Assert the exception type of the boundary under test, then add assertions on the cause or error code when that information belongs to the contract.

### 11.2. Do not depend verbatim on internal messages

SpEL error messages can change across versions. A test comparing an entire stack trace or full message string is brittle without reflecting real product behavior changes.

If checking messages, prefer application-managed business exceptions or a stable, decided component. For infrastructure tests, exception type, appropriate cause, and controlled context data are usually more meaningful.

### 11.3. Verify both value and intent

For numeric-valued placeholders, verify the received type. For target data names, verify the full resulting string. For optional data, verify the fallback in the right cases. For required data, verify execution stops before calling downstream components.

For example, if the application requires a tenant before querying, service-layer tests should verify that the repository is not invoked when the tenant is missing. An assertion looking only at an expression exception does not prove that rule.

## 12. Practice exercises

1. Place the test suite in a demo project with compatible dependencies and run the in-memory cases using the project's existing test runner.
2. Add a test proving a configured property overrides the fallback, and a test where a whitespace-only property is handled properly by the application's validation layer.
3. Register the bean under a different name to distinguish a wrong bean name from a wrong bean method.
4. Add a control test reading `#root.tenantId` correctly before the typo test, and explain why a root property differs from the `#tenantId` variable.
5. Run `displayName` through the safe-navigation input table; verify both fallback behavior and wrong-type data.
6. Create a layer that calls `requiredTenant` before repository operations and prove the data operation does not run when the tenant is missing.
7. Pick a real query from the module you are using, then write integration tests for the property, bean, or parameter name that query depends on.

When reading a failing test, be able to identify which data sources the expression uses, which source was intentionally omitted, whether the failure occurred at parse or evaluate time, and whether a null result is accepted by the application contract. That is the foundation for expression tests that catch meaningful configuration and binding errors.