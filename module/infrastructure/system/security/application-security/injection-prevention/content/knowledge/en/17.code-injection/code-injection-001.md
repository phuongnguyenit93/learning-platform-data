# eval and exec risk

## Learning objectives

After this lesson, you will be able to:

- Explain **code injection**: untrusted data is placed into a **source code interpretation or execution context**, rather than remaining data.
- Identify dangerous sinks: JavaScript `eval`, `Function` constructor, string-based timers; Python `eval`, `exec`, `compile`; template/plugin mechanisms or expression engines capable of running code.
- Distinguish **code execution** from **OS command execution**: JavaScript `eval` differs from `child_process.exec`, and Python `exec` differs from `os.exec*` or `subprocess`.
- Analyze **source → transform → sink → privilege**, including direct input, stored data, configuration files, templates, and AI-generated code.
- Replace string code execution with a **JSON parser**, **allowlist dispatch**, **restricted AST/DSL**, dedicated libraries, or fixed business logic.
- State the limitations of escaping, regex blacklists, disabling certain built-ins, and sandboxing mechanisms along with the isolation conditions required if the product genuinely needs to run untrusted code.
- Design context-aware tests and defense checklists for code injection on the client and server.

This lesson belongs to the **Code injection** chapter of the **SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION** module. The module teaches how to prevent untrusted data from being interpreted as SQL/NoSQL queries, OS commands, LDAP/XPath filters, templates, HTML/JavaScript, or prompt instructions. For this topic, the key boundary is **data → executable code**. Examples focus on JavaScript/Node.js and Python, with connections to web environments, templates, and AI systems.

## 1. What is code injection?

**Code injection** occurs when an application places a string or structure influenced by an untrusted source into a **code interpreter/compiler**, causing it to be processed as a program rather than as a value.

A problematic flow:

~~~text
Input JSON / form / database / file / AI
       ↓
Application concatenates strings or takes raw text
       ↓
eval / exec / Function / code interpreter
       ↓
Code is executed within a privilege context
       ↓
Can alter data, application state, or the system
~~~

JavaScript example:

~~~js
// UNSAFE if expression comes from the user.
const expression = request.body.expression;
const result = eval(expression);
~~~

The application might only want to compute `2 + 3`. However, `eval` is not a "calculator": it interprets **JavaScript source code**, which has far more capabilities than addition.

Python example:

~~~python
# UNSAFE with data from a request.
expression = request.json["expression"]
result = eval(expression)
~~~

`eval` in Python evaluates a Python expression; an expression can contain function calls and interact with accessible objects. `exec` can execute an even broader statement suite. **Blocking a few keywords** does not turn these two APIs into safe calculators.

Key indicator: is a value originally defined as *user-supplied data* being passed to an API that **evaluates programming language syntax**?

## 2. Impact of crossing the data → code boundary

Consequences depend on the language, accessible objects, and process privileges; not every case automatically yields root privileges.

| Execution location | Privileges/assets that may be affected | Example impacts to evaluate |
| --- | --- | --- |
| Browser JavaScript | Origin, DOM, session state, APIs the page is permitted to call | Read/modify page data, perform actions within the session; related to DOM XSS |
| Node.js backend | Environment variables, filesystem, network, modules, and OS privileges of the process | Access application data, call internal APIs, modify server state |
| Python backend/worker | Functions, modules, libraries, data, and process privileges | Access resources granted to the worker, modify data, or run unintended tasks |
| Internal code-running tools | Tokens/service accounts, mounted files, network connections, IPC | Exceed feature scope and abuse integration privileges |
| Build/test systems | Source workspace, CI secrets, artifacts, publish permissions | Alter build results or leverage pipeline privileges |

**Impact principle:** Code executes with **the capabilities provided to it by the environment**, unless a trusted and verified isolation boundary exists. A request meant to "only compute a formula" does not automatically make the environment low-privilege.

## 3. APIs with similar names but different semantics

It is especially easy to confuse language-level `eval`/`exec` with process-execution APIs.

| API | Language/context | What does it do? | Boundary to protect |
| --- | --- | --- | --- |
| `eval(source)` | JavaScript | Evaluates a string as JavaScript source | Client data must not become JS code |
| `new Function(source)` | JavaScript | Creates a function from dynamically generated source code | Do not construct function bodies from raw input |
| `setTimeout("code", delay)` | Browser and some environments | Can treat a string as code | Pass a function callback, not a code string |
| `eval(expression)` | Python | Evaluates a Python expression | Do not accept raw expressions from the client |
| `exec(source)` | Python | Executes Python statements | Do not execute programs from untrusted strings |
| `compile(source, ...)` | Python | Compiles source into a code object | Do not turn untrusted source into code and then eval/exec it |
| `child_process.exec(command)` | Node.js | Executes a **shell command** via a process | OS command injection; not JavaScript `eval` |
| `os.exec*` | Python | Replaces the current process with another executable | OS process/argument control, not Python `exec` |
| `subprocess.run(...)` | Python | Launches a process | Executable/argument/shell injection depending on how it is invoked |

A review must specify the **exact sink**. Saying "there is an exec function so it is code injection" is an imprecise conclusion if you do not identify which API and parser it belongs to.

## 4. Source, sink, and privilege: analysis model

~~~mermaid
flowchart TD
  U["Untrusted data\nform, query, DB, queue, file, AI"] --> V["Parse/validate"]
  V --> D{"How is the data used?"}
  D -->|"Structured data"| S["Schema, dispatch, restricted AST"]
  D -->|"Source code string"| E["eval / exec / Function"]
  S --> B["Authorized business logic"]
  E --> R["Runtime executes with environment privileges"]
  P["Principal, OS privileges, tokens"] --> R
  A["Authentication / authorization"] --> B
  R --> X["Unintended operations may occur"]
~~~

When reviewing a flow, answer:

1. **Source:** does the data come from a request, user-writable file, admin, database, queue, webhook, or AI model?
2. **Transform:** how is the value concatenated, interpolated, decoded, normalized, deserialized, stored, or retrieved from configuration?
3. **Sink:** which exact API interprets the content as **code**?
4. **Authority:** if executed, which variables, scopes, functions, modules, filesystems, networks, tokens, databases, or tools can the code access?
5. **Trust policy:** who is allowed to submit **data**, who is allowed to deploy **reviewed code**, and are those two roles being conflated?
6. **Control:** can the sink be eliminated or replaced with a small, restricted business language?

A value stored in a database or a string read by the server from a configuration file **does not automatically** become trusted code; the origin that produced the value determines the boundary.

## 5. JavaScript eval: expressions or entire programs?

In JavaScript, `eval` takes a string and evaluates it as JavaScript source. Example:

~~~js
eval("2 + 3");           // 5
eval("'hello'.length");  // 5
~~~

However, JavaScript's capabilities do not stop at arithmetic:

~~~js
// UNSAFE: a user-supplied value is treated as JS source.
function calculate(rawExpression) {
  return eval(rawExpression);
}
~~~

If the caller is only supposed to enter a "calculation formula," this feature grants the ability to use the **JavaScript language**, including function call expressions and operations on any values accessible to the runtime.

### Direct eval and indirect eval

In JavaScript, **direct eval** (calling `eval(...)` directly according to syntactic rules) can access the current lexical scope per language rules; **indirect eval** typically evaluates in the global scope. The two differ in scope, but **neither turns client data into safe code**.

~~~js
function unsafe(rawExpression) {
  const internalValue = 42;

  // Do not let untrusted input pass through direct eval.
  return eval(rawExpression);
}
~~~

Do not choose indirect eval as a "patch," because even when the scope changes, the code may still be able to interact with the global environment it is permitted to access.

## 6. new Function is not a safe replacement for eval

JavaScript allows generating functions from source code:

~~~js
// UNSAFE if formula comes from the client.
function compileFormula(formula) {
  return new Function("x", "return " + formula);
}
~~~

`new Function` typically creates a function in the global scope rather than capturing the local lexical scope like direct eval. Nevertheless, this is still **compiling and executing untrusted source code**.

Several variants also need to be spotted during code review:

~~~js
// Dynamic code of the same nature:
const fn = Function("a", "b", dynamicBody);

// Illustrates string-based callback capability in environments that support it.
setTimeout("doSomething()", 100);
~~~

Distinguish between runtimes: in the browser, string-based timers are often interpreted as code; modern Node.js timer APIs require a function callback, so do not assume every environment behaves like the browser.

**Defense:** use pre-written and reviewed callbacks/functions, letting users select **operation names** and **parameters**, rather than function bodies/source code.

## 7. JSON.parse is not like eval

A historical anti-pattern:

~~~js
// UNSAFE: parsing JSON data using a JS evaluator.
const parsed = eval("(" + rawJson + ")");
~~~

If the goal is to read JSON, use a data parser:

~~~js
function parseRequestJson(rawJson) {
  if (typeof rawJson !== "string" || rawJson.length > 10000) {
    throw new Error("Invalid JSON size");
  }
  return JSON.parse(rawJson);
}
~~~

Differences:

- `JSON.parse` parses **JSON grammar**, not JavaScript source execution.
- The returned value is still **untrusted**: you must validate schema, field names, types, length, range, and permissions.
- JSON data can contain JavaScript-like strings, but they remain **string values** unless a subsequent layer feeds those strings into a code sink.
- `JSON.parse` does not prevent resource exhaustion if data is very large or deeply nested; enforce system-appropriate byte/depth limits.

Do not equate "not executing source code" with "all data is authorized."

## 8. Example: replacing eval with an operation allowlist

Suppose an API only needs to support adding, subtracting, multiplying, and dividing two numbers. An appropriate contract is:

~~~json
{
  "operation": "add",
  "left": 12,
  "right": 30
}
~~~

Do not accept:

~~~json
{
  "formula": "12 + 30"
}
~~~

and then pass `formula` into `eval`.

### JavaScript implementation

~~~js
const OPERATIONS = Object.freeze({
  add: (a, b) => a + b,
  subtract: (a, b) => a - b,
  multiply: (a, b) => a * b,
  divide: (a, b) => {
    if (b === 0) throw new Error("Division by zero");
    return a / b;
  }
});

function evaluateOperation(request) {
  if (request === null ||
      typeof request !== "object" ||
      Array.isArray(request)) {
    throw new Error("Invalid request");
  }

  const allowedKeys = ["operation", "left", "right"];
  const keys = Object.keys(request);

  if (keys.length !== 3 ||
      !allowedKeys.every(k => Object.hasOwn(request, k))) {
    throw new Error("Unexpected fields");
  }

  const operation = request.operation;
  if (typeof operation !== "string" ||
      !Object.hasOwn(OPERATIONS, operation)) {
    throw new Error("Operation not supported");
  }

  const { left, right } = request;
  if (!Number.isFinite(left) || !Number.isFinite(right) ||
      Math.abs(left) > 1_000_000 ||
      Math.abs(right) > 1_000_000) {
    throw new Error("Operands out of range");
  }

  const result = OPERATIONS[operation](left, right);
  if (!Number.isFinite(result)) {
    throw new Error("Result not finite");
  }
  return result;
}
~~~

Characteristics:

1. The client selects a **business enum** (`add/subtract/multiply/divide`).
2. Executable functions are written in server code, not taken as bodies from the request.
3. Both operands are validated **numeric values**.
4. There is no `eval`, `Function`, or template string generating source code.
5. Fields outside the contract and unknown operations are rejected.

**Business note:** JavaScript `Number` is floating-point; for currency and domains requiring exact precision, use integer types in the smallest unit or an appropriate decimal library. This example only illustrates the **security boundary**, not a financial engine.

## 9. Python eval and exec: different scopes

Python has two distinct built-ins:

- `eval(expression, globals?, locals?)`: evaluates a **Python expression** and returns its value.
- `exec(source, globals?, locals?)`: executes a **suite of Python statements**; not designed to return an expression result like `eval`.

Illustrative example:

~~~python
# Expressions hardcoded in trusted code:
result = eval("2 + 3")  # 5

# Statements hardcoded in trusted code:
scope = {}
exec("value = 2 + 3", scope)
assert scope["value"] == 5
~~~

The example above explains semantics, **not a recommendation to use eval/exec** for arithmetic. Risk arises when the source is decided by a user, an uncontrolled file, or an AI model.

~~~python
# UNSAFE if body is supplied by the client.
def calculate(request):
    return eval(request["expression"])

def run_business_rule(request):
    exec(request["rule_source"])
~~~

Even though `eval` only accepts an expression, a Python expression can still perform **function calls**, attribute access, indexing, and operations with side effects depending on the environment. Do not treat it as "arithmetic only."

## 10. Python compile is still a step on the code execution path

`compile(source, filename, mode)` creates a code object for use with `eval` or `exec`, depending on the mode.

~~~python
# UNSAFE when raw_source is untrusted.
compiled = compile(raw_source, "<user-expression>", "eval")
result = eval(compiled)
~~~

Pre-compiling code does not make it "clean" or authorized. Testing should trace **the entire path**, not just search for a single `eval(raw)` call.

Common intermediate sources:

- Expressions stored in a configuration table.
- Text generated by a template engine.
- Code blocks suggested by AI.
- Rules imported from CSV or JSON files.
- Bytecode/code objects created by a plugin system.

If the source ultimately enters the Python runtime, determine who is permitted to supply the source and **whether the sandbox is genuinely a safe boundary**.

## 11. Why empty globals/locals are insufficient to sandbox Python eval

A commonly seen approach:

~~~python
# DO NOT treat this as a safe sandbox for arbitrary input.
result = eval(untrusted_expression, {}, {})
~~~

The provided mappings control names in the namespace, but do not create a **complete security boundary**. Python has objects, attributes, introspection, and other access capabilities; moreover, if `globals` does not provide `__builtins__`, the runtime may inject built-ins according to `eval/exec` rules.

Even providing:

~~~python
restricted_globals = {"__builtins__": {}}
# STILL CANNOT be claimed as a reliable sandbox.
eval(untrusted_expression, restricted_globals, {})
~~~

does not prove the code cannot cause unintended effects, access passed-in objects, or consume resources. A purely mathematical expression can still be crafted to spike time/memory usage if unbounded.

**Guidance:** Do not turn `eval` into a DSL by narrowing globals and hoping all dangerous language features are blocked. Use a **restricted parser and interpreter** or a dedicated library suited to the business requirement.

## 12. What role does Python ast.literal_eval play?

Python provides `ast.literal_eval` to process certain literal forms in Python syntax (string, number, list, dict, tuple, set, boolean, `None`, etc.), without processing arbitrary function calls like `eval`.

~~~python
import ast

value = ast.literal_eval("{'active': True, 'limit': 10}")
assert value["limit"] == 10
~~~

This can be a **narrower choice than `eval`** when data is genuinely in Python literal form. However:

- It is **not for reading standard JSON**; for JSON, use `json.loads`.
- It is not "safe for all untrusted input": Python documentation warns that certain inputs can cause **memory exhaustion, C stack exhaustion, or excessive CPU usage**.
- You must limit input size and depth/complexity, and handle exceptions.
- The result still requires schema validation and authorization.

Do not replace `eval` with `literal_eval` and then skip resource testing.

## 13. Python: replace free-form expressions with typed dispatch

An API that needs to perform operations should not accept Python source.

~~~python
import math
import operator

OPERATIONS = {
    "add": operator.add,
    "subtract": operator.sub,
    "multiply": operator.mul
}

def evaluate_operation(request: dict) -> float:
    if not isinstance(request, dict):
        raise ValueError("Request must be an object")

    if set(request) != {"operation", "left", "right"}:
        raise ValueError("Invalid shape")

    action = request["operation"]
    # Set membership against fixed string keys.
    if not isinstance(action, str) or action not in OPERATIONS:
        raise ValueError("Unsupported operation")

    left, right = request["left"], request["right"]
    for item in (left, right):
        # bool is a subclass of int in Python; explicitly exclude it.
        if type(item) not in (int, float):
            raise ValueError("Operands must be numeric")
        if not math.isfinite(item) or abs(item) > 1_000_000:
            raise ValueError("Operand out of range")

    result = OPERATIONS[action](left, right)
    if not math.isfinite(result):
        raise ValueError("Non-finite result")
    return result
~~~

Here the function is selected from **trusted code**; the input is only an action key and numbers.

A mapping is only safe when:

- **Mapping entries are pre-written and reviewed functions**.
- The client cannot add entries, change module/function names, or modify code.
- There is no fallback such as `eval(action)` or `getattr(module, action)` with an arbitrary name.
- Permission to invoke a specific action is checked against the principal and resource.
- If the action has side effects, transactions, idempotency, auditing, and quotas are controlled.

## 14. If users truly need formulas: use a restricted DSL/AST

A reporting product might need expressions such as "quantity * unitPrice + fee". Instead of raw JavaScript/Python, define a small **domain-specific language (DSL)**, or accept an **abstract syntax tree (AST)** with narrow node types.

JSON AST example:

~~~json
{
  "type": "binary",
  "operator": "add",
  "left": {
    "type": "binary",
    "operator": "multiply",
    "left": { "type": "field", "name": "quantity" },
    "right": { "type": "field", "name": "unitPrice" }
  },
  "right": { "type": "number", "value": 5000 }
}
~~~

Policy supports only:

| AST component | Allowed | Disallowed |
| --- | --- | --- |
| `number` | Finite numeric values within range | Source code, arbitrary objects, NaN/Infinity |
| `field` | `quantity` and `unitPrice` fields from an authorized record | Property traversal, global variables, secret fields |
| `binary` | Whitelisted `add`, `subtract`, `multiply` | Function calls, imports, attribute access, assignment |
| Depth | Maximum 8 levels | Unbounded or extremely deep recursive AST |
| Node count | Maximum 32 nodes | Excessively large computation combinations |
| Result | Finite number, in business format | Out-of-range results or unauthorized data disclosure |

**An AST is data, not executable code.** The server must **validate the entire tree**, then interpret it using an interpreter that only understands approved nodes.

### Illustrative JavaScript interpreter

~~~js
const FIELD_ALLOWLIST = new Set(["quantity", "unitPrice"]);

function evaluateAst(node, row, state = { visited: 0 }, depth = 0) {
  state.visited++;
  if (state.visited > 32 || depth > 8) {
    throw new Error("Expression too complex");
  }

  if (!node || typeof node !== "object" ||
      Array.isArray(node)) {
    throw new Error("Invalid AST node");
  }

  if (node.type === "number") {
    if (Object.keys(node).sort().join(",") !== "type,value" ||
        typeof node.value !== "number" ||
        !Number.isFinite(node.value) ||
        Math.abs(node.value) > 1_000_000) {
      throw new Error("Invalid numeric literal");
    }
    return node.value;
  }

  if (node.type === "field") {
    if (Object.keys(node).sort().join(",") !== "name,type" ||
        typeof node.name !== "string" ||
        !FIELD_ALLOWLIST.has(node.name)) {
      throw new Error("Field not allowed");
    }
    const value = row[node.name];
    if (typeof value !== "number" || !Number.isFinite(value)) {
      throw new Error("Invalid field value");
    }
    return value;
  }

  if (node.type === "binary") {
    if (Object.keys(node).sort().join(",") !==
        "left,operator,right,type") {
      throw new Error("Invalid binary node");
    }

    const a = evaluateAst(node.left, row, state, depth + 1);
    const b = evaluateAst(node.right, row, state, depth + 1);
    let result;

    switch (node.operator) {
      case "add": result = a + b; break;
      case "subtract": result = a - b; break;
      case "multiply": result = a * b; break;
      default: throw new Error("Operator not allowed");
    }

    if (!Number.isFinite(result) || Math.abs(result) > 1e12) {
      throw new Error("Result out of range");
    }
    return result;
  }

  throw new Error("AST node type not allowed");
}
~~~

**Limitations of the example:** This is a minimal arithmetic interpreter, not a battle-tested production formula engine. If values involve currency, use decimal or integer types with appropriate overflow bounds. `row` must be an authorization-verified data record, not an object with dangerous getters or a tampered prototype in a context with untrusted objects.

A production implementation should validate the entire AST into a **pure-data internal structure** before evaluating and include tests for depth limits, node counts, and value types.

## 15. How to extend a DSL without recreating JavaScript/Python

A DSL initially only has add/subtract/multiply. When adding business requirements, each new feature must be evaluated:

- Can division be added? Requires divide-by-zero rules, precision, and extreme values.
- Can nested fields be read? Requires an allowlist of **specific paths**, not raw `a.b.c`.
- Can functions be called? Only pre-defined **pure, side-effect-free** functions with cost limits.
- Can other records be referenced? Requires object-level **authorization**, not just schema checks.
- Can loops/recursion be created? Usually unnecessary for business formulas; if present, they sharply increase resource exhaustion risk.
- Can data be written? When a DSL shifts from read to write, the threat model and privileges change completely.

A critical defense is **not accidentally growing a general-purpose language** with property access, reflection, arbitrary function calls, imports, filesystem, or network access.

If using an expression parser library, check what features it provides and whether its specific configuration blocks host object/module access. An API named `safeEval` does not prove safety on its own.

## 16. Regexes and blacklists do not make eval safe

An incorrect patch:

~~~js
// NOT RECOMMENDED: using this regex and then calling eval:
if (/^[0-9+\-*/() .]+$/.test(input)) {
  return eval(input);
}
~~~

Problems:

1. A regex restricts characters, but **does not parse** grammar or enforce complexity bounds.
2. Long, deeply nested expressions can still be crafted to impact resources.
3. To accommodate new requirements, teams tend to loosen the regex and miss a dangerous construct.
4. The language's actual parser may have semantics that do not match the regex author's intuition.
5. There is no type control, operation limit, precision control, or data access authorization.

Instead of filtering "dangerous characters," **eliminate eval** and use an AST/DSL with a small grammar, a proper parser, structural limits, and an interpreter that only performs permitted behavior.

### Does escaping input help?

Escaping is used to **represent data in a specific context** (SQL literals, HTML text, LDAP filter assertion values, etc.). For the source code of a general-purpose language, there is no "escape everything" rule that both preserves the meaning of arbitrary inputs and guarantees the code has no side effects.

If you need a **string literal** inside generated code, syntactically encoding the string may be necessary, but **a better design is not generating executable code from requests**. For sub-languages that have dedicated parameter/binding APIs, use those APIs.

## 17. Template injection and how data gets elevated to code

Some template engines support expressions, function calls, filters, or interaction with application objects. If the client is only supposed to supply **content** but is allowed to choose the **template source**, **server-side template injection (SSTI)** or template logic abuse can occur.

A dangerous pattern:

~~~text
Client supplies templateText
    → Backend compiles templateText as source
    → Renders with a privileged context
    → Template expressions can access unintended features
~~~

Defensive direction:

- Templates are written, reviewed, and deployed as **application code** or selected from a set of approved templates.
- Clients only supply **data values** to render, not raw template source.
- Use context-aware autoescaping/output encoding for HTML/attribute/URL/JS when rendering to the browser.
- Restrict the objects/functions available in the template context.
- Do not claim HTML autoescaping prevents **SSTI on the server**: those are two different boundaries.

The connection to code injection lies in the fact that **template or expression source** can act as an execution language.

## 18. DOM XSS and client-side JavaScript contexts

In the browser, evaluating untrusted strings with `eval` can contribute to **DOM-based XSS**. However, not all XSS passes through `eval`: other HTML/DOM sinks can also produce script execution.

Example to avoid:

~~~js
// UNSAFE: responseText from external data is passed to eval.
const settings = eval("(" + responseText + ")");
~~~

Replace with:

~~~js
// Data parsing; schema validation is still needed.
const settings = JSON.parse(responseText);
~~~

When updating the UI:

- Use text APIs such as `textContent` for plain text content.
- Avoid passing user content into an HTML parser (e.g., `innerHTML`) when unnecessary.
- When HTML is required, use a trusted sanitizer and context-aware output encoding.
- Avoid string-based code callbacks and dynamic function bodies.
- Use **Content Security Policy (CSP)** to reduce the surface for unintended code execution in the browser; do not treat CSP as a substitute for safe code/data design.

In CSP, a policy disallowing `unsafe-eval` can block many eval-like executions in CSP-protected browsers, but **should not be viewed as a fix for a server-side code path using eval** or as the sole measure against all forms of XSS.

## 19. eval in workflows, rules engines, and config

Automation systems often provide "custom expressions," "business rules," "formulas," "templates," or "script hooks." These are sensitive features because the demand for flexibility easily leads to `eval` or `exec`.

Example logic prone to bugs:

~~~text
An admin enters rule text
     ↓
Rule is saved as configuration
     ↓
Worker reads rule at job runtime
     ↓
Worker uses eval/exec to execute it
     ↓
Rule executes with the worker's service account privileges
~~~

An authenticated admin does not mean rule text is safe to run with **all privileges of the worker**. Distinguish:

| Scenario | Approach |
| --- | --- |
| Selecting an existing action | Dispatch via allowlist and check permissions |
| Configuring parameters | JSON/schema + validation |
| Simple logical conditions | Restricted DSL/AST, read-only where possible |
| Display templates | Controlled templates, data encoded on output |
| Developer-supplied plugins | Build/review/sign/deploy via trusted pipeline |
| Running user-supplied code as a core feature | Dedicated sandbox/isolation architecture, without standard server privileges |

Previously stored rules must still be **validated at execution time**, especially if policies, permissions, or schemas have changed.

## 20. AI output and prompt injection can lead to code injection

An AI assistant may be asked to write a formula, JSON filter, script, or template. Even if the output looks valid, it is still **unreviewed generated data**.

An incorrect flow:

~~~text
User / external document / web page content
       ↓
AI model generates a code string
       ↓
Backend passes code into eval/exec
       ↓
Code runs with application privileges
~~~

In an AI-enabled task, prompt injection can cause the model to propose code that differs from the intended task. However, **the decisive control on the backend** is preventing arbitrary model output from becoming executable source code.

Design direction:

1. Require the model to produce a **structured schema**, such as `{"operation":"add","left":2,"right":3}`.
2. The backend validates types, enums, bounds, and permissions.
3. Execute a reviewed handler from a registry.
4. Do not let AI choose modules, executables, globals, code bodies, or raw tool lists.
5. For impactful actions, enforce user policy for the specific action; AI-generated data does not carry authorization on its own.

**Distinction:** Prompt injection is untrusted content attempting to alter model behavior; code injection is untrusted code being executed. The two issues can **chain together**, but they are not synonymous.

## 21. Why JavaScript vm and manual sandboxes do not solve this on their own

Node.js has the `vm` module allowing code execution in a created context. However, **Node.js does not consider the vm module a security mechanism for running untrusted code**. Do not treat placing source into a new context as sufficient protection against an active attacker.

Anti-pattern example regarding security assumptions:

~~~js
// MUST NOT be treated as a complete security sandbox.
const vm = require("node:vm");
vm.runInNewContext(untrustedCode, {});
~~~

A runtime in the same process can share resources, host primitives, or expose sandbox escape paths depending on design/version. Even when access to sensitive modules is blocked, code can still **consume CPU/memory**, hang the process, or affect the environment.

Similarly, Python `eval(..., {"__builtins__": {}}, {})` is not a security isolation tool; deleting some built-ins and blocking the string `"import"` does not address the rest of the language or resource consumption.

### If the product must run untrusted code

This is a **separate architectural problem**, not a regex patch. At minimum, evaluate:

- Running outside the application process that holds secrets/credentials.
- A sandbox/container/VM environment appropriate to the threat model, avoiding treating a language runtime namespace as the sole boundary.
- Least-privilege OS account, isolated filesystem/mounts; no access to primary service tokens.
- Deny-by-default network egress if not required.
- Limits on CPU, RAM, time, process count, file descriptors, input/output bytes, and request count.
- Never mounting Docker sockets, host filesystems, or administrative privileges into the sandbox.
- Defining which artifacts can be read/written, cleaning up on timeout, and detecting lingering child processes.
- Patching the runtime, engine, and kernel/container, and testing for escapes under a realistic threat model.
- Protecting users from code with side effects; requiring explicit approval/contracts for code-execution features.

**Practical conclusion:** If a feature is only for computing formulas or selecting rules, **do not build a sandbox just to keep using eval**; use a DSL/AST or narrow dispatch.

## 22. Plugin management, dynamic imports, and reflection

Sometimes code does not contain `eval` but still lets the client choose the **module/function to execute**:

~~~js
// Dangerous design if moduleName is fully determined by the client.
const moduleName = request.body.moduleName;
// Can cause arbitrary module execution or side effects on import.
// Avoid passing input into an uncontrolled module-selection mechanism.
~~~

Or in Python:

~~~python
# Do not let an arbitrary action map via getattr to any method.
method = getattr(service, request["action"])
result = method(request["payload"])
~~~

These designs are not necessarily **code injection in the sense of a parser evaluating source text**, but they can create **unsafe dynamic dispatch**, opening up calls to unauthorized behavior.

The solution is the same in terms of capability control:

~~~python
HANDLERS = {
    "preview_report": preview_report,
    "export_csv": export_csv
}

action = request["action"]
if action not in HANDLERS:
    raise ValueError("Unsupported action")

authorize(current_user, action, request["resourceId"])
result = HANDLERS[action](request)
~~~

- The mapping resides in trusted code.
- The selected functionality is a narrow **business capability**.
- Permissions are checked against **principal + resource + action**.
- There is no automatic fallback to look up methods/modules from input.

This is a measure to reduce risk around code execution, even though not every dispatch flaw falls into the same injection category.

## 23. Assessing the difference between code injection and deserialization

Some vulnerabilities can lead to code execution **without going directly through eval/exec**. For example, decoding an object format capable of triggering privileged library/runtime logic. This can be **unsafe deserialization**.

Do not conflate:

- **Code injection:** data is treated as code by an interpreter.
- **Unsafe deserialization:** a library reconstructs objects from untrusted data via mechanisms that can have side effects or code execution.
- **OS command injection:** input is used as shell/command control syntax.
- **Template injection:** input is interpreted within a template language.
- **XSS:** script is executed in a browser/origin context, with various paths to sinks.

These flaws may share consequences, but you must analyze the **specific sink and parser** to choose the right defense. For ordinary data, prefer data formats like JSON/schema, and do not accept object serialization capable of arbitrary code invocation from external sources.

## 24. Code review: how to find eval/exec and dynamic code chains

Focus checks on the following points in the codebase or assigned processing paths:

| Indicator | What to verify |
| --- | --- |
| `eval(userInput)` | Could input come from a client, DB, file, or AI? |
| `new Function(body)` | Who is permitted to define the body/function source? |
| `Function(...dynamicArgs)` | Do parameter names or bodies have an untrusted source? |
| `setTimeout(codeString, ...)` in browser | Is there a string callback instead of a function? |
| Python `eval/exec/compile` | Does source come from a request, config, or stored data? |
| `eval(..., {}, {})` | Is an empty namespace mistakenly treated as a sandbox? |
| `ast.literal_eval` | Are input size/depth and output schema validation bounded? |
| `vm.runInNewContext` | Is `vm` trusted as isolation for attacker code? |
| `template.compile(userTemplate)` | Can the template source be chosen by the client? |
| `getattr(obj, userAction)` | Can the client invoke methods outside an allowlist? |
| Request-driven dynamic module load | Are identity, permissions, and module provenance resolved? |
| LLM code fed directly to a runner | Can the model generate source with service privileges? |
| Rule text from database | Is there second-order injection on later use? |
| Code output embedded into HTML | Is there XSS / context-aware encoding? |

**Key observation:** Simply grepping for the keyword `eval` is insufficient; there may be aliases/wrappers, generated functions, template engines, or plugin loaders that execute code indirectly. Trace the source and all subsequent ways it is used.

## 25. Code injection prevention test matrix

| Category | Input/condition | Expected |
| --- | --- | --- |
| Source text | Request contains JS/Python source-like strings | No execution path for source text |
| JSON data | Strings contain special characters or code-like text | Parsed as data and schema-validated |
| Enum operation | `add`, `multiply` | Selects fixed, properly typed handler |
| Unknown operation | `runCode`, `__proto__`, unusual function name | Rejected, no fallback |
| Type mismatch | Object instead of string/number, deep array | Rejected before processing |
| Numeric limits | NaN, infinity, overflow, division by zero | Blocked per contract |
| AST unknown node | `call`, `import`, `assignment` | Rejected |
| Oversized AST | Exceeds depth/node budget | Blocked before/during interpretation |
| Field traversal | `user.secrets`, non-allowlisted field | Not accessible |
| Dynamic import | Client proposes non-registry module | Not loaded |
| Template source | Client submits template containing expressions | Not compiled in a privileged context |
| Browser | Source/script-like text returned to UI | Displayed as text, does not execute script |
| Stored expression | Rule from database/queue | Revalidated; no eval/exec |
| AI-generated code | Model returns code instead of JSON schema | Not executed |
| Authorization | User A requests B's action/file | Rejected |
| Sandbox | Timeout/memory/egress test in separate runner | Does not affect primary service |
| Logging | Compiler/parser or schema errors | Does not leak secrets or sensitive source |
| Regression | Refactor adds an expression feature | Does not reopen a dynamic eval sink |

In production environments, it is best to write tests across the **real API path**, **builder/interpreter**, and **execution target**. Do not treat an exception from eval or a payload that caused no change as sufficient proof of safety.

## 26. Unit tests for a non-eval solution

Example with Node.js `node:test` for the dispatcher in section 8:

~~~js
const test = require("node:test");
const assert = require("node:assert/strict");

test("computes allowlisted operations accurately", () => {
  assert.equal(
    evaluateOperation({ operation: "add", left: 2, right: 3 }),
    5
  );
  assert.equal(
    evaluateOperation({ operation: "multiply", left: 4, right: 5 }),
    20
  );
});

test("disallows calling unauthorized operation names", () => {
  for (const op of [
    "runCode", "constructor", "__proto__", "eval"
  ]) {
    assert.throws(() => evaluateOperation({
      operation: op,
      left: 2,
      right: 3
    }));
  }
});

test("rejects source code in extra fields", () => {
  assert.throws(() => evaluateOperation({
    operation: "add",
    left: 1,
    right: 2,
    source: "some code"
  }));
});

test("enforces type and resource limits", () => {
  assert.throws(() => evaluateOperation({
    operation: "add", left: "1", right: 2
  }));
  assert.throws(() => evaluateOperation({
    operation: "divide", left: 5, right: 0
  }));
  assert.throws(() => evaluateOperation({
    operation: "multiply", left: 999999999, right: 2
  }));
});
~~~

The tests verify that requests cannot choose what code runs and that type/bound rules are enforced. If the application has user/resource authorization, test permissions independently of these tests.

### Testing AST restriction properties

~~~js
const harmless = {
  type: "binary",
  operator: "add",
  left: { type: "field", name: "quantity" },
  right: { type: "number", value: 2 }
};

assert.equal(
  evaluateAst(harmless, { quantity: 3, unitPrice: 10 }),
  5
);

assert.throws(() => evaluateAst(
  { type: "call", name: "unknownFunction", args: [] },
  { quantity: 3 }
));

assert.throws(() => evaluateAst(
  { type: "field", name: "internalSecret" },
  { internalSecret: 999 }
));
~~~

Sample data is written to demonstrate semantics, not executed on a user's environment during Markdown authoring.

## 27. Testing traps: "no errors" does not equal safe

Unfounded conclusions:

1. "The test input couldn't run a command" → does not prove all paths from source to sink are cut.
2. "Only numbers and operators are allowed" → does not prove the parser, complexity limits, and data types are correct.
3. "Empty globals were set" → does not prove a sandbox exists.
4. "Runs in vm" → does not prove security isolation.
5. "Uses JSON" → does not prove authorization or field allowlisting.
6. "Only admins enter expressions" → does not determine worker privileges at execution time.
7. "CSP is enabled" → does not protect all server/worker contexts or all XSS types.
8. "There is a timeout" → does not guarantee memory, network, process count, output, or sandbox escape limits.
9. "The AI model produces high-quality code" → does not mean the code is authorized to use application privileges.
10. "The function `safeEval` has 'safe' in its name" → requires reviewing the engine's source, dependencies, and threat model.

You must verify **behavior**: is data kept as data; which actions can execute; which privileges and resources are affected; what output is returned.

## 28. Self-practice scenarios

**Scenario A — Calculator using eval.** An API is meant to perform addition/subtraction but passes the entire formula string to `eval`. What is the main risk?

*Analysis:* The API accepts a JavaScript/Python language broader than business arithmetic; input can become code. Use operation dispatch or a small DSL/AST instead of running source code.

**Scenario B — Replaced eval with new Function.** A developer argues that dynamically created functions cannot access local scope and are therefore safe. Is this true?

*Analysis:* No. `Function` still creates code from a string and can access global capabilities of the environment. Reducing lexical scope is not equivalent to a sandbox.

**Scenario C — Empty Python globals.** An application uses `eval(input, {}, {})` to process user expressions.

*Analysis:* Not a security boundary; built-ins, interactable objects, and computational cost must be evaluated. Redesign using a DSL/AST.

**Scenario D — Properly parsed JSON.** `JSON.parse` turns a string into an object and the object contains `{"operation":"deleteAll"}`. Is it safe?

*Analysis:* There is no JavaScript code execution in `JSON.parse`, but unauthorized operations must still be rejected at the schema/authorization layer. Do not confuse parsing with authorization.

**Scenario E — Expression stored in database.** A worker reads a `formula` stored via SQL parameterization and passes it to Python eval.

*Analysis:* Risk of **second-order code injection** at the worker. Safety during SQL storage does not protect subsequent use of the data as Python source.

**Scenario F — AI returns code.** An AI tool is tasked with computation and proposes Python source instead of JSON. The backend calls `exec` to get the result.

*Analysis:* AI output is untrusted. Use a business schema and fixed handlers; if code execution is genuinely required, it must be in a separate isolated environment per policy.

**Scenario G — AST has a call node.** Initially the DSL only had addition/multiplication, then `{"type":"call","name":clientInput}` was added without an allowlist.

*Analysis:* Function selection capability has been opened. You must allowlist pure functions, check arguments, cost, permissions, and side effects; if unnecessary, reject call nodes.

**Scenario H — Using vm in Node.js.** The backend runs user-supplied code with `vm.runInNewContext` in the same process that holds secrets.

*Analysis:* `vm` must not be treated as a trusted security boundary for untrusted code. Move to an isolated, low-privilege sandbox/worker, or better yet remove code execution if only a DSL is needed.

**Scenario I — User-entered template.** The server compiles a template string with a context containing privileged objects/services, then renders the result.

*Analysis:* Possible SSTI/template code execution. Keep template source server-managed; clients only supply data, with dedicated output encoding when outputting to HTML.

**Scenario J — Returning code text to browser.** An API returns a JavaScript-like string and the UI inserts it via `textContent`. Does it automatically become code injection?

*Analysis:* If rendered solely as text with no other code sink, the string remains data. Ensure it is not switched to HTML/eval/string callbacks in a later step.

## 29. Code review checklist

- [ ] Identified all paths from requests, files, DB, queues, admins, and AI to **eval/exec/Function/compile/template engines**.
- [ ] No untrusted raw source code is passed to a code interpreter inside the application process.
- [ ] `eval` is not used to parse JSON; a data parser and schema validation are used.
- [ ] `new Function` or string callbacks are not used to run user expressions.
- [ ] In Python, `eval/exec`, empty globals, or removing `__builtins__` are not treated as a sandbox.
- [ ] If `ast.literal_eval` is used, byte/depth/complexity limits and an output schema are enforced.
- [ ] The API only allows selecting an allowlisted **action enum**, with server-written handlers.
- [ ] If formulas are needed, an AST/DSL is used with node/field/operator allowlists, depth, node count, and computation budgets.
- [ ] No arbitrary property/function/module/global access is exposed through the DSL.
- [ ] Authorization by principal, action, and resource is enforced independently of code/data safety.
- [ ] A vm context or regex blacklist is not used as the sole isolation mechanism.
- [ ] If untrusted code must be executed, a separate process/environment sandbox exists with least privilege, resource limits, filesystem/network isolation, and cleanup.
- [ ] Template sources and plugin code are managed through a trusted pipeline; data is not automatically promoted to template/code.
- [ ] Client-side output is handled according to HTML/DOM context; does not create XSS at subsequent sinks.
- [ ] AI-generated code, stored expressions, or data from admins/partners are not assumed to be trusted code by default.
- [ ] Tests reject code-like inputs, unknown functions, sensitive fields, complex ASTs, and non-allowlisted operations.
- [ ] Tests cover cross-tenant permissions, errors, timeouts, resource exhaustion, and data passing through workers where relevant.
- [ ] Logs/exceptions do not leak source code, credentials, or unnecessary environment information.
- [ ] Changes to engine/runtime versions, expression libraries, and DSL structures have regression tests.

## 30. Key takeaways

- **eval and exec risk** arises when untrusted input is interpreted as **programming code**, rather than remaining data.
- JavaScript `eval`, `new Function`, and Python `eval/exec/compile` all require review along **source → sink → execution privilege**; **Node `child_process.exec`** belongs to the distinct OS command execution category.
- **JSON.parse, allowlist dispatch, and small ASTs/DSLs** are better alternatives for tasks that only require data or bounded computation.
- Escaping, regex blacklists, empty namespaces, or a vm context **are not proof of untrusted code isolation**.
- If users truly need to run code, a **separate sandbox environment** with least privilege, quotas/timeouts, and filesystem/network controls aligned to the threat model is required.
- **Validation, authorization, output encoding, and resource limits** address different boundaries and must work together.
- Data from databases, admins, files, queues, or AI **remains untrusted data** when reaching a code-execution sink at a later time.
