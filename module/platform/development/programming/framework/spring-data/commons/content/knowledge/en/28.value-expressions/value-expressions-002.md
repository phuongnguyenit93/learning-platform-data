# Single or combined expressions with literals, placeholders, and SpEL

## 1. Objectives and scope

In the **Value Expressions** chapter of the **Spring Data Commons** module, this lesson focuses on how to read and write a value expression: using a single value or combining static text, property placeholders, and Spring Expression Language (SpEL).

After this lesson, you should be able to:

- Identify which parts are literal text, which come from configuration, and which require evaluation.
- Distinguish a single SpEL expression from a template string containing multiple segments.
- Choose the right data source for placeholders and SpEL.
- Predict both the result value and its type.
- Apply expressions at the exact extension points supported by a store module.

Spring Data Commons provides the shared abstraction; each store's repositories and mappers decide where expressions are accepted and which context is supplied. Support for Value Expressions in Commons does not mean every annotation, every query, or every data store interprets the same string in the same way.

## 2. Three basic components

Suppose the application has:

- Configuration property `app.stage=qa`.
- SpEL variable `tenant` with value `shop-a`.
- SpEL variable `sequence` with integer value `42`.

The following examples use that exact assumed context:

| Form | Example | Expected result |
| --- | --- | --- |
| Pure literal | `orders` | String `orders` |
| Single placeholder | `${app.stage}` | String `qa` |
| Single SpEL returning string | `#{#tenant}` | String `shop-a` |
| Single SpEL returning number | `#{#sequence + 1}` | Integer `43` |
| Literal and placeholder | `orders-${app.stage}` | String `orders-qa` |
| Literal and SpEL | `orders-#{#tenant}` | String `orders-shop-a` |
| Literal, placeholder, and SpEL | `orders-${app.stage}-#{#tenant}` | String `orders-qa-shop-a` |

The `${...}` syntax denotes a property placeholder. The `#{...}` syntax encloses a template-style SpEL segment. Text outside those blocks is a literal.

The [Value Expressions Fundamentals](https://docs.spring.io/spring-data/commons/reference/value-expressions.html) documentation defines that a value expression can be a SpEL expression, a placeholder, or a composite expression combining those elements with literals.

The key is to recognize the syntax before inferring the result. A string that looks like a calculation is not necessarily executed:

```text
1 + 2       -> literal "1 + 2"
#{1 + 2}    -> numeric result 3
#{'1 + 2'}  -> string result "1 + 2"
```

These three inputs have different meanings even though they all contain the characters `1 + 2`.

## 3. Single expressions

### 3.1. Literal: preserving content as-is

Literals require neither configuration lookup nor evaluation.

```text
orders
archive-v1
region=vn
```

A literal is usually appropriate when a fixed name or value is an intentional application choice. There is no need to turn `orders` into `#{'orders'}` just to make it look like an expression.

Ordinary delimiters are preserved as well. For example, `orders - qa` has spaces around the hyphen; there is no automatic rule turning it into `orders-qa`.

Literals outside SpEL do not need single quotes. If you write `'orders'` outside any block, the quotes are part of the input text; they do not serve the same role as string quotes inside SpEL.

### 3.2. Placeholder: retrieving configuration values

A placeholder queries `Environment` for a property:

```text
${app.stage}
${app.collection-prefix}
```

It does not access local variables set via `setVariable` in SpEL. For example:

```text
${tenant}
```

refers to a property with key `tenant`. It does not mean the SpEL variable `#tenant`.

A default value can be provided:

```text
${app.stage:dev}
```

In this example:

- Property `app.stage=qa` exists: the result is `qa`.
- Property `app.stage` does not exist: the result is `dev`.
- Property exists with an empty string value: do not assume `:dev` is a rule that replaces every empty string.

This is a fallback when a property cannot be resolved under resolver rules, not a validation step for configuration values. If `app.stage` must belong to a specific set of values, validate the configuration separately.

Placeholder syntax and default values are also explained in [Using @Value](https://docs.spring.io/spring-framework/reference/core/beans/annotation-config/value-annotations.html).

In the `ValueExpressionParser` flow shown in this lesson, placeholders are resolved via `Environment`. Do not generalize all behavior of `@Value` injection to the direct evaluation API, because the integration layer may perform additional processing or type conversion.

### 3.3. SpEL: computing against a context

A single SpEL expression can return various types of values:

```text
#{#tenant}           -> String when tenant is a string
#{#sequence + 1}     -> Integer when sequence is an Integer
#{#sequence > 10}    -> Boolean
#{'orders'}          -> String
```

Inside SpEL:

- `#tenant` accesses the variable named `tenant` in the evaluation context.
- `'orders'` is a string literal in the SpEL language.
- `+` or `>` are SpEL operators, no longer literal text to be preserved.

A single SpEL expression is not required to return a string. This matters when the consumer expects a number, a boolean, or a specific object.

The `ValueExpression.evaluate(...)` API returns `Object` and may return null. The result type depends on the expression and context; see [ValueExpression API](https://docs.spring.io/spring-data/commons/docs/current/api/org/springframework/data/expression/ValueExpression.html).

Do not call `String.valueOf(result)` too early and treat it as proof that the expression returned a `String`. That conversion can hide the difference between the number `43` and the string `"43"`.

## 4. Combined expressions

### 4.1. Reading segment by segment

Consider the template:

```text
orders-${app.stage:dev}-#{#tenant}
```

It can be analyzed as follows:

| Segment | Kind | Value source | Result in example |
| --- | --- | --- | --- |
| `orders-` | Literal | Fixed content | `orders-` |
| `${app.stage:dev}` | Placeholder | Environment | `qa` |
| `-` | Literal | Fixed content | `-` |
| `#{#tenant}` | SpEL | EvaluationContext | `shop-a` |

After evaluating the relevant segments, the expected result is:

```text
orders-qa-shop-a
```

The hyphens are not added automatically by the system. They are present because the author placed them in the literals. Likewise, dots, spaces, and underscores in the template remain significant for the final result.

### 4.2. Choosing expression boundaries

Two ways of writing can produce the same string:

```text
orders-#{#tenant}
#{'orders-' + #tenant}
```

The first keeps the static part outside the evaluated block. The second is a single SpEL block in which concatenation builds the string.

When simply combining static text with a value, the first form is usually easier to read. When computation or conditions are tightly coupled to the output, a short SpEL block can express it more clearly.

SpEL-only example:

```text
#{'batch-' + (#sequence + 1)}
```

The expected result with `sequence=42` is the string `batch-43`. The parentheses make clear that numeric addition happens before concatenation with the prefix.

The [Expression Templating](https://docs.spring.io/spring-framework/reference/core/expressions/language-ref/templating.html) documentation explains how SpEL templates combine literals with evaluated blocks. When adding property placeholders to the same input, use the appropriate Value Expressions mechanism instead of assuming every SpEL parser automatically reads configuration.

### 4.3. Keeping SpEL segments returning strings when mixing with placeholders

For templates that combine placeholders and SpEL, make the type of each segment explicit:

```text
run-${app.stage}-#{#sequence.toString()}
```

The expected result is the string `run-qa-42`.

Do not assume a rule that "every object is automatically concatenated into a string" across all implementations. In the `CompositeValueExpression` implementation in the Spring Data Commons 3.5.x branch, each component's result is cast to `String` during concatenation. Therefore, a SpEL segment returning an `Integer` directly inside a composite expression can cause a type cast error; see the [CompositeValueExpression source](https://github.com/spring-projects/spring-data-commons/blob/3.5.x/src/main/java/org/springframework/data/expression/CompositeValueExpression.java).

Compare:

```text
#{#sequence + 1}
    -> single SpEL, can preserve Integer result

run-${app.stage}-#{(#sequence + 1).toString()}
    -> composite, explicitly produces String segment "43"
```

These are two different purposes. If you need a number for further processing, keep the numeric expression separate. If you need a string name or label, make string creation explicit in the expression design.

## 5. Self-contained example with the Spring Data Commons API

The following example builds the context in Java without needing a repository or database connection. It lets you observe the syntax and output before integrating into a store.

The `ValueExpressionParser` and `ValueEvaluationContext` APIs have been available since Spring Data Commons 3.3. The example uses the factory with parameter `create(SpelExpressionParser::new)`; check the [ValueExpressionParser API](https://docs.spring.io/spring-data/commons/docs/current/api/org/springframework/data/expression/ValueExpressionParser.html) when applying it to your project version.

```java
package com.example.expressions;

import java.util.Map;

import org.springframework.core.env.MapPropertySource;
import org.springframework.core.env.StandardEnvironment;
import org.springframework.data.expression.ValueEvaluationContext;
import org.springframework.data.expression.ValueExpression;
import org.springframework.data.expression.ValueExpressionParser;
import org.springframework.expression.spel.standard.SpelExpressionParser;
import org.springframework.expression.spel.support.StandardEvaluationContext;

public class ValueExpressionDemo {

    public static void main(String[] args) {
        StandardEnvironment environment = new StandardEnvironment();

        Map<String, Object> properties = Map.of(
                "app.stage", "qa",
                "app.prefix", "orders",
                "app.batch-size", "50");

        environment.getPropertySources().addFirst(
                new MapPropertySource("lesson-properties", properties));

        StandardEvaluationContext spelContext =
                new StandardEvaluationContext();

        spelContext.setVariable("tenant", "shop-a");
        spelContext.setVariable("sequence", 42);

        ValueEvaluationContext context =
                ValueEvaluationContext.of(environment, spelContext);

        ValueExpressionParser parser =
                ValueExpressionParser.create(SpelExpressionParser::new);

        String[] samples = {
                "orders",
                "${app.stage}",
                "${app.unknown:dev}",
                "#{#tenant}",
                "#{#sequence + 1}",
                "orders-${app.stage}",
                "orders-#{#tenant}",
                "${app.prefix}-${app.stage}-#{#tenant}",
                "run-${app.stage}-#{#sequence.toString()}"
        };

        for (String sample : samples) {
            ValueExpression expression = parser.parse(sample);
            Object result = expression.evaluate(context);

            String resultType = result == null
                    ? "null"
                    : result.getClass().getSimpleName();

            System.out.println(
                    sample + " -> " + result + " [" + resultType + "]");
        }
    }
}
```

Expected output for the declared samples:

```text
orders -> orders [String]
${app.stage} -> qa [String]
${app.unknown:dev} -> dev [String]
#{#tenant} -> shop-a [String]
#{#sequence + 1} -> 43 [Integer]
orders-${app.stage} -> orders-qa [String]
orders-#{#tenant} -> orders-shop-a [String]
${app.prefix}-${app.stage}-#{#tenant} -> orders-qa-shop-a [String]
run-${app.stage}-#{#sequence.toString()} -> run-qa-42 [String]
```

There are two independent data sources:

1. `MapPropertySource` supplies properties to `Environment`.
2. `setVariable` supplies variables to `StandardEvaluationContext`.

`ValueEvaluationContext.of(environment, spelContext)` combines these two sources to evaluate value expressions. See [ValueEvaluationContext API](https://docs.spring.io/spring-data/commons/docs/current/api/org/springframework/data/expression/ValueEvaluationContext.html).

The example adds the property source first in the list so the illustrative keys have clear precedence. This is how the lesson sets up data; it does not mean the Commons API automatically loads `application.yml` into a `StandardEnvironment` you instantiate yourself.

## 6. Context determines the meaning of reference names

### 6.1. Properties and variables do not share a namespace

Even though both use the name `tenant`, the following two expressions can return two different values:

```text
${tenant}
#{#tenant}
```

If property `tenant=platform` and SpEL variable `tenant=shop-a`, then:

| Expression | Source read | Result |
| --- | --- | --- |
| `${tenant}` | Environment | `platform` |
| `#{#tenant}` | SpEL variable | `shop-a` |

There is no rule that automatically synchronizes these two values. When application configuration and per-call data serve different roles, using descriptive names helps avoid confusion.

### 6.2. Names without # do not automatically become configuration properties

The expression:

```text
#{tenant}
```

is interpreted by SpEL against its property or root object context. It is not equivalent to `#{#tenant}`, nor is it an alternative syntax for `${tenant}`.

Similarly:

```text
#{app.stage}
```

does not mean "read Environment property named app.stage". The dot belongs to SpEL's property access syntax.

In the Java example, the variable was declared with `setVariable("tenant", ...)`, so the corresponding reference syntax is `#tenant`.

### 6.3. Beans, method parameters, and store-provided variables

SpEL has other reference mechanisms such as accessing beans via a bean resolver or accessing the root object. They only work when the evaluation context has the corresponding infrastructure.

A `StandardEvaluationContext` you create yourself does not automatically know about every Spring bean. Similarly, variables set in the demo program do not automatically appear in repository or mapping annotation contexts.

When moving an expression from the Java example into an application, answer:

- Where does the consumer obtain `Environment`?
- Who creates the evaluation context?
- Have the required variables or properties been provided?
- What result type does that extension point expect?

This lesson focuses on expression structure; extending the context depends on the mechanism of the specific integration point.

## 7. Rules to avoid malformed or misread expressions

### 7.1. Placeholders are not SpEL computations

```text
${1 + 2}
```

requests resolving a property with that exact name. It does not perform addition.

Use:

```text
#{1 + 2}
```

if the goal is numeric calculation.

Similarly, if property `app.batch-size` contains the string `50`, resolving `${app.batch-size}` does not mean you have an `Integer` object ready for arithmetic.

If you want to use that property for computation in the Java example, read it with an explicit type and supply it as a variable:

```java
Integer batchSize = environment.getRequiredProperty(
        "app.batch-size", Integer.class);

spelContext.setVariable("batchSize", batchSize);

Object nextSize = parser.parse("#{#batchSize + 10}")
        .evaluate(ValueEvaluationContext.of(environment, spelContext));

// With app.batch-size=50, nextSize is an Integer with value 60.
```

This snippet builds on the Java variables in the demo program. Reading the typed property happens explicitly before evaluating SpEL.

### 7.2. Do not assume a single global substitution order

An error-prone mental model is:

```text
Step 1: replace all ${...} in every position.
Step 2: interpret the remaining string as SpEL.
```

Do not use this model as a universal contract for all value expressions. A parser may classify and process segments using its own mechanism; and the `@Value` integration layer or a store module may have additional pipelines.

For easy-to-understand combinations, prefer independent segments:

```text
orders-${app.stage:dev}-#{#tenant}
```

If you need to compute over a property, read the typed property and pass it into the context as in the `batchSize` example. This makes it clear where the data comes from and when type conversion occurs.

Also do not assume that a string returned by a placeholder will be parsed further as SpEL code. Configuration values and expression syntax must be kept clearly separate.

### 7.3. Distinguishing placeholder and SpEL fallbacks

```text
${app.stage:dev}
#{#tenant ?: 'public'}
```

The two fallbacks handle two different data sources:

- `:dev` belongs to placeholder syntax, used when a property cannot be resolved according to its rules.
- `?: 'public'` is SpEL's Elvis operator, applied to the result of the preceding expression, including handling null or empty strings according to SpEL rules.

A whitespace-only string does not automatically become valid configuration just because a fallback exists. If normalization or validation is required, enforce that rule in the appropriate place.

### 7.4. Whitespace and quotes can change the result

```text
orders-#{#tenant}
orders - #{#tenant}
```

These two templates produce different strings because their literals contain different whitespace.

For a string in Java:

```java
String expression = "orders-${app.stage}-#{#tenant}";
```

the double quotes are Java's string literal delimiter. They are not characters belonging to the value expression.

Inside SpEL:

```text
#{'orders-' + #tenant}
```

single quotes delimit a string in the SpEL language.

Before processing a long expression, distinguish three layers: the host language's string syntax, Value Expressions syntax, and the syntax inside SpEL.

## 8. Applying to Spring Data within the proper scope

### 8.1. Mapping metadata

Some Spring Data modules have their own mapping model that allows expressions in supported annotations. For a name value such as:

```text
orders-${app.stage:dev}-#{#tenant}
```

you must verify whether that annotation supports value expressions and whether the actual context provides the `tenant` variable. Being able to evaluate it in the demo program does not prove it works as-is in an annotation.

The Commons documentation distinguishes modules with their own mapping model from modules backed by another library's mapping model, such as JPA and LDAP. Do not transfer assumptions from MongoDB mapping annotations to Jakarta Persistence's `@Table` or `@Column`. Refer to the Scope section in [Commons Value Expressions Fundamentals](https://docs.spring.io/spring-data/commons/reference/3.5/value-expressions.html).

If a collection name, index, or mapping target can vary with context, check both when the module evaluates it and how the module uses that metadata.

### 8.2. Repository queries

In modules that support expressions on query methods, the syntax wrapping the expression also relates to how parameters are bound.

Forms such as:

```text
:#{...}
?#{...}
:${...}
?${...}
```

are examples of integration notations mentioned in the Commons documentation; not every store accepts all four forms. The `:` or `?` prefix is not part of `ValueExpressionParser`'s core syntax when you simply evaluate a value in Java.

Do not turn a query string into an arbitrary text-concatenation template and assume it is parameter binding. Data values, field names, and query structure play different roles; follow the contract of the query module in use.

### 8.3. Other abstractions

Derived queries parse repository method names according to the module's rules. Writing a method name or property name containing `#{...}` does not automatically create a dynamic derived query.

Likewise, `Pageable`, `Sort`, and projections have their own contracts. Only place value expressions in extension points documented as supported. This is how to use the shared abstraction while respecting each store's capabilities.

## 9. Parse, evaluate, and type checking

Two operations should be kept conceptually separate:

```text
Declaration string
    -> parse
    -> parsed ValueExpression
    -> evaluate with context
    -> result value
```

### 9.1. Parse-time errors

For example, a SpEL expression missing an operand:

```text
#{1 + }
```

can be rejected when the parser analyzes the syntax.

Successful parsing only proves the input was accepted by the parser. It does not prove every reference can be resolved or that the result matches the type expected by the consumer.

### 9.2. Evaluation-time errors or unexpected values

Several cases should be checked at evaluation time:

| Symptom | Cause to check |
| --- | --- |
| Required placeholder does not exist | Environment is missing the property or wrong key name was used |
| SpEL cannot find property | Context lacks the root object or corresponding property |
| SpEL variable yields null | Variable was not supplied or its value is actually null |
| Composite encounters cast error | A segment does not return a string type as required by concatenation |
| Result has right content but wrong type | A numeric value was converted into a string label |
| Target name has unintended spaces | Literal contains spaces or configuration was not normalized |

In the Commons placeholder evaluation path shown, the implementation uses `resolveRequiredPlaceholders` and translates resolution failures into evaluation errors; see [PlaceholderExpression](https://github.com/spring-projects/spring-data-commons/blob/main/src/main/java/org/springframework/data/expression/PlaceholderExpression.java).

Do not lump every case together as a "syntax error". A syntactically valid expression can still lack data or violate a type contract.

### 9.3. Reusing parsed expressions

You can parse once and re-evaluate with an appropriate context. This avoids repeating parsing overhead.

However, caching the expression object and caching the result are two different decisions. The expression:

```text
orders-${app.stage}-#{#tenant}
```

can yield different results when the context changes. Do not store the first result in a global variable and share it across evaluations for different tenants.

Sharing the expression object also does not mean a mutable evaluation context should be modified concurrently across multiple requests. Manage data according to its actual usage lifecycle.

Expressions should come from trusted declaration sources controlled by the application. User input should be provided as values or parameters rather than concatenated into SpEL code to be parsed and executed.

## 10. Practice exercises and completion criteria

Use the program in section 5, then perform:

1. Change `app.stage` from `qa` to `prod` and predict which samples change.
2. Keep properties unchanged but change the `tenant` variable from `shop-a` to `shop-b`.
3. Compare `#{#sequence + 1}` with `#{'seq-' + (#sequence + 1)}` in both value and type.
4. Remove the `app.stage` property; compare a placeholder with a fallback against a required placeholder.
5. Supply property `tenant=platform` while keeping SpEL variable `tenant=shop-b`; compare the two reference forms.
6. Set a property to an empty string and observe the difference between fallback, normalization, and validation.
7. Write a template containing a literal, two placeholders, and one SpEL segment returning a string.

Sample table for recording observations:

| Expression | Related property | Related variable/context | Expected value | Expected type |
| --- | --- | --- | --- | --- |
| `${app.stage:dev}` | `app.stage` | No SpEL variable used | Per config or `dev` | String |
| `#{#sequence + 1}` | No placeholder used | `sequence` | Arithmetic sum | Integer in example |
| `orders-${app.stage:dev}-#{#tenant}` | `app.stage` | `tenant` as String | Context-concatenated name | String |

The practice is complete when you can explain each segment of an expression, identify its corresponding data source, and predict the result type before integrating it into a repository or mapping metadata.