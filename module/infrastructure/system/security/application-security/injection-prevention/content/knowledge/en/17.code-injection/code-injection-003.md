# Script engine input: preventing untrusted data from becoming executable code

## Learning objectives

After this lesson, learners will be able to:

1. Explain what a **script engine** is and clearly distinguish **script source**, **values passed into a script**, and **runtime privileges**.
2. Identify **code injection** when data from HTTP, mobile apps, files, databases, message queues, or configuration is passed into `eval`, `exec`, `GroovyShell.evaluate`, `ScriptEngine.eval`, or similar expression engines.
3. Distinguish **bound values** from **concatenated code**, and understand why escaping, type checking, and character restrictions do not replace the code/data boundary.
4. Choose safer alternatives: **direct libraries, business-operation APIs, enums, schema-backed rule configurations, restricted DSLs, or controlled ASTs**.
5. Write Java JSR-223 and Python/JavaScript examples that keep **source code fixed** and pass data only through appropriate APIs; understand the limitations of different JavaScript engines and libraries.
6. Evaluate **host objects, reflection/class loading, filesystem, network, runtime context, dependencies/plugins, tenant isolation, secret exposure**, and the limitations of in-process sandboxes.
7. Design tests covering abnormal data sources, source integrity, authorization, timeouts, worker isolation, and preventing **second-order code injection**.

## 1. What is script engine input?

A **script engine** is a component capable of parsing and executing a programming or expression language at runtime. Common examples include:

- JavaScript runtimes with `eval()`, `Function(...)`, or platform script-execution APIs.
- Python with `eval()` and `exec()`.
- JVM with JSR-223 compatible engines (`javax.script.ScriptEngine`) or embedded libraries like Groovy.
- Workflow tools, rule engines, or template engines capable of interpreting an expression language; privilege levels depend on the engine and configuration.

An application may use a script engine for custom calculations, discount rules, report filters, workflow conditions, content transformations, or administrative tools. Having a script engine **does not equate to having a vulnerability**. Risk arises when **data not authorized to control a program** becomes the **script source** executed by the engine.

Three concepts must be separated:

| Concept | Example | Security question |
| --- | --- | --- |
| **Script source** | `"baseScore + adjustment"` | Who decides the code snippet? Is it approved and protected from unauthorized modification? |
| **Script input/data** | `baseScore=20`, `adjustment=5` | Are values passed separately or concatenated into source code? |
| **Execution authority** | File system, network, database, host APIs | What is the engine permitted to do if the script contains unexpected code? |

A safe flow keeps **trusted code** and **untrusted values** in separate roles. A risky flow turns values into commands or expressions capable of altering behavior.

## 2. Code injection vs. invalid input vs. intentional script execution

**Code injection** within the scope of this lesson is when data from a **lower trust boundary** is interpreted as executable code where the application intends to process data. For example, an API only expects a number to add, yet the backend concatenates that input into Python/JavaScript and calls `eval`.

Distinguish:

1. **Invalid data:** a user sends a string instead of a number. Validation can reject it without evaluating it as a program.
2. **Code injection:** a string meant to be a value is concatenated into source code, causing the engine to interpret it as operators, function calls, or other statements.
3. **Products permitting user-authored code execution:** if a sandboxed coding playground intentionally accepts and runs source code, that action is not necessarily "injection" by input definition; however, it remains **untrusted-code execution** with very high isolation and risk-management requirements.
4. **Script/template injection:** if input becomes the source of a template or expression engine, the bug may be named *server-side template injection (SSTI)*, *expression language injection*, or *code injection* depending on the sink and engine capabilities. Defenses must match the actual engine.

**Practical distinction:** "Is the user allowed to submit *data* or allowed to submit *code*?" If the contract only permits data and the code executes it, that is an injection path to block. If the contract genuinely allows user-authored code, it cannot be fixed with an ordinary escape call; an isolated untrusted-code execution mechanism must be designed.

## 3. Which boundaries does data cross before running?

```mermaid
flowchart TD
    A["HTTP / mobile / webhook / queue / database"] --> B["Parse + validation + authentication"]
    B --> C["Application selects business logic or rule"]
    C --> D{"Where does script source come from?"}
    D -- "Constant / approved artifact" --> E["Trusted code"]
    D -- "String concatenation or client field" --> F["Input-influenced code"]
    E --> G["Bind values via dedicated API"]
    G --> H["Script engine"]
    F --> H
    H --> I["Host API / file / network / database / output"]
```

Input sources to inspect:

- Text entered via HTTP body, query/path parameters, cookies, headers, or mobile apps.
- "Formula," "condition," "script," or "template" configs entered by tenant admins or operators.
- Contents of CSV, Excel, JSON, YAML, webhooks, queues, or imported files.
- Expressions stored in a database and later retrieved by background jobs.
- Values generated by AI, automation tools, or integrated systems; text output **does not automatically grant code-execution privilege**.
- API objects passed to scripts, even when the source code itself is fixed.

If the script engine runs inside the application process with database/network/file privileges, an injection path can affect those resources. Actual impact depends on the runtime, host access configuration, and OS privileges—one cannot conclude "full server compromise" merely by seeing `eval()` without knowing the context.

## 4. Anti-pattern: concatenating input into script source

Example—an API accepting a "score adjustment" and computing the final score in JavaScript:

```javascript
// UNSAFE: requestBody.adjustment is text from the client.
const source =
  "const finalScore = baseScore + (" +
  requestBody.adjustment +
  "); finalScore;";

const result = eval(source);
```

The API only actually needs a **bounded integer**, yet the program placed the input inside JavaScript syntax. An invalid string can alter the syntax, break the script, or cause unintended behavior if the engine interprets it as code.

Similar flaw in Python:

```python
# UNSAFE: building Python source from a string in the request.
adjustment_text = request_json["adjustment"]
program = "result = base_score + (" + adjustment_text + ")"
exec(program)
```

And in Java/Groovy:

```java
// UNSAFE if expression is client-controlled data.
String script = "baseScore + (" + request.getParameter("adjustment") + ")";
Object result = groovyShell.evaluate(script);
```

**The problem lies in the role change:** the input was originally a business value, but now becomes **part of the program**. Changing `eval` to "compile then run" does not fix the bug when the source still contains untrusted input.

### Why is quote escaping insufficient?

For a programming language, syntax includes many elements: quotes, operators, parentheses, keywords, property access, functions, imports, and call expressions. A custom function replacing `'` with an escape sequence may fail to cover string literals, template literals, Unicode, parser modes, or how the engine interpolates code.

The right mechanism is **not generating script source from data**. If you only need a number, parse it as a number and compute it with regular code. If a system-authored script is needed, keep the script source fixed and pass data as **bound values**.

## 5. Priority #1 defense: do not use a script engine if unnecessary

Before trying to sandbox an engine, determine whether the application truly needs a script or only needs **a calculation or business selection**.

Example calculating scores with integers in JavaScript:

```javascript
function calculateFinalScore(baseScore, rawAdjustment) {
  if (!Number.isInteger(baseScore) || baseScore < 0 || baseScore > 100) {
    throw new TypeError("Invalid baseScore");
  }
  if (!Number.isInteger(rawAdjustment)
      || rawAdjustment < -20 || rawAdjustment > 20) {
    throw new TypeError("Invalid adjustment");
  }

  const result = baseScore + rawAdjustment;
  return Math.max(0, Math.min(100, result));
}
```

This code does not execute any client-created script. It accepts **data**, checks types and value ranges, and applies explicit business logic.

Examples of replacing a script engine:

| Need | Usually no script engine needed | Benefit |
| --- | --- | --- |
| Taxed price calculation | Domain functions, decimal/rational arithmetic | Clear numeric types and rounding |
| Order status selection | Enum and state machine | Blocks unauthorized state transitions |
| Field comparison | Structured filter with operator allowlist | No free-form code accepted |
| Discount calculation | Rule type `fixed` or `percentage` | Easy to validate and test |
| Notification rendering | Fixed template, data is text only | Avoids SSTI and output injection |
| Running workflows | Pre-registered action IDs | Clear action authorization |
| Report selection | Report ID → approved query | Avoids turning input into SQL/script |

The fewer dynamic languages interpreted, the fewer data-to-code paths require protection.

## 6. Schema-backed data rules: an alternative to arbitrary scripts

Suppose the product needs managers to configure a discount rule. Instead of storing:

```json
{
  "script": "grossCents * 0.9"
}
```

use structured data:

```json
{
  "kind": "percentage",
  "basisPoints": 1000,
  "maxDiscountCents": 50000
}
```

In this model, `kind` can only be selected from a set of valid behaviors. `basisPoints` is an integer representing ten-thousandths; 1000 equals 10%. Domain code computes the price itself instead of running text scripts.

Illustrative Python example:

```python
def calculate_discount(gross_cents: int, rule: dict) -> int:
    if type(gross_cents) is not int or not (0 <= gross_cents <= 10**9):
        raise ValueError("Invalid gross_cents")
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

    discount = (gross_cents * bp) // 10_000
    return min(discount, cap, gross_cents)
```

Key points:

- `rule` is parsed as JSON data, **never passed through `eval` or `exec`**.
- `kind` is on an allowlist; an undefined case is rejected.
- All fields and types are checked, including rejecting booleans when integers are required in Python (since `bool` subclasses `int`).
- There is no capability in the "formula" to call arbitrary APIs, read files, or make network requests.
- Rounding rules and caps belong to business logic. A user may be permitted to create a rule, yet **permission to apply the rule** must still be checked separately.

For more complex rules, a DSL (*domain-specific language*) with a restricted grammar can be designed; however, do not call a full programming language a "safe DSL" just because the UI labels it that way.

## 7. DSLs and AST allowlists: controlled flexibility

When an API genuinely needs flexible expressions, design a language consisting solely of **permitted operators and operands**, without supporting arbitrary function calls, attributes, imports, loops, mutations, or host objects.

Example of a data DSL:

```json
{
  "op": "all",
  "conditions": [
    { "field": "status", "op": "eq", "value": "paid" },
    { "field": "totalCents", "op": "gte", "value": 10000 }
  ]
}
```

The application parses JSON into a fixed structure, applies schema validation, bounds condition count/depth, and uses a table-driven evaluator. When generating SQL/HQL from a DSL, **fields and operators are selected from server allowlists**, while `value` must be bound in the DB query; do not take JSON and concatenate it into raw SQL.

A safe AST evaluator must satisfy:

1. **Small grammar:** reject any undeclared node/operator.
2. **No path to general execution capability:** disallow class names, reflection, imports, dynamic calls, arbitrary property traversal, or user-supplied "function names."
3. **Type checking and constraints:** length, numeric ranges, return types, and nested expression limits.
4. **Resource limits:** input bytes, AST node count, depth, operation cost, scanned record count, and timeouts.
5. **Authorization checks:** whether the user has permission to read the data or invoke the functionality referenced by the rule.
6. **Do not lose the boundary when generating code in a later step:** if the DSL is translated into SQL, XPath, JavaScript, or template source, that sink must have its own binding/composition mechanism.

### Do not treat Python ast.literal_eval as a rule executor

`ast.literal_eval` is designed to parse a set of **Python literals**, not run general programming expressions. It does not evaluate `a + b` or function calls and does not solve the "run scripts safely" problem. With huge inputs or deeply nested structures, parsers/literal evaluators can still consume significant resources; bound inputs and use an appropriate parser.

Similarly, `json.loads` only converts JSON into data; it does not replace validation, authorization, or rule correctness. **Safe parsing differs from safe policy.**

## 8. When script source is trusted: pass input via binding, not interpolation

Some systems need to run **fixed scripts approved by the development team or authorized operators**, while script inputs still come from requests. In this case, inputs can be passed via the engine's binding API.

Illustrative Java JSR-223 example:

```java
import javax.script.Bindings;
import javax.script.ScriptEngine;
import javax.script.ScriptEngineManager;
import javax.script.ScriptException;

public final class TrustedScoreRule {
    private final ScriptEngine engine;

    public TrustedScoreRule() {
        // Engine name depends on the installed/deployed provider.
        engine = new ScriptEngineManager().getEngineByName("js");
        if (engine == null) {
            throw new IllegalStateException("Script engine is not configured");
        }
    }

    public int run(int baseScore, int adjustment) throws ScriptException {
        if (baseScore < 0 || baseScore > 100
                || adjustment < -20 || adjustment > 20) {
            throw new IllegalArgumentException("Invalid input");
        }

        // This is a CONSTANT script source owned by the application.
        final String source = "baseScore + adjustment";

        Bindings variables = engine.createBindings();
        variables.put("baseScore", baseScore);
        variables.put("adjustment", adjustment);

        // Do not concatenate baseScore/adjustment into source text.
        Object value = engine.eval(source, variables);
        if (!(value instanceof Number)) {
            throw new IllegalStateException("Result is not a number");
        }
        int score = ((Number) value).intValue();
        return Math.max(0, Math.min(100, score));
    }
}
```

This is an **example demonstrating the source/value boundary**, not a recommendation to use an engine instead of Java addition. In real products, note:

- **JSR-223 is an API, not a specific engine.** The JavaScript engine formerly bundled with some JDK versions changed/was removed in later versions; do not assume `getEngineByName("js")` is always present. Check the actual provider/version.
- Compatibility of `int`, `Number`, overflow handling, and script operations depend on the runtime language. For currency, time, or permissions, use code with verified types and semantics.
- Using `Bindings` prevents **those two values** from becoming part of the source when developers do not concatenate strings. It **does not turn the engine into a sandbox**.
- Bind only necessary data. If `variables.put("service", privilegedService)`, the script may be able to invoke methods on that object depending on engine/host configuration.
- `ScriptEngine` instances and context objects are **not thread-safe by default**. Check the provider's contract; do not share mutable state or tenant A's bindings with B's request.

If the script source also comes from the client, `Bindings` cannot save it: the engine is still being asked to run **client-controlled code**.

## 9. Groovy, expression engines, and host-object exposure

Groovy has APIs such as `GroovyShell.evaluate(String)`. Passing a string concatenated from a request is a high-risk code injection sink, because Groovy is a powerful JVM language capable of accessing many APIs in a permissive environment.

Illustrating a relatively safe scenario regarding **script origin**:

```java
import groovy.lang.Binding;
import groovy.lang.GroovyShell;

public final class FixedGroovyExpression {
    public Object evaluate(int baseScore, int adjustment) {
        Binding vars = new Binding();
        vars.setVariable("baseScore", baseScore);
        vars.setVariable("adjustment", adjustment);

        String trustedCode = "baseScore + adjustment";
        return new GroovyShell(vars).evaluate(trustedCode);
    }
}
```

The code above only teaches "fixed script + bound values." It is **not a sandbox for untrusted scripts**. An untrusted Groovy source inside the same JVM can hold substantial privileges without a purpose-built protection boundary.

### Beware "expressions" that are not harmless languages

Expression libraries such as **Spring Expression Language (SpEL)**, OGNL, MVEL, or expressions capable of calling methods/constructors can go far beyond data comparisons. If an application receives a string like `"price > 100"` and lets an expression engine evaluate it with a context full of objects or methods, treat it as **a program capable of accessing resources**, not "just a filter."

Some libraries offer more restricted evaluation contexts (e.g., APIs intended for simple property read/write data binding), but do not assume every configuration is a complete sandbox. Check the version, accepted expression types, property/method resolvers, type access, bean access, and objects passed in.

For systems where users pick filters, a **structured filter DSL** with a field/operator allowlist is usually easier to assess than a feature-rich expression engine.

## 10. JavaScript eval, Function, and node:vm

In JavaScript, APIs such as `eval(source)` or `new Function(source)` can turn strings into executable code. If that string is built from untrusted data, it is a code injection surface.

```javascript
// UNSAFE: request input is inserted into JavaScript source.
const source = "approved = (" + requestBody.condition + ");";
eval(source);
```

A fix must not merely swap `eval` for `Function`:

```javascript
// STILL UNSAFE if requestBody.condition is untrusted source.
const expression = requestBody.condition;
const fn = new Function("record", "return (" + expression + ")");
const result = fn(record);
```

Changing the compilation API does not change the essence of **running user-supplied code**.

If the application only needs filter conditions, use a `filterType` from an enum and process with fixed code:

```javascript
const ALLOWED = new Set(["isPaid", "isLarge"]);

function matchesRule(ruleType, record) {
  if (!ALLOWED.has(ruleType)) throw new Error("Rule not allowed");

  if (ruleType === "isPaid") {
    return record.status === "paid";
  }
  return Number.isSafeInteger(record.totalCents)
      && record.totalCents >= 100000;
}
```

**Note for Node.js:** the `node:vm` module can create contexts to run JavaScript, but Node documentation does not consider it a security mechanism for running **untrusted code**. Do not use `vm.runInNewContext` and assume filesystem, network, or sandbox escapes are isolated. Running untrusted user scripts requires a separate hardened execution architecture, with appropriate runtime and OS boundary verification.

For browser-side JavaScript, CSP and web defenses have their own roles; avoiding `eval` also reduces the surface for DOM-based XSS. However, this lesson focuses on **script engines invoked by a backend or embedded application**.

## 11. Python eval/exec: empty __builtins__ is not a sandbox

A commonly seen fix:

```python
# DO NOT TREAT AS A SANDBOX for attacker-controlled expressions.
result = eval(untrusted_expression, {"__builtins__": {}}, {})
```

Although removing some built-ins changes the set of directly callable names, Python remains a language with an object model, introspection, and many indirect capabilities. Do not treat `{"__builtins__": {}}` as a security boundary for **untrusted code**.

For numeric-only use cases:

```python
def add_score(base_score, adjustment):
    if type(base_score) is not int or not (0 <= base_score <= 100):
        raise ValueError("Invalid base_score")
    if type(adjustment) is not int or not (-20 <= adjustment <= 20):
        raise ValueError("Invalid adjustment")
    return max(0, min(100, base_score + adjustment))
```

For more complex rules, use structured JSON with a schema as in section 6 or a parser/AST evaluator with an allowlist controlling each node. **Do not** run `eval` on the output of a "preliminarily validated" parser: a single remaining syntactic path can allow input to execute beyond intent.

When Python code runs inside a service process with filesystem read or network privileges, any pure-Python isolation within the same interpreter must be evaluated with extreme caution. For untrusted code, prefer **process/OS-level isolation**.

## 12. Sources from config, database, and jobs: second-order code injection

Not every dangerous source arrives directly from the current request. Consider this scenario:

```text
Day 1:
  API receives "formula" from a user and saves it with parameterized SQL.
  => Storage is safe from SQL injection.

Day 2:
  Background worker reads formula from the database.
  Script engine takes formula as source and executes it.
  => Stored code now executes with worker privileges.
```

This is a form of **second-order code injection**: data is stored successfully and only becomes dangerous upon **subsequent use**, when it crosses the data-to-code boundary.

Similar surfaces:

- Admin UI allowing edits to "custom business rules," which a scheduler then executes in a broad-privilege job.
- Configuration files imported from third parties containing script or expression snippets.
- Tenant template metadata used as template source rather than data.
- Systems automatically generating "suggested scripts" and auto-running them without approval.
- An artifact in object storage downloaded and executed because it carries an "approved" label set by the client.

**Audit signal:** input is initially stored as data, yet a later job path has `eval(scriptText)` or equivalent. SQL parameterization when saving data **does not** guarantee safety when the data becomes code.

If the product allows storing rules as scripts, define policies for **who may create, edit, approve, publish, and run** each artifact. If there is no genuine requirement for user-authored code, using a structured DSL eliminates most of this risk.

## 13. Host access, object capabilities, and script privileges

An embedded script engine does not run in a "vacuum." It may see:

- Bound variables;
- Objects, services, callbacks, filesystem handles, or loggers passed in by the application;
- Standard language APIs and loaded libraries/extensions;
- Process privileges, environment variables, tokens, network sockets, database connections;
- Engine state/caches from previous executions;
- Platform features enabling access to classes, modules, or host APIs.

Example of a binding that should not exist:

```java
// RISKY if running untrusted scripts:
bindings.put("databaseConnection", connection);
bindings.put("fileService", privilegedFileService);
bindings.put("sessionToken", currentSessionToken);
```

Even if the script is only supposed to use `price`, exposing a privileged object can open unintended method-call paths. A DTO containing only scalars or a restricted data copy can reduce direct access, but is **insufficient to sandbox untrusted code** when the engine has access to other host APIs.

### Questions to answer before enabling a script engine

1. Can the script invoke reflection or import arbitrary classes/modules?
2. Can it read the environment, files, process arguments, or credentials?
3. Can it spawn threads/processes or open network connections?
4. Can it call methods with side effects on bound objects?
5. Can it load plugins, packages, or modules outside an allowlist?
6. Can it mutate global engine state and affect subsequent executions?
7. Can it use loops, recursion, allocate excessive memory, or produce unbounded output?
8. Can it take tenant A's data and send it to a network/file sink readable by tenant B?

If answers are unclear, do not call it a "safe sandbox" merely because the engine has a few API-disabling options. You must **verify the product, version, host access features, and actual OS boundaries**.

## 14. When user-authored scripts are genuinely required: architectural isolation

A programming assignment grader or automation marketplace sometimes **must** run user-supplied source. In this case, do not embed the source directly into the API's JVM/Python/Node process holding database credentials.

Basic design:

```mermaid
flowchart LR
    A["API: authenticate, authorize, validate quota"] --> B["Job queue: source + minimal input"]
    B --> C["Isolated worker / sandbox"]
    C --> D["Low-privilege runner, no app secrets"]
    D --> E["Bounded output + status"]
    E --> F["Validate output + audit + return to correct tenant"]
```

**Isolation layers to evaluate per threat model:**

| Layer | Control examples | Why it is needed |
| --- | --- | --- |
| Identity | Dedicated user/UID, not privileged API account | Reduces filesystem and process privileges |
| Process isolation | Separate worker, do not run script in request process | Isolates crashes, state, and resources |
| Filesystem | Separate root/tmp, read-only mounts where possible, no secret mounts | Restricts file reading/writing |
| Network | Deny-by-default egress, allowlist genuinely needed services | Prevents internal access/exfiltration |
| Runtime/host API | Disable unnecessary file/class/method access, allowlist bindings | Reduces capabilities available in the engine |
| Resource limits | CPU, wall-clock, RAM, process count, output bytes | Limits DoS and infinite fork/spawn |
| Dependencies | Pinned runtime image/engine/plugin versions, controlled updates | Reduces package and extension risk |
| Lifecycle | Fresh workspace, wipe state after job, do not reuse secrets | Reduces cross-run leakage |
| Authorization | Job bound to principal/tenant/action, verified when fetching output | Prevents reading others' results |
| Monitoring | Event ID, engine version, outcome, reason code | Aids investigation without leaking secrets |

Containers **are not automatically complete sandboxes**. Privilege configuration, mounts, namespaces, seccomp/AppArmor/SELinux, device access, networking, and kernel significantly affect security. For high-risk untrusted workloads, consider microVMs or stronger isolation layers; they must be tested and operated as a true security boundary.

### Why in-process timeouts are insufficient

Calling `future.cancel(true)` or interrupting a thread does not guarantee every script engine stops immediately, especially when code has loops that do not check interrupts or is calling native/host APIs. For untrusted code, an **independent worker process** allows terminating the process and applying OS limits. Even then, subprocesses spawned by the worker, leftover files, quotas, and network activity must be handled.

All worker output is also **untrusted data**. Do not use that output as SQL text, shell commands, HTML scripts, or new code without sink-appropriate defenses.

## 15. Authorization for scripts and input data

Even when script source is controlled, users might attempt to:

- Invoke another tenant's rule;
- Edit rule content when only authorized to execute it;
- Run an old revoked version;
- Supply the rule with input referencing unauthorized files/records;
- Access output or logs of another job;
- Use a "manager" role in one tenant as system-wide admin privilege.

Therefore, separate permissions:

| Action | Typical permission to check |
| --- | --- |
| Create draft rule | `rules.create` within tenant |
| Edit rule | `rules.update` with ownership/workspace |
| Approve/promote to production | `rules.publish` with review policy |
| Execute rule | `rules.execute` on specific version |
| Read input data | Object-level read permission |
| Retrieve output/logs | Permission on job and tenant |
| Grant extra capability to rule | Dedicated admin privilege, not inherited from editor role |

**Are bindings from a trusted source?** A user might submit a valid `tenantId` they are not allowed to view. Passing it via `Bindings` prevents syntactic code injection, **not** BOLA. The service must check object and action permissions before feeding data into the script.

An easily overlooked point is **script registry integrity**: a record carrying `approved=true` written by a user request cannot be treated as approved. Authorization workflows, history/versioning, auditing, and storage/deployment protection for artifacts are required.

## 16. Engine state, thread safety, and cross-tenant leakage

Not every engine shares the same state model. Some script engines retain global variables, compiled script caches, classloaders, module caches, or separate contexts. Sharing an engine object across requests can cause:

- Script A writes a value to global scope, and Script B reads it in a subsequent run.
- Bindings/context for tenant A persist when tenant B's request arrives.
- A compiled script or rule cache key omits `tenantId`/`version` and picks the wrong artifact.
- Loggers/callbacks or credentials from a prior request are not cleared from context.
- An error/timeout leaves the engine in an indeterminate state while remaining pooled for reuse.

**Do not assume `ScriptEngine` is thread-safe.** In JSR-223, engine providers may advertise different threading characteristics; verify the implementation. Groovy, JavaScript engines, embedded Python interpreters, and other rule engines each have distinct context lifecycles and thread-management semantics.

Operational recommendations:

1. Script source is versioned by content and permission, **not** solely by a client-supplied name.
2. Use a dedicated execution context and bindings per call; pass only minimal data.
3. If caching compiled scripts, keys must incorporate artifact version, runtime version, and required scope.
4. Do not retain secrets/privileged host objects in global state longer than necessary.
5. Workers running untrusted scripts must reset/isolate state between jobs and discard errored workers.
6. Test interleaved tenant A/B requests repeatedly, including after exceptions, timeouts, or canceled jobs.

Separating contexts reduces accidental leaks, but **does not replace an OS sandbox** when source is untrusted.

## 17. Input validation, output encoding, and other injection types

**Validation** and **code/data separation** are two distinct layers:

- Checking types, enums, lengths, and ranges helps the API reject off-contract data and curb resource consumption.
- Keeping script source fixed / binding variables keeps values from being interpreted as code.
- Authorization decides who may execute, access input, and receive output.
- Resource isolation reduces consequences if a malicious script actually executes.
- Output encoding protects downstream sinks when results are rendered as HTML, JSON, or logs.

For instance, a script returns a string containing `<` or quotes. Inserting it directly into `innerHTML` can create **XSS**, even though the script engine itself had no injection. Concatenating script results into SQL or a shell command causes SQL/OS injection. Data **does not become trusted merely because it came from an executed script**.

### Comparing injections by where data is interpreted

| Sink | What does input become? | Primary mitigation |
| --- | --- | --- |
| SQL/HQL | Query clauses | Prepared statements, parameter binding, identifier allowlist |
| NoSQL/CQL | Query syntax or operators | Typed binding, server-defined query structure |
| Shell/CLI | Shell command or options | Avoid shell, argv, option/path validation |
| LDAP | Search filter/DN | Filter/RDN builders and context-aware escaping |
| XPath/XQuery | Predicates/paths/query expressions | Variable binding, expression allowlist |
| Template | Template source or expressions | Do not accept free-form templates, data binding, engine restrictions |
| Script engine | Executable source code/expressions | Do not eval data, fixed code + bindings, DSL/AST, sandbox when truly running code |
| HTML/DOM | Browser-interpreted markup/script | Output encoding, safe DOM APIs |

**There is no single universal `sanitize(input)` function for every sink.** Measures must fit the language and privileges of where data is used.

## 18. Logging and observability: avoid turning logs into a leak source

Rule-execution systems may need audit events for investigation:

```json
{
  "event": "rule.execution",
  "ruleId": "r-734",
  "ruleVersion": 12,
  "tenantId": "tenant-a",
  "executionId": "job-991",
  "outcome": "rejected",
  "reasonCode": "UNSUPPORTED_RULE_TYPE"
}
```

These fields must be determined or verified by the service; never take `tenantId` or `outcome` from the client as truth.

**Do not log entire** script sources, host objects, bindings, passwords, access tokens, database connection strings, or raw exceptions containing secrets. If storing source for audit or reproduction, define read access control, encrypted storage, retention, and sensitive data handling. Log content hashes, versions, engine versions, and timestamps rather than printing raw source into ordinary logs.

For failures due to syntax errors or runtime exceptions:

- Return errors with stable codes to the client; do not expose internal paths, classpaths, admin endpoints, or stack traces.
- Record inspection results and reasons in internal channels with sensitive data redacted.
- Monitor attempts to submit unauthorized sources, denied permissions, timeouts, and killed workers.
- Separate **invalid script** from **insufficient permissions** and **engine unavailable** in internal operations.
- Do not infinitely retry a script that has side effects or mutates state; define idempotency and transaction boundaries.

If a rule mutates data and then fails, a job retry may execute the side effect twice. Injection prevention does not replace transaction control, idempotency, or business consistency.

## 19. Script engine execution path audit checklist

During code review, answer these questions:

1. **What is the origin of the script source?** In-code constant, approved artifact, or user/tenant data?
2. **Are there code paths concatenating strings into source?** `eval(f"...")`, `exec("..." + value)`, `GroovyShell.evaluate(userText)`, `ScriptEngine.eval(scriptFromDb)`?
3. **When source is fixed, how is input passed as data?** Bindings, arguments, DTOs, or manual string substitution?
4. **Can the engine be eliminated?** Replaced with domain APIs, rule configurations, enums, or a filter DSL?
5. **If using a DSL, is the grammar/AST genuinely restricted?** Are imports, method calls, reflection, property paths, loops, and out-of-policy features blocked?
6. **Is input validated for type, size, depth, and quotas?** Are there CPU/RAM DoS risks?
7. **Who holds permissions over scripts/rules?** Are create, edit, approve, execute, and revoke permissions separated?
8. **What host access does the engine have?** Can it see DB connections, file services, network, environment, or secrets?
9. **Does untrusted code run in the API process?** If so, redesign isolation.
10. **Does the sandbox enforce real OS controls?** Identity, filesystem mounts, network, CPU/RAM/process counts, timeouts, and cleanup?
11. **Are contexts reused across tenants?** Have cache keys, binding/global state, and thread-safety been checked?
12. **Can second-order sources** such as databases/configs/queues be executed unexpectedly?
13. **Where does script output go?** Do HTML/DOM, SQL, shells, file paths, or logs require separate defenses?
14. **Do logs leak sources/bindings/secrets?** Do error responses expose config/stack traces?
15. **Do tests verify final behavior?** Not merely checking "engine throws syntax error."

Some APIs have very neutral names, such as `executeFormula()` or `evaluateExpression()`. Check the implementation: they might use safe arithmetic, or wrap an engine with broad execution privileges. **Assess by actual sink, not by function name.**

## 20. Test matrix for script engine input

Testing must occur in an **authorized environment**, without running untrusted code against production databases or workers with real secrets. For user-supplied executable code, use test sandboxes and dummy data.

| Scenario | Input or condition | Expected |
| --- | --- | --- |
| Valid input | `adjustment=5` | Computes accurately per rule |
| Type mismatch | Object/list/null instead of integer | Validation rejects, no source eval |
| Code-like string | Input contains parentheses, quotes, operators, keywords | Does not alter script source, rejected or handled as data |
| Very long string | Hundreds of KB or more | Rejected by size before parser |
| Unknown rule type | `kind="runCode"` | Rejected outside allowlist |
| Extra JSON field | Added `__proto__` or undefined field | Schema rejects / does not affect evaluator |
| Unknown operator | `op="call"`, sensitive field | AST/DSL rejects |
| Deeply nested DSL | Thousands of nested conditions | Bounded by depth/node count |
| Huge number | Very long integer, exponentiation/overflow | Bounded by type and business rules |
| Modified source | Attempt to edit script artifact without permission | Cannot publish/run unapproved version |
| Stored script | Job reads formula from database | Does not eval free-form data; uses DSL/verified artifact |
| Privileged binding object | Attempt to pass service/database handle | No capabilities outside allowlist |
| Cross-tenant | User A invokes B's rule/data | Denied at authorization |
| Revoked rule | Job references revoked version | Does not execute |
| Engine cache | Interleaved A/B requests | Does not retain variables/context from prior request |
| Runtime exception | Trusted script errors | Does not leak secrets/out-of-scope stack traces |
| Timeout | Test code loops long in sandbox | Worker limited/terminated, API does not hang |
| Large memory | Rule/task exceeds quota | Blocked by worker sandbox; proper cleanup |
| Network | Script attempts non-allowlisted network use | Blocked by policy |
| Filesystem | Script attempts to read outside sandbox area | Not granted permission |
| Logs | Binding holds fake secret | Fake secret does not appear in logs/responses |
| Output to web | Rule returns text containing markup | Rendered via output encoding/DOM text |
| Retry | Job fails after side effect | Does not duplicate off-contract mutations |

### Unit testing the source/bindings boundary

On the **trusted script** path, you can test with a fake/spying engine instead of the real engine, then verify:

```text
Expected source (invariant constant):
  baseScore + adjustment

Input:
  adjustment = a string containing code-like characters

Expected:
  validation rejects mistyped string before engine
  or (if feature truly accepts strings) engine receives it only as a bound value

Not allowed:
  source = "baseScore + (" + requestText + ")"
```

An integration test must verify actual outcomes, access permissions, state, and secret exposure. A test only showing that one payload causes `SyntaxError` **does not** prove all code injection is prevented; another input might still be executed by the engine.

## 21. Practical scenario: fee-calculation rule engine in a multi-tenant app

A SaaS service lets each organization configure processing fees. The client sends:

```json
{
  "tenantId": "tenant-b",
  "formula": "amountCents * 0.95",
  "recordId": "invoice-402"
}
```

Current code:

```python
# UNSAFE — illustrates multiple broken boundaries.
tenant = request_json["tenantId"]
formula = request_json["formula"]
invoice = database.find_invoice(request_json["recordId"])
context = {"amountCents": invoice.amount_cents, "tenant": tenant}

result = eval(formula, context)
database.update_invoice(invoice.id, int(result))
```

The worker uses a database account with permissions across all tenants and runs in the same process as the API, with accompanying credentials.

**Question:** What is code injection, and what is an authorization flaw? How should this be redesigned to support valid discounts without running client-supplied Python code?

**Solution guidance:**

1. **Code injection:** `formula` is taken directly from the request and passed to `eval()` as Python source. The `context` dictionary does not turn source into data.
2. **BOLA/authorization:** client-supplied `tenantId` and `recordId` do not prove permission over the invoice. Requires an authenticated principal, membership, and `invoice.update` permission on the object.
3. **Broad-privilege impact:** the worker holds credentials that can modify multiple tenants; if a script causes unintended effects, the blast radius is large. Scope DB roles and tasks to the authorized tenant.
4. **Replace script with data rule:** accept `kind="percentage"` and `basisPoints` with clear schema, bounds, and rounding; no free-form `formula` field.
5. **Execute domain API:** server computes results using safe integers/decimals; enforces discount caps, checks invoice status, updates inside a transaction, and audits.
6. **Separate rule-configuration permissions:** tenant managers can create drafts, while publish/run rights follow policy; records from another tenant must never be updated just because a rule is valid.
7. **Do not pass privileged host objects to an expression engine:** if a fixed script is still used, bind only minimal data and do not use an in-process runtime for user-authored code.
8. **Tests:** tenant A cannot modify B's invoice; code-like formulas are rejected as off-schema input; oversized rules are rejected; no source from requests reaches `eval`; no secrets leak; transaction updates/affected rows are accurate.

Fixed flow outline:

```text
HTTP { tenantId, recordId, rule: { kind, basisPoints, cap } }
  -> parse / schema validation
  -> authenticate principal
  -> authorize invoice.update within tenant
  -> load invoice matching owner/tenant
  -> validate rule fields and application permissions
  -> evaluate via fixed domain function (no eval/exec)
  -> transaction: scoped update, write audit
  -> return DTO containing permitted fields
```

If future needs genuinely require **user-authored scripts**, that must be a separate feature with an authorization workflow and an **isolated execution service** meeting the threat model, rather than "extending" the current pricing endpoint by accepting Python source from JSON.

## Takeaways

**Script engine input is the boundary between data and executable programs.** When code is managed by the application, keep **script source fixed** and pass values via binding/argument APIs rather than string concatenation; better yet, use **business functions, enums, structured rules, or DSL/AST allowlists** to avoid `eval`. If running user-written code is truly required, treat it as **untrusted-code execution**: requiring an authorization workflow, isolated workers, minimal host/OS privileges, zero application credentials, CPU/RAM/network/file limits, and monitoring. `Bindings`, `eval` with empty built-ins, restricted expression contexts, or an in-process VM **do not automatically become security sandboxes**. Test for code injection, second-order sources, tenant authorization, context leaks, and outputs flowing into other sinks, so data is never accidentally granted control over the program.
