# SpEL injection: preventing data from becoming executable expressions in Spring

## Learning Objectives

After this lesson, learners will be able to:

1. Explain **Spring Expression Language (SpEL)**, where Spring can evaluate expressions, and why client-controlled data must not become the **expression source**.
2. Distinguish **literal/value**, **SpEL expression**, **template expression**, and **evaluation context**, especially when using `SpelExpressionParser`, `@Value`, `@PreAuthorize`, or a Spring integration.
3. Identify unsafe `parseExpression(userInput)` flows and variants that concatenate data into expressions, including expressions stored in a database and executed later in another job.
4. Replace client-compiled expressions with **fixed expressions + `#name` variables**, or better yet a typed API/restricted DSL when the feature only needs business filtering and selection.
5. Explain the difference between `StandardEvaluationContext` and `SimpleEvaluationContext`, along with the limits of restricting access to types, methods, beans, properties, constructors, and object graphs.
6. Design authorization, schema validation, resource limits, logging, and tests verifying that data is never promoted to code at any layer.

This lesson belongs to the **Expression injection** chapter of the **SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION** module. The module examines injection when untrusted data is interpreted as commands, queries, or execution syntax, covering SQL/NoSQL, OS commands, LDAP, XPath, templates, XSS, prompt injection, as well as parameterization, output encoding, testing, and context-specific defenses. The direct topic of this lesson is **SpEL injection**: keeping Spring expression syntax in trusted sources, and not feeding strings from requests, documents, user configs, or other systems into the expression evaluator as authoritative code.

## 1. What is SpEL and why can injection happen?

**SpEL** is an expression language used by the Spring Framework in contexts such as configuration, object property access, conditions, data selection, and security rules. The exact feature set depends on the **Spring version**, parser, evaluation context, and integrating component.

Simple SpEL examples:

~~~text
1 + 2
name == 'alice'
active and score >= 10
#requestedName
name == #requestedName
~~~

SpEL should not be treated as a harmless "filter string." When used with a feature-rich evaluation context, the expression language can support type references, method invocations, property access, constructor calls, or Spring bean access if the context permits it.

An application may have a legitimate requirement: "filter accounts by name." If the backend writes **a fixed expression** and passes the target name as a value, data does not alter syntax. Conversely, if the backend takes the entire expression from a request and calls `parseExpression`, the user has been given control over **what gets computed**.

### Key indicator

~~~java
// Suspicious when expressionSource comes from an untrusted source.
Expression expression = parser.parseExpression(expressionSource);
Object result = expression.getValue(context, rootObject);
~~~

The danger does not lie in the `parseExpression` keyword itself: SpEL is a legitimate Spring feature. It lies in the **origin of `expressionSource`** and the **privileges the evaluation context grants to the expression**.

## 2. Components in a SpEL evaluation

~~~mermaid
flowchart TD
    A["HTTP / JSON / stored data"] --> B["Parse + validate schema"]
    B --> C["Data values"]
    D["Fixed SpEL expression approved by code"] --> E["SpEL parser"]
    E --> F["Compiled/parsed Expression"]
    C --> G["Evaluation variables or typed DTO"]
    G --> H["Restricted EvaluationContext"]
    F --> H
    H --> I["Result"]
    J["Authorization + resource permissions"] --> I
~~~

Key concepts:

| Component | Description | Who decides? |
|---|---|---|
| Expression source | Syntax string like `name == #needle` | Code or genuinely trusted configuration |
| Parser | `SpelExpressionParser` turning source into an expression | Chosen and configured by the backend |
| Evaluation context | Limits objects, variables, property/method/type/bean resolution | Backend, not client |
| Root object | Object serving as input data for the expression | Backend selects permission-filtered DTO/object |
| Variable | Value looked up via `#name` | May come from client **after validation** |
| Type/bean/method access | Ability to invoke code or access application components | Restricted as needed; does not grant authorization |
| Result | Value or condition after evaluation | Must be validated per business logic before further use |

Even with a fixed expression, an **overly broad root object** opens risk: a reviewed expression could still read sensitive properties if the backend passes a service, security context, or entity containing unauthorized data. Protection must address **source, context, input, and output** together.

## 3. What is SpEL injection?

A vulnerability commonly arises when a **string from an untrusted source** is used as a SpEL expression or concatenated into a server-built expression and then parsed. Unlike selecting a value, this allows input to influence the **AST and behavior of the expression evaluator**.

For example, an endpoint expects `filter` with a value describing status:

~~~json
{
  "filter": "active"
}
~~~

But the backend code does:

~~~java
// WRONG: any string sent by the caller is compiled as SpEL.
String source = request.getFilter();
SpelExpressionParser parser = new SpelExpressionParser();
Expression expression = parser.parseExpression(source);

Boolean allowed = expression.getValue(
    new StandardEvaluationContext(account),
    Boolean.class
);
~~~

Users are no longer limited to sending the status `active`; they can send **a different expression**, such as a boolean expression or computation supported by the parser. If the system also permits method/type/bean calls, the surface can be much wider than altering filter results.

### Non-destructive testing example

~~~text
Expected input: "active"
Expression-like input: "1 + 2"
~~~

In a code path that parses raw input as SpEL, the second string can evaluate to the number `3` instead of being treated as a status value. This example is enough to prove the **data/syntax boundary is inverted** in an `Object`-typed test; it does not by itself prove OS command execution.

If the code requests a Boolean result, a numeric expression may cause a type conversion error; that does not make the design safe. Another input could be Boolean-typed or fit the context the application evaluates.

## 4. Do not confuse parsing expressions with passing values as variables

Two ways of writing code have completely different security meanings:

~~~java
// WRONG: the client decides the entire expression.
Expression e = parser.parseExpression(requestedText);

// RIGHT DIRECTION: expression source is a constant defined in code.
Expression e = parser.parseExpression("name == #requestedName");
~~~

In the second approach, `#requestedName` is a **fixed variable reference in the syntax**, while the value is assigned separately in the evaluation context:

~~~java
EvaluationContext context =
    SimpleEvaluationContext.forReadOnlyDataBinding().build();
context.setVariable("requestedName", validatedName);

Boolean matched = e.getValue(context, accountView, Boolean.class);
~~~

This is a form of **separating data from the expression**, similar in goal to SQL parameter binding or XPath variable binding. However, the **SpEL API is not identical to SQL prepared statements**: `#name` should not be viewed as protecting every engine feature if the expression source, root object, or context remains client-controlled.

### A value containing syntax remains just a value

~~~text
requestedName = "O'Neil"
requestedName = "1 + 2"
requestedName = "name == 'alice'"
~~~

When each string is passed as the value for variable `#requestedName`, the expression `name == #requestedName` only compares `name` against the **literal string**. There is no new parse of the variable's content in this design.

**Warning:** if later code calls `context.getVariable("requestedName")`, treats it as an expression string, and calls `parseExpression`, the boundary is broken at that later step. You must inspect the **entire data flow**.

## 5. Java example: fixed expression + SimpleEvaluationContext

The example below uses a small DTO, passing only the field needed for comparison into the evaluator. Java 17 and a Spring Framework version compatible with the illustrated SpEL APIs are assumed.

~~~java
import org.springframework.expression.EvaluationContext;
import org.springframework.expression.Expression;
import org.springframework.expression.spel.standard.SpelExpressionParser;
import org.springframework.expression.spel.support.SimpleEvaluationContext;

public final class SafeCustomerMatcher {
    // Expression decided by the developer, not received from requests.
    private static final Expression NAME_EQUALS =
        new SpelExpressionParser().parseExpression(
            "name == #requestedName"
        );

    public static final class CustomerView {
        private final String name;

        public CustomerView(String name) {
            this.name = name;
        }

        public String getName() {
            return name;
        }
    }

    public boolean matches(CustomerView customer, String rawName) {
        if (customer == null) {
            throw new IllegalArgumentException("Missing customer");
        }
        if (rawName == null || rawName.length() > 100) {
            throw new IllegalArgumentException("Invalid name");
        }

        // Context supports only read-level data binding.
        EvaluationContext ctx =
            SimpleEvaluationContext.forReadOnlyDataBinding().build();

        // rawName is a value; it is not inserted into expression text.
        ctx.setVariable("requestedName", rawName);
        Boolean result = NAME_EQUALS.getValue(
            ctx,
            customer,
            Boolean.class
        );
        return Boolean.TRUE.equals(result);
    }
}
~~~

Example usage:

~~~java
SafeCustomerMatcher matcher = new SafeCustomerMatcher();
var customer = new SafeCustomerMatcher.CustomerView("O'Neil");

boolean first = matcher.matches(customer, "O'Neil");
boolean second = matcher.matches(customer, "1 + 2");

// first == true; second == false.
~~~

In the code above:

1. `NAME_EQUALS` is created **once from a constant string**.
2. The client can only supply the value of `requestedName`, which has been type- and length-checked.
3. The DTO has only the `name` property; no bean factory, datasource, or secret-bearing entity is placed in the root object.
4. `SimpleEvaluationContext.forReadOnlyDataBinding()` uses property access suited for data binding and restricts many advanced features compared to `StandardEvaluationContext`.
5. A fresh context is created per call; do not reuse a mutable context with different variables across multiple requests.
6. Permission to view the customer is **not proved** by `matches`. The caller layer must verify the user may access that customer before passing it into evaluation.

If business logic only requires comparing a name, plain Java code `customer.getName().equals(rawName)` is usually **easier to understand and lower-risk than SpEL**. The example uses SpEL to show the technique when the system genuinely needs the language.

## 6. SimpleEvaluationContext and StandardEvaluationContext

Spring provides evaluation context models with different capability levels.

| Aspect | StandardEvaluationContext | SimpleEvaluationContext |
|---|---|---|
| Purpose | Full, flexible SpEL evaluation | Restricted feature set for data binding |
| Root/variables | Yes | Yes, within context limits |
| Property access | Configurable resolvers | Configured via builders for data binding / property access |
| Type reference | Available via type locator | Does not support type references like the full context |
| Constructor invocation | Capable depending on engine config | Does not support constructor references |
| Bean references | Usable when a BeanResolver is present | Does not support bean references |
| Method invocation | Present in full context | Only when explicitly configured, e.g., instance methods |
| Recommended use case | Trusted expressions requiring full features | Approved expressions needing narrow expression privileges |

`SimpleEvaluationContext` is **defense in depth**, not proof that arbitrary user-written expressions are safe. It remains an expression evaluator with access to enabled properties/operations. If data in the root object holds sensitive information, a user permitted to write arbitrary expressions can still influence how that information is retrieved or consume resources.

### Dangerous example using StandardEvaluationContext

~~~java
// WRONG if rawExpression comes from the client.
StandardEvaluationContext ctx =
    new StandardEvaluationContext(sensitiveService);

Object value = new SpelExpressionParser()
    .parseExpression(rawExpression)
    .getValue(ctx);
~~~

The full context can support method calls, property traversal, and other features. In some environments, type reference/constructor/bean resolver support exposes a substantial surface. Actual impact depends on Spring version, context configuration, root object, and process privileges.

Do not assume `new StandardEvaluationContext()` automatically lets every expression read any Spring bean: **bean access typically requires an appropriate `BeanResolver`**. Nor should you assume every expression string equals remote code execution; evaluate the capabilities of the actual context.

## 7. SpEL syntax showing this is not just string searching

A few examples illustrate **language capabilities** depending on what the engine context supports:

~~~text
name                   // property access on root object
#requestedName         // variable value
name == #requestedName // comparison
score > 10             // boolean expression
T(java.lang.Math).abs(-7) // type reference and static method call
new java.lang.String('demo') // constructor expression
~~~

The final syntaxes explain **SpEL features**, not a list of operations allowed for clients. With a `StandardEvaluationContext` having sufficient resolvers, they can be supported; `SimpleEvaluationContext` restricts type/constructor references.

If an expression is allowed to reference sensitive objects or classes, property reads or method invocations can increase impact. Therefore:

- Do not let users control `T(...)` type names or constructor sources.
- Do not attach a `BeanResolver` for expressions that do not need beans.
- Do not pass datasource, services, credentials, request/response, or application context as root unless truly needed.
- Do not enable method invocation if only reading a typed property is required.
- Do not assume banning a few tokens like `T(`, `new`, or `class` is a complete defense.

## 8. ParserContext and template expressions: an easily confused boundary

SpEL can be used as a **pure expression** or a **template expression** embedded in text. Example using the parser with `ParserContext.TEMPLATE_EXPRESSION`:

~~~java
import org.springframework.expression.Expression;
import org.springframework.expression.common.TemplateParserContext;
import org.springframework.expression.spel.standard.SpelExpressionParser;

SpelExpressionParser parser = new SpelExpressionParser();
Expression template = parser.parseExpression(
    "Hello #{#displayName}",
    new TemplateParserContext()
);
~~~

With the standard template parser context, `#{...}` identifies the **SpEL segment to evaluate**, while text outside the delimiters is literal. But if the **entire template source** comes from the user, the user can influence where delimiters are placed and the expression content.

Appropriate design:

~~~java
// Fixed template.
Expression template = parser.parseExpression(
    "Hello #{#displayName}",
    new TemplateParserContext()
);

EvaluationContext context =
    SimpleEvaluationContext.forReadOnlyDataBinding().build();
context.setVariable("displayName", validatedName);

String output = template.getValue(context, String.class);
~~~

Here the user's name is a **variable value**, not re-parsed for `#{...}`. If `validatedName` contains a string resembling template syntax, it remains data when inserted via the variable during this evaluation.

### Do not concatenate template sources from requests

~~~java
// WRONG if rawDisplayName is client-controlled.
String templateText = "Hello " + rawDisplayName;
Expression template = parser.parseExpression(
    templateText,
    new TemplateParserContext()
);
~~~

If a value contains template syntax recognized by the evaluator, data can be promoted to an expression. This differs from a fixed expression referencing `#displayName`.

**Note:** the default `#{...}` delimiter of SpEL template context is not identical to every template expression across all systems. Thymeleaf, JSP EL, Spring Security, and integrations have different syntaxes/evaluation paths; inspect the exact evaluation sink.

## 9. @Value and Spring configuration: when must it be treated as code source?

In Spring, the `@Value` annotation can use a **placeholder** or **SpEL**:

~~~java
@Value("#{2 * 3}")
private int computed;

@Value("some-literal")
private String plainText;
~~~

There is also configuration via **property placeholders**:

~~~java
@Value("${app.display-name:Default Application}")
private String applicationName;
~~~

Here `${app.display-name:Default Application}` is Spring property placeholder syntax, **not the `#{...}` SpEL expression itself**. Distinguish property resolution from expression evaluation, noting that some integrations process multiple stages and exact configuration details can vary across Spring versions.

In real applications:

- `@Value("#{...}")` can be evaluated when Spring creates/configures beans, depending on where the annotation is processed.
- A config string containing expression-like content is **not by default** parsed as SpEL in every API; risk arises in **code paths that turn strings into expression sources**.
- If the system allows tenants/admins to edit configs used as SpEL source, that is a code-selection/expression-injection surface requiring its own permission model.
- HTTP input should not be fed directly into creating/evaluating expression configuration.
- Do not use string substitution in `@Value` templates to assemble arbitrary class names, bean names, or property paths from users.

Choose **clearly schema-typed configuration** (enum, boolean, integer, list of valid choices) instead of storing raw SpEL strings when business logic only needs a value.

## 10. @PreAuthorize and security expressions: do not mix syntax with data

Spring Security can use SpEL or method-security expressions for annotations such as `@PreAuthorize`:

~~~java
@PreAuthorize("hasAuthority('REPORT_EXPORT')")
public byte[] exportReport(String reportId) {
    // Implementation must check permission on reportId itself if policy requires.
    return service.export(reportId);
}
~~~

The expression in the annotation is written **statically in source code**, so the client does not directly choose the expression source in this example. If security expression references provided by the framework such as `authentication`, `principal`, or method parameters are used, results also depend on security configuration.

### Distinguishing capability checks from object authorization

Someone holding the `REPORT_EXPORT` authority does not necessarily have permission to export **every report ID**:

~~~java
@PreAuthorize(
    "hasAuthority('REPORT_EXPORT') and " +
    "@reportAccess.canExport(authentication, #reportId)"
)
public byte[] exportReport(String reportId) {
    return service.export(reportId);
}
~~~

The example assumes Spring Security method security is enabled, the `reportAccess` bean is available to the expression handler, and `canExport` checks resource/tenant on the backend. This is a **fixed expression** written by the developer; `#reportId` is method argument data, not client-generated SpEL source.

Do not build annotations/security expressions by concatenating `reportId` from the request into a string and parsing it in a custom authorization evaluator. Do not assume a valid expression allows a user to load any bean or read any property. If a project uses admin-configured dynamic permission rules, dedicated boundaries and an approval workflow are required.

## 11. BeanResolver, type access, and root object: limiting the execution surface

In a powerful evaluation context, expressions can access properties and call methods; some contexts are configured with a `BeanResolver` to reference beans. These privileges must be viewed as **execution capabilities** rather than string formatting utilities.

~~~java
// Illustrates a context whose root is an object with broad privileges.
StandardEvaluationContext ctx =
    new StandardEvaluationContext(applicationService);
~~~

If `applicationService` has public methods manipulating files, databases, or accounts, a capable expression evaluator can open access paths not intended for users. Measures to reduce the surface:

1. **Do not pass sensitive root objects.** Switch to a DTO containing only approved fields.
2. **Use SimpleEvaluationContext** suited to data binding needs if the application needs simple expressions.
3. **Do not install a BeanResolver** if the feature does not use bean references.
4. **Do not enable arbitrary method invocation** if only property comparison is required.
5. **Do not use StandardEvaluationContext** for client-written raw expressions; separate context privileges from request privileges.
6. **Restrict type/package resolution and property access** when expressions are trusted yet need relative sandboxing; verify with version-specific tests.

Even a restricted context may still need protection for **CPU, evaluation time, and data access count**. Relying only on a list of disabled APIs without bounding data sources and resources is not a comprehensive design.

## 12. String concatenation into expressions: "escaping quotes" is not binding

A common flaw appears when developers want to compare against a request-supplied name:

~~~java
// WRONG: rawName becomes part of the SpEL source.
String source = "name == '" + rawName + "'";
Expression expression = parser.parseExpression(source);
~~~

With valid data like `O'Neil`, a single-quoted literal can already cause parse errors if unescaped. A string looking like an expression can make the parser misinterpret the original intent.

**Manually escaping quotes is not the preferred solution** because:

- You must know the exact literal grammar of the SpEL version, including template contexts and decoding steps.
- Multiple parser layers may exist; data escaped for one context is unsafe in another.
- Property, method, or type names are not string literals; literal escaping does not protect them.
- If a utility library decodes or re-parses later, prior escaping can be undone.
- Escaping does not enforce permissions on the root object or methods the expression can invoke.

The solution is **fixed expressions and variable values**:

~~~java
Expression expression =
    parser.parseExpression("name == #requestedName");

EvaluationContext context =
    SimpleEvaluationContext.forReadOnlyDataBinding().build();
context.setVariable("requestedName", rawName);

Boolean found =
    expression.getValue(context, approvedCustomerView, Boolean.class);
~~~

If the logic is only simple string comparison, **not using SpEL** is even easier to review:

~~~java
boolean found =
    java.util.Objects.equals(
        approvedCustomerView.getName(),
        rawName
    );
~~~

Principle: **only use an expression evaluator when an expression language is genuinely required**, and do not promote data to syntax just to save a few lines of code.

## 13. Why blacklists and regex do not solve SpEL injection

Suppose an API allows users to submit raw expressions, and the backend strips a few tokens:

~~~java
// WRONG: illustrative blacklist check.
if (rawExpression.contains("T(") ||
    rawExpression.contains("new ") ||
    rawExpression.contains("@")) {
    throw new IllegalArgumentException("Rejected");
}
Expression expression = parser.parseExpression(rawExpression);
~~~

Problems:

1. SpEL is a real language: many expressions **without the blocked keywords** still alter logic.
2. Strings can undergo JSON/URL decoding, Unicode escapes, normalization, template parsing, or other data sources before evaluation.
3. A token has different meanings across expression strings, template expressions, property references, and method invocations.
4. Spring versions and extensions/custom resolvers may support additional syntax or functions.
5. Blacklists do not address permissions on the root object, methods, beans, types, or result data.

A regex allowing only letters, digits, or dots does not prove safety either: a **syntactically valid property path** can still point to a sensitive object. You need a **semantic allowlist**, not merely string representation checks.

A regex can act as **secondary validation** for a business alias like `status`, but should not be used to justify `parseExpression(userString)`.

## 14. If users need dynamic filtering: use a restricted DSL

Many applications adopt SpEL because they want to accept a flexible "filter expression" from the client. In reality, the feature may only need:

~~~json
{
  "field": "status",
  "operator": "eq",
  "value": "active"
}
~~~

Instead of having the client send:

~~~json
{
  "expression": "status == 'active'"
}
~~~

create a small **domain-specific language (DSL)** with an explicit schema:

~~~text
field    ∈ {status, category, priority}
operator ∈ {eq, neq}
value    must match type and enum/range per field
~~~

Then the server handles it directly:

~~~java
public record FilterRequest(
    String field,
    String operator,
    String value
) {}

public final class SafeFilter {
    public static boolean matches(
            FilterRequest request,
            SafeItem item) {

        if (request == null || item == null) {
            throw new IllegalArgumentException("Missing filter or item");
        }
        if (request.field() == null ||
            request.operator() == null ||
            request.value() == null) {
            throw new IllegalArgumentException("Missing field");
        }

        String actual = switch (request.field()) {
            case "status" -> item.getStatus();
            case "category" -> item.getCategory();
            default -> throw new IllegalArgumentException(
                "Unsupported field"
            );
        };

        return switch (request.operator()) {
            case "eq" -> java.util.Objects.equals(
                actual, request.value()
            );
            case "neq" -> !java.util.Objects.equals(
                actual, request.value()
            );
            default -> throw new IllegalArgumentException(
                "Unsupported operator"
            );
        };
    }
}
~~~

`SafeItem` is a hypothetical system DTO with `getStatus()` and `getCategory()` getters. For production, add per-field enum/type validation, limit the number of filters, control AND/OR logic, and check permissions for viewable fields. The code example **does not need SpEL** because the business logic does not demand a full expression language.

### If multiple conditions are needed

Instead of free-form SpEL strings, define a clear JSON structure:

~~~json
{
  "all": [
    { "field": "status", "op": "eq", "value": "active" },
    { "field": "priority", "op": "gte", "value": 2 }
  ]
}
~~~

The server must limit AST depth, node count, fields, operators, types, and query cost; combine user filters with a mandatory **authorization scope**. You can compile the DSL into Java predicates, Criteria API, MongoDB filter builders, or **server-controlled** expressions. Do not construct SpEL source by concatenating raw JSON fields/operators to "translate" the DSL.

## 15. If selecting an expression is unavoidable: map exact keys to static expressions

A system might need 3 approved rules:

| Client key | Business meaning | Server-owned expression |
|---|---|---|
| `isActive` | Account is active | `active == true` |
| `hasScore` | Score meets threshold | `score >= #minimumScore` |
| `nameMatch` | Name equals requested string | `name == #requestedName` |

Do not do:

~~~java
// WRONG: the client chooses the expression source.
Expression selected = parser.parseExpression(request.getExpression());
~~~

Use exact mapping:

~~~java
import java.util.Map;
import org.springframework.expression.Expression;
import org.springframework.expression.spel.standard.SpelExpressionParser;

public final class ExpressionRegistry {
    private static final SpelExpressionParser PARSER =
        new SpelExpressionParser();

    private static final Map<String, Expression> APPROVED =
        Map.of(
            "isActive", PARSER.parseExpression("active == true"),
            "hasScore", PARSER.parseExpression(
                "score >= #minimumScore"
            ),
            "nameMatch", PARSER.parseExpression(
                "name == #requestedName"
            )
        );

    public static Expression select(String key) {
        if (key == null || !APPROVED.containsKey(key)) {
            throw new IllegalArgumentException("Unsupported rule");
        }
        return APPROVED.get(key);
    }
}
~~~

Expressions are parsed **from constant strings** when initializing the registry. Supplying values for `#minimumScore` or `#requestedName` must follow corresponding types/schemas and use a restricted evaluation context. If a user lacks permission to use the `hasScore` rule, the backend must check **authorization** in addition to the key existing in the map.

Do not take `request.rule` and concatenate `"." + request.field` into the expression, do not prepend a package prefix, and do not fall back to `parseExpression(request.rule)` if the key is not found.

## 16. Do not let clients choose the object graph for evaluation

Suppose the expression source is already fixed:

~~~text
name == #requestedName
~~~

Yet the code passes a huge entity as the root object:

~~~java
// Worth reviewing: service/entity may contain more data than the expression needs.
Expression expression = parser.parseExpression(
    "name == #requestedName"
);
Boolean result = expression.getValue(
    context,
    fullCustomerEntity,
    Boolean.class
);
~~~

If the expression is completely fixed as in this example, it does not by itself let the user browse other fields. However, designing an **overly broad root object** magnifies impact when expressions or frameworks change, when custom resolvers/methods exist, or if a bug allows selecting a different expression.

Prefer creating a small DTO:

~~~java
public final class CustomerNameView {
    private final String name;

    public CustomerNameView(String name) {
        this.name = name;
    }

    public String getName() {
        return name;
    }
}
~~~

Rules:

- Evaluate on data already **authorized** for reading.
- Include only truly necessary properties.
- Do not pass `ApplicationContext`, repositories, write-capable services, file handles, credentials, or request objects into the root unnecessarily.
- Do not turn raw HTTP objects into an `EvaluationContext` for user-selected expressions.
- If an expression needs to call a method, consider replacing it with a backend pure function with typed input/output.

**Context protection cannot replace permission checks**; a DTO containing correctly typed data from another tenant is still an authorization leak.

## 17. Type resolution, property access, assignment, and side effects

SpEL has syntax for property references, method invocations, type references, and other operations depending on context. In some cases, expressions can also assign values to properties or affect object state if the evaluator and accessors allow it.

### Risks to evaluate

| Capability | Example surface | Risk mitigation |
|---|---|---|
| Property traversal | Reading nested properties on root object | Small DTO, restricted accessors |
| Method invocation | Calling public methods with side effects | Disable if unneeded; factory/pure data API |
| Type reference | Referencing types at runtime | Restricted context, static expressions |
| Constructor | Instantiating objects during evaluation | Do not let user expressions choose constructors |
| Bean access | Referencing beans if BeanResolver is present | Do not configure unless needed |
| Assignment | Modifying properties/variables if context allows | Read-only context, immutable DTO |
| Collection/projection | Iterating over many large elements | Input and complexity limits |
| Expression chaining | Accessing multiple object layers | Bound object graph and AST |

Technical controls that can be customized:

- Server-defined PropertyAccessors and MethodResolvers.
- Policy-driven TypeLocator/constructor resolvers.
- BeanResolver only if trusted expressions require beans.
- Read-only data binding mode when only property reads are needed.
- Do not expose extension functions or root objects capable of I/O.

However, **do not try to turn StandardEvaluationContext into a general sandbox for raw SpEL from the internet** simply by disabling a few resolvers. Even a read-only expression can consume excessive resources or access unauthorized properties if the data model is too broad. The easier-to-verify solution is usually **not accepting raw SpEL from clients**.

## 18. Spring Data, Security, Integration, and templates: inspect the exact sink

Across the Spring ecosystem, SpEL is integrated by frameworks in different ways. In some places expressions are declared in source code, in others configuration is loaded from files/databases, and in others values are merely interpolated into a query or template.

Examples of places to review:

| Component | Possibility of SpEL | Question to ask |
|---|---|---|
| Spring Core `SpelExpressionParser` | Parses a source string | Where does the source string come from, and what does the context allow? |
| Spring `@Value` | Expression configuration in bean definitions | Who can edit config, and when is it evaluated? |
| Spring Security `@PreAuthorize` | Declared authorization expression | Is the expression fixed and does it check the resource? |
| Spring Data | Some query mechanisms support expressions | Which part is expression source, and which is only a bound parameter? |
| Spring Integration | Some routers/filters/transformers use expressions | Are user-created rules loaded and what privileges does the context have? |
| Template/email/report subsystem | May use SpEL or another language | Is the template source trusted? Which delimiters are parsed? |

**Do not conclude that every place with `#{...}` is the same sink.** One library may treat those characters as literals, another evaluates SpEL, or only evaluates under specific configuration. You must trace the code path from **data source** to the **actual parser**.

### A Spring Data distinction to note

A repository query can use parameter binding with the driver/ORM to pass values. That is a **query-layer capability**, distinct from whether the framework supports SpEL to compute part of an expression. Do not:

1. Build SQL/HQL query text by concatenating input.
2. Build SpEL source by concatenating input and letting it generate query text.
3. Let clients choose arbitrary property names, entities, or method expressions.

If the feature is searching data, prefer builders/parameter binding and database authorization. SpEL variables do not turn a dynamic SQL string into a prepared statement; those are **two different boundaries**.

## 19. Output encoding and SpEL injection are two separate issues

Suppose a fixed SpEL template produces a display string:

~~~java
Expression template = parser.parseExpression(
    "Welcome #{#displayName}",
    new TemplateParserContext()
);
String message = template.getValue(context, String.class);
~~~

The `#displayName` variable is passed as a value so it does not alter SpEL syntax. However, `message` may contain characters like `<`, `>`, `&` from input; if the frontend later inserts the string into unencoded **HTML markup**, XSS risk remains.

| Boundary | Defense |
|---|---|
| Data → SpEL evaluator | Fixed expression + variable binding |
| Result → HTML text | HTML output encoding or DOM text APIs |
| Result → HTML attribute | Attribute-appropriate encoding and quoting |
| Result → SQL | SQL parameter binding |
| Result → OS process | Argument list + option/permission policy |
| Result → LLM/agent | Data does not become instruction; tool permissions in backend |

Do not use HTML encoding to prevent SpEL injection: HTML entities and SpEL syntax are different. Conversely, SpEL variable binding does not automatically HTML-encode output.

## 20. Second-order SpEL injection: stored data later becoming an expression

A system may store "condition names," "filters," or "email templates" in a database:

~~~json
{
  "ruleId": "weekly-active-customers",
  "filter": "active",
  "message": "Hello"
}
~~~

At write time, fields may be saved completely safely using a prepared SQL statement. Yet a job running later might write:

~~~java
// WRONG: expressionSource retrieved from database does not become trusted.
String expressionSource = persistedRule.getFilter();
Expression expression =
    new SpelExpressionParser().parseExpression(expressionSource);
Object result = expression.getValue(context, customer);
~~~

This is **second-order SpEL injection / unsafe expression evaluation**: the vulnerability manifests when data is **read back** and passed to the parser, not necessarily when stored.

Solution:

~~~java
// Rule stores a business alias, not arbitrary SpEL source.
String ruleKey = persistedRule.getRuleKey();
Expression expression = ExpressionRegistry.select(ruleKey);

// Context contains only data the job is authorized to process.
EvaluationContext context =
    SimpleEvaluationContext.forReadOnlyDataBinding().build();
context.setVariable("requestedName", validatedStoredName);

Boolean accepted =
    expression.getValue(context, authorizedCustomerView, Boolean.class);
~~~

The job must verify:

1. The rule key belongs to the **current** allowlist; old configs may hold revoked aliases.
2. The user/tenant owning the job still has permission to use the rule and access the data at **execution time**.
3. Data values still match the schema; do not assume the database only holds inputs from the latest API.
4. Template expression sources, if needed, are chosen from approved templates, not pre-stored user strings.
5. There is no fallback from a failed rule lookup to `parseExpression(rawStoredRule)`.

## 21. Canonicalization: validate after parsing, do not elevate trust

An HTTP request, JSON, or file can represent the same characters in multiple ways. For example:

~~~json
{
  "displayName": "O\u0027Neil"
}
~~~

After JSON parsing, `displayName` becomes the string `O'Neil`. If a check inspects raw JSON looking for literal quotes before parsing, the result can differ from the value actually passed to the expression evaluator.

Rules:

1. Parse strictly per protocol; identify the **post-parse value** the application uses.
2. Validate type `string`, enum, length, number, boolean, and nested objects per contract.
3. Do not decode a second time after validation unless protocol design requires it and rules are controlled.
4. Do not strip/escape meaningful characters just to feel safe; bind them as values.
5. For business aliases, canonicalization must follow clear rules and **never turn an alias into an expression source**.
6. If data from XML, queues, CSV, or databases later feeds into SpEL, treat it as still untrusted.

For instance, the string `"1 + 2"` can be a **valid display name** and need not be banned. The problem happens when the application calls `parseExpression` on it, not because the `+` character exists.

## 22. Controlling resources and expression complexity

Even an expression unable to call sensitive methods can consume CPU or memory if permitted to iterate many elements, perform indirect loops, or traverse a large object graph. Parsing/evaluating expressions on a request hot path can also increase latency and create heavy load under concurrent requests.

Considerations:

- **Limit the number of allowed expressions:** a registry containing a few tested expressions is far easier to control than a full language.
- **Limit inputs:** string length, collection element count, DTO size, depth, and rules per request.
- **Limit outputs:** do not allow results to be huge object sets or entire sensitive entities.
- **Cache fixed parsed expressions:** avoid repeatedly parsing unchanging sources; the cache is not a place to store raw user expressions.
- **Do not enable high-privilege features** such as method/constructor/bean access when unneeded.
- **Time and resource limits:** an HTTP-layer timeout does not necessarily stop every computation inside a thread; when running complex config logic, consider isolated workers, enforceable deadlines, and quotas.
- **Cost testing:** large inputs or deeply nested collections can slow down expressions even without command injection.

### SpEL compilation is not a security mechanism

Some Spring versions support an expression compilation mode to optimize performance in compatible cases. **Compilation does not make an untrusted expression safe.** Expression source and context permissions must still be controlled. Do not cite compiled/cached status as evidence of parameterization.

### Reusing parsed expressions vs. reusing evaluation contexts

An `Expression` created from a **fixed source** can be retained for reuse if the API and usage permit. Conversely, a mutable `EvaluationContext` storing per-request variables/root objects should not be arbitrarily shared across tenants/users or threads. If a context is improperly reused, values from one request can leak into another even without expression injection.

## 23. Automated testing: values must not be re-parsed

JUnit 5 example testing `SafeCustomerMatcher` from section 5. Assumes classes are declared in the same test module or properly imported.

~~~java
import static org.junit.jupiter.api.Assertions.*;
import org.junit.jupiter.api.Test;

class SafeCustomerMatcherTest {
    private final SafeCustomerMatcher matcher =
        new SafeCustomerMatcher();

    @Test
    void ordinaryNameMatches() {
        var view =
            new SafeCustomerMatcher.CustomerView("alice");
        assertTrue(matcher.matches(view, "alice"));
    }

    @Test
    void apostropheRemainsLiteralData() {
        var view =
            new SafeCustomerMatcher.CustomerView("O'Neil");
        assertTrue(matcher.matches(view, "O'Neil"));
    }

    @Test
    void expressionLookingInputDoesNotBecomeAnExpression() {
        var view =
            new SafeCustomerMatcher.CustomerView("alice");

        assertFalse(matcher.matches(view, "1 + 2"));
        assertFalse(
            matcher.matches(view, "name == 'alice'")
        );
    }

    @Test
    void expressionLookingTextCanStillBeLegitimateName() {
        var view =
            new SafeCustomerMatcher.CustomerView("1 + 2");
        assertTrue(matcher.matches(view, "1 + 2"));
    }

    @Test
    void nullAndOversizedInputAreRejected() {
        var view =
            new SafeCustomerMatcher.CustomerView("alice");

        assertThrows(
            IllegalArgumentException.class,
            () -> matcher.matches(view, null)
        );
        assertThrows(
            IllegalArgumentException.class,
            () -> matcher.matches(view, "x".repeat(101))
        );
    }
}
~~~

These tests prove the **fixed expression only compares literal values** per the designed API. They do not prove the rest of the system lacks `parseExpression(userInput)` in another endpoint, job, or framework. Integration tests at source-to-sink boundaries are still required.

### Testing rule aliases and absence of fallback

~~~java
import static org.junit.jupiter.api.Assertions.*;
import org.junit.jupiter.api.Test;

class ExpressionRegistryTest {
    @Test
    void knownAliasResolvesToReviewedExpression() {
        assertNotNull(ExpressionRegistry.select("nameMatch"));
        assertNotNull(ExpressionRegistry.select("isActive"));
    }

    @Test
    void arbitraryExpressionIsNotAcceptedAsAlias() {
        assertThrows(
            IllegalArgumentException.class,
            () -> ExpressionRegistry.select("1 + 2")
        );
    }

    @Test
    void anUnknownRuleNeverFallsBackToParsing() {
        assertThrows(
            IllegalArgumentException.class,
            () -> ExpressionRegistry.select(
                "T(java.lang.Math).abs(-7)"
            )
        );
    }

    @Test
    void nullAndCaseVariantsAreNotSilentlyAllowed() {
        assertThrows(
            IllegalArgumentException.class,
            () -> ExpressionRegistry.select(null)
        );
        assertThrows(
            IllegalArgumentException.class,
            () -> ExpressionRegistry.select("NAMEMATCH")
        );
    }
}
~~~

In these unit tests, the string `T(java.lang.Math).abs(-7)` is a **benign example checking that expression-looking text is not treated as a rule alias**. There is no need to run harmful payloads or touch production systems.

### Negative test for SimpleEvaluationContext capabilities

If a project sets a standard that contexts used for user-facing filters must not resolve type references, a **capability** test can be written:

~~~java
import static org.junit.jupiter.api.Assertions.*;
import org.junit.jupiter.api.Test;
import org.springframework.expression.EvaluationException;
import org.springframework.expression.Expression;
import org.springframework.expression.spel.standard.SpelExpressionParser;
import org.springframework.expression.spel.support.SimpleEvaluationContext;

class EvaluationContextCapabilityTest {
    @Test
    void simpleReadOnlyContextRejectsTypeReference() {
        Expression expression =
            new SpelExpressionParser().parseExpression(
                "T(java.lang.Math).abs(-7)"
            );

        var ctx =
            SimpleEvaluationContext.forReadOnlyDataBinding().build();

        assertThrows(
            EvaluationException.class,
            () -> expression.getValue(ctx)
        );
    }
}
~~~

This test evaluates **one specific property** of the context in the current Spring version. It does not mean choosing `SimpleEvaluationContext` alone makes it safe to accept and execute arbitrary user expressions. The main principle remains preventing untrusted sources from determining the expression source.

## 24. SpEL injection and authorization test matrix

| Scenario | Value or path | Expected outcome |
|---|---|---|
| Normal comparison | `requestedName = "alice"` | Matches only the corresponding name |
| Name with apostrophe | `O'Neil` | No parse error, still compared literally |
| Expression-looking string | `1 + 2` | Not evaluated as addition |
| Predicate-looking string | `name == 'alice'` | Does not alter source/logic |
| Nonexistent alias | `rule="custom"` | Rejected, does not parse raw rule |
| Alias matching SpEL syntax | `rule="T(...)"` | Rejected as unknown alias |
| User submits type expression | Data field contains `T(...)` | No type resolution capability from value |
| User submits template delimiter | `displayName` contains `#{...}` | Remains string, not parsed a second time |
| Root object with many fields | Contains secret/PII fields | Evaluator receives only authorized DTO |
| Bean reference | Out-of-list expression tries to reference bean | Not passed to evaluator |
| Method with side effects | Handler has file/DB write method | Cannot be invoked via user expression |
| JSON escape | `O\u0027Neil` | Parsed then bound literally |
| Wrong type | Object/array instead of string | Rejected by schema |
| Unusually long input | String exceeds limit | Rejected before evaluation |
| Boolean string | `"false"` instead of boolean | Schema handles strict type, no implicit truthiness |
| Different tenant | Same name, different tenant | Does not evaluate/read unauthorized resource |
| Privileged rule | Valid alias but user lacks capability | Rejected before execution |
| Spring Security | `reportId` belongs to another tenant | Authorization check fails |
| Stored config | DB string reused in job | Revalidated, rule selected from registry |
| Custom plugin/context | Custom method/property resolver enabled | Only reviewed capabilities exposed |
| Concurrent requests | Different values on shared service | No variable cross-contamination between users |
| HTML output | Name contains HTML markup | Appropriate output encoding |
| Large data | Collection/root has many elements | Quotas/data bounds enforced |

### Core invariants to assert

1. **The expression source does not depend on requests, stored data, or AI model output.**
2. Client variables are passed only as **values** through context APIs, never via string interpolation into source.
3. **Rules are selected from an exact allowlist**; no fallback to a parser accepting arbitrary text.
4. **EvaluationContext holds minimal privileges**, exposing no unnecessary services/databases/beans.
5. **Authorization is checked independently**, before retrieving sensitive data or running privileged actions.
6. Output is protected per downstream sink; SpEL binding does not automatically prevent XSS, SQL, or shell injection.

## 25. Integration testing where Spring evaluates expressions automatically

SpEL can be evaluated indirectly by the framework. Parser unit tests alone do not prove requests take the right path. Check these locations depending on your stack:

**Spring Security:** create a fixture with two tenants, one user with read permission, one with export permission, and a report belonging to another tenant. Verify `@PreAuthorize` or permission evaluators do not grant access just because `reportId` is validly formatted. Do not assert HTTP status codes alone: inspect which records/fields are read or exported.

**Spring `@Value` and configuration:** if part of configuration comes from a database/config service, identify which strings are literals, which are evaluated by Spring as SpEL, and who can modify configs. Verify bad configs cannot load types/beans or run unapproved expressions.

**Spring Data:** ensure search parameters go through ORM/database binding; if SpEL is used in query definitions, the expression source must reside in trusted code and never assemble raw user input into HQL/SQL text after evaluation.

**Templates/reports/emails:** if templates are admin-managed, distinguish accounts permitted to edit template sources from users entering content only. Test that user names containing `#{...}`-like strings are not re-evaluated by the parser, and that HTML output is encoded.

**Scheduled jobs:** stored rule IDs/configs must be rechecked against the allowlist and current permissions before running. Test cases where rules are disabled, roles revoked, and datasets transferred across tenants.

For components using distinct expression syntax or different versions, do not copy SpEL parser tests verbatim and assume identical capabilities. Verify which evaluator the framework actually calls, and with which context/root.

## 26. Investigation and operational observability

When SpEL injection is suspected:

1. Identify the **source** of the parsed string: HTTP body, query string, header, database, queue, log, config, template, or output from another component.
2. Locate the **sink** calling `parseExpression`, `Expression.getValue`, template evaluators, or framework expression features.
3. Check whether code concatenates `"..." + untrustedValue + "..."`, uses string formatting, or performs replacements before parsing.
4. Identify the evaluation context: `StandardEvaluationContext`, `SimpleEvaluationContext`, root object, variables, property/method/type resolvers, and BeanResolver.
5. Inspect process privileges and resources reachable from the object graph or beans.
6. Check how expressions are evaluated in background jobs, during retries, and when cached.
7. Assess actual impact: which records are read/written, which services are invoked, what output is emitted; do not rely solely on SpEL parser errors.

### Logging

Record correlation ID, endpoint/job, **rule alias**, rule version, policy, allowlist hit/miss outcome, error category, evaluation duration, and affected record count. Avoid logging raw user expressions, personal data, credentials, or full object graphs. If logging is needed for investigation, use audited access controls and mask sensitive data.

Never return raw stack traces, bean names, internal class names, filesystem paths, or security expressions to clients. Unknown alias errors should return short, stable API messages.

### When an untrusted source is found being parsed

The top priority is to **cut the data path to the parser**: switch to schema-backed aliases/DSLs or static expressions and variables. Then review other contexts sharing the same configuration, investigate whether abuse occurred, restrict runtime privileges, and add regression tests. Deploying a temporary blacklist does not fix the root cause of a broken boundary.

## 27. Common mistakes and fixes

| Mistake | Problem | Fix |
|---|---|---|
| `parseExpression(request.expression)` | Client dictates SpEL AST | Do not accept raw expressions; use aliases/DSL |
| `parseExpression("name=='" + x + "'")` | Data concatenated into source | `name == #requestedName` + `setVariable` |
| Blocking a few characters/keywords | Does not cover grammar and context | Fix source, validate values |
| Treating `SimpleEvaluationContext` as a general sandbox | Still reads/computes per config | Expression allowlist + restricted context |
| Treating `StandardEvaluationContext` as string-only | May expose method/type/bean capabilities | Do not use with raw user expressions |
| Letting input choose property path | Syntactically valid paths can still read sensitive fields | Field allowlist or typed DTO |
| Passing `ApplicationContext` as root | Exposes high-privilege objects | Minimal root DTO |
| Letting users choose `BeanResolver` or type resolver | Expands reachable code area | Server-controlled resolvers limited to need |
| Using `@PreAuthorize` with role checks only | Does not protect object/resource ID | Check tenant/owner/ACL separately |
| Using SpEL binding then concatenating result into SQL | SQL can still be injected | Prepared SQL/ORM parameter binding |
| Using fixed template with raw HTML output | XSS at downstream sink | Contextual output encoding |
| Trusting rules loaded from database | Second-order injection | Revalidate alias, do not parse stored source |
| Adding fallback on unknown alias | Re-opens arbitrary expression execution | Fail closed |
| Checking only HTTP 200/400 | Resources may have been read or side effects triggered | Assert actual data and actions |
| Sharing mutable context across requests | Cross-contaminates data/variables | Per-invocation context or proper scope |

## 28. SpEL injection code review checklist

1. Are there endpoints/jobs accepting strings named `expression`, `formula`, `condition`, `rule`, `template`, or `filter`?
2. Does that string reach `SpelExpressionParser.parseExpression` or an equivalent evaluator?
3. Is the expression source a code-reviewed constant/registry entry, or concatenated from input?
4. When data participates in an expression, are variables passed via `EvaluationContext` rather than string replacement?
5. Does the schema reject objects/arrays/nulls when a field requires a string?
6. Are there exact allowlists for rule keys, fields, operators, and template IDs?
7. Do unknown aliases **fail closed**, or do they fall back to the raw parser?
8. Does the root object contain secrets, repositories, services, or unauthorized readable fields?
9. Does the evaluation context enable unnecessary type/method/constructor/bean access?
10. Is `StandardEvaluationContext` used with untrusted sources? If so, why has the design not been migrated?
11. Is `SimpleEvaluationContext` appropriate for the feature and covered by capability-restriction tests?
12. Are there expression references in `@Value`, Spring Security, Spring Data, Integration, or template frameworks? What is the exact data flow?
13. Does authorization check action/resource/tenant independently of expression results?
14. Are expression/templating sources loaded from a database or queue and evaluated a second time?
15. Are there URL/JSON/XML decode or canonicalization steps after validation?
16. Does expression output flow into SQL, shell, HTML, or LLMs without context-specific protection?
17. Are root size, rule count, execution time, and evaluation complexity bounded?
18. Are there tests for names with quotes, SpEL-like strings, unknown aliases, tenant permissions, and revoked rules?
19. Do logging/error handling avoid leaking bean/classpath/secret internals?
20. Do code and configuration clearly separate who may edit **expression sources** from who may only supply **variable values**?

## 29. Scenario exercise: customer filter for a multi-tenant system

A Spring Boot application lets staff search accounts in the **current tenant**, using several published filters:

~~~json
{
  "rule": "nameMatch",
  "value": "O'Neil"
}
~~~

Policy:

- Staff must be authenticated and belong to an active tenant.
- Users may only search accounts they are authorized to read.
- Valid rules are `nameMatch`, `isActive`, and `minScore`; each rule has its own schema/data type.
- No API accepts raw SpEL `expression`, class names, bean names, or property paths outside the allowlist.
- For `nameMatch`, data is compared literally, including single quotes and SpEL-like strings.
- For higher-privilege reports or exports, rule results must not replace permission checks.

### Practice tasks

1. Design a request DTO with a `rule` enum/alias and `value` validated per rule. Reject unknown fields.
2. Write an exact-key registry mapping to fixed expressions or Java predicates. Explain when **SpEL is unnecessary**.
3. If using SpEL, create `SimpleEvaluationContext.forReadOnlyDataBinding()`, a small root DTO, and `#requestedName`, `#minimumScore` variables.
4. Never call `parseExpression` on request input; never concatenate `value` into an expression string.
5. Derive `tenantId` from the verified session/membership, filtering data at the query layer with authorization scope **before** evaluating rules.
6. Test `O'Neil`, `1 + 2`, predicate-like strings, `rule="T(java.lang.Math).abs(-7)"`, null, objects, oversized input, and wrong types.
7. Use a two-tenant fixture with identical user names; verify zero cross-tenant results even when rules match.
8. Build a job running stored rules; when permissions are revoked or rules disabled, the job must reject rather than fall back to raw expressions.
9. Assuming results render in HTML: explain why output encoding is still needed despite proper variable binding.
10. Propose how to record metrics/traces without logging personal data or untrusted expression sources.

### Evaluation criteria

A satisfactory solution must identify:

- Which part is the **expression source** and why it is trusted.
- Which part is the **variable value** and how it is schema-validated.
- Capabilities of the **evaluation context** and root object.
- **Authorization** for tenant, action, and resource.
- Regression tests ensuring inputs containing SpEL syntax remain data and cause no out-of-scope execution.

## 30. Self-check questions

1. What is SpEL? Why is it not just a string-searching language?
2. What is dangerous about calling `parseExpression(req.body.expression)`?
3. Distinguish `parseExpression("name == #value")` from `parseExpression("name == '" + value + "'")`.
4. Which capabilities differ between `SimpleEvaluationContext` and `StandardEvaluationContext`?
5. Does `SimpleEvaluationContext` make it safe to accept any raw expression from the Internet?
6. Why are `BeanResolver` and service-laden root objects surfaces that must be restricted?
7. How can type references and constructor syntax matter when examining trust boundaries?
8. When can Java predicates replace SpEL?
9. Why does checking alphanumeric characters in a property name not replace a field allowlist?
10. Does `@Value` always evaluate every configuration string as SpEL?
11. In `@PreAuthorize`, why is checking a role insufficient for authorizing a specific report ID?
12. How does a template parser differ from a pure expression parser, and how should `#{...}` inputs be handled?
13. Is a rule saved using a SQL prepared statement automatically safe when later passed to a SpEL parser?
14. If `#displayName` is safely bound, why does HTML output still require encoding?
15. Is compiling/caching expressions a mechanism that prevents injection?
16. Why can a mutable `EvaluationContext` shared across multiple requests cause bugs?
17. What tests prove a string `1 + 2` is not evaluated as an expression?
18. How do you detect when a framework evaluates expressions even if code does not call `parseExpression` directly?
19. If a system genuinely needs an admin-configurable rule engine, how should roles and sandboxing be separated?
20. What evidence suffices to conclude that data, expression sources, contexts, and authorization are controlled end to end?

## Conclusion

**SpEL injection** occurs when untrusted data is granted power over the **source of an expression** that Spring parses and evaluates. The strongest defense is **not accepting raw SpEL from clients**, favoring typed logic or a restricted DSL; when SpEL is needed, select expressions from code or an approved registry and pass values via `#variables` through a constrained evaluation context. **`StandardEvaluationContext`** can provide more capabilities than necessary; **`SimpleEvaluationContext`** narrows the surface but does not replace a source allowlist, data scoping, and authorization. Everywhere data flows next—databases, HTML, shells, other templates, or agents—it must be protected according to that context. Only by verifying **expression source, evaluator privileges, data permissions, and execution outcomes** can a system preserve the boundary between data and trusted code.
