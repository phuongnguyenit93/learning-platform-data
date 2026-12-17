# Do Not Concatenate Strings into Code or Expressions

## Goal

JavaScript can process data as strings, numbers, objects, and arrays. When an application concatenates untrusted data into a string and passes that string to the JavaScript interpreter, the data can become executed code or expressions. This vulnerability often appears in search features, data filters, custom formulas, templates, callbacks, scheduled tasks, or dynamically generated code.

After this lesson, you can:

- Identify APIs and programming patterns that turn strings into JavaScript code.
- Explain why input validation or string escaping is insufficient to make `eval` and `Function` safe.
- Replace dynamic code generation with structured data, callbacks, and allowlists.
- Design a restricted parser/evaluator when a product genuinely requires user-declared expressions.
- Inspect data flows entering JavaScript and reduce code injection risks.

## 1. The Boundary Between Data and Executable Code

A string such as `price > 100` is merely data if the application stores, displays, or compares it under text rules. That string becomes code when the application passes it to an API that compiles or executes JavaScript.

Dangerous example:

```javascript
const expression = "price > " + request.query.minimum;
const isMatch = eval(expression);
```

The application is constructing code from request data. If the caller controls part of the string, they can alter the meaning of the expression and execute unintended logic. The problem is not string concatenation itself; the problem is that the resulting string is fed into the interpreter as source code.

Distinguish between these operations:

| Operation | How Is the Data Interpreted? | Primary Risk |
| --- | --- | --- |
| `element.textContent = value` | Plain text content | Browser does not parse the value as HTML |
| `JSON.parse(value)` | Data in JSON syntax | JSON is not JavaScript; schema validation and resource limits are still needed |
| `eval(value)` | JavaScript source code | Executes expressions or statements controlled by the string |
| `new Function(value)` | Compiled JavaScript function body | Dynamic code generation and execution |
| `setTimeout(value, delay)` with `value` as a string | JavaScript code executed after a delay | Turns a data string into code |
| `setTimeout(callback, delay)` | Reference to a pre-defined function | Executes a selected callback in trusted code |

The rule to maintain throughout is: **untrusted input must remain data**. Do not concatenate it into source code, do not compile it, and do not pass it to an API whose job is to interpret strings as code.

## 2. APIs and Patterns That Easily Turn Strings into Code

### 2.1. `eval()`

`eval()` parses and executes a string as JavaScript code in the current environment. Depending on how it is called, the code can access variables or privileges of the calling context. If user data enters the string passed to `eval`, the flaw can lead to code execution with the application's privileges.

```javascript
// Unsafe
const userExpression = request.body.expression;
const result = eval(userExpression);
```

Do not use `eval` to evaluate expressions, select properties, process configuration, or invoke functions by name. Parse data according to a defined format and perform operations using pre-written code.

### 2.2. `Function()` and Function Constructors

`Function()` compiles parameter strings and a function body string into a new JavaScript function. Data concatenated into the function body can alter the code executed:

```javascript
// Unsafe
const source = "return " + request.body.formula;
const calculate = new Function("price", source);
const total = calculate(25);
```

Do not treat `Function()` as a safer alternative to `eval`. It still compiles strings into code. Wrappers or libraries that generate dynamic functions can hide the exact same risk if they accept user-controlled strings.

### 2.3. Timers Accepting Strings

Some JavaScript environments allow passing a string to `setTimeout` or `setInterval`; that string is treated as code. Use a callback instead:

```javascript
// Unsafe
setTimeout("refreshDashboard(" + userDelay + ")", 1000);

// Safer: callback already defined in code
const delay = parseAllowedDelay(userDelay);
setTimeout(() => refreshDashboard(delay), 1000);
```

`parseAllowedDelay` must verify that the value is a finite number within the business range. The callback only calls an existing function; data is passed as an argument.

### 2.4. Dynamically Compiled Templates or Configurations

A template can be text data until the application passes it to a template compiler. If users are allowed to edit templates and templates support expressions or directives, compilation can let them access variables, call functions, or execute logic outside the intended scope.

Do not allow users to supply arbitrary JavaScript templates running with the application's privileges. If custom templates are needed, use a restricted template language with declarative syntax and an allowlist of variables and helpers; do not provide arbitrary code execution capabilities. Helpers must also check permissions and enforce resource limits.

### 2.5. Indirect Execution Points

Audit wrappers and internal utilities as well. A function named `calculate`, `compile`, `runRule`, `renderExpression`, or `executeFormula` may invoke `eval`, `Function`, or an expression engine under the hood. Do not search only for dangerous API names; trace data flows to the final execution sink.

In addition, `document.write`, `innerHTML`, and DOM APIs that parse HTML carry injection risks in the HTML context. They are not `eval`, but they can still cause the browser to interpret data as markup or trigger active content. If displaying plain text, use `textContent` or safe node-creation APIs.

## 3. Why Escaping or Validation Does Not Make `eval` Safe

Output encoding protects data in a specific context. HTML encoding is for HTML; JavaScript string encoding applies only to a specific JavaScript string position. There is no universal escaping transformation that turns any arbitrary string into a safe JavaScript expression.

A string can pass length checks, contain only ASCII characters, or omit semicolons and still carry syntactic meaning inside an expression. Conversely, a valid expression can call functions or access properties that the application does not intend to permit. Filtering a few dangerous characters with regex cannot determine JavaScript semantics.

| Measure | Useful For | Cannot Solve |
| --- | --- | --- |
| Type/length validation | Verifying data against contract | Does not turn a string into safe code |
| Character allowlist | Simple formats like codes or slugs | Does not prove an expression is safe |
| HTML/JS escaping | Specific output contexts | Does not restrict privileges or behavior of executed code |
| JSON serialization | Transferring structured data | Does not make passing JSON to `eval` or `innerHTML` safe |
| CSP | Reducing some script execution paths in browsers | Does not fix server-side `eval` and does not replace keeping data out of code |

If a feature needs to accept user-created formulas or conditions, define a small, restricted expression language instead of accepting JavaScript.

## 4. Replace Dynamic Code with Data and Callbacks

### 4.1. Use an Allowlist to Select Actions

If users need to select one action from a set of known actions, send an identifier and map that identifier to a fixed function:

```javascript
const actions = new Map([
  ["refresh", () => refreshDashboard()],
  ["export", () => exportCurrentReport()],
  ["close", () => closeCurrentPanel()]
]);

const action = actions.get(request.body.action);
if (!action) {
  throw new Error("Unsupported action");
}

action();
```

The application only invokes functions already defined in code. The client chooses a key from the allowlist; it does not supply an arbitrary function name or a new function body. If each action requires parameters, parse and validate each parameter against that action's schema.

Do not use `window[userInput]()` or `globalThis[userInput]()` as a replacement for `eval`. Such dynamic access can let users select global functions or methods not intended to be public. Explicit mapping via a `Map` or allowlist object is much easier to audit.

### 4.2. Use Objects/JSON Instead of Code Strings

Instead of sending a JavaScript expression, the client can send structured data:

```json
{
  "operation": "greaterThan",
  "field": "price",
  "value": 100
}
```

The server parses the JSON, validates the schema, and maps `operation` and `field` to permitted choices. The JSON parser only constructs data; the application must still check types, lengths, element counts, access permissions, and value ranges before executing.

Processing example:

```javascript
const operators = new Map([
  ["greaterThan", (left, right) => left > right],
  ["equals", (left, right) => left === right]
]);

const fields = new Set(["price", "quantity"]);
const operator = operators.get(rule.operation);

if (!operator || !fields.has(rule.field)) {
  throw new Error("Unsupported rule");
}

const actualValue = record[rule.field];
const result = operator(actualValue, rule.value);
```

In production code, verify that `rule` is a valid object, check that `rule` contains no dangerous extra structures, check the type of `rule.value`, and read only permitted data properties. For untrusted objects, avoid relying on prototype inheritance for field lookups; use schemas, `Object.hasOwn()`, or appropriate allowlisted data structures.

### 4.3. Pass Data via Parameters

If a function must be called with dynamic data, keep the function as fixed code and pass data via parameters:

```javascript
function formatGreeting(displayName) {
  return `Hello, ${displayName}`;
}

const greeting = formatGreeting(user.displayName);
```

The template literal here only produces an output string. It does not execute the contents of `displayName` as JavaScript. However, if the resulting string is passed into HTML, a URL, or another sink, controls for that target context must still be applied.

## 5. When User-Defined Expressions Are Required

Some products require filters, formulas, scoring rules, or automation conditions. This requirement does not mean users must be allowed to submit JavaScript.

### 5.1. Design a Small DSL

A domain-specific language (DSL) should support only the operations the product needs. For example, a report filter might support:

- Comparisons: `equals`, `greaterThan`, `lessThan`, `contains`.
- Condition combinators: `and`, `or`, `not`.
- Data fields: allowlisted `price`, `quantity`, `status`.
- Values: numbers, short strings, booleans, or dates in a published format.

Do not support global object access, arbitrary function calls, unbounded loops, function creation, prototype access, or system command execution. The parser converts input into an abstract syntax tree (AST) containing only defined node types.

Example AST in JSON form:

```json
{
  "op": "and",
  "args": [
    { "op": "greaterThan", "field": "price", "value": 100 },
    { "op": "equals", "field": "status", "value": "active" }
  ]
}
```

The evaluator traverses the AST and executes each node using fixed functions. It does not convert the AST into a JavaScript string, does not call `eval`, and does not create a `Function`.

### 5.2. Bound the Parser and Evaluator

A DSL can still be abused to exhaust resources. Enforce limits on:

- Request size and expression length.
- AST depth and total node count.
- Number of operators, arguments, and individual literal sizes.
- Data types, numeric magnitudes, and decimal digit counts.
- Number of steps the evaluator is allowed to execute.
- Processing time and number of data accesses.

The parser must reject unknown syntax or out-of-schema nodes. The evaluator must stop when budgets are exceeded and must not access resources outside the granted scope. If an expression can trigger queries or service calls, cap invocation counts and check authorization on referenced data.

### 5.3. Do Not Hand-Roll a Parser with Regex

Expressions with parentheses, escaped strings, operator precedence, and nested syntax cannot be accurately parsed with a handful of regexes. Use a parser for a defined grammar or a restricted-configuration expression language library. Audit enabled features, especially custom functions, property access, reflection, and API calling capabilities.

Do not assume an expression evaluator library is safe merely because it does not use the name `eval`. Read the documentation on sandboxing, access rights, resource limits, and escape hatches of the library. If the library allows calling arbitrary functions or accessing global objects, restrict it or choose a more suitable tool.

## 6. JSON Data Is Not JavaScript

JSON and JavaScript share some superficial similarities, but they are two distinct languages. `JSON.parse()` accepts only JSON syntax and produces data; it does not execute JavaScript expressions. It is a more appropriate way to pass structured data than sending code.

```javascript
const parsed = JSON.parse(requestBody);
validateRuleSchema(parsed);
evaluateAllowedRule(parsed);
```

Do not take shortcuts like:

```javascript
// Unsafe: JSON text gets executed as JavaScript
const result = eval("(" + requestBody + ")");
```

After `JSON.parse`, you still need to validate the schema, enforce depth/cardinality limits, strip unsupported fields per policy, and verify permissions. Valid JSON can still contain invalid business values, overly deep objects, or unexpected fields.

When sending JSON data from server to browser, use a standard JSON response and `fetch().json()`. Avoid embedding JSON strings directly into JavaScript code via string concatenation. If a framework must embed initial state into HTML, use a dedicated serializer that handles both JSON and HTML contexts properly.

## 7. Templates, the DOM, and Other Execution Boundaries

### 7.1. Display Templates vs. Executable Templates

Display templates such as HTML usually have placeholders to insert data into text or attribute positions. Use a context-aware auto-escaping template engine and avoid helpers that compile arbitrary expressions. If templates are editable by users, restrict them to declarative syntax and an allowlist of variables and helpers.

Do not confuse substituting placeholders with data with compiling a user-controlled template string. If an engine supports expressions, directives, includes, or dynamic helpers, those features can expand what a template is allowed to do.

### 7.2. DOM APIs

For text content, use `textContent`. For new elements, use `document.createElement()` and assign each validated attribute individually. Avoid `innerHTML`, `outerHTML`, `insertAdjacentHTML`, and `document.write` for untrusted data, unless the content has passed through a dedicated sanitizer and the sink is controlled.

When attaching events, use `addEventListener()` with a pre-defined callback:

```javascript
button.addEventListener("click", () => {
  submitSelectedRecord(record.id);
});
```

Do not build `onclick` attributes from strings or inject code into HTML. Data such as `record.id` must still be validated, and operation permissions must be checked on the server.

### 7.3. Dynamically Loaded Modules and Code

Do not let users provide arbitrary module paths or script URLs and then use `import()` or script loading mechanisms to execute them. If selecting a plugin or module is required, map the plugin identifier to a fixed list of modules managed by the application. Verify permissions, origin, integrity, and version of the loaded code.

## 8. Sandboxing Is Not a Substitute for Safe Design

Putting `eval` inside an iframe, worker, or VM environment does not automatically make executing untrusted JavaScript safe. A sandbox can have escape hatches, resource access, misconfigurations, or engine vulnerabilities. Server-side runtimes can also expose system APIs or sensitive objects if the environment is not properly isolated.

If the product genuinely requires executing user-provided code, treat it as a high-risk feature requiring dedicated architecture: isolated processes or services, least-privilege identity/permissions, zero secrets or credentials in the runtime environment, CPU/memory/time quotas, network and filesystem controls, monitoring, and kill switches. Do not treat `vm` or a separate JavaScript context as a sufficient security boundary unless the runtime documentation guarantees it.

For most filtering, calculation, or automation features, a small DSL and an evaluator with only permitted operations are much easier to control than arbitrary JavaScript execution.

## 9. Reviewing and Testing for Code Injection

When reviewing code, look for points that can compile or execute strings:

- `eval`, `new Function`, function constructors, and wrappers calling them.
- `setTimeout`/`setInterval` accepting strings instead of callbacks.
- Template compilers or expression engines accepting user-editable content.
- `innerHTML`, `outerHTML`, `insertAdjacentHTML`, `document.write`, and string-constructed event handlers.
- `import()` or script loaders with user-controlled module specifiers/URLs.
- Utility functions named `compile`, `execute`, `run`, `calculate`, or `render` that may invoke an execution engine underneath.

Minimum tests:

| Case | How to Test | Expected Result |
| --- | --- | --- |
| Data containing quotes and parentheses | Pass strings with syntax characters into data fields | Values remain treated as data without altering execution flow |
| Expression-like strings | Send `price > 100` to the API | Accepted only if supported by schema/DSL; never passed to `eval` |
| Payloads with JavaScript syntax | Send strings containing function calls or global access | Rejected or preserved verbatim as text |
| Unknown action names | Send an action outside the allowlist | Request rejected; no arbitrary function invoked |
| Overly deep/large AST | Send many nodes or deep nesting | Halts within parser/evaluator budget |
| Disallowed fields | Attempt to access `constructor`, `prototype`, or non-allowlisted properties | Out-of-scope properties/behaviors cannot be accessed |
| Timers | Verify timers are called with callbacks | No code strings compiled |
| Templates | Insert syntax outside the permitted placeholder set | Out-of-policy directives are not compiled or executed |
| Dynamic modules | Select a module not in the fixed list | Module is neither loaded nor executed |

Audit both client and server. An application might avoid `eval` in the browser yet still evaluate dynamic expressions in the backend or in background jobs. Check logging and error handling to ensure payloads are not fed back into an evaluator along incident-reporting paths.

## 10. Implementation Review Checklist

- [ ] Is any untrusted data concatenated into strings passed to `eval` or `Function`?
- [ ] Do timers use callbacks instead of code strings?
- [ ] Are dynamic actions mapped through an allowlist of fixed functions?
- [ ] Is data transmitted as objects/JSON and validated against a schema?
- [ ] If expressions are needed, do the grammar and AST enforce limits on operators, fields, depth, node count, and execution steps?
- [ ] Does the parser reject unsupported syntax or nodes?
- [ ] Are template engines and expression evaluators blocked from calling arbitrary functions, accessing globals, or using reflection?
- [ ] Does the DOM use `textContent`, `createElement`, and `addEventListener` instead of HTML/code strings?
- [ ] Are dynamically loaded modules or scripts chosen from a trusted list?
- [ ] Are sandboxes, CSP, and additional defenses treated as defense-in-depth rather than substitutes?
- [ ] Does the test suite verify that payloads cannot alter execution flow on both client and server?

Not concatenating strings into code or expressions helps the application maintain a clear boundary between user-controlled data and programmed logic, reducing JavaScript injection and unintended code execution risks. Prefer structured data, callbacks, and allowlists; build an evaluator only when grammar, permissions, and execution budgets are explicitly bounded.
