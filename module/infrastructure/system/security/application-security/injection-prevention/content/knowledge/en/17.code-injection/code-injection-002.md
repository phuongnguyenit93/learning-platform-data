# Dynamic code execution: executing dynamic code and preventing code injection

> **Chapter:** Code injection  
> **Module:** `SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION`  
> **Topic:** Dynamic code execution — distinguishing data from executable code, identifying danger points in `eval`/`exec`/`Function`/script engines, designing alternative solutions, and isolating tasks when running dynamic code is genuinely a product requirement.

## Learning objectives

After this lesson, learners will be able to:

1. Explain **dynamic code execution** and the conditions that give rise to **code injection** when untrusted data enters a code parser/compiler/executor.
2. Identify common **code-execution sinks** in JavaScript/Node.js, Python, template/expression engines, and plugin systems.
3. Distinguish **code injection** from SQL/NoSQL/OS command injection, XSS, template injection, and dynamic module loading vulnerabilities; understand the common thread of crossing the data–instruction boundary.
4. Use JSON + schema validation, registries/allowlists, restricted expression handlers, or dedicated APIs to **eliminate the need to evaluate client-supplied source code**.
5. Explain why simply stripping characters, Base64 encoding, keyword blocklists, `try/catch`, or `eval` with an "empty scope" **does not create a trustworthy security sandbox**.
6. Design an untrusted-code execution environment with real isolation, least privilege, quotas, and monitoring if a feature must support user code.
7. Test for syntax modification, secret access, side effects, DoS, cross-tenant data leakage, and **second-order injection** through stored code/configuration.

## 1. What is dynamic code execution?

**Dynamic code execution** is when a program generates, loads, compiles, or evaluates code at runtime, rather than only executing fixed code fragments built and verified prior to deployment.

Examples of legitimate scenarios:

- An application has a **plugin system** that loads released and signed modules.
- An automation system allows running a **defined set of actions**.
- A developer tool has a **REPL/code playground** feature for users to run their own code.
- An expression engine evaluates arithmetic formulas.
- A system uses templates or rules to build reports.

Not every type of dynamic execution is a vulnerability. A vulnerability arises when **the code source or execution structure can be controlled by an untrusted source outside policy**, yet runs with the privileges and resources of the application or a system holding sensitive data.

Example in Node.js:

```js
// UNSAFE: expression from the request is treated as JavaScript source.
const expression = req.body.expression;
const result = eval(expression);
res.json({ result });
```

If `expression` is evaluated by the server with `eval`, the sender is no longer supplying just **data**. They are supplying **JavaScript code** that can execute inside an application environment.

The security goal is to restore the boundary: users **may only specify business intent and values**, while valid executable code/commands are owned by the server or isolated under a dedicated mechanism.

### Code injection is not just "having parentheses"

A payload might not need "suspicious" special characters to affect behavior. Conversely, a valid string containing quotes/parentheses is not inherently dangerous when processed as ordinary data.

**Core test:** if changing the content of a request field allows the application to change **the actions/code instructions executed**, that is a sign of a data-to-code transition point that needs control.

## 2. The boundary between data and code

The exact same string can be processed in two very different ways.

```js
const input = "1 + 2";

// Data: the string is displayed or stored.
const asText = input;

// Code: the string becomes a JavaScript expression.
const asCode = eval(input);
```

- With `asText`, the application stores **5 characters** including spaces and the operator.
- With `asCode`, the JavaScript engine parses the expression and executes the addition, producing `3`.
- If the input contains other JavaScript constructs permitted by the engine, the scope of impact can extend far beyond a calculation.

### Incorrect data flow vs. safe flow

```mermaid
flowchart TD
  A["HTTP body / query / file / DB / queue"] --> B["Parse received data"]
  B --> C{"Processing path"}
  C -->|Concatenated into source code| D["eval / Function / exec / script engine"]
  D --> E["Runs with runtime privileges"]
  E --> F["Side effects: data, network, files, secrets"]
  C -->|Schema + business choice| G["Server selects defined operation"]
  G --> H["Executes via specific API"]
  H --> I["Check permissions, quota, and output"]
```

Call sites for `eval`, `exec`, `Function`, compilers, module loaders, template compilers, or script engines are called **sinks** because that is where data risks turning into executable syntax.

Distinguish:

| Concept | Example | Security role |
|---|---|---|
| **Source** | `req.body.rule`, file upload, database record | May be untrusted, even if stored previously. |
| **Transformation** | Parse JSON, normalize Unicode, decode Base64 | Changes representation, **does not automatically grant trust**. |
| **Sink** | `eval`, `new Function`, `exec`, script/template compiler | Place where data may be interpreted as code. |
| **Trust boundary** | Client data entering backend runtime | Must have an explicit policy before crossing. |
| **Capability/authority** | DB reads, API calls, file access, network, credentials | Privileges that injected code could abuse. |
| **Mitigation** | Do not run code from input, allowlist, true sandbox | Prevents or bounds data from becoming instructions. |

## 3. How does code injection differ from other injection types?

All injection types share a common thread: **a data source is interpreted according to a language not intended for it**. However, the syntax and mitigations differ.

| Injection type | Language/sink | Typical protection mechanism |
|---|---|---|
| **Code injection** | JavaScript/Python/PHP script, runtime eval, code compiler | Do not execute code from input; use allowlists/DSLs; isolate when user code is needed. |
| **SQL injection** | SQL text | Prepared statements/bind values, identifier allowlists. |
| **NoSQL injection** | Query object/operator/DSL | Properly typed schema, server builds query structure. |
| **OS command injection** | Shell or argument parser | Avoid shell with input; separate executable and argv, option allowlists. |
| **LDAP injection** | LDAP filter | Escape assertion values per RFC 4515, fixed filter structure. |
| **XPath/XQuery injection** | XPath/XQuery expression | Variable binding, server-defined expressions/namespaces. |
| **Template injection** | Template source/expression | Do not compile untrusted templates into code; restrict capabilities. |
| **XSS** | JavaScript/HTML in the browser | Context-aware output encoding, DOM text APIs, CSP as defense-in-depth. |
| **Prompt injection** | Untrusted content treated as instructions for AI | Separate instructions/data, control tools and privileged actions. |

For example, a string safely used as data inside JSON **is not automatically safe** if later passed to `eval`. Encoding characters for HTML also cannot turn a string into safe JavaScript source.

### Code injection and RCE

**Remote Code Execution (RCE)** is an impact: an attacker can cause the system to run code they control. Code injection is a **technical pathway** that can lead to RCE when the code runs with sufficient privileges.

A vulnerability may not lead to full system control if the execution environment is genuinely restricted; conversely, running code in the same process holding credentials and DB privileges can cause severe leakage. You must evaluate **the actual privileges of the environment** rather than looking only at whether the syntax is dangerous.

## 4. Dynamic execution APIs to identify

### 4.1. JavaScript and Node.js

```js
// UNSAFE when input is from an untrusted source.
const result = eval(userExpression);

// UNSAFE: constructor creates a function from a source string.
const calculate = new Function("x", userFormula);
const value = calculate(10);
```

`eval` can evaluate code in the current execution context per language rules (direct/indirect eval differ in scope). The `Function` constructor creates a function from a source code string and should not be treated as a "safe eval" just because its lexical scope differs.

Even when code cannot directly access local variables as in one case of `eval`, it can still access capabilities provided in the runtime environment. **Scope separation does not equal a sandbox.**

Additional places to review:

- Scripts loaded via `vm` or custom script runners.
- Module loaders with uncontrolled paths, dynamic `require`/`import()`.
- Template engines compiling a template string into a function/source.
- Plugin/rule engine APIs allowing expressions or callbacks from config.
- Wrappers invoking `child_process` or a shell: that is also OS command injection if input enters command language.

**Note:** `JSON.parse` itself does not execute JavaScript like `eval`; using the proper data parser eliminates an entire class of risk.

### 4.2. Python

```python
# UNSAFE if data comes from an external source.
result = eval(user_expression)

# UNSAFE: exec accepts multiple statements.
exec(user_script)
```

In Python, `eval` evaluates an expression; `exec` executes code statements/suites. Both are dangerous if the source is controlled by someone else and the process holds sensitive privileges.

Do not replace this with a DIY "sandbox":

```python
# STILL NOT a reliable sandbox for adversarial code.
eval(user_expression, {"__builtins__": {}}, {})
```

Removing `__builtins__` from the namespace **does not create a sandbox-escape-proof execution environment** for the Python runtime. The interpreter has many introspection/object-model characteristics and constraints that are difficult to prove sound if trying to block adversarial code from reaching capabilities. When user-supplied Python truly must run, isolate it **outside the application process** and restrict OS privileges.

### 4.3. Other environments

- **PHP `eval` or dynamic include**: if source/path is taken from the client, there is a risk of unauthorized code execution.
- **Java scripting engines, Groovy, JShell**: running external source/expressions requires clear capability boundaries and policies.
- **Template engines**: depending on the engine, template expressions may call functions, access objects, or load resources.
- **Rule engines/Expression Language**: if clients are allowed to enter full expressions with functions/object access, expressions risk escaping calculation bounds.
- **Database stored procedures/scripts**: some databases have scripting languages or extensions; risk depends on APIs and execution privileges.

**Do not infer that "no `eval` keyword means definitely no code injection."** Any API accepting source, callback names, module names, expressions, or scripts for an interpreter to process is worth reviewing.

## 5. Example: using eval just to parse JSON is wrong

An application might store a configuration like this:

```json
{
  "operation": "discount",
  "percentage": 10
}
```

An inappropriate approach:

```js
// UNSAFE: configuration is treated as JavaScript source.
const config = eval("(" + req.body.configText + ")");
```

The proper approach is to parse the **data format**, then validate against a schema:

```ts
import { z } from "zod";

const Config = z.object({
  operation: z.literal("discount"),
  percentage: z.number().min(0).max(100),
}).strict();

function parseConfig(rawText: unknown) {
  if (typeof rawText !== "string" || rawText.length > 4096) {
    throw new Error("Invalid config size/type");
  }

  const parsed: unknown = JSON.parse(rawText);
  return Config.parse(parsed);
}
```

- `JSON.parse` **reads the JSON data format**, without running JavaScript source.
- The schema restricts fields, types, and value ranges.
- `.strict()` rejects fields outside the contract.
- `percentage` is a number, not a client-authored JavaScript expression.
- Permission to use the `discount` operation must be checked in business logic, not inferred from the config being valid.

In Python, use `json.loads` for JSON or `ast.literal_eval` only if you genuinely need to parse a well-contracted subset of Python literals. `ast.literal_eval` is **not** a general-purpose sandbox and can still cause resource/stack exhaustion with malicious input; limit size, depth, and time, and preferably choose JSON for data exchange.

### JSON parsing does not solve everything

A valid JSON object can still contain unauthorized fields:

```json
{
  "operation": "delete_all_accounts",
  "percentage": 10
}
```

Therefore, safe data parsing is the first layer; **validation and authorization** decide which operations are permitted. Do not build an overly broad generic operation router just because the input is JSON.

## 6. Replace dynamic code with a registry/allowlist

Many systems use `eval` solely because they want "configuration to decide which function is called." When the feature set is finite, use a **registry mapping keys to server-defined functions**.

### 6.1. Anti-pattern

```js
// UNSAFE: client supplies function source.
const transform = new Function("value", req.body.transformCode);
const output = transform(inputValue);
```

Creating a function from source code lets the client write an arbitrary expression/program, far exceeding the need to "select a transformation."

### 6.2. Safer registry

```ts
import { z } from "zod";

const TransformRequest = z.object({
  operation: z.enum(["upper", "lower", "trim"]),
  value: z.string().max(1000),
}).strict();

const transforms = {
  upper: (value: string) => value.toUpperCase(),
  lower: (value: string) => value.toLowerCase(),
  trim: (value: string) => value.trim(),
} as const;

function runTransform(rawBody: unknown) {
  const input = TransformRequest.parse(rawBody);
  const fn = transforms[input.operation];
  return { result: fn(input.value) };
}
```

The `operation` value only selects one of three reviewed functions. No source code from the request is parsed as JavaScript. This fits when the problem is **selecting a business action**, not providing a programming environment.

### 6.3. Python: registry instead of eval

```python
from typing import Callable

TRANSFORMS: dict[str, Callable[[str], str]] = {
    "upper": str.upper,
    "lower": str.lower,
    "trim": str.strip,
}

def transform(operation: object, value: object) -> str:
    if not isinstance(operation, str):
        raise ValueError("Invalid operation")
    if operation not in TRANSFORMS:
        raise ValueError("Unsupported operation")
    if not isinstance(value, str) or len(value) > 1000:
        raise ValueError("Invalid input value")

    return TRANSFORMS[operation](value)
```

Do not call `getattr` directly on a privileged object just because the client supplies a method name. For example, `getattr(service, req.body.method)()` can expose a broader scope of behavior than permitted functions; an **allowlist is more meaningful** than trusting that a method name is a valid string.

## 7. When formulas are needed: define a restricted expression language

A product may need calculations like "10% discount," "8% tax," or "total after discount." That does not mean users must be allowed to write arbitrary JavaScript/Python.

Several options exist:

1. **Structured API**: fields `operation`, `left`, `right`, or a defined list of calculations.
2. **Very narrow Domain-Specific Language (DSL)**: only numbers and a set of operators `+`, `-`, `*`, `/`; no object access, function calls, imports, or side effects.
3. **Verified expression evaluator**: AST allowlist, depth/cost limits, data types, number magnitude bounds, and quotas.
4. **Arbitrary code in an external sandbox**: only when the product genuinely requires programmability.

### 7.1. JSON model instead of source code

```json
{
  "op": "multiply",
  "left": 25000,
  "right": 3
}
```

Build an evaluator supporting only a fixed set of operations:

```ts
import { z } from "zod";

const Calculation = z.object({
  op: z.enum(["add", "subtract", "multiply"]),
  left: z.number().finite().min(-1000000).max(1000000),
  right: z.number().finite().min(-1000000).max(1000000),
}).strict();

function evaluateCalculation(raw: unknown): number {
  const c = Calculation.parse(raw);

  let result: number;
  switch (c.op) {
    case "add":
      result = c.left + c.right;
      break;
    case "subtract":
      result = c.left - c.right;
      break;
    case "multiply":
      result = c.left * c.right;
      break;
  }

  if (!Number.isFinite(result) || Math.abs(result) > 1000000000) {
    throw new Error("Result outside allowed range");
  }
  return result;
}
```

This is not a JavaScript interpreter; it is a **business definition** consisting of three arithmetic operators. For financial data, use exact decimal types or integer currency units as required; the floating-point `number` arithmetic in the example is solely to illustrate code boundary protection.

### 7.2. AST allowlist if an expression string must be accepted

For a DSL with its own syntax, you must:

- Parse with a dedicated parser into an **Abstract Syntax Tree (AST)**.
- Accept only defined nodes: numeric literals, specific arithmetic operators, declared variables.
- Reject property access, imports, function calls, assignments, lambdas, object construction, or reflection if unneeded.
- Limit **input length, node count, depth, numeric values, operation count, and time**.
- Check result types and divide-by-zero/overflow errors.
- Never convert the AST back into JavaScript/Python source to call `eval`.

**An AST whitelist is only truly meaningful when the evaluator cannot invoke capabilities outside the defined language.** If the evaluator allows "calling functions by name" or "reading arbitrary properties," that opens a new path to code execution.

## 8. Templates and expression engines can become code execution venues

Many template engines use syntax for variables, loops, and simple logic. Some engines also allow calling functions, accessing objects, or extending via plugins.

Distinguish:

- **Fixed template + user data**: usually the right design if the engine is safely configured and output is encoded.
- **User-authored template source compiled/executed by backend**: can lead to **server-side template injection (SSTI)** or execution of out-of-policy logic.
- **Template output sent to the browser**: still requires **XSS** handling per HTML/JS/URL/CSS context.

Example—instead of letting users submit `templateSource` with arbitrary expressions:

```json
{
  "templateId": "invoice-summary",
  "invoiceId": "8f8a4fdc-12d9-46af-a8f7-08cb8dc43709"
}
```

The backend verifies the caller is authorized to view the invoice; selects `templateId` only from an allowlist of **server-published** templates, passes controlled data, and ensures proper output escaping.

**Do not automatically infer that a template engine that escapes HTML is free of SSTI.** HTML escaping protects rendering results in the browser; it does not restrict **compiling and executing template syntax** on the backend.

### "Expression" configurations can be programs

A field named `condition` or `rule` may look harmless, but if `evaluate(ruleText)` runs behind it with a sufficiently powerful language, it is a **code source**. Check the engine documentation: does it support function calls, reflection, method access, file/network extensions? What data is the expression allowed to manipulate? Is there a maximum computation cost?

**API field names do not determine risk.** What matters is which interpreter runs, what privileges it holds, and which syntax is allowed.


## 9. Dynamic module/plugin loading can also be code execution

Not every form of dynamic code execution is named `eval`. An application may load a module file based on a value from a request or configuration record.

### 9.1. Client-chosen module path

```js
// UNSAFE: module name can be controlled by the client.
const plugin = require(req.body.moduleName);
await plugin.run(req.body.options);
```

In Node.js CommonJS, `require` loads and evaluates a module according to path/package resolution rules. With ES modules, `import(specifier)` can also load/evaluate the code of the selected module.

**Dynamic import does not mean parsing a raw string as JavaScript source.** However, if the user can specify **which module** runs, they may trigger an out-of-scope module or pick a file in an uncontrolled location. This is a **code loading/execution** control path requiring its own policy.

### 9.2. Plugin registry design

```ts
type JobType = "thumbnail" | "metadata";

interface Job {
  assetId: string;
}

type Handler = (job: Job) => Promise<unknown>;

const HANDLERS: Record<JobType, Handler> = {
  thumbnail: runThumbnail,
  metadata: runMetadata,
};

async function dispatchJob(
  rawType: unknown,
  job: Job
): Promise<unknown> {
  if (rawType !== "thumbnail" && rawType !== "metadata") {
    throw new Error("Unsupported job type");
  }

  // Calls only two functions included in the application release.
  return HANDLERS[rawType](job);
}
```

In the example, `runThumbnail`/`runMetadata` are functions supplied by the application; `job.assetId` still needs schema validation and authorization. The registry restricts **selecting which code runs**, rather than automatically checking permissions on the asset.

If the system needs to load many plugins:

- Plugins must be **published from a trusted source**, with version/integrity checks and installer permissions controlled.
- Allow only plugin names in an approved registry; do not accept raw paths or package names outside the contract.
- Never fetch a plugin from a request-supplied URL and execute it.
- Verify plugin permissions and capabilities: files, network, credentials, databases, auxiliary systems.
- For third-party or not-fully-trusted plugins, consider running **out-of-process** with separate isolation.
- Check dependencies and updates as part of supply-chain security.

### 9.3. Python importlib or reflection

```python
# Inappropriate if module_name is raw input.
import importlib

module = importlib.import_module(module_name)
module.run(user_data)
```

Do not merely block the string `"os"` or a few module names. An **allowlist mapping from business task names to approved functions/modules** is easier to review and test.

Similarly, reflection enabling method calls by name does not mean an application should let clients pick any method. Method names from requests must go through an allowlist and corresponding execution permissions.

## 10. When user-supplied code must run: a real sandbox is required

Some products genuinely provide a **code playground**, notebook, automation script, or user-programmable extension environment. In those cases, "never accept source code" does not fit the functional requirement.

However, **user code must be treated as an active adversary**, and cannot be assumed safe merely because an API wrapper exists.

### 10.1. Why are in-interpreter sandboxes suspect?

Example:

```js
import vm from "node:vm";

// DO NOT use as a security boundary for adversarial JavaScript.
const context = vm.createContext({ x: 1 });
const value = vm.runInContext(userCode, context, {
  timeout: 1000
});
```

`vm` provides a mechanism for creating contexts/running scripts, but **is not considered an appropriate security sandbox for running untrusted code**. Timing out a single call also does not automatically stop all execution paths, asynchronous code, memory usage, or external resource usage.

Similarly, Python `eval` with empty `__builtins__`, incomplete custom AST-filtering libraries, or "sandboxes" that only strip keywords with regexes **are unreliable when defending against code intentionally attempting privilege escalation**.

### 10.2. Reference isolation architecture

```mermaid
flowchart TD
    A["Client submits script"] --> B["Authentication + job authorization"]
    B --> C["Input limit + quota + store artifact"]
    C --> D["Queue with job identity"]
    D --> E["Isolated sandbox worker"]
    E --> F["CPU/RAM/time/process limits"]
    E --> G["Filesystem contains only granted data"]
    E --> H["Network off by default / allowlist"]
    E --> I["Contains no application secrets"]
    E --> J["Runs as least-privilege user"]
    F --> K["Collect bounded-size output"]
    G --> K
    H --> K
    I --> K
    J --> K
    K --> L["Validate result + store metadata"]
    L --> M["Return output per user permissions"]
```

Measures to evaluate:

| Layer | Protection | Limits to check |
|---|---|---|
| **Process/container/VM isolation** | Separates user code from main process | Not every container is by default an adversarial-code sandbox. |
| **Filesystem isolation** | Read/write only granted data | Do not mount source code, credentials, or host filesystem unnecessarily. |
| **Network policy** | Mitigates SSRF, network scanning, data exfiltration | Control DNS, metadata endpoints, egress, and actual connectivity rights. |
| **OS identity/privileges** | Reduces ability to alter the system | Do not run as root/Administrator; drop capabilities. |
| **Resource quota** | Restricts CPU, RAM, disk, I/O, process count | Timeout alone is insufficient against memory exhaustion/fork bombs. |
| **Output quota** | Limits stdout/stderr/artifacts | Prevents unbounded output or oversized files. |
| **Job identity/audit** | Tracks who ran code, input/version/policy | Do not log source containing secrets or unnecessary sensitive data. |
| **Lifecycle cleanup** | Cleans sandbox/processes/files after job | Prevents data leaks across runs and lingering processes. |

A **sandbox** is only trustworthy when it has a threat model, specific isolation configuration, hardening, and testing for the exact OS/runtime deployed.

### 10.3. Separating code execution from the main application

Do not run user code in the same process holding **database credentials, session signing keys, or API tokens**. These values should not exist in sandbox env, mounts, memory, or files. The code-execution worker should receive the **minimum necessary data** and return results over an authenticated channel, without deciding sensitive data queries on behalf of the main API.

If users are granted the ability to call certain APIs, issue **narrowly scoped, short-lived capability tokens** and check permissions per request. Tokens must not automatically allow reading all records in the same tenant or performing administrative actions.

### 10.4. "Running scripts in a child process" is not enough

Spawning a separate process does not equal isolation if:

- The child process runs under the **same broad-privilege account**.
- It inherits all environment secrets.
- It can open files/ports/DBs of the main application.
- It has arbitrary network egress.
- It can spawn unlimited child processes or write excessive disk data.
- Temporary files are shared across multiple tenants.

Thus, process APIs that separate executables help reduce **OS shell injection**, but running **user code** also requires a **sandbox and capability policy**.

## 11. Stored input can also become code: second-order injection

An application may allow users to save a "formula" or "rule" into a database. Hours later, a worker loads and executes it.

```js
// UNSAFE: rule was previously saved by a user.
const savedRule = await rules.findById(ruleId);
const check = new Function(
  "record",
  "return " + savedRule.expression
);

if (check(currentRecord)) {
  // ...
}
```

Even though `savedRule.expression` comes from an internal database, its **original source** could be a user, webhook, partner, or another system. When the worker concatenates and compiles the expression into JavaScript, that creates a **second-order code injection** risk: input entered earlier only turns into code at a later stage.

### Designing structured saved rules

Instead of storing raw source code:

```json
{
  "name": "High-value order",
  "field": "totalCents",
  "operator": "gte",
  "threshold": 1000000
}
```

The backend must:

1. Re-validate the saved configuration at **runtime**, even if the record was validated at save time.
2. Use a versioned schema and a migration strategy for older records.
3. Permit only business-appropriate fields/operators (e.g., `totalCents` + `gte`).
4. Verify the permissions of the **triggering actor**, the saved rule owner, and the resource being processed.
5. Select a condition handler **already written in code**; do not concatenate saved rule text into `eval`.
6. Check record counts, quotas, side effects, and auditing.

The same principle applies to data fetched from configuration files, CI artifacts, queues, spreadsheets, documents, and AI results: **"already stored" does not mean "authorized for execution."**

### Storing genuine code as an artifact

For a code playground product, source code may be stored as a **data artifact** to later run in an authorized sandbox. However, storing source must include owner information, version, hash/integrity, policy, limits, and auditing. Never automatically turn text stored in a database into a **backend-privileged module**.

## 12. Mistakes that cause code injection to be missed

### 12.1. "Just block a few keywords"

Blocklisting strings like `import`, `require`, `process`, or module names does not guarantee preventing code execution. Programming languages have many equivalent expressions, encodings, indirect APIs, and differing environments. If running code is unnecessary, **remove the sink** rather than trying to regex-filter a Turing-complete language.

### 12.2. "Base64 or JSON.stringify makes code safe"

Base64 only changes representation. If code decodes and calls `eval`, the risk returns. `JSON.stringify` represents JSON data, but if a later step extracts the text and feeds it into a script engine, the boundary is still crossed.

### 12.3. "Using try/catch is enough"

`try/catch` only handles catchable errors; it does not prevent side effects that have already occurred, nor does it revoke credentials, delete written files, or undo sent network requests.

### 12.4. "TypeScript types ensure a value cannot be code"

TypeScript type assertions do not validate runtime input. A field `operation as SafeOperation` can still hold an arbitrary string from the network. Runtime schemas and allowlists are needed at the boundary.

### 12.5. "No shell, therefore no code injection"

A process might not invoke a shell yet still be an **interpreter** invoked with client-supplied source/scripts. Separating argv prevents direct shell parsing, but does not prevent Python/Node/PowerShell/engines from being told to run code.

### 12.6. "Clients can pick method names because they are just strings"

Function, module, template, or plugin names are **behavior selectors**, not inert data. An enum/registry is needed; for privileged actions, check authorization per operation.

### 12.7. "Templates are HTML-escaped so they cannot run code"

HTML output encoding does not protect against an engine **compiling template source**. SSTI and XSS are two risks requiring independent controls.

### 12.8. "Only computing arithmetic expressions so eval is fine"

Even an apparently simple arithmetic expression can contain other constructs when fed to a full language. Use a narrow arithmetic parser/DSL, AST allowlist, and cost bounds; do not expose runtime execution privileges.

### 12.9. "Running in Docker is an absolute sandbox"

Containers may still have host mounts, networking, root privileges, capabilities, or secrets. When the threat model includes **deliberately malicious code**, isolation must be designed and tested, not assumed from the container label.

### 12.10. "No response means no consequences"

Executed code can produce side effects: altering data, sending requests, writing files, or creating jobs. Testing must observe **system behavior**, not only HTTP status or body.

## 13. Combining code injection defense with authorization and resource controls

Every dynamic operation must have four independent layers:

**(1) Input contract.** Define fields and data types, enums, lengths, nested structures, and item counts. Do not accept a `source` field simply because the product calls it a "rule."

**(2) Execution structure.** Server-defined handlers; no source code concatenation. For a DSL, use a narrow grammar, node/depth limits, and no out-of-policy capabilities.

**(3) Authorization.** Is the caller permitted to use that operation? Are they permitted to access the specified tenant/owner's resource? If a user provides another object's ID, the code must not bypass permissions merely because the expression is valid.

**(4) Resources and side effects.** Limit time, CPU/RAM, request counts, job counts, output, disk, network, and transactions. Verify results and roll back/clean up when needed.

### A valid expression can still cause DoS

A DSL without I/O can still allow operations requiring excessive CPU, recursion, or very deep expressions; for example, computing huge numbers, large loop counts, or combining large lists.

If using an AST evaluator, check **cost before/during evaluation**, not only node types. With an arbitrary-code sandbox, enforce OS-level quotas and total time/work limits.

### A valid operation can still violate authorization

```json
{
  "operation": "export_orders",
  "tenantId": "tenant-other"
}
```

Even when `export_orders` is allowlisted, the backend must derive tenant scope from verified identity or verify cross-tenant permissions. **Operation allowlisting does not replace data authorization.**

## 14. Practical scenario: order approval rule engine

A system lets managers create order-filtering rules and currently does:

```js
// UNSAFE: free-form user-saved expression.
const predicate = new Function(
  "order",
  "return (" + savedRule.code + ")"
);

const selected = orders.filter(predicate);
```

### Actual requirements

Managers only need rules for:

- `totalCents` or `status` fields.
- Comparing total amount against a threshold.
- Checking whether status is `paid` or `pending`.
- Applying only to orders within a tenant the manager is authorized for.
- No reading of filesystem, other DBs, or making network calls.

### Step 1. Design the rule schema

```json
{
  "type": "amount_at_least",
  "thresholdCents": 1000000
}
```

### Step 2. Translate the rule into data operations

```ts
import { z } from "zod";

const Rule = z.discriminatedUnion("type", [
  z.object({
    type: z.literal("amount_at_least"),
    thresholdCents: z.number().int().min(0).max(1000000000),
  }).strict(),
  z.object({
    type: z.literal("status_is"),
    status: z.enum(["paid", "pending"]),
  }).strict(),
]);

type Order = {
  tenantId: string;
  totalCents: number;
  status: "paid" | "pending" | "cancelled";
};

function matchesRule(
  rawRule: unknown,
  order: Order,
  verifiedTenantId: string
): boolean {
  const rule = Rule.parse(rawRule);

  if (order.tenantId !== verifiedTenantId) {
    return false;
  }

  switch (rule.type) {
    case "amount_at_least":
      return order.totalCents >= rule.thresholdCents;
    case "status_is":
      return order.status === rule.status;
  }
}
```

In the illustrative code, `verifiedTenantId` must come from an authenticated server context. The application must also check **permission to execute the rule and permission to read each order**; a simple tenant comparison is not enough for every permission model.

If data volume is large, translate the rule into a **parameterized database query** rather than loading all orders into memory to filter. The query builder must be server-controlled; avoid turning rule JSON into raw SQL/NoSQL filters without an allowlist.

### Step 3. Control stored data

Saved rules must have owner, tenant, schema version, and auditing; before reuse, validate contents against the current schema. If a user's permissions have been revoked, **old rules must not continue running with old privileges**.

## 15. Dynamic code execution test matrix

| Test group | Input or scenario | Expected |
|---|---|---|
| Select valid operation | `upper`, `lower`, `trim` | Calls only the defined server handler. |
| Unknown operation | Method/module name outside registry | Rejected, no dynamic invocation. |
| Raw code field | Body has `script`, `source`, or `transformCode` | Never passed to eval/Function/exec. |
| Wrong JSON type | Object/array instead of scalar | Runtime schema rejects. |
| Extra schema field | Added `adminAction` field | Does not affect executed operation. |
| Values with quotes/parentheses | Text containing `'`, `"`, `()` | Processed as data, does not alter executed code. |
| Code-like string | String containing expressions/function calls | Remains text, no side effects. |
| Dynamic module | Client proposes package or path | Does not load modules outside allowlist. |
| Arbitrary template | Client submits template source | Not compiled in privileged backend. |
| Old saved rule | Expression previously stored in DB | Revalidated, does not eval raw source. |
| Cross-tenant | Rule/asset belonging to another tenant | Cannot view/modify unauthorized data. |
| Changed permissions | Owner loses permission to run rule | Worker refuses execution at runtime. |
| Complex expression | Deep AST, huge numbers, many operations | Node/depth/CPU/time limits take effect. |
| Infinite loop | User code intentionally fails to terminate | Sandbox times out/hits quota and cleans up. |
| File/network access | User code attempts out-of-scope resource access | Sandbox/capability policy denies. |
| Environment secrets | Sandbox runs without main credentials | Cannot read secrets because none are supplied. |
| Large output | Code produces oversized stdout/artifacts | Output cap, quota, and cleanup enforced. |
| Side effects | Script/handler fails mid-way | Does not leave inconsistent state or unauthorized changes. |
| Concurrent jobs | Many jobs simultaneously | Queues and resource limits apply. |
| Error handling | Syntax error or runtime failure | Does not leak stack trace/secrets, does not silently report success. |
| Downstream output | Result passed to HTML/SQL/AI | Uses output encoding/binding and permissions for the new sink. |

### Integration testing: verifying the full flow

1. Send requests through the real HTTP parser, including wrong types, duplicate keys, unknown fields, and large bodies.
2. Instrument the **code-execution sinks** in use; confirm input never enters `eval`/`Function`/`exec` or an arbitrary compiler.
3. For registries/DSLs, confirm only allowed handlers and nodes are selected.
4. Use data from at least two tenants; test permissions of the rule creator, triggering actor, and processed resources.
5. For sandboxes, test file/network/credential access, timeouts, CPU/RAM/disk quotas, concurrent jobs, and process cleanup.
6. Check side effects in the DB, filesystem, event queues, and logs; do not rely solely on HTTP responses.
7. Never run impactful test payloads in production; use an isolated environment and fake data.
8. Do not log sources containing secrets, personal input, tokens, or full sandbox output unless permitted.

### Testing key invariants

For the same valid `operation`, changing `value` must not change **which function is called**. For the same DSL rule type, changing `thresholdCents` must not introduce AST nodes outside the grammar. For a code playground, the same user script must not gain extra privileges **merely by using different inputs or running in a different sandbox session**.

## 16. Code review checklist

- [ ] Inventoried all code-execution sinks: `eval`, `new Function`, Python `eval`/`exec`, template/script engines, module loaders, reflection, interpreter subprocesses.
- [ ] Distinguished data from code and identified untrusted sources, including config/rules stored in the DB.
- [ ] `eval` is not used to parse JSON or config; a data parser with runtime schema is used.
- [ ] When only selecting functionality, an enum/registry/allowlist is used instead of arbitrary source code/method names.
- [ ] When formulas are needed, a narrow DSL, AST allowlist, type checking, node count, depth, and cost checks are defined.
- [ ] Regexes/blacklists, Base64, `try/catch`, or "empty scope" are not used as a sandbox.
- [ ] Node.js `vm` or built-in-restricted Python `eval` are not treated as security boundaries for adversarial code.
- [ ] Module names, plugin paths, and functions are controlled from a trusted release registry; dependencies/integrity are managed.
- [ ] Template sources and expression engines have dedicated policies; HTML output encoding does not replace SSTI protection.
- [ ] If user code must run, the sandbox runs **outside the main process** with filesystem/network isolation, least privilege, and no secrets.
- [ ] CPU/RAM/disk/process/output quotas, timeouts, concurrency limits, and lifecycle cleanup exist.
- [ ] User authentication and operation, tenant, owner, and resource authorization are checked independently of validation.
- [ ] Saved rules/config are revalidated at runtime and do not automatically become trusted code.
- [ ] Output from dynamic execution is verified, bounded, and sink-protected when passed to SQL, HTML, templates, or AI.
- [ ] Tests cover code-like inputs, invalid fields, unknown modules, cross-tenant permissions, side effects, resource exhaustion, and sandbox escape policy.
- [ ] Monitoring and auditing store sufficient metadata for investigation without leaking secrets or sensitive data.

## Takeaways

**Dynamic code execution becomes code injection when untrusted data is passed into an interpreter/compiler as executable code.** The strongest defense for business APIs is to **eliminate dynamic code execution from input**, replacing it with JSON/schemas, enums, registries, or a restricted DSL. When a product genuinely requires user code, run it in an **isolated environment with restricted privileges and resources**, rather than relying on blocklisted `eval` or an in-interpreter sandbox. Always verify operation permissions, treat stored data as untrusted on reuse, and inspect outputs/side effects for downstream contexts.
