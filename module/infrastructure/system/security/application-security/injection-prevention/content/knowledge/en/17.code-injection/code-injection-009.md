# Disable dynamic evaluation: Eliminating dynamic code evaluation to prevent code injection

## 1. Overview: data must not automatically become executable code

**Disable dynamic evaluation** is the principle of **not interpreting untrusted data as program code or expressions with arbitrary execution capabilities**. Instead of taking strings from HTTP requests, databases, configuration files, message queues, or external services and passing them into an interpreter, the application uses **data APIs**, **predefined logic branches**, or **small, controlled input languages**.

Many programming languages provide APIs allowing dynamic code evaluation:

- Python: `eval()`, `exec()`, `compile()` combined with execution.
- JavaScript: `eval()`, `Function()`/`new Function()`; in the browser, timers accepting **code strings** can also be encountered.
- Ruby: `eval` and variants that execute code within a context.
- PHP: `eval()`.
- Java or .NET: certain script engines, expression engines, or mechanisms for compiling and loading code at runtime.
- Template engines, rule engines, expression evaluators, or plugin systems: depending on configuration, they may also interpret input as syntax capable of accessing resources.

**Code injection** happens when input crosses a trust boundary and is understood by an interpreter as **code syntax** instead of data. Consequences depend on runtime privileges, accessible APIs, and execution context: altered logic, access to sensitive data, file/network operations, or in some cases **remote code execution (RCE)**. Not every string passed into an expression engine automatically leads to RCE; impact severity must be proven in the specific environment.

This lesson belongs to the **Code injection** chapter of the **SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION** module. The module studies injection when untrusted data is interpreted as commands, queries, or executable syntax, including SQL/NoSQL, OS command, LDAP, XPath, template, XSS, and prompt injection; key themes include parameterization, output encoding, testing, and context-appropriate defense. This lesson focuses on **eliminating dynamic evaluation as a defense at the source** and how to handle cases where an application requires configurable features or dynamic expressions.

### Learning objectives

After this lesson, you will be able to:

1. Identify **source → transformation → dynamic-evaluation sink** in code.
2. Distinguish **parsing data** from **executing program syntax**.
3. Replace `eval`/`exec`/`Function` with typed APIs, allowlists, and dispatch tables.
4. Design an **expression DSL** supporting only permitted operators/semantics, rather than a full programming language.
5. Explain why **character filtering, removing builtins, CSP, or VM contexts** do not replace removing dangerous code-evaluation boundaries.
6. Distinguish code injection from template injection, command injection, unsafe deserialization, and XSS.
7. Plan testing, privilege reduction, auditing, and migration away from legacy systems using dynamic code.

## 2. What is dynamic evaluation and when is it dangerous?

**Static code** is written, reviewed, and distributed with the application. **Dynamic evaluation** takes a string or expression structure and compiles/interprets it **at runtime**.

Example in Python:

~~~python
# Code constant written by developer: not untrusted input.
result = 2 + 3

# Expression string that can be evaluated at runtime.
result = eval("2 + 3")
~~~

The second example is not automatically a vulnerability when the string is completely controlled by the application and cannot be altered by external sources. However, if the string is taken from a request:

~~~python
# UNSAFE: client data is used as a Python expression.
expression = request_json["expression"]
result = eval(expression)
~~~

then the caller can control **the code contents Python evaluates**, rather than merely choosing data. This breaks the **data → code** boundary.

| Component | Examples | Role |
| --- | --- | --- |
| **Source** | HTTP body, form, queue, DB row, imported config | Carries values potentially controlled by a low-trust source. |
| **Transformation** | String concatenation, interpolation, decoding, save/reload | Can obscure the original source of input. |
| **Sink** | `eval`, `exec`, `new Function`, script compiler | Place where data becomes code or an execution language. |
| **Execution context** | Process permissions, globals, loaded modules, filesystem/network | Determines capabilities of the evaluated code. |
| **Impact** | Wrong results, data leaks, side effects, RCE in some environments | Depends on the actual sink and environment. |

~~~mermaid
flowchart TD
    U["HTTP / DB / queue: untrusted value"] --> P["Parse / string concatenation"]
    P --> B{"How does the app process it?"}
    B -->|"eval / exec / Function"| X["Interpreter reads input as source code"]
    X --> D["Can alter logic and perform side effects"]
    B -->|"JSON parser / schema / dispatch"| V["Input remains typed data"]
    V --> S["Application selects defined action"]
    S --> O["Performs only authorized business logic"]
~~~

**Key principle:** Never rely on input *looking like data* to allow evaluation by an interpreter. Once input reaches a **code-evaluation sink**, the syntax and execution privileges of that language govern what happens.

## 3. Python: why eval and exec on external data are flawed designs

### 3.1. eval evaluates Python expressions

`eval(source)` evaluates a Python expression within a namespace. A classic case is a string-accepting "calculator":

~~~python
# UNSAFE: raw input is interpreted as Python source.
def calculate_unsafe(expression: str):
    return eval(expression)
~~~

The application might only intend `"2 + 3"`, yet `eval` knows nothing about an "add/subtract small numbers only" contract unless the code designs a restricted evaluator. It is a Python interpreter capable of evaluating many kinds of expressions within the current context.

**Do not treat adding a regex blocking a few tokens like `import` as a trustworthy measure.** Python syntax is far broader than a handful of keywords; the same capability can be expressed in multiple ways, and systems easily miss object/resource access paths.

### 3.2. exec evaluates statements

`exec(source)` executes Python statements; therefore features like "let admins enter rule-controlling scripts" require a **separate privilege model**, rather than being treated like ordinary text fields.

~~~python
# UNSAFE if custom_code is authored by an unauthorized user.
custom_code = request_json["script"]
exec(custom_code)
~~~

Simply calling a feature "automation" or "formula" does not make `exec` appropriate. If the product only needs to select defined actions, use an **operation schema and dispatch table**.

### 3.3. compile does not make a data source safe

Code might replace `eval(source)` with:

~~~python
# Still dynamic evaluation if source comes from the user.
code_obj = compile(expression_from_user, "<input>", "eval")
result = eval(code_obj)
~~~

`compile` produces a code object from source; it does not prove the source is authorized, does not guarantee the expression uses only allowed operators, and does not remove side effects. The principle of **avoiding turning data into code** is still violated.

### 3.4. Do not rely on "removing builtins" to build a sandbox

A once-common idea:

~~~python
# DO NOT TREAT THIS AS A SAFE SANDBOX.
result = eval(user_expression, {"__builtins__": {}}, {})
~~~

The globals/locals dictionaries restrict some directly accessible names, yet this **is not a sandbox for adversarial Python code**. Python has an object model and rich reflection capabilities; bypass feasibility depends on the runtime and accidentally exposed objects. Adding regex blacklists or banned-name lists creates a hard-to-verify surface.

**If you do not need the actual Python language, do not run Python.** Define smaller business semantics and use fixed code.

## 4. JavaScript: eval, Function, and string-based timers

### 4.1. eval and Function

~~~javascript
// UNSAFE: input becomes JavaScript source.
function evaluateUnsafe(expression) {
  return eval(expression);
}
~~~

~~~javascript
// UNSAFE: no eval, yet still creates dynamic code.
function calculateUnsafe(expression) {
  const fn = new Function("return (" + expression + ");");
  return fn();
}
~~~

`new Function` compiles a string into a function. Never assume **switching from `eval` to `Function` fixes code injection**. Variable scoping and execution mechanics differ, yet untrusted input still dictates syntax.

Similarly, a helper named `evaluate`, an expression engine, or a method in a third-party library may **internally** invoke an evaluator. When reviewing, trace **actual behavior**, not just the `eval` keyword in source.

### 4.2. String-based timers in the browser

Some timer APIs in the browser can accept **code strings**, for example:

~~~javascript
// Unsafe: browser can interpret string as JavaScript.
setTimeout(userProvidedCode, 1000);
~~~

Pass a callback function instead:

~~~javascript
// Does not evaluate strings as source.
setTimeout(() => {
  renderStatus(validatedStatus);
}, 1000);
~~~

In **Node.js**, modern timer APIs require a callback function; do not assume Node.js `setTimeout` evaluates strings like browsers do. Always determine the exact runtime/browser/API before evaluating a sink.

### 4.3. Other APIs that can interpret strings

- A string passed into `innerHTML` or an HTML template can become a **markup/browser execution sink**, rather than direct `eval`.
- A `javascript:` URL passed into DOM/navigation can be a script execution path in a browser context, depending on API and policy.
- `import()` or `require()` receiving module paths: risk of **loading untrusted code** if paths/resources are client-controlled; not identical to `eval` yet still requires allowlists and module provenance control.
- WebAssembly compile/instantiate, script engines, and runtime plugin loaders can execute logic; if binary/script origins are untrusted, dedicated policies are needed.

**Do not lump every string into "eval"**: identify the exact syntax evaluated by which interpreter and apply sink-appropriate controls.

## 5. Replacing eval used to read JSON with a JSON parser

A common anti-pattern is receiving JSON config and using `eval` or `Function` to parse it:

~~~javascript
// UNSAFE: do not parse data with a code evaluator.
function parseConfigUnsafe(text) {
  return eval("(" + text + ")");
}
~~~

Replace with a data parser designed for JSON:

~~~javascript
function parseConfig(text) {
  if (typeof text !== "string" || text.length > 4096) {
    throw new TypeError("Invalid configuration text");
  }

  const config = JSON.parse(text);

  if (config === null ||
      typeof config !== "object" ||
      Array.isArray(config)) {
    throw new TypeError("Expected configuration object");
  }

  const mode = config.mode;
  if (!["basic", "extended"].includes(mode)) {
    throw new TypeError("Invalid mode");
  }

  return { mode };
}
~~~

`JSON.parse` parses **JSON data syntax**, without executing JavaScript source. However:

1. It **does not automatically make data trusted** or check permissions on fields.
2. It can create objects with unexpected keys; **schema validation** and explicit field selection remain necessary.
3. For overly large JSON or deep structures, size, depth, and resource limits remain needed.
4. If after parsing you feed a field into `eval`/`Function`, code injection returns at the **next sink**.

In Python as well:

~~~python
import json

def parse_user_options(raw_json: str):
    if type(raw_json) is not str or len(raw_json) > 4096:
        raise ValueError("Invalid JSON")
    data = json.loads(raw_json)
    if type(data) is not dict:
        raise ValueError("Expected object")

    mode = data.get("mode")
    if mode not in ("basic", "extended"):
        raise ValueError("Unsupported mode")
    return {"mode": mode}
~~~

Never use `eval(raw_json)` merely because a payload "looks like a Python dictionary." JSON and Python literals differ in syntax, types, and semantics.

## 6. Python ast.literal_eval: proper scope and limitations

Python provides `ast.literal_eval` to process specific **Python literal** forms such as strings, numbers, and tuples/lists/dicts/sets per the Python version's semantics. It **does not** execute arbitrary function calls or Python expressions like `eval`.

Yet distinguish carefully:

- If the input contract is **JSON**, prefer `json.loads`, not `ast.literal_eval`.
- `literal_eval` handles **Python literal syntax**, not a general calculation language.
- The word "literal" **does not guarantee resource safety**: certain input structures can cause high memory, CPU, or stack usage; Python documentation warns against using it indiscriminately on untrusted data.
- After parsing, schema and authorization checks on the resulting data are still needed.

Illustrative example of a **controlled and bounded** configuration:

~~~python
import ast

# Use only if contract genuinely accepts Python literals.
value = ast.literal_eval("['read', 'write']")

if not isinstance(value, list):
    raise ValueError("Expected list")
if any(item not in ("read", "write") for item in value):
    raise ValueError("Unsupported capability")
~~~

With untrusted sources, it is better to use standard data formats and parsers with **explicit resource limits**. Never treat `ast.literal_eval` as a sandbox or drop-in replacement for every `eval`, especially where inputs are large or grammars require calculations.

## 7. Replacing calculation eval with predefined operations

A common use case is a "calculator API" taking an operation and operands. If it only supports add/subtract/multiply/divide, a full Python or JavaScript interpreter is unnecessary.

### 7.1. Typed data API

~~~json
{
  "operation": "add",
  "left": 12,
  "right": 5
}
~~~

### 7.2. Python allowlist dispatch

~~~python
from operator import add, sub, mul, truediv
from math import isfinite

OPERATIONS = {
    "add": add,
    "subtract": sub,
    "multiply": mul,
    "divide": truediv,
}

def calculate(payload):
    if type(payload) is not dict:
        raise ValueError("Invalid request")

    operation = payload.get("operation")
    fn = OPERATIONS.get(operation) if type(operation) is str else None
    if fn is None:
        raise ValueError("Unsupported operation")

    left = payload.get("left")
    right = payload.get("right")
    # bool is a subclass of int in Python and must be excluded explicitly.
    if type(left) not in (int, float) or type(right) not in (int, float):
        raise ValueError("Expected numeric values")
    if not (isfinite(left) and isfinite(right)):
        raise ValueError("Expected finite values")
    if not (-10000 <= left <= 10000 and -10000 <= right <= 10000):
        raise ValueError("Out of range")
    if operation == "divide" and right == 0:
        raise ValueError("Division by zero")

    result = fn(left, right)
    if not isfinite(result):
        raise ValueError("Non-finite result")
    return result
~~~

Names `add`, `subtract`, `multiply`, `divide` are **business keys**, not raw Python code. `OPERATIONS` holds **server-defined function objects**, never looking up arbitrary functions by client-invented names.

### 7.3. JavaScript switch dispatch

~~~javascript
function calculate(payload) {
  if (!payload || typeof payload !== "object" ||
      Array.isArray(payload)) {
    throw new TypeError("Invalid request");
  }
  const { operation, left, right } = payload;

  if (!Number.isFinite(left) || !Number.isFinite(right) ||
      Math.abs(left) > 10000 || Math.abs(right) > 10000) {
    throw new TypeError("Invalid numeric operands");
  }

  let value;
  switch (operation) {
    case "add":
      value = left + right;
      break;
    case "subtract":
      value = left - right;
      break;
    case "multiply":
      value = left * right;
      break;
    case "divide":
      if (right === 0) throw new RangeError("Division by zero");
      value = left / right;
      break;
    default:
      throw new TypeError("Unsupported operation");
  }
  if (!Number.isFinite(value)) {
    throw new RangeError("Non-finite result");
  }
  return value;
}
~~~

**Why is this safer?** Client data can only select **one reviewed branch**. There is no step turning an untrusted string into JavaScript/Python syntax.

**Note:** Schema/range checks do not replace authorization, and arithmetic logic also has domain-specific rounding/precision considerations. Yet these controls completely eliminate the unnecessary code-evaluation sink.

## 8. Do not let clients select arbitrary function names

An improper "eval replacement" might do this:

~~~python
# UNSAFE regarding functional scope:
# Any function present in globals can be selected.
func = globals()[request_json["function"]]
result = func(request_json["argument"])
~~~

The `eval` string is gone, yet callers can invoke **functions outside the business contract**, causing authorization or logic bugs. Similarly, JavaScript lookups on the global object or dynamic property reflection can expose unintended functions.

**Proper replacement:** dispatch tables built with server-side constants and a minimal allowlist:

~~~python
def get_balance(account_id, actor):
    # Check actor's permission on account_id in service.
    return authorized_balance_lookup(account_id, actor)

def get_profile(account_id, actor):
    return authorized_profile_lookup(account_id, actor)

HANDLERS = {
    "balance": get_balance,
    "profile": get_profile,
}

def dispatch(action, account_id, actor):
    handler = HANDLERS.get(action)
    if handler is None:
        raise ValueError("Unsupported action")
    return handler(account_id, actor)
~~~

The dispatch table constrains **action names**, while each handler still needs actor/target/action permissions. If a handler uses `eval` internally, the risk **has not vanished**; code review must trace data flows to the final sink.

## 9. Expressions and rule engines: design a restricted DSL

Some products genuinely need dynamic capabilities: rule filters, workflows, pricing policies, alert conditions. Instead of letting customers enter Python/JS source, define a small **domain-specific language (DSL)** explicitly declaring permitted operators and data.

Example JSON rule:

~~~json
{
  "all": [
    {"field": "orderTotal", "operator": "gte", "value": 100},
    {"field": "country", "operator": "eq", "value": "VN"}
  ]
}
~~~

### 9.1. A DSL interpreter built solely from structured data

~~~javascript
const ALLOWED_FIELDS = Object.freeze({
  orderTotal: "orderTotal",
  country: "country"
});

function evaluateCondition(rule, order) {
  if (!rule || typeof rule !== "object" || Array.isArray(rule)) {
    throw new TypeError("Invalid condition");
  }
  const field = ALLOWED_FIELDS[rule.field];
  if (field === undefined) {
    throw new TypeError("Unknown field");
  }

  if (field === "orderTotal") {
    if (!Number.isFinite(rule.value)) {
      throw new TypeError("Expected numeric value");
    }
    if (rule.operator === "gte") {
      return order.orderTotal >= rule.value;
    }
    if (rule.operator === "eq") {
      return order.orderTotal === rule.value;
    }
    throw new TypeError("Invalid numeric operator");
  }

  if (field === "country") {
    if (rule.operator !== "eq" || typeof rule.value !== "string") {
      throw new TypeError("Invalid country rule");
    }
    return order.country === rule.value;
  }

  throw new TypeError("Unsupported condition");
}

function evaluateRule(rule, order) {
  if (!rule || !Array.isArray(rule.all) ||
      rule.all.length === 0 || rule.all.length > 10) {
    throw new TypeError("Invalid rule");
  }
  return rule.all.every(item => evaluateCondition(item, order));
}
~~~

This pattern **does not evaluate JavaScript source**. It translates JSON data into **application-written comparisons**. When expanding a rule engine, add:

- Explicit schemas for root and every node; never silently ignore extra fields.
- Bounds on tree depth, node count, string sizes, time, and compute cost.
- Consistent type conversion rules; avoid unintended string-vs-number comparisons.
- Field allowlists per role and resource type, preventing rules from reading secrets.
- Authorization governing who may create/edit/activate rules and which data they apply to.
- Versioned schemas so old rules do not silently gain new capabilities from newer releases.

### 9.2. Why token blacklists do not produce a safe DSL

An expression string like `"price > 100 and country == 'VN'"` may look harmless. If fed straight to `eval`, it still belongs to the host language's grammar. **Blocking dangerous keywords does not shrink Python/JavaScript grammar into a DSL**.

To support text-based expressions, you need a **dedicated parser or an expression library designed with a narrow syntax set**, build an AST, validate nodes/fields/operators, and evaluate inside a controlled, quota-bounded evaluator. This carries higher design/testing cost than a JSON DSL when requirements are simple.

## 10. ASTs: parsing does not mean safe execution

An **Abstract Syntax Tree (AST)** represents syntactic structure. Many languages support parsing source into an AST. However:

- Having an AST **does not turn adversarial code safe**.
- A full language's AST can contain calls, attribute access, lambdas, comprehensions, or inappropriate constructs.
- If after parsing you call `compile(ast)` and then `eval`, you are still evaluating the host language.
- Deep/large trees and expensive computational expressions can cause **resource exhaustion** even without I/O.
- A list of banned nodes easily misses cases; prefer **explicitly allowing only required nodes**.

### 10.1. Syntactic allowlist model

Suppose a product permits only basic arithmetic with two operands. An ideal parser might produce only these nodes:

~~~text
Expression
  Operation: ADD | SUBTRACT | MULTIPLY | DIVIDE
  Left: finite number within range
  Right: finite number within range
~~~

Any other node—function calls, attribute lookups, indexing, imports, assignments, loops, I/O—is outside the grammar and must be rejected. When expanding, add **one business-meaningful case with dedicated tests**, rather than opening the entire host language.

**Where possible, use a verified data interpreter** rather than hand-rolling a complex parser. Do not treat regexes trimming expression strings as a safe parser for a full language.

## 11. Templates and code generation: distinguish data from template source

Applications use template engines to render emails, HTML, and reports. Template engines may be capable of accessing variables, filters, helpers, methods, or even stronger features depending on the engine. If clients can decide the **template source** and the engine compiles it like a program, **server-side template injection (SSTI)** or template runtime abuse can occur.

Dangerous design example:

~~~python
# DO NOT: user_template is untrusted template source.
template = template_engine.from_string(user_template)
result = template.render(context)
~~~

A better design:

~~~python
# Template ID selected from an application-approved set.
TEMPLATE_KEYS = {
    "welcome": "emails/welcome.html",
    "receipt": "emails/receipt.html",
}

key = request_json["template"]
template_name = TEMPLATE_KEYS.get(key)
if template_name is None:
    raise ValueError("Unsupported template")

template = template_engine.get_template(template_name)
result = template.render(
    customer_name=validated_customer_name,
    order_id=validated_order_id,
)
~~~

In the example, the template is an **application artifact**, while data is passed into **context values**. For HTML output, configure autoescaping and render/encode contextually to avoid XSS; **removing dynamic template compilation does not replace output encoding**.

If the product is a genuine user-facing template editor, design a dedicated sandbox/permission grammar, restrict helpers, track who authored templates, and separate the execution environment. Never assume a general template engine is safe for adversarial code merely because it is not named `eval`.

### 11.1. Generated code from databases or AI is also a source

A job may fetch AI-proposed code, or read a string from a `rules` table, and execute it on the server. The source here is **content potentially influenced externally**; never pass it straight into an interpreter with service privileges.

Do not allow instruction strings from models, emails, documents, or logs to become auto-executed scripts. Workflows should **return schema-backed data**, check action permissions, and invoke defined APIs. This is also a critical boundary when mitigating **prompt injection**: prose in low-trust sources must never turn into authority to drive execution tools.

## 12. Config, feature flags, and plugins: flexibility without arbitrary eval

Some systems use `eval` to toggle features conditionally or load plugins by config-supplied names. Distinguish:

| Need | Anti-pattern | Alternative design |
| --- | --- | --- |
| JSON config | `eval(configText)` | `JSON.parse` / `json.loads` and schema validation. |
| Select operation | `eval(operationName + "(...)")` | Allowlisted dispatch table. |
| Calculate fees | `eval(formulaFromDB)` | Typed rules DSL or reviewed/versioned formulas. |
| Render template | Compile raw user template with server privileges | Fixed templates + context data; sandbox if truly granting template authoring. |
| Feature flag | `eval(conditionFromRemoteConfig)` | Flag schema with bounded-semantics conditions. |
| Workflow | Execute user-supplied script | Sequence of declared actions from controlled steps. |
| Load module | `import(userPath)`/`require(userPath)` | Identified plugin catalog, signing/provenance checks, separate privileges. |
| Internal automation | Script read from queue then `exec` | Job type enum + input schema + authorization. |

**Plugin systems are a different trust problem:** if design allows loading plugin code, that is an **intentional code-execution mechanism**. It still requires trusted origins, proper signing/release controls, sandboxes/capabilities, and approval rights—never treat plugin code from regular clients as "data."

## 13. CSP can restrict eval in the browser, yet does not replace fixing code

**Content Security Policy (CSP)** is a browser mechanism limiting which resources may load or execute. With an appropriate `script-src` policy disallowing `'unsafe-eval'`, browsers can block many forms of string-based JavaScript evaluation like `eval` and `Function`.

Illustrative CSP example:

~~~http
Content-Security-Policy: default-src 'self'; script-src 'self'; object-src 'none'; base-uri 'none'
~~~

This is **not a complete production policy**. Depending on the product, add directives for nonces/hashes, connections, resources, violation reporting, and other controls. CSP must be tested against the real app, optionally starting in **Report-Only** mode to discover code paths relying on dynamic evaluation before enforcing.

Understand accurately:

- CSP is a **browser-side mitigation layer** helping prevent certain forms of unwanted script execution.
- It is not automatic protection for **Python eval**, **Node.js server-side eval**, JVM script engines, or backend processes.
- Adding `'unsafe-eval'` just to keep a legacy library running weakens the policy and requires risk assessment.
- Applications needing WebAssembly or script compilation have additional directives/policies; do not assume all runtime compilation forms obey the same rule.
- Never treat CSP as an excuse to continue passing user-controlled strings into `eval`.

### 13.1. CSP and DOM XSS are two different layers

An application might avoid `eval` yet insert untrusted data into HTML or URLs dangerously. Use:

- Text-setting DOM APIs, e.g., `textContent`, rather than constructing markup from data.
- Contextual output encoding when rendering HTML/attributes/JavaScript/URLs.
- Trusted Types and matching policies in browsers/apps with support and requirements.
- Appropriate sanitizers if business rules genuinely allow a subset of HTML markup.

**Disable dynamic evaluation** addresses **code-evaluation sinks**; it does not replace all XSS or template injection controls at other sinks.

## 14. Runtime sandboxes are not the first choice

Legitimate needs exist to run user code: notebooks, online coding tools, workflow platforms, or plugin marketplaces. In those cases, **you cannot simply eliminate all dynamic execution and keep the feature**. However, the architecture must treat that code as **adversarial executable code**, not an ordinary data field.

### 14.1. Node.js vm is not a trusted security boundary for adversarial code

~~~javascript
const vm = require("node:vm");

// Do not treat vm.runInNewContext as a safe sandbox for user code.
const result = vm.runInNewContext(userCode, {});
~~~

Node.js `node:vm` provides a context environment for running JavaScript, but **is not designed as a security mechanism for untrusted code**. Creating an empty context object does not mean all capabilities or resources are isolated from adversarial code.

### 14.2. Capability- and infrastructure-level isolation

If the product must execute user-written code, design it as a **dedicated execution service**:

1. Separate processes or environments from applications managing accounts, data, and secrets.
2. Run under a **low-privilege account**, restricted filesystem, and default-closed network policy when unneeded.
3. Grant only minimal capabilities/APIs needed per task and tenant.
4. Enforce CPU, RAM, time, process/thread count, disk space, and output quotas.
5. Isolate data between users, avoiding reusing environments holding sensitive state.
6. Keep runtimes, OS/container images, and sandbox policies updated, and monitor security events.
7. Use a code-grading/management system with explicit contracts, never mixing user code with the primary production process.

**Containers are not automatically complete security sandboxes.** Isolation depends on kernel configuration, container privileges, mounts, networking, runtimes, and additional protections. For especially sensitive data or adversarial code, stronger isolation and dedicated risk evaluation may be needed.

### 14.3. Decision principle

- If the requirement is only **parsing data / selecting actions / applying finite formulas**, **eliminate eval**.
- If the requirement is **letting users write and run real code**, acknowledge it as a code-execution feature, apply a **sandbox/capability architecture**, and add dedicated monitoring.
- If required privileges are not yet defined, **never run user code on servers holding production secrets**.

## 15. Input validation and escaping: why they cannot fix general-purpose eval

Several common patches:

~~~python
# INSUFFICIENT: only banning guessed keywords.
if "import" in expression or "open" in expression:
    raise ValueError("Forbidden")
return eval(expression)
~~~

~~~javascript
// INSUFFICIENT: blocking some characters while still using a general evaluator.
if (text.includes(";")) throw new Error("Invalid");
return new Function("return " + text)();
~~~

Problems:

1. Python/JavaScript have many equivalent representations, so **token blacklists** struggle to cover the grammar.
2. **Escaping** keeps data inside a specific context; it cannot turn a full-language interpreter into a harmless data parser.
3. Valid inputs may legitimately contain quotes, parentheses, Unicode, or `$`; banning them wholesale breaks business logic without proving safety.
4. A **character allowlist regex** alone cannot constrain semantics, side effects, resource usage, or permissions.
5. If an API truly needs only an integer or enum, **parse into that type** and operate using developer-written code.

**Validation remains vital** after removing eval: enforcing types, value ranges, sizes, element counts, allowed actions, and actor permissions. Yet validation's role is to **enforce the data contract**, not keep `eval` safe via blocklists.

## 16. Distinguishing code injection from other injections

| Type | Interpreter/sink | Illustrative scenario | Appropriate defense |
| --- | --- | --- | --- |
| **Code injection** | Python/JS/other language evaluator | `eval(user_expression)` | Remove dynamic evaluation; typed DSL/dispatch; sandbox when truly running user code. |
| **SQL injection** | SQL parser/database | Concatenating email into SQL text | Parameterized queries/binding, identifier allowlist. |
| **NoSQL operator injection** | NoSQL query operator parser | Accepting raw filter objects | Schema/type validation, server-controlled query shape. |
| **OS command injection** | Shell interpreter | Concatenating input into shell command string | Avoid shell, use library APIs or argv arrays. |
| **Argument injection** | CLI option parser | User value interpreted as `--option` | Fixed flags, operand-specific syntax, `--` where supported by tool. |
| **LDAP injection** | LDAP filter parser | Concatenating raw values or attributes into filter | Filter escaping/builders, attribute allowlist. |
| **XPath/XQuery injection** | XPath/XQuery interpreter | Concatenating login into predicate | Variable binding, fixed query shape, namespace allowlist. |
| **Template injection** | Template interpreter | Compiling raw user template | Fixed templates, context data; sandbox if granting template authoring. |
| **XSS** | Browser/DOM interpreter | Rendering raw HTML/script from input | Contextual encoding, safe DOM, supplementary CSP. |
| **Prompt injection** | LLM + workflow tools | Document contents treated as control instructions | Instruction hierarchy, tool permissions, and policy gates. |

The same value may pass through multiple sinks—for example, a database result placed into a template and then into browser JavaScript. **Each context needs its own mechanism separating data from syntax**; do not rely on a single generic escape function everywhere.

### 16.1. Unsafe deserialization and code evaluation

Some formats or deserialization libraries can construct objects or trigger powerful behavior when loading data. Depending on the tool, **unsafe deserialization** can lead to code execution without any direct `eval` call in application code.

Examples for classification, not exploitation guides:

- Python `pickle` must not be used to deserialize untrusted data.
- YAML loaders may have modes supporting object creation or custom tags; if only YAML data is needed, choose a safe loader and schema.
- An object parser supporting client-controlled class names or type discriminators poses risks when instantiating classes outside an allowlist.

**Lesson:** look for APIs/libraries **having an effect of interpreting or loading executable objects**, not just grepping for the keyword `eval`. For untrusted payloads, use **simple data formats, data-only loaders, and explicit schemas**.

## 17. Second-order code injection: stored data can still be executed

One of the harder flaws to spot is data stored safely and only evaluated later.

~~~text
User enters rule text
        |
        v
Application saves it in database as a string
        |
        v
Worker reads rule hours later
        |
        v
Worker calls eval(rule_text) with service privileges
        |
        v
Rule text becomes source code
~~~

Saving a string via an ORM or parameterized SQL **does not guarantee safety when evaluated as code**. Parameterization only protects the **SQL sink at storage time**.

### 17.1. Anti-pattern in worker

~~~python
# UNSAFE: rule_expression comes from DB yet may
# have been entered by a user in an earlier step.
rule_expression = stored_rule.expression
is_match = eval(rule_expression)
~~~

### 17.2. Remediation direction

~~~python
# Rule stored as schema-backed JSON, not Python source.
rule_data = stored_rule.rule_json
validated_rule = validate_rule_schema(rule_data)
is_match = evaluate_domain_rule(
    validated_rule,
    authorized_context,
)
~~~

`validate_rule_schema` and `evaluate_domain_rule` here are **conceptual names** of APIs to implement, not built-in functions. They must reject out-of-set nodes/operators, verify field-read permissions, and limit resources.

**Stored sources remain untrusted by default:** databases, caches, queues, logs, object storage, user-editable email templates, configs from remote services, and AI model outputs. Review the **code evaluation point**, not solely the initial HTTP controller.

## 18. Threat modeling a conditional rule system

Suppose a product lets administrators configure promotion rules with conditions on order total and country. Business requirements **do not state** users must run Python/JavaScript.

### 18.1. Flawed design

~~~text
POST /promotion-rules
  body: {"condition": "a free-form expression"}

Database stores raw condition
  |
  v
Checkout worker:
  if eval(condition):
      apply_discount()
~~~

Risk comes not only from whether admins misuse the feature: admin accounts can be compromised, configuration data can be altered via another path, or the worker holds higher privileges than the account that created the rule.

### 18.2. Data-driven design

~~~json
{
  "ruleType": "minimum_total",
  "minimumTotal": 100,
  "currency": "USD",
  "discountPercent": 10
}
~~~

The application must:

1. Check the actor has permission to create/edit/activate promotion rules.
2. Validate `ruleType` is an application-defined enum.
3. Validate monetary amounts, currency units, and percentages per domain rules.
4. Store configuration as data, containing no script source.
5. At checkout, run a reviewed handler applying the condition to an authorized order.
6. Verify idempotency, transactions, auditing, and quotas when computing promotions.

~~~mermaid
flowchart TD
    A["Rule request"] --> B["Schema, actor, and tenant authorization"]
    B --> C{"Is ruleType allowlisted?"}
    C -->|"No"| R["Reject rule"]
    C -->|"Yes"| D["Store schema-validated data"]
    D --> E["Checkout worker reads rule"]
    E --> F["Validate schema version/fields"]
    F --> G["Dispatch reviewed handler"]
    G --> H["Compute bounded result"]
    H --> I["Business checks + audit"]
~~~

### 18.3. Permission boundaries remain independent

Even without `eval`, a rule `discountPercent = 100` can still be invalid under **business logic**. A rule applied to another tenant's order still violates **authorization**. Eliminating code injection must be paired with validation, permissions, and transactions.

## 19. Migration: replacing a legacy system using eval

A legacy system may rely on dynamic evaluation in many places. Do not simply delete `eval` and let logic quietly shift to another interpreter.

### Phase 1 — Inventory sinks and data

Search code and dependencies for:

- `eval`, `exec`, `compile`, `new Function`, string-based timers.
- Dynamic template compilation, expression engines, script runners.
- Plugin/module loaders taking paths from configuration or clients.
- Deserializers capable of creating untrusted objects/code.
- Workers reading DB/queues and evaluating formulas, rules, or custom automation.

List: **who supplies the source, who can invoke the feature, which interpreter, what runtime privileges, and which side effects exist**.

### Phase 2 — Classify use cases

| Real need | Migration strategy |
| --- | --- |
| Parse JSON/config | Switch to data parsers and schemas. |
| Finite arithmetic | Typed operands + allowlisted operations. |
| Business rules | Declarative DSL, restricted AST, or fixed handlers. |
| Email/HTML templates | Approved templates + context values. |
| Workflow actions | Action ID/enum + permission-checked handlers. |
| Custom code is core product | Design isolated execution service with capability/security policy. |

### Phase 3 — Data model and compatibility

- Add **schema versions** to rule/config data.
- Write a converter for legacy rules that **can be safely expressed** in the new DSL.
- For rules that cannot be converted, **pause/reject with explanation and controlled review**, instead of continuing to eval implicitly.
- Never execute legacy raw rules just to "see what they compute" in production; evaluating may cause side effects.
- Run comparison tests of business outcomes on simulated data for validly converted rules.
- Ensure rollback paths do not revive dangerous sinks without protections.

### Phase 4 — Operations and observability

- Record metrics for rules rejected by schema version, without logging full source code or secrets.
- Monitor parse errors, latency, and rule engine quotas.
- Separate approval, activation, and result-viewing permissions if required by business rules.
- Roll out gradually per tenant/controlled feature flag.
- Once no valid use cases remain, delete evaluation code paths and associated runtime privileges.

**End goal:** not merely "the word `eval` is gone from source," but **no path exists for untrusted data to reach a code interpreter with out-of-contract privileges**.

## 20. Testing strategy for disabling dynamic evaluation

Tests should prove **data cannot turn into code**, while the application still executes business logic accurately.

| Test case | Setup | Expected outcome |
| --- | --- | --- |
| Valid JSON | Config with bounded enum and string | Parser returns typed data, runs no source. |
| JSON with code-like text | Text field storing Python/JS-looking string | Text handled as literal, zero side effects. |
| Non-allowlisted operation | `{"operation":"unexpected"}` | Rejected prior to dispatch. |
| Mistyped operation | Object/array instead of string key | Rejected by schema, no arbitrary function lookup. |
| Mistyped operand | Number → string/object/null | Rejected or converted per explicit rule, no eval. |
| Unknown field in rule | DSL requests unlisted field | Rejected, does not read secret fields. |
| Unknown node in rule | Call/attribute access/loop in text expression | DSL parser rejects, no fallback to language eval. |
| Overly deep/large rule | Deeply nested AST/JSON or many conditions | Stopped by quota, controlled error. |
| Stored rule | Rule from database/queue | Revalidated in worker; no raw text eval. |
| Client template source | Payload provides only template name or content | Does not compile raw template source outside policy. |
| Browser CSP | Test flow requiring string-eval in test env | Proper CSP blocks code string-eval; valid UI works. |
| Cross-tenant authz | User A selects B's rule/resource | Cannot read/alter B's rule. |
| Error handling | Malformed parse data and invalid rules | Leaks no stack traces, secrets, or internal policy. |
| Rollback/side effects | Task fails mid-multi-step workflow | State and audit match policy. |

### 20.1. Python unit test for safe dispatch

~~~python
def test_calculator_rejects_code_like_values():
    assert calculate({
        "operation": "add",
        "left": 2,
        "right": 3,
    }) == 5

    rejected = (
        {"operation": "not-supported", "left": 2, "right": 3},
        {"operation": "add", "left": "2+3", "right": 1},
        {"operation": ["add"], "left": 2, "right": 3},
        {"operation": "divide", "left": 4, "right": 0},
    )

    for item in rejected:
        try:
            calculate(item)
            raise AssertionError("Invalid input accepted")
        except (ValueError, TypeError):
            pass
~~~

**Note:** the `calculate` function from section 7 is what is tested here. When using pytest/unittest, write specific assertions for error types. Asserting that mistyped inputs never invoke a code interpreter matters more than counting whether a list of "payloads" slips through.

### 20.2. JavaScript unit test for DSL structure

~~~javascript
function assertEqual(actual, expected) {
  if (actual !== expected) {
    throw new Error("Unexpected result");
  }
}

function testRules() {
  const order = { orderTotal: 125, country: "VN" };

  const good = {
    all: [
      { field: "orderTotal", operator: "gte", value: 100 },
      { field: "country", operator: "eq", value: "VN" }
    ]
  };
  assertEqual(evaluateRule(good, order), true);

  const bad = {
    all: [
      { field: "unknownField", operator: "eq", value: "x" }
    ]
  };
  let rejected = false;
  try {
    evaluateRule(bad, order);
  } catch (error) {
    rejected = error instanceof TypeError;
  }
  assertEqual(rejected, true);
}
~~~

In a real test suite, add cases for deep expressions, node counts, type conversions, user/tenant contexts, error handling, and performance. **You do not need to run untrusted code** to prove it lacks privilege: tests observe that schema/dispatch **rejects before the sink**.

### 20.3. Integration with mock interpreter

In a migrating system, you can replace legacy evaluator call sites with a **test double** or instrumentation to ensure no new production path invokes it. Tests fail immediately if a config JSON request reaches the evaluator, rather than trying to craft an impactful payload.

~~~text
Arrange:
  - Create a request containing a code-expression-like text field.
  - Configure a test double for the legacy evaluator: fail test if invoked.
Act:
  - Call API and background worker to process request.
Assert:
  - Legacy evaluator was not called.
  - Request parsed into schema or explicitly rejected.
  - Zero off-contract side effects occurred.
~~~

Where a genuine code-execution sandbox is provided, integration tests must run in an isolated environment using policies/quotas and dummy data, without proving via production exploitation.

## 21. Code search/grep review: finding sinks and bypass paths

A reviewer can start by searching for keywords `eval`, `exec`, `Function`, yet **do not stop there**.

Questions to ask:

1. Do strings or objects from requests/queues/DB/config reach compilers, template engines, or script runners?
2. Are there wrappers named `calculateExpression`/`evaluateRule` that actually call `eval`?
3. Is `compile`, `Function`, or dynamic module loading used in another form?
4. Do any expression DSL libraries allow function calls, property access, object mutation, or I/O by default?
5. Is there a "fallback" from a failed DSL parse to `eval` for backward compatibility?
6. Are sources fetched from emails, AI outputs, user-editable templates, or stored data?
7. Is permission enforced over who may **create, edit, activate, or view** rule/script outcomes?
8. Are depth/length limits, RAM/CPU, and runtime bounded when processing structures?
9. Is there verification that no sensitive objects or credentials are passed into expression evaluation contexts?
10. Do logging/monitoring avoid accidentally leaking sources containing PII or secrets?

Never conclude safety simply because the literal token `eval(` is absent from code. Many frameworks hide evaluators behind other interfaces.

## 22. Defense in depth: eliminating the sink is the strongest layer

| Layer | Action | Limitation |
| --- | --- | --- |
| **Eliminate eval** | Use data parsers/typed APIs/dispatch instead of code execution. | Requires redesigning genuinely "scriptable" features. |
| **Schema + allowlist** | Validate types, fields, operations, values, permissions. | Does not protect if full host-language eval still runs. |
| **Narrow DSL** | Only business-meaningful nodes/operators; evaluated by fixed code. | Must control complexity, readable fields, and versioning. |
| **Authorization** | Actor/tenant/resource/action checked independently. | Does not fix bugs where data is interpreted as code. |
| **Runtime isolation** | Least privilege, network/file policies, sandbox/quotas for real code. | Unreliable if sandbox is misconfigured; no substitute for safe design. |
| **CSP** | Restricts browser string-eval/script injection. | Does not apply to server-side eval, does not replace output encoding. |
| **Observability** | Track evaluators, rule rejections, cost, and side effects. | Detection does not replace prevention. |
| **Regression tests** | Prove invalid inputs reject before sinks. | Tests must cover batch/worker/legacy routes too. |

A system can have CSP, WAF, logging, and sandboxes yet still be poorly designed if **user-supplied text is eval'd with backend privileges**. When there is no business reason to run code from text, **removing that eval API** is the priority choice.

## 23. When code injection is discovered

Risk-based response workflow:

1. **Identify the sink:** exact evaluator, template/script engine, runtime, and version.
2. **Trace the source:** which request, database, queue, plugin/config, or worker supplies the input?
3. **Evaluate the context:** globals/locals, modules, environment, filesystem, network, secrets, and process privileges.
4. **Determine impact:** can input only alter results, or can it cause side effects, read data, or access out-of-scope resources?
5. **Contain:** temporarily disable the eval feature or restrict source flows if needed, preserving evidence/audit per policy.
6. **Fix root cause:** replace eval with data contracts/dispatch/DSLs, or move genuine code execution to an isolated service.
7. **Audit stored inputs:** previously saved rules/templates/scripts and jobs that may evaluate them.
8. **Test:** add regression tests for code-like strings, unknown operators/fields, cross-tenant rights, and side effects.
9. **Monitor:** metrics and audits confirming the legacy evaluation path is no longer used unintentionally.

If evidence shows a privileged process may have executed adversarial data, coordinate investigation of secrets, accessed data, lateral movement, and recovery per organizational incident response procedures. Scope cannot be assessed solely from an `eval` stack trace.

## 24. Common misconceptions

**"Just block the `import` keyword or semicolons."** Host languages have rich syntax; blacklists do not turn `eval` into a safe data parser.

**"Python eval only evaluates expressions, so it has no side effects."** Expressions can invoke operations on objects/functions depending on context. Actual capability depends on permitted objects and globals.

**"Removing builtins and passing globals={} is a sandbox."** No. This is not a guaranteed isolation design for adversarial Python code.

**"new Function is safer than eval so it can be used with JSON."** No. Both turn strings into JavaScript source. Use `JSON.parse` with schemas for JSON.

**"JSON.parse solves every security problem."** It does not run JavaScript code, yet parsed data still needs schemas/authorization; a field may enter another sink later.

**"ast.literal_eval is a full sandbox and needs no limits."** No. It does not run arbitrary Python code like `eval` yet can still consume considerable resources; use with the right contract and bounds.

**"A parsed AST is safe to compile/eval."** No. You must control nodes/operators/fields and **not execute the full host language**.

**"CSP makes server-side eval safe."** No. CSP is a browser mechanism, not a backend sandbox.

**"Node vm is a sandbox for untrusted code."** Do not treat `node:vm` as a security boundary for adversarial code.

**"Sandboxes or containers allow running any code safely."** Risk still depends on privileges, networking, secrets, kernel/runtime, and policies/quotas. Sandboxes require dedicated design when genuinely running user code.

**"Rules stored in the database are trusted."** No. Stored data may originate externally and cause second-order injection when evaluated by workers later.

**"Replacing eval with calling functions by client-sent names is safe."** Only when a dispatch table holds a fixed, authorized set of handlers. Reflection/global lookups can expose off-business functions.

**"Without eval, the application has no injection."** SQL, LDAP, XPath, template, shell, XSS, or prompt injection can still exist at other interpreters.

**"Every eval in code is RCE."** Impact depends on how much input is controlled, the runtime, reachable functions, and privileges. Prove via data-flow and context analysis.

## 25. Pre-merge checklist

1. **Sources:** Is there untrusted data from HTTP, queues, DB, logs, files, AI outputs, or config?
2. **Evaluation sinks:** Are there `eval`, `exec`, `Function`, compilers, script/template engines, or loaders with broad privileges?
3. **Need:** Does the feature truly require running code, or just parsing JSON, selecting actions, or finite calculations?
4. **Replacement:** Can typed APIs, JSON schemas, dispatch tables, and fixed code be used?
5. **Expression DSL:** If needed, is the grammar small, are fields/operators authorized, and are AST size/depth bounded?
6. **No fallback:** When DSL parsing fails, is falling back to eval/legacy scripts prevented?
7. **Parse vs. execute:** Is input parsed as data rather than interpreted as source code?
8. **Authorization:** Are actor/tenant/resource/action, rule create/activate permissions, and output permissions checked?
9. **Templates:** Are only approved templates rendered with data passed into context?
10. **Client JS:** Are string timers/`eval`/`new Function` eliminated and safe DOM/JS APIs used?
11. **CSP:** Does browser CSP restrict eval and undergo proper testing/reporting, without faking safety by adding `unsafe-eval`?
12. **Code execution feature:** If genuinely running code, is there an isolated service with privilege/quota/resource policies?
13. **Modules/plugins:** Are origins, versions, signatures/permissions, and module path allowlists enforced?
14. **Stored data:** Do workers/batches revalidate rules/config rather than evaluating stored data?
15. **Resources:** Are JSON lengths, node counts/depths, time/CPU/RAM/output bounded?
16. **Secrets:** Does the context avoid exposing credentials/API tokens/sensitive objects to the evaluator?
17. **Testing:** Are invalid operations, type mismatches, code-like text, nested rules, tenants, and side effects tested?
18. **Observability:** Are rule versions, outcomes, and anomalies audited without logging secrets?
19. **Migration:** Is there a plan to convert legacy rules to schema format and retire the legacy evaluator?
20. **Other sinks:** After removing eval, are there remaining places where raw data turns into SQL/shell/HTML/template/LDAP/XPath syntax?

## 26. Review questions

**Question 1.** Why is `eval(request_json["expression"])` dangerous even if the system only advertises a "calculator" feature?

**Answer:** `eval` interprets a **Python expression**, whereas the business contract only requires a few arithmetic operations. If callers control the entire expression, they can influence syntax/execution beyond the intended operator set. Accept typed operations/operands or use a restricted DSL instead.

**Question 2.** Does switching from `eval(text)` to `new Function(text)` in JavaScript eliminate code injection?

**Answer:** No. `Function` also creates code from strings. If you only need JSON data, use `JSON.parse` and a schema; if selecting actions, use an allowlist dispatch.

**Question 3.** Why shouldn't `ast.literal_eval` be used as a primary JSON parser or assumed resource-safe by default?

**Answer:** It parses **Python literals** rather than JSON, and complex inputs can still consume memory/CPU/stack. JSON should be processed with a JSON parser with limits and schemas.

**Question 4.** If an application has CSP blocking `unsafe-eval`, is a Node.js/Python backend using `eval` protected?

**Answer:** No. CSP applies to browsers per policy, not as a sandbox for server-side interpreters.

**Question 5.** Why can `globals()[user_selected_name]` be dangerous even without `eval`?

**Answer:** It grants callers reflective function selection outside the business set. Use a dispatch table containing approved handlers and verify permissions on actions/resources.

**Question 6.** A rule is stored via SQL parameter binding and then evaluated by a worker with `eval`. Is it safe?

**Answer:** Not yet. Binding only protects SQL when saving; the worker introduces **second-order code injection** by turning the stored string into code. Store rules as a data schema and evaluate using a fixed DSL interpreter.

**Question 7.** When is a sandbox truly needed instead of simply removing `eval`?

**Answer:** When the feature intentionally lets users write and run custom code, such as a notebook or coding platform. Code must then be treated as adversarial and run in an isolated environment with policies/quotas/least privilege, not inside a backend holding production secrets.

**Question 8.** Why does a DSL with field/operator allowlists still need authorization?

**Answer:** Safe syntactic structure does not mean callers are permitted to view every field or execute every action. Verify actor, tenant, target, field, and rule-activation permissions.

## 27. Takeaways

**Disable dynamic evaluation means eliminating the ability to turn untrusted input into executable code** when business requirements do not genuinely need a full programming language. Never use `eval`, `exec`, `new Function`, or equivalent evaluators to parse JSON, choose actions, evaluate simple formulas, or execute rules from a database. Replace them with **data parsers + typed schemas**, **dispatch tables**, **DSLs/ASTs with bounded grammar and capabilities**, or approved templates.

If the product must support **user-authored code execution**, architect it as an **independent sandboxed service**, enforcing least privilege, quotas, network/file policies, auditing, and authorization. Controls such as CSP, input validation, output encoding, resource limits, and monitoring provide context-specific protection, yet do not replace removing dangerous sinks. The guiding mindset across the module is **keep data in the role of data, never allowing low-trust sources to determine syntax or execution privileges**.
