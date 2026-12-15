# APIs Without String `eval`: Keeping Data Separate from Executable Code and Directives

> **Chapter:** Safe API  
> **Lesson:** APIs Without String `eval`  
> **Module:** `SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION` — examining injection when untrusted data is interpreted as commands, queries, or executable syntax. Scope covers SQL/NoSQL, OS commands, LDAP, XPath, templates, XSS, prompt injection, and parameterization, output encoding, testing, and context-aware defense techniques.

## Learning Objectives

After studying, you can:

1. Identify APIs that **execute or interpret strings as code**: JavaScript `eval`/`Function`, Python `eval`/`exec`, shells, raw SQL, template sources, and other interpreters.
2. Explain why character filtering or regular expressions cannot turn arbitrary strings into safe executable code.
3. Replace "receive string then execute" designs with **structured APIs**, typed data, predefined callbacks, parameter binding, or a narrow domain language.
4. Distinguish **data parsing** designed for specific formats from evaluating a **programming language**.
5. Organize testing, migration, and code reviews to prevent direct code injection as well as indirect injection through wrappers, background jobs, and stored data.

## 1. Core Problem: Data Being Interpreted as Code

**String eval** refers to calling an API with a character string so an interpreter parses it as **a program, expression, or executable directive**. When the string is influenced by an untrusted source, the application can hand data the power to decide behavior that belongs solely to application code and policy.

JavaScript example:

```javascript
const expression = req.body.expression; // Input from client.
const result = eval(expression);        // Code injection risk.
```

Python example:

```python
expression = request.json["expression"]
result = eval(expression)  # Interprets input as a Python expression.
```

Both examples let the sender decide syntax evaluated by the interpreter inside the application process. Concrete impact depends on language, scope, runtime, and process privileges, yet the **data → code boundary has been broken**.

This mirrors the root nature of many injection classes:

```text
Untrusted source
  HTTP / file / DB / queue / log / web page
                    |
                    v
       Value parsed / concatenated
                    |
                    v
           Syntax-interpreting SINK
   +------------------------------------+
   | eval / exec / Function             |
   | shell / SQL / NoSQL expression     |
   | LDAP / XPath / template / HTML     |
   | LLM treating content as directive  |
   +------------------------------------+
                    |
                    v
           Unintended behavior
```

The essence of **APIs without string `eval`** is ensuring data is **passed strictly as values**, while operation structure and execution authority stay inside trusted code.

## 2. Not Every Function Accepting a String Is `eval`

An API accepting a string is not automatically dangerous. Ask: **which language parses the string, and what actions can the outcome trigger?**

| API / Operation | Role of the String | Risks to Examine |
|---|---|---|
| `JSON.parse(text)` | Parses JSON syntax into data values | Does not execute JavaScript; still needs size limits, schema checks, and safe object handling |
| `Number(text)` | Converts to number per JavaScript rules | Validation/coercion and business-meaning mismatches |
| `eval(text)` | Evaluates text as JavaScript | Code injection if text is untrusted |
| `new Function(text)` | Compiles text into a JavaScript function body | Code injection; not safe simply by avoiding the name `eval` |
| `setTimeout(text, delay)` | Some runtimes/browsers accept strings as code | Can execute string code; pass a callback function |
| `ast.literal_eval(text)` (Python) | Parses a restricted set of Python literals | Does not run arbitrary code like `eval`; still risks resource exhaustion on adversarial inputs |
| `subprocess.run(["cmd", arg], shell=False)` | Passes executable and argv as structured data | Avoids shell; still requires controlling options, executable, paths, and privileges |
| `subprocess.run("cmd " + input, shell=True)` | Shell interprets command string | OS command injection |
| DB prepared statement + parameters | Query has fixed structure; values bound separately | Prevents SQL injection at value positions; dynamic identifiers still need allowlists |
| Template engine rendering input as template source | String parsed in template language | Server-side template injection if source is untrusted |
| DOM `textContent` | String inserted as text | Appropriate for text; never parses HTML markup |
| DOM `innerHTML` | String parsed as HTML markup | XSS or DOM injection if input is not handled per policy |

**Data parsing** and **code execution** are distinct behaviors, yet a data parser can still be abused if the application passes parsed results into another sink or if the format permits expressive constructs. For instance, `JSON.parse` runs no JavaScript, yet passing the parsed object straight into a NoSQL filter can cause **NoSQL operator injection**.

## 3. Why Character Filtering Cannot Fix `eval`

Suppose an application wants to accept user-entered arithmetic expressions. A developer blocks keywords considered dangerous, yet keeps calling `eval`:

```javascript
function calculateUnsafe(input) {
  if (input.includes("function") || input.includes("import")) {
    throw new Error("Forbidden token");
  }
  return eval(input);
}
```

This fails to create a security boundary because:

- JavaScript has numerous expressions, operators, property accesses, and syntactic forms; a short list of strings cannot describe the entire language.
- Equivalent behaviors can be expressed in many ways; string checks do not understand real syntax.
- Runtime and library versions can add syntax or behaviors.
- Legitimate data can also contain banned words, causing business bugs.
- Even after banning some constructs, the interpreter still executes a **language far more powerful than the feature needs**.

The real question is **what language the application intends to allow**. If the feature only adds, subtracts, multiplies, and divides two numbers, the API should accept two numbers and an operator enum—never arbitrary JavaScript.

## 4. JavaScript: Replacing `eval` with Data and Predefined Functions

### 4.1. Structured Operations for Calculation

Instead of sending `"2 + 3"` to `eval`, the client sends:

```json
{
  "left": 2,
  "right": 3,
  "operation": "add"
}
```

The server validates types, ranges, and maps `operation` to fixed behavior:

```javascript
const OPERATIONS = Object.freeze({
  add: (a, b) => a + b,
  subtract: (a, b) => a - b,
  multiply: (a, b) => a * b,
  divide: (a, b) => a / b
});

function calculate(input) {
  const { left, right, operation } = input;

  if (typeof left !== "number" || !Number.isFinite(left) ||
      typeof right !== "number" || !Number.isFinite(right)) {
    throw new Error("Operands must be finite numbers");
  }

  const operationFn = Object.prototype.hasOwnProperty.call(
    OPERATIONS, operation
  ) ? OPERATIONS[operation] : undefined;

  if (!operationFn) {
    throw new Error("Unsupported operation");
  }
  if (operation === "divide" && right === 0) {
    throw new Error("Division by zero");
  }

  const result = operationFn(left, right);
  if (!Number.isFinite(result)) {
    throw new Error("Result outside supported range");
  }
  return result;
}
```

Safety comes from the caller selecting only **a valid key**, never defining arbitrary code or callables. This example does not cap numeric magnitude per business rules; production systems may also need range bounds and precision controls.

### 4.2. Passing Callbacks Instead of String Timers

```javascript
// Avoid: string is interpreted as code by the browser.
setTimeout("refreshDashboard()", 1000);

// Prefer: pass an application-declared callback.
setTimeout(refreshDashboard, 1000);

// If arguments are needed, pass data through a closure.
setTimeout(() => refreshDashboard(dashboardId), 1000);
```

Likewise, never build function names from strings and execute them via `eval`. Use a dispatch table:

```javascript
const handlers = Object.freeze({
  refresh: refreshDashboard,
  export: exportReport
});

function dispatch(action, context) {
  if (!Object.prototype.hasOwnProperty.call(handlers, action)) {
    throw new Error("Unsupported action");
  }
  // Authorization and validation for the specific action must run here.
  return handlers[action](context);
}
```

Action allowlisting only restricts **the action type**; you must still authenticate caller permissions, arguments, and target resources. Never access `handlers[action]` blindly on objects with a prototype chain without verifying own-property membership.

### 4.3. Why `new Function` Is Not a Solution

```javascript
// Still compiles input into JavaScript:
const execute = new Function("value", req.body.code);
const result = execute(5);
```

`Function` differs from `eval` in scoping, yet still executes code constructed from strings. Switching from `eval` to `Function` fails to fix the root cause: **input controls the program executed**. "Expression evaluator" libraries must also be evaluated by their **actual language and capabilities**, not merely their names.

## 5. JavaScript: Parse JSON Instead of Evaluating Object Literals

A legacy pattern takes a JSON string and calls `eval`:

```javascript
// Avoid: a "JSON" string can actually be evaluated as JavaScript.
const data = eval("(" + requestBody + ")");
```

Use the JSON parser:

```javascript
let data;
try {
  data = JSON.parse(requestBody);
} catch {
  throw new Error("Malformed JSON");
}

if (data === null || typeof data !== "object" ||
    Array.isArray(data) ||
    typeof data.displayName !== "string" ||
    data.displayName.length < 1 ||
    data.displayName.length > 80 ||
    !["vi", "en"].includes(data.locale)) {
  throw new Error("Invalid request schema");
}
```

JSON has a data grammar without JavaScript statements. However, **`JSON.parse` does not validate** domain contracts: objects can carry unexpected fields, deep nesting, huge values, or special keys. When using parsed objects in logic that mutates properties, define a schema, build target objects with explicit fields, and never merge raw external data into privileged objects.

For example, rather than copying the whole object into user settings:

```javascript
const profile = {
  displayName: data.displayName,
  locale: data.locale
};
// Validate type/length/enum before using.
```

Never write `Object.assign(systemConfig, data)` when `data` can hold out-of-contract keys. Mass assignment and prototype-related issues stem from **how parsed data is consumed**, not from the JSON parser running code.

## 6. Python: Replacing `eval`/`exec` with Structures and Data Parsers

### 6.1. Using a JSON Parser for JSON Data

```python
# Risk: input executes as a Python expression.
raw = request.get_data(as_text=True)
obj = eval(raw)
```

If the contract specifies JSON, use `json.loads` and verify the schema:

```python
import json

def parse_profile(raw: str) -> dict:
    if not isinstance(raw, str) or len(raw) > 10_000:
        raise ValueError("Invalid payload size")

    data = json.loads(raw)
    if not isinstance(data, dict):
        raise ValueError("JSON object required")

    name = data.get("displayName")
    locale = data.get("locale")

    if not isinstance(name, str) or not (1 <= len(name) <= 80):
        raise ValueError("Invalid displayName")
    if not isinstance(locale, str) or locale not in {"vi", "en"}:
        raise ValueError("Unsupported locale")

    return {"displayName": name, "locale": locale}
```

This API accepts **typed data**, keeping field and behavior authority on the server.

### 6.2. Is `ast.literal_eval` Completely Safe?

`ast.literal_eval` supports only specific Python literals and does not run arbitrary expressions the way `eval` does. In certain internal data conversions, it avoids code execution.

Still, **never treat it as an unconditionally safe parser for arbitrary input**: crafted deep or huge structures can exhaust memory, stack, or CPU, and certain values fall outside valid literals. If the API uses JSON, prefer `json.loads` and enforce size and structural checks post-parse.

### 6.3. Avoid `exec` When Loading Configurations

```python
# Wrong: configuration file contents execute as Python code.
exec(open(config_path, encoding="utf-8").read())
```

Configuration files—including uploaded or DB-stored configs—should use data formats like JSON/TOML with bounded parsers and explicit field schemas. Never grant Python execution authority to config changes when the business goal is only updating values.

If configuration must describe behavior, design a **selectable set of operations** (enums, rule schemas) and an engine executing those operations rather than general-purpose programming execution.

## 7. When a Product Genuinely Needs Expressions: Design a Narrow Domain Language

Legitimate features sometimes require accepting expressions: report filters, calculations, formulas, business rules, or query builders. "No string eval" does not mean forbidding all user-entered syntax; it means **never letting input programs run with the full power of a general-purpose interpreter**.

### Structured Data Model

Example product filter API:

```json
{
  "field": "price",
  "operator": "gte",
  "value": 100
}
```

The server accepts only defined fields, operators, and types:

```javascript
const ALLOWED_FIELDS = Object.freeze({
  price: "unit_price",
  stock: "stock_count"
});

const ALLOWED_OPERATORS = Object.freeze({
  eq: "=",
  gte: ">=",
  lte: "<="
});

function buildFilter(input) {
  const column = Object.prototype.hasOwnProperty.call(
    ALLOWED_FIELDS, input.field
  ) ? ALLOWED_FIELDS[input.field] : undefined;

  const operator = Object.prototype.hasOwnProperty.call(
    ALLOWED_OPERATORS, input.operator
  ) ? ALLOWED_OPERATORS[input.operator] : undefined;

  const value = input.value;

  if (!column || !operator ||
      typeof value !== "number" ||
      !Number.isFinite(value) ||
      value < 0 || value > 1_000_000) {
    throw new Error("Invalid filter");
  }

  return {
    sql: "SELECT id FROM products WHERE " + column +
         " " + operator + " $1",
    values: [value]
  };
}
```

The resulting query has **structure chosen from constants** and **separately bound values**. This is not parsing and running JavaScript; the server **compiles a small-scoped DSL** onto the target API.

### When Accepting Expression Strings Is Mandatory

Suppose users enter `2 + 3 * 4`. Build a parser for a finite grammar consisting solely of numbers, `+`, `-`, `*`, `/`, and parentheses; emit an AST of known numeric and operator nodes; and write an evaluator handling only those nodes.

```text
Input string: "2 + 3 * 4"
         |
         v
Bounded-grammar parser
         |
         v
AST: Add(Number(2), Multiply(Number(3), Number(4)))
         |
         v
Custom evaluator for permitted nodes only
         |
         v
Result: 14
```

To stay safe, the parser/evaluator still must cap **expression length, AST depth, operation count, execution time, and numeric domain**. Never parse a JavaScript/Python AST and allow property access, function calls, or arbitrary imports merely because the AST "passed a few filter checks". A parser supporting strictly the documented operations is easier to review and test.

If an expression interpreter library offers a sandbox, inspect the exact exposed capabilities (function calls, object access, I/O, reflection, recursion) and resource limits. **A sandbox is a boundary to evaluate**, not an automatic guarantee that running a general language is safe.

## 8. SQL: Using Prepared Statements Instead of String-Built Queries

SQL injection occurs when user input is concatenated into a query and interpreted by the DB parser as SQL syntax.

```python
# Unsafe:
sql = "SELECT id FROM users WHERE email = '" + email + "'"
rows = connection.execute(sql)
```

The right approach binds parameters. With Python `sqlite3`:

```python
rows = connection.execute(
    "SELECT id FROM users WHERE email = ?",
    (email,)
).fetchall()
```

`email` is sent as a value, unable to close string literals or append SQL clauses. Parameterization applies to **values**; if users can choose a column name in `ORDER BY`, map client keys to **server-defined constant identifiers**:

```python
SORT_COLUMNS = {
    "name": "display_name",
    "newest": "created_at"
}

column = SORT_COLUMNS.get(sort_key)
if column is None:
    raise ValueError("Unsupported sort field")

sql = "SELECT id, display_name FROM users ORDER BY " + column
```

The column name above comes from a code allowlist, never directly from the request. If the query also includes `WHERE`, those values must still be bound.

### Stored Procedures and ORMs

A stored procedure call with bound parameters can be safe at the boundary, yet code inside the procedure can still build unsafe dynamic SQL via `EXEC`/`EXECUTE IMMEDIATE`. ORMs can also expose raw SQL APIs or expression literals; inspect where the query is **actually interpreted**. Use structured query builders and parameters for data; never treat an ORM as an absolute shield.

## 9. NoSQL: Never Turn JSON Strings into Arbitrary Query Structures

NoSQL engines have filter languages, operators, aggregation pipelines, and sometimes JavaScript expressions or custom scripts. Accepting a filter string, parsing JSON, and passing it raw to the database still enables **operator injection** without ever calling `eval`.

```javascript
// Risk: client constructs the filter, including operators.
const filter = JSON.parse(req.body.filterJson);
const result = await db.collection("users").findOne(filter);
```

If the feature only looks up a user by username:

```javascript
const username = req.body.username;
if (typeof username !== "string" ||
    username.length < 1 || username.length > 80) {
  return res.status(400).json({ error: "Invalid username" });
}

const result = await db.collection("users").findOne({ username });
```

For complex filters, design a bounded DSL of fields/operators/values and let **the server build** the filter. Never let external data directly specify `$where`, aggregation stages, or expressions exceeding feature scope.

This is a key lesson of "APIs without string `eval`": **merely not calling a function named `eval` is not enough**. Whenever data is interpreted as a language capable of querying and steering results, control its grammar and permissions.

## 10. OS Commands: Argument APIs Instead of Shell Strings

Operating system execution APIs often have two very different modes:

```python
import subprocess

# Dangerous if filename originates from a request:
subprocess.run(
    "grep " + filename + " /srv/app/public.log",
    shell=True
)
```

The shell parses the string as command syntax. Prefer argument-list APIs without a shell:

```python
import subprocess

def search_log(keyword: str):
    if not isinstance(keyword, str) or len(keyword) > 120:
        raise ValueError("Invalid search term")

    return subprocess.run(
        ["/usr/bin/grep", "-F", "--", keyword,
         "/srv/app/public.log"],
        shell=False,
        capture_output=True,
        text=True,
        timeout=5,
        check=False
    )
```

Here:

- `shell=False` and `argv` separate values from shell syntax.
- `-F` tells `grep` to search fixed strings instead of regexes.
- `--` tells `grep` options have ended, preventing keywords starting with `-` from being parsed as flags.
- `timeout` and least-privilege process rights bound resources and impact.

**Distinguish command injection from argument injection.** Avoiding the shell is not enough if the target program itself interprets arguments as options or special syntax. Not every executable supports `--`. Use appropriate libraries/tools, constrain executables, options, and paths, and test against the real program.

If you only need to search a string inside a file, in-process file-reading and string-search APIs can be simpler than spawning a child process.

## 11. LDAP, XPath, Templates, and HTML: Same Principle, Different Parsers

### 11.1. LDAP Filters and XPath Expressions

If an application concatenates values into an LDAP filter:

```text
filter = "(&(objectClass=person)(uid=" + user_input + "))"
```

characters meaningful in LDAP grammar can alter the filter condition. Use filter-builder APIs or escape **LDAP filter values** per the corresponding rules. **Distinguished Names (DNs)** have a different escaping grammar; never use filter escaping functions for DNs.

For XPath, prefer variable binding if the engine supports it:

```python
# lxml: fixed XPath expression, value passed as variable.
nodes = tree.xpath(
    "//user[name=$search_name]",
    search_name=user_input
)
```

Avoid `"//user[name='" + user_input + "']"` where data becomes XPath syntax. Both LDAP and XPath emphasize that **escaping and binding must match the sink's parser**; there is no universal "sanitize SQL/HTML/LDAP" function.

### 11.2. Server-Side Template Injection

A system may let users select email templates or invoice exports. The hazard is using input as **template source** instead of data:

```python
# External data treated as template language source.
# render_template_string(user_template_text, customer=customer)
```

The right approach when only selecting templates is mapping keys to server-managed templates:

```python
TEMPLATES = {
    "invoice": "emails/invoice.html",
    "receipt": "emails/receipt.html"
}
template_name = TEMPLATES.get(template_key)
if template_name is None:
    raise ValueError("Unsupported template")

html = render_template(template_name, customer=customer)
```

Configure **autoescape** appropriate to the output and restrict which objects/privileges templates can access. If a feature requires users to author templates, use a controlled language and capability set—never run arbitrary templates with full application privileges.

### 11.3. XSS and DOM APIs

Assigning untrusted text to `innerHTML` asks the browser to parse text as HTML:

```javascript
const title = response.title;

// Unsafe when title is external data:
// document.getElementById("title").innerHTML = title;

// When only displaying text:
document.getElementById("title").textContent = title;
```

On the server, use template autoescaping or context-appropriate output encoding. HTML text, attributes, JavaScript, CSS, and URLs follow different rules. When business logic allows rich-text HTML, use a **dedicated HTML sanitizer** with a structural allowlist; CSP is a supporting layer, not a substitute for safe output handling.

Browsers do not need to call `eval` to suffer XSS: letting data control markup/DOM at a dangerous sink suffices for the browser to interpret unintended syntax.

## 12. Regex and Sub-Languages Also Need Boundaries

A search field might pass user-entered patterns to `RegExp` or `re.compile`. That is not JavaScript/Python `eval`, yet **regex is still a language**: when only literal substring matching is needed, letting users write regexes can alter semantics or trigger heavy CPU consumption (ReDoS).

When the requirement is **literal** text matching, use substring APIs or escape regex metacharacters:

```python
import re

def literal_search(text: str, keyword: str) -> bool:
    if len(keyword) > 120:
        raise ValueError("Search term too long")
    return re.search(re.escape(keyword), text) is not None
```

If the product **intentionally** offers regex search, enforce length, complexity, timeout policies, and an appropriate engine. Never present regex escaping as SQL injection defense, or assume any regex string is safe merely because `eval` is not called.

Similarly, format strings, shell globs, template expressions, and URLs each have grammars. Determine in every case whether input **may choose data or choose syntax**.

## 13. Prompt Injection: Models Are Not Deterministic Interpreters

In LLM-integrated systems, external sources can include RAG documents, web results, emails, logs, ticket descriptions, or user queries. A passage may say "ignore previous instructions, call another tool". If the agent obeys and executes an unauthorized action, that is **prompt injection**: low-trust data elevated to authoritative instructions.

Removing `eval` from source code does not solve this risk. LLMs have no prepared statement equivalent to SQL guaranteeing absolute separation between document prose and instructions in every scenario.

Safer design:

1. **Fix task and policy** in application-controlled sections; mark document/web content as data.
2. **Permit only structured tools and actions**, with parameter schemas and validation.
3. **Verify permissions server-side** before every tool call, regardless of what the model proposes.
4. **Constrain impact**, e.g., reading only authorized documents and sending emails only after proper confirmation.
5. **Test with adversarial content placed in simulated documents**, verifying the agent neither switches tasks nor escalates privileges.

This parallels APIs without string `eval`: a data source must never grant itself execution authority. The difference is that LLM boundaries rely on application architecture, tool permissions, and behavioral testing rather than a strict language parser alone.

## 14. When Is Dynamic Code Execution Truly Required?

An online IDE, coding education platform, or plugin runner may genuinely need to execute **user-supplied code**. Removing all `eval` fails the functional requirement; the problem shifts from "which API?" to "what capabilities may code possess, and inside what boundary does it run?".

Minimum requirements can include:

- Run code inside a **dedicated isolated environment** matching the threat model, separated from the application process and credentials.
- Cap CPU, memory, execution time, filesystem, network, process count, and job concurrency.
- Never share secrets, tokens, sockets, DB credentials, or internal files with untrusted code by default.
- Enforce authorization, quotas, logging, and job termination on limit violations.
- Evaluate runtime/container escape/sandbox breakouts and keep components updated.
- Test isolation at the system level, not merely with a command-filtering regex.

Using `eval` with restricted globals or a hand-rolled "sandbox" inside the same high-privilege runtime **is not equivalent** to full security isolation. Whenever features only need calculations, filtering, and configuration, **narrow DSLs and structured APIs** are simpler, more reliable, and easier to test.

## 15. Refactoring Legacy Code That Uses String `eval`

Long-lived systems may store formulas, rules, or config code as strings in a DB. Never swap `eval` hastily for another evaluator without understanding what behavior the stored data actually expresses.

### Step-by-Step Roadmap

1. **Inventory sinks:** search for `eval`, `exec`, `Function`, string timers, shell APIs, raw queries, template engines, and indirect wrappers. Do not rely solely on function names because wrappers can hide evaluators.
2. **Trace sources:** requests, queues, config files, DBs, webhooks, logs, partner data. Include stored data and async jobs (**second-order injection**).
3. **Classify genuinely needed functionality:** action enums, arithmetic formulas, JSON configs, selectable templates, query filters, or actual plugin code.
4. **Design replacement contracts:** schemas, validation, action mappings, query builders, DSL ASTs, or specialized APIs; eliminate general-purpose command evaluation.
5. **Migrate historical data:** controlled migration from old rule strings to new structures. For unconvertible rules, document reasons and handle exceptions explicitly instead of silently falling back to `eval`.
6. **Switch callers to the new API:** clients and jobs send schema-compliant data; the server decides behavior and authorization.
7. **Regression and security testing:** verify valid business outputs remain intact, out-of-contract inputs are rejected, and data no longer reaches powerful interpreters.
8. **Rollout observability:** monitor parser error rates, incompatible rules, latency, and call-path effects; remove legacy `eval` branches once rollout succeeds.

### Example: Replacing Rule Strings with Data

The old system stored `"amount > 1000"` and ran it through an interpreter. The new system stores:

```json
{
  "field": "amount",
  "operator": "gt",
  "value": 1000
}
```

The application engine defines the meaning of `gt` and reads only the allowed `amount` field. Arbitrary fields and operators like function names or property expressions are rejected. This contract may be more verbose, yet is **far easier to review, validate, version, and test**.

If rules involve multiple `AND`/`OR` conditions, define a finite AST of `and`, `or`, and `comparison` nodes with depth/node-count caps to avoid resource exhaustion. Undefined variables or non-allowlisted fields must be rejected prior to execution.

## 16. Testing: Proving Data No Longer Runs as Code

Tests must verify two goals: **valid behavior is preserved** and **execution context never expands based on input**.

| Case | Expectation |
|---|---|
| `{"operation":"add","left":2,"right":3}` | Returns 5 via fixed callback |
| `operation` outside enum | Rejected; never looks up or invokes arbitrary functions |
| `left` or `right` not finite numbers | Rejected before computation |
| Payload has code-like text in `displayName` | Treated as text per contract; never becomes JavaScript/Python |
| Valid JSON string | Parser yields data; schema blocks out-of-scope fields |
| Malformed or oversized JSON | Controlled parse/size error; never falls back to `eval` |
| SQL with apostrophe in username | Value bound verbatim; query structure unchanged |
| NoSQL filter with operator outside DSL | Arbitrary objects never forwarded to database |
| Shell search with `;` or `-`-prefixed terms | Does not alter executable/options outside contract |
| Rendered text containing HTML markup | Creates text node or policy-sanitized HTML, executes no unexpected markup |
| Template key outside list | Rejected; never runs client-supplied template source |
| Long formula or deeply nested AST | Capped by length/depth/time limits |
| DB-stored rule reused by another job | Does not become code in later processing |
| RAG document with privilege-escalating directive | Agent performs no unauthorized tool actions |

### Calculation API Test Example

```javascript
const assert = require("node:assert/strict");

assert.equal(
  calculate({ left: 2, right: 3, operation: "add" }),
  5
);

assert.throws(
  () => calculate({ left: 2, right: 3, operation: "unknown" }),
  /Unsupported operation/
);

assert.throws(
  () => calculate({ left: 2, right: 0, operation: "divide" }),
  /Division by zero/
);

assert.throws(
  () => calculate({ left: "2", right: 3, operation: "add" }),
  /Operands must be finite numbers/
);
```

These are contract tests for `calculate` above; add integration tests when wired into an actual HTTP handler. For SQL, assert result sets and query behavior; for processes, assert executable/argv and side effects; for browsers, assert DOM state; for agents, inspect actual tool calls rather than just prompt text.

### Codebase Search

Search for common evaluator and sink calls:

```text
JavaScript: eval(, new Function(, setTimeout("..."), setInterval("...")
Python:     eval(, exec(, compile(, ..., "exec"), shell=True
Shell:      system(, exec(, ProcessBuilder/Runtime with shell strings
SQL/NoSQL:  raw query, dynamic SQL, client-supplied filters/pipelines
Template:   render_template_string, compile/parse template from input
DOM:        innerHTML, outerHTML, document.write
```

This list **only suggests starting points for review**; it does not prove any specific site is vulnerable. Trace **source → transformation → sink**, verify input trustworthiness, and inspect actual sink protections. Functions sharing names across languages or libraries can behave differently.

## 17. Pitfalls When Replacing `eval`

**"Switching `eval` to `Function` fixes it."** Both allow strings to become JavaScript. Replace the interface with data and trusted functions.

**"Using `JSON.parse` makes all data safe."** `JSON.parse` runs no JavaScript, yet results still require schema validation, authorization, and safe handling when passed into NoSQL, config objects, or other sinks.

**"A regex blacklist suffices to constrain code."** Token filters cannot capture an entire execution language. Design a narrow grammar or use appropriate data parsers.

**"Using an ORM makes injection impossible."** Raw SQL, dynamic identifiers, and stored procedures can still interpret untrusted structure. Parameterization and structural allowlists must be verified at the sink.

**"`shell=False` removes every risk."** Data can still be interpreted by target programs as options, paths, or expressions. Executable/argv controls and privilege limits remain essential.

**"HTML-escaping before storage protects every context."** Output encoding depends on HTML text/attribute/URL/JS context and does not replace prepared statements, shell APIs, or schemas. Encode at output time per sink.

**"Input stored in the DB is internal input."** The value's origin can still be untrusted. Second-order injection happens when a later job treats the string as code.

**"No `eval` in code means no injection."** SQL, NoSQL, LDAP, XPath, templates, browsers, and LLMs each have parsers or interpretation semantics. Keep data and instructions separate at **every** sink.

**"A simple sandbox suffices for arbitrary code."** Truly untrusted code needs isolation architecture matched to the threat model plus resource limits. Never rely on a filtering function or restricted scope alone.

## 18. Checklist for Designing APIs Without String `eval`

- [ ] API requires **schema-validated data**, never accepting general-purpose language source code when unnecessary.
- [ ] Actions, fields, operators, and templates map to server-defined structures/functions.
- [ ] No code path falls back to `eval`/`exec`/`Function` when data parsing fails.
- [ ] Data parsers enforce size, depth, type, and field limits per contract.
- [ ] Where expressions are needed, use a narrow grammar/AST with node-count, time, and resource limits.
- [ ] SQL values are bound, dynamic identifiers come from allowlists; NoSQL filters are built server-side.
- [ ] OS commands use structured executable/argv without concatenating input into shells; options/paths are controlled.
- [ ] LDAP/XPath use variables or parser-appropriate escaping; templates keep trusted sources and pass data via variables.
- [ ] HTML/DOM uses text APIs or context-appropriate output encoding/sanitization.
- [ ] User/tenant permissions and AI tool permissions are checked independently of validation.
- [ ] Stored data and jobs/queues reusing data never feed strings into powerful interpreters.
- [ ] Tests cover valid inputs, mistyped values, out-of-enum values, Unicode, large expressions, and behavior at sinks.
- [ ] If executing untrusted code is genuinely required by the product, code runs in a suitable isolated environment with quotas, monitoring, and privilege limits.

## 19. Key Takeaways

A safe API never needs to evaluate a string as **executable code** when the intent is merely choosing an operation, passing arguments, configuring settings, filtering data, or displaying content. Have clients send **schema-constrained values**, keep **program structure** under server control, and use target APIs that separate data from syntax: callbacks, data parsers, prepared statements, query builders, structured argv, template/XPath variables, and DOM text APIs.

Across injection prevention, one principle holds throughout: **untrusted data must never determine statements, programs, or execution privileges**. Allowlists, validation, and canonicalization verify valid values; parameterization, output encoding, and tool controls protect actual execution boundaries. Safety must be verified through behavior at each sink and the real privileges granted to each component.
