# Expression evaluation API changes across versions

## 1. Why read APIs by version?

In the **Value Expressions** chapter of the `SPRING_DATA_COMMONS` module, upgrading versions can change parser classes, context types, and the extension points passed down from repository factories to query processors. An expression inside an annotation may stay unchanged, while custom application libraries must move to a different evaluation API.

Three kinds of code should be distinguished:

| Code category | Example | Impact of API changes |
| --- | --- | --- |
| Regular repository declarations | CRUD interfaces, derived queries, `@Query` | Primarily requires verifying module behavior and supported syntax |
| Direct parser calls | Utilities that parse and evaluate expressions themselves | Must verify input syntax, result types, and context |
| Repository/mapping infrastructure integration | Query lookup strategies, evaluators, custom factories | Easily affected by deprecations, signature changes, and API removals |

The goal is not to replace every occurrence of the word `SpEL`. The goal is to preserve expression semantics when moving to the new API contract while keeping configuration sources, invocation arguments, and needed extensibility intact.

The milestones in this lesson refer to **Spring Data Commons versions**. New API examples follow the 3.5.x line contract, alongside milestones introduced in 3.3/3.4 and removals in 4.0. This is not a claim about the dependency versions of any particular project.

## 2. Distinguishing Spring Framework APIs from Spring Data APIs

### 2.1. Spring Framework continues to provide SpEL

Spring Framework's foundational types include:

```text
org.springframework.expression.Expression
org.springframework.expression.EvaluationContext
org.springframework.expression.spel.standard.SpelExpressionParser
org.springframework.expression.spel.support.StandardEvaluationContext
```

These types represent the SpEL language, parser, and context for resolving variables, properties, and methods in expressions. The fact that Spring Data moved several APIs to `ValueExpression` names does not mean `SpelExpressionParser` has been replaced across all of Spring Framework.

Direct SpEL example:

```java
import org.springframework.expression.Expression;
import org.springframework.expression.spel.standard.SpelExpressionParser;
import org.springframework.expression.spel.support.StandardEvaluationContext;

StandardEvaluationContext context = new StandardEvaluationContext();
context.setVariable("code", "P-204");

Expression expression = new SpelExpressionParser().parseExpression("#code");
String result = expression.getValue(context, String.class);
```

The `#code` input here is **raw SpEL**. This example does not rely on property placeholders and has no query method context.

### 2.2. Spring Data adds the value expression abstraction

The Commons API group includes:

```text
org.springframework.data.expression.ValueExpression
org.springframework.data.expression.ValueExpressionParser
org.springframework.data.expression.ValueEvaluationContext
org.springframework.data.expression.ValueEvaluationContextProvider
```

The new abstraction accepts template-style expressions, configuration placeholders, and literals. For instance:

```text
#{#code}
${inventory.prefix:product}
${inventory.prefix:product}-#{#code}
```

The transition lies in the input-handling and context contracts, not merely class names. `ValueEvaluationContext` combines an `Environment` source with a supplied SpEL evaluation context. [ValueEvaluationContext, Commons 3.5](https://docs.spring.io/spring-data/commons/reference/3.5/api/java/org/springframework/data/expression/ValueEvaluationContext.html).

## 3. Key version milestones to remember

| Commons milestone | Related change | Significance when reading or migrating code |
| --- | --- | --- |
| Before 3.3 | Many integration paths used APIs named `SpelQueryContext`, `SpelEvaluator`, and mapping SpEL evaluators | Identify legacy integration points accurately; do not apply new examples where artifacts lack those APIs |
| 3.3 | Introduced `ValueExpressionParser`, `ValueExpression`, `ValueEvaluationContext`, and related abstractions | SpEL templates, placeholders, and literals can be represented via the value expression API |
| 3.3 | `SpelQueryContext` deprecated in favor of `ValueExpressionQueryRewriter` | Splitting expressions out of queries and substituting bind variables has a new migration path |
| 3.4 | Introduced `QueryMethodValueEvaluationContextAccessor`; legacy query-method providers deprecated | Separates creating a provider from method parameter metadata from obtaining a context per argument values |
| 3.4 | Added conveniences such as zero-argument `ValueExpressionParser.create()` | An interface's introduction version does not guarantee every overload existed from the start |
| 3.5.x | Legacy APIs are still published, marked deprecated/for removal | Lets you prepare migrations before upgrading to the next major release |
| 4.0 | Removed legacy query-method provider group, `SpelEvaluator`, `SpelQueryContext`, and certain legacy mapping evaluators/providers | Direct integration code must move to replacement APIs; warnings cannot simply be suppressed |

The 3.3/3.4 milestones appear in the Javadocs for [ValueExpressionParser](https://docs.spring.io/spring-data/commons/reference/3.5/api/java/org/springframework/data/expression/ValueExpressionParser.html), [SpelQueryContext](https://docs.spring.io/spring-data/commons/docs/3.5.x/api/org/springframework/data/repository/query/SpelQueryContext.html), and [QueryMethodEvaluationContextProvider](https://docs.spring.io/spring-data/commons/docs/3.5.x/api/org/springframework/data/repository/query/QueryMethodEvaluationContextProvider.html). Removal of the legacy API group is documented in [Spring Data 2025.1 Release Notes, SpEL to Value Expression Migration section](https://github.com/spring-projects/spring-data-commons/wiki/Spring-Data-2025.1-Release-Notes#-breaking-change-removal-of-deprecated-api).

Do not read `@Deprecated(since = "3.4")` as "the API was removed in 3.4." It states the deprecation milestone. `forRemoval` indicates removal intent, while the actual removal milestone must be checked against the target version.

Similarly, an interface Javadoc stating `Since: 3.3` does not prove convenience methods added later are available on 3.3. This is a common cause of examples that look right yet fail to compile on the version under study.

## 4. Migration table by responsibility

| Legacy usage in old code | Migration direction | What must be preserved |
| --- | --- | --- |
| `QueryMethodEvaluationContextProvider` | `QueryMethodValueEvaluationContextAccessor` creating `ValueEvaluationContextProvider` | Parameter metadata, argument values, environment, and extensions |
| `ExtensionAwareQueryMethodEvaluationContextProvider` | Accessor with appropriate bean factory or provider source | The extensions the application actually needs |
| Legacy reactive query-method providers | Reactive-aware accessor/provider infrastructure | Context retrieval inside reactive flows |
| `SpelQueryContext` and `SpelEvaluator` | `ValueExpressionQueryRewriter` and corresponding evaluator | Rewritten query and mapping between expressions and bound values |
| Hooks accepting legacy query-method providers | New signatures taking `EvaluationContextProvider` or `ValueExpressionDelegate`, depending on the hook | Distinguishing factory configuration from query lookup strategy creation |
| `SpELExpressionParameterValueProvider` | `ValueExpressionParameterValueProvider` | Parameter mapping, evaluation behavior, and type conversion |

This is a responsibility table, not a one-shot project-wide find-and-replace rule for class names. One legacy API may split into multiple new steps; types sharing the word "provider" may sit at different layers.

For example, the new factory setter takes `org.springframework.data.spel.EvaluationContextProvider`, whereas the value expression evaluation API uses `org.springframework.data.expression.ValueEvaluationContextProvider`. The two interfaces are not two spellings of the same type.

## 5. Migrating the parser: preserve input syntax

### 5.1. Raw SpEL and templates do not share the same input format

With the direct SpEL parser:

```java
Expression oldExpression = spelParser.parseExpression("#code");
```

With the value-expression parser:

```java
ValueExpression newExpression = valueParser.parse("#{#code}");
```

If you pass the raw string `#code` into the new parser, a string lacking template delimiters may be treated as a literal. The program can then return `#code` instead of the variable's value without raising a syntax error. Verification must therefore assert actual output values, not merely "does not throw an exception."

For legacy code that already used a template parser context, the input may already contain `#{...}`. Inspect the actual parse path before adding delimiters; do not wrap every string mechanically.

### 5.2. Instantiating the parser by API milestone

Parser setup usable with the API since 3.3:

```java
import org.springframework.data.expression.ValueExpressionParser;
import org.springframework.expression.spel.standard.SpelExpressionParser;

ValueExpressionParser parser =
        ValueExpressionParser.create(SpelExpressionParser::new);
```

Since 3.4, a convenience overload is available:

```java
ValueExpressionParser parser = ValueExpressionParser.create();
```

Both create a parser, but they do not share the same introduction milestone. When a library must maintain a 3.3 baseline, do not copy the zero-argument overload from examples targeting a newer line.

### 5.3. Complete example: combining configuration with per-evaluation variables

The following class illustrates the API on the 3.5.x line and uses the parser factory available since 3.3:

```java
import java.util.Objects;
import org.springframework.core.env.Environment;
import org.springframework.data.expression.ValueEvaluationContext;
import org.springframework.data.expression.ValueExpression;
import org.springframework.data.expression.ValueExpressionParser;
import org.springframework.expression.spel.standard.SpelExpressionParser;
import org.springframework.expression.spel.support.StandardEvaluationContext;

public final class CodeLabelEvaluator {

    private final Environment environment;
    private final ValueExpression expression;

    public CodeLabelEvaluator(Environment environment) {
        this.environment = Objects.requireNonNull(environment);
        ValueExpressionParser parser =
                ValueExpressionParser.create(SpelExpressionParser::new);
        this.expression = parser.parse(
                "${inventory.prefix:product}-#{#code}");
    }

    public String evaluate(String code) {
        Objects.requireNonNull(code, "Code is required");
        StandardEvaluationContext spelContext = new StandardEvaluationContext();
        spelContext.setVariable("code", code);

        Object value = expression.evaluate(
                ValueEvaluationContext.of(environment, spelContext));

        if (!(value instanceof String label)) {
            throw new IllegalStateException("Label must be a String");
        }
        return label;
    }
}
```

Setting up sample data:

```java
import java.util.Map;
import org.springframework.core.env.MapPropertySource;
import org.springframework.core.env.StandardEnvironment;

StandardEnvironment environment = new StandardEnvironment();
environment.getPropertySources().addFirst(
        new MapPropertySource("lesson", Map.of("inventory.prefix", "sku")));

CodeLabelEvaluator evaluator = new CodeLabelEvaluator(environment);
String first = evaluator.evaluate("P-204");
String second = evaluator.evaluate("P-205");
```

Expected output:

```text
first  = sku-P-204
second = sku-P-205
```

The expression is parsed once when constructing the evaluator. The `code` variable is placed into a separate context for each evaluation. Environment is passed explicitly, so configuration lookup does not depend on an implicit configuration source invented by the utility.

The example registers no bean resolver or security extension. If an application also uses `@beanName`, tenant, or principal, the corresponding context setup is required; the new parser does not supply those objects merely because the syntax is valid.

## 6. Migrating query method contexts

### 6.1. Legacy model

In older integration code, you might encounter this pattern:

```java
// Illustrates the old API; do not use this snippet as target code for Commons 4.0.
EvaluationContext context = oldProvider.getEvaluationContext(
        queryMethod.getParameters(), argumentValues);
```

The provider received both parameter metadata and invocation values to build the context. If the old utility called the SpEL parser directly, the resulting context was passed to `Expression.getValue(...)`.

Importantly, the context does not hold just a single arbitrary object. It can also contain variables named from query method metadata and data supplied by extensions.

### 6.2. New model splits into two steps

```text
Metadata of a query method
  -> accessor creates a provider matching Parameters
     -> provider receives invocation arguments
        -> ValueEvaluationContext
           -> ValueExpression.evaluate(context)
```

`QueryMethodValueEvaluationContextAccessor` is a factory that creates a provider for `Parameters`. Constructors allow using an environment, application context, bean factory, or evaluation-context provider as needed. [QueryMethodValueEvaluationContextAccessor, Commons 3.5](https://docs.spring.io/spring-data/commons/docs/3.5.x/api/org/springframework/data/repository/query/QueryMethodValueEvaluationContextAccessor.html).

Example adapter for a specific query method:

```java
import org.springframework.beans.factory.ListableBeanFactory;
import org.springframework.core.env.Environment;
import org.springframework.data.expression.ValueEvaluationContext;
import org.springframework.data.expression.ValueEvaluationContextProvider;
import org.springframework.data.expression.ValueExpression;
import org.springframework.data.expression.ValueExpressionParser;
import org.springframework.data.repository.query.QueryMethod;
import org.springframework.data.repository.query.QueryMethodValueEvaluationContextAccessor;
import org.springframework.expression.spel.standard.SpelExpressionParser;

public final class FirstArgumentEvaluator {

    private final ValueEvaluationContextProvider contextProvider;
    private final ValueExpression expression;

    public FirstArgumentEvaluator(
            QueryMethod queryMethod,
            Environment environment,
            ListableBeanFactory beanFactory) {

        QueryMethodValueEvaluationContextAccessor accessor =
                new QueryMethodValueEvaluationContextAccessor(
                        environment, beanFactory);

        this.contextProvider = accessor.create(queryMethod.getParameters());
        this.expression = ValueExpressionParser
                .create(SpelExpressionParser::new)
                .parse("#{[0]}");
    }

    public Object evaluate(Object[] argumentValues) {
        ValueEvaluationContext context =
                contextProvider.getEvaluationContext(argumentValues);
        return expression.evaluate(context);
    }
}
```

`QueryMethod` in the example is provided by the module's infrastructure. The adapter requires the method to have a first argument and the value array to match that method's metadata. It only illustrates argument evaluation, without binding into a query or calling a database.

The created provider is tied to the chosen parameter metadata. Do not reuse the same adapter instance across different methods merely because the `#{[0]}` expression looks identical. If two methods have special parameters or different named variables, the generated contexts may not be equivalent.

### 6.3. Avoid losing environment and extensions when using defaults

`QueryMethodValueEvaluationContextAccessor.create()` creates an accessor with `StandardEnvironment` and a provider without extensions. It is convenient for default cases, but it is not equivalent to obtaining the full environment and bean factory of the running application.

If legacy code read configuration from the application context or used security extensions, replacing it with a default accessor can silently lose behavior while still compiling. In that situation, passing the environment and corresponding extension source explicitly is clearer than relying on defaults.

The new `ValueEvaluationContextProvider` returns `ValueEvaluationContext`, not Spring Framework's `EvaluationContext`. Do not force a cast to silence the compiler; pass the wrapper to value expressions or access the specific SpEL component only when genuinely required. [ValueEvaluationContextProvider](https://docs.spring.io/spring-data/commons/docs/3.5.x/api/org/springframework/data/expression/ValueEvaluationContextProvider.html).

## 7. Migrating query expression processors

### 7.1. Responsibilities still include rewriting and evaluation

Code previously using `SpelQueryContext` typically performed two jobs:

1. Find expressions in the query and replace them with bind variables.
2. Evaluate expressions with arguments/context to obtain values for those variables.

With `ValueExpressionQueryRewriter`, these two tasks still need to connect to the module's binding layer. The new name reflects value expression processing, not an SQL executor or a mechanism that translates entire queries across stores.

Infrastructure example per the 3.5.x API:

```java
import java.util.Map;
import org.springframework.data.expression.ValueExpressionParser;
import org.springframework.data.repository.query.ValueExpressionQueryRewriter;

// parser, accessor, queryMethod, and argumentValues are prepared by the integration layer.
ValueExpressionQueryRewriter.EvaluatingValueExpressionQueryRewriter rewriter =
        ValueExpressionQueryRewriter.of(
                parser,
                (index, source) -> "expr_" + index,
                String::concat)
        .withEvaluationContextAccessor(accessor);

ValueExpressionQueryRewriter.QueryExpressionEvaluator evaluator =
        rewriter.parse(
                "select x from Example x where x.code = :#{[0]}",
                queryMethod.getParameters());

Map<String, Object> expressionBindings = evaluator.evaluate(argumentValues);
```

This snippet illustrates preparing the evaluator; the query and `expr_...` names only serve the integration example. The module must pass both the rewritten query and the corresponding values into the actual binder. Do not send a raw query still containing expression markers to a driver and expect the driver to understand SpEL.

The rewriter Javadoc describes `ParsedQuery`, the evaluator, and functions generating bind variable names/replacements. [ValueExpressionQueryRewriter](https://docs.spring.io/spring-data/commons/docs/3.5.x/api/org/springframework/data/repository/query/ValueExpressionQueryRewriter.html).

### 7.2. Role of ValueExpressionDelegate

In newer extension points, you may encounter `ValueExpressionDelegate` instead of passing a parser and query-method provider separately. The delegate provides both the parser and a context-provider factory; `createValueContextProvider(parameters)` creates a provider for a specific set of parameter metadata. [ValueExpressionDelegate](https://docs.spring.io/spring-data/commons/docs/3.5.x/api/org/springframework/data/repository/query/ValueExpressionDelegate.html).

When the framework passes a delegate into a hook, treat it as that integration point's configuration source. Constructing a different default parser or accessor yourself can drop the parser, environment, or context choices prepared by the framework.

Do not confuse this Commons class with a module-specific query rewriter whose sole job is editing query text. Sharing the word "rewrite" is not enough to conclude the two APIs share the same contract.

## 8. Factory hooks: same method name, different signature

In the 3.4 transition line, API pairs appear such as:

| Extension point | Old signature | New signature direction |
| --- | --- | --- |
| Factory setter | `setEvaluationContextProvider(QueryMethodEvaluationContextProvider)` | `setEvaluationContextProvider(EvaluationContextProvider)` |
| Factory bean creating default provider | `createDefaultQueryMethodEvaluationContextProvider(...)` | `createDefaultEvaluationContextProvider(...)` |
| Factory creating query lookup strategy | `getQueryLookupStrategy(Key, QueryMethodEvaluationContextProvider)` | `getQueryLookupStrategy(Key, ValueExpressionDelegate)` |

These changes are listed in [Commons 3.4 Deprecated API](https://docs.spring.io/spring-data/commons/docs/3.4.x/api/deprecated-list.html). The factory's new setter takes `org.springframework.data.spel.EvaluationContextProvider`; this type creates the underlying SpEL context and differs from the value-context provider at the evaluation layer. [EvaluationContextProvider](https://docs.spring.io/spring-data/commons/docs/3.5.x/api/org/springframework/data/spel/EvaluationContextProvider.html).

When updating subclasses, keep `@Override` so the compiler catches when the framework changes an extension point. A method that happens to keep an old name yet no longer overrides the intended hook can become dead code never invoked by the infrastructure.

Do not pass `null` merely to get past an overload that no longer fits. Determine which layer's provider the hook expects, what the target version's default is, and whether previous customizations are still preserved.

## 9. Reactive evaluation must not be forced synchronous

The new reactive API has `ReactiveValueEvaluationContextProvider` with `getEvaluationContextLater(...)` returning `Mono<ValueEvaluationContext>`. This interface has been available since 3.4. [ReactiveValueEvaluationContextProvider](https://docs.spring.io/spring-data/commons/docs/3.5.x/api/org/springframework/data/expression/ReactiveValueEvaluationContextProvider.html).

An illustrative helper keeping context retrieval inside the reactive flow:

```java
import org.springframework.data.expression.ReactiveValueEvaluationContextProvider;
import org.springframework.data.expression.ValueExpression;
import reactor.core.publisher.Mono;

public static Mono<String> evaluateText(
        ReactiveValueEvaluationContextProvider provider,
        ValueExpression expression,
        Object[] argumentValues) {

    return Mono.defer(() -> provider.getEvaluationContextLater(argumentValues))
            .flatMap(context -> Mono.justOrEmpty(expression.evaluate(context)))
            .map(value -> {
                if (!(value instanceof String text)) {
                    throw new IllegalStateException("Expression must return text");
                }
                return text;
            });
}
```

The helper intentionally represents a null result as `Mono.empty()`. That is this example's contract, not a rule that null inside a query makes a query disappear or get skipped.

Do not call `.block()` to turn the reactive API into an old-style context just for an easy swap. Nor should you build a user-specific context once during singleton initialization and reuse it across every subscription. Whether an accessor supports reactive flow still depends on the configured underlying provider; renaming classes does not automatically create integration with the application's reactive context source.

## 10. New APIs do not uniformly expand every store's capabilities

Parser/context changes in Commons do not make every mapping annotation, query language, or store module accept the same syntax.

| Upgrade assumption | What must be verified |
| --- | --- |
| Having `ValueExpressionParser` means every `@Query` accepts `${...}` | Does the exact module and version parser integrate that form? |
| Keeping old SpEL queries unchanged is enough | Are context variables, environment sources, and bound values still equivalent? |
| Having the new API allows using any bean in context | How are bean resolvers/extensions actually configured? |
| Read query works so count query is also right | Are predicates and contexts consistent for the count query? |
| Swapping evaluators means projections, sort, and paging adapt automatically | What do the store's query and result mapping support? |
| Reading username via expression gives auditing | Are auditing and actual save/update paths integrated separately? |

Bind syntax must still follow the module: an expression starting with `:#{...}` in SQL must not be turned into `?#{...}` from a JSON query. Upgrading the evaluation API is not a reason to change every marker in annotations.

Artifact version numbers across modules are not necessarily identical either. Select compatible dependency sets via your application's dependency management platform; do not force every Spring Data artifact to the same version number merely to match Commons.

## 11. A verifiable migration process

### 11.1. Document the current contract

Before replacing APIs in a real project, identify:

- Versions of Commons, Spring Framework, and store modules resolved at build/runtime.
- Whether code only declares annotations or directly calls parsers, providers, and factory hooks.
- Whether input strings are raw SpEL, templates, placeholders, or queries with bind markers.
- Which environment, arguments, root objects, named variables, or extensions the context comes from.
- Result types and policies for null, missing config, and missing variables.

This is the discovery work needed when migrating an application, not a reason to alter dependencies arbitrarily in an API lesson.

### 11.2. Migrate by responsibility

A sensible execution order:

1. Choose the target baseline and check version-matched Javadocs.
2. Migrate the parser along with the corresponding expression string format.
3. Migrate contexts/providers, preserving environment and needed extensions.
4. Migrate the query rewriter and how results feed into bind parameters.
5. Migrate factory hooks or constructors of customized store modules.
6. Verify business outcomes before removing old adapters.

If a library must support multiple Spring Data lines, separate adapters by baseline or ship appropriate releases. Do not assume a single bytecode file directly referencing removed APIs will still run on both major versions merely by wrapping a call in an `if` branch.

### 11.3. Distinguishing compile, linkage, and behavioral issues

| Symptom | Issue category to check |
| --- | --- |
| `cannot find symbol` | API absent from compile dependency or wrong import |
| `NoSuchMethodError` | Runtime dependency differs from signature used at compile time |
| `ClassNotFoundException` or `NoClassDefFoundError` | Still referencing a type missing from runtime classpath |
| Override no longer valid | Hook changed signature or parameter types |
| Returns literal `#code` | Raw SpEL string treated as a literal under the new API |
| Placeholder ignores application config | Environment replaced by a default source or not passed properly |
| Custom helper or principal not found | Context lost extensions or was initialized at the wrong layer |
| Value from prior call reappears | Context or evaluation result mistakenly stored in shared state |

Deleting deprecation warnings is not how to fix these errors. At the same time, a clean compile does not prove bound values, result types, or per-user data remain accurate.

## 12. Practice scenarios to verify

With the `CodeLabelEvaluator` example, you can establish these expectations:

| Scenario | Expected result or contract |
| --- | --- |
| Prefix `sku`, code `P-204` | `sku-P-204` |
| Same evaluator, next code `P-205` | `sku-P-205`, no stale code retained |
| No prefix in any property source | Uses fallback `product` in the expression |
| Code contains `#{...}` characters | Kept as variable data, not evaluated a second time |
| Variable required by expression is missing | Handled per published error/null policy |
| Expression yields a non-String type | Rejected per the example class contract |

For repository integration, add scenarios with named variables from method metadata, changing arguments, properly scoped extensions, and data bound into the final query. If the application uses paging or reactive execution, verify those paths separately according to store capabilities.

Expressions should come from trusted sources such as application code or application-managed configuration. When moving to a new context, do not broaden access permissions just to let an expression from an unknown source run. Keep user data in the role of argument values and scope contexts to actual needs.

When studying or upgrading, read type names, method signatures, `Since` tags, and deprecation notes together for the exact version. A complete migration preserves expression strings, context sources, result types, and store binding behavior; renaming APIs is only part of that work.