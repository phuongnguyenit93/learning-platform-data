# Disable method invocation: Blocking method calls in expression engines to reduce expression injection

## 1. Why can an expression "just for filtering data" be dangerous?

Many applications let users configure short expressions: promotion activation rules, order status checks, list filters, workflow branching, or notification triggers. For instance, an administrator wants to write a rule:

```text
priority >= 3 and published
```

On the surface, the expression checks just two values. However, an **expression engine** typically supports much more than comparisons: reading properties, indexing elements, calling methods, calling functions, instantiating objects, referencing types, invoking beans, or running expensive operators. The exact feature set depends on the language and engine configuration.

For example, if an engine permits an expression like:

```text
customer.getDisplayName()
```

that is **method invocation**: the expression evaluator calls a method on a runtime object. This differs significantly from simply reading an integer `priority`. If the provided object exposes methods that access internal data or trigger side effects, the expression author can acquire the **capabilities of the object**, rather than merely checking a value.

**Disable method invocation** means configuring the evaluation environment or sub-language so expressions **cannot directly invoke arbitrary methods** on provided objects. This is a valuable measure to reduce **expression injection** surface, especially when expressions arrive from requests, external data, tenant admins, or modifiable records.

However, **banning method calls does not make an expression engine completely safe**. Property reads can invoke getters implicitly; operators, object navigation, regular expressions, helpers, and host runtime privileges can still pose risks. When business logic needs only a few conditions, **not accepting free-form expressions** is usually safer and easier to verify.

This lesson belongs to the **Expression injection** chapter in the `SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION` module. The module examines vulnerabilities where untrusted data is interpreted as commands, queries, or execution syntax in SQL/NoSQL, OS commands, LDAP, XPath, templates, XSS, and prompt injection; defense layers include parameterization, output encoding, testing, and contextual controls. Here we examine **method calls in expression languages**, how to disable them, the limits of disabling them, and how to design a controllable rule language.

### Learning Objectives

After this lesson, readers will be able to:

1. Distinguish **data values**, **property access**, **explicit method invocation**, **function invocation**, **type/constructor references**, and **host capabilities**.
2. Identify the data–syntax boundary in Spring Expression Language (SpEL) and other expression engines.
3. Understand how `SimpleEvaluationContext` restricts method calls compared to SpEL's more general-purpose context.
4. Explain why side-effecting getters, object graphs, and resource-intensive expressions still require bounds even after disabling method invocation.
5. Prefer **schema-backed DSLs/DTOs with allowlists** or controlled ASTs for narrow business needs.
6. Design integration/unit tests verifying disallowed methods, data, and operations are rejected alongside valid outcomes.
7. Combine this measure with authorization, least privilege, output protection, and resource limits.

## 2. What is method invocation in an expression language?

An expression language can encompass many kinds of operations:

| Expression form | Illustrative SpEL-style example | What the engine must do |
| --- | --- | --- |
| Constant | `3`, `true` | Return the value |
| Logical/comparison operator | `priority >= 3` | Read data then compare |
| Property access | `customer.name` | Resolve an object property |
| Element access | `items[0]` | Read element by index |
| Method call | `customer.getName()` | Look up and invoke an object's method |
| String method call | `name.toUpperCase()` | Execute a string method |
| Static type reference | `T(java.lang.String)` | Resolve a Java type if engine permits |
| Object instantiation | `new java.util.Date()` | Call constructor if permitted |
| Bean reference | `@pricingService` | Resolve a bean if a bean resolver exists |
| Registered function call | `#approvedFunction(...)` | Call a function bound in context |
| Regex operator | `name matches '...'` | Run regex engine and consume CPU |
| Selection/projection | `items.?[published]` | Iterate collection and evaluate repeatedly |

Examples use **Spring Expression Language style** syntax; every other engine has its own rules, features, and parsers. Do not copy these expressions verbatim into OGNL, JEXL, MVEL, JSP EL, or JavaScript without reading their documentation.

**Explicit method invocation** typically takes the form `object.method(arguments)`. Yet **paths to side effects** are not confined to parentheses: a property resolver can invoke a getter, a custom accessor can hit a repository, or an operator can drive an expensive subsystem.

### Core question

When an expression only needs to answer **"is `priority` 3 or higher?"**, does the expression author need to invoke any Java method at all? Usually **no**. Leaving method invocation enabled grants vastly more capability than business logic needs.

## 3. When does expression injection occur?

Expression injection occurs when an application treats **untrusted expression content** as source parsed and evaluated by an engine in an environment capable of accessing data or invoking behavior.

Error-prone pattern:

```java
// AVOID: ruleExpression is an arbitrary client-supplied expression.
ExpressionParser parser = new SpelExpressionParser();
StandardEvaluationContext context =
    new StandardEvaluationContext(domainObject);

Object value = parser.parseExpression(ruleExpression).getValue(context);
```

If `ruleExpression` comes from a request or user-editable database field, a rule author can attempt to use every expression feature allowed by the parser and evaluation context. `StandardEvaluationContext` is a feature-rich SpEL environment and must not be treated as a **default sandbox for adversarial expressions**.

The root issue has two parts:

1. **Source:** data controlled by a less-trusted party is parsed as an executable expression.
2. **Authority:** the evaluation context/host gives the expression unnecessary objects, resolvers, and capabilities.

The exact same rule may be harmless inside developer-reviewed code yet dangerous when turned into a **config field editable by tenants or clients**. Changing **who has permission to author expression source** changes the threat model.

### 3.1. Common occurrence points

- Rule engines letting users write conditions as strings.
- Configuration fields selecting expressions, saved in DB and re-executed later.
- Annotations/SpEL normally developer-written but replaced by runtime input.
- Templates or automation workflows accepting expression snippets.
- Search/filter APIs accepting source expressions instead of typed filter DTOs.
- Pricing/eligibility features assembling expressions from forms.
- Plugins or no-code platforms letting tenants configure custom rules.
- Content generated by tools/LLMs passed to an expression interpreter without a policy step.

Do not equate all of these with code injection capable of running OS commands. **Actual impact depends on granted capabilities**, yet misreading data, altering approval logic, or causing DoS is already a security flaw without OS command execution.

## 4. Trust boundary: what can the expression see and call?

```mermaid
flowchart TD
    A["Client / tenant rule / DB data"] --> B["Request parser + schema"]
    B --> C{"Business need"}
    C -->|"Simple conditions"| D["Typed DSL/DTO with allowlist"]
    C -->|"Needs expression engine"| E["Sub-language + grammar limits"]
    D --> F["Fixed code evaluator"]
    E --> G["Restricted evaluation context"]
    G --> H["Block direct method invocation and unneeded capabilities"]
    I["Authorized principal and data"] --> J["Data-only view DTO"]
    J --> F
    J --> G
    H --> K["Limit properties, functions, resources"]
    K --> L["Contract-compliant bool/number/string result"]
    F --> L
    L --> M["Service checks permissions before deciding action"]
```

**Desired security invariant:** a rule used to choose a boolean result must never arbitrarily modify accounts, query other tenants' data, make HTTP calls, access secret managers, alter files, send emails, or spawn processes.

To prove that, you must constrain **the language**, **the data in context**, and **the operations the host can perform**. Seeing a single "disable methods" option is not enough.

## 5. Distinguishing explicit method calls from property getters

Suppose Java has the class:

```java
public final class TicketView {
    private final int priority;
    private final boolean published;

    public TicketView(int priority, boolean published) {
        this.priority = priority;
        this.published = published;
    }

    public int getPriority() {
        return priority;
    }

    public boolean isPublished() {
        return published;
    }
}
```

An expression engine may allow reading:

```text
priority >= 3 and published
```

via a **property accessor**. For JavaBeans, reading `priority` can execute `getPriority()`, and `published` can execute `isPublished()` under the hood.

Yet if the expression tries to call:

```text
getPriority()
```

that is **explicit method invocation**. An evaluation context can allow property reads while **forbidding expressions from explicitly selecting/calling methods**.

This is a very subtle, critical distinction:

> **Disabling method invocation typically blocks explicit method calls in the expression language; it does not necessarily forbid every method the runtime or a property accessor invokes internally.**

Therefore, **getters must be treated as operations capable of executing code**. Never pass a domain object whose getters load data from a DB, call external services, decrypt secrets, or mutate state into an untrusted rule evaluation environment.

### 5.1. "Read-only" getters can still do a lot

```java
// PSEUDOCODE: example getter that should not enter an untrusted context.
public String getRiskSummary() {
    return remoteRiskService.query(accountId);
}
```

An expression merely reading `riskSummary` can trigger a network request or expensive query. The rule author never needs to call `remoteRiskService.query(...)` directly.

Better design:
- The service layer **decides beforehand which data to compute**.
- Check permissions and bound cost while constructing the data.
- Pass into the evaluator a DTO with **simple, side-effect-free getters** or a safe value structure.
- Expose only properties genuinely required by the rule.

## 6. Spring SpEL: `StandardEvaluationContext` and `SimpleEvaluationContext`

**Spring Expression Language (SpEL)** parses and evaluates expressions within an `EvaluationContext`. Two common environments serve different purposes:

- **`StandardEvaluationContext`:** supports SpEL's broad feature set, allowing configuration of property/method/constructor resolvers, type locators, bean resolvers, functions, etc. It fits trusted expressions or reviewed application features and **should not be used by default for client-authored sources**.
- **`SimpleEvaluationContext`:** designed for a constrained feature set following a data-binding/property-read-write model. It **does not support** features like Java type references, constructor references, or bean references in its default model; **instance method invocation is supported only when explicitly enabled in builder configuration**, and privilege levels also depend on selected property accessors.

Exact support and APIs can vary across Spring versions. When deploying, **pin/test the exact library version in use**. The key is choosing a context with a **narrow capability set**, rather than trying to strip one resolver out of an environment designed for full features.

### 6.1. SpEL example with read-only data binding, method invocation disabled

```java
import org.springframework.expression.EvaluationContext;
import org.springframework.expression.Expression;
import org.springframework.expression.ExpressionParser;
import org.springframework.expression.spel.standard.SpelExpressionParser;
import org.springframework.expression.spel.support.SimpleEvaluationContext;

public final class TicketRuleEvaluator {
    private static final ExpressionParser PARSER =
        new SpelExpressionParser();

    private static final EvaluationContext CONTEXT =
        SimpleEvaluationContext.forReadOnlyDataBinding().build();

    public static boolean matches(TicketView view) {
        // Fixed expression reviewed by the application.
        Expression rule = PARSER.parseExpression(
            "priority >= 3 and published"
        );

        Boolean value = rule.getValue(CONTEXT, view, Boolean.class);
        return Boolean.TRUE.equals(value);
    }
}
```

In this example:

1. `TicketView` is a small view object with data-only getters.
2. `forReadOnlyDataBinding()` selects property access intended for reading binding data.
3. **`withInstanceMethods()` is not called**: expressions cannot freely invoke instance methods under this default `SimpleEvaluationContext` config.
4. The expression source is **server-fixed**, eliminating risks from untrusted rule authors in this illustrative case.
5. The expected result is `Boolean`; the application never uses the expression result as a privileged object or a new command.

**Note:** point 4 is a stronger protection than point 3. A system letting users submit arbitrary SpEL expressions **still needs** limits on grammar, data, output, and resources even when using `SimpleEvaluationContext`.

### 6.2. Mistake: re-enabling method calls because a legacy rule failed

```java
// CAREFUL: expands the privileges of the expression language.
SimpleEvaluationContext context =
    SimpleEvaluationContext.forReadOnlyDataBinding()
        .withInstanceMethods()
        .build();
```

`withInstanceMethods()` is an option permitting instance method invocation in Spring versions that support it. If rules originate from less-trusted sources, enabling this option widens the language boundary compared to a configuration without method calls.

When a rule needs uppercasing, date formatting, or specialized checks, safer approaches are usually:

- Computing the needed value in the **trusted service layer** and putting it in the DTO, or
- Adding a fixed business operator in a reviewed DSL/AST.

Never expose all methods of Java objects merely because one small feature needs "format" or "lookup."

### 6.3. Distinguish read-property vs. write-property configurations

`SimpleEvaluationContext` provides builder methods for different data-binding needs, such as read-only. Choose **read-only** when rules only evaluate conditions; never grant property-write access unless required.

However, read-only property access **is not authorization** and does not stop internal getter side effects. If the evaluator receives an object with a getter that reads a secret, reading the property is already flawed even without direct method calls.

## 7. Testing SpEL: verifying method calls are genuinely rejected

A good test does not only verify that valid rules return `true`. It must include **negative tests** for expressions the system decided not to support.

Assuming `TicketView` is defined as in section 5, using Spring Test/JUnit Jupiter:

```java
import static org.junit.jupiter.api.Assertions.*;

import org.junit.jupiter.api.Test;
import org.springframework.expression.EvaluationContext;
import org.springframework.expression.EvaluationException;
import org.springframework.expression.ExpressionParser;
import org.springframework.expression.spel.standard.SpelExpressionParser;
import org.springframework.expression.spel.support.SimpleEvaluationContext;

class RestrictedSpelTest {
    private final ExpressionParser parser =
        new SpelExpressionParser();

    private final EvaluationContext context =
        SimpleEvaluationContext.forReadOnlyDataBinding().build();

    private final TicketView view = new TicketView(4, true);

    @Test
    void allowsApprovedPropertyReads() {
        Boolean result = parser
            .parseExpression("priority >= 3 and published")
            .getValue(context, view, Boolean.class);

        assertEquals(Boolean.TRUE, result);
    }

    @Test
    void rejectsExplicitMethodInvocation() {
        assertThrows(
            EvaluationException.class,
            () -> parser.parseExpression("toString()")
                .getValue(context, view)
        );
    }

    @Test
    void rejectsJavaTypeReference() {
        assertThrows(
            EvaluationException.class,
            () -> parser.parseExpression("T(java.lang.String)")
                .getValue(context, view)
        );
    }
}
```

What must be proved is that **method calls/type access are disallowed in the deployed engine configuration and version**. If a case is rejected at parse time rather than evaluation time, the exact exception class may differ; real tests should catch the **expected "rejected" outcome** per the application contract and library version rather than depending on a fixed error message.

**Do not use this test to conclude SpEL only allows comparisons and cannot consume excessive resources.** Expression structure, property/collection access, regexes, and operator semantics still require a separate layer of restrictions.

## 8. Why disabling method invocation is still not enough

Several other paths may remain active in an expression engine:

| Surface | Why does it still matter? | How to narrow |
| --- | --- | --- |
| **Property getters** | Reading a property can invoke a Java getter | DTO with pure getters, no secrets/side effects |
| **Nested object graph** | Expressions traverse deep to sensitive fields | Do not pass entities/requests/configs/DI container |
| **Indexing / map keys** | Can read unintended fields | Supply only mappings with public keys |
| **Collection selection/projection** | Scans large datasets or cross-tenant sets | Bound collections/DSL, pre-scope data |
| **Operators** | Regex/math can be very expensive | Operator allowlists and budgets |
| **Functions** | Host-registered functions can manipulate data | Do not register general-purpose functions |
| **Custom property accessors** | Accessors may query or write data | Review accessors, restrict objects and permissions |
| **Type/constructor references** | Can instantiate or reach unwanted object types | Select context blocking types/constructors |
| **Bean references** | Can reach high-privilege services | Never attach bean resolver for external rules |
| **Result handling** | Results used in HTML, SQL, URLs, or commands | Check types and encode at downstream sink |
| **Runtime authority** | Engine shares process with secrets/DB credentials | Separate privileges/isolation when risk is high |

Never write a check like "if there are no parentheses, the expression is safe." Explicit method calls are just **one syntactic form** in a larger feature system.

### 8.1. Property navigation and secrets

For instance, an application sets `root` to the `request` or `appConfig` object. Expressions can read properties or map keys allowed by the template/engine even with direct method calls blocked. Results could be cookies, customer info, tokens, or unexposed configuration.

**Reducing access to dangerous objects** is stronger than trying to block suspicious expressions individually. Never place `request`, `session`, `config`, `secretManager`, or `repository` in the context of client-decided rules.

### 8.2. Property resolution can invoke code

For example, `invoice.total` might be resolved by a pure computed getter. Yet if an entity uses lazy loading, a getter can query the database or load sensitive relationships. Even without `()`, evaluation can perform CPU/IO and pull new data.

Better to construct a **data snapshot/view already fetched under proper permissions**, then evaluate against that snapshot.

### 8.3. Expressions can alter logic without calling methods

A tenant-entered rule might use only constants and operators to return `true` in every case. That is not a sandbox escape, yet it can break business logic if the server uses that boolean to make **authorization decisions, approve payments, or skip checks**.

**Never delegate critical authorization decisions to expressions editable by the beneficiary.** When letting users configure business rules, separate **configuration privileges** from **the bounds the rule may decide**.

## 9. Blocking method invocation via string blacklists is weak design

Some code tries to reject expressions containing dots, parentheses, or specific method names:

```java
// AVOID: syntax blacklist instead of parser/policy.
if (rule.contains("getClass")
        || rule.contains("Runtime")
        || rule.contains("exec")) {
    throw new IllegalArgumentException("Forbidden expression");
}
```

This fails easily because:

- Engine grammar can express many operations the blacklist omits.
- A dangerous method can have an entirely different name.
- Operators and property access can still cause data exposure/DoS.
- Case variants, escaping, string concatenation, and parser normalization may differ.
- After engine upgrades, new syntax may bypass old lists.
- Blacklists frequently reject valid expressions while missing dangerous semantics.

**A more reliable approach** is choosing **a permitted syntax set**: accept only expression nodes, fields, and operators published by the business logic; reject everything else fail-closed.

An expression without method invocation can still be disallowed by business rules. Hence you need **method restriction + syntax allowlist + data scope + authorization**.

## 10. Stronger option: reject expression sources, accept typed DTOs

If a feature only filters tickets by priority level, there is no reason to let clients write an expression language.

Instead of:

```json
{
  "expression": "priority >= 3 and published"
}
```

accept an explicit contract:

```json
{
  "field": "priority",
  "operator": "gte",
  "value": 3
}
```

The server validates:
- `field` must be exactly `priority`.
- `operator` must be in `eq`, `gte`, `lte`.
- `value` must be an integer within the supported range.
- Clients cannot submit Java methods, beans, functions, types, or free-form expressions.
- Filter semantics reside in server code, independent of any engine's syntax.

### 10.1. Java example: business rule completely free of method invocation

The code below illustrates a rule object after HTTP parsing/validation:

```java
public record PriorityRule(
    String field,
    String operator,
    int value
) {}

public final class PriorityRules {
    private PriorityRules() {}

    public static boolean matches(
        PriorityRule rule,
        TicketView ticket
    ) {
        if (!"priority".equals(rule.field())) {
            throw new IllegalArgumentException("Unsupported field");
        }
        if (rule.value() < 1 || rule.value() > 5) {
            throw new IllegalArgumentException("Priority outside range");
        }

        int actual = ticket.getPriority();

        return switch (rule.operator()) {
            case "eq" -> actual == rule.value();
            case "gte" -> actual >= rule.value();
            case "lte" -> actual <= rule.value();
            default ->
                throw new IllegalArgumentException("Unsupported operator");
        };
    }
}
```

The example uses Java supporting records and switch expressions (e.g., Java 17). **There is no expression parser at this sink**; the client chooses only three business codes. The `ticket.getPriority()` call exists **in fixed server code**, not as a method the client can select/call. This is a key distinction: **blocking method invocation by rule authors** does not mean the application stops calling methods in reviewed code.

### 10.2. Runtime validation remains mandatory

The `PriorityRule` type does not guarantee HTTP JSON is valid. An adapter treating JSON as untrusted data must verify:

1. Object contains only the three published keys.
2. `field` and `operator` are strings matching enums, not arrays/objects/nulls.
3. `value` is an integer within bounds and not arbitrarily coerced.
4. Request size, parse depth, and condition count limits.
5. Never spread/merge the full payload into a privileged evaluator object.
6. Never take `tenantId`, roles, or authorization flags from rule JSON.

If an application uses JSON Schema/Jakarta Bean Validation, they can enforce contracts at runtime. What matters is that **validation actually runs** and builders consume only verified data.

### 10.3. Why does a narrow DTO differ from method blocking?

| Option | Client writes expressions? | What else needs protection? |
| --- | --- | --- |
| **DTO + code evaluator** | No | Runtime schema, data/authorization, quotas |
| **Custom AST/DSL with allowlist** | Yes, narrow grammar | Parser/AST, operators, depth, data scope |
| **Restricted expression engine** | Yes | Context, method/function/type/property access, execution bounds |
| **Full expression engine** | Yes | Highest risk when users are untrusted; needs different architecture |

For a few comparison operations, **DTO + code evaluator** is usually an easier starting point to verify than maintaining a complex sandbox.

## 11. If expressions must be supported: define a sub-language

Some products genuinely require richer conditions, such as:

```text
priority >= 3 and published == true
```

Instead of opening all engine features, publish the grammar:

```text
Allowed fields:
  priority   : integer
  published  : boolean

Allowed comparisons:
  priority   : eq, gte, lte
  published  : eq

Allowed boolean composition:
  and
  (optional) or, with max branch count

Disallowed:
  method calls, function calls, constructors,
  type references, bean references,
  arbitrary property paths, arbitrary indexes,
  regex, scripts, assignments, custom class lookup
```

An AST can contain nodes like:

```json
{
  "type": "and",
  "conditions": [
    {
      "type": "compare",
      "field": "priority",
      "operator": "gte",
      "value": 3
    },
    {
      "type": "compare",
      "field": "published",
      "operator": "eq",
      "value": true
    }
  ]
}
```

Constrain:
- Total node count, AST depth, Boolean branch count.
- Fields and operators per data type.
- Number/string sizes and collections.
- Result as boolean or published type.
- Evaluation time and scanned item count.
- No callables or side-effecting objects.

This AST is an **API-defined data format**, not a SpEL AST sent by clients directly into a trusted engine. A small interpreter walking known nodes makes **method invocation nonexistent by design**, rather than trying to block it after parsing a powerful language.

## 12. If an engine's AST must be used: verify exact grammar and permissions

Some expression engines provide APIs exposing the AST or supporting node-evaluation callbacks. You can then consider **inspecting AST structure** before evaluation, yet never assume "just looking for a `MethodReference` class name is enough."

An AST policy requires:

1. **Allowlisting node types**, rather than only blocking one kind of method call.
2. Allowing only single schema fields, never arbitrary nested property chains.
3. Allowing only literals with defined types/magnitudes.
4. Blocking functions, constructors, type/bean references, assignments, regexes, or collection projections when unneeded.
5. Bounding node count/depth and iterative operations.
6. Testing parser/AST on the **specific engine version**: parser internals can change.
7. Enforcing again via a restricted evaluation context, not relying solely on the AST pass.
8. Ensuring code uses the **exact inspected expression**, never re-parsing input under another configuration.

If the engine's AST API lacks stability guarantees, writing a **dedicated DSL parser** for narrow requirements may be lower risk.

### 12.1. Do not use regex to "parse" a powerful expression language

A `.method(` blacklist or a regex forbidding parentheses cannot capture the grammar of SpEL/OGNL/MVEL or similar languages. If a grammar is too complex to explain and prove, that is a sign the API **exposes far too many capabilities** for the requirement.

## 13. Function invocations and helpers must also be controlled

Blocking direct instance method calls while letting registered functions perform I/O creates a vulnerability of the same essence.

For example, a rule environment has helpers:

```text
fetchCustomer(customerId)
loadFile(path)
lookupConfig(key)
sendNotification(address, content)
```

If rules can call these functions with arbitrary arguments, expression authors can access out-of-scope data or cause side effects without touching Java methods directly.

Defenses:

- **Do not register functions** if rule features do not need them.
- For pure computational functions, cap inputs/outputs and cost.
- For functions touching data, check principal, tenant, action, and resource on **every invocation**.
- Never put repositories/secret managers/API clients on the root object.
- Disable unneeded bean/type/constructor resolution.
- Cap function invocation counts, recursion, and results.

**An allowed helper does not mean every call to it is allowed.** An expression sandbox does not inherently know which approvals, refunds, or records a user is authorized to access.

## 14. Do not pass privileged object graphs into evaluation contexts

A common design mistake is pointing the root object to the entire domain model or request:

```java
// AVOID exposing this object graph to untrusted rules.
Map<String, Object> contextData = Map.of(
    "request", request,
    "session", session,
    "account", accountEntity,
    "config", applicationConfig
);
```

Risks:
- `request` or `session` may hold tokens, cookies, headers, and unnecessary details.
- `accountEntity` may have relationships/lazy loading to private data.
- `config` may contain credentials, internal URLs, or service objects.
- Getters and custom accessors can trigger side effects.
- If new fields are added later, expressions may see them without review.

Replace with a **value object** containing only evaluated fields:

```java
public final class TicketView {
    private final int priority;
    private final boolean published;

    public TicketView(int priority, boolean published) {
        this.priority = priority;
        this.published = published;
    }

    public int getPriority() { return priority; }
    public boolean isPublished() { return published; }
}
```

If multiple tenants define rules, the data view must also be created **after** the service authenticates and enforces object access rights. A simple DTO containing another tenant's data is still an authorization failure.

### 14.1. Getters should be pure operations

An ideal view object for an expression engine:
- Has fixed types and property set.
- Holds no references to services, database sessions, files, sockets, or secret managers.
- Pure getters read already populated data without I/O or state mutation.
- Does not expose full entities via `getRaw()`, `getConfig()`, or similar properties.
- Does not inherit sensitive properties implicitly.
- Is reviewed whenever its schema changes.

**Expression injection and data leaks can arise simply from "putting a convenient object in context,"** not necessarily from buggy engine code.

## 15. Authorization: rules must not self-grant permission for sensitive actions

Suppose a user can write discount conditions, yet the system uses the same boolean result to decide **payment approval authority**. Even without calling methods, the author can write an expression that always evaluates to true, bypassing business guardrails.

Separate:

1. **Rules express authorized business choices** (e.g., sorting tickets, filtering already viewable items).
2. **Authorization policies** owned by the server, based on trusted identity, action, resource, and context.
3. **Guardrails** on discount amounts, sums, recipients, and transaction states cannot be overridden by the rule author.
4. **Audit and approval** when admins configure rules with financial/safety impact.

Good policy example:

```text
Customer-configured rule:
  priority >= 3

Server authorization:
  Can the user read the filtered tickets?
  Which tenant owns the rule?
  Is editing this rule config permitted?

Server business limits:
  Never disclose unauthorized tickets.
  Never let rules decide cross-tenant data access.
  Never let rules invoke money-transfer/account-deletion actions.
```

**Disabling method invocation restricts syntax and execution capabilities; it does not determine whether a business decision is legitimate.**

## 16. Other engines: do not infer security features from generic names

### 16.1. Spring EL in security and templates

SpEL appears across Spring ecosystems, including authorization expressions and data-binding points. **Developer-written expressions** in annotations/configs differ from **client-supplied expression text**.

A security annotation with a fixed reviewed expression does not mean an API should let clients edit expressions under the same high-privilege context. If partners must define rules, use a separate DSL or a narrow evaluation context per your Spring version.

### 16.2. Apache Commons JEXL

JEXL is an expression/script engine offering configurable feature and introspection permissions in certain versions. When handling untrusted expressions, check:
- Are method calls, constructors, and class references permitted?
- Which objects/namespaces/functions are exposed?
- Are introspection rights restricted to approved types?
- Are ASTs, loops, script statements, and assignments constrained?
- Has the configuration been tested on the **exact library version**?

Do not assume a single flag disabling method calls blocks all property accesses, namespace functions, or heavy computations.

### 16.3. OGNL and MVEL

OGNL and MVEL have their own expression capabilities that can access properties, methods, or complex execution forms depending on version/config. Some frameworks use them in binding, rules, or templates.

When source comes from users:
- Never hand over the full domain model or framework objects.
- Never rely on method/class name blacklists.
- Choose narrow evaluation modes, introspection policies, and class/member access restrictions if provided by the engine.
- Prefer a custom DSL when only comparisons/filters are needed.
- Test actual traversal, function, constructor, reflection, and output mechanisms.

**There is no universal "disable method invocation" API across all expression engines.** Configuration calls/flags must match the actual version and usage site, never copied blindly from SpEL.

### 16.4. JSP EL, template engines, and `eval`

An engine named "Expression Language" does not default to read-only property access. Some runtimes support invoking methods or functions. If client-written expression content reaches an evaluate API directly, a similar threat model applies.

For JavaScript `eval`/`new Function` or Python `eval`, removing a few globals must not be equated with safely configuring an expression engine. Those runtimes are built to execute broad programming languages; for small business conditions, use a dedicated parser/DSL.

## 17. How does expression injection differ from SQL injection and template injection?

All three share the **data becomes syntax** pattern, yet their interpreters and concrete defenses differ.

| Sink | What is data interpreted as? | Core defense |
| --- | --- | --- |
| **Expression engine** | Property, operator, method/function/type/bean call | Narrow structure/grammar, disable methods, minimal context |
| **SQL query** | SQL statement/operator/identifier | Prepared statements for values, structural allowlists |
| **NoSQL query object** | Operator/filter/pipeline | Runtime schema and typed query builders |
| **Template source** | Variables, expressions, loops, or helper calls | Fixed templates, data binding, minimal context |
| **OS command** | Shell syntax or CLI options | Avoid shell, argument lists, option allowlists |
| **LDAP/XPath** | Filter or path expression | Parser-specific escaping/binding, selector allowlists |
| **HTML/JavaScript** | Markup/script source | Appropriate output encoding and DOM APIs |
| **LLM/prompt workflow** | Instructions inside untrusted content | Trust hierarchy, code-enforced tool authorization |

**Do not use HTML escaping to "sanitize" SpEL** or SQL parameterization to fix method invocation. Apply the proper control at the **expression evaluation sink**. If expression results subsequently flow into HTML, SQL, shells, or prompts/tools, protect the downstream sink too.

## 18. Expressions sourced from databases remain untrusted data

A common flow:

```text
Step 1: Tenant admin saves "ruleExpression" in the database.
Step 2: Background worker reads the rule record.
Step 3: Worker evaluates rule with server entities and context.
Step 4: Result decides whether to send emails, export data, or update state.
```

Saving a rule via a prepared statement does not convert expression source into trusted code. If users can edit rules in step 1, the worker must continue treating them as **untrusted expressions** during step 3 evaluation.

Measures:
- Store **DSL/AST schema and version** instead of source in a powerful language whenever possible.
- Check permissions of users editing/publishing rules.
- Revalidate and compile using a restricted engine when the worker runs.
- Never pass credentials, request objects, repositories, or admin DB accounts into the expression context.
- Constrain outcomes by the worker's business authorization.
- Bound duration, depth, operation count, and job count.
- Audit rule edit history and approval rights when rules carry financial impact.

**Second-order expression injection** typically triggers impact not when data is stored, but later when a higher-privilege context reads and evaluates it.

## 19. Regex, complexity, and denial of service

Banning method calls can still leave regex operators, collection projections, or oversized logic expressions exposed. An expression without any function calls can still cause **significant resource consumption**.

For example, a language allowing:

```text
name matches 'some-pattern'
```

If clients specify the pattern, the regex engine may process complex patterns or inputs. With certain patterns and engines, matching cost is huge. This is a **semantic/resource risk** distinct from direct method invocation.

Required:
- Enable regex only when business logic demands it; for literal matching, use literal operators.
- Cap pattern length, permitted features, and length of matched data.
- Bound expression nodes, depth, and evaluation counts.
- Enforce real timeouts or execution budgets; do not assume every regex engine can be interrupted mid-match.
- Apply per-principal rate limits/quotas.
- Test against representative data sizes.
- Consider expression and regex engines with suitable complexity bounds if support is mandatory.

### 19.1. Do not treat `length <= 256` as a sufficient limit

Character limits curb huge inputs, yet a short string can still produce a deep AST, use powerful operators, or trigger getter I/O. You need **structural and semantic limits**, not byte/character counts alone.

### 19.2. Expression results must also follow a contract

An evaluator used for Boolean decisions must reject or explicitly handle `null`, string, object, or dataset outputs. Never serialize an entire object returned by an expression directly to the client, as it may hold unintended data.

## 20. Sandboxing and runtime isolation: last line of defense, not primary solution

On certain platforms, running externally controlled expressions is an unremovable feature. In such cases consider:
- Running evaluation on a dedicated worker with minimal OS privileges.
- Withholding unneeded environment secrets or credentials.
- Read-only/isolated filesystem and default-deny network.
- Preventing the engine from calling privileged beans/services.
- Bounding CPU, memory, threads/processes, timeouts, and output.
- Updating runtime/engine and reviewing extensions/custom resolvers.
- Isolating jobs/tenants and clearing state between evaluations.

**Sandboxes are not absolute.** A rule blocked from direct method calls can still abuse granted data, choose flawed business conditions, or consume resources. Conversely, when the root context holds no secrets and only pure DTOs, impact drops dramatically without a fragile "block method names" layer.

## 21. Systematic testing: allowed, blocked, and privilege boundaries

### 21.1. Test matrix

| Scenario | Property to prove | Expected |
| --- | --- | --- |
| `priority >= 3 and published` | Property read and logic | Accepted, returns Boolean |
| `toString()` | Explicit instance method invocation | Rejected in restricted context |
| `getPriority()` | Explicit getter call | Rejected, unlike reading `priority` |
| `T(java.lang.String)` | Type reference | Unsupported in restricted context |
| `new java.util.Date()` | Constructor reference | Unsupported |
| `@someBean` | Bean reference | No bean resolved for untrusted rules |
| Host-registered function | Host capability | No functions outside allowed set |
| Property pointing to secret | Data minimization | Absent from root view/context |
| Property getter querying DB | I/O side effects | Getter excluded from view |
| Internal map key | Object graph | Inaccessible through DTO |
| Rule returns string instead of Boolean | Result type | Rejected/unaccepted |
| Rule with complex regex | Availability | Bounded or unsupported |
| Oversized/over-deep rule | Resource budget | Rejected before evaluation |
| Tenant A rule reads tenant B object | Authorization | No access to B's data |
| Tenant edits own approval rule | Business authorization | Cannot self-grant approval rights |
| Rule loaded from DB | Second-order injection | Same runtime policy enforced |
| Engine version upgrade | Security regression | Permission and parser tests re-run |
| Expression output sent to HTML | Output sink | Contextually escaped |
| User spawns many jobs | Quotas | Concurrency/cost limited |
| Evaluation error logs | Information leakage | No secrets/full context logged |

### 21.2. Unit test for DTO evaluator without an expression engine

```java
import static org.junit.jupiter.api.Assertions.*;
import org.junit.jupiter.api.Test;

class PriorityRulesTest {
    private final TicketView view = new TicketView(4, true);

    @Test
    void evaluatesApprovedRules() {
        assertTrue(
            PriorityRules.matches(
                new PriorityRule("priority", "gte", 3), view
            )
        );
        assertFalse(
            PriorityRules.matches(
                new PriorityRule("priority", "lte", 3), view
            )
        );
    }

    @Test
    void rejectsUnknownFieldsAndOperators() {
        assertThrows(
            IllegalArgumentException.class,
            () -> PriorityRules.matches(
                new PriorityRule("secret", "eq", 3), view
            )
        );
        assertThrows(
            IllegalArgumentException.class,
            () -> PriorityRules.matches(
                new PriorityRule("priority", "invoke", 3), view
            )
        );
    }

    @Test
    void rejectsOutOfRangeValues() {
        assertThrows(
            IllegalArgumentException.class,
            () -> PriorityRules.matches(
                new PriorityRule("priority", "gte", 99), view
            )
        );
    }
}
```

This test shows client selections can trigger **only fixed code branches**. It does not yet test JSON parsing or user data permissions; supplement those at the HTTP/service layers.

### 21.3. SpEL integration tests in a real environment

Verify:
1. Engine uses **`SimpleEvaluationContext` without instance methods enabled** at the exact callsite.
2. No other code path falls back to `StandardEvaluationContext` on retry/cache/fallback.
3. No bean resolvers or custom functions/helpers are granted outside policy.
4. Property access sees only the allowlisted view DTO.
5. Getters perform no I/O, no lazy loading of sensitive data, and no side effects.
6. Disallowed expressions return no results or sensitive data.
7. Wrong-tenant DTOs never enter the evaluator; if accidentally passed, the service emits no unauthorized result.
8. Rules loaded from DB pass through the same validator/DSL/version policy.
9. Depth, element count, CPU/timeout, and output limits are genuinely enforced.
10. Logs, error responses, and traces never print raw object graphs or secrets.

If the library does not directly expose a verifiable list of method resolvers, **negative tests against the real engine** are the minimum needed to prove the configuration works as intended. Tests from other versions/frameworks do not substitute for tests on the running version.

### 21.4. Fuzz/property-based testing

Generate expressions containing:
- Long property navigation chains.
- Indexing, map keys, nested collections.
- Method/function call syntax variants.
- Type/constructor/bean syntax.
- Regexes and repeated operators.
- Very large numeric constants or long strings.
- Unicode characters, whitespace, and malformed expressions.
- References to fields absent from the schema.

Property to prove: **an expression is either rejected by grammar/context, or reads only allowlisted values and returns a contract-typed result within budget**. Never fuzz in production or against real data permissions.

## 22. Applied scenario: multi-tenant discount rule platform

A retail system lets each store configure discount conditions based on order total, customer segment, and order status. Initial design:

```java
// AVOID: tenant expression runs with context holding domain objects.
String rule = database.loadRule(storeId);

StandardEvaluationContext context =
    new StandardEvaluationContext(orderEntity);
context.setVariable("pricingService", pricingService);
context.setVariable("customer", customerEntity);

Boolean eligible = parser.parseExpression(rule)
    .getValue(context, Boolean.class);
```

Risks:

- Tenants can craft expressions stronger than simple value conditions.
- Context contains entities, relationships, methods, and privileged services.
- Rules can read data or trigger actions unrelated to discounts.
- Permission to edit rules and permission to receive discounts could be conflated.
- Workers run rules later with higher DB privileges than the rule creator.
- Expensive rules can slow down many orders.

**Better design:**

1. **Rule contract:** tenants select `minTotal`, `customerSegment`, and `orderStatus` via a JSON schema, never submitting free-form SpEL source.
2. **Runtime validation:** monetary values/segment codes/status enums match valid ranges and sizes.
3. **Low-privilege data:** create `DiscountRuleView` with precomputed total, currency, and segment from the right tenant's order.
4. **Narrow evaluator:** server code or a DSL/AST supporting only required comparisons; no method/function/bean references.
5. **Business limits:** max discount, budgets, eligible products, and usage counts enforced server-side.
6. **Authorization:** only authorized store admins can edit rules, never editing another tenant's rules.
7. **Lifecycle:** versioning, approval for major changes, author audit trail, and policy rechecks when workers apply rules.
8. **Resources:** cap rules per order, comparisons, deadlines, and retries.
9. **Output:** consume only contract-typed Boolean results, never returning root objects or internal data.
10. **Testing:** test "always true" cases, invalid rules, multi-tenancy, sensitive fields, outputs, and out-of-scope execution attempts.

If the product genuinely requires expression syntax for power users, control **both the syntax set and the evaluation context**. Calling a hypothetical `withInstanceMethods(false)` API is not a fix: use the **actual configuration of the engine version**, and test it with real data/views/host environment.

### Self-assessment questions

1. Why should `priority` be readable while `getPriority()` remains blocked?
2. Is a getter that queries a database "method-free" merely because the expression has no parentheses?
3. How do `SimpleEvaluationContext` and `StandardEvaluationContext` differ in purpose and scope?
4. Why should `withInstanceMethods()` not be enabled for tenant-managed expression sources?
5. If a rule uses only logical operators yet always returns `true`, what **business authorization** risk exists?
6. Why must an expression loaded from a database still be treated as an untrusted source?
7. What impact can a host-registered function cause even with direct Java method calls disabled?
8. When only priority filtering is needed, why is DTO + switch clearer than deploying a SpEL sandbox?
9. Through which paths can a method-free expression cause DoS?
10. How do you prove the active engine version genuinely denies method/type/bean access?

## 23. Code review checklist: Disable method invocation

Before deploying an expression engine accepting external source, verify:

1. **Who can write expression source?** Developers, users, tenant admins, webhooks, or DB-stored data?
2. **Can expression source be eliminated via business DTOs/DSLs?**
3. **What are the exact engine and version?** How are method/function/type/bean/constructor features configured?
4. **Is direct instance method invocation truly blocked?** Are negative tests present?
5. **Do custom method resolvers, extension functions, or namespace helpers** still grant unintended privileges?
6. **Can property accessors** trigger getters/lazy loading/remote I/O?
7. **Is the root context** strictly a data-only DTO without requests/sessions/configs/repositories/secrets?
8. **Can nested properties/map keys** expose out-of-schema data?
9. **Does the AST/grammar** allowlist nodes/fields/operators rather than only blacklisting method names?
10. **Are regexes, projections, collection traversals, and numeric constants** cost-bounded?
11. **Is the result type** verified before business use?
12. **Is authorization** decided by the server separately from rules editable by beneficiaries?
13. **Do stored rules** have versions, ownership, audits, and runtime revalidation?
14. **Does the runtime** hold minimal OS/DB/network/secret privileges?
15. **Are timeouts, CPU, memory, concurrency, and output** bounds enforced?
16. **Do error/logging paths** avoid printing full expression contexts or sensitive data?
17. **Do expression results** flow into HTML, SQL, shells, templates, or LLM workflows needing downstream protection?
18. **Do framework/engine upgrades** re-run regression tests for method access and type/bean/function resolution?

**A single configuration line to "disable method invocation" is necessary in many designs, yet meaningful only alongside a minimal context and a controlled language.**

## 24. Summary

**Disabling method invocation** aims to stop expression authors from freely invoking methods on objects in the evaluation environment. With Spring SpEL, a suitable approach for simple data reads can use **`SimpleEvaluationContext.forReadOnlyDataBinding().build()`** without enabling **`withInstanceMethods()`**, paired with a **view DTO exposing only needed public properties**.

Nevertheless, **property reads can invoke getters inside the runtime**; expressions without method calls can still reach out-of-scope data, consume resources, or yield wrong business results. Therefore, blocking method calls **does not replace** grammar/AST allowlists, data permissions, resource bounds, runtime privileges, and output encoding.

When business logic only needs comparison conditions, prefer **schema-backed DTOs/DSLs and server-owned code evaluators**, avoiding powerful expression source code. If expressions must be accepted, constrain **who can write rules**, **what they can read**, **what they can invoke**, and **which actions they can decide**, testing both permitted and rejected cases.

The most important review question: **"Can this expression evaluate only approved values, or can it still do more than business logic requires via methods, properties, functions, types, or host APIs?"**
