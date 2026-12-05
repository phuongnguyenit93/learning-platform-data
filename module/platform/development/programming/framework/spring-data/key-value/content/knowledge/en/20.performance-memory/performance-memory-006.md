# SpEL Cost and Conditions for Using Expression Compilation

Spring Expression Language (SpEL) allows expressing conditions and property access using expression strings. This style is flexible, but carries costs for parsing, creating evaluation contexts, accessing properties/methods, and evaluating expressions. On hot paths, you can reduce overhead by parsing expressions once, reusing `Expression` instances, scoping the context, and considering SpEL compilation when an expression is evaluated frequently, has stable types, and falls within the syntax subset supported by the compiler.

In the `SPRING_DATA_KEY_VALUE` module, SpEL may appear in application components or Spring Data integrations that use an expression parser, such as custom logic for key generation, namespace selection, or predicate application. Do not assume every `KeyValueTemplate` CRUD operation or every `KeyValueAdapter` parses and compiles SpEL. Only optimize execution paths that actually evaluate expressions.

## 1. Where Does SpEL Cost Come From?

A SpEL evaluation typically consists of multiple stages, each with its own cost:

| Stage | Work Performed | Performance Impact |
|---|---|---|
| Parse | Read string, tokenize, and build expression tree (AST) | Initialization cost; should not be repeated for the same expression |
| Context setup | Set up root object, variables, property accessors, method resolvers, and type converters | Per-context cost if recreated continuously |
| Evaluate | Traverse AST, read properties, invoke methods, execute operators, and convert types | Recurring cost on every evaluation |
| Compile | Generate bytecode for eligible expressions | Initialization and class-generation cost; can reduce subsequent evaluation cost |
| JIT/runtime | JVM optimizes frequently executed bytecode | Effectiveness depends on warm-up, types, and runtime behavior |

For example, the following code parses the expression on every call:

```java
import org.springframework.expression.Expression;
import org.springframework.expression.ExpressionParser;
import org.springframework.expression.spel.standard.SpelExpressionParser;

public String createKey(CustomerKeyInput input) {
    ExpressionParser parser = new SpelExpressionParser();
    Expression expression = parser.parseExpression("tenant + ':' + customerId");
    return expression.getValue(input, String.class);
}
```

If `createKey` is called thousands of times, the application repeats parsing unnecessarily. You should usually parse once and reuse `Expression`:

```java
import org.springframework.expression.Expression;
import org.springframework.expression.ExpressionParser;
import org.springframework.expression.spel.standard.SpelExpressionParser;

public class CustomerKeyFactory {

    private final Expression expression;

    public CustomerKeyFactory() {
        ExpressionParser parser = new SpelExpressionParser();
        this.expression = parser.parseExpression("tenant + ':' + customerId");
    }

    public String createKey(CustomerKeyInput input) {
        return expression.getValue(input, String.class);
    }
}
```

This example removes parsing from the repeated call path. It has not enabled the compiler yet; reusing parsed expressions is usually the first optimization step and should be measured before adding compilation.

## 2. Parsing Once vs. Compiling Expressions

Parsing and compiling are two distinct steps:

- **Parse once:** the string is converted into an `Expression`/AST object once. Subsequent calls reuse the expression tree but may still evaluate in interpreted mode.
- **Compile:** the SpEL compiler uses type information observed during evaluation to generate bytecode for supported expressions. Subsequent evaluations can execute the compiled code instead of walking the full interpreted machinery.

Therefore, do not enable the compiler just to avoid repeated parsing. If an application parses once and evaluates infrequently, interpreted mode may already suffice. The compiler is better suited when the same expression is evaluated very frequently and evaluation cost is genuinely significant.

## 3. Three Modes of the SpEL Compiler

SpEL provides the `SpelCompilerMode` enum with three main modes:

| Mode | General Behavior | When to Consider |
|---|---|---|
| `OFF` | Does not compile expressions; evaluates in interpreted mode | Infrequently called expressions, unstable types, or when predictable interpreted behavior is needed |
| `IMMEDIATE` | Attempts early compilation once sufficient type info is gathered from evaluation | Stable expression types where the application wants errors surfaced if the compiled path fails |
| `MIXED` | Initially evaluates interpreted, then attempts compilation upon meeting internal criteria; may fall back to interpreted if compiled execution fails | Hot paths needing optimization while keeping a fallback mechanism |

`OFF` is the default if no compiler mode is configured. With `MIXED`, the compilation threshold and retry details are implementation behavior; do not write application logic that depends on a fixed evaluation count.

### Key Difference Between `IMMEDIATE` and `MIXED`

In `MIXED`, if a compiled expression fails to execute in a runtime situation, SpEL can fall back to interpreted mode. In `IMMEDIATE`, an error executing the compiled expression is propagated to the caller instead of automatically retrying in interpreted mode the same way. This distinction matters for expressions with side effects: re-running an expression after compiled execution has already begun could repeat part of the side effect.

Therefore, expressions intended for the compiler should be pure computations—no data writes, no counter increments, no message sending, and no calls to methods with side effects. SpEL is best suited for reading data and computing values.

## 4. Configuring the Compiler with `SpelParserConfiguration`

You can configure the compiler mode when constructing `SpelExpressionParser`:

```java
import org.springframework.expression.Expression;
import org.springframework.expression.ExpressionParser;
import org.springframework.expression.spel.SpelCompilerMode;
import org.springframework.expression.spel.SpelParserConfiguration;
import org.springframework.expression.spel.standard.SpelExpressionParser;

public class CustomerKeyFactory {

    private final Expression expression;

    public CustomerKeyFactory() {
        SpelParserConfiguration configuration =
                new SpelParserConfiguration(
                        SpelCompilerMode.MIXED,
                        CustomerKeyInput.class.getClassLoader()
                );

        ExpressionParser parser = new SpelExpressionParser(configuration);
        this.expression = parser.parseExpression("tenant + ':' + customerId");
    }

    public String createKey(CustomerKeyInput input) {
        return expression.getValue(input, String.class);
    }
}
```

`CustomerKeyInput` is an application-defined input class with `getTenant()` and `getCustomerId()` getters. The `ClassLoader` is passed so the compiler can generate and load the corresponding bytecode class. In applications with custom classloaders, plugins, or container environments, ensure that classloader can see the types referenced by the expression.

To test the interpreted baseline, change `SpelCompilerMode.MIXED` to `SpelCompilerMode.OFF`. Only switch to `IMMEDIATE` or `MIXED` after measuring and verifying that the expression falls within the compiler-supported subset.

## 5. Conditions for Effective Expression Compilation

The SpEL compiler is not a compiler for the entire SpEL language. It supports a specific subset of expressions and relies on type information collected during interpreted evaluation.

Favorable conditions include:

- The root object has a consistent type across evaluations.
- Accessed properties have consistent, determinable types.
- Invoked methods have stable signatures without varying argument/return types across calls.
- Property accessors and method resolution are compatible with how the compiler emits bytecode.
- The expression uses operators/constructs within the compiler-supported subset.
- Referenced classes are visible to the compiler's classloader.
- The expression does not rely on runtime changes that invalidate compiled type assumptions.

Simple expressions such as property access, arithmetic/logical operations, or string concatenation are generally easier candidates than expressions relying on custom resolvers, dynamic structures, or complex operations. However, do not treat syntax examples as a guaranteed support list across all Spring Framework versions.

The compiler may decline an unsupported expression or fail to generate compatible bytecode. In that case, the application must accept interpreted execution or rewrite how the expression is structured. Check the documentation for the exact Spring Framework version in your project.

## 6. Changing Types Can Break Compiled Expressions

The compiler uses type information observed during evaluation. If the root object has one type or a property returns one type on initial evaluations, and later that type changes, the compiled code may no longer apply.

For example, an expression accessing `customer.address.city` might be evaluated when `address` is always an `Address`. If a subsequent evaluation passes an incompatible object type or `address` is null in an unhandled position, compiled execution can fail.

Factors to check:

1. Is the same `Expression` reused across multiple distinct root object types?
2. Can a property change runtime type or return proxy classes?
3. Can nested properties be null?
4. Could overloaded methods resolve differently based on argument types?
5. Do custom property accessors behave differently from the default reflection accessor?
6. Does the expression use variables or functions whose value types vary?

If input types are unstable, split expressions by root type, normalize data prior to evaluation, or keep `OFF`. Do not share a single compiled expression across differing data shapes without testing.

## 7. Using `EvaluationContext` Properly

`EvaluationContext` supplies the root object, variables, functions, property accessors, method resolvers, and type converters during evaluation. Constructing a heavy context on every call also incurs overhead.

Example with a variable:

```java
import java.math.BigDecimal;

import org.springframework.expression.Expression;
import org.springframework.expression.ExpressionParser;
import org.springframework.expression.spel.standard.SpelExpressionParser;
import org.springframework.expression.spel.support.StandardEvaluationContext;

public class CustomerPolicyEvaluator {

    private final Expression expression;

    public CustomerPolicyEvaluator() {
        ExpressionParser parser = new SpelExpressionParser();
        this.expression = parser.parseExpression("balance >= #minimum");
    }

    public boolean canProceed(CustomerBalance customer, BigDecimal minimum) {
        StandardEvaluationContext context =
                new StandardEvaluationContext(customer);
        context.setVariable("minimum", minimum);

        Boolean result = expression.getValue(context, Boolean.class);
        return Boolean.TRUE.equals(result);
    }
}
```

`CustomerBalance` is an application type with a `balance` property. The example creates a per-call context so the mutable `minimum` variable is not shared across threads.

If a context has static configuration, you can optimize by reusing immutable configuration components or using a context factory. However, do not share a mutable `StandardEvaluationContext` across threads when each call sets different variables. Context reuse must follow clear thread-safety rules.

## 8. `StandardEvaluationContext` and `SimpleEvaluationContext`

These two context types serve different capability levels:

| Context | Characteristics | When Appropriate |
|---|---|---|
| `StandardEvaluationContext` | Provides full SpEL capabilities, including type access, method invocation, and extensible resolvers | Internal, tightly controlled expressions needing full features |
| `SimpleEvaluationContext` | Restricts features for safer data binding and property access | Expressions that only need to read or update properties within a limited capability set |

Do not pick `StandardEvaluationContext` simply because it has more features. If an expression only reads a few properties, a restricted context narrows the execution surface. Configure only the necessary property accessors and read/write permissions.

Compiling an expression does not make a context safer. If expressions are built from untrusted input, enabling the compiler does not prevent users from invoking methods or accessing unintended types. Restrict syntax, resolvers, accessors, and types from the outset.

## 9. Caching Expressions and Bounding Cache Size

Parsing once is the foundational optimization. If an application manages many configurable expressions, `Expression` objects can be cached by expression string or configuration key.

A cache should have these properties:

- Stable keys, such as normalized expression strings or configuration IDs.
- Bounded size to prevent users from generating unlimited expressions and growing heap.
- Expiration or invalidation policies when configuration changes.
- Separation of expressions with differing root types or context semantics if needed.
- Metrics for hit/miss rates, cached expression count, and parse errors.

Do not cache a request-stateful `EvaluationContext` alongside `Expression`. Typically you cache the parsed expression while supplying the root object and variables per evaluation. If an expression depends on a specific root type, maintain separate caches per type or choose an appropriate compiler mode.

## 10. When Is the Compiler Worth Using?

Compilation has initialization overhead. Benefits only materialize when savings across subsequent evaluations outweigh the cost of compilation and class generation.

| Scenario | Recommendation |
|---|---|
| Expression runs only once at startup | Keep interpreted; compiler overhead is usually not worth it |
| Expression is re-parsed on every request | Parse once / cache first; no need to enable compiler immediately |
| Simple expression, called very frequently, stable root type | Benchmark `MIXED` or `IMMEDIATE` |
| Expression whose root object changes type continuously | Prefer `OFF` or split expressions by type |
| Expression using complex custom resolvers/accessors | Check compiler support; usually benchmark thoroughly or keep interpreted |
| Expression containing side effects | Avoid compilation/fallback that could alter side-effect counts |
| User-supplied expression | Never treat compilation as a security control; restrict capabilities and validate input |
| Expression rarely called or outside the hot path | Keep configuration simple; leave compiler disabled |

## 11. Applying This in Spring Data KeyValue Applications

In a KeyValue application, before optimizing SpEL, pinpoint exactly where expressions are evaluated:

- If a custom keyspace resolver uses SpEL to build namespaces, measure how often the resolver is invoked and whether results can be cached per entity/tenant type.
- If a custom repository uses SpEL for policies or conditions, check whether the expression is evaluated per query or only at configuration initialization.
- If a custom adapter uses SpEL for key generation, check whether the expression runs on every `get`/`put`/`delete` operation.
- If another Spring Data module uses SpEL in annotations or queries, verify whether that module exposes parser/compiler configuration for those expressions.

Not every annotation holding a string or placeholder uses SpEL. Nor does every internal Spring Data expression use a parser configured by your application. Before enabling the compiler, identify the exact `ExpressionParser` and effective configuration point.

Example custom component using a parse-once expression for key generation:

```java
import org.springframework.expression.Expression;
import org.springframework.expression.ExpressionParser;
import org.springframework.expression.spel.SpelCompilerMode;
import org.springframework.expression.spel.SpelParserConfiguration;
import org.springframework.expression.spel.standard.SpelExpressionParser;

public class TenantKeyResolver {

    private final Expression keyExpression;

    public TenantKeyResolver() {
        SpelParserConfiguration configuration =
                new SpelParserConfiguration(
                        SpelCompilerMode.MIXED,
                        TenantKeyInput.class.getClassLoader()
                );

        ExpressionParser parser = new SpelExpressionParser(configuration);
        this.keyExpression = parser.parseExpression("tenantId + ':' + entityId");
    }

    public String resolve(TenantKeyInput input) {
        return keyExpression.getValue(input, String.class);
    }
}
```

`TenantKeyInput` needs getters for `tenantId` and `entityId`. This is custom code; Spring Data KeyValue does not automatically create or apply this resolver. The application must register the component and invoke it in its adapter/resolver.

## 12. Measuring Performance Properly

Do not decide to enable the compiler based on intuition or a single stopwatch run. Benchmarks must compare the exact same expression, inputs, context, and JVM conditions.

A meaningful measurement should isolate:

1. Cost of parsing an expression.
2. Cost of interpreted evaluation after parsing.
3. Cost of evaluation with `MIXED` compiler mode after warm-up.
4. Cost of evaluation with `IMMEDIATE` compiler mode if applicable.
5. Cost of creating `EvaluationContext` and setting variables.
6. Cost of looking up an expression in cache if the app manages many expressions.

When benchmarking:

- Use JMH or a harness with warm-up and multiple iterations.
- Keep inputs equivalent across modes.
- Avoid single-shot benchmarks immediately after JVM startup.
- Separate compilation/warm-up from steady-state throughput.
- Measure allocations and GC, not just average duration.
- Test normal values, nulls, and varying input types if business cases include them.
- Measure the full request/repository path to see what percentage of real latency SpEL accounts for.

If SpEL accounts for only a tiny fraction compared to backend access, optimizing expression evaluation may not noticeably affect overall request latency.

## 13. Errors and Warning Signs to Monitor

| Symptom | Possible Cause | Action |
|---|---|---|
| Repeated parsing and rising CPU | Creating parser/`Expression` on every call | Parse once or use a bounded expression cache |
| Compiler fails to generate bytecode | Expression uses unsupported syntax or accessors | Keep interpreted or rewrite into a simpler expression |
| Compiled expression throws runtime error | Root/property type changed from what was observed at compile time | Normalize types, split expressions by type, or change mode |
| `MIXED` falls back to interpreted | Compiled execution failed | Check logs/type conditions and expression; never assume compiled mode stays active |
| Increasing memory/class count | Many dynamic expressions compiled or unbounded cache | Bound expression count, use stable config keys, and monitor classloaders |
| Slow listener or resolver | Expensive context/accessor or method resolver | Profile step by step and simplify expression logic |
| Different behavior across environments | Different ClassLoader, proxy types, or conversion config | Inspect class visibility and evaluation context setup |

## 14. Security and Reliability

SpEL can grant property access, method invocation, type references, or powerful expression execution depending on `EvaluationContext`. If expressions originate from user-controlled configuration or external input, treat them as executable code.

Guidelines:

- Never pass arbitrary user-submitted expressions to a full-privilege `StandardEvaluationContext`.
- Prefer expressions defined and reviewed within the application.
- Use `SimpleEvaluationContext` or restricted accessors/resolvers whenever appropriate.
- Whitelist allowed properties and methods.
- Limit expression length and the number of expressions that can be parsed/cached.
- Never use secrets or objects with sensitive resource access as the root object.
- Disallow side effects in expressions used for key resolution or policy evaluation.

The compiler only changes execution strategy; it is not a sandbox and does not replace access controls.

## 15. Takeaways

- SpEL carries costs for parsing, context creation, evaluation, and potentially compilation/class generation.
- Parsing once and reusing `Expression` is usually the first optimization; compilation is a separate step to cut repeated evaluation overhead.
- `OFF` is the default; `IMMEDIATE` compiles early, while `MIXED` starts interpreted, attempts compilation, and can fall back if compiled execution fails.
- The compiler supports only a subset of expressions; it needs stable type information and a classloader that can see referenced types.
- Root objects, properties, methods, and accessors changing between evaluations can invalidate compiled assumptions.
- Expressions should be pure without side effects; never rely on fallback to re-execute business actions.
- Cache `Expression` instances with bounded capacity; never share mutable contexts across requests/threads when variables change.
- Optimize SpEL only at points actually evaluated in the KeyValue application; do not assume every CRUD path or adapter uses SpEL.
- Benchmark after warm-up on realistic paths and compare latency, allocations, and total request cost before enabling the compiler.
- Compilation is not a security boundary; untrusted expressions require restricted contexts and access capabilities.
