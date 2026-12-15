# Expression parser config — configuring expression parsers with least privilege

> **Chapter:** Expression injection  
> **Lesson:** Expression parser config  
> **Scope:** Application Security — Injection Prevention

## Learning Objectives

After this lesson, you will be able to:

1. Distinguish **expression source**, **parser**, **AST**, **evaluation context**, and **evaluator** to recognize the boundary where data becomes executable syntax.
2. Understand why SpEL, OGNL, JEXL, MVEL, template expressions, and rule engines require configuring a **sub-language** tailored to business intent.
3. Design **grammar/node/function/variable allowlists** and restrict type, bean, method, property, constructor, and resource access.
4. Compare `SimpleEvaluationContext` and `StandardEvaluationContext` in Spring SpEL without treating a restricted configuration as an absolute sandbox.
5. Apply **AST validation + custom evaluator** for bounded arithmetic, avoiding `eval` or executing user expressions as Python/JavaScript code.
6. Enforce limits on **source length, node count, depth, result magnitude, time, memory**, and engine capabilities.
7. Test expression injection, multi-tenant data permissions, stored rules, parser errors, caching, versions, and side effects.

## 1. What are expressions and expression injection?

An **expression** is a string or syntax tree interpreted by an engine to compute, compare, select values, or drive a business decision.

Arithmetic formula example:

```text
subtotal - discount + tax
```

Or a property-access expression in a language supporting property resolution:

```text
customer.status
```

An application may use expressions in pricing calculators, workflows, email templates, filters, reports, policies, configurations, and rule engines.

**Expression injection** occurs when input from a less-trusted source is interpreted by the engine **as expression structure exceeding the selection privileges the application intended to grant users**. Specific risk depends on the engine's language and runtime capabilities.

Unsafe Python example:

```python
# UNSAFE: client expression is executed as Python code.
formula = request_json["formula"]
result = eval(formula)
```

`eval` is not a safe user-facing DSL. Stripping a few characters, blocking keywords, or modifying `__builtins__` should never be relied upon as a trustworthy sandbox.

Impact can include altering calculation logic, reading unauthorized properties, calling side-effecting methods, accessing files/network/DB, or exhausting resources. **Not every expression injection is automatically RCE**; evaluate actual capabilities.

## 2. Distinguishing parser, evaluator, and context

| Component | Role | Security question |
| --- | --- | --- |
| Expression source | String written to compute/decide | Who controls the syntax? |
| Parser/compiler | Parses source into AST or executable form | What are the permitted grammar and node types? |
| AST validator | Validates structure against policy | Is there default deny for nodes outside the allowlist? |
| Evaluation context | Holds variables, objects, functions, resolvers, and access rights | What can the expression see or invoke? |
| Evaluator/runtime | Executes operations, lookups, or calls | Are steps, time, memory, and side effects bounded? |
| Output boundary | Returns result to API/template/SQL | Does the result match expected type, permissions, and encoding? |

Example:

```text
Source:      subtotal + tax
AST:         Add(Name("subtotal"), Name("tax"))
Context:     subtotal = 100; tax = 10
Evaluation:  110
```

A parser accepting `subtotal + tax` only proves **valid syntax**. It does not prove variables belong to the right tenant, results stay within range, or the evaluator lacks paths to privileged functions.

**Parser configuration must align with runtime and data policies.** In particular, a context with just one variable `service` whose value is an admin service with file read/delete methods can be far more dangerous than a context holding dozens of plain integers.

## 3. Data flow and trust boundaries

```mermaid
flowchart TD
    A[Request / queue / DB / config / AI output] --> B[Expression source or rule]
    B --> C{Processing path}
    C -->|Raw source to general engine| D[Expression may use unintended capabilities]
    D --> E[Data exposure / side effect / DoS]
    C -->|Typed schema / restricted DSL| F[Check source length]
    F --> G[Parse AST]
    G --> H[Allowlist nodes, variables, functions]
    H --> I[Authorized data-only context]
    I --> J[Evaluate within budget]
    J --> K[Typed/authorized result]
```

Common expression sources:

- `formula` or `condition` in HTTP requests.
- User rules saved in configuration management UIs.
- API `filterExpression` or `sortExpression`.
- Workflow definitions, partner rules, or dashboards.
- Configuration in DB reloaded by a background worker.
- Template sources, emails, and documents with expression syntax.
- Operation suggestions generated by AI assistants.

Storing an expression in a database or queue **does not turn it into trusted code**. When re-executed, a worker may hold stronger privileges than the original client, so schema and policy must be rechecked.

## 4. Expression parser configuration areas to review

| Surface | Risk if left open | Appropriate policy |
| --- | --- | --- |
| Grammar | Users construct expressions beyond feature scope | Allowlist AST nodes/production rules |
| Variable names | Referencing unauthorized data | Explicit, data-only, permission-scoped variables |
| Property access | Traversing deep into objects, getters, ORM | Narrow DTO or restricted accessors |
| Method calls | Side effects, calling services | Disable or allowlist approved pure helpers |
| Type/class references | Accessing classes/static members | Disallow in user DSLs |
| Constructors | Creating new objects/capabilities | Disallow |
| Bean resolution | Calling DI container services | Do not expose privileged beans |
| Assignment/mutation | Mutating state | Read-only DSL |
| Function registration | Calling unintended helpers | Constant registry, validate args/permissions |
| External resources | Reading files, URLs, network | Disable or route via dedicated API |
| Reflection/introspection | Discovering internal structure | Disallow |
| Nesting/recursion | Overloading parser/evaluator | Bound depth, node count |
| Arithmetic | Huge numbers, exponents, precision | Bound operators and values |
| Cache/compiled AST | Privilege bleed or data leakage | Cache policy/version/scope |
| Exceptions | Leaking classes/methods/secrets | Error boundary and redaction |

**Not every engine has toggles to turn off each item.** If grammar/capabilities cannot be restricted as required, choose another parser/DSL or isolate the execution environment.

## 5. First: is an expression language even needed?

An API that only filters orders by status and amount range can accept:

```json
{
  "status": "paid",
  "minAmount": 100,
  "maxAmount": 500
}
```

The server uses a schema to validate types and builds a typed query. There is no need to expose:

```json
{
  "expression": "status == 'paid' && amount >= 100 && amount <= 500"
}
```

Benefits of not parsing general expressions:

1. Field/operator set is explicitly defined.
2. Impossible to submit method calls, object construction, or arbitrary expressions.
3. Easy to enforce tenant and field permissions.
4. Easy to enforce per-parameter bounds.
5. Simpler to version and test.
6. Independent of runtime built-in functions.

**Priority rule:** If the feature only selects a few conditions, use a **typed API and constant builder**. Introduce an expression parser only when business logic truly requires users to author formulas.

## 6. Define the sub-language before choosing a library

Suppose users are allowed to calculate scores from known variables. A sub-language could be:

```text
expression := sum
sum        := product (("+" | "-") product)*
product    := atom ("*" atom)*
atom       := INTEGER | VARIABLE | "(" expression ")"
VARIABLE   := "base" | "bonus" | "penalty"
INTEGER    := integer within published bounds
```

This language intentionally **lacks**:

- Arbitrary method/function calls.
- Property/subscript access on objects.
- Object creation, module imports, reflection.
- Assignment and state mutation.
- File/network/DB reads or service calls.
- User-defined loops/recursion.
- Exponentiation or operations without bounded cost.

When another feature is needed, such as `min(a,b)`, add it as part of a **reviewed language policy** with types, argument count, budget, and tests. Never use a blacklist to block a few dangerous method names in a general-purpose language.

## 7. Separate parse, validate, bind, and evaluate

A safe architecture:

```mermaid
flowchart LR
    A[Source] --> B[Length/token limits]
    B --> C[Parse into AST]
    C --> D[AST node/operator allowlist]
    D --> E[Variables/functions allowlist]
    E --> F[Evaluate within budget]
    G[Principal-authorized DTO] --> F
    F --> H[Typed bounded result]
```

**Parse:** Convert source into an AST, requiring full input consumption with no ignored trailing syntax.

**Validate:** Accept only nodes, operators, names, and literals permitted by policy; bound depth and counts. Reject unknown nodes by default after parser upgrades.

**Bind:** Supply typed values from authorized data. Never pass raw ORM entities, requests, configs, or services to the evaluator.

**Evaluate:** Execute strictly the allowed operators, bounding cost and intermediate results. Do not use a parser as a pretext to call `eval` or compile untrusted source into general code.

**Output:** Confirm type, range, and disclosure authorization, then serialize/encode appropriately for the downstream context.

## 8. Spring SpEL: StandardEvaluationContext and SimpleEvaluationContext

**Spring Expression Language (SpEL)** is used in Spring to express conditions, property access, and dynamic logic.

### StandardEvaluationContext

`StandardEvaluationContext` targets general-purpose SpEL. Depending on syntax/version/config, the engine can support property access, method invocation, type references, constructors, functions, and bean resolution.

It is useful for **developer-controlled code/configs**. However, feeding raw client expressions into a context holding privileged objects lets users exert far more control than intended.

### SimpleEvaluationContext

`SimpleEvaluationContext` is provided by Spring for **a subset** of SpEL, omitting general capabilities such as Java type references, constructors, and bean references. Builders let you choose property access modes; depending on configuration, instance methods can also be enabled.

**Important:** `SimpleEvaluationContext` is a **more restricted context**, not an absolute sandbox for arbitrary user expressions. You still must control source, root object properties, enabled methods, and evaluation budgets.

| Need | Design approach |
| --- | --- |
| Constant expression written by developer | Use appropriate parser/context, code review |
| Users only select fields | Map field keys to constants, do not parse raw source |
| Bounded math formula | Small DSL and AST allowlist |
| Users enter full SpEL | Treat as high-risk programming feature; never use privileged full context |
| Expressions in security policies | Only configs managed via permission/review workflows |

Do not assume configuration from one Spring version behaves identically on another; verify with real runtime tests.

## 9. Java/Spring example: read-only context and fixed expression

An example where the server reads a defined property on a DTO:

```java
import org.springframework.expression.EvaluationContext;
import org.springframework.expression.Expression;
import org.springframework.expression.ExpressionParser;
import org.springframework.expression.spel.standard.SpelExpressionParser;
import org.springframework.expression.spel.support.SimpleEvaluationContext;

public final class ReportViewExample {
    public static final class ReportView {
        private final String displayName;

        public ReportView(String displayName) {
            this.displayName = displayName;
        }

        public String getDisplayName() {
            return displayName;
        }
    }

    public static String showName(ReportView view) {
        ExpressionParser parser = new SpelExpressionParser();

        EvaluationContext context = SimpleEvaluationContext
                .forReadOnlyDataBinding()
                .build();

        // Fixed application source, not taken from requests.
        Expression expr = parser.parseExpression("displayName");

        return expr.getValue(context, view, String.class);
    }
}
```

**Defense layers in this example:**

1. Source `"displayName"` is a reviewed constant.
2. Root `ReportView` contains only display data.
3. Context is chosen for reading properties, avoiding full standard context capabilities.
4. No privileged beans/services or broad resolvers are provided.
5. Raw client expressions are not used to steer code paths.

This example does not claim `SimpleEvaluationContext` blocks all dangerous expressions in every circumstance. Verify the **version, root object, property accessors, and enabled capabilities**.

## 10. SpEL: use a field allowlist instead of parsing user expressions

It is unsafe if an endpoint meant only for field selection does:

```java
// AVOID: client dictates the full SpEL syntax.
String source = request.getParameter("expression");
Object value = parser.parseExpression(source).getValue(context, view);
```

Simpler direction:

```java
import java.util.Map;

private static final Map<String, String> FIELD_EXPRESSIONS = Map.of(
    "name", "displayName"
);

public String readField(
        String requestedKey,
        ReportViewExample.ReportView view,
        ExpressionParser parser,
        EvaluationContext context) {

    String trustedSource = FIELD_EXPRESSIONS.get(requestedKey);
    if (trustedSource == null) {
        throw new IllegalArgumentException("Unsupported field");
    }
    return parser.parseExpression(trustedSource)
            .getValue(context, view, String.class);
}
```

This contract has only one key `name`, so in a real application calling `view.getDisplayName()` directly may be even better. The point is that **clients pick solely from application-authored constants**, never crafting SpEL themselves.

Do not let clients edit `FIELD_EXPRESSIONS` via a config table writable by regular users. When a map holds **interpreter source code**, managing that map requires privileges equivalent to editing code.

## 11. SpEL settings to verify per version

In Spring, beyond the evaluation context type, review:

- **Property accessors:** does the engine read bean properties, fields, maps, or custom accessors?
- **Method resolvers:** are instance methods, static methods, or custom resolvers enabled?
- **Type locator and constructor resolution:** can expressions reference classes or instantiate objects?
- **Bean resolver:** can expressions access the DI container or services?
- **Variables/functions:** which values or callables has the application registered?
- **Type conversion:** does coercion trigger side effects or accept ambiguous data?
- **Auto-grow references/collections:** can it automatically create/expand objects or collections?
- **Compiler mode:** an execution optimization, not an injection control.
- **Expression length/complexity:** are appropriate bounds enforced in this version or application layer?
- **Evaluation context root:** are there lazy getters, nested graphs, or overly privileged objects?

**Do not assume disabling a single feature suffices.** Write tests confirming out-of-policy syntax is rejected and side effects never occur.

## 12. Python AST: bounded arithmetic evaluator example

Python provides `ast.parse(source, mode="eval")` to turn source into an AST **without executing code**. However, subsequently calling `eval` or `compile` on the source/AST without control puts you right back into a general-purpose interpreter.

The following example:

- Allows only three variable names: `subtotal`, `discount`, `tax`.
- Accepts only integers and `+`, `-`, `*`, unary plus/minus.
- Forbids calls, attributes, indexing, assignment, exponents, division, lists, comprehensions.
- Caps source length, node count, depth, and numeric magnitude.
- **Never calls `eval`**: manually walks only approved nodes.

```python
import ast

ALLOWED_VARIABLES = frozenset({"subtotal", "discount", "tax"})
MAX_SOURCE_LENGTH = 96
MAX_AST_NODES = 40
MAX_DEPTH = 12
MAX_ABS_VALUE = 1_000_000

class InvalidFormula(ValueError):
    pass

def checked_integer(value: object) -> int:
    if type(value) is not int or abs(value) > MAX_ABS_VALUE:
        raise InvalidFormula("Invalid value")
    return value

def evaluate_formula(source: object, values: dict[str, int]) -> int:
    if not isinstance(source, str):
        raise InvalidFormula("Formula must be a string")
    if not 1 <= len(source) <= MAX_SOURCE_LENGTH:
        raise InvalidFormula("Formula is too long or empty")
    if not isinstance(values, dict):
        raise InvalidFormula("Invalid context type")
    if set(values) != ALLOWED_VARIABLES:
        raise InvalidFormula("Variables outside contract")

    safe_values = {
        key: checked_integer(value)
        for key, value in values.items()
    }

    try:
        tree = ast.parse(source, mode="eval")
    except (SyntaxError, ValueError, RecursionError):
        raise InvalidFormula("Invalid syntax") from None

    if sum(1 for _ in ast.walk(tree)) > MAX_AST_NODES:
        raise InvalidFormula("Expression too complex")

    def visit(node: ast.AST, depth: int) -> int:
        if depth > MAX_DEPTH:
            raise InvalidFormula("Expression too deep")

        if type(node) is ast.Expression:
            return visit(node.body, depth + 1)

        if type(node) is ast.Constant:
            return checked_integer(node.value)

        if type(node) is ast.Name:
            if node.id not in ALLOWED_VARIABLES:
                raise InvalidFormula("Disallowed variable")
            return safe_values[node.id]

        if type(node) is ast.UnaryOp:
            value = visit(node.operand, depth + 1)
            if type(node.op) is ast.UAdd:
                return checked_integer(+value)
            if type(node.op) is ast.USub:
                return checked_integer(-value)
            raise InvalidFormula("Unsupported unary operator")

        if type(node) is ast.BinOp:
            left = visit(node.left, depth + 1)
            right = visit(node.right, depth + 1)

            if type(node.op) is ast.Add:
                result = left + right
            elif type(node.op) is ast.Sub:
                result = left - right
            elif type(node.op) is ast.Mult:
                result = left * right
            else:
                raise InvalidFormula("Unsupported operator")

            return checked_integer(result)

        # Every other node is rejected.
        raise InvalidFormula("Disallowed syntax")

    return visit(tree, 0)
```

Usage with authorized business data:

```python
context = {
    "subtotal": 1000,
    "discount": 100,
    "tax": 50,
}
assert evaluate_formula(
    "subtotal - discount + tax",
    context,
) == 950
```

This example focuses on the **parser/AST whitelist model**, not a recommendation to hand-roll every expression engine. In production, review grammar, fuzzing, load testing, and choose suitable libraries. For real monetary calculations, use `Decimal`, explicit rounding, and scale policies rather than applying integer examples mechanically.

## 13. Why must an AST validator default deny?

| Node | Meaning | Decision in arithmetic DSL |
| --- | --- | --- |
| `Expression` | Root | Allow |
| `Constant` | Constant | Bounded int only |
| `Name` | Variable | Three fixed names only |
| `BinOp` | Binary math | Add/Sub/Mult only |
| `UnaryOp` | Unary math | UAdd/USub only |
| `Call` | Function call | Reject |
| `Attribute` | Property access | Reject |
| `Subscript` | Index/slice | Reject |
| `Lambda` | User-defined function | Reject |
| `ListComp` / `GeneratorExp` | Comprehension/iteration | Reject |
| `IfExp` | Conditional | Reject |
| `Compare` | Comparison | Not yet permitted |
| `NamedExpr` | Assignment expression | Reject |
| `Pow` | Exponentiation | Reject |

A blacklist of a few nodes deemed dangerous will miss other nodes, especially after parser version upgrades. **Supported nodes must form a closed set matching business requirements**.

If adding division, specify division-by-zero behavior, result type, rounding, precision, and resource budgets. If adding `min`, maintain an approved function table and cap argument counts. Never add an evaluator branch that implicitly opens an untested feature.

## 14. Pytest tests for grammar, context, and budgets

```python
import pytest

SAFE_CONTEXT = {
    "subtotal": 100,
    "discount": 20,
    "tax": 5,
}

@pytest.mark.parametrize("expression, expected", [
    ("subtotal - discount + tax", 85),
    ("(subtotal + tax) * 2", 210),
    ("-discount + subtotal", 80),
    ("subtotal - (discount + tax)", 75),
])
def test_allowed_arithmetic(expression, expected):
    assert evaluate_formula(expression, SAFE_CONTEXT) == expected

@pytest.mark.parametrize("expression", [
    "other_variable",
    "subtotal.attribute",
    "subtotal[0]",
    "abs(subtotal)",
    "[x for x in [1, 2]]",
    "2 ** 100",
    "subtotal / 2",
    "subtotal == 100",
    "subtotal if tax else discount",
    "{'x': 1}",
    "True",
])
def test_forbidden_nodes_are_rejected(expression):
    with pytest.raises(InvalidFormula):
        evaluate_formula(expression, SAFE_CONTEXT)

def test_large_result_is_rejected():
    with pytest.raises(InvalidFormula):
        evaluate_formula("1000000 * 1000000", SAFE_CONTEXT)

def test_bool_is_not_accepted_as_integer():
    bad = dict(SAFE_CONTEXT)
    bad["tax"] = True
    with pytest.raises(InvalidFormula):
        evaluate_formula("subtotal + tax", bad)

def test_source_length_is_limited():
    with pytest.raises(InvalidFormula):
        evaluate_formula("1" * 97, SAFE_CONTEXT)

def test_unapproved_variable_cannot_enter_context():
    bad = dict(SAFE_CONTEXT)
    bad["service"] = object()
    with pytest.raises(InvalidFormula):
        evaluate_formula("subtotal", bad)
```

These tests prove the parser/evaluator **does not stray beyond the defined grammar**, yet they do not verify data permissions of the source context. Integration tests with real objects/tenants and the actual engine are still required.

## 15. JEXL, OGNL, MVEL: do not reuse one configuration across engines

**Apache Commons JEXL**, **OGNL**, and **MVEL** are expression technologies in the Java ecosystem. Each engine has distinct mechanisms and levels of support for:

- Property/method access.
- Variables, function namespaces, and custom resolvers.
- Class/type references, constructors, or static members.
- Object accessors, indexing, coercion.
- Custom scripts, loops, or complex expressions.
- Sandboxes/permissions and runtime options.

When accepting user-authored expression source:

1. Identify the **exact engine and version**.
2. Determine the **precise capabilities needed**, and disable the rest via supported mechanisms.
3. Never expose the full Java service graph, DI context, or secrets.
4. Register only pure helpers and data-only variables.
5. Restrict method invocation, reflection, type/class resolution, and I/O.
6. Set parse/evaluation budgets at the appropriate layer.
7. Test both **disallowed** syntax and corresponding side effects.
8. If there is no reliable way to restrict the language, switch to another DSL or isolation.

**The word "sandbox" in documentation is not a sufficient guarantee.** Engines can change behavior or add syntax in newer versions; dependency updates must accompany regression testing.

## 16. JavaScript: eval and Function constructor are not DSLs

```javascript
// UNSAFE: client source executed as JS.
const result = eval(request.body.expression);
```

```javascript
// Also unsafe if source is untrusted.
const evaluator = new Function("context", request.body.expression);
const value = evaluator(context);
```

`new Function` still compiles JavaScript source. Limiting to a single `context` parameter does not prove code cannot reach other capabilities.

Safer direction:

- Accept structured data matching a schema.
- Use a parser for a sub-language and an evaluator with an AST allowlist.
- Never use `eval`, `new Function`, or dynamic module imports with client source.
- Never place functions, network clients, filesystems, or privileged services into context.
- If the feature truly runs user JavaScript, build a dedicated code-execution system with isolation/capabilities and quotas.

Simple contract example:

```json
{
  "operation": "add",
  "left": 40,
  "right": 2
}
```

```javascript
function calculate(input) {
  if (
    !input ||
    input.operation !== "add" ||
    !Number.isSafeInteger(input.left) ||
    !Number.isSafeInteger(input.right)
  ) {
    throw new Error("Invalid input");
  }

  const result = input.left + input.right;
  if (!Number.isSafeInteger(result)) {
    throw new Error("Result out of bounds");
  }
  return result;
}
```

The API above does not let users write arbitrary expression source, eliminating the need for a general JavaScript evaluator.

## 17. Variable binding: values must not become source

A fixed expression:

```text
subtotal - discount + tax
```

should receive validated values via variables in the evaluation context.

Wrong:

```python
# AVOID: data becomes expression syntax.
source = "subtotal + " + request_json["taxExpression"]
```

Correct in principle:

```python
source = "subtotal - discount + tax"  # Approved source.
values = {
    "subtotal": subtotal_from_authorized_data,
    "discount": discount_from_authorized_policy,
    "tax": tax_from_authorized_data,
}
result = evaluate_formula(source, values)
```

Variable binding protects the **value/source boundary**, but does not by itself limit capabilities that the source itself can invoke. If the engine lets expressions reference classes, methods, or beans, source still needs control.

**Distinction:** Variable names belong to the allowlist; variable values have their own types and permissions; output must also be checked for the downstream sink.

## 18. Evaluation context: restrict data and execution privileges

A context with very few keys can still hold overly powerful capabilities:

```java
// AVOID granting a broad-privilege service into a user expression context.
context.setVariable("service", privilegedService);
```

Or:

```python
context = {
    "request": request,
    "session": session,
    "db": db_session,
    "settings": app_secrets,
    "service": internal_service,
}
```

When the engine permits property/method access, an expression can exercise capabilities wholly unrelated to business calculations.

A better context holds simple, permission-checked data:

```json
{
  "subtotal": 100,
  "discount": 20,
  "tax": 5
}
```

A **data-only context** should satisfy:

1. Contains only variable names defined in the grammar/contract.
2. Values are scalars or narrow DTOs; never high-privilege objects.
3. No requests, sessions, ORM entities, database handles, services, loggers, configs, or modules.
4. No lazy-loaded relationships or getters performing unexpected I/O.
5. Data already filtered by tenant, principal, object, and field permissions.
6. No implicit helpers/globals/resolvers expanding capabilities beyond intent.

**Trimming the context is not a sandbox.** If the engine has built-in functions accessing classes, filesystems, or resources, those paths still must be removed or separately restricted.

## 19. Property access can execute code: getters are not always pure

In an expression language, property access such as:

```text
order.customer.balance
```

can be implemented through:

- Map/dictionary lookups.
- Java getters or reflection.
- Python properties/descriptors.
- Proxy objects.
- ORM lazy loading.
- Application-registered custom property accessors.

Thus, **read-only syntax does not guarantee read-only side effects**. A getter may query a database, make network calls, load a massive collection, or mutate state depending on implementation.

Questions during review:

- Is property chaining necessary, or are scalar variables sufficient?
- Is nested depth bounded?
- Are there special property accessors that resolve methods or beans by name?
- Do objects in the context have getters/lazy relationships reaching cross-tenant data?
- Can required values be extracted into a DTO before running the expression?
- Are methods invoked by the engine through type conversion or overloaded operators?

**Preferred direction:** Perform data fetching and authorization in the service layer; the expression engine computes strictly over normalized values.

## 20. Functions/helpers: closed registry and typed arguments

A DSL occasionally needs functions like `min`, `max`, or `clamp`. Define each function as part of the **sub-language's public interface**.

For every function, evaluate:

- Allowed name and arity/argument count.
- Types, value bounds, and conversions.
- Purity: mutates no state and performs no I/O.
- Execution cost relative to input.
- Is the return value primitive data or a capability-bearing object?
- Could a function be called repeatedly too many times?
- Could it access unauthorized data?

| Function | Suitable for typical arithmetic DSL? | Reason |
| --- | --- | --- |
| `min(a,b)` / `max(a,b)` on bounded numbers | Potentially | Pure, low cost |
| `clamp(value, low, high)` | Potentially | Clear domain and types |
| `round(decimal, scale)` | Conditionally | Must define precision/rounding |
| `currentUser()` returning principal object | Avoid | Exposes data/privilege graph |
| `queryDatabase(query)` | No | Privileged data access |
| `httpGet(url)` | No | Network/SSRF |
| `readFile(path)` | No | Filesystem |
| `callMethod(name, args)` | No | Dynamic invocation |
| `evaluateAgain(source)` | No | Transfers to a new interpreter |
| `renderTemplate(source)` | No | Creates template injection sink |

Do not merely check that a function name starts with a letter or sits in a harmless-looking namespace. **The registry must explicitly enumerate callables and semantics**, then constrain arguments and permissions accordingly.

## 21. Classes, types, constructors, beans, and reflection

Some expression engines, depending on configuration, provide capabilities to:

- Reference Java classes/types or static members.
- Instantiate objects via constructors.
- Access Spring beans or dependency injection containers.
- Invoke methods via reflection.
- Import modules or function namespaces.
- Use custom resolvers, type converters, or side-effecting getters.

These capabilities are useful in configurations authored by **trusted developers/privileged admins**, yet rarely belong in a formula/filter entered by ordinary users.

When configuring:

1. Never expose `ApplicationContext`, `BeanFactory`, or service locators to ordinary user expressions.
2. Disable or restrict type references, constructors, and static members if the engine supports doing so.
3. Never use a method resolver permitting arbitrary calls.
4. Restrict property accessors and inspect nested graphs.
5. Separate the evaluator for **trusted configuration** from the evaluator for **user-authored expressions**.
6. Write dedicated tests for each disallowed capability group on the **real engine/version**.

A blacklist of class/method names easily misses entries; a small grammar allowlist is far more trustworthy than trying to maintain a list of every dangerous action in a large runtime.

## 22. Resource exhaustion: both parser and evaluator need limits

An expression does not need OS commands to cause DoS. A short expression can trigger massive computation; a long or deeply nested expression can exhaust CPU/memory during parsing.

### Parse-time limits

- Source size in bytes or characters, consistent with encoding.
- Token/node count.
- Parenthesis/AST depth.
- Literal length.
- Number of variable/function references.
- Rate limits on expression compilation.
- Size/TTL of compiled-AST cache.

### Evaluation-time limits

- Operation or step count.
- Intermediate values, precision/scale, and output range.
- Collection element count; loop/function call count.
- Timeouts and real cancellation mechanisms.
- Memory, CPU, disk, concurrent job count.
- Network/file/DB I/O if the engine has corresponding helpers.
- Concurrency/rate limits per principal/tenant.

**An HTTP request timeout does not necessarily stop synchronous CPU-bound work immediately.** When evaluating untrusted expressions in a powerful language is mandatory, process isolation/OS quotas and dedicated termination mechanisms may be required.

For example, in the `evaluate_formula` DSL, exponentiation is completely disallowed; if supported later, cost must be predicted prior to computation rather than relying solely on source length. Similarly, regexes, collection transformations, or DB queries inside helpers need their own budgets.

## 23. Parse errors, type errors, and information leakage

An expression parser can return errors containing:

- Class, method, bean, or property names.
- Stack traces and implementation details.
- Snippets of source holding sensitive data.
- File or module paths.
- Internal variable names and object structures.
- Type conversion or resource resolution details.

Public APIs should return stable error codes and contract-compliant messages:

```json
{
  "error": {
    "code": "INVALID_EXPRESSION",
    "message": "The expression does not match supported syntax.",
    "requestId": "req-8d31"
  }
}
```

For unexpected system errors:

```json
{
  "error": {
    "code": "EXPRESSION_PROCESSING_FAILED",
    "message": "Unable to process expression.",
    "requestId": "req-8d31"
  }
}
```

Distinguish **client schema/syntax errors** from evaluator/service errors. Never return raw parser exceptions or contexts; avoid logging raw expressions if they contain private data, secrets, or parameters that should not be persisted.

**Hiding error messages does not fix expression injection.** An out-of-policy expression can succeed and produce side effects without throwing any exception.

## 24. Authorization and multi-tenant data

Suppose a tenant A user submits an order pricing rule:

```text
subtotal - discount + tax
```

If the server fetches the order before checking the tenant, the expression can compute over tenant B's data even with a completely safe grammar.

Anti-pattern:

```python
# Wrong permissions if get_order does not enforce principal/tenant.
order = repository.get_order(request_json["orderId"])
values = {
    "subtotal": order.subtotal,
    "discount": order.discount,
    "tax": order.tax,
}
result = evaluate_formula(request_json["formula"], values)
```

Right direction:

```python
order = repository.get_order_for_tenant(
    request_json["orderId"],
    principal.tenant_id,
)
if order is None:
    raise LookupError("No authorized order found")

values = {
    "subtotal": order.subtotal,
    "discount": order.discount,
    "tax": order.tax,
}
result = evaluate_formula(approved_formula, values)
```

**A grammar allowlist does not replace authorization.** Every variable/field must belong strictly to the permitted scope. If a DSL lets users choose field names, the allowed field list must reflect **read permissions and business logic**, never exposing the entire data schema automatically.

The service/repository layer should enforce tenant scoping to reduce the chance that an evaluator called from a worker, API, or AI tool bypasses controller checks.

## 25. Second-order expression injection via saved rules

A vulnerability may lie not in saving an expression, but when a worker reuses it:

```text
Client creates rule via API
        ↓
Database stores expression
        ↓
Background worker reads rule hours later
        ↓
General engine with high-privilege service account
        ↓
Evaluates expression as code/syntax
```

This is **second-order injection**. An expression residing in a DB does not become trusted code.

Mitigations:

1. Store a schema-backed DSL or approved AST along with **grammar version**.
2. Revalidate at execution time, especially after upgrading the engine.
3. Bind rules to reliably managed principals/tenants; never trust free-form `isAdmin` or `tenantId` fields.
4. Check current permissions: revoked privileges must produce explicit rejection behavior.
5. Ensure the worker's evaluation context is data-only and properly job-scoped.
6. Bound execution counts, retries, time/resources, and idempotency.
7. Audit rule changes, approvals, activations, and outcomes.

If a rule can trigger data-writing actions, separate the **condition part (expression)** from the **action part (authorized operation API)**. Never let an expression call arbitrary side-effecting methods directly.

## 26. Expressions in templates, policies, workflows, and AI tools

Expression languages can appear indirectly in many systems:

| Sink | Risk | Principle |
| --- | --- | --- |
| Server-side template | User source becomes template code | Fixed templates, narrow context, output encoding |
| Workflow rule | User expression dictates side effects | DSL, separate conditions from authorized actions |
| Filter/search | Raw expression enters query engine | Typed query builders and field allowlists |
| Security policy | Admin expression controls permissions | Govern privileged configs, versioning, review, audit |
| Report builder | Expression references sensitive data | Projected variables and field authorization |
| Background job | Stored expression runs under service account | Revalidate, restrict capabilities |
| AI tool | Prompt/document suggests out-of-scope rules | Server-side tool schema and authorization |

An expression resembling template or expression-language syntax may be active in one engine yet purely data in another. **Do not apply one generic escape routine** across SQL, XPath, SpEL, templates, shells, or prompts.

For AI tools, instead of accepting a free-form `expression` input executed by the tool under service privileges, prefer tool schemas taking typed operations, operands, and resource IDs. The server selects supported expressions/handlers and enforces permissions independently of the prompt.

## 27. External resources, URLs, files, and SSRF

Some engines/extensions can read resources or invoke helpers that reach outside. When user expressions control URLs/paths, risks can escalate to **SSRF or unintended file reads**, even with syntactically valid expressions.

Defenses:

- Never register `httpGet`, `readFile`, `loadModule`, or `queryDatabase` for ordinary rules.
- Never let expressions pick beans, modules, classes, or template paths.
- If business logic must call external services, build a dedicated API taking an approved **endpoint/resource key**.
- Control schemes, hosts, DNS, redirects, egress, file roots, symlinks, quotas, and credentials per threat model.
- Never put network clients, file handles, or service credentials into the evaluation context.

**Parser config and resource policy are two distinct layers.** Even a tiny grammar is dangerous if the single allowed function holds full system access.

## 28. Logging, caching, and compiled expressions

Applications may cache ASTs or compiled expressions to boost performance. Risks include:

- Cache keys omit grammar version or engine options.
- Cached ASTs/compiled objects retain references to principals, services, or tenant data.
- Cached results from tenant A are served to tenant B.
- Invalid rules are cached prior to validation.
- When permissions/feature flags change, cache hits bypass authorization.
- Many distinct expressions cause unbounded cache memory growth.

Design guidelines:

1. Cache only **validated expressions**.
2. Cache ASTs free of private data whenever possible.
3. Key caches by grammar/policy version.
4. Set size/TTL limits and compilation cost caps.
5. Bind variables per run from an authorized context.
6. Never bypass authorization via caching.
7. Audit caches when upgrading engines or enabling new expression features.

Logs should record event code, rule ID, version, principal/tenant per policy, duration, and error type; avoid logging full evaluation contexts or secrets.

## 29. Expression parser config test matrix

| Input/scenario | Objective | Expected outcome |
| --- | --- | --- |
| `subtotal + tax` | Valid operator | Computes accurately |
| `subtotal - discount` | Allowlisted variables | Computes accurately |
| `unknownVariable` | Disallowed variable | Rejected |
| `subtotal.attribute` | Property access | Rejected in arithmetic DSL |
| `subtotal[0]` | Subscript | Rejected |
| `abs(subtotal)` | Function call | Rejected if absent from DSL |
| `2 ** 100` | Disallowed exponent | Rejected |
| `subtotal / 2` | Unsupported division | Rejected |
| `True` or `None` | Wrong literal type | Rejected |
| `1000000 * 1000000` | Oversized intermediate result | Rejected |
| Multi-thousand-char expression | Source length | Rejected before parsing |
| Deep nesting | Parser depth | Rejected safely |
| Context containing `service` | Data-only policy | Rejected |
| Other tenant's data | Authorization | Never read/computed |
| Type/bean/method ref in SpEL | Capability | Blocked under restricted config |
| Saved expression in DB | Second-order | Revalidated at sink |
| File/network-reading helper | Capability audit | Never registered |
| Parser error | Information leakage | No classes/secrets/stack leaked |
| Multi-tenant expression cache | Cache isolation | No data or privilege mixing |
| High concurrency | Resource controls | Quotas respected |
| Engine upgrade | Regression | No unintended grammar/capability expansion |
| AI sends out-of-allowlist expression | Tool policy | Rejected server-side |

### Verify rejection produces no side effects

A test asserting only a parse error is insufficient if the engine already performed actions during evaluation. Use mocks/fakes/spies in the test environment to confirm **files, network, database, and mutable state are untouched** when an expression is rejected.

## 30. Integration testing with the real engine and version

When using SpEL, JEXL, OGNL, MVEL, or a third-party engine:

1. Run tests on the **real version** and production-like configuration.
2. Verify permitted syntax, types, and result ranges.
3. Verify method/type/bean resolution does not exceed policy.
4. Use a root object fixture with sensitive getters to observe property access behavior.
5. Audit custom functions, resolvers, globals, type conversions, and extensions.
6. Test oversized sources, deep nesting, runtime cost, and cancellation.
7. Test tenant/field authorization and side effects.
8. Inspect API errors, APM, logs, and background jobs.
9. Test caching and concurrent evaluation.
10. Run regressions whenever adding operators/functions or upgrading dependencies.

**Do not treat unit tests with a mocked parser as sufficient proof.** Mocks do not necessarily reproduce engine built-ins, reflection, expression coercion, or runtime behavior.

## 31. Common misconceptions

| Misconception | Correct understanding |
| --- | --- |
| "If it parses, it is safe." | Parsers check syntax, not policy/capabilities. |
| "Blocking quotes is enough." | Expressions also have properties, methods, functions, types, and ASTs. |
| "`SimpleEvaluationContext` is an absolute sandbox." | It reduces SpEL capabilities, but does not replace source policies and tests. |
| "Disabling compiler mode blocks injection." | Optimization/compilation mode is not a security boundary. |
| "Not using `eval` eliminates expression injection." | Other expression engines are still interpreters. |
| "A context with few keys is guaranteed safe." | A single key could hold an admin service. |
| "Property access is read-only." | Getters/ORM proxies can perform I/O or side effects. |
| "Blacklisting dangerous methods/classes suffices." | A grammar/capability allowlist is required. |
| "Variable binding solves all expression injection." | Values stay separate from source, yet source still holds its own privileges. |
| "Short expressions cannot cause DoS." | Exponents, recursion, regexes, and helpers can be extremely expensive. |
| "Regex suffices to validate an entire language." | Parsing/AST inspection is needed for nested structures. |
| "Expressions in the DB are already trusted." | Second-order injection occurs at the worker. |
| "Writing authorization inside the expression is enough." | Permissions must be checked before granting data/capabilities. |
| "HTTP timeouts always cancel the evaluator." | CPU-bound work can keep running. |
| "Hiding stack traces fixes injection." | Out-of-policy expressions can run successfully without errors. |

## 32. Synthesis scenario: loyalty points rule system

A platform needs to let promotion managers create points formulas without letting them call services or read other tenants' data.

### Contract

```json
{
  "ruleId": "score-2026",
  "formula": "subtotal - discount + tax",
  "scope": "current-tenant"
}
```

### Defense design

1. **AuthN/AuthZ:** Verify permissions to create and activate rules; separate author from approver when financial impact is significant.
2. **Grammar:** Only required arithmetic; no methods/constructors/reflection/files/network.
3. **Parser:** Cap source length, AST nodes, and depth.
4. **AST validation:** Allowlist all nodes, operators, variables; default deny.
5. **Context:** Only `subtotal`, `discount`, `tax` with proper types and bounds.
6. **Data scope:** Loaded from orders belonging to the principal/tenant, verified prior to binding.
7. **Evaluator:** No `eval`; validate intermediate results and budgets.
8. **Storage:** Rules store owner, grammar version, approval status, and audit trail.
9. **Worker:** Revalidate source and policy before execution.
10. **Quotas:** Rate limits, concurrency, timeouts, and memory budgets per tenant.
11. **Output:** Typed result; never leak raw exceptions/secrets.
12. **Tests:** Grammar, denied capabilities, cross-tenant checks, cache, concurrency, and upgrade regressions.

```mermaid
flowchart LR
    A[User formula] --> B[Permission + input schema]
    B --> C[Parse + AST allowlist]
    C --> D[Store versioned rule]
    D --> E[Worker revalidate]
    F[Authorized tenant order] --> G[Data-only values]
    E --> H[Bounded evaluator]
    G --> H
    H --> I[Typed result + audit]
```

Because business logic needs only bounded arithmetic, a small DSL is far easier to prove safe than opening full SpEL, JEXL, or JavaScript to user expressions.

## 33. Expression parser config review checklist

- [ ] Where does the expression source come from; who has permission to create/edit/activate it?
- [ ] Can raw expressions be replaced with a typed API?
- [ ] Are grammar and **AST node/operator/function allowlists** specified?
- [ ] Does the parser consume the entire source and reject trailing syntax?
- [ ] Are unknown nodes rejected by default?
- [ ] Are source length, token/node count, literal size, and depth bounded?
- [ ] Are variables constrained in name/type and bound as data?
- [ ] Is the context a data-only DTO, free of requests/sessions/DB/services/secrets?
- [ ] Can property accessors/getters reach unauthorized data?
- [ ] Are method invocations, class/type refs, constructors, and bean resolution blocked/restricted?
- [ ] Does the function/helper registry truly hold only approved pure callables?
- [ ] Are intermediate values, execution steps, timeouts, and resources bounded?
- [ ] Are `eval`, `exec`, and `new Function` avoided on user sources?
- [ ] For SpEL, have both parser options and evaluation context been reviewed for the version?
- [ ] For JEXL/OGNL/MVEL, have the real engine and sandbox/permissions been tested?
- [ ] Are tenant, owner, field, and operation authorizations checked **before evaluation**?
- [ ] Is external file/network/DB access prevented from within expressions?
- [ ] Are saved rules revalidated when workers execute?
- [ ] Are compiled expression and data caches isolated by policy/tenant/version?
- [ ] Do error responses/logs/APM mask raw contexts, classes, stacks, and secrets?
- [ ] Are there unit tests, integration tests, fuzzing, and regressions when adding syntax or upgrading versions?
- [ ] Do AI tools enforce schemas and permissions independently of prompt contents?

## 34. Key Takeaways

**Expression parser config** is the process of defining **which language may be interpreted, which variables/functions may be used, and which capabilities the evaluator may execute**. It is never as simple as a "safe" flag or a quote-escaping helper.

If business logic only needs field filtering or bounded math, prefer a **typed API or a DSL with an AST allowlist**. With SpEL/JEXL/OGNL/MVEL, control expression source, grammar, evaluation context, method/property/type/bean resolution, functions, data, permissions, and resource budgets. `SimpleEvaluationContext` is helpful when a subset of SpEL is required, yet **it is not an absolute sandbox for arbitrary expressions**.

**Critical invariant:** Untrusted sources may supply **only values or an approved sub-language**; they must never promote themselves into **new syntax, access rights, or execution capabilities** of the expression engine.
