# Distinguishing trusted configuration expressions from user-supplied values

## 1. The critical boundary: who decides the expression content?

In the **Value Expressions** chapter of the **SPRING_DATA_COMMONS** module, you must clearly distinguish **expression code** from **data consumed by the expression**. An expression can be evaluated over user data, but that does not mean the user is allowed to supply the entire expression for the application to execute.

Value Expressions combine Spring Expression Language, typically written inside `#{...}`, with property placeholders of the form `${...}`. Spring Data requires the source defining an expression to be trusted, such as application-managed annotation values. [Spring Data Commons: Value Expressions Fundamentals](https://docs.spring.io/spring-data/commons/reference/value-expressions.html)

For example, the application predefines the expression `#{#input}` and passes a title string from a request into the `input` variable. In that flow, the application decides the syntax and operation; the request only supplies a value.

Conversely, if the application takes a string from a request and calls `parser.parse(requestText)`, the request has become the source of expression code. This boundary does not change merely because the string was saved to a database, passed through an admin screen, or came from a property whose name contains the word `config`.

After this lesson, learners will be able to:

- Classify expression sources and data sources by actual control authority.
- Recognize paths that feed user data into the parser, including second-pass parsing.
- Use variables or bind parameters for values while constraining query structure choices.
- Apply those principles to Spring Data repositories, projections, paging, sorting, and extensions appropriate for each store.

## 2. Same String type, different roles

| String appearing in the application | Intended role | Question you must ask |
| --- | --- | --- |
| `#{#input}` hardcoded in code | Expression code | Who is allowed to modify this expression? |
| `${app.region:local}` in managed deployment configuration | Property reference | Who can modify the property sources and their precedence order? |
| `Spring Data article` from a search box | Search value | Could this value be fed back into a parser? |
| `#{2 + 3}` from a title input field | Still a title if the feature only accepts text | Does any layer treat this as an expression because it contains `#{`? |
| `created` from a sort parameter | API selection key | Which server-allowed field does this key map to? |
| A template entered by a customer and saved in a config table | Customer-controlled data | Who authorized turning this template into executable code? |

Trustworthiness does not come from a string looking harmless. It comes from its origin, edit permissions, and data flow.

Someone authorized to administer a customer's content does not automatically share the same trust level as a developer or operator entrusted with configuring the application. Spring Framework documentation distinguishes expression sources controlled by parties responsible for the application from sources coming from end users or external systems. [Spring Framework: Security Considerations](https://docs.spring.io/spring-framework/reference/core/expressions/evaluation.html#expressions-evaluation-context-security-considerations)

## 3. Understanding syntax so boundaries do not blur

### 3.1. SpEL, placeholders, and composite strings

| Illustrative form | Meaning |
| --- | --- |
| `#{2 + 3}` | Evaluates a SpEL calculation. |
| `#{#input}` | Reads the `input` variable from the evaluation context. |
| `${app.region}` | Resolves a property from the corresponding `Environment`. |
| `report-${app.region}` | Combines a literal and a placeholder via the Value Expression mechanism. |

`ValueExpressionParser` takes a source string and creates an expression object; the API supports expressions, configuration templates, and literals alike. Therefore, the fact that input happens to be a plain string today does not make an API that parses arbitrary input a sound design. [ValueExpressionParser API](https://docs.spring.io/spring-data/commons/docs/current/api/org/springframework/data/expression/ValueExpressionParser.html)

### 3.2. The parse vs. evaluate boundary

Two steps carry different responsibilities:

```text
parse:    reads expression code and builds how it will be evaluated

evaluate: runs the parsed expression with the supplied context and data
```

Data can change across evaluations without creating new expression code. That is the basis for keeping the expression fixed and passing input through variables.

Do not decide whether to parse based on whether a string contains `#{`, `${`, or some keyword. In a title input field, the string `#{2 + 3}` may simply be text the user wants stored verbatim.

### 3.3. Placeholders are not a data-sanitization step

If `${some.key}` retrieves a string, you cannot yet conclude that the string is safe to concatenate into SQL, HTML, a collection name, or another expression. The meaning of the result still depends on where it is used next.

Nor should you extrapolate from a single parser example to every annotation and every Spring configuration lifecycle. A pipeline can have multiple distinct resolution or evaluation steps. When assessing boundaries, trace the full path from the property source to where the final result is consumed.

## 4. Processing flow that keeps data in its proper role

```mermaid
flowchart LR
    A[Application-controlled expression] --> B[Parser]
    B --> C[Parsed expression]
    U[Data from request or record] --> V[Variable or parameter]
    C --> E[Evaluate in selected context]
    V --> E
    E --> R[Result value]
    R --> Q[Bind into predefined data operation]
```

In this flow, user input does not become source text for the parser. Choices about queries and access permissions remain decided by the server.

Read the diagram boundary by boundary. A value safe to hold as data in SpEL must still be bound properly when used in a query. If later rendered to HTML, it must also go through HTML output handling rules.

## 5. API example: one fixed expression, many input values

The following example uses the Value Expressions API introduced in Spring Data Commons 3.3. The parser is created via the overload taking a configuration factory. The class only illustrates passing data into a fixed expression; if a feature merely needs to return the input string, ordinary Java code suffices.

```java
package example.values;

import java.util.Objects;
import org.springframework.core.env.Environment;
import org.springframework.data.expression.ValueEvaluationContext;
import org.springframework.data.expression.ValueExpression;
import org.springframework.data.expression.ValueExpressionParser;
import org.springframework.expression.spel.standard.SpelExpressionParser;
import org.springframework.expression.spel.support.SimpleEvaluationContext;

public final class FixedValueExample {

    private static final ValueExpression INPUT_VALUE =
            ValueExpressionParser.create(SpelExpressionParser::new)
                    .parse("#{#input}");

    private final Environment environment;

    public FixedValueExample(Environment environment) {
        this.environment = Objects.requireNonNull(environment);
    }

    public String keepAsData(String input) {
        Objects.requireNonNull(input);

        SimpleEvaluationContext evaluationContext =
                SimpleEvaluationContext.forReadOnlyDataBinding().build();
        evaluationContext.setVariable("input", input);

        ValueEvaluationContext context = ValueEvaluationContext.of(
                environment, evaluationContext);

        return (String) INPUT_VALUE.evaluate(context);
    }
}
```

`ValueEvaluationContext` combines `Environment` with a SpEL `EvaluationContext`. The context provides references during evaluation; it does not alter the origin of the string passed to the parser. [ValueEvaluationContext API](https://docs.spring.io/spring-data/commons/docs/current/api/org/springframework/data/expression/ValueEvaluationContext.html)

Expected results of the example method:

| `input` value | Result |
| --- | --- |
| `Spring Data` | `Spring Data` |
| `#{2 + 3}` | Verbatim string `#{2 + 3}`. |
| `${app.region}` | Verbatim string `${app.region}`. |
| `O'Reilly` | Verbatim string `O'Reilly`. |

The expression being evaluated is `#{#input}`. The value read from the variable is not fed back to the parser by this method, so expression-like text remains data.

Each call creates its own context, avoiding overwriting input variables from other requests. Nor does this reconfigure the context used by a module's repositories; the example only controls the context created directly inside this class.

`ValueExpression.evaluate()` returns a result and can report evaluation errors. When building a more general abstraction, specify the result type and null handling rather than casting every result to String out of habit. [ValueExpression API](https://docs.spring.io/spring-data/commons/docs/current/api/org/springframework/data/expression/ValueExpression.html)

## 6. Ways data accidentally turns into expression code

### 6.1. Parsing requests directly

The following snippet is a pattern to keep out of features that only accept data:

```java
// Pattern unsuitable for text inputs or ordinary search conditions.
ValueExpression expression = parser.parse(requestText);
Object value = expression.evaluate(context);
```

If `requestText` is `#{2 + 3}`, the feature has let the sender specify a computation instead of preserving plain text. This example uses a harmless calculation to illustrate the role shift, not to measure the full capabilities of the context.

### 6.2. Concatenating data into a template then parsing

```java
// Data still enters expression source code through string concatenation.
ValueExpression expression = parser.parse("label-" + userText);
```

A fixed prefix does not make the remainder a literal. When `userText` contains `#{2 + 3}`, the resulting template contains an additional expression segment chosen by the user.

Similarly, wrapping input in quotes or escaping only a few characters does not replace passing data via variables. When a literal is genuinely needed in a grammar, quoting rules must belong to that exact grammar; do not use them to build an API that unexpectedly accepts expressions.

### 6.3. Parsing an already-read result a second time

```java
// A previously retrieved value is interpreted again as expression code.
String text = (String) configuredExpression.evaluate(context);
Object result = parser.parse(text).evaluate(context);
```

If `text` comes from a user-editable field, a database, or a property source not managed at application-configuration level, the second step reopens the execution boundary.

Trace wrappers, converters, and "smart resolve" utilities as well. A helper that automatically evaluates every String containing `#{` can alter the meaning of fields designed to hold plain text.

### 6.4. Trusting data because it has already been stored

A title traveling the following path is still user data:

```text
request → title validation → database → read back → render title
```

If you insert `parse()` before the render step, the data source does not become trusted on its own. This is why you must examine content control authority rather than only its current storage location.

## 7. Repositories: bind values instead of building queries from input

### 7.1. Spring Data JPA-specific example

Suppose the application has a JPA entity named `Entry` with a String property `title`. The following two methods illustrate fixed queries where the value is passed via parameters:

```java
package example.values;

import java.util.List;
import org.springframework.data.jpa.repository.Query;
import org.springframework.data.repository.Repository;
import org.springframework.data.repository.query.Param;

public interface EntryRepository extends Repository<Entry, Long> {

    @Query("select e from Entry e where e.title = :title")
    List<Entry> findByExactTitle(@Param("title") String title);

    @Query("select e from Entry e where e.title = ?#{[0]}")
    List<Entry> findByExactTitleUsingExpression(String title);
}
```

The first method needs no expression. The second uses Spring Data JPA's parameter expression syntax to read the first argument. Either way, the title string must remain a value, never concatenated into the query source. This syntax and context belong to the JPA module; verify against the documentation when using another store. [Spring Data JPA: Named Parameters and Templated Queries](https://docs.spring.io/spring-data/jpa/reference/jpa/query-methods.html)

If a user enters `#{2 + 3}`, an exact title search must search for that string, not search for title `5`.

### 7.2. Bind parameters do not represent every part of a query

Table names, collection names, property paths, and operator choices are structural elements. Do not design an API allowing users to submit an entire condition clause and expect parameter binding to turn that clause into safe structure.

For flexible search, the server should select structure from a predefined set of capabilities, then bind the corresponding values. Concrete query construction may use derived queries, criteria APIs, specifications, or repository fragments supported by the module.

### 7.3. LIKE parameters still carry operator semantics

A safely bound value can contain `%` or `_`, altering the meaning of a `LIKE` search. If the feature requires matching those characters literally, handle wildcards per the module's and database's rules. Escaping wildcards differs from preventing input from becoming SpEL code. Spring Data JPA documents its own helper support separately in its query documentation. [JPA: Sanitizing Input Values](https://docs.spring.io/spring-data/jpa/reference/jpa/query-methods.html)

## 8. Paging, sorting, and structural choices

Input such as `sort=created` should be an API key understood by the server rather than a client-written expression snippet. You can map the key to an allowed property path and cap page size.

```java
package example.values;

import java.util.Map;
import org.springframework.data.domain.PageRequest;
import org.springframework.data.domain.Pageable;
import org.springframework.data.domain.Sort;

public final class EntryPaging {

    private static final Map<String, String> SORT_FIELDS = Map.of(
            "title", "title",
            "created", "createdAt"
    );

    private EntryPaging() {
    }

    public static Pageable page(int page, int size, String sortKey) {
        if (page < 0 || size < 1 || size > 100) {
            throw new IllegalArgumentException("Invalid page request");
        }
        if (sortKey == null) {
            throw new IllegalArgumentException("Missing sort key");
        }

        String property = SORT_FIELDS.get(sortKey);
        if (property == null) {
            throw new IllegalArgumentException("Unsupported sort key");
        }

        Sort sort = Sort.by(Sort.Direction.ASC, property)
                .and(Sort.by(Sort.Direction.ASC, "id"));
        return PageRequest.of(page, size, sort);
    }
}
```

The example assumes the domain has `title`, `createdAt`, and `id`; the actual module must support querying and sorting by those properties. Secondary ordering by ID helps make order deterministic when primary values tie; it does not by itself resolve data mutations between page reads.

The invariant to preserve is that the client chooses between `title` and `created`, while the server decides the property path. A string outside the list must not fall through to a mechanism allowing arbitrary sort expressions.

The allowlist must also be tied to the endpoint and access permissions. Just because a property exists in metadata does not mean every user is permitted to filter or sort by it.

## 9. Projections and metadata do not erase data origin

### 9.1. Application-defined projection expressions

Example of an open projection assembling a label from domain data:

```java
import org.springframework.beans.factory.annotation.Value;

public interface EntryLabel {

    @Value("#{target.title + ' / ' + target.category}")
    String getLabel();
}
```

Assume `target` has two appropriate String properties. The expression in the annotation is decided by code; `title` and `category` are values being read. If a title contains `#{2 + 3}`, string concatenation in the expression above is not a request to re-parse that title.

Spring Data supports SpEL in open projections, with the root aggregate accessed via `target`. Keep expressions simple and verify the module's level of projection support. [Spring Data Commons: Open Projections](https://docs.spring.io/spring-data/commons/reference/repositories/projections.html#projections.interfaces.open)

If a downstream layer takes `getLabel()` and feeds the result into another parser, re-evaluate the entire processing path. The trustworthiness of the initial annotation does not automatically cover a subsequent interpretation pass.

### 9.2. Mapping metadata and resource names

A module may support expressions in mapping annotations, but not every module shares the same capability. For instance, the Commons documentation distinguishes modules with their own mapping model from modules relying on an underlying library's mapping model. Do not extrapolate from a `@Query` example that every JPA annotation understands Value Expressions. [Commons: Scope of Value Expressions](https://docs.spring.io/spring-data/commons/reference/value-expressions.html)

When an expression selects a collection or resource name by tenant, control both the tenant value and access rights to that resource. Do not take a raw client-sent name and treat the resolved result as a resource the client is permitted to read.

## 10. Evaluation context: reducing exposure does not legitimize external code

`StandardEvaluationContext` supports the broad scope of SpEL. `SimpleEvaluationContext` restricts certain capabilities such as Java type references, constructors, and beans. However, the API documentation explicitly states this is not a safety guarantee for expressions from untrusted sources. [SimpleEvaluationContext API](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/expression/spel/support/SimpleEvaluationContext.html)

When the application builds a context for controlled expressions, supply only the needed data and operations. For example, pass a DTO with appropriate scalar values instead of an entire business service, the application context, or objects holding infrastructure connections.

A property getter can also perform work beyond reading data. Read-only mode primarily restricts assignment; it does not prove every invoked accessor is side-effect-free. Objects reachable through properties, variables, and functions must also be reviewed. [Spring Framework: Object Design](https://docs.spring.io/spring-framework/reference/core/expressions/evaluation.html#expressions-evaluation-context-security-considerations)

Three direct takeaways:

- Keep expression definitions within controlled application configuration permissions.
- Create context data matching the current request and avoid sharing mutable variable state across requests.
- Do not treat switching to a more restricted context as a reason to accept arbitrary SpEL from users.

If caching parsed expressions, keep separate instances for context configurations with different security implications. Spring's documentation warns against reusing the same parsed expression from a broader context in a more restricted context while expecting every new restriction to always apply. [SimpleEvaluationContext: lifecycle contract](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/expression/spel/support/SimpleEvaluationContext.html)

Result caching is also a separate decision: values depending on a user or tenant cannot be treated as shared constants merely because the expression code is fixed.

## 11. Which question does validation answer?

| Measure | Question answered | Limitation |
| --- | --- | --- |
| Length, type, and domain validation | Is the input valid for business rules? | Does not turn a string into a trusted expression source. |
| Variables in a fixed expression | Is data prevented from entering expression code? | Does not automatically enforce business authorization for the value. |
| Query bind parameters | Does the value remain data in a bind position? | Does not replace an allowlist for query structure. |
| Field and operator allowlist | Which structural choices may the client pick? | Still requires binding and type checking each value. |
| LIKE wildcard handling | Should characters act as search wildcards or literals? | Different from SpEL or HTML handling. |
| Output encoding | How is data represented safely in a display context? | Does not replace parser and query boundary protection. |
| Authorization checks | Which data is the user permitted to access? | A properly bound value can still point to an unauthorized resource. |

Do not build filtering by merely blocking a few SpEL keywords, braces, or prefixes. In ordinary data features, the fundamental solution is never sending user data to a place expecting expression code.

Nor should you arbitrarily strip quotes and special characters from every input box. A title `O'Reilly`, a string `100%`, and documentation explaining `${...}` can all be valid content. Each processing layer must enforce its own contract.

## 12. If the product needs user-built filters

A requirement like "let customers save filter conditions" does not necessarily require letting customers write SpEL. You can define a small data structure:

```json
{
  "field": "status",
  "operator": "EQ",
  "value": "PUBLISHED"
}
```

The server processes it according to an explicit set of rules:

1. `field` must be a field permitted by the endpoint, not any arbitrary entity property.
2. `operator` must belong to the set of operators supported for that field.
3. `value` must be converted into a valid domain type.
4. Conditions are translated via the module's query API and values are properly bound.
5. Tenant scope and access constraints are added from the server's authenticated context.

With Query by Example, also explicitly select which properties are copied from the request to construct the probe, per the module's capabilities. Do not copy the whole request into a domain object and assume every field is allowed to influence the query.

If a feature genuinely requires a user-authored language, that is a separate product contract covering grammar, accessible data, and execution limits. Do not enable such a feature by passing user strings into the `ValueExpressionParser` used for internal configuration.

## 13. Verifying the boundary with regression examples

With the `FixedValueExample` class, an illustrative test can assert that expression-looking strings remain untouched:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;

import java.util.List;
import org.junit.jupiter.api.Test;
import org.springframework.core.env.StandardEnvironment;

class FixedValueExampleTest {

    @Test
    void keepsUserTextAsData() {
        FixedValueExample example =
                new FixedValueExample(new StandardEnvironment());

        for (String input : List.of(
                "Spring Data",
                "#{2 + 3}",
                "${app.region}",
                "O'Reilly",
                "100%_done")) {
            assertEquals(input, example.keepAsData(input));
        }
    }
}
```

This tests the specific helper, not the entire application. Verify the actual integration paths as well:

| Processing path | Expectation |
| --- | --- |
| Save then read title | Expression-looking strings remain plain text. |
| Exact title lookup via repository | Searches for the input literal without evaluating the title content. |
| Projection building label | Evaluates only the fixed annotation without re-parsing field content. |
| Sorting | Accepts only defined API keys. |
| Tenant selection | Client cannot override the server-determined tenant scope. |
| Configuration property sources | Sources and edit permissions match declared trust levels. |
| Repository fragments | No step concatenates input into unexpected expressions or query text. |

When results are wrong, distinguish configuration parse errors, evaluation errors from missing context, request validation errors, and authorization errors. Do not fix failures by adding a fallback that converts any String into an expression or silently changes query scope.

## 14. Misleading assumptions

| Assumption | Correct understanding |
| --- | --- |
| "It's already in the database so it's trusted." | Origin and content edit permissions still matter. |
| "Just blocking `#{` is enough." | Avoid designs that send data to a parser instead of relying on syntax markers. |
| "Using SimpleEvaluationContext allows accepting arbitrary SpEL." | A restricted context is not a sandbox for external expressions. |
| "With bind parameters, any query string is safe." | Binding values differs from letting users control structure. |
| "A fixed expression means all accessed data is authorized." | Access control and tenant scope remain separate responsibilities. |
| "If one annotation supports it, every store supports it." | Check the exact module, annotation location, and version. |
| "The expression result is a String, so it can be evaluated again." | Second-pass parsing can turn untrusted data into code. |

In Spring Data Commons, the consistent approach is to keep expression definitions under application configuration control, pass user data through variables or parameters, and select query structures from capabilities actively provided by the server. When extending repositories, projections, or metadata, preserve that boundary across every processing step.