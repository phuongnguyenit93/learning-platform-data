# Caching, evaluation timing, and execution cost

## 1. Objectives and scope

In the **Value Expressions** chapter of the **Spring Data Commons** module, this lesson explains a common source of confusion: when an expression is cached, what is actually retained and what still has to run on every use?

After this lesson, you should be able to:

- Distinguish caching a parsed expression from caching an evaluation result.
- Determine evaluation timing based on the repository or mapper integration point.
- Identify the costs of context creation, placeholder resolution, and SpEL execution.
- Optimize expressions while keeping per-invocation data accurate.
- Design measurements to prove that a change helps.

Spring Data Commons provides the shared abstraction. Store modules decide how to integrate that abstraction into queries and mapping metadata. Therefore, there is no single evaluation schedule that applies to every annotation, every repository, and every kind of data store.

## 2. Separate three artifacts before talking about caching

Consider the expression:

```text
orders-${app.stage:dev}-#{#tenant}
```

Suppose `app.stage=qa` and the SpEL variable `tenant=shop-a`. The expected result is the string `orders-qa-shop-a`.

During processing, there are three distinct artifacts:

| Artifact | Content | Depends on per-invocation data? |
| --- | --- | --- |
| Declaration string | Text containing literals, placeholders, and SpEL | Can be fixed in code or metadata |
| Parsed expression | Structure that can be evaluated with a context | Can be reused across multiple contexts |
| Evaluation result | For example `orders-qa-shop-a` | Can depend on tenant, configuration, and other data |

The [Value Expressions Fundamentals](https://docs.spring.io/spring-data/commons/reference/value-expressions.html) documentation states that `ValueExpression` instances can be cached to avoid repeated parsing, while evaluation still incurs cost on each use.

From this, distinguish two operations:

```text
parse("orders-${app.stage:dev}-#{#tenant}")
    -> one ValueExpression

expression.evaluate(contextA)
    -> "orders-qa-shop-a"

expression.evaluate(contextB)
    -> "orders-qa-shop-b"
```

The same parsed expression can still produce multiple correct results under different contexts.

### 2.1. Caching the parsed expression

The goal is to avoid re-parsing a familiar declaration string.

The cache stores an object that can be executed repeatedly. It does not need to freeze the values of `tenant` or `app.stage` the first time the expression is seen.

This is usually the right starting point when the application has a stable set of declared expressions.

### 2.2. Caching the evaluation result

The goal is to skip the evaluation step itself if a suitable result already exists.

This changes the design questions. Beyond the expression string, you must determine which inputs affect the result, when they change, and how the cache is invalidated.

If you key the result solely on the declaration string, two tenants may receive the same target name even though their contexts differ.

### 2.3. Caches at other layers

| Cache type | What is retained | What must not be inferred from it |
| --- | --- | --- |
| Repository metadata cache | Method information and query structure | That all dynamic parameters are already computed |
| Parsed expression cache | `ValueExpression` or equivalent structure | That results no longer depend on context |
| Expression result cache | Computed value under a specific cache policy | That this is Commons' default behavior |
| Database/driver plan or statement cache | Query plan or prepared object | That SpEL no longer has to run |
| Business data cache | Data read by the application | That routing expressions were cached properly |

An application may use multiple cache layers simultaneously. When analyzing performance, name the exact piece being measured.

## 3. When is an expression evaluated?

### 3.1. Parse and evaluate have separate lifecycles

The processing flow can be visualized as follows:

```text
Read declaration string
    -> parse when needed
    -> retain parsed expression

When the integration point needs the value:
    -> obtain appropriate data and context
    -> evaluate expression
    -> use result for query or mapping
```

Parsing may occur during infrastructure initialization, metadata construction, or on first use. Details depend on the module, startup configuration, and version.

Do not treat successful application startup as proof that every expression has been evaluated with complete real-world data. A syntactically valid expression can still fail when a property or variable is missing or an invalid method is called in the context.

### 3.2. Repository query methods

When an expression depends on method parameters, the context used to compute the value must reflect the arguments of the corresponding invocation.

For instance, an expression referencing the invocation's tenant code cannot be replaced with the result computed from the first tenant just because method metadata was cached.

`ValueExpressionDelegate` coordinates the parser with the mechanism for creating context providers for query method parameters. Its API distinguishes creating a provider from parameter metadata from creating a context based on actual argument values; see [ValueExpressionDelegate](https://docs.spring.io/spring-data/commons/docs/current/api/org/springframework/data/repository/query/ValueExpressionDelegate.html).

However, do not assume "one repository call always equals exactly one evaluation":

- One operation may use multiple expressions.
- A paged query may run both a data branch and a count branch depending on the case.
- Additional processing paths or different context reuse patterns can change the evaluation count.

Measure the actual execution path of the module you use. Do not put side effects inside an expression and rely on an implicit call count.

### 3.3. Store mapping metadata

An annotation is where an expression is declared, but it does not by itself dictate that the expression is evaluated only once at startup.

A concrete example: Spring Data MongoDB's `@Document` API documents that the `collection` attribute supports SpEL to compute the collection name per operation. See [Document.collection](https://docs.spring.io/spring-data/mongodb/docs/current/api/org/springframework/data/mongodb/core/mapping/Document.html).

Thus, when supported by the module, a dynamic target name may need to be computed when executing an operation, even though entity metadata already existed beforehand.

Do not generalize this contract to every mapping annotation or other stores. Places handling field names, indexes, table names, or property values may have their own timing and mechanisms.

### 3.4. Reactive flows

With reactive APIs, distinguish three points in time:

1. Calling the method to build the publisher.
2. Subscribing to the publisher.
3. Executing the pipeline stage that needs the expression value.

The exact timing is determined by the integration path. Do not look only at a `Mono` or `Flux` return type and conclude the expression is always evaluated at the same point.

If a value depends on subscriber context, verify that data is read at the right time. Caching a result when building the publisher can retain a value that is no longer appropriate when the publisher is subscribed later.

## 4. Costs that remain after caching parsed expressions

Caching the parse step removes only part of the work.

| Component | Work that can occur | Eliminated by parse cache? |
| --- | --- | --- |
| Parse | Parsing syntax and building expression structure | Can be avoided on cache hit |
| Cache lookup | Looking up the parsed expression | Still present if using a keyed cache |
| Context creation | Preparing root object, variables, extensions, provider | Usually still needed per integration path |
| Placeholders | Looking up properties via Environment | Still runs when evaluating placeholders |
| SpEL | Property access, operators, conditionals, method calls | Still runs during evaluation |
| Work inside called methods | Computation, queries, or I/O written by the application | Not eliminated by parse cache |
| Result construction | String concatenation, object creation, type handling | Still runs per expression |
| Primary database | Sending and executing the repository operation's query | A separate cost |

Two expressions of similar length can have vastly different costs:

```text
#{#tenant}
#{#policy.resolveTarget(#tenant)}
```

The first expression only reads a variable. The second also executes `policy` logic. If `resolveTarget` calls a database or network service, that cost can dwarf parsing.

Caching the expression object does not automatically turn the `resolveTarget` method into a memoized function.

### 4.1. A simple cost model

Let:

- `N`: actual number of evaluations.
- `M`: number of parses due to cache misses.
- `P`: average parse cost.
- `L`: average cache lookup cost.
- `C`: average context preparation cost.
- `E`: expression evaluation cost, including logic it invokes.
- `F`: result creation or processing cost.

An approximate model:

```text
Re-parse every time:
T ≈ N × (P + C + E + F)

Cache parsed expression:
T ≈ M × P + N × (L + C + E + F)
```

If an expression is held directly in a field, a string-keyed cache lookup on every call may not even be needed. This model excludes memory management overhead, thread contention, or database work outside the expression itself.

If `E` is huge due to I/O, reducing `P` alone has limited effect. If many simple expressions are evaluated continuously, eliminating repeated parsing can matter more.

### 4.2. Example by work counts

Suppose 10,000 sequential executions occur across only 5 distinct declaration strings, with a cache large enough to hold all 5 and no eviction:

| Work item | Re-parse every run | Parse cache after warm-up |
| --- | --- | --- |
| Parse | 10,000 times | 5 initial cache misses |
| Evaluate | 10,000 times | 10,000 times |
| Preparing a per-run context in this scenario | 10,000 times | 10,000 times |
| Calling a method in the expression, if each evaluate calls it once | 10,000 times | 10,000 times |

This is an illustrative model, not benchmark data. With concurrency, eviction, or different organization, parse counts can differ; do not treat this table as a guarantee of "each key parses only once" for every cache.

## 5. Example: parse once, evaluate per context

The following example uses the Commons API to illustrate an explicit lifecycle. It does not register itself into a store's mapper or repository.

Fixed expression:

```text
orders-${app.stage:dev}-#{#tenant}
```

The `tenant` variable is a string in each context. Both the placeholder and the SpEL segment of the template produce string pieces.

```java
package com.example.expressions;

import java.util.Map;
import java.util.Objects;

import org.springframework.core.env.Environment;
import org.springframework.core.env.MapPropertySource;
import org.springframework.core.env.StandardEnvironment;
import org.springframework.data.expression.ValueEvaluationContext;
import org.springframework.data.expression.ValueExpression;
import org.springframework.data.expression.ValueExpressionParser;
import org.springframework.expression.spel.standard.SpelExpressionParser;
import org.springframework.expression.spel.support.StandardEvaluationContext;

public final class OrderTargetResolver {

    private static final String SOURCE =
            "orders-${app.stage:dev}-#{#tenant}";

    private final Environment environment;
    private final ValueExpression parsedExpression;

    public OrderTargetResolver(Environment environment) {
        this.environment = Objects.requireNonNull(environment);

        ValueExpressionParser parser =
                ValueExpressionParser.create(SpelExpressionParser::new);

        this.parsedExpression = parser.parse(SOURCE);
    }

    public String resolve(String tenant) {
        StandardEvaluationContext spelContext =
                new StandardEvaluationContext();

        spelContext.setVariable(
                "tenant", Objects.requireNonNull(tenant));

        ValueEvaluationContext context =
                ValueEvaluationContext.of(environment, spelContext);

        Object result = parsedExpression.evaluate(context);

        if (!(result instanceof String value)) {
            throw new IllegalStateException(
                    "The target expression must return a String");
        }

        return value;
    }

    public static void main(String[] args) {
        StandardEnvironment environment = new StandardEnvironment();

        environment.getPropertySources().addFirst(
                new MapPropertySource(
                        "demo",
                        Map.of("app.stage", "qa")));

        OrderTargetResolver resolver =
                new OrderTargetResolver(environment);

        System.out.println(resolver.resolve("shop-a"));
        System.out.println(resolver.resolve("shop-b"));

        environment.getPropertySources().replace(
                "demo",
                new MapPropertySource(
                        "demo",
                        Map.of("app.stage", "prod")));

        System.out.println(resolver.resolve("shop-a"));
    }
}
```

Expected output:

```text
orders-qa-shop-a
orders-qa-shop-b
orders-prod-shop-a
```

With a single `resolver` instance in the example:

- The constructor calls parse once.
- Each `resolve` call re-evaluates the same expression object.
- Tenant data is placed into a per-call context.
- The last call reads the property source that was explicitly replaced.

Replacing the property source in `main` only illustrates that parse caching does not freeze configuration values. It does not mean editing a config file on disk automatically updates the Environment of every application.

If you recreate `OrderTargetResolver` on every request, the per-instance parse-once benefit is also lost. The lifecycle of the object holding the expression must match how the application uses it.

The `ValueExpression`, `ValueExpressionParser`, and `ValueEvaluationContext` APIs were introduced in Spring Data Commons 3.3; verify your project dependencies when applying them.

## 6. Built-in caching mechanisms in Commons

### 6.1. CachingValueExpressionDelegate

Spring Data Commons provides `CachingValueExpressionDelegate`, a caching variant of `ValueExpressionDelegate`. It has been available since version 3.4; see [CachingValueExpressionDelegate API](https://docs.spring.io/spring-data/commons/docs/current/api/org/springframework/data/repository/query/CachingValueExpressionDelegate.html).

Example of initializing a caching parser for reuse:

```java
import org.springframework.data.expression.ValueExpression;
import org.springframework.data.expression.ValueExpressionParser;
import org.springframework.data.repository.query.CachingValueExpressionDelegate;
import org.springframework.data.repository.query.ValueExpressionDelegate;

ValueExpressionParser cachedParser =
        new CachingValueExpressionDelegate(
                ValueExpressionDelegate.create());

ValueExpression first =
        cachedParser.parse("orders-#{#tenant}");

ValueExpression next =
        cachedParser.parse("orders-#{#tenant}");
```

This snippet illustrates caching at the parse operation. Evaluation results are still only produced when calling `evaluate` with an appropriate context.

Do not instantiate a new `cachedParser` on every use and expect calls to share the old cache.

The `ValueExpressionDelegate.create()` factory provides default configuration; it does not replace the parser and context provider of a running repository. If you need the application's Environment or extensions, use the actual infrastructure's integration point.

In the 3.5.x source branch, this delegate uses a `ConcurrentLruCache<String, ValueExpression>` with a capacity of 256; see [CachingValueExpressionDelegate 3.5.x](https://github.com/spring-projects/spring-data-commons/blob/3.5.x/src/main/java/org/springframework/data/repository/query/CachingValueExpressionDelegate.java). That is an implementation detail of the cited version, not a capacity rule for every Spring expression cache.

### 6.2. CachingValueExpressionEvaluatorFactory

In the mapping infrastructure, `CachingValueExpressionEvaluatorFactory` is another component. This factory creates evaluators bound to a source/root object and has configurable cache size; see [CachingValueExpressionEvaluatorFactory API](https://docs.spring.io/spring-data/commons/docs/current/api/org/springframework/data/mapping/model/CachingValueExpressionEvaluatorFactory.html).

Do not equate a long-lived factory with reusing the previous read's root object for all subsequent reads. Distinguish shared infrastructure from evaluators/contexts bound to specific data.

Typically, before adding a custom cache, check what mechanism the store already uses. Stacking multiple parse-cache layers for the same set of expressions may simply increase memory and complexity without addressing the real bottleneck.

## 7. Context, dependencies, and concurrency correctness

### 7.1. Sharing an expression does not mean sharing all state

A parsed expression object can be reused, but evaluation still depends on:

- The root object.
- Per-invocation variables.
- Exposed beans, functions, or extensions.
- Environment and property sources.
- State subsequently read by invoked methods.

If two threads mutate the same `tenant` variable in a shared context, a valid parse cache still cannot guarantee accurate results per thread.

The example in section 5 deliberately creates a separate context per call to make the data lifecycle clear. Not every application must recreate the entire context infrastructure; reusing a context is only safe when its state and access pattern are properly controlled.

Methods invoked by expressions must also be safe for concurrent execution. Properties of the expression object do not make mutable dependencies thread-safe to share.

### 7.2. ExpressionDependencies aids context creation, not purity proof

`ValueExpression` has the `getExpressionDependencies()` API. `ValueEvaluationContextProvider` has an overload accepting dependencies to create a context tailored to what the expression accesses; see [ValueExpression API](https://docs.spring.io/spring-data/commons/docs/current/api/org/springframework/data/expression/ValueExpression.html) and [ValueEvaluationContextProvider API](https://docs.spring.io/spring-data/commons/docs/current/api/org/springframework/data/expression/ValueEvaluationContextProvider.html).

Conceptual usage pattern:

```java
ValueEvaluationContext context =
        provider.getEvaluationContext(
                rootObject,
                expression.getExpressionDependencies());

Object value = expression.evaluate(context);
```

The degree of optimization depends on the provider implementation. Passing dependencies does not guarantee all context-creation cost disappears.

Moreover, the discovered dependency list is not proof that the result depends solely on a few names appearing in the expression. A method like `policy.resolveTarget(...)` may read configuration, time, or external data.

Do not use this dependency info as a complete result-cache key without checking the business contract.

## 8. When can results be retained?

Only retain results when there is an explicit policy for their validity scope.

| Data affecting result | Question to resolve before retaining result |
| --- | --- |
| Configuration fixed for app lifetime | Does the application intentionally use a startup config snapshot? |
| Tenant or method parameters | Do the cache key and scope properly distinguish per-call data? |
| Users and permission policies | When policy state changes, is the cached result still valid? |
| Versioned routing configuration | How does invalidation or version switching work? |
| Current time or volatile data | Does the business contract tolerate stale values for any window? |

An arbitrary TTL only bounds data age. It does not by itself prove the result is correct during that window.

### 8.1. Reading configuration once must be an intentional decision

There are values an application wants fixed for the lifetime of a component. In that case, reading and validating them at initialization can be an appropriate design.

However, call it what it is: a configuration snapshot scoped to a chosen lifecycle. It differs from optimizing parse caching while still re-evaluating on every call.

If the system supports configuration refresh, identify which components are recreated or which results must be invalidated when configuration changes.

### 8.2. Avoid caching results keyed only by the expression string

Example of an improperly scoped design:

```text
Key:
"orders-${app.stage}-#{#tenant}"

Cached value after first run:
"orders-qa-shop-a"
```

Tenant `shop-b` uses the same declaration string but needs a different result. The expression string is a suitable key for the parsed structure under a stable parser configuration; it is usually insufficient to identify the evaluation result.

Even a custom parse cache needs a clear scope. If the same string is parsed with different language configurations, do not mix those configurations in a single global string-keyed cache.

## 9. Optimize in the order that helps

### 9.1. Keep the expression source stable

Instead of generating a separate declaration string per tenant value, use one stable expression and pass data via context:

```text
One expression:
orders-#{#tenant}

Multiple contexts:
tenant = shop-a
tenant = shop-b
tenant = shop-c
```

This keeps the number of parse keys small and makes clear which part is data.

If many new strings are generated continuously, a bounded cache may evict older expressions. Cache misses then rise even though caching is enabled.

The expression source should also be controlled by the application. Request data is passed as values, without turning it into new SpEL code.

### 9.2. Move heavy work out of expressions

Short expressions fit selecting a value, accessing a parameter, or building a simple label.

If an expression invokes a long processing chain, queries data repeatedly, or performs I/O, consider computing it in the business layer and supplying the needed result into the context. That lets you manage more clearly:

- Number of data accesses.
- Lifecycle and reuse scope of results.
- Errors, timeouts, and behavior when data changes.
- Observability and performance measurement.

This is a change in how work is organized, not merely increasing cache size.

### 9.3. Avoid expressions for fixed values needing no computation

The literal `orders` does not need to be written as `#{'orders'}` just to produce the same string.

`isLiteral()` helps detect literal expressions via the API. Do not look at a seemingly simple SpEL expression and assume the framework automatically pre-evaluates it once or converts it into a cached result.

### 9.4. Do not optimize by breaking evaluation timing

Changes such as capturing the tenant once at startup, storing request context in a singleton, or computing target names before the real context exists may reduce execution counts while corrupting data.

A valid optimization must preserve the contract for input data, when the value is needed, and the result's usage scope.

## 10. Measuring cost and verifying results

### 10.1. Separate the cold path and warm path

Distinguish:

- First run: may include class initialization, parsing, and infrastructure setup.
- After warm-up: expressions may already sit in the cache.
- When the cache churns across many keys: behavior may differ from both cases above.

Measuring only the first call does not reflect steady-state traffic. Conversely, measuring a single expression in a tight loop can miss costs caused by an overly large real-world expression set.

### 10.2. Count the right kind of work

Useful metrics include:

| Metric | Question to answer |
| --- | --- |
| Actual parser invocations | How many parses did the cache avoid? |
| Evaluation count | How many times did the integration point actually need the value? |
| Context creations or extension accesses | Where is the remaining cost concentrated? |
| Service calls inside SpEL | Is repeated work hidden behind the expression? |
| Cache hit/miss/eviction if observable | Does capacity match the expression set? |
| Memory allocation and processing time | Do CPU gains come with memory cost? |
| Operation duration and database queries | Does optimizing expressions improve the whole path? |

You can use a decorating parser to count actual parses in test harnesses, placing the counter behind the cache layer. Counting calls to the caching wrapper's parse method only counts cache hits as well.

Do not put `System.out.println` inside a loop and treat that timing as expression cost alone. For microbenchmarks, use proper tooling and warm-up; for repositories, measure against real store infrastructure as well.

### 10.3. Verify correctness alongside performance

A useful test suite for the routing example includes:

1. Same expression, two different tenants produce different results.
2. Same tenant, configuration updated via a supported mechanism produces the expected result.
3. Two concurrent executions do not leak variables into each other.
4. Missing required properties still fail according to contract.
5. After cache eviction, results remain accurate despite re-parsing.
6. Method calls inside expressions are not assumed to run only once if the framework needs to re-evaluate.

These checks prove lifecycle and data scope contracts. Faster execution time cannot replace them.

## 11. Practice exercise

Start with `OrderTargetResolver` in section 5:

1. Keep a single resolver instance and call it multiple times with different tenants.
2. Record how many times the constructor parses and how many times `resolve` evaluates.
3. Compare against a variant that recreates the resolver on every call.
4. Explicitly replace the property source, then explain why the expression object does not need re-parsing in the example.
5. Test a small fixed set of expressions and a large set of distinct declaration strings to observe bounded cache behavior.
6. Add a computation method invoked by the expression, count its invocations, and verify that parse caching does not eliminate those calls.
7. Pick a real integration point in the store you are studying, determine evaluation timing from documentation, and verify it through actual observation.

The exercise is complete when you can clearly identify **what is cached**, **what context data is used**, **when evaluation occurs**, and **which cost is actually reduced**, while proving results remain accurate across different calls.