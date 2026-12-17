# Avoid eval, Function, and String-Based Timers

JavaScript can turn a string into executable code. APIs such as `eval`, the `Function` constructor, and string-based timers allow a program to interpret data as source code at runtime. When the string can be influenced by users, APIs, messages, or stored data, the boundary between data and code disappears. The outcome can be code injection, session hijacking, unauthorized actions, data access, or command execution within the environment holding the application's privileges.

Most use cases that historically led developers to use these APIs have safer alternatives: `JSON.parse` for reading JSON, callback functions for scheduling work, handler lookup tables for actions, restricted expression parsers for formulas, and auto-escaping template engines for content. If untrusted code genuinely must be executed, `eval` or `Function` cannot be turned into a sandbox with a few string checks; a dedicated isolation boundary designed for that purpose is required.

This lesson falls within the scope of protecting the JavaScript context in input/output processing. The goal is to keep data as data, avoid compiling untrusted strings into code, and control dynamic execution points.

## Learning Objectives

After this lesson, developers can:

- Explain the risks of `eval`, the `Function` constructor, and string-based timers.
- Distinguish between direct `eval`, indirect `eval`, and functions created with `Function`.
- Replace string evaluation with JSON parsing, callbacks, allowlisted handlers, or restricted expression parsers.
- Identify indirect dynamic execution paths in event handlers, templates, plugins, and libraries.
- Use Content Security Policy to restrict certain forms of dynamic code execution.
- Design isolation boundaries when product requirements genuinely demand running externally supplied code.
- Test and review code to detect code injection prior to release.

## 1. The Boundary Between Data and Code

A string received from a request, URL, database, message queue, or third-party API must be treated as data. When a program converts that string into source code and executes it, the data can control program flow and access the privileges granted to the running code.

For example, an application receives a user-submitted configuration or expression. If it uses a schema-driven parser, it accepts only published fields and values. If it concatenates the string into `eval`, the content can become JavaScript syntax and get executed.

~~~mermaid
flowchart TD
    A["Data from user / API / message"] --> B{"Processing method"}
    B -->|"Parse by format"| C["JSON / schema / restricted parser"]
    C --> D["Validated data values"]
    D --> E["Fixed application logic"]
    B -->|"Compile string"| F["eval / Function / timer string"]
    F --> G["Dynamic code runs with application privileges"]
~~~

Remember: validating data before calling `eval` does not establish a safe boundary if JavaScript syntax can still be introduced. A string can pass simple character checks and still carry unintended syntactic meaning. Character allowlists also cannot replace a parser and structured data model.

## 2. Why `eval` Is Dangerous

`eval` takes a string and interprets it as JavaScript code within the current execution environment.

### 2.1 Direct `eval` and Indirect `eval`

**Direct `eval`** occurs when calling `eval` directly in the form `eval(...)`. In this case, the evaluated code can see the lexical environment of the call site, including local variables according to JavaScript rules. That widens the scope of data the dynamic string can access.

**Indirect `eval`** occurs when `eval` is invoked through another reference, such as assigning `eval` to a variable and calling that variable, or invoking it via another expression. The evaluated code runs in global scope rather than the call site's lexical scope. This does not make it safe: the code can still access global capabilities granted to the current realm.

Whether direct or indirect, `eval` still executes source code. The difference in scope does not eliminate code injection.

### 2.2 Example of Unsafe Usage

~~~ts
function calculateFromInput(userExpression: string): unknown {
  // Unsafe: input data is interpreted as JavaScript code.
  return eval(userExpression);
}
~~~

Do not use `eval` to compute expressions, parse JSON, read configuration, convert types, or select actions. If the string comes from a user or external system, it may contain code beyond the original intent.

Nor should data be assumed safe because it was read from a database. Stored data may have been created by an older application version, an import, a compromised account, or another integration source. Untrustedness depends on provenance and modifiability, not on whether the data currently resides in a database.

## 3. The `Function` Constructor Also Compiles Strings into Code

The `Function` constructor creates a new function from strings describing parameters and the function body.

~~~ts
const buildRule = new Function("record", "return " + ruleText);
const result = buildRule(record);
~~~

This is unsafe if `ruleText` can be influenced by users or external sources. The `Function` constructor compiles strings into JavaScript. It typically runs in global scope and does not close over local lexical variables at the creation site, yet it still holds the privileges of the current global environment.

Do not confuse `Function` not seeing local variables with a sandbox. If the global environment holds sensitive APIs or data, dynamic code can still use them. In browsers, globals can include the DOM, storage, and web APIs; in Node.js, actual privileges depend on the environment and exposed capabilities.

Variants also need to be audited, including:

- The `Function` constructor.
- The `AsyncFunction` constructor obtained from an async function's prototype.
- `GeneratorFunction` and `AsyncGeneratorFunction` constructors.
- Libraries or wrappers that ultimately generate functions from strings.
- Template tools or rule engines that compile untrusted content into JavaScript.

Do not search only for the `eval` keyword. Trace where strings are converted into code and find the final execution API.

## 4. String-Based Timers Are a Form of Dynamic Code Execution

In browser environments, `setTimeout` and `setInterval` can accept either a callback function or a code string. When a string is passed, its content is processed as JavaScript code after the delay.

~~~js
// Unsafe: the string will be interpreted as code when the timer fires.
setTimeout("refreshDashboard()", 1000);

// Unsafe: string-based timer with dynamic content.
setInterval(userProvidedCode, 5000);
~~~

String-based timers have the same data/code boundary problem as `eval`. Delaying execution does not reduce the risk. Data may change before the timer fires or originate from an untrusted source.

Use a callback function:

~~~js
setTimeout(refreshDashboard, 1000);

setInterval(() => {
  refreshDashboard();
}, 5000);
~~~

If arguments need to be passed, use a closure or callback arguments supported by the API:

~~~js
setTimeout(() => {
  refreshRecord(recordId);
}, 1000);
~~~

In Node.js, timer APIs primarily accept callback functions; do not rely on runtime-specific behavior. The consistent safety rule is to pass only function references or application-defined callbacks, never code strings.

### 4.1 Controlling the Timer Lifecycle

Using callbacks does not automatically make every timer operationally safe. You should:

- Validate and bound the delay if the value comes from a request or configuration.
- Store the timer handle so `clearTimeout` or `clearInterval` can be called when the component, request, or session ends.
- Avoid creating multiple uncleaned intervals.
- Never construct callbacks via string concatenation.
- Ensure the callback verifies current state and permissions before performing sensitive operations.
- Do not treat timers as an exact timing guarantee; the event loop can delay callbacks.

## 5. Replace `eval` with Appropriate Data Processing

Identify the actual requirement before selecting an alternative.

| Requirement | Approach to Avoid | Appropriate Approach |
|---|---|---|
| Reading JSON | `eval` or `Function` | `JSON.parse` and runtime schema validation |
| Selecting an action | Constructing function names or source code from strings | Allowlist of action names mapped to fixed handlers |
| Evaluating expressions | `eval(expression)` | Restricted expression parser or dedicated library |
| Configuration | Executing untrusted JavaScript config files | JSON or schema-backed declarative data format |
| Scheduling | `setTimeout` with a string | Callback function |
| Templates | Compiling untrusted templates into JavaScript | Template engine with auto-escaping and restricted privileges |
| Business rules | Creating functions from rule text | Declarative rule model and restricted interpreter |

### 5.1 Parse JSON with `JSON.parse`

JSON is a data format, not JavaScript source code. Use a JSON parser:

~~~ts
type ProfileInput = {
  displayName: string;
  notificationsEnabled: boolean;
};

function parseProfileInput(raw: string): ProfileInput {
  const parsed: unknown = JSON.parse(raw);

  if (
    parsed === null ||
    typeof parsed !== "object" ||
    Array.isArray(parsed)
  ) {
    throw new Error("Profile must be an object");
  }

  const value = parsed as Record<string, unknown>;

  if (
    typeof value.displayName !== "string" ||
    value.displayName.length < 1 ||
    value.displayName.length > 80
  ) {
    throw new Error("Invalid display name");
  }

  if (typeof value.notificationsEnabled !== "boolean") {
    throw new Error("Invalid notification setting");
  }

  return {
    displayName: value.displayName,
    notificationsEnabled: value.notificationsEnabled
  };
}
~~~

`JSON.parse` only validates JSON syntax. The application must still verify runtime types, permitted fields, lengths, value ranges, and business rules. Avoid merging untrusted objects into configuration or permission objects; map only validated fields.

### 5.2 Use Allowlisted Handlers for Actions

If the client sends an action such as `refresh`, `export`, or `cancel`, do not turn the action name into code and execute it. Map known names to fixed handlers:

~~~ts
type ActionName = "refresh" | "export" | "cancel";

const handlers: Record<ActionName, () => Promise<void>> = {
  refresh: async () => {
    await refreshDashboard();
  },
  export: async () => {
    await exportCurrentReport();
  },
  cancel: async () => {
    await cancelCurrentJob();
  }
};

async function dispatchAction(rawAction: unknown): Promise<void> {
  if (
    typeof rawAction !== "string" ||
    !Object.hasOwn(handlers, rawAction)
  ) {
    throw new Error("Unsupported action");
  }

  const action = rawAction as ActionName;
  await handlers[action]();
}
~~~

This example illustrates the allowlist pattern only. In real applications, handlers must accept validated parameters and check user/resource permissions before side effects. Do not use arbitrary property names to access methods on an object prototype.

### 5.3 Use a Restricted Expression Parser for Formulas

If the product needs users to enter formulas, use an expression parser designed for a small language instead of `eval` or `Function`.

A grammar might allow only:

- Numbers within a published range.
- Necessary arithmetic operators.
- Parentheses.
- Allowlisted variable names.
- A fixed set of math functions with known parameter counts.

Reject constructs outside the grammar such as property access, arbitrary function calls, variable assignment, declarations, imports, global access, arbitrary object creation, or loops.

After parsing, evaluate the AST with an application-controlled interpreter. Set limits on expression length, AST depth, node count, operation count, and time. A safe parser can still be abused to exhaust CPU or memory without resource limits.

## 6. Do Not Turn Templates or Rules into Arbitrary Code

Some products allow users to create email templates, pricing formulas, approval rules, or workflows. Customizability does not imply needing to run arbitrary JavaScript.

Prefer a declarative model:

- Templates store content and pre-defined placeholders.
- Rules store conditions, operators, and values according to a schema.
- Workflows store steps drawn from a permitted action set.
- Expressions use an AST with a restricted grammar.
- Actions are invoked via authenticated and authorized server APIs.

For example, a declarative rule might consist of `field`, `operator`, and `value`:

~~~json
{
  "field": "orderTotal",
  "operator": "greaterThan",
  "value": 1000000
}
~~~

The application checks whether `field` is on the allowlist, whether `operator` is valid for the data type, and whether `value` is within range. The interpreter executes only implemented operators. Do not convert this object into JavaScript source.

If users genuinely need to write real scripts, treat that as an untrusted-code-execution product with its own threat model, isolation, resource limits, least privilege, and operational procedures.

## 7. Template Engines and the JavaScript Context

Template engines can compile templates into functions for fast rendering. That does not mean users should be allowed to submit arbitrary templates to be compiled at runtime.

Distinguish clearly:

- **Developer-controlled templates:** Can be compiled at build time or in a controlled deployment environment.
- **User-supplied template content:** Must be treated as untrusted data. Allow only placeholder syntax or constrained rich text.
- **Data rendered into templates:** Requires auto-escaping for HTML, attribute, URL, or JavaScript contexts.
- **Template expression engines:** Must restrict access to objects, functions, properties, and resources.

Do not grant user templates direct access to global objects, request/session objects, the filesystem, network, secrets, or administrative APIs. If an engine has a sandbox or restricted mode, read its documentation and test the actual boundaries; do not assume an option named `sandbox` creates a strong security boundary.

## 8. Content Security Policy and `unsafe-eval`

Content Security Policy (CSP) can reduce the ability to execute dynamically generated code in the browser. The `script-src` directive with `unsafe-eval` permits certain string-to-code compilation mechanisms, including `eval`, the `Function` constructor, and string-based timers in browsers enforcing the corresponding CSP.

A policy without `unsafe-eval` typically helps the browser block these APIs. However:

- CSP is an additional defense layer, not a substitute for removing unnecessary code generation.
- Some legacy libraries may depend on `eval` or `Function` for optimization and need replacement or appropriate build configurations.
- Do not add `unsafe-eval` just to make the application run without evaluating the dynamic execution path.
- Test CSP on real flows, monitor violation reports, and address compatibility.
- CSP does not prevent code injection in server-side runtimes or environments that do not enforce CSP.

Prefer a strict CSP, avoid `unsafe-eval`, and restrict script sources according to the application architecture. If a temporary exception must be kept, document its rationale, scope, and removal plan.

## 9. If Untrusted Code Truly Must Run

Some products genuinely need to run plugins, automation scripts, or customer-supplied code. This is a special case that must be architected as a code execution system.

Do not treat the following measures as reliable sandboxes:

- Stripping a few dangerous keywords with regex.
- Blocking a few global names like `window` or `process`.
- Running `Function` in a narrow scope.
- Wrapping `eval` in `try/catch`.
- Using an iframe without proper `sandbox`, origin, and messaging policies.
- Using Node.js `vm` as the sole security boundary for adversarial code.

A stronger isolation boundary typically requires a separate process or environment with:

- Zero secrets or credentials belonging to the main application.
- Restricted filesystem and network permissions.
- Quotas on CPU, memory, execution time, and process count.
- Not running under a high-privilege account.
- Communication with the host through a narrow, schema-validated, authenticated API.
- Timeouts, execution cancellation, and resource monitoring.
- Controlled logging and auditing that do not record sensitive data.
- Dedicated update, patching, and incident-response processes.

In the browser, a sandboxed iframe with an isolated origin can be part of a privilege-reduction architecture, but it requires careful configuration and checks on `postMessage` messages, origins, navigation, and permissions. Do not assign untrusted data into the parent page's DOM.

If the product does not truly need arbitrary code execution, do not open this attack surface. Use a DSL or restricted declarative model instead.

## 10. Indirect Dynamic Execution Paths to Audit

Code generation can hide behind helpers or libraries. When reviewing, look for these patterns:

- `eval` and aliases or references stored in variables.
- `Function`, `AsyncFunction`, `GeneratorFunction`, and their corresponding constructors.
- `setTimeout` or `setInterval` receiving a string.
- `setAttribute` with an event name such as `onclick` and a handler string.
- Dynamically generated event handler attributes in HTML.
- `document.write` or DOM APIs that parse HTML strings.
- Template engines compiling user-supplied content.
- Rule engines or expression engines capable of invoking arbitrary functions/globals.
- Plugin libraries loading and executing scripts dynamically.
- WebAssembly or module loaders fed uncontrolled inputs.

Not every dynamic import or module loader is equivalent to `eval`. However, if the module name or loading URL is user-controlled, check the source allowlist, permissions, and artifact integrity. Dynamically loaded code is still executable code running with the privileges of the receiving environment.

## 11. Common Mistakes When Replacing `eval`

### 11.1 Replacing `eval` with `JSON.parse` While Skipping Validation

`JSON.parse` does not execute JavaScript, but the parsed data is still untrusted. Validate the schema and map only allowed fields. Do not use an arbitrary JSON object to update an entire model or configuration.

### 11.2 Replacing `eval` with an Overly Broad Custom Parser

An expression parser can inadvertently support function calls, property access, or unintended syntax. Start with the smallest grammar needed, reject unknown tokens, and test the AST. Do not try to build a miniature JavaScript if the product only needs a few operations.

### 11.3 Using Callbacks Whose Handlers Still Perform Unauthorized Actions

Callback functions eliminate string compilation, but handlers still need permission and state checks. Do not let users pick an arbitrary function reference or directly access internal methods by property name.

### 11.4 Using CSP to Mask a Code Generation Point

CSP can block certain APIs in the browser, but code can still run in a server runtime, another worker, or an environment where CSP does not apply. Remove the root cause in code and use CSP to strengthen defense.

## 12. Testing and Reviewing

### 12.1 Functional Testing

- Valid JSON is parsed into data and validated against the schema.
- Malformed JSON is rejected with an appropriate error.
- Action names outside the allowlist are rejected.
- Timers receive callback functions only.
- Callbacks are cleaned up when components or tasks end.
- Expression parsers accept only the published grammar.
- User templates cannot access globals or sensitive objects outside design bounds.
- Every handler operation checks permissions and state.

### 12.2 Security Testing

- Search for `eval`, the `Function` constructor, and string-based timers in source, bundles, and dependencies.
- Check for aliases or wrappers calling those APIs.
- Verify input from URLs, APIs, messages, and databases cannot become source code.
- Test unexpected fields, wrong data types, long strings, and deeply nested structures.
- Verify CSP rejects `eval`/`Function`/string timers when `unsafe-eval` is disallowed.
- Confirm third-party libraries do not unexpectedly require `unsafe-eval`.
- Audit all APIs marking HTML as trusted and all DOM sinks accepting strings.
- Ensure logs do not record source code, tokens, or sensitive data.

### 12.3 Static Analysis and Dependency Review

Use lint rules or static analysis to detect:

- `no-eval` and equivalent rules for the `Function` constructor.
- `setTimeout`/`setInterval` with a string as the first argument.
- Raw HTML APIs and dynamically generated event handlers.
- Template compilation from runtime data.
- Script or module imports from user-controlled URLs.

Audit dependencies and built bundles, because code generation can live inside libraries rather than appearing directly in application source. When a dependency requires `unsafe-eval`, look for a newer version, a different build mode, or an alternative library.

## 13. Pre-Release Checklist

- [ ] No `eval` or `eval` aliases are used with runtime data.
- [ ] No functions are created with the `Function` constructor from strings.
- [ ] No strings are passed to `setTimeout` or `setInterval`.
- [ ] Timers use callback functions and are cleaned up properly across their lifecycle.
- [ ] JSON is parsed with `JSON.parse` and validated against a schema at runtime.
- [ ] Actions are dispatched through an allowlist of fixed handlers.
- [ ] User expressions use a restricted parser/AST with resource quotas.
- [ ] User templates and rules are not compiled into arbitrary JavaScript.
- [ ] `Function` scope, regex filters, and Node `vm` are not treated as security sandboxes.
- [ ] If untrusted code must run, an isolation boundary, least privilege, and resource limits are in place.
- [ ] CSP disallows `unsafe-eval` unless the application has an approved exception.
- [ ] Static analysis scans source code, bundles, and dependencies.
- [ ] Parsed data is still validated and authorized before side effects.
- [ ] Tests cover malicious inputs, schema violations, timers, and CSP behavior.
- [ ] Logs and telemetry do not expose source code or sensitive data.

## Conclusion

`eval`, the `Function` constructor, and string-based timers all turn strings into JavaScript code and create code injection risks whenever those strings can be controlled externally. Replace them with `JSON.parse` plus schema validation, callback functions, allowlisted handlers, restricted expression parsers, or declarative template models. CSP without `unsafe-eval` helps block additional code-generation paths in the browser, but does not replace fixing the code. If untrusted code genuinely must be executed, isolate it from the main application and restrict privileges and resources. Keeping data as data is the simplest and most sustainable way to prevent unintended execution.
