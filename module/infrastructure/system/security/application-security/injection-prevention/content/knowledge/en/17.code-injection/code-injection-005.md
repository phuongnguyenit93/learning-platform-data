# Expression evaluation: when data is interpreted as an executable expression

An application may need to evaluate pricing formulas, discount rules, filter conditions, access policies, template expressions, or user-saved configurations. Many platforms provide **expression evaluation** mechanisms to compute results from a string: JavaScript has **eval** and **Function**, Python has **eval** and **exec**, the Java ecosystem has SpEL, OGNL, JEXL, and MVEL, while template engines and workflow tools have their own expression languages.

**Expression evaluation** is the process of turning an expression representation into a result according to the grammar, operators, and execution environment of an **evaluator**. If a value of untrusted origin is turned into **code or expression syntax**, the application faces risks of **code injection**, **expression-language injection**, altered business conditions, unauthorized property access, or resource exhaustion.

This lesson belongs to the **Code injection** chapter in the injection prevention module. The focus is not on exploiting a specific chain, but on **designing the boundary between data and execution languages**, identifying dangerous APIs, replacing general-purpose evaluators with restricted structures, and testing isolation appropriately for the context.

> Core principle: **Untrusted data must not dictate languages, expressions, functions, properties, or execution privileges**. If users must define formulas, expose a small language with explicit limits and permissions rather than opening the runtime's evaluator by default.

## 1. Learning objectives

After this lesson, you will be able to:

- Distinguish **values**, **expression syntax**, **ASTs**, **executable code**, and **evaluation environments**.
- Identify untrusted data sources and evaluator call sites such as JavaScript **eval/new Function**, Python **eval/exec**, dynamic template evaluation, or framework expression parsers.
- Explain why string-based validation, HTML/JSON escaping, and keyword blacklists are insufficient to prevent expression injection.
- Design APIs using **enums/structured rules/AST allowlists** instead of free-form expression strings.
- Write a restricted evaluator for a specific problem, checking node types, operators, depth, node count, numeric types, and resources.
- Use **fixed expressions with bound variables** when an expression engine supports that mechanism.
- Evaluate the effects and limitations of sandboxes, process isolation, resource quotas, least privilege, and object/context access control.
- Build test oracles, test matrices, and review checklists for code injection via expression evaluation.

## 2. What is expression evaluation?

An expression such as:

~~~text
totalCents >= minimumCents
~~~

can be evaluated to return a boolean if the evaluator knows **totalCents** and **minimumCents**. To do so, however, the evaluator must decide:

1. **Grammar:** Which strings are identifiers, numbers, operators, functions, parentheses?
2. **Parsing:** What tree or representation is the string converted into?
3. **Semantics:** How are comparisons, number/string conversions, and operator side effects handled?
4. **Environment/context:** Which variables, objects, functions, modules, files, or services may the expression read?
5. **Privileges and limits:** Are method calls, network access, shell calls, reading secrets, loops, or long runs allowed?

A simple expression language permitting only number addition/subtraction differs markedly from an evaluator with access to Java reflection, class loaders, Python builtins, the JavaScript global object, or an application dependency injection container.

### 2.1. Data and expressions are two different kinds of objects

Suppose an application stores a product price and discount threshold:

~~~json
{
  "totalCents": 125000,
  "minimumCents": 100000
}
~~~

Both numbers are **data**. The application can write the condition in code:

~~~typescript
const qualifies = totalCents >= minimumCents;
~~~

If instead the API accepts:

~~~json
{
  "condition": "totalCents >= minimumCents"
}
~~~

then the caller is sending **an expression**. This is not automatically a vulnerability if the product intentionally allows rule definition, but it must be treated as a **user-controlled execution language**, not a harmless string.

If only comparisons with a few operators are needed, a typed JSON rule is easier to secure:

~~~json
{
  "field": "totalCents",
  "op": "gte",
  "value": 100000
}
~~~

The application validates **field/op/value** and performs the comparison itself. No string needs to enter a general-purpose evaluator.

### 2.2. How do expressions differ from statements/scripts?

An **expression** typically evaluates to a value, whereas a **script** can contain statements, loops, or state mutations. However, the boundary depends on the engine:

- An expression can invoke functions/methods with side effects.
- Property getters can invoke application logic or access resources.
- Template expressions can traverse the object graph to sensitive services.
- Custom functions in an evaluator can read a database or send HTTP requests.
- Dynamic evaluation can interpret another string as a new expression.

Therefore, **allowing only expressions instead of statements does not guarantee preventing code execution**. You must inspect what features the evaluator actually supports and which objects/functions are placed into the context.

## 3. Trust boundaries and data flow

~~~mermaid
flowchart TD
    A["HTTP JSON, template, partner,<br/>queue, saved rule"] --> B["Parse, schema, and permissions<br/>validate data type"]
    B --> C{"What did the user submit?"}
    C --> D["Scalar/enum values:<br/>bind into server-owned logic"]
    C --> E["Structured rule:<br/>AST/DSL allowlist"]
    C --> F["Free-form expression string:<br/>risk of controlling grammar"]
    E --> G["Check nodes/operators,<br/>types, depth, budget"]
    F --> H["Do not evaluate directly;<br/>redesign or isolate"]
    D --> I["Execute with least privilege<br/>per context"]
    G --> I
    H --> I
    I --> J["Validate result, quota,<br/>audit, and output encoding"]
~~~

An analysis process must trace all stages:

| Stage | Key question | Examples |
| --- | --- | --- |
| Source | Who controls the input? | Request body, saved formula, partner callback |
| Transform | Is it parsed/normalized/concatenated multiple times? | JSON decode, template interpolation |
| Sink | What interprets the expression? | eval, Function, SpEL parser, template engine |
| Context | Which variables, objects, functions are exposed? | request, user, repository, service, process |
| Privilege | What privileges does the evaluator run with? | Web server identity, worker, DB credentials |
| Output | Where does the result go? | HTML, SQL, shell, API decision, logs |
| Resource | Is the expression bounded? | Node count, recursion, CPU, memory, timeout |

The **boundary loss point** is typically the operation converting a string, object, or stored datum into **a language the runtime understands as instructions**.

## 4. APIs prone to expression injection

### 4.1. JavaScript: eval and Function

An anti-pattern:

~~~javascript
// UNSAFE: expression is taken directly from the request.
app.post("/api/check", (req, res) => {
  const expression = req.body.expression;
  const result = eval(expression);
  res.json({ result });
});
~~~

**eval()** can interpret JavaScript code within its environment. If the expression comes from the client, the application has handed control of **executable code** to untrusted input.

A variant that is no better:

~~~javascript
// UNSAFE if expression is untrusted.
const compute = new Function("total", "minimum", request.expression);
const result = compute(totalCents, minimumCents);
~~~

**new Function()** creates a function from text. Passing a few parameters does not limit the capabilities of JavaScript or the privileges of the process. Several APIs and libraries have modes for creating scripts, handlers, or dynamic modules from strings; they must be treated as similar sinks.

**Do not equate eval with JSON.parse():**

~~~javascript
// Right direction when input is JSON data:
const data = JSON.parse(rawJson);

// Wrong design: turning JSON text into JavaScript code.
const dataFromCode = eval("(" + rawJson + ")");
~~~

JSON has its own parser; there is no need to use a JavaScript evaluator to decode JSON.

### 4.2. Python: eval and exec

~~~python
# UNSAFE if expression comes from the user.
def evaluate_user_expression(expression: str):
    return eval(expression)
~~~

**eval()** evaluates a Python expression; **exec()** executes a block/statements of Python code. Neither is suitable by default for processing untrusted formula languages.

An approach that looks restricted yet still should not be considered a sandbox:

~~~python
# DO NOT treat this as a reliable isolation solution.
eval(user_expression, {"__builtins__": {}}, {})
~~~

Restricting the globals/builtins dictionary does not prove all paths to the object graph, runtime internals, language features, or resources are blocked. A proper business evaluator must have a **grammar and set of operations defined by allowlist**, not rely on a function-name blacklist.

### 4.3. Java and expression languages

In Java and the JVM ecosystem, an expression language may support:

- Reading properties and traversing the object graph.
- Calling methods, constructors, or extension functions.
- Referencing types/classes and performing reflection depending on the engine.
- Accessing beans/services through context.
- Performing arithmetic, conditionals, collection selection/projection.
- Processing template strings or invoking custom resolvers.

Common examples include **Spring Expression Language (SpEL)**, **OGNL**, **MVEL**, and **Apache Commons JEXL**. They differ in grammar and control mechanisms; no single escape pattern or sandbox configuration fits all of them.

A line such as:

~~~java
// UNSAFE when request.expression is untrusted.
Expression expression = parser.parseExpression(request.expression());
Object result = expression.getValue(context);
~~~

can be dangerous if the context and evaluator allow operations beyond business intent. Method names alone are not the sole issue: **the privileges of the evaluation context** determine what behaviors data can turn into.

### 4.4. Template expressions and policy engines

Some template engines have interpolation expressions and property/method access capabilities. If users are only supposed to enter display text, never treat that text as new **template source** to compile.

Similarly, a policy/rule engine may take expressions from configuration files or a database. **Storing an expression in the DB with a prepared statement** does not make it safe when compiled later. This is **second-order code injection** if untrusted data is used as source code in a subsequent processing step.

## 5. Why simple "expression sanitization" approaches usually fail

### 5.1. Blacklisting a few keywords

For example, banning strings like **import**, **exec**, dots, or parentheses does not prove safety. Execution languages can have:

- Multiple ways to express an operation.
- Identifiers, property access, and function aliases.
- Escape sequences or Unicode normalization.
- Dynamic lookups and method/property access.
- Provider-specific features not listed.
- Data decoded a second time after validation.
- Custom functions with side effects despite harmless-looking names.

A blacklist is a race against the evaluator's grammar. The primary approach must be **allowing only published nodes, operators, fields, and functions**.

### 5.2. Length checks or blocking only special characters

A short expression can still have major impact if the engine permits calling powerful functions. Conversely, a long mathematical formula consisting only of addition may remain valid if resources are bounded.

Length limits reduce parse and storage cost; they **do not solve execution privilege**.

### 5.3. SQL/HTML/JSON escaping instead of expression binding

Different encoding/escaping schemes serve different contexts:

| Context | Corresponding control | Cannot replace |
| --- | --- | --- |
| JSON text | JSON parser/serializer | AST allowlist |
| SQL | Prepared statement/bind value | Expression-language sandbox |
| HTML | Contextual output encoding/sanitization | Evaluator privileges |
| LDAP filter | Filter assertion value escaping | Function/property restrictions |
| Shell | Avoid shell, argument array | Policy engine structure |
| Expression DSL | Bind values, parser/AST allowlist | HTML or SQL escaping alone |

If an expression string is passed to JavaScript **eval**, HTML-escaping its content does not turn it into a safe DSL. If a number is passed into a SpEL/XQuery variable, it is the **binding API** that keeps it in the data role.

### 5.4. "Allow expressions, disallow statements"

Insufficient if expressions can call methods or property getters that cause side effects. Evaluating an expression can open files, send requests, or mutate state if those capabilities are exposed in context.

**Evaluator safety must rest on full semantics, not just token types.**

## 6. Priority defense: remove dynamic evaluation when unnecessary

Before building a parser, determine whether the problem genuinely needs a user-written formula language.

| Need | Preferred design | Why |
| --- | --- | --- |
| Comparing score to threshold | Typed logic in code | No expression parser needed |
| Choosing simple arithmetic | Operation enum + operands | Fixed structure and easy to test |
| API filtering conditions | JSON rule schema + allowlist | Separates field/operator/value |
| Feature toggle conditions | Typed policy record | Avoids opening general interpreter |
| Calculating promotions | Small rule DSL or rule templates | Auditable and versionable |
| Running user-defined formulas | AST with restricted grammar, quotas | Clear privileges and resources |
| Running full user code | Separate isolated service, strict quotas and policies | Treated as intentional code execution |

### 6.1. Replacing expressions with typed enums

Structured request:

~~~json
{
  "operation": "multiply",
  "left": 12,
  "right": 3
}
~~~

Implementation in TypeScript:

~~~typescript
type Operation = "add" | "subtract" | "multiply";

function calculate(
  operation: Operation,
  left: number,
  right: number
): number {
  if (!Number.isFinite(left) || !Number.isFinite(right)) {
    throw new Error("invalid_number");
  }

  let result: number;
  switch (operation) {
    case "add":
      result = left + right;
      break;
    case "subtract":
      result = left - right;
      break;
    case "multiply":
      result = left * right;
      break;
    default:
      throw new Error("unsupported_operation");
  }

  if (!Number.isFinite(result) || Math.abs(result) > 1_000_000) {
    throw new Error("result_out_of_range");
  }
  return result;
}
~~~

**TypeScript types do not replace runtime validation.** HTTP JSON can supply strings, arrays, nulls, or unknown operations; the backend must parse with a schema like Zod/Joi/JSON Schema before calling the function. In the example, output must fall within bounds; for money, use integer units or a decimal library per business rules, rather than defaulting to floating-point.

### 6.2. Business data is not source code

A request such as:

~~~json
{
  "condition": "price > 100000"
}
~~~

mixes **field**, **operator**, and **value** into one string. Whereas:

~~~json
{
  "field": "priceCents",
  "operator": "gt",
  "value": 100000
}
~~~

allows the schema to validate each component. The server selects the exact comparison from an enum without compiling strings into code.

## 7. TypeScript/Zod example: a rule engine without eval

Suppose an API allows defining two kinds of rules: checking order total or checking status. Clients must not write JavaScript expressions, free-form property paths, or method calls.

~~~typescript
import { z } from "zod";

const priceRule = z.object({
  field: z.literal("totalCents"),
  operator: z.enum(["gte", "lte"]),
  value: z.number().int().min(0).max(1_000_000_000)
}).strict();

const statusRule = z.object({
  field: z.literal("status"),
  operator: z.literal("eq"),
  value: z.enum(["pending", "paid", "cancelled"])
}).strict();

const ruleSchema = z.discriminatedUnion("field", [
  priceRule,
  statusRule
]);

const requestSchema = z.object({
  rule: ruleSchema
}).strict();

type Rule = z.infer<typeof ruleSchema>;

type OrderView = {
  totalCents: number;
  status: "pending" | "paid" | "cancelled";
};

function evaluateRule(rule: Rule, order: OrderView): boolean {
  switch (rule.field) {
    case "totalCents":
      return rule.operator === "gte"
        ? order.totalCents >= rule.value
        : order.totalCents <= rule.value;
    case "status":
      return order.status === rule.value;
  }
}

function processRule(payload: unknown, order: OrderView): boolean {
  const input = requestSchema.parse(payload);
  return evaluateRule(input.rule, order);
}
~~~

Given the request:

~~~json
{
  "rule": {
    "field": "totalCents",
    "operator": "gte",
    "value": 100000
  }
}
~~~

the backend returns a boolean against the **OrderView** loaded from authorized data.

### 7.1. Protected boundaries

**Schema:** Data must match one of the two rule types. There are no **expression**, **rawCode**, **methodName**, or **propertyPath** fields. **strict()** rejects unknown fields in objects.

**Field allowlist:** Both **totalCents/status** values are server-determined. Users cannot switch to sensitive fields like access tokens or internalRiskScore.

**Operator allowlist:** Each field has its own operator set. No arbitrary operators, function calls, or expression-language syntax exist.

**Value validation:** Money uses integers within a range; status belongs to an enum. Once extracted from JSON, values are converted to specific types before applying rules.

**Evaluation:** **evaluateRule** contains only code-published computations. It does not invoke **eval**, **new Function**, or a runtime interpreter.

**Authorization:** Before calling **processRule**, the backend must check that the user may view **OrderView** and is permitted to apply that rule. Parameterization or schemas do not grant order permissions on their own.

**Limitation:** If the product needs nested AND/OR operators, design an AST with depth and node-count limits; do not switch to accepting free-form string expressions just to add a few branches.

### 7.2. Do not pass entire business objects into an evaluator

If a rule engine receives the **entire user object**, **request**, **service registry**, or **repository** as context, expressions can reach far more resources than intended.

Instead of passing a full domain model with methods, construct a minimal **immutable data view**:

~~~typescript
type SafeRuleContext = Readonly<{
  totalCents: number;
  status: "pending" | "paid" | "cancelled";
}>;

function toSafeContext(order: OrderView): SafeRuleContext {
  return Object.freeze({
    totalCents: order.totalCents,
    status: order.status
  });
}
~~~

Object.freeze helps prevent common mutations on an object, but is not a **security sandbox** and does not protect nested objects, prototypes, getters, or interpreter privileges. Safety in the example comes from **not using a generic evaluator** and exposing only two primitive fields.

## 8. When formulas are needed: parse an AST and evaluate a small set of operations

A system might let users enter calculations like:

~~~text
(120 + 30) * 2
~~~

If the feature only needs integers with addition, subtraction, and multiplication, Python **eval()** is far too broad. A suitable approach is using a parser to build an AST, then walking **only the permitted nodes**.

### 8.1. Minimal grammar design

~~~text
Expression:
  Integer
  (Expression)
  + Expression
  - Expression
  Expression + Expression
  Expression - Expression
  Expression * Expression
~~~

Not supported:

- Variable names or attribute access.
- Function/method calls.
- Module imports or builtins.
- Indexing/subscripts, comprehensions, lambdas.
- Conditionals, loops, assignments.
- Exponentiation, division, or unneeded operators.
- String, object, list, or collection literals.
- File, network, shell, or runtime API calls.

Type and range limits:

~~~text
Max input length: 128 characters
Max AST nodes: 40
Max depth: 12
Intermediate and final values: -1_000_000..1_000_000
Accept integers only, reject bool
~~~

The thresholds above are illustrative for this lesson; production systems must benchmark load and choose domain-appropriate thresholds.

### 8.2. Python example using ast.parse but strictly no eval

~~~python
import ast
import operator

OPERATORS = {
    ast.Add: operator.add,
    ast.Sub: operator.sub,
    ast.Mult: operator.mul,
}

UNARY_OPERATORS = {
    ast.UAdd: operator.pos,
    ast.USub: operator.neg,
}

MAX_ABS_VALUE = 1_000_000
MAX_NODES = 40
MAX_DEPTH = 12
MAX_TEXT_LENGTH = 128

def safe_calculate(expression: str) -> int:
    if not isinstance(expression, str):
        raise ValueError("expression must be text")

    if len(expression) == 0 or len(expression) > MAX_TEXT_LENGTH:
        raise ValueError("invalid expression length")

    try:
        tree = ast.parse(expression, mode="eval")
    except (SyntaxError, ValueError, RecursionError) as exc:
        raise ValueError("invalid expression syntax") from exc

    visited = 0

    def checked(value: int) -> int:
        if type(value) is not int:
            raise ValueError("only integers are supported")
        if abs(value) > MAX_ABS_VALUE:
            raise ValueError("value out of range")
        return value

    def walk(node: ast.AST, depth: int) -> int:
        nonlocal visited

        visited += 1
        if visited > MAX_NODES or depth > MAX_DEPTH:
            raise ValueError("expression is too complex")

        if isinstance(node, ast.Constant):
            # bool is a subclass of int in Python:
            # use exact type comparison to exclude bool.
            if type(node.value) is not int:
                raise ValueError("only integer constants are allowed")
            return checked(node.value)

        if isinstance(node, ast.UnaryOp):
            operation = UNARY_OPERATORS.get(type(node.op))
            if operation is None:
                raise ValueError("unary operator not allowed")
            return checked(operation(walk(node.operand, depth + 1)))

        if isinstance(node, ast.BinOp):
            operation = OPERATORS.get(type(node.op))
            if operation is None:
                raise ValueError("binary operator not allowed")

            left = walk(node.left, depth + 1)
            right = walk(node.right, depth + 1)
            return checked(operation(left, right))

        # All Name, Call, Attribute, Subscript,
        # List, Dict, Lambda, Compare... are rejected.
        raise ValueError("expression node not allowed")

    return walk(tree.body, 0)
~~~

Usage example:

~~~python
assert safe_calculate("(120 + 30) * 2") == 300
assert safe_calculate("1000 - 250") == 750
assert safe_calculate("-5 * 3") == -15

for candidate in (
    "some_function()",
    "some_object.attribute",
    "2 ** 100",
    "[1, 2]",
    "True",
    "1 / 0",
):
    try:
        safe_calculate(candidate)
    except ValueError:
        pass
    else:
        raise AssertionError("expression should have been rejected")
~~~

### 8.3. Safety analysis of the example

**ast.parse does not execute code.** It converts an expression into a Python AST. However, the AST contains many node types capable of representing attribute access, calls, and complex constructs; therefore you must **deny by default**.

**Node allowlist:** Only **Constant int**, **UnaryOp (+/-)**, and **BinOp (+/-/*)** are accepted. There is no branch leading to **eval**, **exec**, or dynamic imports.

**Does not rely on banned function names:** Any **Call** or **Attribute** is rejected regardless of how harmless the name looks.

**Data limits:** Checks **type(value) is int** and absolute value to reject bool, float, string, huge numbers, or operations yielding out-of-range intermediate values.

**Resource limits:** Text length is checked before parsing; node count and depth are checked while walking the AST. This pattern does not open operations like exponentiation that risk computing enormous numbers.

**Architectural limits:** This is a demonstration evaluator, **not a sandbox for arbitrary Python code**. ast.parse still uses parser resources; extreme inputs or high request volumes need additional quotas/timeouts/concurrency limits. In high-threat-model environments, consider a dedicated worker with CPU/memory limits.

**Data type note:** Using integers fits this example. For financial formulas requiring decimals, you may need a custom DSL and an exact decimal library, along with precision/rounding policies; never open generic Python eval as a substitute.

### 8.4. An AST allowlist must also check semantics

A parser may produce a syntactically valid AST while the expression remains disallowed by business rules. For example, a discount rule might permit only:

- Fields **cartTotalCents**, **customerTier**;
- Operators **>=**, **==**, **and**;
- Boolean result type;
- No function calls or arbitrary attribute access;
- Maximum node count, depth, and cost;
- Role-based permission checks to use fields.

An AST consisting solely of valid node types that references a secret field or performs an invalid division must still be rejected. **Type checking, authorization, and cost checking** are required after parsing.

## 9. Fixed expressions with bound variables

Many expression engines support variable binding. If the formula is owned by the server and only **variable values** come from input, injection risk drops substantially.

### 9.1. Spring Expression Language example

A Java application needing to compare two numbers can use a code-defined expression:

~~~java
import org.springframework.expression.Expression;
import org.springframework.expression.ExpressionParser;
import org.springframework.expression.spel.standard.SpelExpressionParser;
import org.springframework.expression.spel.support.SimpleEvaluationContext;

public final class EligibilityRule {
    private final ExpressionParser parser = new SpelExpressionParser();

    // Expression is kept fixed in code.
    private final Expression rule = parser.parseExpression(
        "#orderTotal >= #minimum"
    );

    public boolean qualifies(long orderTotal, long minimum) {
        if (orderTotal < 0 || minimum < 0) {
            throw new IllegalArgumentException("invalid amounts");
        }

        SimpleEvaluationContext context =
            SimpleEvaluationContext.forReadOnlyDataBinding().build();

        context.setVariable("orderTotal", orderTotal);
        context.setVariable("minimum", minimum);

        Boolean result = rule.getValue(context, Boolean.class);
        return Boolean.TRUE.equals(result);
    }
}
~~~

**Key points:**

- **rule** is a developer-written expression, not from the client.
- **orderTotal/minimum** are bound as variables, never concatenated into expression text.
- **SimpleEvaluationContext** provides a narrower feature scope than **StandardEvaluationContext** for specific data-binding cases.
- The context is created per evaluation, preventing variable or identity leakage across requests.
- Permissions on the order/tenant must be checked before invoking the rule.

**Do not infer that SimpleEvaluationContext is a sandbox for arbitrary untrusted SpEL strings.** Available features, property accessors, method resolvers, and configured extensions can vary across Spring versions and application code. If users write arbitrary expressions, you must still restrict grammar/capabilities and assess a separate threat model.

### 9.2. Binding variables is not binding syntax

A variable can represent **a value**; it does not automatically make a string safe as an operator, method name, or property path.

Example request:

~~~json
{
  "field": "totalCents",
  "operator": "gte",
  "value": 100000
}
~~~

If **field** or **operator** must vary, the server should **map enums to predefined expression templates**. Never take raw field/operator from JSON and interpolate it into expression text, even when `value` is bound properly.

### 9.3. Execution privileges of the evaluation context

If a SpEL/OGNL/JEXL expression is allowed to access a **root object** containing services, repositories, or user details, the evaluation context can expose unintended capabilities.

Expose only:

- Necessary primitive values.
- A minimal data view without side-effecting methods.
- Explicitly vetted pure functions that perform no I/O.
- Fields within the executing principal's permissions.

Never directly expose the application container, request/session objects, file/service handles, DB connections, or secrets without a clear business requirement.

## 10. Expression injection in templates, workflows, and rule configurations

Expression evaluation does not appear only in APIs named **evaluate**. It can hide deep in processing steps:

~~~text
Request → save a "formula" field into DB
       → periodic job reads the formula field
       → template/rule engine compiles formula
       → expression executes with worker privileges
~~~

A saved formula may be stored safely as a string and become executable code days later. **The actual injection point lies at the subsequent compile/evaluate step**, not at the database insert step.

### 10.1. Template expressions vs. output escaping

If the application displays a user-entered greeting:

~~~text
Hello, {{customerName}}
~~~

the template should be owned by the server, while **customerName** is data for the template engine to encode contextually.

Conversely, if a user can submit raw **template source** and the system compiles it as a trusted template, expression syntax in the template can be evaluated. That feature needs dedicated controls: a properly configured template sandbox, restricted privileges/functions, and a context free of sensitive objects.

**Output encoding** prevents data from becoming HTML/JavaScript during rendering. It does not prevent **server-side expression evaluation** prior to rendering.

### 10.2. Workflow conditions and feature flags

Workflow tools often allow rules like:

~~~json
{
  "all": [
    {
      "field": "status",
      "op": "eq",
      "value": "paid"
    },
    {
      "field": "amountCents",
      "op": "gte",
      "value": 100000
    }
  ]
}
~~~

This is a **structured data DSL**. The server must constrain:

- Node types: all/any/comparison, no raw expressions.
- Depth and total node count.
- Valid fields and valid operators per field.
- Types, ranges, and processing time.
- Data permissions and actions that a rule can trigger.
- Schema version so saved rules are re-checked at runtime.

A syntactically valid rule can still trigger an unauthorized workflow if the system trusts client data about role or owner. **Authorization on the action** must happen where the action executes, not solely when evaluating the condition.

### 10.3. Configurations and plugins

Some systems allow custom formulas or plugins in configuration files. A file does not automatically become trusted merely by sitting in Git, a database, or a deploy directory. Determine who has edit permissions, partner origins, review policies, artifact signatures, and worker privileges.

When the business genuinely requires running user code, treat it as a **code execution product**, with strong sandboxing and dedicated policies, rather than merely an expression utility.

## 11. Sandboxes and isolation: an additional layer, not an absolute guarantee

### 11.1. JavaScript vm is not a general security boundary

Node.js has the **node:vm** module for running code in another context. It is useful for certain JavaScript environment organization needs, but **is not designed as a complete security mechanism for running untrusted code**.

Do not switch from **eval()** to **vm.runInNewContext()** and conclude code injection is prevented. If users can write arbitrary code, a more suitable isolation architecture with sandbox-escape resistance, resource limits, and OS privileges is needed.

### 11.2. Restricting builtins or objects is insufficient

Approaches like "setting empty globals," "blocking `import` by substring," "renaming dangerous functions," or "freezing objects" can be bypassed via language semantics, the object graph, extensions, or runtime bugs. This is especially true for general evaluators with reflection, property getters, native functions, and plugins.

**First, reduce the power of the language using an AST/DSL allowlist.** Where possible, execute an **application-controlled interpreter** instead of asking the runtime to evaluate user-written code.

### 11.3. Process isolation when user-defined code must run

A system that truly needs to run user code can design workers:

~~~text
API receives job
  → authenticate, authorize, quota
  → queue containing only validated jobs
  → isolated worker, low-privilege identity
  → temporary filesystem, no secrets
  → network egress closed or allowlisted
  → CPU/memory/time/process/file-size limits
  → output validated before returning
~~~

Key components:

| Layer | Goal |
| --- | --- |
| Separate worker/process | Do not run user code alongside the web/API server |
| Low-privilege user/UID | Cannot read/alter secrets or source of other services |
| Read-only filesystem + scratch | Write only in quota-limited temp area |
| Network isolation | Cannot reach host, metadata service, or arbitrary internal systems |
| Syscall/LSM policy | Restricts kernel operations per threat model |
| Cgroups / Job Objects | Limits CPU, memory, process count |
| Timeout and cancellation | Prevents long-running jobs, cleans process trees |
| Output validation | Never trust data/files returned by the worker |
| Credential minimization | Never attach DB/cloud/admin tokens to the worker |

Non-root containers are helpful, but do not guarantee isolation on their own. Permissions on writable volumes, runtime sockets, cloud tokens, hostPaths, or networking can still yield a large impact scope.

### 11.4. When are microVMs or stronger isolation needed?

If the product accepts **arbitrary code** from multiple untrusted users, especially in a multi-tenant environment, stronger boundaries than ordinary containers may be needed per threat model—such as **microVMs**, dedicated execution sandboxes, and per-job isolated infrastructure.

Even with strong isolation, you still need resource policies, monitoring, runtime updates, artifact management, and output handling. Never use a sandbox as an excuse to skip authorization or data type checking.

## 12. Type safety, numeric data, and resources

### 12.1. Type coercion can alter decisions

An expression evaluator may treat values as strings, numbers, booleans, nulls, or objects under its own rules. In complex policies, the wrong type can produce unexpected results:

~~~json
{
  "score": "100",
  "minimum": 90
}
~~~

If the contract requires **score as a JSON number**, do not accept a string and silently coerce it. In expression languages, string/number comparisons can have different semantics across engines and versions.

For money, use integers in the smallest unit or an appropriate decimal type, checking precision and rounding policies. For timestamps, clearly specify timezones and intervals. Do not use generic eval to "automatically handle" data types.

### 12.2. NULL, undefined, and default values

A rule might use a default when a field is missing. Distinguish:

- Missing field.
- Field with value **null**.
- Field with empty string.
- Field with number 0.
- Field with boolean false.

The difference can toggle an authorization condition incorrectly. Allow only explicitly documented and tested fallbacks; never apply loose truthy/falsy coercion to privilege data.

### 12.3. Valid expressions can still cause DoS

A DSL containing only arithmetic can still incur heavy cost if it permits:

- ASTs thousands of levels deep.
- Overly long operand arrays.
- Exponentiation producing huge numbers.
- Complex regex backtracking.
- Accessing huge datasets.
- Repeated function calls or recursion.
- Concurrent jobs exceeding quotas.

Limit **input length, node count, depth, total operations, intermediate values, CPU/memory/time, output size, and concurrency**. An HTTP-layer timeout does not guarantee killing code running in another thread/process.

### 12.4. Regexes and sub-languages inside a DSL

A rule engine might allow a **matches** operator to evaluate regexes. Even if the outer DSL is safe, users could then control the **regex language** and trigger regex injection or ReDoS.

If regexes are unneeded, use string literal/prefix checks. If needed, bound grammar/length, choose a suitable engine, and test performance. Every sub-language inside an expression requires its own policy.

## 13. Authorization: a valid rule can make an unauthorized decision

Suppose a rule like:

~~~json
{
  "field": "isAdmin",
  "operator": "eq",
  "value": true
}
~~~

is evaluated against a client-submitted object. The rule may be structurally valid, yet the result is **untrustworthy** if **isAdmin** is self-declared by the client.

### 13.1. Separate identity data from user-submitted data

For access control decisions:

~~~text
Do not use:
  request.body.role
  request.body.tenantId
  request.body.isAdmin

Prefer:
  authenticated identity
  server-sourced policy/role or trusted authority
  object ownership verified at operation time
~~~

Expression evaluation does not replace authentication and authorization.

### 13.2. Rules must not grant privileges on their own

A system may let users create rules to **view reports**, which does not mean a rule has permission to invoke **deleteAccount()** or **sendMoney()** in a service. Even when the evaluator returns true, the actual action must be authorized independently by the API/service.

If a rule engine can call functions, every exposed function must be evaluated as a **capability**. Prefer pure functions returning data; side-effecting actions must be separated into a controlled orchestration layer.

### 13.3. Avoid putting entire domain objects into context

A domain object may contain:

- Credentials or tokens.
- Database update methods.
- Network/service client connections.
- Getters with side effects.
- Undisclosed internal information.

If an expression engine can traverse the object graph, exposing the whole object expands the attack surface. Create a minimal read-only view containing no sensitive methods and exposing no unauthorized data.

## 14. Caching, persisted expressions, and second-order injection

An application may store or cache a parsed expression:

~~~text
User saves rule string
  → database or queue
  → cache compiled expression
  → worker runs hours/days later
~~~

Several risks arise:

1. **Expression not validated when saved:** Dangerous values activate later.
2. **Version changes:** Parser engine or allowed functions expand after deployment, giving old saved rules new semantics.
3. **Context changes:** A rule initially given only a numeric context is later passed a service object.
4. **Wrong cache key:** Tenant A's compiled expression or context is reused for tenant B.
5. **Permissions change:** A user once allowed to author a rule is no longer permitted to execute it.

Store rules with an explicit **schema version** and **owner/tenant**; re-check at execution time; invalidate caches when policies or evaluator versions change; never cache mutable contexts/credentials across users.

### 14.1. A compiled AST is not automatically a trusted artifact

An AST parsed from untrusted input can still contain nodes causing side effects or referencing unauthorized fields. Validate the AST before use, check its version, and ensure compilation does not trigger unintended functionality.

For engines with separate compile/evaluate steps, determine whether **either step** can run custom functions, access resources, or cause resource load.

## 15. Designing test oracles for expression evaluation

The test suite must distinguish three outcomes:

1. **Contract-compliant expression:** Correct result against validated values.
2. **Out-of-grammar expression:** Controlled rejection, without calling a generic evaluator.
3. **Out-of-privilege or over-budget expression:** Blocked before or during evaluation; produces no side effects, leaks, or overload.

### 15.1. Simulated test data

Create an order view containing only:

~~~json
{
  "tenantId": "tenant-A",
  "totalCents": 125000,
  "status": "paid"
}
~~~

Permitted rule:

~~~json
{
  "field": "totalCents",
  "operator": "gte",
  "value": 100000
}
~~~

Expected result is **true** after the server confirms the user may view orders in tenant A.

If a rule tries to read **internalSecret**, call a function, or reference tenant B, it must be rejected or unreachable via the DSL. A true/false return value is insufficient proof of safety if the evaluator triggered a side effect before returning.

### 15.2. Input and structure test matrix

| ID | Scenario | Expected result |
| --- | --- | --- |
| EX-01 | Properly typed comparison in range | Accurate boolean result |
| EX-02 | Boundary threshold value | Result per documented **gte/lte** |
| EX-03 | Non-existent field | Schema rejects |
| EX-04 | Sensitive field outside allowlist | Schema/authorization rejects |
| EX-05 | Unsupported operator | Rejected |
| EX-06 | Object containing free-form **expression** | Strict schema rejects |
| EX-07 | String instead of JSON number | Rejected if contract requires number |
| EX-08 | Null or missing field | Per explicit null/default policy |
| EX-09 | Out-of-range number | Rejected |
| EX-10 | Float when integer required | Rejected |
| EX-11 | String with quotes, parentheses, special chars | Handled as data or rejected per domain |
| EX-12 | Function-call-like string | Does not become executable code |
| EX-13 | Attribute-access expression | No matching node in AST |
| EX-14 | Import or dynamic evaluation expression | No matching grammar/node/capability |
| EX-15 | Exponentiation or unsupported operator | AST evaluator rejects |
| EX-16 | Deeply nested AST | Blocked by depth limit |
| EX-17 | AST with excessive nodes | Blocked by node count |
| EX-18 | String exceeding length threshold | Blocked before parsing |
| EX-19 | Out-of-range numeric result | Blocked at intermediate/final values |
| EX-20 | Free-form regex expression or flags | Rejected if unpublished by DSL |
| EX-21 | Overlong rule array | Blocked by quota |
| EX-22 | Tenant A user applies rule to tenant B object | Authorization rejects |
| EX-23 | Rule tries to trigger side-effecting function | Function not exposed/executed |
| EX-24 | Legacy saved expression | Revalidated against current schema/policy |
| EX-25 | Reusing compiled rule across tenants | Does not mix context/identity |
| EX-26 | High concurrency requests | Quota/concurrency/timeouts work |
| EX-27 | Parser/engine error | Does not leak stack trace or secrets |
| EX-28 | Output sent to HTML/template | Encoded for target context |

### 15.3. Tests must not run arbitrary payloads in production

Test strings should run against a **demo evaluator or isolated test environment**, with dummy data and restricted privileges. There is no need to actually read real files, make network requests, or invoke shells to "prove" an evaluator is overly broad.

Simple tests such as **some_function()**, **object.attribute**, **[1,2]**, or **2 ** 100** suffice to prove an AST allowlist rejects out-of-grammar syntax. Afterward, inspect the architecture to verify no bypass path exists to another evaluator.

If the system includes a real code sandbox, use a dedicated test suite in an isolated environment with quotas, without relying on HTTP status to infer absence of side effects.

### 15.4. Property-based testing

You can generate many JSON rules or numeric expressions from a restricted grammar and verify:

- **Every accepted expression contains only allowlisted nodes/operators**.
- Fields belong strictly to the permitted set and have correct types.
- Results match a verified pure reference evaluator.
- Results/intermediate values do not exceed bounds.
- No variables or objects outside the published context are referenced.
- Every rejected request never invokes a generic evaluator.
- Tenant/owner restrictions apply across all rule branches.

One way to increase test quality is comparing the AST evaluator against a **reference calculation model** for small numeric expressions while testing boundaries and error paths.

## 16. Verifying side effects, permissions, and resources

A test checking only **HTTP 400/422** does not prove the expression never ran. Evaluation might have happened before validation, or an error handler returned an error after side effects occurred.

For every rejected case, verify:

- No files/records were unexpectedly modified, created, or deleted.
- No network calls or command executions outside the permitted list occurred.
- No unauthorized secrets or role/tenant data were read.
- Off-contract expressions were not cached.
- No exception messages expose internal variable names, code, tokens, or stack traces.
- Resource usage stays within quota; no lingering running jobs remain.
- No automatic retry occurs with a higher-privilege context when the evaluator fails.

For accepted requests, compare results against DSL semantics. A safe rule returning wrong results can still cause severe business bugs.

### 16.1. Observability and logging

Log:

- Request/job ID.
- Authenticated principal/tenant per policy.
- Rule type and schema version.
- Node count, depth, duration, reason code on rejection.
- Standardized error class, without exposing engine internals.
- Resource/quota metrics.

Avoid logging full expressions or contexts if they might contain PII, secrets, tokens, or sensitive data. For features requiring rule auditing, storage must enforce proper access control, retention, and masking.

## 17. Common mistakes

### "It's only expressions without statements, so there's no code injection"

Incorrect. Expression languages can support method calls, property access, and side-effecting extension functions. Inspect the grammar, evaluator capabilities, and exposed context.

### "Setting empty globals and calling eval is a safe sandbox"

There is no basis to treat that as a complete security boundary. Runtime object graphs and other capabilities can defeat that assumption. Avoid generic eval on untrusted input; use an AST allowlist or dedicated isolation architecture.

### "Node vm has a separate context so running user code is definitely safe"

Incorrect. node:vm is not designed as a complete security isolation layer for untrusted code. Explicit threat modeling, isolation, quotas, and privilege control are required.

### "Values are bound so all fields/operators are safe"

Binding protects **values**, not field names, operators, functions, methods, or permissions. Structural allowlists and authorization remain necessary.

### "A valid parse means the expression is allowed"

Incorrect. A parser may accept an AST with many node types; the application should permit only the published subset. Validate types, node count, depth, value ranges, and permissions.

### "Using ast.literal_eval instead of eval is completely safe"

**ast.literal_eval** does not evaluate arbitrary Python expressions like function calls, yet it only supports certain literal structures; it is unsuitable for evaluating general mathematical formulas. Moreover, huge or deeply nested data can still consume resources. Size and depth must be bounded, and literal_eval must not be treated as a sandbox/quota.

### "Blocking quotes and keywords is enough"

No. Grammars offer many representations and side effects can reside in APIs without banned names. The right approach is accepting only predefined structures.

### "HTML-escaped templates cannot suffer server-side evaluation injection"

HTML output encoding does not control whether a template engine evaluates expressions prior to rendering. If users are not supposed to author template source, do not compile their input as templates.

### "Rules stored in the database for a long time are trusted"

No. Owner permissions, policies, context, and engine versions can change. Saved rules must be revalidated at execution time to prevent second-order injection.

### "A sandbox prevents all bugs without needing quotas"

No. An expression using only permitted operations can still cause DoS via deep trees or CPU-heavy operations. Sandboxes and quotas complement grammar and data limits.

### "A rule returning true can execute a privileged action"

No. Rule evaluation only yields a result per the defined language. The API performing the action must authenticate and authorize independently, especially for actions with side effects.

## 18. Pull request review checklist

- [ ] Accurately identified where data enters evaluators, parsers, templates, or dynamic code APIs.
- [ ] **eval/exec/new Function** are not used on untrusted input.
- [ ] Considered replacing evaluation with enums, typed logic, or structured rules.
- [ ] If a DSL is needed, the parser/AST permits only published nodes, operators, fields, and functions.
- [ ] Input contract has a strict schema, proper types, NULL policy, ranges, sizes, and schema version.
- [ ] Field/property path names, functions, methods, and operators do not come from arbitrary client strings.
- [ ] Dynamic values are bound via engine APIs while expression templates remain fixed.
- [ ] Evaluation context contains no secrets, service handles, or objects with unnecessary sensitive methods.
- [ ] Authorization by principal/tenant/owner is checked before and at side-effecting actions.
- [ ] Limits exist for text length, AST depth/node count, intermediate values, and output.
- [ ] Time/CPU/memory/concurrency limits exist, not relying solely on HTTP timeouts.
- [ ] node:vm, empty builtins, or HTML/JSON/SQL escaping are not treated as sandboxes.
- [ ] If user code truly executes, process/isolation and least privilege aligned to the threat model are used.
- [ ] Saved rules are revalidated on execution and caches do not mix tenants/contexts.
- [ ] Rule engines do not implicitly enable dynamic evaluation, reflection, or out-of-policy I/O.
- [ ] Parser/engine versions, extension functions, and dependency updates are controlled.
- [ ] Error handling does not expose expression internals, secrets, or stack traces.
- [ ] Tests cover valid data, forbidden syntax, cross-tenant checks, side effects, and resource exhaustion.
- [ ] Evaluator output is validated and encoded according to downstream context.
- [ ] Actual permissions/resources are verified in the deployed environment, not solely via config.

## 19. Self-assessment questions

**Question 1.** Why shouldn't a simple client-submitted expression be run with **eval()**?

**Answer:** eval is a JavaScript language evaluator with syntax and capability scope far wider than simple arithmetic. Client input can become code, so typed logic or a DSL/AST allowlist should be used instead.

**Question 2.** An API only needs addition, subtraction, and multiplication. Should clients be allowed to send free-form JavaScript/Python expressions?

**Answer:** No. An operation enum with two typed operands, range bounds, and result bounds is sufficient. If parentheses/formulas are required, use an AST parser limited strictly to those three operators and a resource budget.

**Question 3.** Why is banning the keywords **import** or **exec** insufficient to protect an expression evaluator?

**Answer:** A language can traverse object graphs, call methods, use function aliases, extensions, and multiple syntactic representations of operations. Only an allowlist of business-appropriate nodes/operators/fields/functions creates a clear boundary.

**Question 4.** A rule binds values properly yet takes **field** directly from the request. What risk remains?

**Answer:** The client can select sensitive attributes or out-of-contract paths/functions. Fields/operators must be mapped to permitted structures and field access permissions checked.

**Question 5.** Is running code in **node:vm** enough to treat untrusted input as safe?

**Answer:** No. vm is not designed to be a complete security sandbox. If user code must run, an isolated execution environment with controlled privileges, network, filesystem, resources, and output is required.

**Question 6.** Why shouldn't an entire application service object be placed into the evaluation context?

**Answer:** Expressions can reach methods/properties, credentials, or side effects not required by rule business logic. Expose minimal primitive/read-only data and vetted pure functions.

**Question 7.** A syntactically safe rule reads **isAdmin** from the client-submitted JSON body. What is the main flaw?

**Answer:** Privilege data is untrusted. Authorization must rely on identity/policy from a trusted server source, not self-declared client fields.

**Question 8.** Why doesn't a test checking only HTTP 422 prove an evaluator wasn't abused?

**Answer:** Code may have already evaluated the expression or caused side effects before returning the error. You must inspect data, files, network, caches, resources, and when validation actually occurs.

**Question 9.** A saved formula was stored using a SQL parameterized query. When a worker later compiles it into an expression, is there an injection risk?

**Answer:** Yes. Parameter binding at storage time only protects the SQL sink. When compiling the saved string, it can become code/expressions; it must be revalidated and evaluated via a DSL/AST allowlist at evaluation time.

**Question 10.** If an AST permits only addition/subtraction/multiplication, why must depth, node count, and results still be bounded?

**Answer:** Excessively deep trees, too many operations, or huge intermediate values still consume resources. Preventing code injection and preventing DoS are two complementary defensive layers.

## Conclusion

**Expression evaluation is a security boundary when data is elevated into an execution language.** An expression can either compute simple values or hold capabilities to call methods, traverse object graphs, invoke functions, and access files and services depending on engine/context. To prevent code injection, prefer **not using generic eval on untrusted input**; replace it with typed logic, structured JSON rules, or an AST/DSL with explicit allowlists. When using an expression engine, keep expression templates server-owned and bind values through proper APIs; restrict all exposed capabilities, and enforce authorization and quotas independently. If running user code is genuinely required, treat it as a code-execution product with strong sandboxing, least privilege, resource controls, and dedicated side-effect testing.
