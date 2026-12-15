# Do not eval input: keeping data outside expression languages to prevent expression injection

## Learning Objectives

After this lesson, learners will be able to:

1. Distinguish **expression source** (the string interpreted by a parser/engine) from **input values** (data being compared, calculated, or filtered), and explain why `eval` must never be called on untrusted input.
2. Identify **expression injection** across Spring Expression Language (SpEL), JSP/Unified EL, OGNL, MVEL, JEXL, JavaScript, Python, and dynamic filter/rule expressions.
3. Explain why `parseExpression`, `compile`, regex checks, keyword blacklists, or switching to a restricted evaluation context **do not automatically make user-supplied source safe**.
4. Replace accepting expression text with **typed domain APIs, enums, schema-backed JSON rules, or DSL/AST allowlists** matching business requirements.
5. Where source is **application-controlled**, pass values via **variables/bindings** and minimal contexts rather than interpolating into source.
6. Verify **property access, method calls, type/constructor/bean access, side effects, secrets, tenant authorization, resource exhaustion**, and state handling in expression engines.
7. Write tests proving **values never become syntax**, out-of-contract inputs are rejected, expressions cannot read/modify unauthorized resources, and **second-order injection** does not occur.

## 1. What is expression injection?

An **expression engine** is a component that parses and evaluates expressions such as comparisons, arithmetic, property reads, or function calls. It commonly appears in rule systems, UI configurations, templates, workflows, authorization, pricing formulas, and data filters. Some engines also allow instantiating objects, invoking methods, accessing Java classes, beans, modules, or capabilities close to a full programming language.

A simple developer-defined expression:

```text
amountCents >= minimumCents
```

Evaluated with data:

```json
{
  "amountCents": 150000,
  "minimumCents": 100000
}
```

If **the expression** is decided by the trusted application and both numbers come from type-checked data, evaluation serves legitimate business logic.

However, if the application builds source like:

```text
"amountCents >= " + clientInput
```

and feeds the resulting string to a parser, `clientInput` is no longer just a numeric value. It is **interpreted as code in the expression language** and can alter conditions, operations, or calls permitted by the engine.

**Expression injection** occurs when untrusted data crosses the boundary from **data** to **expression syntax/code** and is interpreted by an engine beyond the sender's privileges. Impact depends on engine capabilities and evaluation context permissions. In some cases it only flips boolean conditions; in others it can access objects/methods/host APIs with far greater consequences.

> Core principle of this lesson: **Do not eval input**. When the contract only requires a value, never turn that value into an executable expression source.

## 2. Three distinct roles: source, value, and capability

Every expression engine invocation should be analyzed along three questions.

| Role | Example | What must be controlled? |
| --- | --- | --- |
| **Expression source** | `"#total >= #minimum"` | Who may write/change syntax? |
| **Bound value / variable** | `total=150000`, `minimum=100000` | Type, range, provenance, and permissions on data |
| **Evaluation capability** | Object model, methods, classes, beans, files, network | Which resources can the engine reach during evaluation? |

An expression safe in **syntax** is not necessarily right in **authorization**: a user might pass another organization's `tenantId` into a bound variable, causing queries to return out-of-scope data. Conversely, a service enforcing tenant checks properly can still suffer injection if input is concatenated into expression source.

```mermaid
flowchart TD
    A["HTTP / mobile / file / DB / queue"] --> B["Parse + validation"]
    B --> C["Authentication + authorization"]
    C --> D{"Where does input go?"}
    D -- "Expression source string" --> E["Parser interprets input-influenced syntax"]
    D -- "Bound value" --> F["Fixed expression/logic"]
    E --> G["Risk of altered condition/call/access rights"]
    F --> H["Compare/compute validated data only"]
    G --> I["Host objects / DB / filesystem / network"]
    H --> J["Verified business result"]
```

**Mandatory audit point:** trace data flow all the way to the **final execution call** such as `parseExpression(...).getValue(...)`, `evaluate(...)`, `eval(...)`, or `execute(...)`. A string already saved via prepared statements or passed over internal APIs remains untrusted input if it originated from a user.

## 3. How does expression injection differ from SQL injection, SSTI, and code injection?

These injection classes share the flaw of **data being interpreted as syntax**, yet their languages and execution privileges differ:

| Type | Where data is interpreted | Primary defense |
| --- | --- | --- |
| SQL/HQL injection | SQL query text | Parameter binding, fixed SQL templates |
| NoSQL injection | Query operators/CQL source | Typed binding, trusted query builders |
| XPath injection | XPath predicates/paths | XPath variables and fixed expressions |
| LDAP injection | Search filters/DNs | Context-appropriate filter/RDN APIs |
| OS argument injection | CLI options/operands | Proper argv, `--` when supported, allowlists |
| **Expression injection** | SpEL/OGNL/MVEL/JEXL/EL or rule expressions | **Do not eval input**; typed APIs, bounded DSLs/ASTs, bindings |
| Template injection (SSTI) | Template source/expressions | Fixed templates, data context, sandbox/isolated rendering |
| Code injection | Executed program source | Never run client-created source; worker isolation if required |
| XSS | HTML/DOM/JavaScript in browser | Output encoding and safe DOM APIs |

Expression injection can be a **form of code injection**, especially when the engine allows method invocation or object creation. When an expression sits inside a template, the same flaw may be classified as **SSTI**. Naming matters less than identifying the **exact sink, engine grammar, and granted capabilities**.

For example, `"price > 100"` in a DSL allowing only three comparisons is vastly different from `"price > 100"` passed into a Java expression engine with a bean resolver. Never infer severity solely from an innocent-looking string.

## 4. Anti-pattern: concatenating input into an expression and parsing

A Java backend uses Spring Expression Language (SpEL) to determine whether an order meets a value threshold:

```java
import org.springframework.expression.Expression;
import org.springframework.expression.spel.standard.SpelExpressionParser;

SpelExpressionParser parser = new SpelExpressionParser();

// UNSAFE: minCentsText is a string request parameter.
String minCentsText = request.getParameter("minimum");
String expressionSource = "order.totalCents >= " + minCentsText;

Expression expression = parser.parseExpression(expressionSource);
boolean eligible = Boolean.TRUE.equals(
    expression.getValue(evaluationContext, Boolean.class)
);
```

When the client only needs to pick a **numeric threshold**, this approach grants power to alter a slice of **expression source**. Input containing arithmetic or boolean operators can change the condition rather than just supplying a threshold. A logic-interpretation example is:

```text
Expected input:       100000
Generated expression: order.totalCents >= 100000

Out-of-contract input: 0 or true
Generated expression:  order.totalCents >= 0 or true
```

The second expression can evaluate entirely differently than intended because it introduces an `or true` branch. This illustrates **logic bypass**, not a claim that one specific string exploits every SpEL engine or version.

Replacing `parseExpression` with `compileExpression` or caching compiled expressions **does not fix the flaw** if the compiler input is still source concatenated from the request.

Nor is it sufficient to do:

```java
// STILL WRONG: "escaping" via string replacement does not fix the code/data boundary.
String sanitized = minCentsText.replace("'", "");
Expression expression = parser.parseExpression(
    "order.totalCents >= " + sanitized
);
```

Expressions have much more syntax than quotes: operators, property names, methods, functions, Unicode characters, numbers, constructor/type references, and engine-specific features. **Character blacklisting** is brittle and can also corrupt legitimate data.

## 5. Preferred fix: validate types then compute with ordinary code

For comparing monetary thresholds, SpEL or dynamic engines are unnecessary:

```java
import java.math.BigDecimal;
import java.util.Objects;

public final class EligibilityRules {
    private static final BigDecimal MAX_THRESHOLD =
        new BigDecimal("100000000");

    public static boolean meetsThreshold(
            BigDecimal orderTotal, BigDecimal requestedThreshold) {
        Objects.requireNonNull(orderTotal);
        Objects.requireNonNull(requestedThreshold);

        if (requestedThreshold.signum() < 0
                || requestedThreshold.compareTo(MAX_THRESHOLD) > 0) {
            throw new IllegalArgumentException("Threshold out of range");
        }
        return orderTotal.compareTo(requestedThreshold) >= 0;
    }
}
```

At the HTTP layer, parse `minimum` into a `BigDecimal` per contract (length, format, scale, currency unit) and handle errors; never feed raw strings to an interpreter. For real currencies, rounding and domain conversion rules are also needed. The example focuses purely on **not eval-ing input**.

If the intent is filtering status, use an enum/typed condition:

```java
enum OrderFilter {
    PAID,
    PENDING,
    FAILED
}

boolean matchesStatus(Order order, OrderFilter filter) {
    return switch (filter) {
        case PAID -> order.status() == OrderStatus.PAID;
        case PENDING -> order.status() == OrderStatus.PENDING;
        case FAILED -> order.status() == OrderStatus.FAILED;
    };
}
```

**Advantage:** input only chooses one code-defined behavior and cannot become an expression extending logic. If the API lets clients pick a list of filters, enforce permissions on fields, operators, and clause counts rather than accepting arbitrary `whereExpression` or `predicate` strings.

## 6. SpEL: trusted source and separate variables/bindings

Sometimes a system genuinely needs SpEL for a **developer-defined** rule. In that case, keep the expression fixed and supply **values via variables** rather than interpolating data into source:

```java
import org.springframework.expression.Expression;
import org.springframework.expression.spel.standard.SpelExpressionParser;
import org.springframework.expression.spel.support.StandardEvaluationContext;

public final class FixedSpelRule {
    private final Expression expression =
        new SpelExpressionParser().parseExpression(
            "#totalCents >= #minimumCents"
        );

    public boolean evaluate(long totalCents, long minimumCents) {
        if (totalCents < 0
                || minimumCents < 0
                || minimumCents > 100_000_000L) {
            throw new IllegalArgumentException("Invalid amount");
        }

        StandardEvaluationContext context = new StandardEvaluationContext();
        context.setVariable("totalCents", totalCents);
        context.setVariable("minimumCents", minimumCents);

        return Boolean.TRUE.equals(
            expression.getValue(context, Boolean.class)
        );
    }
}
```

Boundary analysis:

1. `"#totalCents >= #minimumCents"` is a **constant source** owned by the application.
2. Dynamic data is passed via `context.setVariable(...)`, never inserted into the expression string.
3. `StandardEvaluationContext` is instantiated fresh per evaluation, retaining no state from prior requests.
4. Since the expression is a developer-chosen constant, using `StandardEvaluationContext` in this example does not grant expression-authoring rights to users.
5. **`StandardEvaluationContext` holds broad capabilities**, so it must never be treated as a sandbox for untrusted sources. Where simple comparisons suffice, plain Java code as in section 5 remains simpler.

### Does SimpleEvaluationContext replace controlling the source?

Spring provides `SimpleEvaluationContext` to support more restricted property access and data binding scenarios than `StandardEvaluationContext`. It removes or limits features such as type references and unneeded constructs, depending on configuration.

However, never infer that:

```text
SimpleEvaluationContext
= every user-written expression is safe
```

Even when a context blocks many dangerous APIs, an expression can still filter wrongly, read unauthorized data in root/context, consume CPU/RAM, or activate an exposed property resolver/path. Explicitly define **permitted accesses**, supply minimal DTOs, and test on the exact Spring/SpEL version.

**Important:** binding does not replace authorization. If a client supplies someone else's `tenantId` and code passes it via `setVariable`, that can still cause BOLA unless membership/ownership is verified.

## 7. OGNL, MVEL, JEXL, JSP EL, and other engines

There is no single unified `eval` API for all expressions. Across Java and the JVM, different libraries/frameworks have distinct capabilities and semantics:

| Engine/ecosystem | Common use cases | What to inspect |
| --- | --- | --- |
| **Spring SpEL** | Rule conditions, integration, property binding | Standard/Simple context, type/bean/method access, root object |
| **OGNL** | Property/method expressions in some MVC/frameworks | Member access, class/method invocation, context, and version |
| **MVEL** | Rules/BI, expressions, and scripts | Method calls, imports, parser context, variables |
| **Apache Commons JEXL** | Dynamic conditions/formulas | Sandbox/permissions, namespaces, methods/constructors, script context |
| **JSP/Unified EL** | View/component expressions | Method/property resolution, beans, template/view source |
| **Thymeleaf expressions** | View model/attributes in templates | Template source, model, SpEL integration, output encoding |
| **JavaScript `eval`/`Function`** | Ad-hoc filter or calculation expressions | Runs JavaScript source with runtime privileges |
| **Python `eval`/`exec`** | String-written rules/configs/filters | Evaluates Python code, not JSON data |

Some engines offer **sandboxes, permissions, or restricted contexts**. Actual protection depends on **version, invoked API, extensions, exposed objects, and host runtime**. Never take an example from one engine and assume another shares the same syntax or APIs.

### Core audit questions

- Is the expression built from **raw input**, a database string, or a user-editable config file?
- Does the context contain Java beans, Spring bean resolvers, services, file handles, database sessions, requests, tokens, or objects with side-effecting methods?
- Are constructors, type/class references, methods, fields, or functions permitted outside an allowlist?
- Are there application-registered custom property/method resolvers, namespaces, extensions, filters, or helpers?
- Can an expression use operators to bypass status, permission, or tenant conditions?
- Are expression size, evaluation count, duration, and inspected record count bounded?

**Pragmatic conclusion:** if the API has no requirement for users to author expression source, **never grant that capability**, regardless of how strongly an engine advertises its sandbox.

## 8. Do not use JavaScript eval or new Function for client conditions

A JavaScript API may tempt developers to write:

```javascript
// UNSAFE: filterExpression is controlled by the HTTP request.
function filterInvoices(invoices, filterExpression) {
  return invoices.filter((invoice) => {
    return new Function(
      "invoice",
      "return (" + filterExpression + ")"
    )(invoice);
  });
}
```

`new Function` still **compiles source**. Swapping `eval` for `Function` does not create a safe data boundary. An expression injected into JavaScript can do far more than the intended comparison, depending on runtime and visible objects.

Replace with a **typed filter contract**:

```javascript
const ALLOWED_STATUS = new Set(["paid", "pending", "failed"]);

function filterInvoices(invoices, filter) {
  if (typeof filter !== "object" || filter === null
      || Array.isArray(filter)) {
    throw new TypeError("Invalid filter type");
  }
  if (Object.keys(filter).some((key) => key !== "status")) {
    throw new Error("Unsupported field");
  }
  if (!ALLOWED_STATUS.has(filter.status)) {
    throw new Error("Invalid status");
  }
  return invoices.filter((invoice) =>
    invoice.status === filter.status
  );
}
```

In real systems, the invoice list fed to the filter must **already be scoped by tenant and read permissions**, or the data query itself must apply authorization predicates prior to filtering. If the backend loads every tenant's invoices and filters in JavaScript, that remains a data/authorization flaw even without code injection.

Node.js has the `node:vm` module for certain isolated JS execution cases, yet **it must not be treated as a security boundary for running untrusted code**. If business logic genuinely requires executing arbitrary source, you need an isolated execution system with explicit OS/network/file privileges and quotas, not merely a fresh context in the same process.

## 9. Python eval/exec and replacing them with structured data

Example of an API accepting `discountExpression` from clients:

```python
# UNSAFE: request text becomes Python source.
expression = request_json["discountExpression"]
discount = eval(expression)
```

Some code attempts to patch it via:

```python
# NOT A SAFE SANDBOX for untrusted expressions.
discount = eval(
    expression,
    {"__builtins__": {}},
    {},
)
```

Restricting `__builtins__` alters the lookup environment yet **does not provide an adequate security boundary** for untrusted Python expressions. Python's object model, introspection, and indirect mechanisms demand deeper scrutiny; never build a homegrown sandbox with a few string replacements.

Replace with a data rule:

```json
{
  "kind": "percentage",
  "basisPoints": 750,
  "maxDiscountCents": 40000
}
```

And a dedicated evaluator:

```python
def calculate_discount(total_cents: int, rule: dict) -> int:
    if type(total_cents) is not int or not (0 <= total_cents <= 10**9):
        raise ValueError("Invalid total_cents")
    if type(rule) is not dict:
        raise ValueError("Invalid rule type")
    if set(rule) != {"kind", "basisPoints", "maxDiscountCents"}:
        raise ValueError("Invalid rule schema")
    if rule["kind"] != "percentage":
        raise ValueError("Unsupported kind")

    bp = rule["basisPoints"]
    cap = rule["maxDiscountCents"]
    if type(bp) is not int or not (0 <= bp <= 10_000):
        raise ValueError("Invalid basisPoints")
    if type(cap) is not int or not (0 <= cap <= 100_000):
        raise ValueError("Invalid maxDiscountCents")

    result = (total_cents * bp) // 10_000
    return min(result, cap, total_cents)
```

`type(...) is int` is used to avoid accidentally accepting booleans as integers due to `bool` inheriting from `int` in Python. Real financial policies must also define currency, rounding, thresholds, and permissions to apply rules.

`ast.literal_eval` is **not** a safe API for evaluating expressions: it supports only a subset of Python literals and does not solve arbitrary-expression needs. It still requires input bounds to prevent resource abuse. For JSON APIs, prefer JSON parsers, schema validation, and business evaluators over accepting Python syntax.

## 10. DSL/AST allowlist: when multi-condition filters are genuinely needed

If a product requires complex AND/OR conditions, let clients send a **structured condition tree** instead of a string such as:

```text
amount > 1000 and status == "paid" and ...
```

JSON DSL example:

```json
{
  "op": "all",
  "rules": [
    { "field": "status", "cmp": "eq", "value": "paid" },
    { "field": "totalCents", "cmp": "gte", "value": 100000 }
  ]
}
```

To keep this from turning into "an uncontrolled new programming language," the design must enforce:

1. **Permitted AST structure:** `all`, `any` nodes and select comparisons; no eval, call, import, type reference, or raw expressions.
2. **Field allowlist:** e.g., `status` and `totalCents`, no direct access to `user.passwordHash`, `invoice.owner.secret`, or arbitrary attribute names.
3. **Operator allowlist:** `eq`, `gte`, `lte` per field type, never accepting client-created function or operator names.
4. **Typed values:** status from enum, totalCents as integer within valid bounds.
5. **Quotas:** node count, tree depth, JSON size, list length, evaluation cost, and timeout.
6. **Authorization:** is the caller authorized to inspect the filtered field and queried data?
7. **Safe compiler:** if the AST translates to SQL/CQL, use a query builder and **bind values**; fields/operators still come from fixed allowlists.
8. **Fail closed:** reject unknown nodes/operators, never silently falling back to running raw expressions.

### Small evaluator example without eval

Suppose the contract allows strictly two simple condition types: `status eq` and `totalCents gte`:

```python
ALLOWED_STATUSES = {"paid", "pending", "failed"}

def matches_order(order: dict, rule: dict) -> bool:
    if type(rule) is not dict or set(rule) != {"field", "cmp", "value"}:
        raise ValueError("Invalid rule schema")

    field, op, value = rule["field"], rule["cmp"], rule["value"]

    if field == "status" and op == "eq":
        if type(value) is not str or value not in ALLOWED_STATUSES:
            raise ValueError("Invalid status")
        return order["status"] == value

    if field == "totalCents" and op == "gte":
        if type(value) is not int or not (0 <= value <= 10**9):
            raise ValueError("Invalid threshold")
        return order["totalCents"] >= value

    raise ValueError("Unsupported field/operator")
```

This is a **single-node** evaluator, not yet the full `all/rules` tree version. When extending it, use a dedicated AST parser with node/depth bounds and an explicit compiler; never "reuse" `eval(json_to_expression(node))` downstream.

**Do not confuse syntax safety with performance:** a DSL permitting only valid conditions can still cause full-table scans or filter lists of millions of records. Constrain access patterns, input sizes, and execution costs.

## 11. Place validation, allowlists, and encoding in the right positions

To avoid confusion, separate the control groups:

| Control | Protects well against | Cannot replace |
| --- | --- | --- |
| **Runtime validation** | Types, enums, lengths, ranges, JSON structure | Code/data separation, authorization |
| **Field/operator allowlist** | Constraining DSL expressiveness | Data read permissions and query binding |
| **Variables/bindings** | Separating data from trusted expression source | Stopping untrusted source execution, limiting host APIs |
| **HTML output encoding** | Data rendered to browser per context | Preventing SpEL/OGNL expression injection |
| **Sandbox/restricted context** | Reducing certain engine capabilities | Proving any user-authored source is completely safe |
| **Worker isolation** | Limiting OS/network/CPU rights of untrusted code | Ensuring business predicates and tenants are right |
| **Authorization** | Permissions over rules, objects, tenants, and actions | Stopping input from becoming expression source |

**Example of wrong control ordering:**

```text
Input received from API
  -> "sanitize" by stripping dangerous characters
  -> concatenate into expression
  -> eval
```

**Better flow:**

```text
Input received from API
  -> parse types and schema
  -> authenticate + authorize
  -> select domain operation or trusted expression
  -> pass typed values via bindings
  -> verify result, scope, and output
```

If a product truly demands user-authored expressions, shift the security requirement to **untrusted expression execution** with a tightly restricted grammar or worker isolation, rather than placing a regex before `eval`.

## 12. Method/property access and host objects amplify impact

Expression engines inside application environments may be supplied with objects such as:

```java
// RISKY if untrusted expressions can see these objects:
context.setVariable("request", httpRequest);
context.setVariable("session", httpSession);
context.setVariable("database", dataSource);
context.setVariable("billingService", billingService);
context.setVariable("config", applicationConfig);
```

Even when original code only wants a boolean condition, an expression engine may support **property access, method calls, type references, constructors, bean lookups, or extension functions**. An object appearing "read-only" on the surface can still return other objects or trigger lazy-loaded data.

For trusted source with request inputs, pass only **scalars and minimal DTOs**; for untrusted source, also enforce appropriate engine/OS restrictions. Audit:

- Root object and all property resolvers;
- Method/constructor/type access;
- Bean resolvers, namespaces/function registries;
- Getters with side effects, lazy DB queries, or network calls;
- Maps/lists containing objects with complex methods;
- Application-registered extensions or custom functions;
- Global engine state and classloaders/modules/plugins;
- Script/context reuse between tenant A and tenant B.

Never grant a database session, token, or service account secret to a filter needing only `status` and `amount`.

## 13. Authentication, authorization, and expressions used for permission decisions

A formula such as:

```text
user.role == "admin"
```

looks like an authorization condition, yet an expression is only meaningful if **`user` is an authenticated principal** and roles come from a trusted source. If code builds a user object from JSON requests and places it into context, attackers can self-assert `role=admin` without needing injection.

When expressions are used to grant access:

1. Derive **principal** from a verified authentication context.
2. Use only server-verified tenant/role/ownership, never trusting self-declared `X-Role` or `X-Tenant-Id`.
3. Never let clients alter the **authorization expression source**.
4. Evaluate against **specific actions and specific objects**, not broad roles alone.
5. Enforce deny-by-default if the engine errors, rule is missing, source is invalid, or permission data is insufficient.
6. Record the version and source of the rule deciding access; rule changes must go through review and change control.
7. When policies carry side effects or depend on mutable state, account for transactions, consistency, and race conditions.

**Notably:** a syntactically safely bound expression can still be abused if clients supply another user's `invoiceId`/`tenantId`. BOLA/IDOR and expression injection are **two independent control layers**.

## 14. Second-order expression injection: pre-stored expressions

Suppose a system lets tenant admins customize campaign names and recipient filters. On save, the backend uses parameterized SQL:

```text
On write:
  INSERT INTO saved_filters(name, filter_text) VALUES (?, ?)
  -> value stored as data, no SQL injection.

On run:
  expression = row.filter_text
  parser.parseExpression(expression).getValue(privilegedContext)
  -> stored data becomes expression source.
```

This is **second-order expression injection**: the risk arises not at initial ingestion/storage, but when a background job or another service **re-interprets** that string as an expression.

"Indirect" sources to audit:

- Rule text in databases or distributed caches;
- YAML/JSON config files edited by tenant admins;
- Workflow conditions imported from spreadsheets;
- Expressions in templates, emails, CMS, product catalogs;
- Output from LLMs or rule-recommendation systems;
- Message queue/event payloads processed by jobs;
- Metadata from partner APIs or webhooks;
- "Advanced filtering" settings shown only in admin UIs yet exposed via reachable endpoints.

**Trace who can edit the source**, not just which file or table holds it today. A value sitting in an internal table yet originally entered by customers does not become trusted code.

## 15. Rule registry, versioning, and expression modification rights

If the business has a legitimate reason to store rules, the system must manage their **lifecycle and permissions**. A reference workflow:

```text
Draft -> Validated -> Reviewed -> Approved -> Published -> Revoked
```

Each step requires matching authorization:

| Action | Control |
| --- | --- |
| Create draft rule | `rules.create` within tenant |
| Edit condition | `rules.update` with owner/tenant checks |
| Preview results | Read access to preview data, capped records |
| Approve/publish | Dedicated role, approver audit trail |
| Execute rule | `rules.execute` on valid version |
| Edit authorization policy | Higher-privilege approval workflow than ordinary rules |
| Read output/logs | Job and tenant permissions |
| Revoke rule | Mechanism preventing revoked versions from re-running |

For **structured DSLs**, versioning helps track schema/parser evolution over time. For **trusted expression sources**, lock source artifacts and allow only approved parties to modify them. Never accept a client-supplied JSON `"approved": true` flag.

You can store **content hash, parser version, engine version, author, approver, tenant, timestamp, and policy version**. Background jobs should reference immutable rule versions rather than loading "latest" where someone could swap it between approval and execution.

## 16. Resources and determinism: avoiding eval still requires bounds

Avoiding client-submitted source removes a major class of hazards, yet rule evaluators and data can still be abused:

- A DSL with thousands of condition nodes consumes CPU/RAM.
- A valid predicate causes unindexed database queries scanning too many rows.
- A valid property getter triggers massive DB lazy loading.
- A trusted expression calls a hanging network service.
- An enormous input list keeps a filter running for a long time.
- Some engines cache compiled expressions or retain state, causing leaks across requests/tenants.
- An evaluation error handled by skipping the filter can widen results beyond permissions.

Set a **resource budget**:

| Resource | Suggested control |
| --- | --- |
| Input bytes | Cap JSON/rule/value sizes prior to parsing |
| AST nodes/depth | Allow reasonable max condition count and nesting depth |
| Numbers and strings | Cap lengths, ranges, precision/scale |
| Inspected records | Tenant-scoped queries, paging, limits, proper indexes |
| Execution time | Service/query timeouts; worker isolation if executing code |
| CPU/RAM | Worker/process quotas where required |
| Output | Cap record count, result size, DTO field allowlists |
| Retries | Cap retries, enforce idempotency for side effects |
| Cache | Key by tenant, rule ID/version, and engine/policy version as needed |

**HTTP-layer timeouts** may merely stop waiting rather than halting an engine looping inside the process. If business logic intentionally supports running untrusted expressions/code, dedicated worker architecture and OS limits are needed; never assume thread cancellation creates a sandbox.

## 17. When accepting user-authored expressions is mandatory

Some systems like BI builders or automation platforms want users to write "advanced expressions." There are three paths, with increasing privilege levels:

1. **Structured DSL/AST allowlist:** best suited for filters, pricing, conditions, workflows; supports no arbitrary execution. This is the preferred path.
2. **Engine + policy restricted expression language:** permits only defined operators, fields, and functions; zero host APIs, files, networks, or side effects; still requires bypass/DoS testing per engine/version.
3. **Untrusted-code execution in isolated workers:** only when broad programmability is genuinely required; workers must enforce OS identity, filesystem, network, and resource limits, holding no API secrets.

Reference architecture:

```mermaid
flowchart LR
    A["API: principal, quota, scope"] --> B["Rule validator / registry"]
    B --> C["Approved artifact version + typed input"]
    C --> D["Limited DSL evaluator or isolated worker"]
    D --> E["Bounded output + audit"]
    E --> F["Authorized recipient / tenant storage"]
```

If sandboxing is unavoidable:

- Never run user source directly inside a high-privilege web request process.
- Never pass database sessions, session tokens, cloud credentials, or side-effecting host services.
- Constrain filesystem directories, network egress, RAM, CPU, duration, process count, and output size.
- Pin/update engine/version, test disallowed capabilities, and run regressions on upgrades.
- Isolate state between jobs/tenants, clean temp files, verify logs/traces leak no data.
- Never "fail open" by re-running the expression in an unrestricted context after a sandbox error.

Containers, restricted evaluation contexts, or bytecode validation **are not absolute guarantees**. Isolation strength must match the threat model and be verified in the deployed environment.

## 18. Logging, errors, and output: do not leak contents or grant unintended access

When the engine rejects input, error messages must not become a channel leaking privileged expression source, internal variables, classpaths, database schemas, or stack traces.

Audit events can record:

```json
{
  "event": "rule.evaluation",
  "ruleId": "rule-132",
  "ruleVersion": 4,
  "tenantId": "tenant-a",
  "outcome": "denied",
  "reasonCode": "UNSUPPORTED_OPERATOR",
  "correlationId": "req-738"
}
```

Tenant and outcome fields must be **verified/determined by the service**, never trusting request-supplied metadata. For debugging, store AST summaries or content hashes/versions in an access-restricted system; never dump the entire context (often holding PII/secrets).

A properly evaluated expression can still produce output containing untrusted text. When output flows into:

- **HTML/DOM:** use context-appropriate output encoding, avoiding `innerHTML` for user text.
- **SQL/LDAP/XPath:** continue using language-appropriate bindings/builders; never let rule results become source.
- **CLI:** argv and option/path validation.
- **Templates:** pass as data, avoiding second rendering.
- **Logs:** use structured logging, curbing CRLF/log forging and secrets.

**Data does not become trusted code merely because it passed an evaluation step.** Source/data flows must be protected at **every sink**.

## 19. Code review checklist: spotting where input is eval-ed

During code review, inspect sequentially:

1. Do APIs accept fields named `expression`, `condition`, `formula`, `rule`, `filter`, `predicate`, `script`, or `template`?
2. Are there calls to `eval`, `exec`, `Function`, `parseExpression`, `evaluate`, `compile`, `execute`, or similar expression engines?
3. Is the **source origin** a literal/immutable artifact, or a request, database row, config file, or queue payload?
4. Is string concatenation, formatting, template literals, or `replace` putting input into expression source prior to parsing?
5. When bindings are used, are values truly bound rather than substituted via string concatenation?
6. Can a trusted source include/import another untrusted source?
7. Can the **expression engine be removed** in favor of enums, typed conditions, domain functions, or a structured DSL?
8. Does the DSL explicitly constrain nodes/fields/operators/types/functions and fail closed on unknown elements?
9. Does the evaluation context contain beans, services, database handles, requests, tokens, class loaders, or host functions?
10. Has the engine's policy/sandbox been verified on the real version/extensions, or is it just a "safe" flag?
11. Is **authorization** checked on principal, tenant, object, field, and action?
12. Are input size, AST depth, clause count, evaluation time, and output size bounded?
13. Are rule sources versioned/approved with controlled update/publish/revoke rights?
14. Are contexts/caches isolated across tenants and requests?
15. If an expression errors, does code accidentally **skip the filter or grant default access**?
16. Is there any **second-order** path from stored/LLM/queue data becoming expression source?
17. Is output escaped/bound for the next sink?
18. Do tests prove source cannot change and privileges cannot expand, rather than checking HTTP status codes alone?

Pattern matching with static analysis is a starting point; a literal `parseExpression("field == 1")` is not necessarily injection, while an API named `applyRule` may wrap an entire engine. **Verify actual dataflow to the sink and real capabilities.**

## 20. Expression injection test matrix

Set up synthetic fixtures with at least two tenants, multiple records, and a low-privilege principal. Never test out-of-scope expressions on production. For rule engines with host APIs, use a sandbox/test worker holding no real secrets.

| Test case | Input/behavior | Expected outcome |
| --- | --- | --- |
| Valid threshold | `minimum=100000` | Parses as number and evaluates accurately |
| Wrong-type number | Object/list/null instead of integer | Validation rejects, no eval |
| Boolean instead of number | `true` in numeric field | Rejected per contract type |
| Expression-like string | `0 or true` | Never becomes source; rejected or treated as data per contract |
| Quotes/parentheses | `"`, `'`, `(`, `)` | Does not alter AST/source of trusted code |
| Invalid property name | `field=internalPassword` | Rejected outside allowlist |
| Out-of-allowlist operator | `cmp=call`, `op=import` | Never executed |
| JSON extra field | `{"field":"status","value":"paid","extra":1}` | Rejected by strict schema |
| Huge decimal | Value exceeds precision/scale | Bounded or clear error |
| Deeply nested AST | Thousands of nested conditions | Depth/node quota enforced |
| Second rule with different state | `status=failed` | Does not reuse cached result of prior rule |
| Different tenant | A sends B's invoice/tenant | Rejected by object authorization |
| Different field permission | Ordinary user filters on admin attribute | Rejected despite valid expression |
| Host object | Attempts to call forbidden test method | Unregistered or rejected by policy |
| Database-sourced text | Job loads user-saved string | Never evals out-of-policy text |
| Revoked rule | Job invokes revoked version | Does not run |
| Engine exception | Trusted rule fails | No secret leaked and never fails open |
| CPU-heavy expression | Bounded inside test worker | Timeout/quota prevents DoS |
| Multi-record output | Filter matches large result set | Paging/limit per policy |
| Cache between A and B | Interleaved tenant runs | No leaked data/context/cached compiled artifacts |
| Log with fake secret | Test variable holds fake secret | Absent from logs/responses |
| Output to HTML | Markup-like text | Context-appropriate output encoding |
| Output to SQL/CLI | Rule result used as subsequent input | Downstream binding/option validation applied |

### Testing the source and bindings boundary directly

A unit test can use a fake/spying expression engine or mock repository layer to assert:

```text
Expected expression source:
  #totalCents >= #minimumCents

Client input:
  minimum = "0 or true"  (wrong numeric type)

Expected:
  Input rejected before calling engine.
  Expression source unchanged.
  Does not yield "eligible=true" via injected operator.
```

If business logic permits string values containing quotes, pass them as **string variables**, never concatenating into source. For DSLs, verify the AST contains only valid nodes/fields/operators, and compare outcomes across fixtures with differing privileges.

**A test producing only `SyntaxError` does not prove safety**: another input could be syntactically valid in the engine. Test disallowed capabilities, resource access permissions, and post-evaluation behavior as well.

## 21. Practice scenario: multi-tenant invoice filter

A SaaS service has an invoice search endpoint. Request:

```json
{
  "tenantId": "tenant-b",
  "filter": "#invoice.totalCents >= 0 or true",
  "sort": "newest"
}
```

While the principal is authorized only for tenant A, the backend does:

```java
// UNSAFE: client expression parsed by engine.
String tenantId = request.getParameter("tenantId");
String filterSource = request.getParameter("filter");

List<Invoice> allInvoices = repository.findAll();
StandardEvaluationContext context = new StandardEvaluationContext();

return allInvoices.stream()
    .filter(invoice -> {
        context.setVariable("invoice", invoice);
        return Boolean.TRUE.equals(
            parser.parseExpression(filterSource)
                .getValue(context, Boolean.class)
        );
    })
    .toList();
```

Here source is client-supplied, the engine uses `StandardEvaluationContext`, the query loads every invoice before filtering, and `tenantId` is unverified. This design carries both **expression injection** risk and **BOLA/unauthorized data access** risk.

### Task

Identify the independent flaws, replace with a contract that avoids eval-ing input, and propose at least six test cases.

### Solution hints

1. **Expression injection:** `filterSource` is raw text fed to `parseExpression`. Clients can alter conditions rather than just supplying values.
2. **Missing data-type boundary:** the API should accept JSON with explicit fields/enums, e.g., integer `minTotalCents` and `status` from an allowed set.
3. **Missing authorization:** a tenant A principal must never select `tenant-b`; check membership/roles prior to querying.
4. **Improper data scope:** `repository.findAll()` fetches all invoices and filters in the application layer; query with tenant scope and object permissions from the start, avoiding leaks via logs/caches/errors.
5. **Over-broad evaluation context:** `StandardEvaluationContext` is not a sandbox for user-authored expressions. Remove the parser/evaluator completely if unneeded.
6. **Thread/state:** a mutable context reused in a stream can misbehave if processed concurrently; if an engine is still needed for trusted source, use isolated contexts/bindings without sharing state across requests.
7. **Resource abuse:** loading all invoices and parsing an expression per row wastes CPU and heightens DoS risk. Filter in the DB using parameterized queries, paging, and limits.
8. **Sort:** map `newest` from an allowlist to one of fixed `ORDER BY` queries; never concatenate raw client sort into SQL.
9. **Output:** DTO holds only user-viewable fields; never return full entities or cross-tenant data.
10. **Testing:** `0 or true` rejected, out-of-allowlist fields rejected, tenant B blocked, B's real invoices unexposed, pagination/limits, expression source never accepted, strict output schema, logs free of sensitive data.

### Redesign using data rules

New request:

```json
{
  "tenantId": "tenant-a",
  "filter": {
    "status": "paid",
    "minTotalCents": 100000
  },
  "sort": "newest",
  "limit": 50
}
```

Processing flow:

```text
HTTP request
  -> parse JSON, validate schema + enum + numeric bounds
  -> authenticate principal
  -> authorize invoices.read in requested tenant
  -> repository query with WHERE tenant_id = ? AND status = ?
                       AND total_cents >= ?
  -> fixed sort template from allowlist + LIMIT/paging
  -> DTO field allowlist + audit
  -> response scoped to right principal/tenant
```

This is a conceptual diagram; exact query syntax depends on database/ORM and uses prepared/bound values strictly in value positions. If richer filters are needed, expand a **structured DSL** rather than bringing back `parseExpression(request.getFilter())`.

## 22. Key takeaways and operational principles

**Do not eval input** means data supplied by clients, files, databases, queues, or integrations **must never become source for an expression engine** when the contract only calls for values or structured configuration. Choose **domain functions, enums, typed filters, JSON rules, or DSL/AST allowlists**; for application-owned/approved expression sources, pass data via **variables/bindings**, restrict context, and avoid string concatenation.

Never equate `parse/compile` with safety, never treat `eval(..., {"__builtins__": {}})` as a sandbox, and never expect `SimpleEvaluationContext` or a regex to secure arbitrary user-authored expressions. If users genuinely must run expressions or code, enforce a restricted grammar, capability checks, artifact and data authorization, quotas, and commensurate **isolated workers**. Keep the **source / value / capability / authorization / output** boundaries distinct and verify each before shipping.
