# Environment, beans, and evaluation context

## 1. Where does an expression get its data?

An expression like `orders-${app.stage:local}-#{#region}` has two different needs: retrieving the `app.stage` configuration and retrieving the `region` variable for the current execution. If the expression also calls `@routingNames.suffixFor(...)`, it needs bean lookup capabilities as well. The expression string does not carry those data sources on its own.

In the **Value Expressions** chapter of the **SPRING_DATA_COMMONS** module, this lesson focuses on how to provide `Environment`, beans, and evaluation contexts for Value Expressions. This is shared infrastructure knowledge; integration points in mapping, repositories, and queries still depend on the data module.

A sound design clarifies four things: where the expression is defined, where the data for a given evaluation comes from, what the context allows accessing, and how the caller uses the result. Distinguishing these four aspects helps avoid reading the wrong configuration, looking up the wrong bean, or reusing a previous request's data for the next request.

| Component | Primary responsibility | Example |
| --- | --- | --- |
| `Environment` | Provides properties and profile information | Value of `app.stage` |
| SpEL `EvaluationContext` | Provides root, variables, resolvers, and evaluation capabilities | `#root.tenantId`, `#region` |
| `BeanResolver` | Looks up beans by name when requested by the expression | `@routingNames` |
| `ValueEvaluationContext` | Combines Environment with the SpEL context | A complete context for a Value Expression |
| Context provider | Creates or supplies a context based on input | Root and variables of a repository invocation |

## 2. Distinguishing placeholders, SpEL, and composite expressions

### 2.1. Placeholders use Environment

`${app.stage}` requests looking up the `app.stage` property. `${app.stage:local}` has a default value of `local` when the property is not resolved under the active placeholder contract.

Property names are not SpEL variable names. Declaring a `stage` variable via `setVariable` does not make `${stage}` read that variable's value. Conversely, adding an `app.stage` property to Environment does not automatically create a `#stage` variable.

### 2.2. SpEL uses the evaluation context

`#{#region}` retrieves the `region` variable; `#{#root.tenantId}` reads a property of the root; `#{@routingNames.suffixFor('tenant-a')}` requires looking up a bean and invoking a method on it.

Value Expressions allow using each form individually or combining them with literal text. In practice, only evaluate expressions defined by trusted sources, such as annotations or application code. [Spring Data Commons: Value Expressions Fundamentals](https://docs.spring.io/spring-data/commons/reference/value-expressions.html).

| Input string | Required data sources |
| --- | --- |
| `orders` | No dynamic data required |
| `${app.stage:local}` | Environment |
| `#{#region}` | Variable already set in the SpEL context |
| `#{#root.tenantId}` | Root with the corresponding property |
| `#{@routingNames.suffixFor(#root.tenantId)}` | Root, bean resolver, and a bean with the right name |
| `orders-${app.stage:local}-#{#region}` | Both Environment and SpEL context |

The `#{...}` syntax here is the Value Expression wrapper. If you use `SpelExpressionParser.parseExpression(...)` directly in standard expression mode, passing the string differs from the Value Expression API. Do not swap parsers while assuming all template conventions stay the same.

## 3. Environment and PropertySource ordering

### 3.1. An Environment has multiple property sources

`Environment` is not synonymous with a single configuration file. Values can come from property sources added by the application, JVM system properties, or process environment variables.

`StandardEnvironment` searches system properties before system environment variables by default. Sources can be added, removed, or reordered through property sources. [StandardEnvironment API](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/core/env/StandardEnvironment.html).

```java
import java.util.Map;
import org.springframework.core.env.MapPropertySource;
import org.springframework.core.env.StandardEnvironment;

var environment = new StandardEnvironment();
Map<String, Object> settings = Map.of(
        "app.stage", "demo",
        "app.prefix", "orders");

environment.getPropertySources().addFirst(
        new MapPropertySource("lesson-settings", settings));

System.out.println(environment.getProperty("app.stage")); // demo
```

`addFirst` places the example's source at the top of the list. That is an explicit choice in the example; in a real application, check the existing property source order before adding a source that can override others.

Instantiating `new StandardEnvironment()` directly does not automatically load Spring Boot's `application.yml`. Boot has its own configuration loading pipeline. When integrating into an application with a container, you generally need to use the application context's own Environment rather than creating a new Environment and expecting the same configuration.

### 3.2. Missing values and empty values

`PropertyResolver` distinguishes `getProperty`, `getRequiredProperty`, `resolvePlaceholders`, and `resolveRequiredPlaceholders`. The required variants demand that the corresponding value be resolved, whereas regular lookup methods can return `null` when not found. [PropertyResolver API](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/core/env/PropertyResolver.html).

In the Spring Data placeholder implementation linked below, evaluation uses `Environment.resolveRequiredPlaceholders` and translates placeholder resolution errors into evaluation errors. Therefore, you should not expect a missing required placeholder to always remain intact as literal text. [PlaceholderExpression source](https://raw.githubusercontent.com/spring-projects/spring-data-commons/main/src/main/java/org/springframework/data/expression/PlaceholderExpression.java).

Having a default value does not replace data validation. A property that exists with an empty string or invalid content must be handled according to the application's contract. For example, an empty collection name is still unusable even if `${data.collection:orders}` has a fallback.

### 3.3. Environment is not a place to store request state

A property like `app.stage` fits deployment configuration. The logged-in tenant, current user, or transaction ID fits per-invocation data better.

Do not mutate shared properties in Environment before each request to make `${tenant.id}` return the active tenant. Two concurrent requests can observe the same configuration source being modified. Pass data through the root, variables, or a provider with an appropriate lifecycle.

## 4. Root object, variables, and beans are three distinct access paths

### 4.1. Root object

`StandardEvaluationContext` can take a root object. Properties or method invocations without an explicit target can be resolved against the root. `#root` lets the expression explicitly indicate the data source. [StandardEvaluationContext API](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/expression/spel/support/StandardEvaluationContext.html).

For example, if the root has a `getTenantId()` getter:

```text
#{#root.tenantId}
```

If the root is the array of repository method arguments, the meaning of root differs from when the root is a request object. Do not assume `#root` is always an entity or always the logged-in user.

### 4.2. Named variables

```java
spelContext.setVariable("region", "apac");
```

Variables are referenced with `#region`. When a variable shares a name with a property on the root, `#region` still expresses a request to read the variable, while `#root.region` expresses a request to read the property on the root.

Using clear, purposeful names helps avoid confusion. In a flow with multiple context extensions, also avoid exposing overly generic property or function names that make the expression contract hard to follow.

### 4.3. Bean references

The `@beanName` SpEL syntax requires the context to have a bean resolver. Having a bean in the Spring container does not automatically allow every manually created `StandardEvaluationContext` to find that bean. [Spring Framework: Bean References](https://docs.spring.io/spring-framework/reference/core/expressions/language-ref/bean-references.html).

```java
spelContext.setBeanResolver(new BeanFactoryResolver(applicationContext));
```

`BeanFactoryResolver` performs lookups against the supplied `BeanFactory`. [BeanFactoryResolver API](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/context/expression/BeanFactoryResolver.html).

With a bean named `routingNames`, the example expression is:

```text
#{@routingNames.suffixFor(#root.tenantId)}
```

`@routingNames` is not `#routingNames`. The latter is a variable and only works in that sense when the variable has been supplied. An integrated context may add property accessors or extensions to resolve names differently, but do not generalize that behavior to a manually constructed context.

## 5. Complete example: combining Environment, root, variables, and beans

This example uses Java 17, Spring Context, Spring Expression, and a version of Spring Data Commons with `ValueExpressionParser.create()`; this zero-argument overload has been available since Commons 3.4. It is an in-memory evaluation program requiring no database connection.

```java
import java.util.Map;
import org.springframework.context.expression.BeanFactoryResolver;
import org.springframework.context.support.GenericApplicationContext;
import org.springframework.core.env.MapPropertySource;
import org.springframework.core.env.StandardEnvironment;
import org.springframework.data.expression.ValueEvaluationContext;
import org.springframework.data.expression.ValueExpression;
import org.springframework.data.expression.ValueExpressionParser;
import org.springframework.expression.spel.support.StandardEvaluationContext;

public class ValueExpressionContextDemo {

    public static final class RequestRoot {
        private final String tenantId;

        public RequestRoot(String tenantId) {
            this.tenantId = tenantId;
        }

        public String getTenantId() {
            return tenantId;
        }
    }

    public static final class RoutingNames {
        public String suffixFor(String tenantId) {
            return switch (tenantId) {
                case "tenant-a" -> "east";
                case "tenant-b" -> "west";
                default -> throw new IllegalArgumentException(
                        "Tenant is not configured");
            };
        }
    }

    public static void main(String[] args) {
        var environment = new StandardEnvironment();
        Map<String, Object> settings = Map.of(
                "app.prefix", "orders",
                "app.stage", "demo");

        environment.getPropertySources().addFirst(
                new MapPropertySource("lesson-settings", settings));

        try (var applicationContext = new GenericApplicationContext()) {
            applicationContext.setEnvironment(environment);
            applicationContext.registerBean("routingNames", RoutingNames.class);
            applicationContext.refresh();

            var root = new RequestRoot("tenant-a");
            var spelContext = new StandardEvaluationContext(root);
            spelContext.setVariable("region", "apac");
            spelContext.setBeanResolver(
                    new BeanFactoryResolver(applicationContext));

            ValueEvaluationContext context = ValueEvaluationContext.of(
                    applicationContext.getEnvironment(), spelContext);

            ValueExpressionParser parser = ValueExpressionParser.create();
            ValueExpression expression = parser.parse(
                    "${app.prefix}-"
                    + "#{@routingNames.suffixFor(#root.tenantId)}-"
                    + "#{#region}");

            System.out.println(expression.evaluate(context));
            // orders-east-apac

            System.out.println(parser.parse("${app.stage:local}")
                    .evaluate(context));
            // demo

            System.out.println(parser.parse("${lesson.missing:default}")
                    .evaluate(context));
            // default

            System.out.println(parser.parse("#{#root.tenantId}")
                    .evaluate(context));
            // tenant-a
        }
    }
}
```

The resulting string is formed from three identifiable sources: Environment supplies `orders`, the bean returns `east` after receiving the tenant from the root, and the `region` variable supplies `apac`.

`ValueEvaluationContext.of(environment, evaluationContext)` combines the two context components; the API does not say it scans the application context automatically or adds a bean resolver by itself. [ValueEvaluationContext API](https://docs.spring.io/spring-data/commons/docs/current/api/org/springframework/data/expression/ValueEvaluationContext.html).

`ValueExpressionParser` creates the parsed expression object for later re-evaluation. [ValueExpressionParser API](https://docs.spring.io/spring-data/commons/docs/current/api/org/springframework/data/expression/ValueExpressionParser.html).

If you remove the bean resolver configuration from the example, placeholders still have a data source, but the bean reference loses its lookup mechanism. If you remove the `region` variable, the root still exists, but that does not produce a value for `#region`. Each source has an independent contract.

## 6. Accessing Environment inside SpEL must be provided explicitly

Having Environment in `ValueEvaluationContext` serves placeholder resolution. It does not mean a manually created SpEL context already has an `#environment` variable.

If a SpEL expression needs to call Environment, you can expose it explicitly as a variable:

```java
spelContext.setVariable("environment", environment);

Object stage = parser.parse(
        "#{#environment.getProperty('app.stage', 'local')}")
        .evaluate(context);
```

The snippet above assumes the variables `spelContext`, `environment`, `parser`, and `context` are in the same scope as the previous example. `#environment` works because of the `setVariable` call.

The `#{@environment.getProperty('app.stage')}` form instead requires a bean resolver and a bean named `environment`. The `#{environment.getProperty('app.stage')}` form without `#` or `@` must be resolved via root, property accessors, or extensions provided by the context.

Do not switch back and forth between the three forms just because the names look similar. When an expression snippet works in an annotation but fails when calling the API manually, compare the context and resolvers before changing the expression content.

Also avoid building SpEL strings by directly interpolating property values or request data into expression code. If a value is just data, pass it via variables or root to keep a clear boundary between data and syntax.

## 7. Context provider: supplying context per invocation

### 7.1. Context is data and capabilities; provider is how to obtain it

`ValueEvaluationContextProvider` supplies a `ValueEvaluationContext` given a root object. The API also has an overload accepting expression dependencies so the provider can construct a context tailored to the expression's needs. [ValueEvaluationContextProvider API](https://docs.spring.io/spring-data/commons/docs/current/api/org/springframework/data/expression/ValueEvaluationContextProvider.html).

A manual provider can create a fresh SpEL context for each root:

```java
import org.springframework.context.expression.BeanFactoryResolver;
import org.springframework.data.expression.ValueEvaluationContext;
import org.springframework.data.expression.ValueEvaluationContextProvider;
import org.springframework.expression.spel.support.StandardEvaluationContext;

ValueEvaluationContextProvider provider = rootObject -> {
    var evaluationContext = new StandardEvaluationContext(rootObject);
    evaluationContext.setVariable("region", "apac");
    evaluationContext.setBeanResolver(
            new BeanFactoryResolver(applicationContext));

    return ValueEvaluationContext.of(
            applicationContext.getEnvironment(), evaluationContext);
};

Object first = expression.evaluate(provider.getEvaluationContext(
        new ValueExpressionContextDemo.RequestRoot("tenant-a")));
Object second = expression.evaluate(provider.getEvaluationContext(
        new ValueExpressionContextDemo.RequestRoot("tenant-b")));

System.out.println(first);  // orders-east-apac
System.out.println(second); // orders-west-apac
```

This snippet is placed within the scope of the application context and expression from the previous example, before the context is closed. The two evaluations reuse the same parsed expression but have separate roots and SpEL contexts. The `RoutingNames` bean does not store the tenant in a mutable field, so it can handle different inputs without mutating shared state.

A provider does not inherently recreate everything; that is an implementation choice. When designing a custom provider, decide which parts are shared configuration and which belong to the individual invocation.

### 7.2. Query method context includes method metadata

`QueryMethodValueEvaluationContextAccessor` is a factory that creates a value evaluation context provider for query method parameters; it has constructors taking an application context or an Environment along with the corresponding context infrastructure. [QueryMethodValueEvaluationContextAccessor API](https://docs.spring.io/spring-data/commons/docs/current/api/org/springframework/data/repository/query/QueryMethodValueEvaluationContextAccessor.html).

Because repositories have parameter metadata and their own binding mechanisms, do not replace a query method context with an empty `StandardEvaluationContext` and expect the same variables or helpers.

Similarly, parameter variable names, indexed argument access syntax, and helper functions are not a global set of names available in every context. When using them in repositories, rely on the module's documentation and the actual query method configuration.

## 8. Context extension: exposing extra data by contract

### 8.1. Adding properties via EvaluationContextExtension

`EvaluationContextExtension` lets you add properties, functions, and a root object to contexts provided by extension-aware infrastructure. [EvaluationContextExtension API](https://docs.spring.io/spring-data/commons/docs/current/api/org/springframework/data/spel/spi/EvaluationContextExtension.html).

The example below exposes a single distinctively named property for easy observation:

```java
import java.util.Map;
import java.util.Objects;
import org.springframework.data.spel.spi.EvaluationContextExtension;

public final class TenantExtension implements EvaluationContextExtension {
    private final String tenantId;

    public TenantExtension(String tenantId) {
        this.tenantId = Objects.requireNonNull(tenantId);
    }

    @Override
    public String getExtensionId() {
        return "tenant";
    }

    @Override
    public Map<String, Object> getProperties() {
        return Map.of("currentTenantId", tenantId);
    }
}
```

Use the extension with an appropriate provider:

```java
import java.util.List;
import org.springframework.data.expression.ValueEvaluationContext;
import org.springframework.data.expression.ValueExpressionParser;
import org.springframework.data.spel.ExtensionAwareEvaluationContextProvider;

var extensions = new ExtensionAwareEvaluationContextProvider(
        List.of(new TenantExtension("tenant-a")));

var spelContext = extensions.getEvaluationContext(new Object());
var context = ValueEvaluationContext.of(environment, spelContext);
var expression = ValueExpressionParser.create().parse("#{currentTenantId}");

System.out.println(expression.evaluate(context)); // tenant-a
```

`ExtensionAwareEvaluationContextProvider` assembles the context from the supplied extensions, or looks up extensions from a bean factory when using the corresponding constructor. [ExtensionAwareEvaluationContextProvider API](https://docs.spring.io/spring-data/commons/docs/current/api/org/springframework/data/spel/ExtensionAwareEvaluationContextProvider.html).

This is an example that creates an extension with fixed data for a single demonstration. In a multi-tenant application, do not instantiate a singleton from the first request's tenant and reuse it forever. The tenant source must correspond to the active execution, and tenant access permissions must still be validated by the application.

If extending via `getRootObject()`, declare a concrete return type so the infrastructure has clear information about the exposed members. Do not put an entire application service into the root merely for convenience in calling multiple methods.

### 8.2. Reactive contexts need an appropriate data-supply path

Commons provides `ReactiveEvaluationContextExtension` to resolve extensions via `Mono` in the corresponding execution flow. [ReactiveEvaluationContextExtension API](https://docs.spring.io/spring-data/commons/docs/current/api/org/springframework/data/spel/spi/ReactiveEvaluationContextExtension.html).

A reactive request can switch threads; do not infer the tenant from a ThreadLocal using synchronous assumptions. Choose a provider and context-propagation approach suited to the reactive module, rather than making blocking calls inside an expression to fetch missing data.

## 9. Distinguishing parse, evaluate, result types, and caching

### 9.1. Successful parsing does not prove successful evaluation

Parsing validates and builds the representation of the expression string. Only at evaluation time are actual properties, root, variables, and beans required. A syntactically valid expression can still fail because a bean is missing, an invalid method is called, or the root lacks a required property.

SpEL distinguishes parse errors from evaluation errors; access capabilities depend on the evaluation context. [Spring Framework: Evaluation](https://docs.spring.io/spring-framework/reference/core/expressions/evaluation.html).

### 9.2. Do not assume every result is a String

`ValueExpression.evaluate(...)` returns `Object`, and the result may be `null`. [ValueExpression API](https://docs.spring.io/spring-data/commons/docs/current/api/org/springframework/data/expression/ValueExpression.html).

```text
#{2 + 3}               -> numeric value 5
${lesson.limit:20}     -> string "20" from placeholder
limit-#{2 + 3}         -> string "limit-5"
```

If the consumer requires an integer, specify and perform type conversion at the appropriate boundary. Do not cast a placeholder result to `(Integer)` simply because its content looks numeric.

For required data such as tenant, do not automatically treat a null result as permission to read all tenants. The caller must check the value and reject executions without a valid context per application policy.

### 9.3. Reusing expressions is different from keeping evaluation results

You can avoid repeated parsing by storing the parsed expression. However, the result `orders-east-apac` depends on the current root and variables. Storing the first result under a key consisting solely of the expression string can cause subsequent requests to receive the previous tenant's result.

The practical principle is to reuse expressions under the same evaluation configuration model, supply the right data for each evaluation, and only cache results when you have accounted for all inputs affecting them.

Also do not share a mutable SpEL context and continuously modify its root or variables across concurrent requests. A context wrapper does not make the state of the root or beans immutable.

Beans called from expressions should behave predictably. If a bean method performs I/O or mutates data, each evaluation can incur extra cost or side effects. Do not assume an expression in an annotation is invoked only once during the application lifecycle.

## 10. Applying to data modules and maintaining proper boundaries

Value Expressions appear in mapping annotations of supporting modules and in repository query methods. Support for mapping expressions differs from support for expressions in queries; in particular, do not extrapolate from MongoDB examples to mappings managed by a JPA provider.

For query methods, parameter markers can take forms like `:#{...}`, `?#{...}`, `:${...}`, or `?${...}` depending on the module. When calling `ValueExpressionParser` directly, use only Value Expression syntax; query binding markers belong to the query integration layer.

An Environment property is application configuration and does not automatically become an entity property. Similarly, being able to compute a collection name does not prove that the collection's indexes, permissions, or data structure are ready.

Within the scope of the Commons module, keep these boundaries clear:

- Derived queries based on method names do not become a place to execute arbitrary expression strings just because the application has a parser.
- QBE uses probes and matchers according to module capabilities; it does not automatically evaluate every string in a probe as SpEL.
- Projections and auditing have their own context infrastructure; the manually built context in this lesson does not automatically replace them.
- Paging, sorting, and parameter binding must still obey store capabilities, even when a value is computed by an expression.

If an expression contributes to determining a tenant or data target, the application must verify that the tenant and target fall within allowed scope. A syntactically valid string does not guarantee authorization.

## 11. Troubleshooting by missing data source

| Symptom | What to check first |
| --- | --- |
| Placeholder cannot be resolved | Whether the right Environment is used, whether the property source has the key, whether a valid fallback exists |
| Property has an unexpected value | Property source ordering and the actual Environment of the application context |
| `@routingNames` not found | Bean resolver, bean name, and bean factory in use |
| `#region` has no value | Whether the variable was set in the exact context used for this evaluation |
| Cannot read `#root.tenantId` | Root type, getter, and the root of the current execution path |
| Works in an annotation but fails manually | Compare resolvers, property accessors, extensions, and supplied variables |
| Next tenant receives previous tenant's target | Result caching, shared root or variables, or a bean holding request state |
| Result looks like a number but fails cast | Actual type of the result and conversion at the receiving end |
| Parse succeeds but evaluation fails | Data, beans, and methods are only resolved during evaluation |

When logging for diagnostics, prefer logging property names, bean names, root types, expression locations, and error types. Do not log the entire Environment or results containing secrets just to locate a missing configuration key.

## 12. Practice observing the context

In the demo program, run through the following scenarios in order:

1. Evaluate the composite expression and identify which part is supplied by Environment, root, bean, and variable.
2. Replace the example's property source, then compare `environment.getProperty(...)` values with placeholder results.
3. Use a missing key with a fallback and then a missing required key. Distinguish missing data from a property with an empty string.
4. Remove the bean resolver to observe the bean reference failure; keep Environment intact to see that placeholders have a separate contract.
5. Switch the root from `tenant-a` to `tenant-b` via two separate contexts. Explain why one parsed expression can produce two results.
6. Set a variable named `environment`, then compare `#environment`, `@environment`, and the unprefixed name in the exact context of the example.
7. Add `TenantExtension`, then create a context without that extension. Identify where the `currentTenantId` name is exposed from.
8. Compare the result types of a numeric expression, a string-formatted numeric placeholder, and a composite expression with literals.
9. In a repository application for your chosen module, compare the actual runtime context against the manual context before using the same expression in a query or mapping annotation.

When explaining results, always state which Environment is in use, what type the root has, which variables have been set, which container the bean resolver queries, and when the provider creates the context. This information determines the actual meaning of a Value Expression.