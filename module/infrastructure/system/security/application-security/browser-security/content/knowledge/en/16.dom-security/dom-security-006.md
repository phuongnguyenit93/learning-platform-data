# eval: Dynamic Code Execution Risks in JavaScript and DOM XSS

JavaScript can generate and execute code from a string through APIs such as `eval()`, `Function()`, or by passing a string to `setTimeout()` and `setInterval()`. These APIs turn data into a program. If the string can be controlled by a user, URL, API, or an untrusted component, the application can inadvertently execute code with the privileges of the open page.

This is a major category of **DOM-based XSS**: untrusted data flows from a source to an execution sink without proper control. An attacker does not necessarily need to make the server return an HTML page containing a script; legitimate JavaScript already on the page can read malicious data itself and pass it to `eval()`.

This lesson belongs to the **DOM security** chapter within `SECURITY_APPLICATION_SECURITY_BROWSER_SECURITY`: analyzing security boundaries between the browser, origin, cookies, and web applications; understanding Same-Origin Policy, CORS, and isolation mechanisms; practicing defense against XSS, CSRF, and clickjacking with CSP, Trusted Types, security headers, and verifying real-world behavior.

## 1. Learning Objectives

After this lesson, learners can:

1. Explain why `eval()` and string-executing APIs create code injection risks.
2. Distinguish between direct eval, indirect eval, `Function()`, and string-based timers.
3. Trace data from source to execution sink in a DOM XSS flow.
4. Replace string execution with `JSON.parse()`, action allowlists, function mapping, and restricted parsers.
5. Explain the role of CSP `script-src` and the `unsafe-eval` directive.
6. Understand how Trusted Types protects certain DOM injection sinks and its limitations regarding dynamic code execution.
7. Inspect source code, DevTools, and response headers to find, verify, and remediate risks.

## 2. Why Is eval Dangerous?

`eval()` takes a string and parses that string as JavaScript code:

```js
const expression = '1 + 2';
const result = eval(expression);
console.log(result); // 3
```

The example above looks harmless because the string is a constant written by the developer. Risk arises when the string is constructed from externally controllable data:

```js
const expression = new URLSearchParams(location.search).get('expression');
const result = eval(expression); // Unsafe
```

If the URL contains:

```text
?expression=alert(document.domain)
```

then the code in the parameter can run in the page's origin when that snippet executes. On a logged-in page, the script can manipulate the DOM, send same-origin requests, read data accessible to JavaScript, or alter the UI to deceive users.

**Principle:** data must remain data. Never turn untrusted strings into JavaScript code.

### eval Is Not a Data Parser

Some applications use `eval()` to read JSON or configuration:

```js
const settings = eval('(' + serverResponseText + ')');
```

This is a dangerous and unnecessary choice. JSON is a data format with a standard parser:

```js
const settings = JSON.parse(serverResponseText);
```

`JSON.parse()` only parses JSON syntax; it does not execute JavaScript expressions, functions, or statements. However, parsed data must still undergo schema validation and must not be passed onward into an unsafe HTML/URL/script sink.

## 3. APIs That Can Execute Strings as Code

It is not only `eval()` that warrants review. The following APIs can compile or execute strings under certain call patterns:

| API/Call | Behavior | Risk |
| --- | --- | --- |
| `eval(source)` | Parses and executes a JavaScript string | Untrusted data sources can become executable programs. |
| `new Function(source)` | Compiles a string into a new function | Dynamic code generation; input strings can alter the function body. |
| `Function(source)` | Creates a function from a string | Shares the same dynamic code execution risk group. |
| `setTimeout(source, delay)` | If the first argument is a string, it is processed as code | The timer becomes an execution sink. |
| `setInterval(source, delay)` | If the first argument is a string, it is repeatedly processed as code | Untrusted code can be executed repeatedly. |
| `javascript:` URL | Some navigation contexts treat the URL as JavaScript code | Data controlling the URL can lead to code execution. |
| Inline event handlers (`onclick`, `onerror`, etc.) | Attribute values are processed as handler code | Never use data to construct dynamic handlers. |

### Function Constructor

```js
const operation = 'return 10 * 2';
const calculate = new Function(operation);
console.log(calculate()); // 20
```

`Function()` creates a new function from a string. Unlike direct eval, the created function does not capture the caller's local lexical scope; its body runs in the global scope of the corresponding realm. This **does not make it safe**: the code can still access permitted global APIs and manipulate the document.

Do not concatenate data into the constructor:

```js
const userCode = new URLSearchParams(location.search).get('code');
const run = new Function(userCode); // Unsafe
run();
```

### String-Based Timers

Do not use:

```js
setTimeout("document.querySelector('#status').textContent = 'Done'", 1000);
```

Pass a function instead:

```js
setTimeout(() => {
  document.querySelector('#status').textContent = 'Done';
}, 1000);
```

A function argument is invoked as a callback already defined in application code; it does not require the parser to compile a new string.

### Direct eval and Indirect eval

Direct eval occurs when calling `eval(...)` directly by identifier. Under certain conditions, the evaluated code can access the caller's local lexical scope. This makes the string's effects unpredictable and able to influence variables in the current scope, especially in non-strict code.

Indirect eval calls the eval function through another reference, for example:

```js
const run = eval;
run('console.log("global scope")');
```

Indirect eval evaluates code in the global scope rather than the caller's lexical scope. This calling form **does not reduce code injection risk**; the code is still executed.

Do not use strict mode or indirect eval as a remediation. The proper fix is to eliminate evaluating untrusted code.

## 4. DOM XSS: Source, Transformation, and Execution Sink

A DOM XSS flow usually has three components:

1. **Source:** where data enters the application.
2. **Transformation:** steps that parse, decode, concatenate, or process data.
3. **Sink:** an API causing data to be interpreted as HTML, URLs, CSS, or executable code.

```mermaid
flowchart LR
    S["Untrusted source<br/>URL, postMessage, API, storage"] --> T["JavaScript processing<br/>decode, concatenate, transform"]
    T --> E["Execution sink<br/>eval / Function / string timer"]
    E --> X["Code runs in the page's origin"]
    X --> D["DOM, same-origin requests,<br/>user data and actions"]
```

### Sources to Inspect

- `location.search`, `location.hash`, `location.pathname`, and other URL values.
- `document.referrer` and navigation information.
- Data received from `window.postMessage()`.
- API responses, CMS data, user-generated content.
- `localStorage`, `sessionStorage`, IndexedDB, and JavaScript-readable cookies.
- DOM attributes or `data-*` generated from external data.
- Messages from extensions, widgets, or integrated components if the application receives them.

Not every source is always malicious. However, data from these sources must be treated as untrusted until validated for its intended use.

### Execution Sinks to Review

- `eval(...)`.
- `new Function(...)` or `Function(...)`.
- `setTimeout(...)`/`setInterval(...)` with a string argument.
- Custom wrappers that invoke the APIs above.
- Expression/template libraries that compile strings into JavaScript.

A function named `runExpression`, `compileRule`, `executeTemplate`, or `evaluateConfig` is not necessarily safe. Read its implementation and locate the underlying execution APIs.

### Source-to-Sink Example

The following code contains DOM XSS:

```js
const params = new URLSearchParams(location.search);
const command = params.get('command');

if (command) {
  eval(command); // Source from URL goes straight into execution sink
}
```

Calling `decodeURIComponent()`, Base64 decoding, `JSON.stringify()`, or character replacement before `eval()` does not make this flow safe. Those transformations do not prove the string contains only harmless data.

## 5. Replacing eval by Keeping Data as Data

The solution depends on the original intent. There is no single universal parser suitable for every requirement.

### 5.1. Reading JSON with JSON.parse

If the input is JSON:

```js
const raw = '{"theme":"dark","pageSize":20}';
const parsed = JSON.parse(raw);

if (
  typeof parsed !== 'object' ||
  parsed === null ||
  typeof parsed.theme !== 'string' ||
  !Number.isInteger(parsed.pageSize)
) {
  throw new Error('Invalid configuration');
}

const allowedThemes = new Set(['light', 'dark', 'system']);
if (!allowedThemes.has(parsed.theme)) {
  throw new Error('Unsupported theme');
}
```

`JSON.parse()` handles syntax; schema checks and allowlists handle business validity. Do not use `eval()` to read JSON, object literals, or configuration.

### 5.2. Selecting Actions from an Allowlist

If the application uses a string to choose an action, map action names to fixed functions:

```js
const actions = new Map([
  ['show-help', () => showHelpPanel()],
  ['refresh-list', () => refreshList()],
  ['open-settings', () => openSettings()]
]);

function runAction(actionName) {
  const action = actions.get(actionName);
  if (!action) {
    throw new Error('Unsupported action');
  }
  return action();
}

const requestedAction =
  new URLSearchParams(location.search).get('action');

if (requestedAction) {
  runAction(requestedAction);
}
```

The string from the URL only selects an action already defined by the developer. It cannot introduce new JavaScript statements. If the action mutates data, the server must still authenticate the user, enforce authorization, and protect against CSRF as required.

### 5.3. Using switch for Small Choice Sets

```js
function formatValue(value, format) {
  switch (format) {
    case 'uppercase':
      return value.toUpperCase();
    case 'lowercase':
      return value.toLowerCase();
    case 'trim':
      return value.trim();
    default:
      throw new Error('Unsupported format');
  }
}
```

This is appropriate when the set of operations is finite and explicit. Do not accept an arbitrary JavaScript expression and attempt to filter dangerous keywords with regex.

### 5.4. If Mathematical Expressions Are Needed

Some applications need to let users enter expressions like `2 * (3 + 4)`. Do not use `eval()` to evaluate them. Choose a maintained math parser library, or build a small parser for a restricted grammar:

- Integers/decimals.
- Allowed operators (`+`, `-`, `*`, `/`).
- Parentheses.
- Limits on length, depth, and value range.
- No property access, arbitrary function calls, assignments, `this`, global objects, or JavaScript statements.

The parser must produce an Abstract Syntax Tree (AST) and evaluate each node according to the defined grammar. Never turn the AST back into a JavaScript string and call `eval()`.

### 5.5. If Modules or Plugins Must Be Loaded

Do not build code from strings to load plugins. Use a static module list or mapping of approved identifiers:

```js
const pluginLoaders = new Map([
  ['reports', () => import('./plugins/reports.js')],
  ['charts', () => import('./plugins/charts.js')]
]);

async function loadPlugin(name) {
  const load = pluginLoaders.get(name);
  if (!load) throw new Error('Disallowed plugin');
  return load();
}
```

The list above is bundled inside application code; data only selects a predefined module. Never construct arbitrary module paths from query strings or API responses.

## 6. CSP and the unsafe-eval Directive

Content Security Policy can block certain APIs that evaluate JavaScript strings. With `script-src` omitting `'unsafe-eval'`, compliant browsers block mechanisms such as `eval()`, `Function()`, and string-based timers.

Example response header:

```http
Content-Security-Policy: default-src 'self'; script-src 'self'; object-src 'none'; base-uri 'none'
```

There is no `'unsafe-eval'` in `script-src`, so string-execution APIs are blocked by CSP. If the application adds:

```http
Content-Security-Policy: script-src 'self' 'unsafe-eval'
```

then the policy permits those APIs to operate. Never add `'unsafe-eval'` just to silence errors from an old library or development build; identify which library requires it and replace or reconfigure it.

### CSP Is Not a Data Filter

CSP reduces the likelihood of dynamic code execution when a bug exists, but it does not turn a malicious string into safe data. If CSP is absent in another environment, the configuration is relaxed, or another sink exists, the vulnerability can still be exploited.

You should:

- Remove `'unsafe-eval'` from production policies.
- Start with `Content-Security-Policy-Report-Only` when observing impact before enforcement.
- Inspect violation reports and identify dependencies using eval.
- Switch to CSP enforcement after resolving legitimate dependencies.
- Maintain appropriate policies for `script-src`, `object-src`, `base-uri`, and other resource sources.

### wasm-unsafe-eval Is a Separate Directive

WebAssembly has its own compilation mechanism. In environments requiring WebAssembly, CSP can use `'wasm-unsafe-eval'` to allow compiling/instantiating WebAssembly without opening up JavaScript `eval()` privileges like `'unsafe-eval'`. Add it only if the application genuinely needs it and after verifying target browser support.

Do not use `'unsafe-eval'` as a catch-all fix for WebAssembly errors; choose the least privilege that meets functional needs.

## 7. Trusted Types: Controlling Selected Injection Sinks

Trusted Types adds a mechanism allowing applications to pass only trusted typed values into certain DOM injection sinks. Common examples include `innerHTML`, `outerHTML`, `insertAdjacentHTML`, and APIs related to parsing strings as HTML or scripts in supporting browsers.

A CSP can enable enforcement:

```http
Content-Security-Policy: require-trusted-types-for 'script'; trusted-types app-html
```

The application must create a policy named `app-html` following reviewed rules, typically integrating a maintained HTML sanitizer. Never create a policy that returns the input string unchanged without validation.

### Trusted Types Does Not Replace Removing eval

Trusted Types focuses on injection sinks defined and supported by the browser. Some script-sink APIs may integrate with Trusted Types, yet support scope and data type requirements vary by API and user agent. Do not assume that enabling Trusted Types automatically protects every `eval()`, `Function()`, or code-compilation path.

For dynamic code execution:

- Eliminate executing untrusted strings.
- Use CSP `script-src` without `'unsafe-eval'`.
- Verify Trusted Types enforcement and API compatibility separately.
- Never treat a value having type TrustedScript as proof that its content is safe; the policy producing it must still be controlled.

Trusted Types, CSP, and source-to-sink review are complementary layers, each addressing a portion of the risk.

## 8. "Sanitization" Techniques That Do Not Solve eval Injection

| Incorrect Approach | Why It Is Unsafe |
| --- | --- |
| Stripping strings like `alert` or `document` | JavaScript has many equivalent expressions; blocklists cannot cover the language. |
| Allowing only alphanumeric characters via regex | Can still permit unintended syntax; JavaScript's grammar is vast and complex. |
| Base64-encoding before eval | Base64 is only a representation; once decoded, the code still executes. |
| Percent-encoding then decoding before eval | Encoding is not a sanitizer; after decoding it is still a code string. |
| Using `JSON.stringify()` then eval | Stringifying does not make code safe data if evaluated afterward by a JavaScript parser. |
| Using indirect eval or strict mode | Changes certain scope rules without eliminating code execution capability. |
| Relying solely on CSP | CSP can be loosened, lack support, or miss other sinks; the data flow must be fixed. |
| Relying solely on Trusted Types | Does not cover every API or every form of code execution; a flawed policy can trust malicious data. |

If business requirements demand an expression language, define a small grammar, parse it into an AST, restrict allowed nodes, and evaluate it with a custom interpreter. Never attempt to make full JavaScript safe through string filtering.

## 9. Practice: Identifying DOM XSS via eval

Practice only on a local lab page you control. Never test payloads on someone else's website and never use real cookies/tokens.

### 9.1. Create the Test Page

Create an HTML page with:

```html
<!doctype html>
<html lang="en">
<meta charset="utf-8">
<title>DOM XSS eval lab</title>
<h1>Eval lab</h1>
<p id="result">Not run yet</p>
<button id="unsafe-run">Run expression from URL (unsafe)</button>
<button id="safe-run">Run allowlisted action</button>
<script>
  const result = document.querySelector('#result');

  document.querySelector('#unsafe-run').addEventListener('click', () => {
    const source = new URLSearchParams(location.search).get('expression');
    if (source) {
      // Intentionally vulnerable in lab: never use in real applications.
      const value = eval(source);
      result.textContent = String(value);
    }
  });

  const actions = new Map([
    ['show-message', () => 'This is a fixed message'],
    ['double-demo', () => String(2 * 10)]
  ]);

  document.querySelector('#safe-run').addEventListener('click', () => {
    const name = new URLSearchParams(location.search).get('action');
    const action = actions.get(name);
    result.textContent = action ? action() : 'Unsupported action';
  });
</script>
</html>
```

Open the lab page with a test query:

```text
?expression=1%20%2B%202
```

Click the unsafe button and observe the result `3`. Then try the string:

```text
?expression=alert(document.domain)
```

Click the unsafe button to observe the code running in the lab's origin. This is an intentional demonstration of a source (query string) connected to a sink (`eval`). Use only in a controlled environment.

### 9.2. Comparing the Safe Approach

Open the page with:

```text
?action=show-message
```

Click the allowlist button. The string only selects a predefined function. Try `?action=alert(1)` or a name not in the mapping; the application displays “Unsupported action” and does not execute that string.

### 9.3. Observing with DevTools

1. Open the **Sources** tab and set a breakpoint at the `eval` call.
2. Inspect the call stack to identify the source, intermediate variables, and sink.
3. Open **Network** to confirm the query string was loaded with the document.
4. Observe the Console and DOM after running.
5. Replace the eval snippet with the allowlist mapping and re-run the inputs.
6. Confirm data no longer enters a string-execution API.

### 9.4. Testing CSP

The lab page example in section 9.1 uses an inline script for brevity. Before testing the policy below, move that JavaScript into a same-origin file such as `/lab.js` and reference it with `<script src="/lab.js"></script>`. If you keep an inline script without a valid nonce/hash, `script-src 'self'` will block the lab script itself; in that case the test no longer isolates `eval()` behavior alone.

If the lab server can configure response headers, add:

```http
Content-Security-Policy: default-src 'self'; script-src 'self'; object-src 'none'; base-uri 'none'
```

Reload the page and click the unsafe button. Browsers supporting CSP will reject `eval()` because the policy does not allow `'unsafe-eval'`; observe the violation message in the Console. The allowlist button continues to work because it calls a function already present in the script without compiling a string.

Afterward, solely for demonstration, test a policy with `'unsafe-eval'` in the lab environment. Observe `eval()` working again. Do not retain that configuration in production.

### 9.5. Evidence to Record

| Evidence | What to Verify |
| --- | --- |
| URL containing test expression | Input data comes from the query string. |
| Call stack at eval | The source-to-sink path is identified. |
| Payload result in lab | Proves the string executed under the lab origin. |
| Allowlist fix | The string only selects an existing action without generating new code. |
| CSP Console | `eval()` is blocked when `'unsafe-eval'` is absent. |
| Regression inputs | Invalid action names are rejected with no side effects. |

## 10. Source Code Review in Projects

When reviewing a repository, search for both direct APIs and wrappers:

```bash
rg -n -i "\\beval\\s*\\(|\\bnew\\s+Function\\s*\\(|\\bFunction\\s*\\(|\\bsetTimeout\\s*\\(|\\bsetInterval\\s*\\(" src
```

This is an initial search, not complete proof. Results may include tests, mocks, vendor libraries, or harmless string timers; conversely, wrappers, aliases, or dynamic function names might be missed.

For each match:

1. Read the entire call flow, not just the line containing eval.
2. Determine whether the string is a developer-controlled constant or data from an external source.
3. Locate where data is decoded, concatenated, parsed, or temporarily stored.
4. Decide whether dynamic expressions/code are truly needed or only selecting an operation.
5. Replace with a data parser, allowlist, mapping, or restricted interpreter.
6. Add tests with normal inputs, malformed inputs, and test payloads in a safe environment.
7. Verify production CSP does not require `'unsafe-eval'`.

Do not delete a dependency or API based solely on its name. A library might use eval for a specific feature; investigate alternative configurations/builds and test functionality before removing it.

## 11. Checklist for Defending Against eval and DOM XSS

| Item | Review Question | Expected Outcome |
| --- | --- | --- |
| Dynamic execution | Are eval, Function, or string-based timers present? | Remove or restrict to strictly controlled constant code; never accept external data. |
| Source | Does data originate from URLs, postMessage, APIs, storage, or DOM? | Trace source-to-sink and treat external data as untrusted. |
| Data parsing | Is eval used to read JSON/config? | Use JSON.parse and schema validation. |
| Action selection | Are strings used to pick an action? | Use a Map/switch allowlist to fixed functions. |
| Expression | Can users enter formulas/expressions? | Use a restricted parser/AST/interpreter, never JavaScript eval. |
| Timer | Do setTimeout/setInterval receive strings? | Pass callback functions. |
| CSP | Does production script-src contain unsafe-eval? | Remove unless justified by an evaluated requirement; monitor report-only before enforcement. |
| Trusted Types | Is it used as a substitute for removing eval? | No; apply within its DOM sink scope and verify support. |
| Testing | Are payloads and invalid inputs tested? | Verify outputs, side effects, and call stacks. |
| Logging | Are raw tokens/PII logged when debugging DOM XSS? | Use dummy data and correlation IDs; never log secrets. |

## 12. Self-Check Questions

1. Why is `eval(location.search)` DOM XSS even when the server does not return a malicious script?
2. How do direct eval and indirect eval differ in lexical scope? Why are both dangerous with untrusted data?
3. Why is `new Function()` unsafe even though the new function does not capture the caller's lexical scope?
4. How does string-based `setTimeout()` differ from passing a callback function?
5. Why is `JSON.parse()` more suitable for reading JSON than `eval()`? Why is schema validation still needed after parsing?
6. When a user must choose an action, why is a Map/switch allowlist safer than executing a string?
7. Which mechanisms does CSP `script-src` without `'unsafe-eval'` block? Does it replace fixing source-to-sink flows?
8. Which injection sinks does Trusted Types protect, and why should it not be treated as covering every dynamic code API?
9. Why do Base64, percent-encoding, and blocklists fail to make JavaScript strings safe?
10. How can you use DevTools to prove data from a URL reached an execution sink and verify a fix eliminated that flow?

**Completion criteria:** learners can identify string-executing APIs, trace DOM XSS source-to-sink paths, replace dynamic evaluation with data processing or allowlisted actions, configure CSP without `'unsafe-eval'`, and provide test evidence demonstrating untrusted data is no longer executed as JavaScript.
