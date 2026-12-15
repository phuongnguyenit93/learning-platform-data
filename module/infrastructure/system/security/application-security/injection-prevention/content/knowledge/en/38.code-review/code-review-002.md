# Find eval API: finding dynamic evaluation and execution points in code review

## 1. What does “Find eval API” mean?

In security code review, **Find eval API** is the practice of actively locating every place where a program can **interpret data as controllable or executable syntax**: JavaScript/Python code, expressions evaluated at runtime, command shells, template sources, query languages, or a tool that accepts operations and arguments with command-like semantics.

The name `eval` is a famous example, but **it is not the only criterion**. An application may never call `eval()` and still suffer injection if it concatenates input into `new Function(...)`, a shell, a template compiler, or a dynamic query builder. Conversely, an `eval` call receiving a literal expression controlled by code carries a different risk level than one receiving a raw request body.

JavaScript example:

~~~javascript
// DANGEROUS: external string is interpreted as JavaScript source.
const expression = request.body.expression;
const value = eval(expression);
~~~

Business-logic alternative:

~~~javascript
// Only allow a set of operations meaningful to the product.
const OPERATIONS = Object.freeze({
  add: (a, b) => a + b,
  subtract: (a, b) => a - b,
  multiply: (a, b) => a * b,
});

function calculate(input) {
  if (!input || typeof input !== "object" ||
      Array.isArray(input) ||
      !Object.hasOwn(OPERATIONS, input.operation)) {
    throw new Error("INVALID_OPERATION");
  }
  if (typeof input.a !== "number" ||
      typeof input.b !== "number" ||
      !Number.isFinite(input.a) ||
      !Number.isFinite(input.b)) {
    throw new Error("INVALID_NUMBER");
  }

  return OPERATIONS[input.operation](input.a, input.b);
}
~~~

This is an **operation allowlist**, not a general programming language evaluator. It does not let the client write arbitrary expressions or pick arbitrary functions/classes/modules.

The lesson **“Find eval API”** belongs to the **“Code review”** chapter of the `SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION` module. The module scope covers injection when untrusted data is interpreted as commands, queries, or executable syntax — SQL/NoSQL, OS command, LDAP, XPath, template, XSS, and prompt injection — along with parameterization, output encoding, testing, and context-specific defense. For this lesson, the focus is on **identifying execution/interpretation sinks and tracing the data path back to its source**, so reviewers do not miss eval hidden behind wrappers or libraries.

### Learning objectives

1. Explain **source → transform → sink** in taint/data-flow review.
2. Locate literal eval APIs, eval-like APIs, and wrappers that hide execution capabilities.
3. Distinguish **execution, expression evaluation, parsing, and serialization**.
4. Build an inventory for JavaScript/TypeScript, Python, Java, .NET, shell, templates, and executable query DSLs.
5. Systematically apply text search, AST/call graph, SAST/Semgrep/CodeQL, and testing.
6. Verify whether external data reaches the sink rather than merely grepping function names.
7. Distinguish severity from exploitability, false positives, authorization, sandboxing, and runtime privileges.
8. Refactor into typed operations, bounded expression grammars, parameterization, safe templates, and command argv.
9. Check injection from stored data, queues, webhooks, plugin configs, and LLM-generated tool calls.
10. Write reproducible review evidence and negative tests proving input is rejected **before privileged side effects**.

## 2. Core model: source, transform, sink

~~~mermaid
flowchart TD
    A["HTTP / Queue / File / DB / Plugin / LLM"] --> B["Untrusted input"]
    B --> C["Decode / Transform / Compose / Store"]
    C --> D{"Produces executable syntax?"}
    D -->|Yes| E["eval / Function / command / template / query"]
    D -->|No| F["Typed value / literal data"]
    E --> G["Process / DB / browser privileges"]
    G --> H["Files / network / secrets / data mutation"]
    I["Reviewer"] -. "Trace data flow backwards" .-> E
    I -. "Locate trust boundary" .-> B
    I -. "Verify controls" .-> D
~~~

- **Source:** data that an attacker or lower-privileged actor can control, directly or indirectly.
- **Transform:** parsing, decoding, trimming, concatenating, template interpolation, reading from database/cache, mapping into objects, base64 decoding, building an AST.
- **Sink:** an API that turns input into syntax or execution decisions: `eval`, `exec`, `Function`, `subprocess(..., shell=True)`, dynamic template compilation, unsafe queries/filters, or runtime loaders.
- **Trust boundary:** the point where data stops being treated as data and becomes code/query/command or crosses into higher resource privileges.
- **Control:** layers that separate data from syntax: typed schemas, allowlists, parameter binding, sandboxes, output encoding, authorization, and resource limits.

### 2.1. Evaluate data flow, not just keyword matching

An `eval(expression)` call might receive:

- A literal string deployed with the program.
- Contents of a config file editable only by admins.
- A request query/body value.
- A database field previously stored by a user.
- Data proposed by an LLM or plugin.
- A value pulled from an internal message queue published by multiple producers.

Risk varies according to **controllability, runtime privileges, syntax constraints, and time of use**.

### 2.2. There is no “universal sanitize” function

HTML encoding does not prevent JS eval; SQL escaping is unsafe for shell; JSON serialization does not make a string safe inside `new Function`. Reviewers must verify **the target language**, binding mechanisms, and business policies.

## 3. Why is eval an especially dangerous point?

`eval` or an equivalent API can execute strings as a program **in an environment with the process's privileges** or a separately granted environment. If data can control the program, input is no longer a “value” and can:

1. Read/modify state beyond the endpoint's intended purpose.
2. Invoke APIs/files/network with runtime privileges.
3. Bypass field-level checks when code constructs new logic dynamically.
4. Cause CPU/memory exhaustion via loops or expensive expressions.
5. Produce silently wrong results without throwing exceptions.
6. Cross a trust boundary when a stored value is executed in another task.

However, **the exact severity must be based on the runtime**. `eval` in a browser is constrained by origin/CSP and context permissions; `eval` in a server process may carry broader privileges. A sandbox can reduce privileges but also has limitations, so one should not assume “sandboxed means safe”.

### 3.1. Input validation does not replace removing eval

A regex blocking `import`, `process`, or `;` does not turn a full programming language into a safe DSL. Usually the best option is **not needing eval**; if business requirements genuinely allow writing expressions, use a **parser/AST with a restricted grammar and an evaluator supporting only permitted operations**.

### 3.2. Legitimate eval may exist, but still requires review

An internal build tool executing trusted source from a repository has a different threat model than a public API accepting user expressions. You still need to establish provenance, CI secrets access, plugin dependencies, and whether attackers can modify sources/triggers. Reviewers should not assign the same severity to every occurrence.

## 4. Desired review output

A good review does not stop at “found 12 eval sites”. For each candidate, record:

| Field | Question |
| --- | --- |
| Location | File, function, line, module, version |
| API/sink | Which function actually interprets syntax? |
| Input expression | Where does the argument/AST/command come from? |
| Sources | Which actor controls each part? |
| Data flow | Is there decode/concat/wrapper call/DB/queue? |
| Grammar | JavaScript, Python, SQL, shell, template, EL...? |
| Controls | Fixed allowlist, binding, parser/sandbox, validation? |
| Authority | OS/DB/browser/service/tenant privileges of the sink? |
| Reachability | Which endpoint/job/feature flag calls it? |
| Side effects | File/network/DB/secret/CPU/resource mutations? |
| Evidence | Code path, unit/integration test, actual configuration |
| Recommendation | Remove, replace, restrict, test, monitor |
| Confidence | Confirmed, likely, needs runtime verification |
| Owner/status | Who fixes it, why risk is accepted? |

**Do not automatically conclude “RCE” just from seeing the function name `eval`.** You need proof or clear grounds regarding **untrusted flow and runtime privileges**. If evidence is incomplete, record the confidence level and continue verifying.

## 5. Bidirectional review workflow

There are two discovery approaches:

**Sink-first:** start from a list of dangerous APIs → find references/wrappers → trace arguments back to sources. Fast for auditing large codebases.

**Source-first:** start from entrypoints accepting external data → follow data flow to code execution/templating/SQL/OS. Catches wrappers and APIs absent from keyword lists.

~~~mermaid
flowchart LR
    S["Untrusted source"] --> P["Parse/normalize"]
    P --> W["Wrapper/service"]
    W --> X["Eval-like sink"]
    R["Search API names"] -.-> X
    R -. "Trace backwards" .-> W
    Q["Review entrypoints"] -.-> S
    Q -. "Trace forwards" .-> P
    X --> D["Triage + reproduce safely"]
    D --> F["Fix + test + owner"]
~~~

### 5.1. Combining approaches to reduce misses

- Search directly for `eval`/`exec`/`Function` in code.
- Search for wrappers named `evaluate`, `runScript`, `renderTemplate`, `executeExpression`.
- Search for places accepting fields like `expression`, `formula`, `script`, `filter`, `command`, `template`, `rule`, `plugin`.
- Inspect paths where input is stored in the DB or published to a queue before later use.
- Inspect scripts/config/CI workflows, not just HTTP controllers.

### 5.2. Do not stop at “no eval() found”

Equivalent APIs or libraries may exist that directly execute DSLs/commands. The review must cover **the languages and execution layers** the application actually uses.

## 6. Step 1 — Inventory entrypoints and boundaries

Untrusted data sources:

| Source | Example | Possible path to sink |
| --- | --- | --- |
| HTTP body/query | `expression`, `filter`, `sort` | Controller → evaluator |
| HTTP headers/cookies | Locale, template selector | Middleware → dynamic renderer |
| File upload | Script/CSV/XML/SVG | Import → compiler/renderer |
| Message queue | Job type, handler name | Worker → dispatcher |
| Webhook | Event payload | Integration → action runner |
| Database | User-stored formulas/rules | Scheduled task → eval |
| External API | Plugin config, JSON rules | Adapter → expression engine |
| Cache/search index | Serialized filter objects | Consumer → query |
| LLM output | Tool name/args, generated code | Agent → tool executor |
| Admin UI | Custom rule/automation | DB → privileged batch job |
| CLI/environment | Task arguments, env vars | Startup/script → shell |
| Build/deploy | CI variables, PR content | Build script → process |

### 6.1. Admin input still requires authorization and limits

An `admin` of **tenant A** is not necessarily entitled to run code with host privileges serving all tenants. A feature “letting users write JavaScript formulas” is a dedicated **code execution platform** with its own threat model, isolation, and resource limits, not just a form field.

### 6.2. Stored input can become delayed injection

Input from an API saved as text today may be interpreted next week when a job runs. Find both the **write** path and the **read/use** path, evaluating who can modify the content at save time and what privileges the consumer has at use time.

## 7. Step 2 — Rapid search with text matching

A text search pass is a **starting point**, not a final security result. With ripgrep, the following example commands are **for reviewers running inside an authorized repository**, without executing the found content:

~~~bash
# Search for direct JavaScript/Python calls in code text.
rg -n --hidden -g '!node_modules' -g '!vendor' \
  -g '!dist' -g '!build' \
  '\b(eval|exec|compile)\s*\(' .

# Search for prominent dynamic APIs.
rg -n --hidden -g '!node_modules' -g '!dist' \
  '(new\s+Function\s*\(|vm\.runIn|execScript\s*\(|setTimeout\s*\()' .

# Search for wrapper/field names that may need data-flow tracing.
rg -n --hidden -g '!node_modules' \
  '(evaluate|executeExpression|runScript|dynamicTemplate|ruleText|scriptBody)' .
~~~

These commands can yield many false positives or miss aliases, multiline calls, and dynamic property access. `rg` is **lexical search**, not an AST/dataflow engine.

### 7.1. Do not blindly exclude libraries/build paths

Skipping `node_modules` helps quickly scan first-party code, but dependencies/build scripts may contain execution points needing inspection when the threat model includes supply chain risks. You can run a **separate review pass** for dependency APIs and generated output running in production.

### 7.2. Check search scope

Search across all extensions and languages in use: `.js`, `.ts`, `.py`, `.java`, `.cs`, `.go`, shell scripts, templates, CI YAML, SQL/query builders, and frontend/bundler configuration. Do not assume the repository uses only one runtime.

### 7.3. Search hits are not findings yet

An `eval` inside documentation, a test fixture, dead code, or a string comment is not enough to conclude. Turn search results into a **candidate list**, then verify the call graph, actual arguments, and entrypoint reachability.

## 8. Step 3 — Searching via AST and SAST

Lexical search can miss:

~~~javascript
const execute = globalThis["ev" + "al"];
execute(source);
~~~

This example illustrates how code can hide an API name; **it is not code to be used**. Lexical search can also false-positive on a legitimate `evaluate` name that does not execute syntax.

### 8.1. When is AST needed?

AST tools distinguish:

- Whether `eval(value)` is a real **CallExpression** or merely inside a comment.
- Whether `const eval = safeFunction` is a shadowed identifier or global eval.
- Whether `obj.eval(value)` is a library method, not necessarily global eval.
- Whether `new Function(code)` is a constructor, possibly with multiline arguments.
- Whether `setTimeout(code)` uses a callback function or a string source.
- Whether importing/aliasing `exec` from `child_process` differs from a custom helper's `exec`.

### 8.2. When is taint analysis needed?

Static analysis needs to know if data from `req.body.expression` passes through `JSON.parse`, mapping, DB lookup, or a helper before entering `new Function`. **AST patterns alone** only reveal the sink; **taint tracking** helps prove source-to-sink flow.

### 8.3. Do not trust SAST blindly

Framework polymorphism, reflection, dynamic imports, external services, and runtime-generated code can cause SAST to miss issues or report false alarms. Reviewers must cross-check reality and record assumptions about unknown code paths.

## 9. Step 4 — Classifying sinks by target language

Not every `execute(...)` should be treated as the same risk class.

| Sink class | Examples | Primary defense |
| --- | --- | --- |
| Runtime code eval | JS `eval`, `Function`; Python `eval/exec` | Remove eval, restrict DSL, isolate if strictly needed |
| Script/VM evaluation | Node `vm`, embedded scripting engine | Do not rely on default sandbox; isolate/quotas |
| Shell commands | `sh -c`, `child_process.exec`, Python `shell=True` | No shell; fixed executable + argv |
| Argument interpreter | `subprocess(argv)` with option-like input | Fixed flags, `--` when supported, tool-specific validation |
| Template source | `render_template_string`, dynamic compiler | Trusted template, untrusted data as variables only |
| Expression/EL | SpEL, OGNL, MVEL, JEXL, scripting engines | Restricted grammar, allowlist properties/functions |
| Query language | Dynamic SQL/NoSQL/LDAP/XPath | Parameter/binding, typed structure, context escaping |
| Browser source/DOM | `innerHTML`, inline handlers, JS URLs | Contextual encoding/safe DOM APIs |
| Dynamic loading | `import()`, reflection, `Class.forName` | Allowlist module/class names and permissions |
| Deserialization | Pickle, unsafe YAML, Java native objects | Data-only format, type allowlist |
| Agent/tool execution | LLM-generated code/commands | Typed tools, authorization, approval, isolation |

### 9.1. Some sinks do not execute “general-purpose code”

SQL, XPath, LDAP, regex, or templates are **specialized languages**; they can alter queries or cause CPU exhaustion rather than necessarily allowing OS calls. Report impact **according to actual capabilities**, without slapping a blanket RCE label on every query injection.

### 9.2. Some APIs sound like eval but are harmless

`evaluatePriceRule` might just be a function taking an enum/number; `db.execute` might take a fixed parameterized query. Review must read the arguments and implementation before classifying.

## 10. Step 5 — Questions to ask when a call is found

For each candidate, the reviewer should briefly note:

1. **Who controls the data?** Anonymous user, tenant admin, internal operator, job queue, LLM?
2. **Can they control syntax?** Whole program, expression fragment, string literal, field name, or scalar value?
3. **Does data go through transforms?** URL-decode, deserialize, base64, template render, concatenate, DB?
4. **What API is the actual sink?** Global eval, function wrapper, shell, language engine, DB syntax?
5. **Is data separated from grammar?** Parameter binding, AST allowlist, argv, trusted template?
6. **Are there bypass paths?** Unknown fields, dynamic class names, nested objects, fallback handlers?
7. **What are the sink's privileges?** Process user, filesystem, network, secrets, DB role, tenant?
8. **Is there authorization before privileged operations?**
9. **Are there resource limits?** CPU, memory, nesting, output, timeouts, concurrency?
10. **Does the result flow to another output sink?** HTML, log, CSV, prompt, redirect?
11. **Does the feature need executable syntax?** Can it be replaced by typed operations?
12. **Are there tests verifying controls at actual runtime?**

Only after answering these questions is there sufficient basis to propose changes.

## 11. JavaScript/TypeScript: APIs to search for first

This table is a **suggested review list**, not a conclusion that every occurrence is exploitable.

| API/pattern | Potential danger | Review question |
| --- | --- | --- |
| `eval(source)` | Evaluates JavaScript source | Can `source` be controlled? |
| `(0, eval)(source)` / alias | Indirect eval | Which lexical/global scope is used? |
| `new Function(args..., body)` | Compiles source into function | Where do `body`/args come from? |
| `Function(source)` | Similar constructor | Is code string controlled? |
| `AsyncFunction`, `GeneratorFunction` | Constructors for corresponding functions | Built from source strings? |
| `setTimeout("code", delay)` | String timer may be evaluated as code in some runtimes | Is callback a function or string? |
| `setInterval("code", delay)` | Repeatedly executes string source | Is string form used? |
| `vm.runInThisContext(source)` | Runs code in Node VM | Source/provenance/permissions? |
| `vm.runInNewContext(source, sandbox)` | Runs code in context | Is VM treated as a security boundary? |
| `vm.Script(source)` | Compiles code | Are resources/references bounded? |
| `child_process.exec(command)` | Uses shell to interpret command | Is input concatenated into command string? |
| `child_process.execFile(file,args)` | Invokes process directly | Exe/argv/option injection? |
| `innerHTML` / `outerHTML` | Parses HTML into DOM | Is data rendered as markup? |
| `insertAdjacentHTML` | Parses HTML fragment | Is there sanitizer/Trusted Types? |
| `document.write` | HTML source parsing | Accepts external data? |
| `import(specifier)` | Dynamic module loading | Does specifier only pick trusted modules? |
| `require(dynamicName)` | Dynamic module selection | Is there a package/module allowlist? |

**Distinction:** `child_process.execFile` with a fixed executable and separate argv is **not equivalent** to `exec` via a shell. It still needs option/path and permission checks, but the shell grammar risk is different.

### 11.1. Language behavior varies by runtime

JavaScript in browsers, Node.js, Electron, Deno, and serverless runtimes has different APIs and permissions. String-form `setTimeout` has support differences across environments; verify the API on the actual runtime rather than assuming browser parity.

### 11.2. Search for aliases as well

~~~javascript
// Can hide the call site from simple grep.
const makeFn = Function;
const handler = makeFn(untrustedSource);

// Another wrapper:
function compileRule(text) {
  return new Function("context", text);
}
~~~

Search for `compileRule`/`makeFn` or use call graph/AST after finding the sink. A component calling a wrapper without containing `eval` still needs inspection.

## 12. JavaScript: tracing request → Function flow

Backend anti-pattern:

~~~javascript
function runFormula(req) {
  const formula = req.body.formula;
  const evaluate = new Function("amount", "return " + formula);
  return evaluate(req.body.amount);
}
~~~

There are two sources: `formula` and `amount`. The primary risk lies in `formula` being concatenated into **JavaScript source**, rather than the scalar amount itself. Checking `formula.length` or blacklisting a few characters does not turn it into a safe grammar.

### 12.1. Replacing with allowlisted operations

~~~javascript
const ALLOWED = Object.freeze({
  sum: (a, b) => a + b,
  difference: (a, b) => a - b,
  product: (a, b) => a * b,
});

function evaluateBusinessOperation(raw) {
  if (!raw || typeof raw !== "object" ||
      Array.isArray(raw) ||
      Object.keys(raw).some(
        k => !["operation", "a", "b"].includes(k)
      )) {
    throw new Error("INVALID_OBJECT");
  }

  if (!Object.hasOwn(ALLOWED, raw.operation)) {
    throw new Error("INVALID_OPERATION");
  }

  const a = raw.a, b = raw.b;
  if (typeof a !== "number" || typeof b !== "number" ||
      !Number.isFinite(a) || !Number.isFinite(b)) {
    throw new Error("INVALID_NUMBER");
  }

  return ALLOWED[raw.operation](a, b);
}
~~~

Operation names are data used to look up a **server-owned** table. There is no ability to select arbitrary JavaScript syntax, constructors, or object properties outside the table.

### 12.2. Data should pass through a schema

A function table does not replace limiting numeric precision, ranges, quotas, and verifying whether the actor is permitted to perform the operation. If input contains an unknown `tenant_id`, do not forward raw fields into the domain model.

### 12.3. Do not build an evaluator using a regex blacklist

JavaScript grammar has many representations and complex parsing rules. If the requirement is genuinely arithmetic expressions like `a*(b+2)`, use a dedicated parser/AST instead of banning a few tokens and calling `new Function`.

## 13. Node.js VM and “sandboxes” are not safe by default

Node.js provides `vm` to compile/run source in contexts; this is a useful API for tooling, but **should not be assumed to be a security boundary capable of safely running attacker code**.

~~~javascript
// ANTI-PATTERN with untrusted source:
import vm from "node:vm";

const output = vm.runInNewContext(untrustedSource, {
  data: trustedData,
});
~~~

Review questions:

- Can `untrustedSource` come from public requests or tenant admins?
- Does the sandbox expose objects/functions referencing host state?
- Can the source invoke timers/network/filesystem via provided objects?
- Are CPU, memory, recursion, output size, and async work bounded?
- Is there an adequate timeout to stop asynchronous work?
- Is there a trust boundary between tenants?
- Are other runtime/module APIs implicitly exposed through a plugin loader?

### 13.1. Timeout is not proof of isolation

A timeout option on a VM call may not cover all async operations, process-level resource exhaustion, or side effects that have already occurred. Do not promise that a generic JS sandbox completely solves arbitrary code execution.

### 13.2. If the product genuinely executes user code

You need proper **process/container/VM isolation** architecture, least-privilege identity, no mounted secrets, network egress deny, memory/CPU/time quotas, ephemeral filesystem, job concurrency caps, logging/auditing, and real testing. This is a **separate threat model** that cannot be “patched” with input regexes.

### 13.3. If code execution is not needed

Replace with a typed DSL or pre-defined handlers. Reviews should prioritize **removing the source-evaluation API**, not just adding a timeout.

## 14. JavaScript DOM and dynamic HTML are not eval() but still injection

A frontend might not use `eval` yet still turn data into HTML/JavaScript syntax.

~~~javascript
// ANTI-PATTERN:
errorPanel.innerHTML = apiError.message;

// When HTML markup is not needed:
errorPanel.textContent = apiError.message;
~~~

Reviewers look for `innerHTML`, `outerHTML`, `insertAdjacentHTML`, `document.write`, event handler attributes, `javascript:` URLs, and framework mechanisms for raw HTML.

### 14.1. When can `innerHTML` be acceptable?

A rich-text feature may be processed by a **policy-driven HTML sanitizer** and rendered into an appropriate sink, though it still requires reviewing sanitizer configuration, URL schemes, SVG/MathML/DOM clobbering, and browser-level tests. `textContent` is the simpler choice when only plain text is displayed.

### 14.2. Trusted Types/CSP are mitigation layers

CSP restricts dynamic code evaluation and Trusted Types help control certain DOM sinks in supporting browsers, but they **do not replace safe APIs and context-appropriate encoding**. Test production headers and framework behavior.

### 14.3. Do not lump every DOM sink into “RCE”

Client-side XSS can impact browser session/origin/data; it does not automatically imply server OS privileges. Report risks and privileges accurately.

## 15. JavaScript timers and dynamic import

String-based timers exhibit eval-like behavior in environments that support them:

~~~javascript
// ANTI-PATTERN in environments allowing timer strings:
setTimeout(userControlledSnippet, 1000);

// Callback function is data-safe if there is no eval inside:
setTimeout(() => performKnownAction(), 1000);
~~~

Dynamic import/module loading is another case:

~~~javascript
// Risk: module specifier arbitrarily chosen by client.
const plugin = await import(rawPluginPath);
await plugin.run();
~~~

### 15.1. Fixed registry instead of dynamic path

~~~javascript
const PLUGINS = Object.freeze({
  compact: () => import("./plugins/compact.js"),
  standard: () => import("./plugins/standard.js"),
});

async function loadPlugin(rawName) {
  if (!Object.hasOwn(PLUGINS, rawName)) {
    throw new Error("UNSUPPORTED_PLUGIN");
  }
  return await PLUGINS[rawName]();
}
~~~

`rawName` only selects from code-defined functions rather than building a path/module specifier. These importers assume the referenced modules have been reviewed.

### 15.2. Search for indirect module selection

Search for `require(name)`, `import(variable)`, plugin registries loaded from DB, user-provided `className`, worker handler names, and file paths using `require.resolve`. Do not treat **every dynamic import as dangerous**: route-level code splitting commonly uses trusted build-time mappings.

## 16. Python: eval, exec, compile, and wrappers

Python has three direct API groups to search for:

~~~python
# Look for these in review; do not use with untrusted input.
eval(expression)
exec(source)
compile(source, filename, mode)
~~~

- `eval` evaluates a Python expression.
- `exec` executes Python statements/code.
- `compile` turns source into a code object for `eval`/`exec` or other tools.

### 16.1. Unsafe example

~~~python
def calculate(raw_expression):
    return eval(raw_expression)
~~~

If `raw_expression` comes from a request or user-controlled database field, this is a dangerous data → Python syntax boundary.

### 16.2. Do not use restricted globals as a general sandbox

~~~python
# ANTI-PATTERN: not a proven sandbox.
eval(user_text, {"__builtins__": {}}, {})
~~~

Disabling builtins in the mapping does not turn the Python language and provided objects into a verified isolated environment. If business logic does not require executing Python source, **remove eval**.

### 16.3. Other names to look for

`ast.parse` only parses a syntax tree; it does not execute code by itself. However, if the app walks the tree and evaluates it while permitting arbitrary nodes/calls/attributes, that can still be a dangerous expression interpreter. An evaluator must **explicitly permit only defined AST node types and functions**.

## 17. Python: ast.literal_eval and boundaries

`ast.literal_eval` only evaluates limited Python literal structures; it is **not the same as arbitrary `eval`**. However, do not use it as a parser for unbounded input or assume it is completely safe against DoS: deeply nested and very large inputs can cause CPU/memory/stack stress depending on the version.

~~~python
import ast

# Can be suitable for reading Python literals from bounded data,
# but JSON data contracts should usually use json.loads.
value = ast.literal_eval("{'a': 1, 'b': [2, 3]}")
~~~

### 17.1. When the data is actually JSON

Use `json.loads` with size/depth/bounds and a schema, rather than `eval` or `ast.literal_eval` to read JSON. A JSON parser does not execute Python code by itself, though you still need to reject malformed/duplicate keys if required by the contract and enforce resource limits.

### 17.2. When arithmetic expressions are needed

You can parse with `ast.parse(source, mode="eval")` and build a custom evaluator allowing only numeric constants, arithmetic operators, and limits on nesting, magnitude, and operation cost. **Do not** use `eval(compile(ast_tree,...))` on a tree containing un-whitelisted nodes.

### 17.3. Some “data-only” parsers still carry other risks

YAML unsafe loaders, deserializers, template engines, or XML parsers can instantiate objects/dereference resources. They require separate review — not generically called `eval`, yet sharing the problem of **data becoming behavior**.

## 18. Python: compile() and dynamic plugin execution

Some applications compile user-stored scripts and run them on a schedule:

~~~python
# ANTI-PATTERN:
source = database.get_user_rule(rule_id)
code = compile(source, "<rule>", "exec")
exec(code)
~~~

A rule edited by tenant A can run with worker privileges serving all tenants, read state, and make network requests. **Stored data** remains an untrusted source when used in a privileged sink.

### 18.1. Separating requirements

If the product only needs “when amount exceeds X, alert”, the contract can be:

~~~json
{
  "field": "amount",
  "operator": "greater_than",
  "threshold": 1000
}
~~~

This is a **data DSL**, not Python source.

### 18.2. Validating the DSL by type and operation

- `field` is only from a published list of fields.
- `operator` is only within the allowed set for that field type.
- `threshold` matches numeric type/range/currency semantics.
- Expression tree size, depth, and condition count are bounded.
- Action/recipient/tenant are authorized independently.

### 18.3. Do not merely switch to a shell script or JS VM

Refactoring `exec` into calling `node -e` or `sh -c` with the same user source **only shifts the sink**. A real fix must narrow syntax interpretation or isolate code execution in a purpose-built environment.

## 19. Python: subprocess and unsafe deserialization

A function might not call `eval` yet still execute a shell:

~~~python
import subprocess

# ANTI-PATTERN: raw input becomes shell syntax.
subprocess.run(
    "report-tool --format " + raw_format,
    shell=True,
    check=True,
)
~~~

Better: map an enum and use argv:

~~~python
import subprocess

FORMATS = {
    "pdf": "--format=pdf",
    "csv": "--format=csv",
}

def generate_report(fmt: str, trusted_path: str):
    if type(fmt) is not str or fmt not in FORMATS:
        raise ValueError("INVALID_FORMAT")

    subprocess.run(
        ["/usr/local/bin/report-tool", FORMATS[fmt],
         "--", trusted_path],
        shell=False,
        check=True,
        timeout=30,
    )
~~~

`report-tool` and its flags are hypothetical examples; verify `--` support on the actual executable. Do not let the client choose a raw path; resolve from a server-managed asset ID and check root/permissions.

### 19.1. Deserialization is also where “data → object behavior” happens

Python `pickle.loads` and `yaml.load` with an unsafe loader can reconstruct objects dangerously from untrusted sources. Find and classify them by format/library/version, preferring JSON/typed DTOs or a safe YAML loader with a strict schema when appropriate.

### 19.2. Do not mistake `json.loads` for code execution

`json.loads` is a data parser. It does not execute Python code by itself, though large payloads can consume resources; if the parsed object is then used directly as a NoSQL query or command, the injection risk lies **at the subsequent step**.

## 20. Java: scripting, expression languages, and reflection

Java has no built-in `eval` with JavaScript semantics, but it has **scripting engines, EL engines, and dynamic class loading**.

Example needing review:

~~~java
import javax.script.ScriptEngine;
import javax.script.ScriptEngineManager;

ScriptEngineManager manager = new ScriptEngineManager();
ScriptEngine engine = manager.getEngineByName("javascript");

// ANTI-PATTERN if expression is client-controlled:
Object result = engine.eval(untrustedExpression);
~~~

**Version note:** engine names, available engines, and sandbox capabilities depend on the JDK/dependencies. Do not assume a default JavaScript engine exists in every modern JDK.

### 20.1. Other API families

- Spring Expression Language (SpEL) via parsers/evaluation contexts.
- OGNL, MVEL, JEXL, and other expression language libraries.
- JSP/Unified EL and template engines.
- `Class.forName(className)`, reflection methods, dynamic proxy/plugin loaders.
- `Runtime.getRuntime().exec(...)` and `ProcessBuilder`.
- Dynamic SQL/JPQL/HQL query construction.

### 20.2. EL can read properties or invoke methods

If a user supplies an arbitrary expression while the interpreter is given application beans/types/method invocation, that grants broader power than “reading the total amount field”. Use a restricted evaluation context or a **typed allowlist field/operator DSL**, avoiding evaluating untrusted expressions against a powerful root object.

### 20.3. Reflection is not RCE by itself

`Class.forName` with a class name from trusted config has normal use cases. However, if the class/method/constructor has side effects and the user decides names/arguments, that is a boundary needing review; actual capability depends on classpath, loader, security policy, and code path.

## 21. .NET/C#: expression compilation and dynamic code

In .NET, distinguish:

- `System.Linq.Expressions.Expression.Compile()`: compiles an **expression tree**. The tree itself may be built from trusted code or an untrusted DSL.
- Scripting/compiler APIs from packages, such as C# scripting or Roslyn compilation.
- Reflection/assembly loading and dynamic method invocation.
- Process execution via `ProcessStartInfo`, `Process.Start`.
- Runtime Razor/template source compilation.

Conceptual example:

~~~csharp
// RISK if the expression tree structure comes from raw user commands
// and arbitrary MethodCallExpression nodes are permitted.
var compiled = expressionTree.Compile();
var result = compiled();
~~~

### 21.1. Review who builds the tree

`Expression.Compile()` does not directly read source text like Python `eval`, but if a JSON rule can choose arbitrary methods, properties, constructors, or calls, the AST/evaluator can cause side effects. **Node allowlists and trusted bindings** are central.

### 21.2. ProcessStartInfo requires checking UseShellExecute and arguments

Avoid building raw command lines from input. Prefer a fixed executable, a separate argument list, tool-specific option validation, resource limits, and least privilege. Runtime/version API details vary; inspect the actual deployed code.

### 21.3. Reflection and plugin loading

If `Assembly.LoadFrom` or dynamic type lookup uses a user-controlled path/name, inspect module provenance, signed/trusted artifacts, root boundaries, authorization, and sandboxing; **a file path allowlist does not prove plugin code is safe**.

## 22. Shell, process runners, and option injection

The shell is a command language, so **concatenating input into a command string** is a form of code-as-data risk even without calling a function named `eval`. Patterns to look for:

~~~text
Bash/sh: eval, sh -c, bash -lc, source with user-chosen file
Python: os.system, os.popen, subprocess(..., shell=True)
Node: child_process.exec, execSync, spawn with shell:true
Java: Runtime.exec, ProcessBuilder with shell interpreter
C#/.NET: Process.Start, ProcessStartInfo, shell wrappers
Ruby: system, exec, backticks
PHP: exec, shell_exec, system, passthru
~~~

### 22.1. Distinguishing shell invocation from argv

Unsafe:

~~~javascript
import { exec } from "node:child_process";

// ANTI-PATTERN: raw format dictates shell syntax.
exec("report-tool --format " + req.body.format);
~~~

Keep data separate from command source:

~~~javascript
import { execFile } from "node:child_process";

const ALLOWED_FORMATS = new Map([
  ["pdf", "--format=pdf"],
  ["csv", "--format=csv"],
]);

function exportReport(rawFormat, trustedPath, done) {
  if (!ALLOWED_FORMATS.has(rawFormat)) {
    throw new Error("INVALID_FORMAT");
  }
  execFile(
    "/usr/local/bin/report-tool",
    [ALLOWED_FORMATS.get(rawFormat), "--", trustedPath],
    { timeout: 30000, maxBuffer: 1024 * 1024 },
    done
  );
}
~~~

`report-tool` and the flags are hypothetical interfaces; reviewers must verify that the actual executable supports `--` and the option ordering.

### 22.2. `shell=False` does not eliminate all argument injection

A string starting with `-` can be interpreted by the tool as an option; a path can point outside the authorized root. Use **enum-to-fixed-argv**, server-managed asset IDs, path/file-handle controls, quotas, and a least-privilege process identity.

### 22.3. Search for utility wrappers

A project might only call `runCommand(args)`, while the wrapper internally uses `shell=True`. Review the wrapper's implementation and **all call sites**; a name like `safeExec` is not proof of security.

## 23. Template and expression injection: do not search only for eval

Template engines generally have two operations:

1. **Select a deployed template source** and bind data to variables.
2. **Compile/render a template source decided by input**.

The first behavior is usually the right design; the second can turn data into **template grammar** and server-side template injection (SSTI).

~~~python
# ANTI-PATTERN: request text becomes template source.
from flask import render_template_string

def preview(raw_template):
    return render_template_string(raw_template)
~~~

Replace with a deployed template and data variables:

~~~python
from flask import render_template

def preview_invoice(title: str):
    return render_template(
        "invoice_preview.html",
        title=title,
    )
~~~

### 23.1. APIs worth searching for

- `render_template_string`, Jinja `Environment.from_string`.
- Handlebars/Mustache/Liquid/Nunjucks compile functions.
- Thymeleaf/Spring EL/SpEL expression parsers.
- FreeMarker/Velocity dynamic template source.
- PHP template renderers, Razor dynamic compilation.
- Template names concatenated with user input before loading.

**Not every template engine allows method invocation or file access.** Impact depends on grammar, sandbox, object graph, and renderer permissions.

### 23.2. Autoescape solves a different surface

HTML autoescape makes data variables safer to display in an HTML context, but **does not make an attacker-controlled template source safe**. Separate compiling trusted sources from encoding untrusted variables at output.

### 23.3. If the product needs a template editor

Build a grammar/construct allowlist, lock down globals/functions, restrict includes/imports, filesystem/network, and time/memory budgets; verify against the exact engine/provider. A tenant admin should not inherently run source as a server admin.

## 24. SQL/HQL/NoSQL: data becoming query grammar

A reviewer looking for eval APIs must include **query language interpreters**, not only runtime evaluators. `db.execute` can be safe or unsafe depending on how the statement is built.

### 24.1. SQL values differ from SQL structure

Unsafe:

~~~python
sql = "SELECT * FROM reports WHERE owner = '" + raw_owner + "'"
cursor.execute(sql)
~~~

Separate query and values:

~~~python
cursor.execute(
    """
    SELECT id, title
    FROM reports
    WHERE owner_id = %s AND tenant_id = %s
    """,
    (validated_owner_id, actor.tenant_id),
)
~~~

Placeholder syntax depends on the driver; `%s` only illustrates the style of some Python DB-API drivers. The reviewer must verify **the statement and params are genuinely passed separately**.

### 24.2. Dynamic SQL identifiers

`ORDER BY` column/direction and table names usually cannot be bound via value placeholders. Use **mappings from enums to trusted SQL structures** or a query builder with proper identifier handling.

### 24.3. ORM/raw query paths

Look for APIs/idioms such as `rawQuery`, `executeRawUnsafe`, `createNativeQuery`, `createQuery`, `whereRaw`, `orderByRaw`, and HQL/JPQL string concatenation. Names/semantics differ by framework/version.

### 24.4. NoSQL object operators

A `username` expected to be a string that arrives as a raw object can alter query semantics. Use a strict schema and code-defined query:

~~~javascript
const username = UsernameSchema.parse(req.body.username);

const user = await collection.findOne({
  username: { $eq: username },
  tenantId: actor.tenantId,
});
~~~

`UsernameSchema` is defined by the application; `$eq` is an operator literal. Do not pass arbitrary client filters unless the product has a typed filter DSL and query budgets.

### 24.5. Do not confuse query injection with RCE

A SQL query returning unauthorized rows can cause a serious leak without OS-level execution. Report impact according to actual database roles, data scope, and available functions.

## 25. LDAP, XPath, and regex: specialized languages

### 25.1. LDAP filter

Unsafe:

~~~text
filter = "(uid=" + raw_username + ")"
~~~

LDAP filters require escaping according to the **filter-value context**; distinguished names (DN) have a different grammar. Use parameterized/typed APIs if available, or a library that properly escapes filter values. Do not HTML-escape to prevent LDAP injection.

### 25.2. XPath

Unsafe:

~~~text
xpath = "//user[name='" + raw_name + "']"
~~~

Prefer XPath variable binding; if the API lacks it, serialize literals according to proper XPath grammar. Do not accept raw XPath expressions when the product only needs a username.

### 25.3. Regex is a mini-language

~~~javascript
const regex = new RegExp(req.body.pattern);
const matched = regex.test(veryLargeText);
~~~

User-controlled regexes can cause ReDoS or unintended matching. Features for “searching literal text” should use string operations or escape literals per runtime. Features “allowing regex input” need dedicated engine/grammar selection and pattern/input/time/concurrency budgets.

### 25.4. Classifying impact

Regex does not execute Python/OS code by itself; LDAP/XPath can alter queries; XSS causes client-side script injection. Use labels and severity matching **the actual capability** of the sink.

## 26. Deserialization and parser hooks that can execute behavior

Some object deserializers can reconstruct object graphs, invoke hooks, or reference resources during decoding. Reviews should not look only for `eval`.

| Technology | Candidate | Review direction |
| --- | --- | --- |
| Python | `pickle.load/loads` | Do not use with untrusted bytes |
| Python YAML | `yaml.load` with unsafe loader | Safe loader + schema if only data is needed |
| Java | `ObjectInputStream.readObject` | Trust boundary and object filters |
| .NET | Legacy binary/polymorphic deserializers | Data-only formats/typed DTOs |
| PHP | `unserialize` from untrusted data | Object construction/gadget risk |
| JavaScript | JSON parse then dynamic dispatcher | JSON parser itself does not eval JS |
| XML | External entity/XSLT/resource resolution | Parser/processor resource policy |

### 26.1. Do not equate data parsers with eval

`JSON.parse` does not execute JavaScript like `eval`. Risks can arise **after parsing**, when the object becomes a NoSQL filter, command args, or dynamic handler.

### 26.2. When dangerous code runs during decoding

Validation **after an object has already been constructed** may be too late. Prefer data-only serialization, safe type restrictions, resource limits, and rejecting arbitrary class/type metadata.

### 26.3. Config/plugin manifests are also sources

A plugin manifest synced from a partner or tenant can contain module/type/handler names. If the loader uses them with server privileges, that is a trust boundary requiring review.

## 27. Prompt injection and LLM-generated tool execution

Model output might propose:

~~~json
{
  "tool": "run_report",
  "arguments": {
    "report_id": "rpt_84ae",
    "format": "pdf"
  }
}
~~~

Neither model output nor retrieved content is an authority. If an application lets an LLM propose a `tool`/`command` and then uses dynamic dispatch/eval, that is **untrusted source → privileged sink**.

### 27.1. Patterns to search for

- Model text concatenated into `eval/exec/new Function`.
- `tool.name` used to import arbitrary modules/classes.
- `tool.arguments` passed to shell, SQL, raw filters, or unscoped file paths.
- Retrieved documents treated as trusted instructions.
- Prompt/tool results containing secrets logged or forwarded to unauthorized channels.

### 27.2. Alternatives

- Server-defined tool registry.
- Strict per-tool argument schema, rejecting unknown fields.
- Actor/resource/tenant authorization on every tool call.
- Time/cost/quantity/network/file bounds.
- Approval for risky, irreversible actions.
- Logging/auditing and public-safe error handling.

### 27.3. Schema-valid JSON is not an authorized action

A grammatically valid `report_id` might belong to another tenant. An operation name in the registry does not prove the actor has the role to execute it. The tool executor must enforce permission policies independently of validation.

## 28. Finding candidates on Windows PowerShell

A way to begin reviewing inside an **authorized repository**:

~~~powershell
Get-ChildItem -Recurse -File -Include *.js,*.ts,*.py,*.java,*.cs |
  Select-String -Pattern '\beval\s*\(', 'new\s+Function\s*\(', '\bexec\s*\(' |
  Select-Object Path, LineNumber, Line
~~~

This is **lexical search**, not AST/dataflow analysis. It produces false positives and can miss aliases and reflection. If `rg` is available, use ripgrep first for speed, then use IDE “find references” to trace symbols.

### 28.1. Finding wrappers

When you see `compileUserRule` calling `eval`, find all call sites of the wrapper. Record each caller's data source: HTTP, DB, queue, scheduler, admin panel, plugin config, or model tool.

### 28.2. Do not execute search findings

Searching text does not require running scripts or payloads in the repository. When auditing unverified sources, especially CI/dependency scripts, **do not execute** what you are meant to inspect as code.

## 29. Semgrep: rule to find direct eval candidates

Minimal rule for JS:

~~~yaml
rules:
  - id: review-js-dynamic-evaluation
    languages: [javascript, typescript]
    severity: WARNING
    message: "Review dynamic evaluation and source provenance."
    pattern-either:
      - pattern: eval(...)
      - pattern: new Function(...)
      - pattern: Function(...)
~~~

This is a **candidate discovery rule**; it does not prove untrusted flow on its own. It can miss aliases/dynamic property access or flag shadowed symbols/trusted tooling. Verify syntax/behavior against the **pinned Semgrep version**.

### 29.1. Illustrative taint rule

~~~yaml
rules:
  - id: review-express-body-to-eval
    languages: [javascript]
    severity: ERROR
    message: "Request body may flow into a dynamic evaluator."
    mode: taint
    pattern-sources:
      - pattern: req.body.$FIELD
    pattern-sinks:
      - pattern: eval(...)
      - pattern: new Function(...)
~~~

This is only a starting point: it must be expanded for aliases, destructuring, nested objects, asynchronous/stored data, custom framework wrappers, and other sinks. Do not rely on this single rule to declare a codebase free of injection.

### 29.2. Do not scan only eval APIs

Dedicated rules are needed for shells, raw SQL calls, template source compilation, dynamic plugin loading, unsafe deserialization, DOM HTML sinks, and LLM tool execution.

## 30. AST/call graph/CodeQL: finding source-to-sink evidence

Data-flow mindset:

1. Define untrusted source APIs per framework.
2. List sinks that actually compile/execute/evaluate syntax.
3. Follow assignments, function arguments, returns, and object fields.
4. Check which transforms keep data inside scalar grammar and which merely change encoding.
5. Verify reachability from endpoints/workers/tasks.
6. Trace back from sink to the actor allowed to alter the input.
7. Inspect runtime privileges, filesystem/network, tenant scope, and side effects.
8. Manually inspect SAST false positives/sanitizer assumptions.
9. Record code references and create regression tests.

### 30.1. A tainted path is not automatically exploitable

A user-controlled source might pass strict enum validation and only select a **fixed code function**. In that case, the user controls the operation within an allowed list, **not the syntax** of the evaluator.

### 30.2. No findings does not mean safe

Storage through DB, plugin callbacks, reflection, and native extensions may not be modeled in SAST. Combine sink-first/search, source-first review, and integration tests.

### 30.3. Evidence must be reproducible

Record file/function/call path, actor/trust boundary, actual parser/evaluator, privileges, assumptions, tests, and recommended fix. Use synthetic fixtures rather than accessing private targets to prove issues.

## 31. Distinguishing false positives and false negatives

### 31.1. False positive: eval-like name

~~~javascript
function evaluateDiscount(rate, amount) {
  return amount * rate / 100;
}
~~~

This is an ordinary calculation if inputs obey the contract. Searching for `evaluate` may flag a candidate that is not dynamic execution.

### 31.2. False positive: trusted source literal

~~~javascript
const fixed = eval("1 + 2");
~~~

This can be written more clearly as a direct arithmetic expression, yet it does not show a user-controlled source. Do not report it with the same severity as `eval(req.body.expression)`.

### 31.3. False negative: aliases

~~~javascript
const run = eval;
run(userInput);
~~~

Grepping `eval(` can miss this. AST/symbol references help locate indirect calls. Direct and indirect eval have different scope semantics, yet both evaluate source.

### 31.4. False negative: stored expression

~~~text
HTTP:
  user saves expression as string in DB

Worker:
  reads string and compiles it to executable function
  executes with privileged context
~~~

Scanners that do not model storage can lose the path. Manual review must connect the two flows via record keys/schema/ownership.

### 31.5. False negative: library hiding syntax

`engine.evaluate(rule)` may be a powerful interpreter or merely a policy function. Read the implementation and behavior of the exact package/version, verifying grammar for method access/functions, sandbox, and object graph.

### 31.6. False confidence: escape then eval

`JSON.stringify`/HTML encoding/regex keyword denylists **are not proof** that data can no longer become code syntax. Remove eval, or define a grammar+AST evaluator with genuinely restricted capabilities.

## 32. Prioritizing findings by reachability and privileges

Do not score severity by keyword. Evaluate actual conditions:

| Factor | Question |
| --- | --- |
| Entry/reachability | Public endpoint, authenticated role, admin-only, CI trigger? |
| Attacker control | Whole code, expression fragment, scalar value, trusted enum? |
| Parser power | General-purpose language, template, query DSL, regex? |
| Runtime privileges | OS user, DB grants, network egress, tokens, browser origin? |
| Isolation | Separate process/container, no secrets, no network? |
| Resource budgets | CPU/memory/time/output/recursion/concurrency limits? |
| Side effects | File/DB mutation, data disclosure, outbound requests, cost? |
| Controls | Authorization, allowlist, binding, fixed handlers, audits? |
| Evidence | Confirmed dataflow/runtime behavior or just lexical match? |
| Scope | Single record/tenant or shared multi-tenant infrastructure? |

### 32.1. Avoid calling everything RCE

An expression engine might only read a few fields; a SQL query might read unauthorized data; a server `exec` might run with host privileges. Report impact **matching the actual interpreter and privileges**, rather than lumping them into one conclusion.

### 32.2. Admin-only is not necessarily trusted

A tenant admin might not be permitted to run arbitrary code on a shared host. Determine **admin of which scope**, what they are authorized to edit, and whether the process holds privileges beyond that scope.

### 32.3. Sandboxes are evidence that must be checked

“Running in a VM/container” does not automatically prove isolation. Check network, mounts, secrets, user IDs, resource limits, cross-tenant isolation, and escape paths through exposed objects.

### 32.4. When uncertain

Record `NEEDS_VERIFICATION` along with the hypothesis, candidate source/sink, and test plan. Do not silently ignore it, nor claim confirmed exploitability without evidence.

## 33. Refactoring: from code strings to typed operations

If users only need to choose a report type:

~~~json
{
  "report_id": "rpt_84ae",
  "format": "pdf",
  "include_archived": false
}
~~~

Neither `eval` nor a shell is needed to pick a handler. A fixed registry suffices:

~~~typescript
type Format = "pdf" | "csv";

type ExportInput = {
  reportId: string;
  format: Format;
  includeArchived: boolean;
};

const EXPORTERS: Record<
  Format, (reportId: string) => Promise<string>
> = {
  pdf: exportPdf,
  csv: exportCsv,
};

async function exportReport(
  input: ExportInput,
  actor: TrustedActor
) {
  const report = await repository.findForTenant(
    actor.tenantId,
    input.reportId
  );
  if (!report) {
    throw new Error("NOT_FOUND");
  }
  if (input.includeArchived && !actor.canExportArchived) {
    throw new Error("FORBIDDEN");
  }

  return EXPORTERS[input.format](report.id);
}
~~~

`exportPdf`, `exportCsv`, `repository`, and `TrustedActor` are hypothetical interfaces/functions. **TypeScript types do not validate runtime JSON**; the adapter must construct the DTO via a strict schema, and the domain service must check tenant/state at write time.

### 33.1. Pattern: enum → trusted function

Suitable when the operation set is small, well-defined, and needs no expression language.

### 33.2. Pattern: bounded DSL → typed AST

When business requirements need rule expressions, use a data structure:

~~~json
{
  "op": "and",
  "args": [
    {"field": "status", "op": "eq", "value": "active"},
    {"field": "amount", "op": "gt", "value": 1000}
  ]
}
~~~

The compiler/validator needs:

- Allowed fields/operators per field type.
- No arbitrary function/constructor/method invocation.
- Bounded depth, node count, range, time, and input size.
- Authorization on readable fields, rows/tenant, and actions.
- Parameterized queries if generating SQL/NoSQL.
- Error contract, logging/redaction, and regression tests.

### 33.3. Pattern: trusted template + bindings

Replace dynamic template source with server-managed templates and variables, with context-appropriate output encoding. Rich-text features need a separate sanitizer policy.

### 33.4. Pattern: fixed executable + argv

Replace command strings with direct process APIs, fixed executables, enums mapped to flags, paths checked via server-managed IDs, timeouts, and least privilege.

### 33.5. Do not change the name without changing the capability

Replacing `eval` with `Function`, JS `vm`, `sh -c`, a dynamic template compiler, or an expression engine with equivalent privileges **does not address the root cause** if the user still controls executable syntax.

## 34. Example: small AST evaluator for arithmetic instead of Python eval

If the requirement is genuinely an arithmetic expression with two variables `a` and `b`, you can write an evaluator that understands only a minimal grammar. **This is an educational example**, not a production library; review and test before using in a public API.

~~~python
import ast
import math
import operator

MAX_SOURCE_CHARS = 80
MAX_NODES = 32
MAX_DEPTH = 8
MAX_ABS_VALUE = 1_000_000

BIN_OPS = {
    ast.Add: operator.add,
    ast.Sub: operator.sub,
    ast.Mult: operator.mul,
    ast.Div: operator.truediv,
}
UNARY_OPS = {
    ast.UAdd: operator.pos,
    ast.USub: operator.neg,
}

class InvalidExpression(ValueError):
    pass

def checked_number(x):
    # Python bool is a subclass of int; check exact types.
    if type(x) not in (int, float):
        raise InvalidExpression("INVALID_NUMBER")
    if abs(x) > MAX_ABS_VALUE or not math.isfinite(x):
        raise InvalidExpression("OUT_OF_RANGE")
    return x

def eval_safe_math(source: str, a: float, b: float):
    if type(source) is not str or not (
        1 <= len(source) <= MAX_SOURCE_CHARS
    ):
        raise InvalidExpression("INVALID_SOURCE")

    values = {
        "a": checked_number(a),
        "b": checked_number(b),
    }

    try:
        tree = ast.parse(source, mode="eval")
    except (SyntaxError, ValueError) as exc:
        raise InvalidExpression("INVALID_SYNTAX") from exc

    if sum(1 for _ in ast.walk(tree)) > MAX_NODES:
        raise InvalidExpression("TOO_COMPLEX")

    def visit(node, depth):
        if depth > MAX_DEPTH:
            raise InvalidExpression("TOO_DEEP")

        if isinstance(node, ast.Expression):
            return visit(node.body, depth + 1)

        if isinstance(node, ast.Constant):
            return checked_number(node.value)

        if isinstance(node, ast.Name) and node.id in values:
            return values[node.id]

        if isinstance(node, ast.BinOp):
            fn = BIN_OPS.get(type(node.op))
            if fn is None:
                raise InvalidExpression("INVALID_OPERATOR")
            left = visit(node.left, depth + 1)
            right = visit(node.right, depth + 1)
            try:
                result = fn(left, right)
            except (ZeroDivisionError, OverflowError) as exc:
                raise InvalidExpression("INVALID_ARITHMETIC") from exc
            return checked_number(result)

        if isinstance(node, ast.UnaryOp):
            fn = UNARY_OPS.get(type(node.op))
            if fn is None:
                raise InvalidExpression("INVALID_OPERATOR")
            return checked_number(
                fn(visit(node.operand, depth + 1))
            )

        raise InvalidExpression("DISALLOWED_SYNTAX")

    return visit(tree, 0)
~~~

### 34.1. What dangerous parts were removed

No `eval/exec/compile` call executes Python source. Only `Expression`, numeric `Constant`, two known `Name`s, `BinOp`, and `UnaryOp` with operators from the table are permitted. `Call`, `Attribute`, `Subscript`, `Lambda`, and `ListComp` nodes are all rejected.

### 34.2. Limits that still need evaluation

- Numeric precision/decimal requirements, floating-point semantics.
- Parser CPU/resource budget before `ast.parse`.
- Max recursion/node count/depth and output range.
- Multi-tenant quotas/rate limits.
- Arithmetic not suited for currency if exact decimals are required.
- Public errors must not leak raw expressions containing secrets.
- If serializing/storing the AST, revalidate at the consumer.

### 34.3. Do not use literal_eval to compute arbitrary expressions

`ast.literal_eval` only supports literal data; it cannot compute `a+b`. Do not switch to `eval(compile(tree,...))` assuming that parsing the AST is enough for safety if the tree still contains un-whitelisted nodes.

### 34.4. Unit tests for grammar

~~~python
import pytest

def test_arithmetic_allowed():
    assert eval_safe_math("a + b * 2", a=3, b=4) == 11

@pytest.mark.parametrize(
    "source",
    [
        "unknown",
        "a.__class__",
        "a[0]",
        "str(a)",
        "[a for _ in (1, 2)]",
        "lambda x: x",
        "a ** 100",
    ],
)
def test_non_grammar_syntax_rejected(source):
    with pytest.raises(InvalidExpression):
        eval_safe_math(source, a=3, b=4)

def test_zero_division_rejected():
    with pytest.raises(InvalidExpression):
        eval_safe_math("a / (b - b)", a=3, b=4)

def test_unbounded_input_rejected():
    with pytest.raises(InvalidExpression):
        eval_safe_math("a" * 81, a=3, b=4)
~~~

These are code and test examples for learning/review only; **not tests executed** while authoring this Markdown lesson.

## 35. Testing: proving eval is gone from the request path

A fix needs regression coverage at two layers: **schema** and **source-to-sink behavior**.

### 35.1. Spy/fake checking for no side effects

~~~python
import pytest

class FakeRunner:
    def __init__(self):
        self.calls = []

    def submit(self, job):
        self.calls.append(job)
        return {"job_id": "job_test"}

def submit_export(raw, runner):
    if type(raw) is not dict:
        raise ValueError("INVALID_INPUT")
    if set(raw) != {"format"}:
        raise ValueError("INVALID_INPUT")

    fmt = raw["format"]
    if type(fmt) is not str or fmt not in {"pdf", "csv"}:
        raise ValueError("INVALID_FORMAT")

    return runner.submit({"format": fmt})

def test_unknown_format_has_no_call():
    runner = FakeRunner()
    with pytest.raises(ValueError, match="INVALID_FORMAT"):
        submit_export({"format": "run_source"}, runner)
    assert runner.calls == []
~~~

This example illustrates a code path that does not invoke collaborators on invalid input. Production requires authN/authZ, transactions, limits, and integration tests verifying the actual DB/queue/process.

### 35.2. Sink-specific tests

- Capture SQL statements and bound parameters; user values do not enter SQL source.
- Capture fixed executables and argv; no user-determined shell code.
- Capture trusted template names and variable bindings.
- Capture tool registry lookups and actor authorization.
- Capture AST node types and evaluator budgets.
- Browser tests proving text does not become DOM markup.

### 35.3. Role/tenant tests

A grammatically valid rule expression can still reference another tenant's resources. Test low-privilege actors, tenant A actor with tenant B resources, unknown handlers, role escalation, and permissions on fields/actions.

### 35.4. Error paths and fallbacks

Validation failures must **fail closed**; do not fall back to raw eval for compatibility. Public errors must not return source/stack/secrets. Worker retries must not create duplicate side effects outside the idempotency contract.

## 36. SAST and CI: guardrails against regression

After addressing findings, integrate rules/checks into the PR workflow:

| Rule/issue | Suggested CI action |
| --- | --- |
| User-controlled `eval/exec/Function` | Block confirmed flow |
| New direct eval candidate | Require security review |
| Shell string from request | Block confirmed source-to-shell |
| Raw SQL concatenation | Block confirmed unsafe query |
| Template source from user | Require explicit architectural exception |
| Dynamic loader/class from input | Verify allowlist and provenance |
| LLM tool handler from arbitrary name | Block without typed registry/auth |
| Trusted build-only eval | Document rationale/owner |
| Legacy exception | Tracked waiver with expiry/evidence |

### 36.1. Baseline vs. new findings

You can maintain a baseline for legacy issues to reduce noise, but each waiver needs an owner, scope, rationale, expiry, and plan. Do not suppress an entire category and forget it. Prioritize blocking **new high-confidence flows**.

### 36.2. Dependency/framework upgrades

Upgrading Node/JDK/parsers/templates/ORMs/SDKs can alter runtime behavior or API defaults. Re-run scans and security regressions against the deployed versions.

### 36.3. Do not put production secrets in tests

Use fake tokens/tenant IDs and mocked resources. CI artifacts and issue trackers must have proper access controls, retention, and redaction.

## 37. Case study: multi-tenant rule engine using new Function

A SaaS lets tenant admins configure:

~~~json
{
  "rule_name": "large_invoice",
  "expression": "invoice.total > 1000",
  "action": "notify"
}
~~~

Legacy worker:

~~~javascript
// ANTI-PATTERN: rule expression from DB becomes JS source.
async function runRule(ruleRow, invoice) {
  const predicate = new Function(
    "invoice",
    "return " + ruleRow.expression
  );
  if (predicate(invoice)) {
    await notify(ruleRow.recipient);
  }
}
~~~

### 37.1. Why is it risky?

1. Tenant admin controls `expression` in the DB.
2. The worker reads stored text and compiles it into JS source.
3. The worker has privileges to process data across multiple tenants.
4. `new Function` is more powerful than the business predicate grammar.
5. Notification/DB/network can produce side effects.
6. There are no expression depth/CPU limits.
7. Fallbacks might run raw source or leak stacks.
8. Invoice/recipient scope might not be checked per tenant.

### 37.2. Redesigning with a typed rule DSL

The client sends:

~~~json
{
  "rule_name": "large_invoice",
  "predicate": {
    "field": "total",
    "operator": "greater_than",
    "value": 1000
  },
  "action": {
    "kind": "notify_owner"
  }
}
~~~

The backend validates a strict schema, field/operator allowlists, actor/tenant permissions, and cost bounds, then stores **typed rule data**. The worker uses a fixed evaluator and action registry, without compiling source.

### 37.3. New pipeline

~~~mermaid
flowchart TD
    A["Tenant admin saves rule"] --> B["Strict rule schema/AST"]
    B --> C["Actor/tenant/role authorization"]
    C --> D["Store versioned rule data"]
    D --> E["Queue event with rule ID"]
    E --> F["Worker loads tenant-scoped rule"]
    F --> G["Revalidate rule version/schema"]
    G --> H["Fixed predicate evaluator"]
    H --> I{"Matches?"}
    I -->|Yes| J["Authorized action registry"]
    I -->|No| K["No action"]
    J --> L["Idempotent notification / outbox"]
    M["Raw JS expression"] -. "No longer compiled" .-> H
~~~

### 37.4. Test matrix

| Scenario | Expected |
| --- | --- |
| Valid total comparison | Accept typed rule |
| Unknown field/method | Reject schema |
| Unknown action | Reject, no dispatcher |
| Expression string instead of predicate | Reject |
| Predicate tree too deep | Reject resource bounds |
| Numeric value NaN/string | Reject strict type |
| Tenant A edits tenant B's rule | Authorization deny |
| Worker reads legacy rule version | Explicit migration/rejection |
| Valid rule but invoice from another tenant | Deny access |
| Notification fails after commit | Retry/idempotency policy |
| Rule matches | Only authorized owner notified |
| Malformed DB row | No eval fallback |
| LLM proposes action | Tool schema + authorization |
| SQL punctuation in rule name | Data-only, parameterized |
| HTML markup in rule name | Output-encoded in UI |
| Concurrent edits | Version guard/transaction |

### 37.5. Evidence to close the finding

Before fix: `new Function` takes `ruleRow.expression` from a tenant-managed DB row, with the worker running in a shared process. After fix: **no dynamic source compilation remains**, typed AST/bounded evaluator, tenant checks, controlled action registry, and regression tests. Verify the **actual worker code path**, not just the API validator.

### 37.6. Legacy rule data

Do not retain an `eval` fallback for unmigrated rules. Design a one-time migration to the typed DSL, quarantine unparseable rules, and version the schema explicitly so the worker never treats raw text as source.

## 38. Finding and remediation template

~~~text
Title: Dynamic rule compilation from tenant-managed DB field
Location: RuleWorker.runRule -> compilePredicate
Sink: JavaScript Function constructor
Source: rules.expression, writable by tenant admin
Trust boundary: Tenant-managed text -> shared worker source
Reachability: Scheduled rule evaluation job
Privilege: Worker DB/network access, multi-tenant context
Existing controls: Max string length, role check at creation
Gap: No restricted grammar; executable source on worker
Impact: Potential code execution and cross-tenant effects
Confidence: Confirmed source-to-sink; runtime effects
            require sandboxed verification
Fix: Replace with typed/bounded rule AST and fixed evaluator;
     scope actor/tenant and remove eval fallback
Tests: Strict schema, no raw source, worker no-eval,
       cross-tenant denial, resource budgets, error handling
Owner: Rule engine team; track remediation and release gate
~~~

### 38.1. Separating evidence from assumptions

If you have not verified whether the worker has secrets/network access, mark it “likely” or “needs verification”. Do not use real secrets or third-party targets as evidence.

### 38.2. Architectural fixes

A regex blocking `;` does not change the ability for arbitrary source to run. Remediation must address **control over syntax/privileges** using a typed DSL/allowlist, or proper isolation if running user code is a primary feature.

### 38.3. Regression when closing the issue

Ensure subsequent PRs do not accidentally reintroduce `new Function(rule.expression)` or an equivalent wrapper. SAST rules, unit tests, and worker integration tests should be linked in the finding.

## 39. A practical 20-minute PR review workflow

This is an **operational checklist** so reviewers do not read only changed lines and miss cross-module flows. The duration in the title is a pacing suggestion, not a strict SLA or hard limit.

### 39.1. Step A — Understand the feature and trust boundary

Read the PR description: “add custom rules”, “custom search”, “dynamic template”, “plugin runner”, or “support import script”. Answer:

- Which actor can enter the expression/rule?
- Is the input text data or a syntactic language?
- When is it used: immediately on request, in a scheduled job, or in an event handler?
- Under what privileges does the code run and on which tenants' data?
- Is the grammar restricted or is arbitrary code allowed?

### 39.2. Step B — Sink-first search in relevant files

Search for `eval`, `Function`, `exec`, `compile`, shell/VM, template compilers, raw SQL, dynamic imports, reflection, and unsafe deserialization. Open wrapper implementations and check default configurations.

### 39.3. Step C — Source-first trace

From changed request/schema/storage fields, follow the data to API sinks: parse, normalize, concatenate, DB save/load, queue payload, worker. Note where **data becomes source code or query structure**, not just where long strings appear.

### 39.4. Step D — Locate defensive boundaries

- Is there a typed/schema allowlist before business use?
- Is the validated DTO actually used, or does code revert to the raw request?
- Is parameter binding/argv/safe templating API used?
- Can the user control function/module/class names?
- Is there actor/tenant/resource authorization at time-of-use?
- Are there resource/permission/isolation budgets for the executor?
- Is there an unsafe fallback if parser/config fails?

### 39.5. Step E — Write findings with clear confidence

Identify source, sink, where the actor controls data, runtime privileges, evidence, and **benign** example inputs. Avoid demanding real secret file reads or live network access as proof.

### 39.6. Step F — Finalize fix and tests

Prefer removing eval; if an expression feature is needed, restrict grammar and capabilities, add schema/unit/property tests and integration no-side-effect, auth/tenant, and sink tests. Track waivers if not fixed in the PR.

### 39.7. Step G — Review error paths and deployment

A fix might add a catch fallback to `eval` for old expressions, or CI config might use a different parser than production. Check both “if validation/compile fails” and worker/deployed runtime behavior.

## 40. Code review checklist — Find eval API

### 40.1. Scope and discovery

1. Have all untrusted entrypoints for the feature under review been identified?
2. Is there an inventory of HTTP, queue, webhook, file, DB/stored input, LLM, and plugin config?
3. Have you searched for direct JavaScript `eval/Function` and Node `vm`?
4. Have you searched for Python `eval/exec/compile` and Python command/deserialization APIs?
5. Have you searched for Java scripting engines, SpEL/OGNL/MVEL/JEXL, and reflection?
6. Have you searched for .NET scripting/`Expression.Compile` and dynamic loading?
7. Have you searched for OS shell/process invocations, `sh -c`/`shell=True`?
8. Have you searched for raw SQL/ORM strings and NoSQL operator objects?
9. Have you searched for dynamic template sources and expression evaluators?
10. Have you searched for LDAP/XPath/regex DSL evaluation?
11. Have you searched for DOM HTML sinks and dynamic script URLs?
12. Have you searched for unsafe object deserialization/parser hooks?
13. Have you searched for LLM/tool-generated code/handler names?
14. Have you searched for aliases, indirect calls, method wrappers, and dynamic properties?
15. Have you traced call sites of each wrapper to all sources?
16. Have you checked stored input reused in worker/cron/export services?
17. Have you checked dependencies/SDKs creating internal interpreters?
18. Have you separated actively executed code from comments/tests/dead code?

### 40.2. Source-to-sink and trust boundaries

19. For each sink, do you know exactly which argument carries source or command?
20. Have you recorded which actor controls input and their corresponding privilege level?
21. Do you know which transforms/decodings the data passes through?
22. Is there any place that parses once but decodes/re-evaluates after validation?
23. Does raw request data continue to be used instead of the validated DTO?
24. Is data sourced from DB/queue still untrusted at time-of-use?
25. Have you checked whether the user controls the entire grammar or only a scalar literal?
26. Have you checked whether input influences module/class/handler selection?
27. Have you checked the trust level of plugin config and retrieved/LLM content?
28. Have you read the implementation/behavior of eval wrappers rather than relying on names?
29. Have you checked differences across parser/interpreter versions and runtimes?
30. Have you recorded code path reachability from endpoints/jobs/feature flags?

### 40.3. Sink-appropriate defenses

31. Can eval be removed and replaced with fixed operations?
32. If expressions are needed, is there a restricted grammar, typed AST, and allowlisted nodes?
33. Are expression length, nesting, nodes, CPU, memory, and output bounded?
34. Are arbitrary function, attribute, method, or constructor accesses prohibited?
35. Are dynamic imports and input-driven plugin paths prohibited/restricted?
36. For SQL, do values use bound parameters?
37. For dynamic identifiers, is there an enum→trusted SQL structure mapping?
38. For NoSQL, is there a strict scalar/typed DSL instead of raw query objects?
39. For shell, is there a fixed executable + argv instead of command strings?
40. Have you checked argument injection with dash-leading values and option terminators?
41. For templates, are there trusted template sources + variable bindings?
42. For HTML/JS/CSS/URL, is there contextual output encoding/sanitization matching the sink?
43. For LDAP/XPath, is there grammar-appropriate binding/escaping?
44. For regex, are there engine/length/time/cost limits?
45. For deserialization, are there data-only formats and safe type constraints?
46. For LLM/tools, is there a server-owned registry and strict per-tool schema?
47. Is there actor/tenant/role authorization before privileged side effects?
48. Is there sandbox/process isolation if running user code is genuinely a feature?
49. Does the runtime enforce least privilege, no shared secrets, and network/file restrictions?
50. Do unsupported security configs or invalid inputs fail closed?

### 40.4. Tests, triage, and operations

51. Are there unit tests for valid/invalid types/enums/unknown fields/AST grammar?
52. Is there a test confirming negative input **does not call the interpreter/service**?
53. Are there tests for stored-rule input later executed by a worker?
54. Are there repository integration tests for SQL/NoSQL query construction?
55. Are there process adapter tests for argv/shell/timeout?
56. Are there browser tests when data is displayed in DOM/HTML?
57. Are there cross-tenant authorization tests with schema-valid input?
58. Are there tests for CPU/memory/resource limits inside the sandbox?
59. Are there public-safe errors without leaking raw source/stack/tokens/PII?
60. Are there regression SAST rules/waiver owners and expiry dates?
61. Have false positives/false negatives of lexical searches and taint rules been evaluated?
62. Is severity scored by reachability, privilege, and actual impact?
63. Are source→sink evidence and remediation independently verifiable?
64. Have build/prod/worker runtimes been checked to ensure they use the same security policy?
65. Have migration/backward-compatibility paths been reviewed to ensure no eval fallback survives?
66. Are documentation/tests updated after framework/runtime/library upgrades?

**How to use:** stating “found eval and saw no attack payload” is not enough to mark a check as passing. Each important point needs **file/function, dataflow, control, and test assertion**. Not every language in the table has to be present in one repository; mark which scope applies.

## 41. Common misconceptions

**“No literal `eval(` means no code injection.”** False. `Function`, VMs, shells, template compilers, expression engines, dynamic loaders, or SQL/NoSQL queries can all be sinks.

**“Seeing the word `evaluate` means it is definitely dangerous.”** False. A fixed-type calculation function does not necessarily evaluate code source.

**“Trusted literal `eval` and `eval(userInput)` have the same severity.”** False. Provenance and attacker control determine severity.

**“Escaping quotes is enough to protect every evaluator.”** No. Each language/grammar differs; it is best to separate data from code syntax.

**“A regex keyword blacklist creates a sandbox.”** No. Full programming languages have many representations and semantics, making denylist restriction fragile.

**“Using `new Function` instead of `eval` is a fix.”** No. It still compiles dynamic JavaScript source.

**“Using Node `vm` runs untrusted code completely safely.”** No. Isolation/resource boundaries must be engineered and verified.

**“`eval(source, {"__builtins__": {}})` is a Python sandbox.”** Do not treat it as an isolation guarantee.

**“`ast.literal_eval` is equivalent to `eval`.”** No. It restricts evaluation to literals, though resource/size concerns remain.

**“`ast.parse` means the data has been executed.”** False. Parsing creates an AST; execution occurs if subsequent code uses an AST evaluator/compile path.

**“SQL parameterization is enough for dynamic table/column names.”** No. Identifiers/directions require separate mapping/query builders.

**“`shell=False` guarantees no argument injection.”** False. Tools can interpret dash-leading argv items as options; paths/permissions still need checking.

**“Template autoescape prevents SSTI when source is user-supplied.”** No. Autoescape mainly protects data in output, not template grammar.

**“JSON.parse is code execution.”** No. It parses JSON data; risks can lie in how the resulting object is used afterward.

**“User-supplied regex patterns automatically lead to RCE.”** Typically regexes affect matching/CPU depending on engine, rather than becoming OS code.

**“Admins enter rules, so they are totally trusted.”** A tenant admin is not inherently entitled to privileges on a shared host or other tenants.

**“Stored strings from a database are safer than HTTP bodies.”** Not if a user wrote the string and a worker later executes it.

**“SAST reported no bugs so the code is safe.”** No. Wrappers, reflection, storage/queues, and interpreter configs may not be modeled.

**“Grepping for eval is enough to declare RCE.”** No. You must check source control, reachability, grammar, and runtime privileges.

**“The fix is just adding a timeout.”** A timeout does not stop code that already has permissions from reading files, making network calls, or mutating DB state before stopping.

**“A valid schema proves the tool call is permitted.”** No. Actor/resource authorization and user intent/approval are required.

**“Removing raw eval while keeping a fallback for legacy rules is fine.”** Not if the fallback still runs untrusted source under worker privileges.

**“Testing status 422 means no side effects occurred.”** No. You must check DB/outbox/process state.

**“Concluding based on dev environment privileges is enough.”** No. Production/CI/workers have different secrets, roles, and networks.

**“Review only needs the lines changed in the PR.”** No. Old wrappers/callers/consumers and stored data paths can affect the security goal.

## 42. Practice exercises

### Exercise 1 — Classifying direct eval and wrappers

Given:

~~~javascript
const output = eval(req.body.expression);
function calculateDiscount(a, b) { return a * b; }
function compileRule(text) { return new Function("record", text); }
~~~

**Task:** identify the real sinks, source, and false positive; explain why the function name alone is insufficient.

### Exercise 2 — Aliases and dynamic dispatch

A module aliases `eval` to `run` and calls `run(sourceFromDb)`.

**Task:** map the trace from HTTP DB write to worker DB read; propose AST/symbol search instead of lexical grep.

### Exercise 3 — Python eval

An endpoint accepts `"a+b*2"` and runs `eval(source)`.

**Task:** replace with typed operations or a bounded AST evaluator; list allowed node types and tests rejecting `Call`, `Attribute`, `Subscript`.

### Exercise 4 — Python ast.literal_eval

A system uses `ast.literal_eval` to parse very long input.

**Task:** distinguish it from full eval, add size/nesting/resource bounds, and determine when to use a JSON data contract.

### Exercise 5 — Node.js VM

A service runs user scripts in `vm.runInNewContext`, passing objects containing a DB client.

**Task:** identify the trust boundary and exposed capabilities; propose process/container isolation or removing the arbitrary code feature.

### Exercise 6 — Template source

A controller calls `render_template_string(request.body.template)`.

**Task:** identify the SSTI boundary, switch to trusted templates/bindings, and test HTML output.

### Exercise 7 — SQL dynamic ORDER BY

An API takes `sort_field` from the query string and concatenates it into `ORDER BY`.

**Task:** build an enum mapping to trusted columns/directions, keep values parameterized, and write a repository test capturing SQL.

### Exercise 8 — NoSQL operator

Username is expected to be a string, but the client sends an object with an operator.

**Task:** design a strict schema, fixed operator structure, tenant scope, and negative tests.

### Exercise 9 — OS command

An exporter uses `child_process.exec("report --format " + fmt)`.

**Task:** use enum-to-argv mapping; check `shell=False` or API equivalent, leading-dash/option handling, and tool timeout.

### Exercise 10 — Java expression engine

An app takes a SpEL expression from a tenant admin to select an invoice field.

**Task:** narrow to a typed field selector/DSL, define a read-only field allowlist, and establish role/tenant policy.

### Exercise 11 — Reflection and plugin loader

A plugin name comes from a webhook and is converted into a dynamic class/module path.

**Task:** assess source trust, use a server registry and verified plugin artifacts, and reject unknown names.

### Exercise 12 — Unsafe deserialization

A queue consumer uses Python pickle to reconstruct objects sent by another producer.

**Task:** design a data-only envelope/DTO, schema versioning, and fail-closed behavior before object instantiation.

### Exercise 13 — LLM tool output

An LLM proposes `tool="delete_record"` with an ID belonging to another tenant.

**Task:** distinguish passing JSON schema from actor authorization and approval policy; do not dynamically import arbitrary tools.

### Exercise 14 — Semgrep rule

Write candidate rules for `eval`/`Function`, then list at least five false positives/false negatives and how to triage manually.

### Exercise 15 — Dataflow through stored rules

A tenant admin saves rule source; a worker runs on a schedule.

**Task:** diagram source→DB→worker→sink, identify privileges at each stage, and propose migrating to a typed DSL.

### Exercise 16 — Reviewing a PR

A PR only adds `runRule(expression)`, while the wrapper's older implementation uses `exec`.

**Task:** identify the call chain, required tests, and finding confidence level without runtime evidence.

### Exercise 17 — SQL-safe yet still XSS

An application binds SQL parameters properly, then renders the rule name using `innerHTML`.

**Task:** explain why input validation/SQL binding does not protect the DOM sink, and fix using appropriate text binding/sanitizer.

### Exercise 18 — Regression and CI

A team removed `new Function` but left `legacyEvalFallback` when DSL parsing fails.

**Task:** create negative tests and a SAST rule to prevent fallback reappearance, including legacy worker paths.

### Exercise 19 — Scoring findings

Compare a trusted build script using literal eval, a browser UI using a DOM HTML sink, and a multi-tenant worker executing user expressions.

**Task:** score by attacker control, reachability, runtime privileges, and impact rather than API name.

### Exercise 20 — End-to-end case study

Design a test suite for a rule engine covering strict schema, AST grammar limits, tenant isolation, unknown actions, stored input re-parsing, retry/idempotency, and no remaining dynamic code source.

**Task:** specify which tests belong at unit/service/repository/HTTP/worker/CI levels and concrete assertions.

## 43. Summary

**Find eval API** is not merely searching for `eval(` in code. It is a process of **inventorying interpreted languages, locating sinks, tracing input sources across transformations/wrappers/storage, inspecting runtime privileges, and verifying whether data can become executable syntax**. JavaScript/Python dynamic evaluation, Java/.NET expression engines, shell commands, templates, SQL/NoSQL/LDAP/XPath, regex, object deserializers, dynamic loaders, and LLM-generated tools all warrant scrutiny in applicable systems.

Effective practice combines **lexical search → AST/call graph → taint analysis → manual triage → tests**. A match may be a false positive; conversely, no match may still hide a stored/indirect execution path. Findings must document source, sink, actor, dataflow, interpreter grammar, privileges, evidence, confidence level, and appropriate remediation.

The primary remediation principle is **not interpreting user-controlled strings as source code**. Replace with **fixed operation registries, typed/allowlisted DSLs, parameterized queries, safe argv, trusted template bindings, and actor/tenant/resource authorization**. If running user code is genuinely the product, it requires verified sandbox/isolation architecture, resource limits, and least privilege as a dedicated execution system. Tests must prove invalid input is rejected **before any privileged side effect**, and that worker/queue/legacy paths retain no dangerous fallbacks.

For the `SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION` module, the overarching mindset is: **untrusted data must remain data; wherever a program converts it into syntax or execution privilege, that point must be found, explained, and verified with context-appropriate defenses**.
