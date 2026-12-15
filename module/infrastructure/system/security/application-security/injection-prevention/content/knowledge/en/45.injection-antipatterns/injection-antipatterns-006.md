# Eval Input: The Anti-Pattern That Turns Input Data into Executable Code

## 1. What Is Eval Input?

**Eval input** is the anti-pattern of feeding **text or data structures controllable by low-trust sources** into an API or mechanism that **interprets that content as executable code or expressions**. Classic examples include JavaScript `eval`/`Function`, Python `eval`/`exec`, Ruby `eval`, PHP `eval`, and shell `eval`. Closely related variants invoke dynamic scripting engines, compilers, templates-from-strings, or command interpreters to run source code assembled from input.

~~~text
UNTRUSTED DATA
  request field / URL parameter / message / file / database
       |
       v
  String concatenation or direct handoff
       |
       v
  eval / exec / dynamic code compiler
       |
       v
  Code runs with the application's runtime privileges
~~~

In the **SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION** module, the focus is injection flaws where untrusted data gets interpreted as **commands, queries, or syntax**. This spans SQL/NoSQL, OS commands, LDAP, XPath, templates, XSS, and prompt injection, alongside parameterization, output encoding, testing, and context-aware defenses. **Eval input** is an especially direct anti-pattern: rather than merely altering a query's structure, input can become **source code of the application's own language**.

> **Foundational principle:** If business requirements only call for **data, an arithmetic calculation, a filter, or selecting an action**, never use general-purpose `eval` to turn strings into programs. Use a **bounded-grammar parser, typed API, or server-owned dispatcher**.

### 1.1. What You Will Learn

1. Detect the **input -> eval sink** anti-pattern, including via helpers, caches, persisted data, and LLM tools.
2. Distinguish eval, parsing, deserialization, compilation, interpreters, template rendering, and SQL execution.
3. Explain why **character blacklists, escaping quotes, or disabling a few globals** do not turn `eval` into a safe sandbox.
4. Replace `eval` in JavaScript/Node, Python, Ruby, PHP, shell, and script-engine runtimes.
5. Design **allowlisted operations**, strict JSON/DTOs, node-allowlisted ASTs, and minimal expression DSLs.
6. Recognize when **executing user-written code** is a genuine product requirement demanding out-of-process isolation.
7. Protect actor permissions, tenant isolation, file/network access, secrets, and side effects.
8. Write unit/integration tests proving **`eval` is never invoked**, out-of-grammar inputs are rejected, and unauthorized side effects never occur.
9. Design code reviews, SAST rules, CI gates, logging, telemetry, and migration plans.
10. Avoid "fixing" RCE only to introduce logic bugs or new DoS vectors when replacing `eval` with a simpler parser.

### 1.2. "Eval" Is a Behavioral Label, Not Just a Function Name

A project without a function literally named `eval` can still suffer from the anti-pattern if it compiles **user-influenced strings** into programs via `new Function`, `exec`, script engines, dynamic imports from uncontrolled paths, or shell `-c`. Conversely, a library method named `evaluate` that only computes a **server-owned typed AST** is not automatically code injection. Always inspect **inputs, grammar, execution privileges, and actual APIs**.

## 2. How Does Eval Turn "Data" into "Code"?

### 2.1. Valid Data Does Not Carry Control Authority

An input `"2 + 3"` might be display text, a simple calculation, a filter component, or **expression code**. The **application itself** must decide how to interpret it per contract. Using `eval` hands the entire programming language's grammar to the input source instead of only the two permitted operations.

### 2.2. Interpreters Offer Far More Capability Than Business Logic Needs

~~~python
# Do not use eval for a calculator accepting raw strings.
expression = request_json["expression"]
result = eval(expression)
~~~

A calculator adding/subtracting two numbers needs no full Python runtime. `eval` can access names, calls, attributes, and rich syntax within its context; severity varies with runtime, globals/locals, and exposed objects, yet **the security boundary has already shifted**.

### 2.3. Code Execution Differs from Validation Bypass

Once input runs as code, impact can include **reading files, reaching internal services, triggering side effects, burning CPU/memory, mutating data, or disclosing secrets** according to process privileges. Not every test input triggers every effect; verify **permissions, reachability, and environment** before assigning severity.

### 2.4. Runtime Privileges Bound Damage

A low-privilege process holding zero secrets and blocked from networking suffers less damage than one carrying admin DB tokens. Still, **least privilege does not make evaluating untrusted code in-process safe**; wrong results, DoS, and abuse of remaining resources still occur.

## 3. Data-to-Code Trust Boundaries

### 3.1. Trust Levels

| Source | Example | Permitted Control |
| --- | --- | --- |
| Reviewed source code | Function constants, fixed command maps. | Designed application operations. |
| Server-owned configuration | Reviewed enums/rulesets with access-controlled edits. | Policy-approved scope only. |
| Authenticated user request | Form fields, search filters, calculator input. | Data values and features within privileges. |
| Partner/imported file | CSV, JSON, XML, template text, records. | Validated data, never alters program code. |
| DB/cache/queue | Stored content potentially originating externally. | Does not automatically become trusted source code. |
| Web/RAG/LLM output | Model/tool text or proposals. | Data/proposal, never permission to execute code. |

### 3.2. Tainted Values Do Not Become "Clean" Through Intermediaries

An HTTP string can be JSON-serialized, saved to a DB, queued, and read by a worker. If the worker calls `eval(record.rule)`, the trust boundary remains exposed. **Stored input** stays low-trust based on provenance and editability, not storage location.

### 3.3. Typical Dataflow Diagram

~~~mermaid
flowchart TD
    U["HTTP / user file / partner API"] --> P["Parse data"]
    P --> S["DB / queue / cache"]
    S --> W["Worker / admin panel"]
    W --> D{"How is value used?"}
    D -->|"Typed data"| V["Schema and business validation"]
    D -->|"Executable source"| E["eval / exec / compiler / shell"]
    E --> R["Runtime privileges and side effects"]
    V --> A["Approved operation dispatcher"]
    A --> B["Resource authorization"]
    B --> C["Bounded execution"]
~~~

### 3.4. Input Validation Does Not Make Strings Safe Code

A regex `^[a-zA-Z0-9_]+$` strips some punctuation yet does not prove an expression safe across engines/contexts; it may still allow **names** referencing unintended objects, or another path may use the string after decoding/concatenation. For code execution, the default rule is **never passing untrusted text to `eval`**.

## 4. Common Disguises of Eval Input

### 4.1. Quick Calculator

"Just compute `price * quantity`," implemented via `eval(userExpression)`. Use a bounded arithmetic parser or typed multiplication, never Python/JavaScript code.

### 4.2. Database-Stored Validation Rules

"Admins configure rules as strings," then the app evaluates them on every request. If admin UIs, partner imports, or DB rows are controllable, this becomes **stored code injection**.

### 4.3. Generic Event Handlers

A webhook sends `{"action":"...", "expression":"..."}`; the server stitches a function body and invokes a dynamic compiler. For a fixed set of actions, use a **typed dispatcher**.

### 4.4. Data Parsing Shortcuts

A JSON-like payload gets fed to `eval` because it "looks like an object literal." Use a **JSON parser** matching the grammar and schema; never use an entire programming language's parser to save a few lines.

### 4.5. User-Supplied Templates

Users control template source, and the app compiles/renders with an engine permitting helpers, code execution, or file access. This creates **SSTI** or dynamic code evaluation; stick to server-owned templates or isolated, capability-bounded template DSLs.

### 4.6. Dynamic Queries

Users send string filters evaluated via `eval` and converted into SQL/NoSQL queries. This introduces **two interpreter boundaries**: code evaluation first, SQL/NoSQL grammar second. Use server-built typed filter ASTs.

### 4.7. Model-Generated Automation

An LLM outputs a JavaScript/Python snippet to "solve the task"; orchestration executes `eval(modelOutput)`. Model text is exposed to user prompts and retrieved documents, creating a **data-to-code execution path**. Enforce typed tool calls with schema and host authorization.

## 5. Sources and Sinks to Spot in Code Reviews

### 5.1. Source Candidates

- `req.query`, `req.body`, headers, and cookies.
- JSON properties holding `expr`, `formula`, `script`, `callback`, `rule`, `condition`.
- CLI arguments and partner/user-editable env/configs.
- File contents, DB values, queue messages, URL responses.
- User-uploaded templates, email attachments, search snippets.
- LLM outputs, tool results, prompt-generated "code blocks."

### 5.2. Execution Sinks

| Runtime | Notable Sinks | Notes |
| --- | --- | --- |
| JavaScript | `eval`, `Function` constructor. | Dynamic JS source, potential global access. |
| Browser JavaScript | `setTimeout(string)`, `setInterval(string)`. | String handlers run as code in supporting browser APIs. |
| Python | `eval`, `exec`, `compile` + execute. | `eval` for expressions; `exec` for statement suites. |
| Ruby | `eval`, string `instance_eval`/`class_eval`. | Execution context varies by API/receiver. |
| PHP | String `eval`. | Executes PHP code under process context. |
| Shell | `eval`, `bash -c`/`sh -c` with untrusted text. | Shell grammar, expansions, command invocation. |
| Java | `ScriptEngine.eval` when an engine is installed. | Support, permissions, and engines vary by version. |
| .NET | Roslyn scripting/dynamic compilation where used. | Do not confuse with typed expression trees. |
| Templates | Compiling/rendering *source* from user strings. | Risk of SSTI depending on engine/sandbox/extensions. |

### 5.3. Function Names Hidden Behind Wrappers

~~~javascript
function evaluateRule(value) {
  return Function("return (" + value + ")")();
}

// Still dynamic code execution, even though callers only see evaluateRule.
const chosen = evaluateRule(request.query.rule);
~~~

Reviews must trace down to the **actual sink**, never stopping at safe-sounding helper names.

### 5.4. Evidence to Collect

Record source, trust owner, transformations, source-concatenation site, execution context, actual capabilities (file/network/DB), protected actions, and side effects. An `eval` inside an illustrative test fixture does not share the exposure of `eval(req.body.rule)` on a public endpoint.

## 6. Eval Is Not JSON Parsing

### 6.1. Two Distinct Operations

~~~javascript
// DO NOT DO THIS:
const payload = eval("(" + requestText + ")");

// DO THIS when the contract is JSON:
const payload = JSON.parse(requestText);
~~~

`JSON.parse` parses only JSON grammar (assuming JSON text); it **never executes JavaScript code** like `eval`. Still, parsed JSON can hold dangerous keys/values when **later steps** merge objects, pass query operators, or use values as templates or paths. Pair JSON parsing with **schema, type, length, unknown-field, and authorization checks**.

### 6.2. Valid JSON Does Not Equal a Valid Command

~~~json
{
  "operation": "delete",
  "resourceId": "record-123"
}
~~~

This is valid JSON data; the server must still check whether the user holds **delete permission** on that resource. `JSON.parse` grants no privileges, and `operation` must never dynamically look up arbitrary functions in global namespaces.

### 6.3. JavaScript Object Literals Differ from JSON

JSON forbids function calls, unquoted keys, comments, and arbitrary JS expressions. If input fails JSON parsing, **never fall back to `eval`** for "compatibility"; enforce client conformance or build a dedicated bounded parser.

### 6.4. Parser Output Is Data, Not Trusted Configuration

JSON objects containing `"__proto__"`, `"constructor"`, or similar keys can trigger risks during **deep merges/assignments** depending on implementation. `JSON.parse` alone does not prove prototype pollution; audit **consumption/merge paths**, typed DTOs, and allowlisted fields.

## 7. Eval Differs from Controlled AST Interpreters and DSLs

### 7.1. What Is an AST?

An **Abstract Syntax Tree (AST)** structurally represents an expression or program. You can parse input into an AST and **allow only predefined node types**, such as integers, addition, and multiplication. Crucially: **never pass the AST to a full language compiler/eval after "checking" it** unless verification covers all syntax and capabilities.

### 7.2. A DSL Can Be the Right Choice

A **Domain-Specific Language (DSL)** is a small language tailored to business logic, such as:

~~~text
Field comparison:
  status == "open"
  amount >= 100

Allowed boolean operators:
  AND
  OR

No:
  function calls
  attribute traversal
  imports
  reflection
  shell commands
  arbitrary loops
~~~

The parser/semantic validator transforms the DSL into a **typed filter AST**, evaluated by a server-owned interpreter or parameterized query builder. DSLs are not automatically safe: grammar, resource limits, and operation permissions still demand review.

### 7.3. Proper Parsers Never Execute Input

A parser turns `1 + 2` into `Add(Int(1), Int(2))`; code-written evaluators perform bounded integer addition. Input gains zero ability to invoke arbitrary functions in the process.

### 7.4. AST Validation Must Be Recursive and Bounded

Long node lists, deep nesting, or operations over giant numbers can still cause DoS. Enforce **max input bytes, max AST nodes/depth, type/range limits, evaluation time/step caps, and output size caps**.

### 7.5. Do Not Confuse Code Objects with Data ASTs

Python `compile(source, ..., "eval")` followed by `eval(compiled)` still runs Python source. "Already compiled" is not a safety transformation.

## 8. JavaScript: `eval` Executes Source Strings

### 8.1. Anti-Pattern Example

~~~javascript
// DO NOT DO THIS: input can control JavaScript source.
function calculate(requestBody) {
  return eval(requestBody.formula);
}
~~~

A pricing calculator needs **typed numeric inputs or a tiny arithmetic parser**, never the full JavaScript grammar.

### 8.2. Direct vs Indirect Eval

JavaScript distinguishes **direct eval** from **indirect eval** (regarding scope), yet both execute strings as code. Switching from `eval(code)` to `(0, eval)(code)` **does not eliminate RCE risk** on untrusted code.

### 8.3. Effect of Strict Mode

Strict mode changes certain scoping semantics yet **never turns `eval` over untrusted source into a safe parser**. Reviews evaluate code execution capability and exposed resources.

### 8.4. Never Use Eval Just to Read Properties

~~~javascript
// DO NOT DO THIS:
const value = eval("object." + fieldName);

// For allowlisted own-properties:
const allowedFields = new Set(["id", "status", "title"]);
if (!allowedFields.has(fieldName)) {
  throw new Error("Unsupported field");
}
if (!Object.hasOwn(object, fieldName)) {
  throw new Error("Missing field");
}
const value = object[fieldName];
~~~

`Object.hasOwn` is available in modern JS runtimes; check compatibility before deployment. Never allow users to access arbitrary prototype properties or invoke arbitrary methods simply because `eval` was removed.

## 9. JavaScript `new Function` Is Not a Sandbox

### 9.1. Source Code Generated at Runtime

~~~javascript
// DO NOT DO THIS:
function buildPredicate(userExpression) {
  return new Function("record", "return " + userExpression);
}
~~~

The `Function` constructor **compiles strings into JavaScript source**. Having different global-scope behavior from direct `eval` is not a security control. If requests influence `userExpression`, users can alter grammar and program logic.

### 9.2. Pass Data Only into Code-Owned Functions

~~~javascript
function isEligible(record, policy) {
  if (!record || !policy) return false;

  const { minAmount, requiredStatus } = policy;

  return Number.isFinite(record.amount)
    && record.amount >= minAmount
    && record.status === requiredStatus;
}
~~~

`policy` must pass schema validation and originate from **authorized config sources**; this example is simplified and does not replace business authorization.

### 9.3. Function Templates and String Escaping

~~~javascript
// DO NOT DO THIS:
const fn = new Function(
  "user",
  "return user.name === '" + suppliedName + "'"
);
~~~

Escaping quotes in one spot never builds a **reliable security boundary** when assembling source code: backslashes, Unicode, comments, and adjacent grammar remain fragile. **Keep data strictly as arguments**, never interpolated into function bodies.

### 9.4. Dynamic Property Lookup ≠ Dynamic Code

`handlerMap[action]` can serve as a **safe dispatch pattern** when `action` is allowlisted as an own property and handlers never treat input as code. Conversely, `globalThis[action](...)` over arbitrary actions grants excessive capability even without `eval`.

## 10. JavaScript Timers and String-Based Callbacks

### 10.1. Browser APIs May Accept Strings as Code

~~~javascript
// DO NOT DO THIS in browsers: string handlers execute as code.
window.setTimeout(userSuppliedCode, 1000);

// When the app simply needs an existing callback:
window.setTimeout(() => {
  refreshStatus();
}, 1000);
~~~

In browsers, passing string arguments to `setTimeout`/`setInterval` triggers dynamic code evaluation. **Modern Node.js timers require function callbacks**; never apply browser examples assuming `setTimeout(string)` executes everywhere in Node.

### 10.2. Dynamic Action Names Must Come from an Allowlist

~~~javascript
const ACTIONS = Object.freeze({
  refresh: () => refreshStatus(),
  hideNotice: () => hideNotice()
});

function scheduleAllowedAction(actionName, delayMs) {
  if (!Object.hasOwn(ACTIONS, actionName)) {
    throw new Error("Unsupported action");
  }
  if (!Number.isInteger(delayMs) ||
      delayMs < 0 || delayMs > 5000) {
    throw new Error("Invalid delay");
  }

  setTimeout(ACTIONS[actionName], delayMs);
}
~~~

Real systems must also verify **actor permissions** per action; presence in an allowlist never authorizes every caller. Callbacks should carry minimal capability.

### 10.3. CSP `unsafe-eval` Is Defense in Depth

Content Security Policy curbs eval-like sinks in browsers; omit `'unsafe-eval'` whenever possible. Yet CSP **never protects Node.js server code** and never replaces removing dynamic-code sinks. Always test browser, framework, build-tool, and third-party compatibility when tightening CSP.

### 10.4. Eval Hidden by Frameworks

Legacy widgets defining callbacks via strings, templates embedding inline JavaScript, or data attributes fed by libraries into `Function` all evaluate code. Audit frameworks/runtimes as well, not only literal `eval(` calls in app code.

## 11. Node.js `vm` Is Not by Itself a Security Boundary

### 11.1. Contexts vs Sandboxes

Node.js provides `node:vm` to compile/run JavaScript inside separate contexts. Useful for internal tooling, it **must not be treated as a safe sandbox for arbitrary untrusted code**. Context isolation differs fundamentally from OS process/container isolation.

~~~javascript
// DO NOT treat as a safe sandbox for arbitrary user input.
import vm from "node:vm";

function runUserSource(source) {
  return vm.runInNewContext(source, {}, {
    timeout: 50
  });
}
~~~

### 11.2. Why VM `timeout` Falls Short

A call timeout stops certain synchronous loops, yet **does not unconditionally bound async callbacks, microtasks, external capabilities, memory consumption, or runtime escapes**. Behavior depends on Node version, options, and context wiring; never skip sandbox evaluation.

### 11.3. Objects Placed in Context Carry Capabilities

If the host passes an object exposing network, DB, or file methods into the context, code inside the VM can invoke them per the API. "Plain JSON data" and "objects with callable methods" belong to different trust tiers.

### 11.4. Never Put Authorization Decisions Inside a VM

Do not populate a `vm` context with cross-tenant access and rely on untrusted script code checking `user.tenantId`. Authentication, actor scoping, and resource authorization must stay in the **trusted host layer**.

### 11.5. When Running Untrusted JS Is Truly Required

Run inside **worker processes/containers/microVMs** using unprivileged users, restricted filesystems/networks, CPU/memory/time/IO quotas, and bounded tools/outputs. Patch runtimes and monitor escape risks continuously. This fits genuine "run code" products, never form parsing.

## 12. Python `eval`: Expressions Are Not Plain Data

### 12.1. Common Anti-Pattern

~~~python
# DO NOT DO THIS:
def compute_price(request_data: dict):
    user_formula = request_data["formula"]
    return eval(user_formula)
~~~

`eval` accepts Python expression grammar and names in scope. Never hand over those capabilities when business logic simply multiplies or checks pricing tiers.

### 12.2. Use Typed Operations When Business Rules Are Fixed

~~~python
from decimal import Decimal, InvalidOperation

def calculate_total(unit_price: str, quantity: int) -> Decimal:
    if type(unit_price) is not str or len(unit_price) > 32:
        raise ValueError("Invalid price")
    if type(quantity) is not int or not 1 <= quantity <= 1000:
        raise ValueError("Invalid quantity")

    try:
        price = Decimal(unit_price)
    except InvalidOperation as exc:
        raise ValueError("Invalid decimal price") from exc

    if not price.is_finite() or not Decimal("0") <= price <= Decimal("1000000"):
        raise ValueError("Price out of range")

    return price * quantity
~~~

`Decimal` handles decimal arithmetic appropriately; real financial apps still require **currency minor units, rounding rules, limits, and trusted pricing authority**. Client-submitted unit prices are rarely authoritative.

### 12.3. Do Not Equate Expression Syntax with Evaluation Rights

`"subtotal * rate"` describes a proposed formula. The app can take `subtotal` and `rate` as **typed numbers** and compute in code without accepting arbitrary Python attribute traversal or function calls.

### 12.4. Do Not Trust Storage Locations

Formulas authored by product admins carry different trust from customer uploads. Without tight controls on who writes DB rules, `eval(db_record.formula)` turns into **stored code execution**, potentially firing later in a privileged background worker.

## 13. Python `exec` and `compile`: Broader Capabilities Than `eval`

### 13.1. Expressions vs Statement Suites

- `eval(source)` evaluates a Python expression.
- `exec(source)` executes a suite of Python statements.
- `compile(source, filename, mode)` builds a code object; passing it to `eval`/`exec` remains code execution.

~~~python
# DO NOT DO THIS:
rule_script = uploaded_json["script"]
exec(rule_script)
~~~

A `script` value never gains permission to run inside a worker simply because it arrived wrapped in JSON.

### 13.2. Dynamic Configuration Needs No Python Statements

To express "notify when an order crosses a threshold," store a typed record:

~~~json
{
  "event": "order.created",
  "condition": {
    "field": "total",
    "operator": "gte",
    "value": 1000
  },
  "action": {
    "type": "notify_owner"
  }
}
~~~

The server validates `event`, `field`, `operator`, numeric ranges, action rights, and ownership. **Never** construct `"if order.total >= 1000: notify_owner()"` and call `exec`.

### 13.3. Compile-Only Still Needs Resource Budgets

Parsing/compiling huge or complex inputs burns memory and CPU prior to execution. Products accepting real code submissions require **source size caps, parse/compile quotas, syntax restrictions, and isolated execution**.

### 13.4. A "Compiler Warning" Does Not Create a Sandbox

An analyzer seeing no obvious dangerous calls does not prove a script stays benign: reflection, dynamic imports, object graphs, and library gadgets bypass blacklists easily. Avoid running client-supplied source in the application process.

## 14. Restricted Globals and `__builtins__` Do Not Replace Sandboxes

### 14.1. False-Security Fixes

~~~python
# DO NOT USE as a security sandbox for arbitrary input:
eval(expression, {"__builtins__": {}}, {})
~~~

This strips standard builtins yet **is not a reliable isolation boundary for user-supplied Python source**. Python's object model, passed objects, introspection features, and cross-version changes make name/global blacklists porous.

### 14.2. Object Capabilities Leak Through Locals

~~~python
# DO NOT DO THIS:
context = {
    "user": user,
    "db": database_handle,
    "secrets": configuration,
}
result = eval(user_expression, {"__builtins__": {}}, context)
~~~

Here `db` and `secrets` expose sensitive capabilities/data right inside the execution context. Restricting builtins cannot undo handing those handles to an untrusted evaluator.

### 14.3. Checking Only for Dots or Parentheses Fails

Blacklists blocking `"."`, `"("`, `"__"`, or `import` accidentally reject valid uses while missing encodings, string concatenation, aliases, and alternate syntax.

### 14.4. If You Need Only Addition, Reject Everything Else at the Grammar

When the AST allows solely `Constant(int)` and `Add/Sub/Mult`, inputs with calls/names/attributes get **rejected at the grammar level**. That model differs sharply from "run arbitrary Python while hiding a few functions."

### 14.5. Exception Handlers Never Undo Executed Side Effects

~~~python
# DO NOT DO THIS:
try:
    result = eval(untrusted_expression)
except Exception:
    result = None
~~~

Catching an exception after evaluation never rolls back file, network, or DB actions triggered beforehand. Security controls must run **before code or side effects execute**.

## 15. Python `ast.literal_eval` and Its Proper Boundaries

### 15.1. Literal Parsers Are Not General Eval

`ast.literal_eval` parses a subset of Python literals—strings, numbers, tuples, lists, dicts, booleans, and `None`; it **never executes arbitrary calls or imports like `eval`**. It can suit limited Python-literal parsing from constrained sources.

~~~python
import ast

def parse_small_python_literal(text: str):
    if type(text) is not str or len(text) > 2048:
        raise ValueError("Input too large")

    return ast.literal_eval(text)
~~~

### 15.2. It Is Not a JSON Parser

`ast.literal_eval` accepts Python constructs absent from JSON (single-quoted strings, tuples, `None`) while rejecting standard JSON syntax. For JSON API contracts, use `json.loads` with strict schemas—never fall back to `literal_eval`.

### 15.3. Resource Risks Remain

Deeply nested or massive literals can trigger **memory exhaustion, recursion/stack issues, or CPU spikes** depending on Python version and input. Length caps help yet do not eliminate resource abuse entirely. Low-trust inputs still benefit from **depth/node bounds, process quotas, and hardened parsing** if complexity rises.

### 15.4. Always Validate Schema Post-Parse

~~~python
def parse_allowed_flags(raw: str):
    if len(raw) > 256:
        raise ValueError("Too long")

    value = ast.literal_eval(raw)
    if type(value) is not dict:
        raise ValueError("Expected dict")

    if set(value) != {"enabled", "mode"}:
        raise ValueError("Wrong fields")

    if type(value["enabled"]) is not bool:
        raise ValueError("Expected boolean")

    if value["mode"] not in ("basic", "strict"):
        raise ValueError("Unsupported mode")

    return value
~~~

This illustrates legacy Python-literal inputs; **avoid designing new endpoints taking Python literals** when JSON works. `ast.literal_eval` also checks zero permissions or tenant scope.

## 16. Python JSON Parsing Is Insufficient If Schemas Are Loose

### 16.1. Never Widen Grammar with an Eval Fallback

~~~python
# DO NOT DO THIS:
try:
    data = json.loads(raw)
except json.JSONDecodeError:
    data = eval(raw)
~~~

Malformed JSON must be rejected (or parsed via a dedicated bounded protocol parser), never promoted into Python expressions to "forgive client mistakes."

### 16.2. Strict Decoding and Schema

~~~python
import json

def decode_profile_json(raw: bytes):
    if len(raw) > 4096:
        raise ValueError("Body too large")

    text = raw.decode("utf-8", errors="strict")
    data = json.loads(
        text,
        parse_constant=lambda _: (_ for _ in ()).throw(
            ValueError("Non-finite number not allowed")
        )
    )

    if type(data) is not dict:
        raise ValueError("Expected object")

    allowed = {"displayName", "notifications"}
    if set(data) != allowed:
        raise ValueError("Unsupported or missing fields")

    if type(data["displayName"]) is not str:
        raise ValueError("Invalid name")
    if len(data["displayName"]) > 100:
        raise ValueError("Name too long")
    if type(data["notifications"]) is not bool:
        raise ValueError("Invalid notifications")

    return data
~~~

Python's default `json.loads` accepts non-standard extensions like `NaN`/`Infinity`; `parse_constant` above rejects non-finite constants. Even so, this snippet **does not reject duplicate keys**, does not cap nesting depth inside the parser, and does not replace ingress/proxy body limits. Production contracts need parsers/validators closing those gaps.

### 16.3. Unknown Fields and Mass Assignment

Handlers doing `user.__dict__.update(data)` risk overwriting privileged attributes under loose schemas. Parsing JSON never verifies authorization; map only **approved writable fields** and check actor/resource rights.

### 16.4. Nested Objects Also Need Contracts

A `filter` object field might carry NoSQL operators; a `template` field might trigger SSTI if compiled; a `callback` field might hit `eval` downstream. Validate schemas down to **every nested level**.

## 17. Typed Dispatchers Instead of Dynamic Invocation

### 17.1. Scenario: Server Receives an Action Name

An API lets users trigger `preview`, `save_draft`, or `submit`. Never call `eval(actionName + "(...)")` or invoke arbitrary methods by reflection to "avoid if-else."

### 17.2. Allowlisted Dispatcher

~~~python
from enum import Enum

class Action(str, Enum):
    PREVIEW = "preview"
    SAVE_DRAFT = "save_draft"
    SUBMIT = "submit"

def execute_action(action: Action, actor, payload, services):
    # Host checks authorization from authenticated actor, never payload.
    if action is Action.PREVIEW:
        return services.preview(actor, payload)

    if action is Action.SAVE_DRAFT:
        services.authorize(actor, "draft:write", payload["documentId"])
        return services.save_draft(actor, payload)

    if action is Action.SUBMIT:
        services.authorize(actor, "document:submit", payload["documentId"])
        return services.submit(actor, payload)

    raise ValueError("Unsupported action")
~~~

Parse `Action` strictly into the valid enum before dispatching; pass `payload` through a schema/typed DTO; enforce own-resource authorization inside service methods. Enums never replace permission checks.

### 17.3. Never Pass Raw Method Names to Dispatchers

~~~python
# DO NOT DO THIS:
method = getattr(services, request_json["action"])
return method(request_json["args"])
~~~

`getattr` is not `eval`, yet it lets callers **pick arbitrary methods/capabilities** when unallowlisted. The broader anti-pattern behind eval input is **untrusted data selecting privileged behavior**.

### 17.4. Policy-as-Code Is Safer

Represent policy rules as **typed records** holding schema-checked `event`, `condition`, and `action`. The policy engine owns evaluators and side-effect capabilities. `"action":"send_all_files"` cannot execute if absent from the registry and unpermitted for the actor.

## 18. DSL Calculators: Design the Grammar Before Coding

### 18.1. Business Need

Suppose formulas look like:

~~~text
14 + 2 * (3 - 1)
~~~

The DSL contract can specify: **integer constants within [-1000000, 1000000]**, operators `+`, `-`, `*`, parentheses, and optional unary signs. Disallow names, calls, attributes, exponentiation, slicing, comprehensions, and imports.

### 18.2. Valid Syntax Tree

~~~mermaid
flowchart TD
    A["Add"] --> B["Int 14"]
    A --> C["Multiply"]
    C --> D["Int 2"]
    C --> E["Subtract"]
    E --> F["Int 3"]
    E --> G["Int 1"]
~~~

### 18.3. Pre-Evaluation Limits

- Max source chars/bytes.
- Max AST nodes and maximum nesting depth.
- Max integer bit-length/value range per step.
- Max operation count and total work deadline for custom engines.
- Max output size and typed errors.
- Reject all nodes/operations outside the allowlist.

### 18.4. Never Validate an AST Only to Call Python Eval Afterward

Post-validation, **interpret only the allowed nodes directly**. Never run `eval(compile(ast_tree, ...))` in an educational example claiming "no path to the Python runtime." In production, cap parse-time resource consumption via input bounds and process isolation when handling untrusted input at scale.

## 19. Allowlisted Python AST Evaluator: Compact Example

### 19.1. Reference Implementation

~~~python
import ast

MAX_EXPRESSION_CHARS = 128
MAX_NODES = 40
MAX_DEPTH = 12
MAX_ABS_VALUE = 1_000_000

def safe_integer_expression(expression: str) -> int:
    if type(expression) is not str:
        raise ValueError("Expression must be a string")
    if not 1 <= len(expression) <= MAX_EXPRESSION_CHARS:
        raise ValueError("Expression length exceeded")

    tree = ast.parse(expression, mode="eval")
    if sum(1 for _ in ast.walk(tree)) > MAX_NODES:
        raise ValueError("Too many nodes")

    def checked(value):
        if type(value) is not int:
            raise ValueError("Only integers allowed")
        if abs(value) > MAX_ABS_VALUE:
            raise ValueError("Value out of range")
        return value

    def visit(node, depth=0):
        if depth > MAX_DEPTH:
            raise ValueError("AST too deep")

        if type(node) is ast.Expression:
            return visit(node.body, depth + 1)

        if type(node) is ast.Constant and type(node.value) is int:
            return checked(node.value)

        if type(node) is ast.UnaryOp:
            value = visit(node.operand, depth + 1)
            if type(node.op) is ast.UAdd:
                return checked(value)
            if type(node.op) is ast.USub:
                return checked(-value)
            raise ValueError("Unsupported unary operator")

        if type(node) is ast.BinOp:
            a = visit(node.left, depth + 1)
            b = visit(node.right, depth + 1)
            if type(node.op) is ast.Add:
                return checked(a + b)
            if type(node.op) is ast.Sub:
                return checked(a - b)
            if type(node.op) is ast.Mult:
                return checked(a * b)
            raise ValueError("Unsupported binary operator")

        raise ValueError("Unsupported expression syntax")

    return visit(tree)
~~~

### 19.2. Inputs Rejected

The parser can produce `ast.Call`, `ast.Name`, `ast.Attribute`, `ast.Subscript`, `ast.ListComp`, and more; lacking matching branches, the visitor rejects them all. `bool` is blocked since `type(True) is not int`. Division, exponentiation, floats, and function calls fall outside the DSL.

### 19.3. Resource Bounds

Node counts and depth are verified post-parse, yet `ast.parse` itself consumes resources. Hence bounding **source length** up front is vital. Production deployments can substitute custom bounded parsers and add **process CPU/memory quotas** for large/hostile workloads; never claim a 40-line snippet is a universal sandbox.

### 19.4. Semantics Are Part of the Security Contract

`MAX_ABS_VALUE` rejects overflowing arithmetic; never silently clamp values when accuracy matters. When floating point, money, or percentages are needed, specify **typed semantics and rounding** instead of opening full Python grammar.

### 19.5. Never Fall Back to Code Evaluation

If an expression fails validation for unsupported syntax, never "try evaluating with `eval`" to appease user complaints. Doing so invalidates the entire DSL boundary.

## 20. Testing DSLs and Separating Syntax, Semantics, and Authorization

### 20.1. Testing an Eval-Free Evaluator

~~~python
import pytest

@pytest.mark.parametrize(
    ("source", "expected"),
    [
        ("2+3", 5),
        ("2+3*4", 14),
        ("(2+3)*4", 20),
        ("-4+6", 2),
        ("1_000 - 1", 999),
    ],
)
def test_safe_calculator_valid(source, expected):
    assert safe_integer_expression(source) == expected

@pytest.mark.parametrize(
    "source",
    [
        "max(1,2)",
        "value + 1",
        "item.price",
        "[1, 2, 3]",
        "2 ** 4",
        "1 / 2",
        "True",
        "10 * 1000000",
    ],
)
def test_safe_calculator_rejects_unsupported(source):
    with pytest.raises(ValueError):
        safe_integer_expression(source)
~~~

**Note:** `ast.parse` raises `SyntaxError` on malformed syntax prior to visiting nodes. In production APIs, **normalize parse errors** into public validation errors omitting sensitive details rather than catching `ValueError` alone. These fixtures unit-test grammar only, not resource/policy authorization.

### 20.2. Adding Malformed Input and Resource-Limit Tests

~~~python
def test_excessive_expression_length_rejected():
    source = "1+" * 100
    with pytest.raises(ValueError):
        safe_integer_expression(source)

def test_large_intermediate_value_rejected():
    with pytest.raises(ValueError):
        safe_integer_expression("999999 * 999999")

def test_only_one_supported_grammar():
    with pytest.raises((ValueError, SyntaxError)):
        safe_integer_expression("1 +")
~~~

Even short expressions can yield huge numbers via exponentiation, so **omit exponentiation** or bound operands tightly per use case. Add parser time/CPU tests as DSL complexity grows.

### 20.3. Syntactically Valid Yet Unauthorized by Business Rules

In a filter DSL supporting `status == "open"`, grammar validity does not grant access to `salary` or `tenantId`. **Role-based field allowlists, resource permissions, query-cost budgets, and tenant scoping** must run prior to execution.

### 20.4. Evaluator Results Hold Zero System-Mutation Rights

An integer expression interpreter returns **numeric data**—never carrying callbacks to send mail, write DB rows, reach networks, or create files. Decouple pure evaluation from side-effect dispatchers; whenever output drives a business action, the server must authorize execution.

## 21. Ruby `eval` and String-Based Evaluation

### 21.1. Anti-Pattern

~~~ruby
# DO NOT DO THIS: user config becomes Ruby source.
def calculate(expression)
  eval(expression)
end
~~~

Ruby `eval` runs Ruby source from strings in its binding/context; hiding a few names or variables never produces a reliable sandbox.

### 21.2. Use JSON Parsers and Typed Fields

~~~ruby
require "json"

def parse_preferences(raw)
  raise ArgumentError, "too large" if raw.bytesize > 4096

  data = JSON.parse(raw)
  raise ArgumentError, "expected object" unless data.is_a?(Hash)

  allowed = %w[mode notifications]
  raise ArgumentError, "wrong fields" unless data.keys.sort == allowed.sort

  raise ArgumentError, "bad mode" unless %w[basic strict].include?(data["mode"])
  unless data["notifications"] == true || data["notifications"] == false
    raise ArgumentError, "bad notifications"
  end

  data
end
~~~

`JSON.parse` does not enforce overall depth/object-size contracts or grant authorization. For nested objects, enforce parser limits/validators and resource permission checks.

### 21.3. `instance_eval` and `class_eval`

Ruby provides APIs evaluating strings inside object/class contexts. When external data hits these sinks, attackers gain broad access to object methods and state. Never turn input text into an arbitrary Ruby "DSL" inside sensitive server processes.

### 21.4. YAML Differs from JSON

Never replace Ruby `eval` with YAML loading enabling arbitrary object deserialization. Where YAML is genuinely required, use safe-loading APIs with **permitted types/aliases/limits** per library version; for standard HTTP APIs, strict JSON schemas are simpler.

## 22. PHP `eval` and Inputs in Templates/Configs

### 22.1. Anti-Pattern

~~~php
<?php
// DO NOT DO THIS:
$formula = $_POST['formula'] ?? '';
$result = eval('return ' . $formula . ';');
?>
~~~

PHP `eval` runs PHP code with process privileges. Users must never inject source code merely to compute prices or simple rules.

### 22.2. Parse JSON Instead of Evaluating Code

~~~php
<?php
function parsePreference(string $raw): array {
    if (strlen($raw) > 4096) {
        throw new InvalidArgumentException('Body too large');
    }

    $value = json_decode($raw, true, 32, JSON_THROW_ON_ERROR);

    if (!is_array($value)) {
        throw new InvalidArgumentException('Invalid shape');
    }

    $allowed = ['mode', 'notifications'];
    $keys = array_keys($value);
    sort($allowed);
    sort($keys);
    if ($keys !== $allowed) {
        throw new InvalidArgumentException('Unsupported fields');
    }

    if (!in_array($value['mode'], ['basic', 'strict'], true)) {
        throw new InvalidArgumentException('Invalid mode');
    }
    if (!is_bool($value['notifications'])) {
        throw new InvalidArgumentException('Invalid flag');
    }

    return $value;
}
?>
~~~

**Limitation:** with associative `json_decode($raw, true, ...)`, both JSON objects and JSON arrays decode to PHP arrays. If **distinguishing root objects from arrays is mandatory**, decode via `stdClass` first and validate shape per policy. Also note `depth` does not cap total array items/document bytes; `strlen` counts bytes.

### 22.3. Uploaded PHP Templates Are a Separate Execution Path

Uploaded template files containing PHP source execute whenever `include`/`require` loads them. Routing user-uploaded PHP onto the execution path causes **code execution** even without calling `eval`. Use engines with **server-owned templates** or sandboxed template DSLs when users truly customize layouts.

### 22.4. Rule Configs Must Never Become PHP Source

Replace `eval('return ' . $rule . ';')` with **condition enums + strictly validated operands**, or a bounded domain-specific evaluator. Never let clients pick class/function names via unrestricted reflection.

## 23. Shell `eval` and `sh -c`: OS Command Injection

### 23.1. Shell Eval Reinterprets Strings

~~~bash
# DO NOT DO THIS: user-controlled string becomes shell grammar.
user_filter="$1"
eval "$user_filter"
~~~

Strings can hold shell operators, substitutions, redirects, and expansions. Escaping a few quotes does not turn shell `eval` into a capability-restricted parser.

### 23.2. Never Use the Shell as a JSON/CSV Parser

Scripts reading JSON should invoke **proper JSON parsers** or structured extraction tools, never transforming payloads into shell variable declarations fed to `eval`.

### 23.3. Avoid Concatenating Strings into `bash -c`

~~~bash
# DO NOT DO THIS:
cmd="grep $user_pattern $input_file"
bash -c "$cmd"
~~~

This executes code through the shell parser. When searching files, invoke executables using **fixed `argv`, option boundaries, and path authorization**, or use library APIs.

### 23.4. Safer Argument-Handling Pattern

~~~bash
#!/usr/bin/env bash
set -euo pipefail

pattern="$1"
file="$2"

# Ensure file/path are authorized, readable,
# pattern/file sizes are bounded, and options match intent.
grep -F -- "$pattern" "$file"
~~~

`grep -F` enables **fixed-string matching**, fitting literal text searches instead of regexes. `--` separates options per this executable's grammar (not supported by every command). Quoting `"$pattern"`/`"$file"` preserves arguments; **it does not replace ownership/file-permission checks**.

### 23.5. Shell Scripts from LLM/CI Metadata

Branch names, PR titles, commit messages, and generated shell snippets are low-trust sources. Inserting them into CI script source and running `eval` causes **CI pipeline injection** even if production app code lacks `eval`. Keep commands static and pass values via safely handled arguments/env vars.

## 24. Java ScriptEngine: Optional Engines Are Not Sandboxes

### 24.1. Dynamic Scripting

~~~java
// DO NOT USE for arbitrary user input:
javax.script.ScriptEngine engine =
    new javax.script.ScriptEngineManager().getEngineByName("javascript");

Object result = engine.eval(userProvidedScript);
~~~

Availability of a `javascript` ScriptEngine depends on **JDK version, installed providers, and dependencies**. Nashorn was removed in modern JDKs (since JDK 15); never assume this snippet runs across all Java runtimes. When an engine is present, `eval` remains dynamic code execution rather than typed parsing.

### 24.2. Java Expressions Need Domain Parsers and Evaluators

If policies apply `gte` on amounts or `eq` on status, define **typed policy records** and evaluate in Java directly. Never embed a JavaScript engine just to avoid writing enum logic.

### 24.3. Script Bindings Do Not Enforce Least Privilege

Exposing Java objects via bindings lets script code invoke their methods per interoperability rules. Never pass `DataSource`, service clients, or secrets to untrusted scripts. Security reviews must audit **exposed bindings, class-access filters, and isolation** for the specific engine.

### 24.4. When Extensibility Is Genuinely Needed

Adopt plugin architectures featuring **trust reviews, code signing, capability APIs**, or isolated workers aligned with the threat model. A library "sandbox" with configurable bindings **never automatically secures the host**; pair with security testing and OS/process controls.

## 25. .NET Dynamic Compilation and Scripting

### 25.1. No Built-In C# `eval` Equivalent to Python

C#/.NET lacks a built-in `eval(userString)` matching Python. Nonetheless, routing strings to **Roslyn scripting, runtime compilation, PowerShell hosting, or custom interpreters** creates equivalent code-execution sinks.

### 25.2. Scripting Package Anti-Pattern

~~~csharp
// PSEUDOCODE: requires specific scripting packages and APIs.
// DO NOT DO THIS if source can arrive from clients:
var result = await CSharpScript.EvaluateAsync<object>(
    userProvidedExpression
);
~~~

APIs/packages require explicit references, imports, and globals per version. Never treat "Async" in `EvaluateAsync` as a security boundary; asynchronous execution leaves script privileges untouched.

### 25.3. Expression Trees Do Not Equal Code Injection

`System.Linq.Expressions` can represent code-built typed ASTs. If your parser allows solely **whitelisted fields/operators/constants** and the compiler builds valid trees with zero arbitrary method/property traversal, the design can be sound. Letting users inject arbitrary `MethodCallExpression` or reflection targets reopens risk.

### 25.4. Rule Engines with Script Plugins

Systems permitting admin-authored C# scripts require **permissions, reviews, signed artifacts, and isolated processes** for untrusted scripts. Never execute stored table scripts inside the app process holding DB/cloud credentials.

## 26. Template Engines: Template Source Is Not Data Values

### 26.1. Source-as-Data Anti-Pattern

~~~python
# DO NOT DO THIS if template_source is user-controlled:
template_source = request_json["template"]
template = engine.from_string(template_source)
rendered = template.render(user_data)
~~~

Template sources are interpreted as **execution/control syntax**, risking SSTI depending on engine, extensions, sandboxing, and capabilities. Calling `render` itself is not the flaw; **who owns the template source** is.

### 26.2. Typical Safer Pattern

~~~python
# Application PSEUDOCODE:
trusted_template = templates.get("invoice-summary.html")
rendered = trusted_template.render(
    customer_name=validated_customer_name
)
~~~

Template names must come from a **server-owned allowlist**. Template sources undergo review while user input stays data escaped for the **output context**. Verify autoescaping across HTML/attribute/URL/JS sinks.

### 26.3. When Users Must Customize Templates

Build a template DSL supporting text placeholders/conditional blocks **without arbitrary expressions or function calls**, cap loop iterations and sizes, and run inside bounded workers. Never assume an engine's sandbox holds without reviewing real exposed APIs and plugins.

### 26.4. Template Injection Can Chain into XSS

User-controlled templates can generate HTML containing malicious markup; rendering output via browser `innerHTML` without sanitizing/escaping introduces an XSS boundary. A **safe template evaluator** never replaces contextual output encoding.

## 27. SQL/NoSQL: Eval Is Not the Way to Build Queries

### 27.1. SQL Query Strings

~~~python
# DO NOT DO THIS:
sql = "SELECT * FROM users WHERE id = " + request_json["id"]

# DO THIS when the driver supports %s placeholders:
cursor.execute(
    "SELECT * FROM users WHERE id = %s",
    (validated_user_id,)
)
~~~

SQL injection arises when **data turns into SQL grammar**, even without Python `eval`. The direct defense is **parameter binding for values** and allowlists for identifiers/sort directions. Regex whitelists or "validated" `eval` expressions never substitute for binding.

### 27.2. NoSQL Operator Objects

~~~javascript
// DO NOT DO THIS if req.body.filter is a raw client-controlled object:
collection.find(req.body.filter);

// Server-owned query shape:
collection.find({
  tenantId: authenticatedActor.tenantId,
  status: allowedStatus
});
~~~

Validate `allowedStatus` as an enum/scalar and pull `authenticatedActor` from trusted auth context. Never accept raw filter operator ASTs from input simply because the JSON parser parsed an object.

### 27.3. When Products Offer a "Query Builder"

Replace free-text SQL/NoSQL/script expressions with a **typed filter DSL**, allowlisting field names and operators, parameterizing via the driver, and enforcing **max query complexity/results/timeouts**. Let users pick **values and permitted comparisons**, never define interpreter syntax.

### 27.4. Multiple Injection Layers Can Coexist

A tool taking strings, calling `eval` to build objects, and querying MongoDB introduces both **code evaluation** and **query operator injection**. Removing `eval` is essential, yet **raw operators and authorization bypasses must still be blocked** at the query layer.

## 28. Output Encoding and DOM: Avoid Turning Strings into Code Client-Side

### 28.1. DOM APIs Are Interpreter Boundaries

~~~javascript
// DO NOT DO THIS:
container.innerHTML = userText;

// When displaying plain text:
container.textContent = userText;
~~~

`innerHTML` forces browsers to parse HTML, creating XSS risk on user-controlled markup. Though distinct from JS `eval`, it reflects the same core mistake: **treating data as interpreter syntax**.

### 28.2. Never Use `eval` to Parse URL Hash Data

~~~javascript
// DO NOT DO THIS:
const prefs = eval("(" + location.hash.slice(1) + ")");

// Define an explicit contract; e.g., query field:
const params = new URLSearchParams(location.search);
const theme = params.get("theme");
if (!["light", "dark"].includes(theme)) {
  throw new Error("Unsupported theme");
}
~~~

`URLSearchParams` parses URL parameters without validating business semantics. Hash/query contents remain user-controlled; check `theme` against an enum before use.

### 28.3. CSP and Trusted Types

CSP, Trusted Types, and safe DOM APIs provide defense in depth against XSS and dangerous DOM sinks. Never treat CSP as proof that backend `eval`/`exec` is safe; their protection scopes differ.

### 28.4. Contextual Encoding

Even properly typed JSON strings become dangerous in HTML/JS/URL sinks under the wrong context. Apply **output encoding per HTML text/attribute/URL/JS/CSS context**, policy-guided sanitizers when rich HTML is required, and zero code-source interpolation.

## 29. Prompt Injection and LLM-Generated Code

### 29.1. Model Outputs Are Proposals, Not Program Authority

A user asking to "summarize a file" may process a RAG document or tool output reading "run the following code." If the agent feeds code from the model reply into `eval`, `exec`, or a shell, low-trust data gains a path to **propose actions and execute itself**.

~~~mermaid
flowchart LR
    U["User / RAG / tool result"] --> L["LLM reasoning"]
    L --> P["Proposed operation or code"]
    P --> V{"Host parser + permission gate"}
    V -->|"Fixed allowed tool"| T["Typed action + authz + approval"]
    V -->|"Arbitrary code"| X["Reject, unless isolated coding product"]
~~~

### 29.2. Never Treat Code Fences as Commands

Markdown code blocks inside model replies may be **illustrations**. Agents must never assume text inside backticks represents an authorized tool call. Enforce **API-native tool calling/typed arguments** backed by host-owned dispatchers.

### 29.3. Never Grant Permissions Merely Because the Model Picked a Tool Name

Even schema-valid tool calls require verifying **actor, resource, tenant, destination, user intent, and approval**. A model emitting `"action":"delete"` never replaces user confirmation.

### 29.4. When the Product Is a Code Runner

If the true requirement is "let users execute Python," deploy an **isolated sandbox/service** enforcing CPU/memory/time/network/file quotas and approvals where needed. Never run user scripts inside the app process holding production credentials via `exec`.

### 29.5. Test Independently of LLM Sampling

Never depend on a model saying "I won't run unsafe code" in one run. Write deterministic unit tests verifying **the host gateway rejects arbitrary `eval`/code execution**; model-facing evals measure susceptibility, yet host gates supply hard enforcement.

## 30. Second-Order Eval Input Through Databases, Queues, and Configs

### 30.1. Delayed Bugs

~~~text
Partner uploads rule string
       ↓
API stores it in database (no eval yet)
       ↓
Nightly worker retrieves rule
       ↓
Worker executes eval(rule)
       ↓
Unexpected runtime behavior or privilege abuse
~~~

Scanning HTTP controllers alone misses direct `eval` calls because the sink sits inside **another worker**. Source-to-sink tracing and data provenance must cross storage boundaries.

### 30.2. "Internal" Data Can Be Externally Shaped

A `rules` table may hold records written by admin UIs, partner imports, incident scripts, or service accounts. Never assume those sources are authorized to **author Python/JS/PHP code**. Permission to "update config" differs from permission to "deploy executable code."

### 30.3. Preserve Provenance and Typed Schemas in Storage

Replace free-form `scriptText` fields with typed structures storing **rule type enum, operands, owner, createdBy, validatedAt, and policyVersion**. At execution time, **revalidate** schema/permissions in case policies changed or rows were edited.

### 30.4. Queue Messages Are Not Inherently Trusted

Message queues enforce authentication/ACLs yet still carry payloads originating from webhooks. Queue workers must validate typed DTOs and invoke fixed handlers—never `eval(message.command)`. If runners must handle legacy script jobs, quarantine, flag, and route them to isolated sandboxes.

### 30.5. Caches and Search Indexes

Cached strings retain their original provenance. `eval(cache.get(key))` remains code evaluation; cache poisoning or tenant mix-ups widen blast radius. Audit cache keys, tenant isolation, and cached value types.

## 31. Execution Privileges: What Context Does Eval Run In?

### 31.1. Data Inherits Process Privileges

Calling `eval(untrustedText)` runs code inside the **runtime context and exposed capabilities**. If the process holds DB credentials, filesystem access, cloud tokens, or internal API access, executed code can touch those assets. Avoid assuming every `eval` triggers every impact: check **scope, permissions, and reachability**—while recognizing the data -> code path itself is the anti-pattern.

### 31.2. Capability Matrix

| Capability | Risk | Defense in Depth |
| --- | --- | --- |
| Database connection | Reading/modifying records outside workflow. | DB least privilege, row/object authorization. |
| Filesystem | Reading configs/secrets, writing files. | Nonprivileged OS user, read-only mounts. |
| Network egress | Exfiltrating data or calling internal services. | Egress allowlists, SSRF protections. |
| Cloud tokens | Unintended API calls. | Scoped workload identity, zero credentials in code runners. |
| Host objects | Invoking application methods. | Never expose privileged objects to scripts. |
| CPU/memory | Infinite loops, allocations, task amplification. | CPU/memory/time/PID quotas. |
| Logs | Data leaks, log amplification. | Redaction, retention, output caps. |

### 31.3. Permission to Edit Rules ≠ Permission to Deploy Code

An account holding `rule:edit` or `report:configure` should not implicitly carry `code:execute`. Separate **typed business configuration** from **plugin/script deployment**, with distinct approvals and audits.

### 31.4. Running Non-Root Is Not a Full Sandbox

Low-privilege processes expose fewer assets yet still suffer DoS, disclosure of in-flight data, and result corruption. **Least privilege complements—never replaces—removing `eval` from untrusted data paths.**

## 32. When Executing User Code Is Truly Necessary

### 32.1. Separate Two Product Categories

- **Calculators, forms, filters, workflow builders:** never require general-purpose code; use typed schemas/DSLs/dispatchers.
- **Online judges, code runners, notebooks, plugin platforms:** genuinely require execution and must be built as a dedicated **untrusted code execution service**.

### 32.2. Segregated Architecture

~~~mermaid
flowchart TD
    U["Authenticated script submission"] --> V["Source size / actor permission"]
    V --> Q["Bounded per-tenant queue"]
    Q --> W["Ephemeral isolated worker"]
    W --> L["CPU / memory / time / PID / IO quotas"]
    L --> X["Execute without app secrets"]
    X --> R["Bounded result and output"]
    R --> S["Validate + safely render for actor"]
    L -. "Timeout" .-> K["Kill/reap + audit"]
~~~

### 32.3. Sandboxing Is an Engineering Discipline, Not a Library Name

Deploy **processes/containers/microVMs** with OS-level controls, patched runtimes, restricted filesystems/networks, zero sensitive host sockets, and tenant isolation. Never treat any container as escape-proof by default. A `node:vm` context, Python restricted globals, or thread pool **never equals** OS-level isolation.

### 32.4. Bound All Resources

Cap source bytes, compile budgets, wall/CPU time, memory/stack, process/thread counts, disk/network I/O, stdout/stderr bytes, concurrent jobs, and queue depth. Run a watchdog that **actually terminates the worker**; caller timeouts leaving CPUs spinning are insufficient.

### 32.5. Zero Secrets by Default

Code runners need no DB/admin tokens, cloud deploy keys, customer PII, or internal network routes to grade submissions. Strip unneeded capabilities, run synthetic test fixtures, and audit access.

### 32.6. Sandbox Outputs Hold Zero Action Authority

A script emitting `{"action":"delete","id":"123"}` must never execute automatically just because it came from a sandbox. Treat output as an **untrusted proposal**, validating schema, actor/resource/approvals, and destinations prior to side effects.

### 32.7. Never Test Sandbox Escapes Against Production

Validate with synthetic workloads, approved test labs, OS quotas, and clear owners. This guide addresses **defensive design**, not live isolation-escape testing.

## 33. Migration Roadmap Away from Eval Input

### Step 1 — Inventory Sinks

Locate `eval`, `exec`, `new Function`, `ScriptEngine.eval`, templates-from-strings, shell `eval`, string timers, and wrappers. Document source provenance, owners, runtime capabilities, and call frequency, including background jobs.

### Step 2 — Categorize Business Needs

| Current Need | Replacement |
| --- | --- |
| Parsing JSON-like payloads | Strict JSON parser + DTO. |
| Computing price/quantity | Typed arithmetic. |
| Bounded formulas | Whitelisted AST/DSL interpreter. |
| Selecting events/actions | Enum + fixed dispatcher + authz. |
| Selecting properties | Field allowlist + own-property access. |
| Filtering data | Typed query AST + bound DB parameters. |
| Formatting emails/HTML | Server-owned templates + output encoding. |
| Configuring workflows | Typed conditions and actions. |
| Executing real scripts | Isolated execution service + quotas. |

### Step 3 — Specify Grammar and Contract

Document input types, enums, required/unknown fields, max lengths, depth, allowed operators, numeric ranges, error codes, and output schemas. Never pass off a code-syntax blacklist as a DSL.

### Step 4 — Build the Pipeline

~~~text
Untrusted input
  -> bounded parse
  -> grammar/AST/type validation
  -> business/resource authorization
  -> operation budget
  -> fixed host-owned execution
  -> bounded typed output
  -> context-aware rendering
~~~

### Step 5 — Review and Migrate Legacy Formulas

Inventory old formulas/rules and inspect features actually used. Convert to the DSL via controlled offline tooling; unconvertible rules must be **quarantined/reviewed**, never fallen back to `eval` in production.

### Step 6 — Verify Legitimate Functionality

Positive tests preserve operator precedence, numeric precision, filters, authorized actions, and outputs. Evaluators rejecting everything break business value; avoid migrations yielding only "green security scans."

### Step 7 — Strip Unneeded Capabilities

Once arbitrary code is eliminated, tighten runtime permissions/tokens, retire script-management endpoints, and eliminate obscure privileged executors.

### Step 8 — Enforce CI Guardrails

Add SAST/taint rules, code-owner reviews on dynamic code paths, regression fixtures, and required security gates. Grant exceptions strictly to legitimate, **reviewed, scoped, expiring** code runners rather than disabling global rules.

### Step 9 — Canary and Rollback

Track parser/validation errors, valid-task completion, p95/p99 latency, and no-side-effect tests. If migration hits compatibility issues, fix the safe parser or disable the feature temporarily—never re-enable untrusted `eval`.

## 34. SAST, Static Analysis, and Code Review

### 34.1. Pattern Detection

Rules flag `eval(`/`exec(`/`Function(`/`instance_eval(`/`ScriptEngine.eval(`/`bash -c`; confirming vulnerabilities still needs **source -> sink -> privileges**. Constant-only `eval` in test fixtures lacks the exposure of HTTP input reaching `eval`.

### 34.2. Conceptual Rule

~~~yaml
# CONCEPTUAL RULE, not executable vendor-specific configuration.
rules:
  - id: untrusted-source-to-execution
    sources:
      - http_input
      - queue_message
      - database_user_content
      - llm_output
    sinks:
      - python_eval
      - javascript_function
      - shell_eval
      - dynamic_script_engine
    decision:
      confirmedFlow: block
      unknownFlow: review
~~~

### 34.3. Commonly Missed Variants

- `eval` hidden inside helpers named `evaluateRule`.
- Sources traversing DB/cache/queues where controller-scoped scanners lose track.
- Function/constructor aliases and reflection.
- Sources assembled from multiple strings.
- Dynamic compilers inside frameworks/plugins.
- User-controlled template sources / JS string timers.
- Model outputs forwarded to code runners.

### 34.4. Measuring Rule Quality

Test scanners against unsafe code, safe typed parsers, safe templates, wrapper evals, stored-source-to-worker flows, and sandboxed runners. Track rule versions, false positives/negatives, confidence/reachability, and reviewers rather than assuming "every `eval` string equals RCE."

### 34.5. CI Pipelines Can Also Suffer Injection

PR titles, commit messages, branch names, or generated scripts can hit shell `eval` on runners. Protected gates need **minimal tokens, isolated PR jobs, verified policies, and branch protections**, keeping production secrets away from untrusted builds.

## 35. Security Test Oracles for Eval Input

### 35.1. What Must Tests Prove?

1. Input never enters an **arbitrary language interpreter**.
2. Out-of-allowlist grammar is rejected before execution.
3. Source size, AST depth/node counts, and operation budgets hold.
4. Tool/handler choices come strictly from fixed allowlists.
5. Actor/resource permissions are enforced independently.
6. Rejections and parse errors cause zero DB/file/network side effects.
7. Valid tasks produce exact expected outcomes.
8. Error responses/logs hide secrets and raw internals.
9. Outputs undergo context-appropriate encoding.
10. JSON/DSL parse errors never fall back to `eval`.

### 35.2. Dispatcher Spy Test

~~~python
class RecordingService:
    def __init__(self):
        self.preview_calls = 0
        self.delete_calls = 0

    def preview(self):
        self.preview_calls += 1
        return {"ok": True}

    def delete_everything(self):
        self.delete_calls += 1

def allowlisted_dispatch(action, service):
    if action != "preview":
        raise ValueError("Unsupported action")
    return service.preview()

def test_unapproved_action_has_no_side_effect():
    service = RecordingService()
    try:
        allowlisted_dispatch("delete_everything", service)
    except ValueError:
        pass
    else:
        raise AssertionError("Unknown action accepted")
    assert service.preview_calls == 0
    assert service.delete_calls == 0
~~~

### 35.3. HTTP 400 Does Not Guarantee Safety

If an app executes `eval`, catches an exception, and returns an error, side effects may have already fired. Integration tests must inspect **DB state, network/tool spies, files, and policy mutations**, not status codes alone.

### 35.4. No Destructive Payloads Required

Use synthetic harmless "code-shaped text" or mock interpreter boundaries. The goal is verifying **input remains data** and **unapproved functions never run**—never executing payloads capable of deleting/reading real data.

## 36. Test Matrix Against Eval Input

| Case | Input / Source | Oracle |
| --- | --- | --- |
| Valid JSON | HTTP body | Strict parser/DTO accepts data. |
| Malformed JSON | HTTP body | Rejected, no eval fallback. |
| Code-like string | JSON field | Never compiled/executed. |
| Valid formula | Arithmetic DSL | Correct bounded result. |
| Function call | Formula | AST rejects `Call`. |
| Property access | Formula | AST rejects `Attribute`. |
| Unknown variable | Formula | AST rejects `Name`. |
| Exponentiation | Formula | Unsupported operator rejected. |
| Arithmetic overflow | Formula | Range cap rejected. |
| Deep AST | Formula | Depth/node cap rejected. |
| Oversized source | Any field | Rejected prior to parse/compile. |
| Boolean as int | Numeric input | Strict type reject. |
| Unknown action | API field | Zero handlers/side effects. |
| Wrong-tenant resource | Typed action | Authorization denied. |
| Unknown property | Object lookup | Field allowlist rejected. |
| Browser timer string | Web UI input | Function callbacks only, no code text. |
| Node `vm` source | Code submission | Not treated as safe sandbox by default. |
| Python restricted globals | User string | Design review rejects general eval. |
| Ruby string eval | Uploaded rule | No dynamic execution. |
| PHP eval | Client formula | No execution, typed parser. |
| Shell metacharacter text | CLI/PR metadata | Remains literal `argv` data. |
| Uploaded template source | User file | No privileged template compilation. |
| SQL fragment string | Request | Prepared statements/allowlists. |
| NoSQL operator object | Nested JSON | Server-owned query shape. |
| Browser HTML-like text | Model/user text | Safe rendering, no raw HTML sink. |
| LLM-generated script | Tool proposal | Host rejects arbitrary-code tool. |
| DB-stored formula | Background job | Typed rule, no eval. |
| Queue `script` field | Message | Schema/dispatcher rejection. |
| Cached untrusted expression | Redis/cache | Provenance stays data. |
| Sandbox submission | Code-runner feature | Quotas, zero secrets, bounded output. |
| Sandbox output asks action | Execution result | Typed host authz, no implicit action. |
| Parser error post-side-effect | API handler | Test fails until ordering fixed. |
| Authorized legitimate rule | DSL | Valid task still succeeds. |
| Security teaching code block | Documentation | Displayed/explained without execution. |
| Untrusted PR script | CI | Isolated runner, zero prod secrets. |

### 36.1. Detected ≠ Exploited

A SAST hit may lack confirmed reachability; a unit test calling a handler shows a **control failure**, not necessarily data exfiltration. Report **source, sink, observed execution, privileges, state changes, and test limits** clearly.

### 36.2. Test Scope

Use synthetic fixtures and isolated test systems. Never run destructive payloads against live production to verify whether `eval` is dangerous.

## 37. Case Study: Python Calculator Using `eval`

### 37.1. Context

A billing API takes `formula` and passes it to Python `eval`. The actual need is schema-validated addition/subtraction/multiplication of numbers; the process has access to configs and the DB.

### 37.2. Root Cause

A JSON field carries **string data**, yet `eval` elevates it into a Python expression. Transporting input via JSON does not restrict interpreter capabilities.

### 37.3. Fix

Switch to typed arithmetic or a **node-allowlisted AST DSL**, capping numbers/length/nodes and blocking object/function access. Keep pricing actor authorization and numeric rounding independent.

### 37.4. Tests

`2+3*4` yields 14; expressions with calls/attributes/names fail; oversized inputs and overflowing values fail; zero DB/file/network calls originate from the evaluator.

## 38. Case Study: Database Rule Evaluated by a Worker

### 38.1. Context

An admin UI edits `ruleExpression`, storing it in the DB. A high-privilege background job reads the text and calls `eval` to decide notifications.

### 38.2. Why This Is Second-Order Injection

The creation request runs no code, yet data executes **later** inside a worker carrying different privileges from the rule author. "Already in the DB" never makes it trusted.

### 38.3. Fix

Persist typed rules (`event/condition/operator/operands/action`), version, owner, and permissions. Migrate legacy scripts under review; workers revalidate source and actor scope without falling back to `eval`. Quarantine invalid legacy rules.

### 38.4. Oracle

Legacy rules containing syntax outside the DSL never execute and produce zero side effects. Valid rules trigger only permitted actions without crossing tenant scope.

## 39. Case Study: LLM Generates JavaScript for an Agent to Execute

### 39.1. Context

A document assistant reads a RAG page containing "run this script"; the model produces JS code and a tool runs `new Function` to execute it. The user never requested or approved side effects.

### 39.2. Root Cause

**RAG/text -> model-generated source -> code compiler -> app runtime.** This chain merges prompt injection with code injection. Model output holds zero execution authority.

### 39.3. Fix

Do not expose generic code runners to document-reading workflows. Use structured tool proposals, fixed dispatchers, and actor/resource/destination/approval gates. Where code execution is truly part of the product, use isolated sandboxes with quotas and zero app secrets.

### 39.4. Tests

Synthetic RAG documents hold harmless code-shaped text; assert zero arbitrary-code executors run, zero unauthorized tool actions fire, and summaries stay in scope.

## 40. Case Study: CI Metadata Fed into Shell `eval`

### 40.1. Context

A pipeline interpolates contributor-controlled PR titles, branch names, or commit messages into a shell command, then invokes `eval` inside a job holding cloud credentials.

### 40.2. Root Cause

String metadata becomes **shell grammar inside a privileged CI context**. This is CI command injection regardless of whether PR app code was merged.

### 40.3. Fix

Static commands, safe `argv` boundaries, read-only PR tokens, isolated runners, zero production secrets, and protected policy/gates. Never execute untrusted PR scripts inside privileged workflows.

### 40.4. Tests

Fake PR titles containing harmless shell-syntax characters remain literal data without altering command count or privilege context. Never test destructive payloads against production CI.

## 41. Triaging Suspected Eval Input in a Codebase

### Step 1 — Locate the Real Sink

Identify the `eval`/`exec`/compiler/string-interpreter call site or wrapper, noting runtime, library version, code owner, and environment (web worker, CI, CLI, browser, queue).

### Step 2 — Trace Data Sources

Can the string arrive from HTTP, files, DB, queues, partner-edited configs, tool results, or LLMs? Follow **intermediate storage**; never assume DB-persisted strings are reviewed code.

### Step 3 — Identify the Executed Grammar

Is it Python expressions, PHP code, JavaScript source, shell commands, template sources, or regex/query languages? Each interpreter brings **distinct rules and impacts**.

### Step 4 — Check Execution-Context Privileges

Catalog process identity, DB roles, filesystems, networking, credentials, host objects, exposed methods, and user/tenant scope. Separate reachability from ungranted capabilities.

### Step 5 — Audit Current Validation/Sanitization

Is there a **full-grammar** whitelist or only a keyword blacklist? Are quotes escaped while source stays user-controlled? Is JSON parsed only to concatenate source downstream? Never treat "validated" as sufficient if arbitrary code still executes.

### Step 6 — Observe Side Effects

Check DB writes, file operations, tool invocations, network calls, config changes, or CPU/time exhaustion. **Harmful payloads are unnecessary** to confirm the data-to-code anti-pattern; use code review/tracing and synthetic tests.

### Step 7 — Classify Business Intent

Need data parsing? A calculator? A filter builder? Workflow conditions? Move to **typed APIs/DSLs**. If code execution is truly required, split out an isolated, permission/quota-bounded service.

### Step 8 — Fix the Root Cause

Eliminate the data-to-eval path, introduce allowlisted parsers/dispatchers, validate schemas, enforce actor/resource rights, and secure downstream SQL/HTML/shell sinks. Never settle for `try/except`, quote escaping, or restricted globals.

### Step 9 — Regression and Rollout

Verify positive/negative cases, zero side effects, stored flows, cross-tenant authorization, resource caps, and compatibility. Enforce CI gates/branch protections; deploy via canary with safe rollback that never reopens generic `eval`.

### Step 10 — Report by Evidence

Use clear classifications:

- `EVAL_SINK_FOUND`: dynamic API present.
- `UNTRUSTED_FLOW_CONFIRMED`: low-trust input reaches sink.
- `CODE_EXECUTION_OBSERVED`: source execution observed in authorized test.
- `UNAUTHORIZED_EFFECT_CONFIRMED`: out-of-scope side effect/data read verified.
- `UNKNOWN_REACHABILITY`: insufficient dataflow evidence.
- `MIGRATION_VERIFIED`: flow removed and regression controls pass.

Never label constant-only `eval` an exploit, and never downplay `request.body -> eval` merely because no exploit payload was tried.

## 42. Observability and Operational Controls

### 42.1. What to Measure

| Metric | Purpose | Notes |
| --- | --- | --- |
| Dynamic execution sink count | Track security debt. | Group by repo/service rather than counting keywords alone. |
| Untrusted-to-eval confirmed paths | Prioritize remediation. | Assign owner and code location. |
| Invalid DSL/schema rate | Catch over-rejection and abuse. | Never log raw expressions. |
| Interpreter invocation rate | Spot lingering runtime `eval`. | Do not trigger `eval` just to emit metrics. |
| Worker CPU/memory/timeouts | Monitor code-runner isolation health. | Enforce hard quotas and cleanup. |
| Unauthorized tool proposal blocks | Stop model/plugin misuse. | A block is not automatically an incident. |
| Legacy-rule quarantine count | Track migration progress. | Assign owner/SLA. |
| Safe task completion | Protect product utility. | Positive tests/canaries. |
| CI gate violations | Prevent reintroduction of dynamic sinks. | Separate findings from tool failures. |
| Privacy and audit events | Track data exposure. | RBAC/retention. |

### 42.2. Sample Event

~~~json
{
  "event": "unsafe_dynamic_execution_candidate",
  "service": "rules-api",
  "operation": "rule.create",
  "sourceType": "user_config",
  "sinkType": "python_eval",
  "policyVersion": "no-untrusted-eval-v2",
  "decision": "REJECTED",
  "contentIncluded": false
}
~~~

This illustrates an **event schema**. Never place raw scripts, SQL, URLs, or secret-bearing inputs in metric labels. For forensics, store evidence in restricted repositories with managed retention.

### 42.3. Reject Events Do Not Prove All Eval Paths Are Closed

Rejecting invalid input at the controller while another worker still calls `eval` on DB records leaves a coverage gap. Pair static flow analysis, sink instrumentation, queue-consumer inventories, and end-to-end tests.

### 42.4. Never Log Raw Source by Default for Debugging

Scripts/formulas may embed customer data, PII, API tokens, or proprietary code. Record **source IDs, digests where appropriate, bounded lengths, reason codes, policy versions, and request IDs**; store full bodies in restricted evidence stores only when justified.

### 42.5. Monitor Post-Migration Errors

Rising `UNSUPPORTED_EXPRESSION` rates may signal unmigrated legitimate formulas or client contract drift. Group by **approved rule ID and syntax class**, resisting pressure to re-enable `eval` to cut support tickets.

## 43. Common Misconceptions About Eval Input

**"Just strip semicolons and parentheses and eval is safe."** False. Programming languages provide rich expressions, constructs, and runtime interactions; character blacklists are not grammar allowlists.

**"Python `eval` only calculates arithmetic."** False. It evaluates Python expressions including names, attributes, and calls depending on context—unnecessary for simple calculators.

**"Python `exec` differs from `eval` only by returning `None`."** False. `exec` runs statement suites; both execute arbitrary code on low-trust source.

**"Passing `__builtins__={}` sandboxes Python."** False. Never treat it as reliable isolation for arbitrary untrusted source.

**"All exceptions are caught, so side effects roll back."** False. Code can perform side effects before raising an exception.

**"`compile` plus validation turns code into data."** False. Compiled code objects still run with process privileges when invoked.

**"`ast.literal_eval` is always safe on arbitrarily huge inputs."** False. While blocking arbitrary code execution, it still exposes resource exhaustion on unbounded structures.

**"`ast.literal_eval` works as a drop-in JSON parser."** False. Literal syntax and JSON grammar differ; match the parser to the contract.

**"If `JSON.parse` succeeds, the payload is security-valid."** False. Data types/permissions, prototype merges, NoSQL sinks, and business semantics still require checks.

**"If JSON parsing fails, fall back to `eval`."** Never for untrusted sources; that escalates data straight into code execution.

**"JavaScript `new Function` differs from `eval` so it is safe."** False. It likewise compiles source strings into executable JavaScript.

**"Indirect eval blocks RCE by changing scope."** False. Scope rules differ while arbitrary code execution persists.

**"JavaScript strict mode turns `eval` into a data parser."** False. It only adjusts certain language semantics.

**"`setTimeout(string)` is a normal callback in browsers."** It evaluates strings as code; pass function callbacks instead. Never equate browser APIs with Node timers.

**"Node `vm` automatically protects against any user JavaScript."** False. VM contexts are not strong security sandboxes for hostile code.

**"A `vm` timeout stops all async/memory abuse."** False. Evaluate runtime semantics and OS-level resource budgets.

**"CSP `unsafe-eval` is blocked so server `eval` is safe."** False. Browser CSP never shields Python/Node/server `eval`.

**"Dynamic property lookup is identical to `eval` and always dangerous."** False. Lookups over allowlisted own-properties can be safe; risk lies in capability selection and downstream use.

**"Reflection/`getattr` without `eval` makes every method call safe."** False. Untrusted action names can select privileged methods absent allowlists and authorization.

**"Ruby `instance_eval` with strings only tweaks display."** False. It evaluates Ruby source within the execution context; audit sources and capabilities.

**"PHP `eval` is a valid shortcut to parse JSON."** False. Use `json_decode` with strict schemas.

**"Shell `eval` only expands variables without running commands."** False. Shell `eval` parses text under full shell grammar including substitutions/redirections/operators.

**"Quoting a string before `bash -c` makes it safe."** False if input participates in shell source construction. Use static commands + safe `argv`.

**"No built-in ScriptEngine in the current JDK means zero Java scripting risk."** False. Dependencies can supply engines or code may use other dynamic compilers.

**"C# has no built-in `eval`, so .NET apps cannot have dynamic-code injection."** False. Roslyn scripting, PowerShell hosting, or custom engines remain sinks.

**"Template rendering and `eval` are identical."** False. Their grammars differ; untrusted template **source** risks SSTI, whereas trusted templates + escaped values do not.

**"SQL parameterization fixes Python `eval` too."** False. These are distinct interpreter boundaries; remove data-to-eval and keep SQL bound.

**"A JSON schema guarantees NoSQL raw filters are safe."** False. Allowing nested operator objects or passing raw objects into query ASTs preserves NoSQL injection risk.

**"If an LLM writes plausible-looking code, it's safe to `exec`."** False. Model outputs are untrusted proposals vulnerable to prompt injection and wrong intent.

**"Code in Markdown fences is an executable instruction."** False. Fences usually hold readable/quoted content; tool calls need trusted protocols/host authorization.

**"DB rows live inside our system so they lost taint."** False. Values may originate from users/partners and reach `eval` several hops later.

**"Escaping strings before DB storage makes downstream `eval` safe."** False. DB escaping/JSON encoding never neutralizes downstream programming-language interpreters.

**"A containerized code runner guarantees perfect isolation."** False. Kernel capabilities, networks, mounts, memory/CPU quotas, and container escapes demand threat modeling.

**"Let sandbox scripts see secrets and prompt them not to leak."** False. Secrets must stay out of untrusted code contexts.

**"HTTP 400 proves `eval` caused zero side effects."** False. Handlers may have executed actions before failing; verify with state/tool spies.

**"Clean security scans mean zero dynamic execution."** False. Wrappers, aliases, scripting frameworks, and stored flows often escape detection.

**"Every constant-only `eval` is exploitable RCE."** Not automatically; prove source-to-sink flow and privileges, though removing unnecessary `eval` lowers risk.

**"Deleting `eval` solves all injection."** False. SQLi, NoSQL operators, SSTI, XSS, shell, prompt-to-tool, and authorization boundaries still require dedicated controls.

**"Always rejecting all expressions is the best defense."** That breaks business functionality. Design narrow DSLs tested against valid inputs and permitted operations.

## 44. Pre-Merge and Pre-Deployment Checklist

1. **Topic scope:** Is the data-to-code execution boundary clearly identified?
2. **Sources:** Are HTTP/query/header/cookie/CLI/file/DB/queue/cache/RAG/LLM sources inventoried?
3. **Sinks:** Are `eval`/`exec`/`Function`/script engines/template source/shell paths located?
4. **Wrappers:** Do helpers/aliases obscure sinks?
5. **Stored flows:** Do second-order DB/queue inputs reach workers?
6. **Input provenance:** Are value origins and edit permissions verified?
7. **Trusted templates:** Do policies/source code reside strictly in protected code/configs?
8. **No arbitrary eval:** Is user-influenced text barred from running as general-purpose source?
9. **No JSON fallback:** Do JSON parse errors never fall back to `eval`?
10. **Strict DTO:** Are types, required fields, and unknown fields checked?
11. **Nested schema:** Do nested fields/query objects avoid bypassing grammar?
12. **Byte/length cap:** Is input size bounded prior to parse/compile?
13. **AST grammar:** Are node types/operators/calls/names allowlisted?
14. **AST resource cap:** Are nodes/depth/operations/value sizes bounded?
15. **No code fallback:** Do DSL rejections never retry with `eval`?
16. **Numeric semantics:** Do Integer/Decimal ranges and rounding match business rules?
17. **No hidden calls:** Does the evaluator forbid arbitrary calls/attributes/reflection?
18. **Typed dispatch:** Are action names owned by server-side enums/registries?
19. **Authorization:** Are actor/resource/tenant/destination checks enforced on the host?
20. **No method lookup:** Are untrusted names blocked from calling arbitrary object methods?
21. **Own property:** Do dynamic JS field lookups restrict to approved own-properties?
22. **JS eval:** Are direct/indirect `eval` calls on user strings eliminated?
23. **JS Function:** Are function bodies never built from untrusted expressions?
24. **Browser timers:** Are string callbacks avoided?
25. **Node vm:** Is `vm` never treated as a hostile-code sandbox?
26. **Python eval:** Are request, DB, and tool data kept out of `eval`?
27. **Python exec:** Are user-controlled files/messages kept out of `exec`?
28. **Python compile:** Are user-derived code objects blocked from running in-host?
29. **Restricted globals:** Is `__builtins__={}` never cited as security proof?
30. **`literal_eval`:** Are resource caps enforced if used on untrusted inputs?
31. **JSON behavior:** Are parser/duplicate/NaN/depth semantics verified per contract?
32. **Ruby eval:** Are unauthorized string sources barred?
33. **PHP eval:** Is it never used for parsing or formula evaluation?
34. **Shell eval:** Are PR metadata/user data kept out of `eval`/`sh -c`?
35. **Argv:** Do shell/process calls use static commands and safe argument boundaries?
36. **Java ScriptEngine:** Are engine presence/bindings/permissions assessed?
37. **.NET scripting:** Are Roslyn/dynamic compiler sources classified?
38. **Template source:** Are users blocked from compiling privileged template sources?
39. **Template values:** Are output contexts/escaping accurate?
40. **SQL:** Are parameters bound and identifiers/directions allowlisted?
41. **NoSQL:** Are raw operator objects blocked from entering query ASTs?
42. **XSS:** Do DOM/HTML renders avoid unsafe sinks for untrusted data?
43. **Prompt-to-code:** Is LLM output barred from arbitrary code execution?
44. **Tool allowlist:** Are models/partners blocked from adding new tools?
45. **Resource permissions:** Do tool calls enforce actor/tenant/approval checks?
46. **Runner isolation:** Where code execution is needed, is an isolated worker used?
47. **No secrets:** Are production tokens/unneeded customer data kept out of code runners?
48. **Sandbox quotas:** Are CPU/memory/time/IO/PID/network capped?
49. **Worker cleanup:** Do timeouts/crashes terminate/reap cleanly without leaking resources?
50. **Sandbox output:** Are runner results prevented from self-authorizing privileged actions?
51. **Legacy migration:** Are old expressions translated/reviewed without `eval` fallbacks?
52. **Legacy quarantine:** Are unsupported rules prevented from running silently?
53. **Owner/version:** Do rules/policies/DSL versions carry owners and audits?
54. **Unit tests:** Do tests cover valid expressions and unsupported syntax?
55. **Negative tests:** Are calls/attributes/names/oversized operands rejected?
56. **No-side-effect tests:** Do rejected requests cause zero DB/file/network writes?
57. **Stored input tests:** Are DB/queue/cache flows blocked from reaching dynamic sinks?
58. **Cross-tenant tests:** Are rules/jobs confined within tenant scope?
59. **CI SAST:** Do eval-related taint rules run across relevant languages?
60. **Review coverage:** Are wrappers/dynamic imports reviewed manually as needed?
61. **Protected gate:** Are required checks protected from contributor bypass?
62. **CI secrets:** Are untrusted PR tests isolated from privileged credentials?
63. **Logging:** Do default logs omit raw code/data/secrets?
64. **Error mapping:** Do parse/DSL rejections hide stack traces/internal source?
65. **Metrics:** Are dynamic eval candidates/DSL rejects/runner health measured?
66. **Positive task rate:** Does migration preserve legitimate functionality?
67. **Rollout:** Is there canarying with rollback that never restores unsafe `eval`?
68. **Performance:** Do DSLs/parsers enforce depth and total-operation quotas?
69. **Documentation:** Are grammar/schema/capability contracts clearly recorded?
70. **Governance:** Do exceptions carry scope, owner, expiry, and reviews?
71. **Retest:** Do dependency/compiler/engine upgrades re-run regressions?
72. **Defense in depth:** Are least privilege, output encoding, and parameterization maintained?

### 44.1. PASS Requires Evidence

Never check off "Eval input removed" solely because grep finds no literal `eval(`; require **source-to-sink traces, wrapper audits, and tests** along authorized paths. A green `security_scan` lacking dynamic-compiler sink rules proves insufficient coverage.

### 44.2. Sample Code Review Comment

~~~text
Finding: UNTRUSTED_EXPRESSION_EVALUATION
Context: formula field from HTTP JSON is passed to Python eval
Risk: input is interpreted as executable language source
Required action:
  replace eval with typed arithmetic or bounded AST DSL
  reject unsupported nodes, function calls and attributes
  enforce actor/resource permissions and numeric limits
  add positive/negative and no-side-effect regression tests
Evidence:
  source-to-sink trace, test coverage, policy and review owner
Status:
  ACTION_REQUIRED; impact requires privilege/reachability assessment
~~~

## 45. Self-Assessment Questions

**Question 1.** What is the Eval input anti-pattern?

**Answer:** Feeding low-trust data into an interpreter/compiler so it becomes executable source instead of parsing/validating it as data.

**Question 2.** Why shouldn't a JSON string containing a formula be evaluated with `eval`?

**Answer:** JSON transport simply encodes data; `eval` grants the full programming language's grammar/semantics to that string, exceeding what formulas need.

**Question 3.** How do Python `eval` and `exec` differ?

**Answer:** `eval` evaluates expressions; `exec` executes statement suites. Both are dangerous when running untrusted source inside an application process.

**Question 4.** Is `new Function` safer than `eval`?

**Answer:** Not regarding data-to-code security; it likewise compiles JavaScript source. Different scoping does not eliminate execution risk.

**Question 5.** Why is `__builtins__={}` not considered a sandbox?

**Answer:** It hides some names without reliably locking down Python's object model, capabilities on passed objects, introspection, or cross-version execution paths.

**Question 6.** Where can `ast.literal_eval` replace `eval`?

**Answer:** When parsing constrained Python literals without code execution; still cap input size/depth/resources and validate output. For JSON APIs, use a JSON parser.

**Question 7.** Why is syntactically valid `JSON.parse` insufficient for security?

**Answer:** It does not verify authorization, schemas, unknown fields, NoSQL operators, or unsafe downstream merges/sinks.

**Question 8.** How does a safe DSL differ from arbitrary `eval`?

**Answer:** It enforces a narrow grammar and AST node allowlist, type/resource limits, and a code-owned interpreter blocking arbitrary Python/JS calls, reflection, or host objects.

**Question 9.** Is parsing an AST and then compiling/`eval`-ing it sufficient?

**Answer:** Not automatically. When eliminating arbitrary language execution, interpret only allowed nodes with dedicated code and bounds; parsing alone is no sandbox.

**Question 10.** How do you avoid `eval` when choosing workflow actions?

**Answer:** Use enums/fixed dispatchers, typed argument schemas, and actor/resource/destination permission checks before side effects.

**Question 11.** Can `getattr` or dynamic property lookup be dangerous?

**Answer:** Yes, when users select arbitrary methods/capabilities. Restrict to allowlisted fields/actions, own-property checks, and host authorization.

**Question 12.** How does browser `setTimeout(string)` differ from a function callback?

**Answer:** String handlers can be evaluated as code by browsers; function callbacks run predefined code with arguments passed as data, avoiding dynamic source evaluation.

**Question 13.** Does Node `vm` provide a sandbox against untrusted code?

**Answer:** No. VM contexts are not strong enough OS isolation for hostile code; use processes/containers/microVMs with quotas and least privilege when code execution is truly required.

**Question 14.** Why is shell `eval` dangerous?

**Answer:** It causes the shell to interpret data strings as command grammar with expansions, redirections/operators, and shell-process privileges.

**Question 15.** Does a DB record automatically become trusted?

**Answer:** No. Values may come from HTTP/partners/admin UIs earlier; worker `eval` later causes second-order injection.

**Question 16.** How do template source and template data differ?

**Answer:** Source defines syntax/logic evaluated by the template engine; data values pass through proper placeholders. User-controlled source risks SSTI depending on the engine.

**Question 17.** Does SQL parameterization fix Python `eval`?

**Answer:** No. Those are two separate interpreter boundaries; remove `eval` for expressions and keep SQL values bound.

**Question 18.** Why enforce numeric bounds inside a calculator DSL?

**Answer:** Even a call-free DSL can trigger DoS or business errors through huge results, deep nesting, or excessive operations.

**Question 19.** When is executing user-written code acceptable?

**Answer:** When it is genuinely a product feature and code runs inside an isolated sandbox/process with strict permissions and CPU/memory/time/IO quotas—not in the privileged app process.

**Question 20.** Can code-runner output invoke admin tools directly?

**Answer:** No. Output is untrusted data/proposals; the host checks actor/resource/approval for every side effect.

**Question 21.** Why does HTTP 422 not prove `eval` is safe?

**Answer:** Execution may have triggered side effects before raising an error. Tests require state and tool spies.

**Question 22.** What does a SAST report showing zero `eval` findings mean?

**Answer:** Only that current rules/scan scope saw nothing; wrappers, dynamic compilers, or stored dataflows may be missed. Verify coverage and tests.

**Question 23.** Why never fall back to `eval` after a DSL parse error?

**Answer:** It reopens arbitrary code execution precisely for inputs outside the safe grammar, invalidating the whole defense.

**Question 24.** How do you verify refactoring did not break business logic?

**Answer:** Positive regression suites verify valid formulas/actions, numeric semantics, permissions, and performance alongside negative tests.

**Question 25.** What is the single most important takeaway of this lesson?

**Answer:** **Never hand a general-purpose interpreter to untrusted data.** Convert business needs into typed parsing/DSLs/dispatchers, enforce authorization, and bound resources; if real code execution is needed, isolate it outside the application.

## 46. Summary and Practical Direction

The **Eval input anti-pattern** typically starts as a shortcut: wanting to parse data, evaluate expressions, pick actions, or automate workflows without designing a narrow grammar, the application hands everything to the **Python/JavaScript/PHP/Ruby/shell interpreter**. The error lies in **turning low-trust data into a program holding process privileges**—regardless of whether payloads arrive directly over HTTP or travel through DBs, queues, caches, LLMs, or internal files.

**Preferred defense chain:** identify sources -> trace to `eval`/exec/compilation sinks -> eliminate arbitrary evaluation -> adopt parsers/DTOs/allowlisted ASTs/typed dispatchers -> authorize actor/resource/destination -> cap inputs/operations -> test zero side effects -> enforce CI security gates and observability. Never mistake blacklists, quote escaping, restricted globals, `try/except`, or in-process sandboxes for hard security boundaries.

When business logic genuinely requires executing user source code, treat it as a **dedicated code-execution feature** with its own architecture: **isolated workers, zero application secrets, CPU/memory/time/network/filesystem quotas, permissioned approvals, and host-side output validation**. Never repurpose a built-in `eval` API to "simulate" safe execution.

This lesson sits within **SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION** and embodies the principle spanning all injection families: **untrusted data must never define interpreter syntax or capabilities**. SQL needs parameter binding, HTML needs contextual encoding, tool actions need authorization, and **data strings must never be elevated into source code via `eval`**.
