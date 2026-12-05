# Value expression, SpEL, and property placeholder

In Spring Data Commons, a **value expression** is a way of representing a value as a string that can contain static text, property placeholders, and SpEL expressions. When evaluated in a specific context, this string produces the value that the integration mechanism will use.

For example, an application can describe a resource name as follows:

```text
orders-${app.stage:local}-#{#tenantId}
```

If the property `app.stage` has the value `dev` and the SpEL variable `tenantId` has the value `acme`, the expected result is:

```text
orders-dev-acme
```

This lesson belongs to the **Value Expressions** chapter of the **SPRING_DATA_COMMONS** module. The focus is on understanding the shared abstraction, distinguishing configuration data from execution-context data, and recognizing the limitations when applying it to repositories, queries, projections, or mappings in each data store.

## 1. Three concepts to distinguish

| Concept | Common syntax | Source of the value |
| --- | --- | --- |
| Static text | `orders` | The declared content itself |
| Property placeholder | `${app.stage:local}` | Configuration property; `local` is the default value |
| SpEL in a template | `#{#tenantId}` | Expression computed from the evaluation context |
| Combined value expression | `orders-${app.stage:local}-#{#tenantId}` | Combines the parts above using the Spring Data Commons abstraction |

**SpEL** is the Spring Expression Language. It provides a language for accessing properties, performing operations, writing conditions, invoking methods, and other capabilities depending on the evaluation context.

**Property placeholders** are used to look up configuration properties. They are not SpEL expressions written in a different syntax.

**Value expression** is a representation layer that can combine those mechanisms. Not every string containing `$` or `#` in an application should be treated as a value expression: there must be a component that actively parses and evaluates that string.

For example, this string is just plain data unless it is passed to a supporting mechanism:

```java
String raw = "orders-${app.stage:local}";
System.out.println(raw); // orders-${app.stage:local}
```

Writing a string that resembles expression syntax does not automatically trigger Spring.

## 2. Property placeholder: retrieving configuration data

### 2.1. Looking up properties by key

Suppose the application configuration contains:

```properties
app.stage=dev
billing.currency=VND
```

The corresponding placeholders are:

```text
${app.stage}
${billing.currency}
```

In a context provided with an appropriate `Environment`, they can produce `dev` and `VND`.

`Environment` is Spring's configuration abstraction. Which property sources exist, which source takes precedence, and which keys can be found depend on how the application has set up that environment. When running in Spring Boot, Boot adds configuration loading rules; the Spring Data Commons parser does not replace Boot's entire configuration mechanism on its own.

### 2.2. Default values

The common form is:

```text
${property.key:defaultValue}
```

For example:

```text
${app.stage:local}
${billing.currency:VND}
```

When the corresponding property cannot be found, the value after `:` can be used as the default.

Two situations need to be distinguished:

- **The property does not exist:** the default value can be used.
- **The property exists as an empty string:** you should not assume that the fallback mechanism will treat it as a missing property.

A default that makes sense for a development environment is not necessarily appropriate for production configuration. For required values such as a data store identifier, the application should validate the configuration at startup instead of letting a default mask deployment errors.

### 2.3. Placeholders do not perform calculations

Consider:

```text
${limits.page-size:20}
```

The `limits.page-size` part is the property key, and `20` is default text. This is not a request to perform arithmetic or immediately produce a Java integer.

If a target API requires an `int`, the type conversion step belongs to the consuming mechanism or application code. Do not infer the final type merely because the content looks like a number.

Similarly:

```text
${2 + 3}
```

is a request to look up a property key with that exact name, not an instruction to compute `2 + 3`.

### 2.4. Configuration keys are not SpEL variables

The following two expressions use two different namespaces:

```text
${tenant.id}
#{#tenantId}
```

- `${tenant.id}` looks up configuration through property sources.
- `#{#tenantId}` looks up the variable `tenantId` in the SpEL evaluation context.

Having a `tenant.id` property does not mean there is a `tenantId` variable. Conversely, calling `setVariable("tenantId", ...)` does not automatically create a `tenant.id` configuration property.

## 3. SpEL: evaluating values in an evaluation context

### 3.1. Expressions and template delimiters

When used in template form in this lesson, the SpEL part is enclosed in `#{...}`:

```text
#{2 + 3}
#{#tenantId}
#{#basePrice * #quantity}
```

The content inside is a SpEL expression. The `#{...}` delimiters help the parser identify the region to evaluate among other text segments.

This differs from using the SpEL parser directly for a standalone expression:

```java
new SpelExpressionParser().parseExpression("2 + 3");
```

A raw SpEL parser does not by default handle a mixed string like `orders-${app.stage}-#{#tenantId}` in the same way as `ValueExpressionParser`. Template syntax, raw expression syntax, and integration annotation syntax must be clearly distinguished.

### 3.2. Variables, root object, and beans

| Access form | Meaning | Prerequisite |
| --- | --- | --- |
| `#tenantId` | Variable named `tenantId` | The context has registered that variable |
| `customerId` | Property of the root object | The root object has a readable property |
| `#root.customerId` | Explicit root object access | A suitable root object is present |
| `@tenantPolicy` | Bean looked up by name | The context is configured with a bean resolver |

The following example registers variables:

```java
StandardEvaluationContext context = new StandardEvaluationContext();
context.setVariable("tenantId", "acme");
```

In that context, `#tenantId` can be used. However, it does not automatically provide a bean resolver, the currently logged-in user object, or repository-specific variables.

Do not assume that names like `principal`, `target`, `args`, `entityName`, or `environment` are available everywhere. These names may be added by an integration mechanism according to its own conventions, or must be registered explicitly.

### 3.3. Conditionals and null handling

SpEL supports small operations for producing values:

```text
#{#priority ? 'express' : 'standard'}
#{#contact?.email ?: 'unknown'}
```

In the second example:

- `?.` avoids direct property access when `contact` is `null`.
- `?:` provides a fallback value using SpEL's Elvis operator semantics.

This is an in-expression fallback, distinct from the `${property:default}` fallback. The two mechanisms have separate data sources and processing rules.

Do not use long expressions to hold an entire business workflow. If you need to check multiple permissions, call services, or coordinate multiple data sources, a well-named Java method is easier to test and maintain.

### 3.4. Result types

An expression containing only a computation can return an object of the computed result's type:

```text
#{2 + 3}
```

In this example, the result is an integer. When surrounded by text:

```text
batch-#{2 + 3}
```

the result is the string `batch-5`.

Do not mechanically cast every result to `String`. Determine whether the target API expects a string, number, boolean, or another type; check for the possibility of returning `null` if the expression allows it.

## 4. Value expression: combining configuration and expressions

A value expression can consist of multiple segments:

```text
orders-${app.stage:local}-#{#tenantId}
```

It can be read as:

1. Keep the literal text `orders-`.
2. Retrieve the `app.stage` property, defaulting to `local`.
3. Keep the `-` character.
4. Evaluate the SpEL variable `tenantId`.
5. Combine the results into the resource name.

This is a way to analyze and understand the content, not a guarantee that every Spring integration runs a string-substitution pipeline in that exact order.

In particular, do not build a design assuming that the result of a placeholder will automatically be re-parsed as SpEL code, or that a SpEL result will automatically become a new placeholder. If nested evaluation is needed, you must check the exact contract of the parser and integration mechanism being used.

Configuration data should remain data. Avoid concatenations like the following to generate dynamic expression code from configuration:

```text
#{'${tenant.input}'}
```

For normal needs, provide configuration and variables through separate channels and use independent expression segments. This also prevents quotes or special characters in configuration from altering the expression structure.

## 5. Abstractions in Spring Data Commons

The APIs supporting this model reside in the `org.springframework.data.expression` package in Spring Data Commons versions that support value expressions.

| Abstraction | Responsibility |
| --- | --- |
| `ValueExpressionParser` | Parses a declaration string into a `ValueExpression` |
| `ValueExpression` | The parsed representation, which can be evaluated with an appropriate context |
| `ValueEvaluationContext` | Carries the environment and evaluation context needed for evaluation |
| Spring `Environment` | Provides configuration properties for the placeholder parts |
| SpEL `EvaluationContext` | Provides variables, the root object, and access capabilities when evaluating SpEL |

There are two phases to distinguish:

```text
Declaration string
     |
     | parse
     v
ValueExpression
     |
     | evaluate with environment + evaluation context
     v
Result value
```

**Parse** processes the structure of the declaration. **Evaluate** computes the value with concrete data.

An expression can be syntactically valid and still fail during evaluation due to missing variables, unresolvable properties, wrong type access, or calling a method not permitted by the context.

### 5.1. Complete Java example

The example below explicitly creates the environment and context. It lets you observe the Commons API without depending on a specific data store.

```java
import java.util.Map;

import org.springframework.core.env.MapPropertySource;
import org.springframework.core.env.StandardEnvironment;
import org.springframework.data.expression.ValueEvaluationContext;
import org.springframework.data.expression.ValueExpression;
import org.springframework.data.expression.ValueExpressionParser;
import org.springframework.expression.spel.support.StandardEvaluationContext;

public class ValueExpressionDemo {

    public static void main(String[] args) {
        StandardEnvironment environment = new StandardEnvironment();

        Map<String, Object> properties = Map.of(
                "app.stage", "dev",
                "billing.currency", "VND"
        );

        environment.getPropertySources().addFirst(
                new MapPropertySource("lessonProperties", properties)
        );

        StandardEvaluationContext spelContext =
                new StandardEvaluationContext();
        spelContext.setVariable("tenantId", "acme");
        spelContext.setVariable("quantity", 3);

        ValueEvaluationContext evaluationContext =
                ValueEvaluationContext.of(environment, spelContext);

        ValueExpressionParser parser = ValueExpressionParser.create();

        ValueExpression resourceName = parser.parse(
                "orders-${app.stage:local}-#{#tenantId}"
        );

        Object resourceNameValue = resourceName.evaluate(evaluationContext);
        System.out.println(resourceNameValue);

        ValueExpression quantityExpression = parser.parse("#{#quantity + 2}");
        Object quantityValue = quantityExpression.evaluate(evaluationContext);
        System.out.println(quantityValue);

        ValueExpression currencyExpression = parser.parse(
                "currency=${billing.currency:USD}"
        );
        System.out.println(currencyExpression.evaluate(evaluationContext));
    }
}
```

Expected output:

```text
orders-dev-acme
5
currency=VND
```

The project needs Spring Data Commons with the APIs above and compatible Spring libraries. If you are using Spring Boot, let the project's dependency management govern the Spring version set rather than picking individual JARs as in the standalone example.

This is an illustrative example; it needs to be compiled and run in a practice project with actual dependency versions before being used in an application.

### 5.2. Why pass both types of context?

In the example:

```java
ValueEvaluationContext.of(environment, spelContext)
```

- `environment` resolves `${app.stage:local}` and `${billing.currency:USD}`.
- `spelContext` resolves `#tenantId` and `#quantity`.

Passing `environment` into `ValueEvaluationContext` does not mean `environment` becomes a SpEL variable named `environment`.

If you want to use:

```text
#{#environment.getProperty('app.stage')}
```

then with a manually constructed `StandardEvaluationContext`, you must register the corresponding variable:

```java
spelContext.setVariable("environment", environment);
```

Meanwhile, `@environment` is bean-access syntax. It requires a bean resolver and a bean with a matching name. Variables and beans are two different mechanisms, even though they can point to the same object.

### 5.3. Evaluation timing belongs to the consumer

The parser does not decide whether an expression is always evaluated once at startup or always evaluated per repository call.

The integrating component may evaluate it when building metadata, when initializing beans, when constructing a query, or when handling a specific invocation. Therefore:

- Do not assume that changing configuration will automatically update all previously computed values.
- Do not assume that an expression using request data will be re-evaluated on every annotation.
- For tenant or security configuration, you must know which context is used and at what time.

## 6. Applying to Spring Data: same language, different integration contracts

Spring Data Commons provides the shared abstraction. Store modules decide which locations accept expressions, which data is available, and where the result is placed.

| Location | What to verify before using |
| --- | --- |
| Mapping annotations | Whether the annotation attribute supports placeholders or SpEL; when the resource name is computed |
| Declarative queries | Whether the module supports expressions in queries; what the binding syntax and context are |
| Projections | Whether projections use SpEL; how `target`, arguments, and beans are supplied |
| Custom repository extensions | Who builds the context, who controls the template, and who passes the result to the store |
| Auditing | Who supplies the auditor and timestamp; do not assume auditing annotations read arbitrary expressions |

Do not take a snippet that works with MongoDB and assume it works in JPQL, JDBC, Elasticsearch, or Redis. Those stores have different query languages and mapping models.

### 6.1. Declarative queries and parameter binding

The Spring Data JPA-specific example below illustrates a SpEL expression in a JPQL parameter position:

```java
public interface PurchaseOrderRepository
        extends JpaRepository<PurchaseOrder, Long> {

    @Query("""
            select o
            from PurchaseOrder o
            where o.tenantId = :#{#tenantId.trim()}
              and o.status = :status
            """)
    List<PurchaseOrder> findForTenant(
            @Param("tenantId") String tenantId,
            @Param("status") OrderStatus status
    );
}
```

The example assumes an entity with JPQL name `PurchaseOrder`, properties `tenantId` and `status`, and an application enum `OrderStatus`. The annotations, `JpaRepository`, and `@Param` follow the corresponding Spring Data JPA/Spring Data APIs.

Here:

- `:#{...}` is the expression syntax in a binding position supported by Spring Data JPA.
- `#tenantId` refers to the parameter name declared with `@Param`.
- `trim()` computes the parameter value before passing it to the query.
- `:status` is a regular named parameter.

The example shows the boundary between expressions and binding; in application code, if tenant normalization is a general rule, it should be performed in a Java layer with clear responsibility.

If you only need to compare the tenant as-is, prefer the simpler form:

```java
@Query("""
        select o
        from PurchaseOrder o
        where o.tenantId = :tenantId
        """)
List<PurchaseOrder> findForTenant(@Param("tenantId") String tenantId);
```

Expressions are not needed for every parameter. A derived query such as `findByTenantId(...)` can also handle simple cases.

Binding a value does not mean you can bind every structural part of a query. Table names, entity names, property names, and sort directions must follow the mechanisms supported by the store; do not replace them with user-supplied strings and treat them as ordinary data parameters.

The tenant used for authorization must be determined from an authenticated source. Having `#tenantId` in an expression does not by itself prove that the caller is permitted to access that tenant.

### 6.2. Projections with SpEL

In Spring Data's projection mechanism, an open projection can use `@Value` to compute a property:

```java
import org.springframework.beans.factory.annotation.Value;

public interface PersonSummary {

    String getFirstName();

    String getLastName();

    @Value("#{target.firstName + ' ' + target.lastName}")
    String getDisplayName();
}
```

The example assumes the projection source has `firstName` and `lastName`. In this projection context, `target` is the source object provided by the projection mechanism.

Do not infer that `target` is available in the `StandardEvaluationContext` from the earlier Java example. Nor should you infer that all placeholder features of `ValueExpressionParser` are enabled everywhere `@Value` is used.

Expressions can make determining which properties need to be read more difficult. Do not assume open projections preserve the query-optimization capabilities of closed projections; you must also consider the module and how data is returned.

For simple name concatenation, consider a default method built on existing accessors. When logic requires additional dependencies or multiple rules, a separate Java component is usually easier to test.

### 6.3. Derived queries, paging, and sorting

Other familiar abstractions still have their own contracts:

- `findByStatusAndTenantId(...)` is parsed according to derived query method-naming rules; it is not a SpEL template.
- `Pageable` represents a paging and sorting request; it does not automatically become an evaluation context.
- `Sort` describes properties and sort directions according to the module's capabilities; it is not a place to inject arbitrary expressions.
- Query by Example builds criteria from a probe and a matcher; it should not be treated as a free-form expression language.

Understanding these boundaries helps you choose the smallest abstraction sufficient to solve the problem.

### 6.4. Auditing and computed values

Annotations such as `@CreatedBy`, `@LastModifiedBy`, `@CreatedDate`, and `@LastModifiedDate` belong to the auditing mechanism. The auditor is typically supplied via `AuditorAware` or its reactive counterpart, while timestamps have their own provider mechanism.

Putting a string containing `${...}` or `#{...}` into an entity field does not automatically make that field the auditor, creation time, or default value on save. To combine expressions with auditing, there must be a supported integration or Java code that actively evaluates and passes the value into the proper mechanism.

## 7. Context design and metadata management

When building a repository fragment or a shared component that supports expressions, define a clear contract:

1. **Who owns the template?** Templates should be controlled by application code or trusted configuration.
2. **Which names are exposed?** For example, expose only `tenantId`, `region`, and `operation`.
3. **Which property sources are used?** Use an environment controlled by the application; avoid creating separate configuration sources inconsistent with the rest of the application.
4. **What does the result mean?** Whether it is a parameter value, a resource name, or display data.
5. **When is it evaluated?** Per configuration, per repository invocation, or per specific operation.
6. **How is the result validated?** Validate type, nullability, character set, or allowed value list before passing it to the store.

These decisions form the metadata of the expression contract: the declaration string, exposed names, expected result type, and context policy. They do not replace entity mapping metadata, repository metadata, or the data store schema.

For example, a `tenantId` used to construct a collection name may have to obey an allowed character list and the store's naming limits. A successful SpEL evaluation is not enough to prove that the name is valid or authorized.

Keep the list of variable names stable. Changing `#tenantId` to `#tenant` is a contract change for all templates relying on the old name, even though Java still compiles.

## 8. Caching and concurrency

Parsing and evaluation are two different kinds of work:

```text
Same template + tenant A context -> result for A
Same template + tenant B context -> result for B
```

You can consider reusing parsed expressions according to the library's contract. However, caching the final value keyed only by the template string is incorrect when the result depends on the tenant, method arguments, user, or active configuration.

For example, with:

```text
orders-#{#tenantId}
```

if you cache the first result `orders-acme` and reuse it for all calls, requests for other tenants could be misrouted.

Practical principles:

- Separate the reusable declaration from per-invocation data.
- Do not share a single `StandardEvaluationContext` with mutable variables and repeatedly overwrite `tenantId` across concurrent requests.
- Create or supply contexts with an appropriate lifecycle; in reactive code, obtain data from the context mechanism supported by the framework.
- If caching results, the cache key must cover all influencing data and have an appropriate invalidation policy.

Do not assume that a `ThreadLocal` from synchronous code will correctly propagate the tenant or principal across a reactive pipeline.

## 9. Restricting expression privileges

SpEL can do more than text substitution. With a full context, it can access properties, invoke methods, and use other resolvers.

Therefore, do not accept an arbitrary expression directly from a request and evaluate it using a `StandardEvaluationContext` with broad access.

Separate two categories of input:

| Input | Typical handling |
| --- | --- |
| Application-owned template | Parse according to the published contract |
| Tenant, status, or keyword values from the user | Pass as data via variables or query parameters |
| User-selected column or sort field names | Map through an allowlist of permitted properties |
| Complex business policies | Implement in Java or a component with clear responsibility |

If the requirement is only to read certain properties and variables, consider a more restricted evaluation context, such as `SimpleEvaluationContext` when appropriate. This is a design choice that must be configured and verified, not a guarantee that arbitrary user-supplied expressions become safe.

In addition, avoid letting expressions perform side effects such as writing data, sending notifications, or mutating bean state. An expression may be evaluated at a different time or frequency than expected; keeping it as a pure computation makes behavior more predictable.

## 10. Troubleshooting common issues

| Symptom | Cause to check | How to handle |
| --- | --- | --- |
| The `${app.stage}` string remains literal | The string did not pass through a supporting mechanism or the resolver could not resolve it | Check which component actually reads the value, the environment, and the placeholder policy |
| Configuration property not found | Wrong key, missing property source, or different profile | Inspect the actual property sources in the environment |
| SpEL returns `null` or fails when reading a variable | Variable not registered or wrong context passed | Verify variable names and context lifecycle |
| `#tenantId` works but `tenantId` does not | One is a variable, the other is a root object property | Use the syntax matching the provided data |
| Bean not found when using `@policy` | Missing bean resolver or wrong bean name | Use a supporting integration or intentionally configure a resolver |
| Expression works in a projection but fails in a query | The two contexts expose different names | Use the variable set and syntax of the integrating module |
| Type cast error when retrieving result | Expression returns a number or object while caller assumes a string | Check result type and conversion mechanism |
| Tenants share the same result | Cache key omits context data or a mutable context is shared | Isolate contexts and review caching strategy |
| Configuration changes but value stays the same | Result was already computed or cached at an earlier phase | Determine evaluation timing and refresh policy |
| Query is invalid even though expression evaluates | Result does not satisfy store syntax or constraints | Check query integration and data store constraints |

When logging, prefer logging the template name, declaration location, and error type. Do not include the full context data or secret properties in error messages just for diagnostic convenience.

## 11. Practice exercises

### 11.1. Generating a resource name by environment and tenant

Use the `ValueExpressionDemo` example as a starting point.

Requirements:

1. Keep the template `orders-${app.stage:local}-#{#tenantId}`.
2. Create separate contexts for tenants `acme` and `beta`.
3. Evaluate the same parsed expression against each context.
4. Remove the `app.stage` property from the property source to observe the default.
5. Validate the result before treating it as a valid resource name.

Expected output when the environment has `app.stage=dev`:

```text
orders-dev-acme
orders-dev-beta
```

When `app.stage` is absent from all property sources in the environment used for the exercise:

```text
orders-local-acme
orders-local-beta
```

Note that `StandardEnvironment` also includes system sources; removing a key from a custom `MapPropertySource` may not remove that key from the entire environment.

### 11.2. Comparing result types

Evaluate the following declarations and record both the value and the actual Java type:

```text
#{10 + 5}
count-#{10 + 5}
${limits.page-size:20}
```

Explain why a number-looking value in a placeholder does not automatically have the same type as the result of a SpEL integer arithmetic operation.

### 11.3. Designing a small expression contract

Suppose a repository fragment needs to generate a log label from the template:

```text
${app.stage:local}:#{#tenantId}:#{#operation}
```

Describe:

- The trusted source of `tenantId`.
- The valid values for `operation`.
- Where the template is stored and when it is parsed.
- How the context is created for each operation.
- Why the final label is not cached by template alone.

A log label does not replace a tenant filter in queries, nor does it perform an authorization check.

## 12. Key takeaways

- `${...}` retrieves configuration values; `#{...}` evaluates SpEL in a template.
- A value expression can combine static text, placeholders, and SpEL.
- `ValueExpressionParser` processes the declaration; `ValueEvaluationContext` supplies the data needed for evaluation.
- SpEL variables, root object properties, beans, and environment keys are distinct access mechanisms.
- Expression correctness depends on context, evaluation timing, result type, and the integration mechanism.
- Support for expressions in queries, projections, or mappings must be checked per Spring Data module.
- Keep user input as data, control templates, and isolate contexts per invocation when tenant or user data is involved.