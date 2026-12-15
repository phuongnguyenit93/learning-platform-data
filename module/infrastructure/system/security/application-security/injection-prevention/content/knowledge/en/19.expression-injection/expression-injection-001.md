# Expression Language injection: when data becomes an executed expression

## 1. What is Expression Language injection?

**Expression Language injection (EL injection)** occurs when an application places untrusted data into the **expression source** that an *expression engine* parses and evaluates. Instead of being used as a value, an external string can become operators, property accesses, method calls, type references, or other constructs supported by the expression language.

Expression Language (EL) appears across many technologies, especially in the Java ecosystem: **Jakarta Expression Language / Unified EL**, **Spring Expression Language (SpEL)**, **Object-Graph Navigation Language (OGNL)**, **MVEL**, as well as templating, validation, configuration, or rule engine features capable of evaluating expressions.

For example, a service intends to calculate a total value using a fixed formula, but lets the client decide the formula:

~~~java
// UNSAFE: input becomes the SpEL expression source.
String rawExpression = request.getParameter("formula");

ExpressionParser parser = new SpelExpressionParser();
Object result = parser.parseExpression(rawExpression)
                      .getValue(evaluationContext);
~~~

If the client sends a string like `7 * 7`, the engine can evaluate it to `49`. That shows **the data portion was evaluated as an expression**. Depending on how the parser and evaluation context are configured, which objects are exposed, and the engine version, the impact may simply be altering the result or more severe consequences such as data access, method invocation, or unintended operations.

In the safe approach, **the expression is defined by trusted code**, while user data is only passed in as variables:

~~~java
// Idea: fixed source, data bound into the context.
Expression expression =
    new SpelExpressionParser().parseExpression("#unitPrice * #quantity");

SimpleEvaluationContext context =
    SimpleEvaluationContext.forReadOnlyDataBinding().build();

context.setVariable("unitPrice", 12);
context.setVariable("quantity", 3);

Integer total = expression.getValue(context, Integer.class); // 36
~~~

In this example, the two variables receive **values** rather than containing expression source. `SimpleEvaluationContext` also has a narrower feature set than `StandardEvaluationContext`. That is useful as an additional defense layer, but it **does not make it safe to arbitrarily parse client-written expressions**.

This lesson belongs to the **Expression injection** chapter of the `SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION` module. The module studies vulnerabilities where untrusted data is interpreted as commands, queries, or execution syntax: SQL/NoSQL, OS commands, LDAP, XPath, templates, XSS, and prompt injection. In this lesson, the *sink* to protect is the **expression parser/evaluator**.

### Learning Objectives

1. Understand expression languages, expression sources, evaluation contexts, and the distinction between **value** and **syntax**.
2. Identify EL injection in SpEL, Jakarta EL, OGNL, MVEL, and systems using expression engines.
3. Distinguish EL injection from server-side template injection (SSTI), XSS, SQL injection, and business rule abuse.
4. Design fixed expressions, bind variables, and allowlist selection structures.
5. Understand the limits of input validation, output encoding, sandboxes, and evaluation contexts.
6. Test with benign expressions, verify access controls, and build regression tests.

## 2. What is Expression Language used for?

An expression engine helps an application compute or access data using a language more concise than application code. Features vary by engine and may include:

- Arithmetic, comparison, logical, and string concatenation operators.
- Accessing object properties and elements in collections or maps.
- Conditionals, default value selection, and ternary expressions.
- Calling methods, functions, or helpers permitted by the engine.
- Accessing variables in the context.
- Referencing types/classes, instantiating objects, or other extended capabilities in certain engines/configurations.

Example of a **developer-written expression**:

~~~text
#amount > 1000 and #customerTier == 'premium'
~~~

The syntax above merely illustrates one style of expression language; operators and variable access **differ by engine**. A legitimate purpose might be evaluating discount eligibility or display conditions. However, if the entire expression string comes from an HTTP request, the client is no longer just choosing the value of `amount` or `customerTier` — they can dictate the **evaluation grammar**.

### 2.1. Three components that must be distinguished

| Component | Meaning | Trusted source |
| --- | --- | --- |
| **Expression source** | The string/AST that the engine parses into expression instructions | Server code, reviewed policy, or restricted DSL |
| **Evaluation context** | Variables, objects, functions, property/method resolvers, type resolvers | Built according to the operation's permissions and schema |
| **Input values** | Numbers, strings, booleans, dates, lists, and data being computed | May be client-supplied, but must be validated/bound as data |

When a value enters the **expression source**, the boundary is broken. When a context holds overly powerful objects, the impact of any source injection flaw can increase significantly.

~~~mermaid
flowchart TD
    A["HTTP / file / webhook / DB / AI text"] --> B["Parse and validate input"]
    B --> C{"Where does the value go?"}
    C --> D["Variable values<br/>constrained type/schema"]
    C --> E["Expression source string<br/>concatenated or parsed directly"]
    F["Trusted expression source"] --> G["Expression parser"]
    E --> G
    G --> H["Expression evaluator"]
    D --> H
    I["Evaluation context / resolvers<br/>permissions and objects"] --> H
    H --> J["Result, resource, side effect"]
    K["Authorization / least privilege"] -.-> J
~~~

## 3. Short example: distinguishing data from expressions

Suppose a greeting generation feature takes a user's name. The safe version uses a fixed expression and a variable:

~~~java
import org.springframework.expression.Expression;
import org.springframework.expression.ExpressionParser;
import org.springframework.expression.spel.standard.SpelExpressionParser;
import org.springframework.expression.spel.support.SimpleEvaluationContext;

public final class GreetingExample {
    private static final ExpressionParser PARSER =
        new SpelExpressionParser();

    private static final Expression MESSAGE =
        PARSER.parseExpression("'Hello ' + #customerName");

    public static String greeting(String customerName) {
        if (customerName == null || customerName.length() > 120) {
            throw new IllegalArgumentException("Invalid customer name");
        }

        SimpleEvaluationContext context =
            SimpleEvaluationContext.forReadOnlyDataBinding().build();

        context.setVariable("customerName", customerName);
        return MESSAGE.getValue(context, String.class);
    }
}
~~~

If the name is `"7 * 7"` or `"T(java.lang.Math).abs(-7)"`, those characters remain only **the content of the `customerName` variable**. They are not fed into the parser as new source.

Conversely:

~~~java
// UNSAFE if the client controls customerName.
String source = "'Hello ' + " + customerName;
String greeting = parser.parseExpression(source).getValue(context, String.class);
~~~

Here the program builds the expression source from two concatenated parts. A user-entered string that is meant only as data is now treated as part of the expression. **You do not need a dangerous payload to understand the flaw:** you only need to identify the moment input is concatenated before calling `parseExpression`.

## 4. Distinguishing Expression Language technologies

Saying "EL" does not mean all frameworks use the same syntax or have the same execution privileges.

| Technology | Example role | Key considerations |
| --- | --- | --- |
| **Jakarta EL / Unified EL** | Expressions in views/components, property binding, Jakarta Faces/JSP pages | Distinguish `${...}` / `#{...}` by framework; variable/function/method resolvers |
| **Spring SpEL** | Expressions in configuration, conditions, security rules, integration | `ExpressionParser`, evaluation context, property/method/type access |
| **OGNL** | Object graph access; appears in some web frameworks such as Struts | Method/property access capabilities and where input is evaluated |
| **MVEL** | Rule expressions, data binding, expression evaluation | Parsing/compiling expressions from input and the exposed object model |
| **Template engines** | Jinja/Thymeleaf/FreeMarker/Twig... with expression syntax | SSTI can occur via template source or expression injection at the resolver |
| **Rule/config engines** | Job filters, routing, pricing conditions | Do users write "formulas" or only select rules from an allowed set? |

**Note:** `${...}` is used in certain Jakarta EL contexts; `#{...}` may be deferred/different syntax depending on the framework. SpEL uses `#{...}` in some **template/config contexts** such as Spring bean definitions, whereas `SpelExpressionParser.parseExpression` can accept an **expression body directly** like `#quantity * #unitPrice`. You cannot infer that the same source string will be interpreted identically across all frameworks.

### 4.1. Which parts belong to syntax, and which belong to data?

Example of a policy using SpEL:

~~~text
#amount >= 1000 and #region == 'APAC'
~~~

- `>=` and `and` are **operators** chosen by the developer.
- `#amount` and `#region` are **variable names** in the source.
- `1000` and `'APAC'` are fixed literal values belonging to the expression.
- Runtime values for `amount` or `region` must be passed via **context variables**, not concatenated into the source.

For complex policies, a **decision table, enum, or restricted JSON DSL** can be chosen instead of letting users enter full expressions.

## 5. How does EL injection differ from SSTI and XSS?

**SSTI** occurs when data enters a *template source* rendered on the server. A template engine may use an **expression language** internally, so SSTI can encompass evaluating untrusted expressions.

**EL injection** focuses directly on **expression evaluation**, which can happen **without an HTML template**: rule engines, configuration, security expressions, dynamic validation, workflow conditions, or a formula evaluation API.

**XSS**, on the other hand, occurs in the **browser's interpreter**, when data is rendered as unsafe HTML/JavaScript.

| Risk | Sink | Flawed design pattern | Primary mechanism |
| --- | --- | --- | --- |
| EL injection | Expression parser/evaluator | `parseExpression(userInput)` | Server-controlled source; separate variables |
| SSTI | Server-side template compiler | `from_string(userContent)` | Trusted templates, data context, isolated authoring |
| SQL injection | SQL parser | Concatenating input into `WHERE`/query text | Parameter binding, safe query builder |
| NoSQL injection | Filter/query parser | Accepting raw operators/expressions | Typed filter objects and allowlists |
| XPath injection | XPath parser | Concatenating user text into expression | Variable binding or restricted compiled AST |
| XSS | Browser HTML/JS interpreter | Rendering untrusted data as markup/script | Contextual output encoding, safe DOM |
| Prompt injection | LLM/agent interpretation | External data promoted into tool instructions | Tool authorization, provenance, action validation |

**HTML output encoding does not replace controlling the expression source.** If a string has already been evaluated by SpEL on the server, HTML encoding of the output happens **too late** to prevent EL injection. Conversely, a safely evaluated expression does not guarantee safe HTML output if it is subsequently placed into the DOM/`innerHTML` in the wrong context.

## 6. Indicators during code review

Notable signs to look for:

1. APIs/endpoints with parameters like `formula`, `condition`, `expression`, `rule`, or `predicate` passed directly into an expression engine.
2. Expression sources constructed via string concatenation, `String.format`, or template interpolation containing external values.
3. Data from a database, webhook, or config file being **evaluated as an expression** instead of a value.
4. An expression being **rendered/evaluated a second time**, especially after the output already contains external input.
5. Frameworks automatically parsing annotations, attributes, or string configurations built from a request.
6. An evaluation context passed the entire `request`, `applicationContext`, database session, security object, or helpers with side effects.
7. A "sandbox" variant configured to allow broad method/type access or using uncontrolled custom resolvers.
8. APIs allowing users to write conditions without limits on AST, depth, memory/time, or data permissions.

### 6.1. Check data provenance at every transformation point

~~~text
HTTP "condition"
  -> DTO validation
  -> stored in database as a string
  -> background worker reads it back
  -> expressionParser.parseExpression(condition)
  -> evaluator has access to tenant data
~~~

The fact that a string was stored via prepared SQL **does not protect the expression engine**. The data remains *untrusted input* at the next point of use. This is a form of **second-order expression injection**.

## 7. SpEL anti-pattern: accepting raw expressions from requests

~~~java
// Unsafe: example to identify the flaw, do not deploy with external input.
ExpressionParser parser = new SpelExpressionParser();
StandardEvaluationContext context = new StandardEvaluationContext(rootObject);

String source = request.getParameter("filter");
Boolean allowed = parser.parseExpression(source)
                        .getValue(context, Boolean.class);
~~~

This is a dangerous architecture because:

- `source` is language syntax, not a value for comparison.
- `StandardEvaluationContext` supports powerful SpEL features; configured objects/root/resolvers affect what the expression can do.
- A Boolean return value does not prove the expression is read-only or harmless.
- If the result is used to make an **authorization** decision, users may effectively be granted the ability to write their own authorization conditions.
- If the expression runs in a process with broad privileges, the impact also depends on the framework/runtime.

**Do not fix this merely by checking whether the expression contains `(`, `T(`, `@`, or certain keywords.** Denylists of syntax fragments are easily bypassed in complex DSLs and can block legitimate data.

### 7.1. Safer approach when the requirement is only field filtering

Instead of allowing an arbitrary SpEL string:

~~~json
{
  "filter": "#status == 'paid' and #total >= 100000"
}
~~~

The API should accept schema-defined data:

~~~json
{
  "status": "paid",
  "min_total_minor": 100000
}
~~~

The server can implement this using **if/else logic and a parameterized query API**:

~~~java
if (!ALLOWED_STATUSES.contains(filters.status())) {
    throw new IllegalArgumentException("Invalid status");
}
if (filters.minTotalMinor() < 0) {
    throw new IllegalArgumentException("Invalid minimum");
}

// Server controls the predicate and authorization.
return orderService.findOrders(
    authenticatedTenantId,
    filters.status(),
    filters.minTotalMinor()
);
~~~

This removes the need to parse EL from the request. A small rule can be implemented in plain code, which is easier to test and has a smaller attack surface.

## 8. Using fixed expressions and binding variables

When an expression engine is genuinely needed, the principle—similar to parameter binding in SQL—is to **keep the expression source fixed** and pass values separately.

### 8.1. SpEL example using SimpleEvaluationContext

~~~java
import org.springframework.expression.Expression;
import org.springframework.expression.ExpressionParser;
import org.springframework.expression.spel.standard.SpelExpressionParser;
import org.springframework.expression.spel.support.SimpleEvaluationContext;

public final class EligibilityRule {
    private static final ExpressionParser PARSER =
        new SpelExpressionParser();

    // Developer-approved expression, not received from HTTP.
    private static final Expression RULE =
        PARSER.parseExpression("#age >= 18 and #active == true");

    public static boolean isEligible(int age, boolean active) {
        if (age < 0 || age > 130) {
            throw new IllegalArgumentException("Invalid age");
        }

        SimpleEvaluationContext context =
            SimpleEvaluationContext.forReadOnlyDataBinding().build();
        context.setVariable("age", age);
        context.setVariable("active", active);

        Boolean result = RULE.getValue(context, Boolean.class);
        return Boolean.TRUE.equals(result);
    }
}
~~~

Key points:

- `RULE` is a literal created from **trusted code**.
- Input only changes the values of `#age` and `#active`.
- `SimpleEvaluationContext` is designed to restrict certain capabilities compared to `StandardEvaluationContext`, such as not supporting Java type references and constructors per Spring SpEL specifications; remaining capabilities depend on actual configuration.
- The function checks the age range for **business logic**, not to "escape" the expression.
- The sample itself is only a **business rule**. If used for real permission checks, an authenticated actor, resource scope, and server authorization policy are required.

**Warning:** do not use `SimpleEvaluationContext` as an excuse to let clients send raw expressions. This API does not on its own guarantee isolation of an arbitrary programming language; enabled accessors/method resolvers and objects placed in the context still require evaluation.

### 8.2. When choosing between multiple expressions

You can use an **allowlist of expression IDs** rather than passing expression text:

~~~java
private static final Map<String, String> RULES = Map.of(
    "adult_active", "#age >= 18 and #active == true",
    "senior_active", "#age >= 65 and #active == true"
);

String source = RULES.get(requestedRuleId);
if (source == null) {
    throw new IllegalArgumentException("Unsupported rule");
}

// Parse source defined by server code, bind variables separately.
Expression expression = parser.parseExpression(source);
~~~

In production, fixed expressions should be **pre-compiled/cached** and each rule tested, rather than unnecessarily re-parsing on every request. Selecting an ID must not bypass permissions: users may only use rules appropriate for their role/tenant.

## 9. Privileges and power of the EvaluationContext

An expression engine often does more than read scalar values. It may be permitted to access properties, maps, object methods, type resolvers, constructors, or custom functions, depending on the framework and context.

### 9.1. Why can the context amplify impact?

Suppose an expression context exposes:

~~~java
// Anti-pattern for untrusted expression sources.
context.setVariable("request", request);
context.setVariable("app", applicationContext);
context.setVariable("database", entityManager);
context.setVariable("config", configuration);
context.setVariable("currentUser", userEntity);
~~~

Feature-rich objects can link to services, resources, and secrets. If the expression source is controlled by an untrusted party, the object graph becomes a much broader privilege surface than the intended goal of "checking a value condition."

**Minimal context principle:** only expose primitives/DTOs required for the computation, for example:

~~~java
context.setVariable("orderTotalMinor", authorizedTotalMinor);
context.setVariable("accountTier", validatedTier);
context.setVariable("isActive", isActive);
~~~

Do not pass the full request/session, bean factory, ORM session, filesystem service, or credentials into the context if the rule does not need them.

### 9.2. Comparing context types in SpEL

| Context | General characteristics | Points to evaluate |
| --- | --- | --- |
| `StandardEvaluationContext` | Full-featured SpEL, configurable resolvers/accessors | Trusted source, object exposure, method/type access |
| `SimpleEvaluationContext` | Narrower SpEL feature set, oriented toward data binding | Are custom methods/accessors enabled? Are dangerous capabilities excluded per the threat model? |
| Custom-designed context/DSL | Only explicit fields/operations managed by code | AST structure, role-scoped data, and resource limits |

**No setting makes authorization unnecessary.** An expression restricted to read-only can still read unauthorized data if the context supplies data from the wrong tenant.

### 9.3. Never treat an expression result as proof of authorization

If users can decide the expression that grants them access to a resource, they are being given the power to **define policy**. Even if the expression engine cannot call dangerous methods, that is still an **authorization logic** flaw.

Security must rely on server-managed policies—such as approved rule keys and resource ownership—rather than a Boolean computed by a client using an arbitrary expression.

## 10. EL injection in Jakarta EL / Unified EL

Jakarta EL has expression concepts in views/components and APIs such as `ExpressionFactory`, `ValueExpression`, `MethodExpression`, `ELContext`, and environment-specific resolvers.

Conceptual example with `${displayName}`:

~~~html
<!-- View structure controlled by the developer. -->
<span>${displayName}</span>
~~~

The proper principle is to supply `displayName` as a **data value** that the view reads via context/binding, rather than constructing the source of a new EL expression from the request.

### 10.1. Anti-pattern: dynamic expression source

~~~java
// Illustrates the flaw conceptually; context/resolver types depend on the framework.
String expressionText = request.getParameter("expression");

// Wrong if the request directly determines what the expression engine parses.
ValueExpression expr = expressionFactory.createValueExpression(
    elContext, expressionText, Object.class
);
Object value = expr.getValue(elContext);
~~~

Whether an expression API is used safely depends on the **origin of `expressionText`**. A developer-defined literal expression can be valid; an arbitrary expression sent by a client must be treated as **untrusted code**.

Do not assume Jakarta EL shares the same syntax, method access, or object resolution rules as SpEL. You must check the **Jakarta EL version, application server, view framework, custom EL resolvers/functions, and process privileges**.

### 10.2. A text variable containing EL syntax must not be re-evaluated

A literal value `"${1 + 1}"` in a display name must remain text if passed into a view as data. The problem arises when the application **re-parses data as an expression source**, even when the data comes from a database or a previously saved translation.

## 11. OGNL and MVEL: same root cause, different syntax

**OGNL** and **MVEL** are other expression evaluation technologies in the Java ecosystem. They have different syntax and object-access capabilities than SpEL/Jakarta EL, but create the same risk when an untrusted actor controls the **expression source**.

Points to evaluate:

- Is there code that takes a string and invokes an OGNL/MVEL parse/evaluate function?
- Does the expression come from trusted config, or from a request, form field, imported file, rule JSON, cookie, or database?
- Which objects are in the evaluation context? Is method invocation or custom functions enabled?
- Does the engine have a sandbox/policy for property/method/type access, and is it configured properly for the version?
- Are expressions interpolated/parsed multiple times?
- Is the output used to decide a transaction, an access condition, or purely for display?

### 11.1. Confusion with frameworks

An application may use OGNL indirectly through a web framework; developers do not necessarily call `Ognl.parseExpression` directly. Similarly, MVEL may sit inside a rule engine. **Review integration points, data bindings, and framework extensions**, rather than searching for only a single method name.

### 11.2. Track framework behavior by version

Patches, expression restrictions, default parsers, and interceptors change across framework versions. Do not conclude a project is "safe from EL injection" simply because it uses a popular framework or disabled an unrelated option. You must evaluate the **expression source and the actual evaluator running**.

## 12. EL in templates, configuration, and security rules

### 12.1. Template rendering

A trusted template may contain expressions to display a property. If user text is passed solely via variables, that is normal usage. SSTI/EL injection arises when a content field is placed into the **template/expression source**.

Areas to review:

- Building templates via string concatenation.
- Taking rendered output and parsing it again with the engine.
- Rendering external translations or CMS content as template source.
- Allowing customers to edit expressions in a template that runs with a privileged context.

### 12.2. Dynamic configuration

A system may store expressions in configuration: job trigger conditions, notification channel selection, eligibility evaluation, workflow routing. Distinguish between:

- **Internal operators** authorized to change policies after an approval workflow.
- **Application users** allowed only to select published rules.
- **Third-party input** with zero permission to define expressions.

If a policy expression is an editable asset, it must be governed like **source code/rule code**, including edit permissions, review, versioning, testing, and rollback capability.

### 12.3. Security expressions

Some frameworks use EL for annotations or authorization rules. They should only be defined by **trusted code/config**, never assembled from client strings. If administrator-configurable policies are needed, require explicit roles, approvals, expression restrictions, and per-resource testing. Do not expose a direct expression editor to ordinary users.

## 13. When users genuinely need to write formulas: design a restricted DSL

Not every feature can be reduced to a few checkboxes. A reporting platform might let users define conditions such as:

~~~text
total_minor >= 100000 AND status == "paid"
~~~

However, **you do not have to use SpEL/OGNL/MVEL with raw source** to achieve this. You can use a **domain-specific language (DSL)** or a JSON condition tree with restricted operations.

Example contract:

~~~json
{
  "all": [
    {"field": "status", "op": "eq", "value": "paid"},
    {"field": "total_minor", "op": "gte", "value": 100000}
  ]
}
~~~

The server can validate:

1. `field` is only `status` or `total_minor` according to role.
2. `op` belongs to the valid enum for that **field type**.
3. `value` has the right type/range.
4. Node count, depth, list length, and string length are bounded.
5. Expressions only perform **comparisons/logical operations**, with no access to files, network, classes, methods, or reflection.
6. Tenant/ACL predicates are enforced **independently** of any client-chosen filters.
7. The DSL itself is **parsed into a defined AST**, not converted into raw code for a more powerful engine.

### 13.1. Example Python evaluator without eval

~~~python
ALLOWED_STATUSES = {"pending", "paid", "cancelled"}
OPS = {"eq", "gte"}

def evaluate_predicate(rule: dict, order: dict) -> bool:
    if type(rule) is not dict or set(rule) != {"field", "op", "value"}:
        raise ValueError("Invalid rule schema")

    field = rule["field"]
    op = rule["op"]
    value = rule["value"]

    if field == "status" and op == "eq":
        if type(value) is not str or value not in ALLOWED_STATUSES:
            raise ValueError("Invalid status")
        return order["status"] == value

    if field == "total_minor" and op == "gte":
        if type(value) is not int or not 0 <= value <= 10**12:
            raise ValueError("Invalid amount")
        return order["total_minor"] >= value

    raise ValueError("Unsupported field/operator combination")
~~~

This is a **minimal** evaluator for two fixed predicate types. It does not call `eval`, does not parse source code, and has no mechanism for arbitrary method calls. For an AST with `all`/`any`, add validation for **depth, node count, and short-circuit semantics**, and reject unbounded recursive structures.

In multi-tenant systems, `order` must come from an authorized source; the evaluator does not replace safe record-selection policies.

### 13.2. When an expression engine is unavoidable

If the business genuinely requires a powerful expression language:

- Treat expression source as **code requiring approval**, not ordinary input.
- Separate **authoring** from **executing** and define roles.
- Use an engine supporting **restricted syntax, explicit resolvers/accessors, and DTO contexts** whenever possible.
- Do not expose classes/constructors/method calls beyond what is necessary; avoid custom helpers with side effects.
- Apply OS/process sandboxing with minimal file/network privileges when the threat model demands it.
- Limit CPU, RAM, time, depth, output, invocation count, and concurrency.
- Provide testing, publishing, and rollback mechanisms.
- Test expressions against the **production engine version and runtime**.

Do not assume `SimpleEvaluationContext`, a sandbox flag, or a syntax denylist is sufficient to run arbitrary user code.

## 14. Canonicalization, encoding, and multiple evaluations

A string may pass through:

~~~text
HTTP decode → JSON parse → normalize → validate → database
    → background job → string interpolation → expression parse
~~~

If validation happens early in the pipeline, but another layer **decodes/normalizes/formats** again before parsing the expression, the final value may differ. The most important principle is to **preserve its role as data**, rather than relying on "this string was already checked once."

### 14.1. Double evaluation

A dynamic mechanism sometimes behaves like this:

~~~java
// Anti-pattern: pass 1 produces a string that may carry expression source.
String first = renderSomeTemplateWithUserData(userValue);

// Pass 2 compiles the string containing external data as an expression.
Object result = expressionParser.parseExpression(first).getValue(context);
~~~

If `first` contains valid engine syntax, the second pass can turn **rendered data** into **expression instructions**. This is the same flaw as second-pass SSTI.

Defense: design the pipeline to **parse a trusted expression** and pass values via context, or use **typed AST/data objects** between stages instead of serializing code and re-parsing it.

### 14.2. Unicode data and special characters

Data containing quotes, brackets, operator symbols, or Unicode may be completely valid in names, notes, emails, or labels. Do not "strip special characters" to fix EL injection; the primary solution is **not compiling those values**. Input validation should only constrain according to the field contract and appropriate units (bytes, code points, structural depth).

## 15. Authorization and multi-tenant isolation

EL injection becomes more severe if the evaluator can read data outside the actor's scope. Even without syntax injection, a valid rule can **enable privilege escalation** if the client can select resources or authorization conditions improperly.

Suppose an API allows viewing orders in tenant A. Do not do:

~~~text
Client supplies:
  expression = "true"

Backend:
  filter orders by user-provided expression
  -> returns all orders, including tenant B
~~~

Instead, design it as:

~~~text
Server:
  actor = authenticated identity
  allowedOrders = query scoped by tenant/ACL

Client:
  only optional filter choices

Server:
  result = allowedOrders filtered by validated choices
~~~

### 15.1. Separate mandatory policy from filters

A user-created filter may only **narrow** the dataset they already have permission to access, unless business logic explicitly grants otherwise. Clients must not use an outer `OR` to bypass the tenant predicate, define new data-reading functions, or treat a Boolean-returning expression as proof of authorization.

### 15.2. Context objects can be a leak path

Even an evaluator limited to reading properties can access sensitive information if objects in the context contain secrets, internal paths, or other tenants' data. Expose **authorized DTOs**, not the full entity/session/bean graph.

## 16. Logging and error handling

When expression parsing/evaluation fails, stack traces and error messages may contain:

- Expression source contents.
- Class, method, property names, and framework internals.
- Sensitive data from the context.
- Customer input or misplaced secrets.

Do not return raw exceptions to public APIs. In internal logs, prefer:

- `trace_id`, endpoint/operation, rule ID, and version.
- Error category: invalid schema, unsupported rule, evaluation failed, timeout.
- Duration, evaluation count, and resource usage.
- Actor/tenant identifier per security and retention policies.

Avoid logging raw user expression sources unless needed for investigation. When reproducing errors, use synthetic data and a minimal test case. Logs displayed on dashboards still require output encoding to prevent stored XSS.

## 17. Testing Expression Language injection safely

You do not need payloads that read files, access the system, or invoke dangerous methods. A benign mathematical expression suffices to check whether input is treated by the engine as source rather than data in a given case.

### 17.1. Test matrix

| Scenario | Input / setup | Expected outcome |
| --- | --- | --- |
| Expression-like value | `"7 * 7"` in name field | Not evaluated to 49 |
| String with EL syntax | `"${1+1}"`, `"#{1+1}"` as text | Not compiled as an unintended expression source |
| Quotes/brackets | Valid text with syntax characters | Remains data or rejected per schema |
| Valid rule ID | `"adult_active"` | Selects server-approved literal source |
| Invalid rule ID | `"unknown"` | Rejected before evaluator |
| Out-of-enum DSL field/operator | `{"field":"...","op":"..." }` | Rejected, not parsed via generic engine |
| Oversized number/list | Input exceeds bounds | Does not cause resource exhaustion |
| Context with secrets | Context construction test | No unnecessary objects/fields exposed |
| Different tenant | Actor A and resource B | Expression cannot bypass ACL |
| Double evaluation | Data passed through render/DB | Not re-compiled |
| Method/property access | User-submitted expression source | Blocked before evaluator or by sandbox/DSL |
| Java framework version | Engine/release upgrade | Evaluator config and behavior re-tested |
| Errors/logs | Malformed expression | No sensitive source/stack trace leaked to client |

**Do not use "no exception thrown" as the sole oracle.** Tests must verify results, data provenance, roles, and side effects.

### 17.2. Testing SpEL with a fixed source

~~~java
import static org.junit.jupiter.api.Assertions.*;

import org.junit.jupiter.api.Test;

class GreetingExampleTest {
    @Test
    void expressionLookingNameIsLiteral() {
        String input = "7 * 7";

        String result = GreetingExample.greeting(input);

        assertEquals("Hello 7 * 7", result);
        assertNotEquals("Hello 49", result);
    }

    @Test
    void typeLookingTextIsLiteral() {
        String input = "T(java.lang.Math).abs(-7)";

        String result = GreetingExample.greeting(input);

        assertEquals("Hello " + input, result);
    }

    @Test
    void excessiveInputIsRejected() {
        assertThrows(
            IllegalArgumentException.class,
            () -> GreetingExample.greeting("a".repeat(121))
        );
    }
}
~~~

This tests **one specific function** using a literal source. It does not prove all Spring controllers, rule engines, or template paths are safe. In real applications, other `parseExpression` call sites must also be checked.

### 17.3. Integration testing in business workflows

1. Call the API through the real HTTP path or job queue with synthetic data.
2. Follow traces to determine whether input enters an expression parser anywhere.
3. Verify the expression source comes **only from code/allowlist** and the context contains a constrained DTO.
4. Test text containing benign EL syntax; verify output preserves semantics.
5. Test permissions across two tenants and different user roles.
6. Test time, size, and output limits in workers if user-authored formulas exist.
7. Verify parser errors do not disclose internals/secrets; logs contain only necessary metadata.
8. Repeat after upgrading engine versions, changing custom resolvers, or modifying the data model.

## 18. Case study: dynamic order filter with SpEL

A product allows customers to view an order list and select filter conditions. The initial version accepted the entire condition as an expression string:

~~~json
{
  "expression": "#order.status == 'paid'"
}
~~~

The backend processed this using `parser.parseExpression(request.expression)` and evaluated it on each `order`, with a property-rich entity as the root object. This design creates at least three risks:

- **EL injection:** the client controls the expression source.
- **Data exposure:** the expression can access properties/methods outside permitted filter fields depending on context.
- **Authorization / cost:** filtering in memory after fetching data can broaden the target set or scan too many records.

### 18.1. Migrating to a schema-based filter API

~~~json
{
  "status": "paid",
  "min_total_minor": 100000,
  "sort": "newest",
  "limit": 50
}
~~~

Server:

1. Authenticate actor, resolve tenant/role.
2. Validate `status` against enum, money as smallest-unit integer, `sort` against allowlist, and capped `limit`.
3. Use repository/query builder to generate SQL with **parameter binding** and mandatory tenant/ACL predicates.
4. Do not pass raw filters into SpEL or dynamic SQL.
5. Limit results and duration; verify data before returning.

This prevents EL injection while avoiding **querying overly broad datasets and filtering in the application**.

### 18.2. If pricing formulas are still needed

You can define server-managed **rule IDs**, such as `"standard_discount"` and `"member_discount"`. Rule code is modified only through a reviewed process; order, amount, and membership are passed as values. If enterprise users must author custom rules, use a **restricted DSL** and permission-isolated worker rather than running arbitrary SpEL against an entity/bean graph.

### 18.3. Acceptance test criteria

- Raw expression strings from requests are rejected.
- Valid enum/DSL inputs produce accurate results.
- Queries always enforce tenant/ACL before optional filters.
- Inputs containing SpEL-like syntax do not alter structure.
- Context does not expose database, config, filesystem, or secrets.
- Timeouts and result limits are enforced.
- No side effects occur beyond the API-documented operation.

## 19. Common misconceptions

**"EL is just a math formula, so it cannot be dangerous."** False. Engine capabilities depend on the parser, context, and resolvers. Some engines support property/method/type access; evaluating input as source remains risky.

**"Using SimpleEvaluationContext makes it safe to accept arbitrary expressions."** False. A narrower context reduces attack surface but is not a complete sandbox or authorization policy. Keep the source trusted or use a restricted DSL.

**"Enabling HTML autoescape is enough."** False. Autoescape operates on HTML output; EL injection happens when the expression is evaluated on the server.

**"An expression returning Boolean has no side effects."** Uncertain. Expression evaluation and methods/helpers can carry side effects depending on engine/context. Do not rely on return type.

**"Blocking brackets or `T(` solves it."** Denylists are brittle and can block valid data. The solution is not parsing input as source, or designing a restricted DSL with an AST allowlist.

**"Expressions in config/DB are trusted."** Not by default. Write permissions to config/DB, sync sources, authoring workflows, and evaluation steps determine trustworthiness.

**"SSTI and EL injection are identical."** They overlap but have different focus: SSTI operates via template source, while EL injection operates via an expression parser that can exist outside templates.

**"If OS command execution is impossible, there is no vulnerability."** Incorrect. Altering business logic results, reading sensitive properties, bypassing authorization, or causing DoS can already be severe.

**"The rule engine runs in a container, so no limits are needed."** Containers can still have broad file/network permissions; context, sandbox, quotas, and tenant authorization still require control.

## 20. Expression Language injection review checklist

1. **Source:** Does the expression source come from code, approved config, or request/file/webhook/AI?
2. **Sink:** Where are calls to `parseExpression`, `createValueExpression`, `eval`, or framework parser APIs?
3. **Boundary:** Are user values bound to variables or concatenated into the source before compilation?
4. **Engine/version:** Is SpEL, Jakarta EL, OGNL, MVEL, or an embedded engine actually used?
5. **Context:** Which objects, roots, methods, type resolvers, function resolvers, and bean references are exposed?
6. **Restricted mode:** Are SimpleEvaluationContext/sandbox/accessors configured according to the threat model?
7. **Source policy:** Are rule IDs, template IDs, or ASTs server-controlled and subject to an approval process?
8. **Authentication/authorization:** Can an expression alter or relax actor/tenant policies?
9. **Inputs:** Are types, lengths, enums, nulls, lists/depth, and canonicalization well-defined?
10. **Double evaluation:** Is output containing external data re-compiled/re-evaluated?
11. **Process privileges:** Does the worker hold file/network/secret permissions beyond what it needs?
12. **Resource limits:** Are timeouts, CPU/RAM, output size, depth, concurrency, and retries bounded?
13. **Errors/logs:** Are stack traces, expression sources, or context leaked?
14. **Tests:** Do tests cover expression-like text, invalid rules, cross-tenant checks, and engine version upgrades?
15. **Downstream sinks:** Is expression output sent to HTML/SQL/shell/AI checked for its new context?

## 21. Practice exercises

### Exercise 1 — Identify the injection point

~~~java
String formula = request.getParameter("formula");
Object result = parser.parseExpression(formula).getValue(context);
~~~

**Task:** Identify the untrusted source and the point where data becomes syntax. Refactor the design to a fixed expression source with variables or an allowlisted rule ID.

### Exercise 2 — Compare expression and value

An API has a `customerName` field. The user enters `7 * 7`.

**Task:** In safe usage, should the greeting result be `Hello 7 * 7` or `Hello 49`? Explain the roles of `parseExpression` and `context.setVariable`.

### Exercise 3 — Context configuration

A system lets users write SpEL conditions and puts `applicationContext`, `database`, and `request` into the context.

**Task:** Point out the risks of each object, propose a minimal DTO, a restricted evaluation mode, and an alternative DSL option.

### Exercise 4 — Multi-tenant rule

A client can submit an expression deciding which records they may view, while data spans multiple tenants.

**Task:** Redesign the flow so the server enforces mandatory tenant/ACL before any optional filter; describe a test with two tenants.

### Exercise 5 — Second-order EL injection

A note string is safely stored using prepared SQL, but a background worker retrieves it and calls `parseExpression(note)` to generate a report.

**Task:** Explain why SQL parameterization is insufficient, identify the second sink, and propose rendering the note as data or selecting a trusted rule.

## 22. Summary

**Expression Language injection** is a flaw where **untrusted data is parsed and evaluated as an expression source**. It can occur in Java/Jakarta EL, SpEL, OGNL, MVEL, template engines, rule/config systems, and dynamic condition workflows. Impact depends on the engine/context, ranging from incorrect results to data exposure, authorization bypass, side effects, or DoS; never assume code execution is always or never possible.

Primary defense: **do not parse expressions from external input**, use fixed sources or reviewed rule IDs, pass values via variables/context, minimize privileges and object exposure, and separate policy/tenant authorization from optional filters. When users genuinely need to write formulas, design a **restricted DSL/AST** or an isolated evaluation environment with resource limits and a review workflow.

The overarching principle of this module holds throughout: **data safe at one sink is not automatically safe at another sink**. A string safely stored in SQL or properly displayed in HTML must still remain **data**, never promoted to an expression, shell command, LDAP/XPath query, or authoritative instruction for an AI agent.
