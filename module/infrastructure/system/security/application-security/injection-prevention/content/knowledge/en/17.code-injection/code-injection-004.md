# Runtime compilation: compiling at runtime and preventing code injection

## 1. What is runtime compilation?

**Runtime compilation** is the conversion of **source code, expressions, or an intermediate language into executable code or an executable representation while the application is running**, rather than compiling the entire program only at build or deployment time. An application may do this to support plugins, business rules, calculated expressions, dynamic templates, reports, or administrator-defined scripts.

The mechanisms involved can vary significantly:

- **Compiling source code:** Java `javax.tools.JavaCompiler`, C# Roslyn, certain JavaScript/WASM compilers, or runtimes supporting plugin compilation.
- **Evaluating a snippet/expression:** JavaScript `eval`/`Function`, Python `eval`/`exec`/`compile`, scripting engines, dynamic expression evaluators.
- **Loading compiled code:** class loaders, dynamic module imports, or plugin loaders.
- **Compiling a DSL (domain-specific language):** parsers translating filters/business rules into ASTs, bytecode, or an internal program.

These mechanisms **do not carry the same risk level**. A JIT compiler compiling code written and controlled by developers **is not by default code injection**. Risk appears when **data from a low-trust source becomes source code, control expressions, paths/modules, or choices capable of altering execution privileges**.

Within the **Code injection** chapter of the **Injection Prevention** module, the goal is to identify the boundary **data → source code → compiler/evaluator/loader → execution privileges**. This follows the same principle as SQL, NoSQL, OS command, LDAP, XPath, template, XSS, and prompt injection: untrusted data is interpreted as commands, queries, or active syntax. However, defenses must fit the **context of the sink**; you cannot use SQL escaping or HTML encoding to "protect" a JavaScript compiler.

### Learning objectives

After this lesson, readers will be able to:

1. Distinguish runtime compilation, dynamic evaluation, class loading, and normal JIT compilation.
2. Spot code injection points where input is concatenated into source strings or callers submit complete code snippets.
3. Understand why **successful compilation**, the `string` data type, character-checking regexes, or simple sandboxes **do not prove code is safe**.
4. Prefer turning requirements into **schema-backed data**, enums/allowlists, pre-compiled functions, or a restricted DSL.
5. Identify cases where running untrusted code is genuinely required and design appropriate **isolation, authorization, quotas, and observability**.
6. Write tests ensuring input does not enter code templates, compiler options, plugin loaders, or eval sinks outside policy.

## 2. Trust boundaries of a dynamic compilation system

An unsafe flow often begins with a need for "flexible configuration": a user enters an expression, the backend concatenates it into source, compiles it, and invokes the result under service privileges.

```mermaid
flowchart TD
    A["HTTP/JSON/file/config from low-trust source"] --> B{"How is the input used?"}
    B -->|"Concatenated into source / script"| C["Compiler / eval / loader"]
    C --> D["Code has service privileges"]
    D --> E["Files, network, data, secrets, resources"]
    B -->|"Validate schema / enum"| F["Permitted function/AST"]
    F --> G["Bounded business execution"]
    G --> H["Authorization + quota + output encoding"]
```

Each stage carries distinct risks:

| Stage | Examples | Risks to evaluate |
| --- | --- | --- |
| Receiving input | JSON `formula`, script file, plugin URL | Does the sender have the right to determine what kind of program runs? |
| Building source | String concatenation into JavaScript/Python/C# | Input escapes literal position or alters the expression. |
| Compile/parse | `JavaCompiler`, Roslyn, scripting compiler | Compiler bugs, resource exhaustion, annotation processors/plugins/hooks if enabled. |
| Loading module | Class loader, dynamic import, assembly load | Runs static initializers, module top-level code, load-time hooks. |
| Evaluate/execute | `eval`, `exec`, invoking compiled function | Reads/writes data, calls OS/network, accesses secrets, causes DoS. |
| Returning results | XML/HTML/JSON/template/log | May cause injection at another output sink if handled improperly. |

**Key point:** "Compiling" and "executing" are conceptually two different actions, yet **compiling does not equal harmless**. Some toolchains have plugins, annotation processors, macros, or build hooks that execute **during the compilation phase itself**. Furthermore, a compiler fed huge input can consume CPU/RAM even if the result is never executed.

## 3. Typical anti-patterns

### 3.1. JavaScript: concatenating expressions to create functions

```js
// UNSAFE — anti-pattern illustration, do not use in production.
function unsafeCalculate(rawExpression) {
  const fn = new Function("price", "return (" + rawExpression + ");");
  return fn(100);
}
```

If the API is intended to accept a pricing calculation, `rawExpression` has gone straight into **JavaScript source code**. The caller is no longer supplying only a value; they are choosing the **program** that `Function` compiles. A similar mechanism happens when using `eval` or passing strings into an evaluator with overly broad access.

There is no guarantee of safety just because input lacks semicolons or is only 100 characters long. A valid expression can still access any APIs exposed by the execution context.

### 3.2. Python: `compile` then `eval`/`exec`

```python
# UNSAFE — example of a broken trust boundary.
def unsafe_rule_check(raw_rule: str, price: float) -> bool:
    program = compile(raw_rule, "<user-rule>", "eval")
    return bool(eval(program, {"price": price}))
```

`compile` turns a string into a code object; `eval` actually evaluates that code. In a Python environment, names and objects can be accessed according to the globals/locals/builtins provided by the evaluator; naively attempting to shrink the namespace **is not a reliable sandbox**. With `exec`, users can also supply multiple statements, depending on mode and context.

**Do not treat setting `{"price": price}` in globals or removing a few builtins as a security boundary.** To accept business rules, use a restricted DSL or a programming feature with true isolation.

### 3.3. Java: client supplies source to `JavaCompiler`

```java
// UNSAFE — design pattern to avoid.
// userSource comes from low-trust HTTP/file.
String userSource = requestBody.get("source");

// If userSource is given to JavaCompiler and the generated class is loaded/run,
// the application has granted the ability to write Java programs to the sender.
// Compiling via javax.tools does not make untrusted source safe.
```

Beyond code executed after loading, **javac can run annotation processors** during compilation if configuration permits. This is why you must never say "we will try compiling it, and if it succeeds, run it." Disabling annotation processing reduces one specific surface, **does not sandbox the compiler**, and does not address execution of caller-written classes.

### 3.4. Seemingly fixed templates interpolating data into code

```js
// UNSAFE: userName is concatenated into a source literal.
const generatedSource =
  "function greet(){ return 'Hello " + userName + "'; }";
const greet = new Function(generatedSource + "; return greet;")();
```

A string with quotes or suitable syntax can break the literal boundary, causing the parser to interpret new source. Do not shift the problem from `eval(userInput)` to `eval("prefix" + userInput + "suffix")` and call it safe.

If the input is only a **name**, it must be passed as a **value to a function**, never written into source code.

## 4. When is runtime compilation legitimate?

Runtime compilation is not inherently a vulnerability. Classify the code source and purpose:

| Scenario | Program origin | Implementation approach |
| --- | --- | --- |
| VM/runtime JIT | Deployed application code | Manage dependencies, runtime updates, and privileges; not flagged as injection by default. |
| Compiling fixed server templates | Developer-controlled source | Control pipeline, source paths, plugins/processors, and output. |
| Selecting fee-calculation function | API enum | Call pre-compiled function; **no need to compile** per request. |
| Restricted report expressions | Schema-backed data fields/operations | Parser/AST/DSL with allowlist and complexity limits. |
| Internal plugins | Artifact supplied by trusted pipeline | Verify provenance, signatures/release controls, permission policy. |
| User-written scripts | Untrusted source by product design | Treat as **user code execution** feature; must isolate and enforce separate permissions. |
| Uploading source files for grading | Untrusted source | Isolated worker/container/microVM, limits on CPU/RAM/PID/FS/network and data. |

A sales API that only needs to compute discounts should not accept `javaSource` or `javascriptFormula`. "Allowing code input" is a decision about **execution privilege**, not merely a convenient implementation detail.

## 5. Priority defense: never compile client data

### 5.1. Mapping enums to pre-compiled functions

Suppose an API supports two ways to calculate a final price: `standard` and `member`. Instead of compiling caller-sent expressions, the backend only accepts the policy name and input price and executes fixed logic:

```java
import java.math.BigDecimal;
import java.util.Map;
import java.util.function.UnaryOperator;

public final class PricePolicy {
    private static final BigDecimal MEMBER_RATE =
            new BigDecimal("0.90");

    private static final Map<String, UnaryOperator<BigDecimal>> POLICIES =
            Map.of(
                "standard", amount -> amount,
                "member", amount -> amount.multiply(MEMBER_RATE)
            );

    public static BigDecimal finalPrice(
            String rawPolicy,
            BigDecimal amount,
            boolean verifiedMember
    ) {
        if (amount == null || amount.signum() < 0) {
            throw new IllegalArgumentException("Invalid amount");
        }
        if ("member".equals(rawPolicy) && !verifiedMember) {
            throw new SecurityException("Member policy not allowed");
        }

        UnaryOperator<BigDecimal> fn = POLICIES.get(rawPolicy);
        if (fn == null) {
            throw new IllegalArgumentException("Unknown price policy");
        }
        return fn.apply(amount);
    }
}
```

**Why this is safer:**

1. `rawPolicy` input only selects **a key in a server map**; it is not compiled into Java source.
2. Functions already exist in the compiled binary, tested, versioned, and deployed via standard release processes.
3. `amount` is a validated numeric value; at the HTTP boundary, strict parsing/schema checks for numeric type and size are still needed.
4. Permission to use the `member` policy is verified **independently of whether the policy exists**.
5. No dynamic class loading, compiler options, or bytecode output arise from requests.

If policies grow more complex, you can still use `Strategy`, rule tables, state machines, or decision tables rather than letting clients write programs.

### 5.2. When to use a fixed template?

You can compile a template fully controlled by the **developer/server**, then pass data through the execution API. JavaScript example:

```js
// Pre-written function, not constructed from user input.
function greet(userName) {
  return "Hello " + userName;
}

const userName = validatedNameFromRequest;
const message = greet(userName);
```

If an engine genuinely requires compiling templates at runtime, keep the **entire template source** fixed/trusted, while input values stay in a **data parameter** or strongly typed execution environment. Never modify templates via raw string concatenation, regex replacement, or inserting a "small code snippet" from a request.

## 6. Controlled DSLs: turning intent into schema-backed data

Many features marketed as "custom code" actually only need **filters, comparisons, calculations, or a permitted set of actions**. In this case, define a **structured DSL** instead of letting callers write JavaScript/Python source.

### 6.1. Data model replacing free-form expressions

Instead of accepting:

```json
{
  "expression": "total >= 100 && status === 'paid'"
}
```

Accept an API-specified structured form:

```json
{
  "op": "gte",
  "field": "total",
  "value": 100
}
```

Field names, operators, and value types can all be checked at runtime. TypeScript/Zod example:

```ts
import { z } from "zod";

const ruleSchema = z.discriminatedUnion("op", [
  z.object({
    op: z.literal("gte"),
    field: z.literal("total"),
    value: z.number().finite().min(0).max(1_000_000),
  }).strict(),
  z.object({
    op: z.literal("eq"),
    field: z.literal("status"),
    value: z.enum(["paid", "pending"]),
  }).strict(),
]);

type Order = {
  total: number;
  status: "paid" | "pending" | "cancelled";
};

export function matchesOrderRule(
  rawRule: unknown,
  order: Order,
): boolean {
  const rule = ruleSchema.parse(rawRule);

  switch (rule.op) {
    case "gte":
      return order.total >= rule.value;
    case "eq":
      return order.status === rule.value;
  }
}
```

`ruleSchema` accepts only **two specific operation types**; there is no `eval`, `new Function`, or arbitrary property/path selection. Operations using `order` must also be authorized and read from the correct tenant's data source.

**This is not a general-purpose compiler**. It is an interpreter/dispatcher for a small business set. Reducing the language down to an approved set of operations establishes a much clearer security boundary.

### 6.2. If a larger DSL is needed: parser → AST → validator → evaluator

```mermaid
flowchart LR
    A["DSL / structured JSON input"] --> B["Parser with fixed grammar"]
    B --> C["Typed AST"]
    C --> D["Semantic validation + allowlist"]
    D --> E["Authorization + complexity budget"]
    E --> F["Trusted interpreter / code generator"]
    F --> G["Bounded result"]
```

A DSL requires explicit properties:

- **Narrow grammar:** only operators/fields/functions required for business needs.
- **Typed AST:** never accept a `RawCode`, `RawExpression`, or arbitrary client-supplied function-name node.
- **Semantic validation:** each operator applies only to compatible fields and value types.
- **Complexity limits:** node count, depth, loops/recursion count, number magnitude, field count, and evaluation cost.
- **No extra privileges:** do not provide file I/O, network, reflection, imports, process spawning, or data writes unless required by business logic.
- **Data authorization:** users evaluate expressions only over records/fields they are permitted to view.
- **No silent language expansion:** every new grammar capability must undergo review like adding a privileged API.

If the DSL compiles to bytecode or SQL, the compiler must still generate code only from the **verified AST** and separate data values from code. Never take raw client source again and interpolate it into code templates after validation.

## 7. JavaCompiler: compiling server-controlled sources

Some Java applications genuinely need on-demand compilation of released code. **`javax.tools.JavaCompiler` is not a sandbox mechanism**; it is a compiler API. Therefore, it should only be used with **trusted** sources and configurations within the current application context.

Abbreviated example compiling a Java file already verified by the build pipeline/server side. **No request data appears in source or compiler options**:

```java
import java.nio.file.Path;
import javax.tools.JavaCompiler;
import javax.tools.ToolProvider;

public final class TrustedRuntimeCompile {
    public static void compileApprovedSource() {
        Path source = Path.of(
            "/srv/app/approved-source/ApprovedTransform.java"
        );
        Path outputDir = Path.of("/srv/app/compiled-approved");

        JavaCompiler compiler = ToolProvider.getSystemJavaCompiler();
        if (compiler == null) {
            throw new IllegalStateException("JDK compiler unavailable");
        }

        // The paths above are server-managed and cannot be overwritten by users.
        int exitCode = compiler.run(
            null, null, null,
            "-proc:none", // Do not run annotation processors.
            "-d", outputDir.toString(),
            source.toString()
        );
        if (exitCode != 0) {
            throw new IllegalStateException("Compilation failed");
        }

        // Class not yet loaded or invoked; that is a separate trust decision.
    }
}
```

Limitations of the example to clarify:

1. `getSystemJavaCompiler()` typically requires a JDK environment with a compiler; not every Java runtime has one.
2. `-proc:none` prevents annotation processing in javac via this option, reducing one layer of compile-time execution. It **does not sandbox the compiler**, nor restrict what a loaded/executed class can do afterward.
3. `source` and `outputDir` must be server-controlled paths, **not just path strings checked by regex**. Pre-create the output directory with appropriate permissions and prevent unintended file/symlink substitution.
4. Classpath, module path, compiler plugins, annotation processors, environment, and dependent artifacts all require policies. The short example does not implement that entire policy.
5. `JavaCompiler.run` performs work inside the application process and **has no automatic safe cancellation deadline**. If the source is low-trust, move compilation to an isolated, resource-limited worker—and still **must not** treat successful compilation as permission to run that code.
6. Loading a Java class can trigger initialization logic at time of use; running a method of the generated class is **code execution**, not a data-read operation.

**Rule:** do not swap fixed source for `sourceFromRequest` merely because `-proc:none` is enabled, the classpath is restricted, or a few keywords were checked. If a feature allows users to submit Java programs, that is an **untrusted code** execution system requiring a dedicated isolation architecture.

## 8. Secondary boundaries when generating and loading code

### 8.1. Source is not the only sink

A runtime compilation system often allows specifying compiler options, paths, module names, and classpaths. These are also sensitive inputs:

| Input affecting compiler | Risk | Appropriate measure |
| --- | --- | --- |
| Source code / expression | Code injection or running unauthorized programs | Trusted source only or isolate per untrusted-code execution model |
| Compiler options | Enable processors/plugins, alter output, change classpath | Fixed server option set, policy per compiler version |
| Classpath/module path | Load attacker-controlled dependencies or classes | Trusted artifact registry, fixed paths, provenance checks |
| Annotation processor / macro / plugin | **Code runs during compile time** | Disable if unneeded; if needed, use only trusted processors/plugins |
| Source/output folder | Read/write outside allowed area, symlinks/TOCTOU | Dedicated workspace, minimal filesystem permissions |
| Class name / package / module | Point to unintended types, name collisions | Server-controlled mappings and namespaces |
| Dynamic import / class loader | Execute module top-level / static initialization | Load only approved artifacts; treat load as an execution boundary |
| Error/diagnostic output | Leak paths, source, secrets, or cause log injection | Return only appropriate error codes; redact/cap logs |

**Never take compiler paths, plugins, or source from an HTTP field merely because it is a syntactically valid string.** Type validation prevents malformed input, while program and resource selection must be managed by the server.

### 8.2. Do not confuse runtime compilation with template/rendering

A template engine, OGNL/SpEL/MVEL expression, query DSL, or XSLT engine can parse and evaluate its own syntax. Not all of these tools are compilers for general-purpose languages, yet if input is placed into a **privileged expression position**, the risk remains contextual injection.

Example—a UI configuration needing to insert a customer name:

- **Correct:** pass `customerName` as a data variable so the template renderer performs output encoding.
- **Wrong:** concatenate `customerName` into *template source* and use an engine capable of evaluating expressions or calling methods.
- **Wrong at another sink:** bind data properly but insert HTML output into the DOM via an unsafe API.

You must know **which functions and objects the expression engine actually permits calling**. Do not assume escaping `{`, `}`, `$`, or quotes suffices to protect every DSL.

### 8.3. "Blocking dangerous keywords" does not create a sandbox

Blocking `import`, `require`, `exec`, `open`, or a few method names via regex is unreliable: languages have aliases, equivalent syntax, object graphs, Unicode, reflection, or alternative API call paths. A program can also trigger an infinite loop or allocate huge data without using any banned function name.

**Building a feature allowlist** is stronger than character-string blacklists. For user-written general-purpose code, use **privilege and resource isolation**, not source filtering alone.

## 9. If user-written code must run: designing isolation

Products such as online judges, notebooks, plugin marketplaces, or automation tools may **intentionally** let users submit code. This is no longer "how to escape input to avoid code injection," but rather **executing untrusted programs under a defined privilege model**.

A reference architecture:

```mermaid
flowchart TD
    A["User submits source"] --> B["Authentication / quota / size limit"]
    B --> C["Bounded job queue"]
    C --> D["Isolated worker, no secrets"]
    D --> E["Compile inside isolation"]
    E --> F{"Compile succeeded?"}
    F -->|"No"| G["Filtered diagnostics + output cap"]
    F -->|"Yes"| H["Execute inside isolation + deadline"]
    H --> I["Teardown entire sandbox / cleanup"]
    G --> I
    I --> J["Bounded result + audit"]
```

### Layers to evaluate

| Layer | Purpose |
| --- | --- |
| **Separate boundary** | Never compile/run user source inside the process holding sessions, DB credentials, and internal privileges. |
| **Identity** | Worker runs under a low-privilege user/role; do not grant root or unnecessary host privileges. |
| **Filesystem** | Separate temporary workspace, read-only mounts where possible, quotas, and prevent host filesystem access. |
| **Network** | Block egress/ingress by default if unneeded by the task; restrict DNS/metadata endpoints. |
| **Secrets** | Do not pass backend tokens, database credentials, cloud metadata, or environment into the worker. |
| **System calls** | Seccomp/AppArmor/SELinux/namespace/VM boundary per threat model and platform. |
| **Resource quota** | CPU, wall time, RAM, PID, disk, file descriptors, output files, log bytes, and concurrency; use cgroup/container/job limits or platform equivalents. |
| **Artifact provenance** | Toolchains, images, and dependencies pinned/updated; package fetching governed by policy. |
| **Cleanup** | Reclaim process trees, containers/VMs, temp files, handles, and job state. |
| **Monitoring** | Audit by job ID, caller, resource usage; do not log sources/secrets beyond policy. |

**Containers are not absolute boundaries.** If the threat model includes code intentionally trying to break out of a sandbox or untrusted multi-tenant runs, consider stronger isolation like microVMs/VMs, resource-separated workers, syscall restrictions, kernel/runtime patching policies, and defense in depth. Test those assumptions on real infrastructure.

### Both compilation and execution require limits

Even before code runs, a compiler can consume heavy resources on complex inputs, macros/processors, dependencies, or excessive modules. Limit source size, dependency graphs, file counts, CPU/memory, disk, process counts, and wall-clock budgets **for both compile and run**.

If compilation finishes after the deadline while descendants remain active, the job has not been safely reclaimed. An HTTP request timeout or canceling a Promise does not automatically kill compiler/runtime processes. Use a supervisor and cleanup policy appropriate to the OS/container.

### Input permissions, results, and retries

- Never use client input to decide dataset access permissions. A sandboxed program sees only **files and services authorized by the owner**.
- Pass data in through strongly typed interfaces; never hand production credentials to untrusted code.
- Bound and check outputs, avoiding stack traces that reveal host paths or secrets.
- For tasks with side effects, use a staging environment and publish results only after validating correctness.
- Job retries require idempotency or partial-result handling policies; do not automatically re-run untrusted code indefinitely.

## 10. Testing runtime compilation and code injection

Tests must confirm **input is handled as data or execution privileges are isolated**, not merely confirm the compiler threw no errors. For injection test cases, use a test environment with dummy data and no privileges to real resources.

| Test case | Input/condition | Expected result |
| --- | --- | --- |
| Select valid policy | `policy=standard` | Calls exact server function, does not run compiler/eval. |
| Non-existent policy | `policy=arbitrary` | Rejected by enum/registry before execution. |
| Code-like string | `"return 1 + 1"` in a name field | Remains a data string or rejected by schema; never becomes a function body. |
| Quotes, parentheses, special chars | Input contains `'`, `"`, `(`, `)`, `;` | Does not alter fixed source; does not break out of literal. |
| Out-of-set DSL operator | `op=callFunction` | Rejected by AST/schema. |
| Sensitive DSL field | `field=secret` | Blocked by allowlist and authorization policy. |
| Wrong DSL type | Compare `total` to object/string | Rejected by runtime schema. |
| Overly deep/large DSL | Many nested nodes | Blocked by depth/node count/complexity limits. |
| Request-driven dynamic eval | Caller sends raw `expression` | Normal endpoint has no eval sink; does not run source. |
| Controlled compiler options | Client sends `compilerFlags`/`classpath` | Cannot alter server options/paths. |
| Unapproved annotation processor | Source with independent processor/plugin | Not loaded/run in trusted pipeline. |
| Caller-uploaded plugin/class | Unapproved source/artifact | Not loaded in production backend. |
| Sandbox tries out-of-bounds file read | Test code accesses dummy file outside workspace | Denied by filesystem policy. |
| Sandbox tries network access | Test code calls non-allowlisted dummy endpoint | Blocked by network policy. |
| Sandbox tries reading environment | Test code lists environment variables | Sees no backend secrets/credentials. |
| Non-terminating code | Infinite loop in worker | Hit by wall-clock/CPU timeout, worker reclaimed. |
| Oversized source | Input exceeds size/file/dependency limit | Blocked before or inside quota-enforced worker. |
| Excessive output | Program produces continuous logs/output | Byte cap enforced, does not exhaust RAM/disk. |
| Process tree | Code spawns child processes in sandbox | Supervisor/VM cleanup handles per policy. |
| Concurrent jobs | Requests exceed quota | Queues and concurrency limits control resources. |
| Output to HTML | Data contains markup | HTML sink performs context-aware encoding; no XSS. |
| Second-order injection | Code-like string stored in DB | Remains data upon retrieval; not concatenated into dynamic compiler. |

### Testing the "invariant source" property

For a feature that only selects a function by policy, unit tests can directly assert the list of called functions, with **no compile/eval calls**. For a DSL, assert the parser builds an AST with only permitted nodes, validation rejects unlisted nodes, and the evaluator reads only authorized fields.

```text
Given:
  input is a policy name or schema-backed rule document
When:
  value contains quotes or code-like text
Then:
  - no source is generated/compiled from raw input
  - no eval/new Function/exec is called on the input string
  - dispatches only to allowlisted functions/AST nodes
  - user/tenant permissions are applied before reading data
  - results are bounded and encoded at output sinks
```

If the product intentionally runs untrusted source, integration tests must verify **actual isolation** on target infrastructure: filesystem, network, secrets, CPU/RAM/PID, timeouts, process tree, artifact cleanup, and multi-tenant separation. Never simply mock the sandbox API and conclude it is safe.

## 11. Observability, incident response, and design changes

Signs warranting investigation may include:

- High frequency of requests containing out-of-contract `source`, `expression`, or `script`.
- Presence of a dynamic compiler/evaluator on an endpoint meant solely for data processing.
- Compiler receiving sources or options differing from the approved registry.
- Sudden CPU/RAM spikes in workers, high process counts, or job timeouts.
- Compile errors returning internal path details, classpaths, modules, or sensitive sources.
- Tasks running under overly privileged accounts or extra environment variables holding secrets.

When a code injection path is discovered:

1. **Stop** untrusted sources from entering compiler/eval/load on paths not designed for running code.
2. Determine the privilege scope the source could reach: host, DB, filesystem, network, cloud credentials.
3. Replace source generation with data binding/enums/DSLs if business logic does not need arbitrary code.
4. If the feature must run code, move it into dedicated isolation and re-evaluate the threat model.
5. Add regression tests across trust boundaries, compiler options, and output sinks.
6. Audit logs/telemetry against secret policies; do not leak source or tokens via error reports.

A patch that merely blocklists a keyword may reduce one symptom of the bug, yet typically **fails to fix the data/code boundary**. Architectural remediation is the durable path.

## 12. Common misconceptions

- **"Compiling is not executing, so it is always harmless."** Compilation can consume heavy resources and run processors/plugins/macros depending on the toolchain.
- **"Code that compiles cleanly is safe."** Compilers check syntax/types, not access permissions or program intent.
- **"A regex blocking `import`/`exec` is enough."** Languages have many equivalent syntaxes; blacklists do not make a sandbox.
- **"Restricting globals in Python `eval` is a sandbox."** Simple namespace mechanisms must not be used as security boundaries for untrusted Python code.
- **"Node.js `vm` isolates attacker code by default."** `vm` is not a complete security mechanism for untrusted code; genuine isolation aligned with the threat model is needed.
- **"Admin-entered code is always trusted."** Admin accounts can be compromised; policies for plugins/runtime code must still be separated.
- **"Just escape strings before concatenating into source."** There is no universal escape for expressions, literals, identifiers, module paths, and target languages.
- **"Using an AST is automatically safe."** ASTs with nodes for calling functions, raw code, or accessing arbitrary resources can still grant out-of-contract privileges.
- **"Containers equal absolute safety."** Isolation depends on the kernel, mount/network configuration, privileges, and sandbox escape potential.
- **"Timeouts prevent code injection."** Unwanted code can cause damage before timing out.
- **"JSON is data so it cannot become code."** JSON can be fed by mappers into unsafe DSL/compiler/templating sinks.
- **"Compiler/runtime output is safe for any sink."** Results can still contain malicious HTML/SQL/template/prompt payloads requiring downstream context defenses.

## 13. Code review checklist: Runtime compilation

1. Is there any place receiving `source`, `expression`, `formula`, `script`, template, plugin, or source fragment from client/file/DB and passing it to a compiler, `eval`, or loader?
2. Does the business logic truly require **running arbitrary code**, or only data values, enums, rule tables, Strategies, or a restricted DSL?
3. If using a DSL, do grammar/AST, functions, fields, operators, types, and complexity have explicit allowlists?
4. Is any low-trust input concatenated into source strings prior to compilation, including via stored data (*second-order injection*)?
5. Are compiler options, classpath/module path, annotation processors, plugins, source/output folders, and dependencies controlled by the trusted server/pipeline?
6. Are compile, load, and execute boundaries distinguished; is code that can run right at compile/load time identified?
7. When user source is genuinely permitted, do compilation and execution occur outside high-privilege backends in isolated workers?
8. Are workers constrained in user/role, filesystem, network, secrets, CPU, RAM, PID, disk, output, deadline, and concurrency?
9. Are user/tenant permissions and resource read permissions checked independently of validation/compilation?
10. Are there procedures for cleanup, process tree termination, retry/idempotency management, and handling partial results?
11. Do diagnostics and logs avoid exposing secrets, internal paths, and sensitive source; is output to HTML/SQL/templates/prompts sink-encoded/bound?
12. Have unit/integration tests proven data does not become code, toolchain options cannot be altered, and isolation genuinely blocks out-of-scope resources?

**Core principle:** **never let low-trust data become source code to be compiled or executed**. For standard business needs, choose **pre-compiled functions, schema-backed values, enums, or a restricted DSL**. If a product intentionally accepts code from users, treat it as a **special execution privilege** that must be separated from the backend and protected by isolation, authorization, limits, and testing in a realistic environment.
