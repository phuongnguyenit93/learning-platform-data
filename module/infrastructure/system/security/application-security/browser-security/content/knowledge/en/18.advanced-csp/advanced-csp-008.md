# Unsafe-eval: controlling dynamic JavaScript execution with CSP

## 1. What is unsafe-eval?

`'unsafe-eval'` is a **Content Security Policy (CSP)** source expression. When declared in `script-src`, it allows a page to use APIs that compile strings into JavaScript code, such as `eval()`, `Function()`, and string forms of `setTimeout(string)` or `setInterval(string)`.

These APIs accept string data yet treat the string as source code. If the data originates from a URL, form, message, storage, or external service, an attacker can alter the executed code. This is a dangerous sink category commonly linked to DOM-based XSS and code injection.

Example:

```js
const input = new URLSearchParams(location.search).get("name") ?? "";

// Unsafe: constructing JavaScript source from data.
setTimeout("showGreeting('" + input + "')", 100);
```

CSP can block this kind of dynamic compilation if the policy omits `'unsafe-eval'`. However, adding that source expression just to make a legacy library work strips the page of an important defense layer.

**Rule:** only enable `'unsafe-eval'` after proving a mandatory dependency requires it, assessing the risk, and establishing a removal plan. In new applications, design so runtime string compilation is unnecessary.

This article belongs to the **Advanced CSP** chapter of module **SECURITY_APPLICATION_SECURITY_BROWSER_SECURITY**. The topic connects CSP with DOM execution sinks, XSS, output encoding, Trusted Types, cookies, sessions, and browser defense mechanisms.

After this lesson, you will be able to:

- Explain which behaviors CSP `'unsafe-eval'` allows.
- Distinguish `'unsafe-eval'`, `'unsafe-inline'`, and `'wasm-unsafe-eval'`.
- Understand the role of `script-src` and its fallback relationship with `default-src`.
- Distinguish eval-like execution from loading scripts from external sources.
- Locate dependencies or code snippets requiring dynamic evaluation.
- Replace eval, Function, and string timers with data-processing APIs or callbacks.
- Deploy CSP Report-Only, collect violations, and test policies.
- Understand how Trusted Types helps control certain script sinks and its limitations.

## 2. What does CSP control?

CSP is a security policy sent by the server to the browser, typically via an HTTP response header:

```http
Content-Security-Policy: default-src 'self'; script-src 'self'
```

`default-src` acts as a fallback for many resource groups when specialized directives are not declared. `script-src` defines script sources and related code execution behaviors. More specialized directives such as `script-src-elem` and `script-src-attr` focus on script elements and event handler attributes.

For `'unsafe-eval'`, treat `script-src` as the primary directive to inspect. `script-src-elem` only controls script elements; adding sources only to that directive is not how eval-like execution is granted. If `script-src` is omitted, the browser can use `default-src` as a fallback. Therefore, a policy with only `default-src 'self'` can also block dynamic evaluation under CSP rules.

CSP does not replace authentication, authorization, output encoding, or data validation. It is a browser-side defense layer restricting what a document is allowed to execute or load.

### 2.1. Related script directives

| Directive | Primary scope |
|---|---|
| `script-src` | Script sources and related script controls, including eval-like execution |
| `script-src-elem` | Scripts loaded/executed via `<script>` elements |
| `script-src-attr` | Inline event handler attributes like `onclick` |
| `default-src` | Fallback when the corresponding specialized directive is not declared |

Inspect the full policy and actual directives in the response. `script-src-elem` is not a replacement fallback for `script-src` when the browser checks eval-like execution.

## 3. APIs affected by unsafe-eval

### 3.1. eval()

`eval()` parses a string into JavaScript source and executes it:

```js
const expression = "2 + 3";
const result = eval(expression); // 5
```

Data can change the program being executed. Beyond injection risk, `eval()` hinders static analysis, optimization, and data flow control.

To read JSON, use `JSON.parse()`:

```js
const data = JSON.parse('{"theme":"dark","page":2}');
console.log(data.theme);
```

`JSON.parse()` parses the JSON data format without executing JavaScript expressions. Still, parsed data must undergo schema, type, and business-permission checks before use.

### 3.2. Function constructor

`Function()` creates a new function from source strings:

```js
const calculate = new Function("a", "b", "return a + b");
console.log(calculate(2, 3));
```

Do not concatenate input into the function body:

```js
// Unsafe if input can be influenced by the user.
const run = new Function("return " + userExpression);
```

If an operation needs to be selected, map operation names to predefined functions:

```js
const operations = {
  add: (a, b) => a + b,
  subtract: (a, b) => a - b,
  multiply: (a, b) => a * b,
};

function calculate(operation, a, b) {
  const fn = operations[operation];

  if (typeof fn !== "function") {
    throw new TypeError("Unsupported operation");
  }

  return fn(a, b);
}
```

### 3.3. String timers

String-accepting timers also require the browser to compile strings into code:

```js
// Unsafe.
setTimeout("refreshDashboard()", 1000);
setInterval("pollStatus()", 5000);

// Use function callbacks.
setTimeout(refreshDashboard, 1000);
setInterval(pollStatus, 5000);
```

When passing data is needed, use closures or callback parameters:

```js
const message = new URLSearchParams(location.search).get("message") ?? "";

setTimeout(() => {
  output.textContent = message;
}, 1000);
```

Data remains data. There is no need to serialize it into JavaScript source.

### 3.4. Summary table

| API | Behavior | Typical suitable alternative |
|---|---|---|
| `eval(string)` | Compiles and executes JavaScript source | `JSON.parse` for JSON; dedicated parser for expressions; predefined logic |
| `new Function(string)` | Creates a function from a source string | Pre-written functions, dispatch tables, build-time precompilation |
| `setTimeout(string)` | Compiles string when timer fires | Callback function |
| `setInterval(string)` | Repeats string compilation | Callback function |
| `WebAssembly.compile()` / `new WebAssembly.Module()` | Compiles WebAssembly bytes | Check `'wasm-unsafe-eval'` and trusted module sources |

Not every data-processing or function-creating API is an eval-like sink. For instance, `JSON.parse()` is not `eval()`. `import()` loads modules via module semantics; it does not mean allowing string eval. Classify by actual behavior rather than blocking every API containing "parse", "compile", or "function" in its name.

## 4. Distinguishing unsafe-eval, unsafe-inline, and wasm-unsafe-eval

These three source expressions serve different purposes.

| Source expression | What does it allow? | Not equivalent to |
|---|---|---|
| `'unsafe-eval'` | APIs compiling strings to JavaScript such as `eval`, `Function`, and string timers; in CSP-supporting browsers, WebAssembly compilation | Allowing all inline scripts |
| `'unsafe-inline'` | Certain inline scripts, event handlers, or inline styles depending on directive and policy | Allowing `eval()` or string timers |
| `'wasm-unsafe-eval'` | WebAssembly compilation in browsers supporting this keyword | Allowing JavaScript `eval()` or `Function()` |

`'wasm-unsafe-eval'` is a narrower permission for WebAssembly compilation needs. If an application only needs WebAssembly, evaluate using this keyword instead of `'unsafe-eval'`. `'unsafe-eval'` is broader and can permit JavaScript string evaluation as well.

`'unsafe-inline'` does not solve string timer errors. A page can allow inline scripts while still blocking `eval()`; conversely, allowing `'unsafe-eval'` does not automatically allow inline event handlers.

### 4.1. Nonces and hashes do not grant eval permission

Example policy using a nonce:

```http
Content-Security-Policy: default-src 'self'; script-src 'self' 'nonce-RANDOM_PER_RESPONSE'
```

A nonce authorizes specific script elements with a matching nonce. It does not make arbitrary strings passed into `eval()` or string timers permissible code. Hashes likewise verify specific script content against declared digests; they are not a way to grant permission for dynamic evaluation.

### 4.2. strict-dynamic does not replace unsafe-eval

`'strict-dynamic'` adjusts how trust from a nonce/hash propagates to dynamically loaded scripts in supporting browsers. It relates to loading and trusting script elements.

It is not an alias for `'unsafe-eval'` and does not permit `eval()` or string timers. Do not add `'unsafe-eval'` just because a policy uses nonces or `'strict-dynamic'`.

## 5. Why does unsafe-eval increase XSS risk?

When an application lets untrusted data reach an eval-like sink, data can become source code. If an attacker controls that data, the application risks executing unintended statements.

### 5.1. Source → sink flow

```mermaid
flowchart TD
    A["Untrusted data source<br/>URL / form / message / storage"] --> B["Concatenated or converted to string"]
    B --> C["eval / Function / string timer"]
    C --> D["JavaScript engine compiles source"]
    D --> E["Code runs in page execution context"]
    E --> F["DOM XSS / API calls / data manipulation"]
```

If code runs in `https://app.example.com`, it has the privileges of the JavaScript environment at that origin. Same-Origin Policy does not block same-origin scripts. Nor does CORS protect against scripts already running in an allowed origin.

### 5.2. CSP is a barrier, not a fix for data flow

A policy without `'unsafe-eval'` can block certain sinks even if code accidentally invokes them. Yet if the application depends on policy to stop dangerous input, the design flaw persists.

A development environment may use a looser policy than production; a reverse proxy might accidentally strip headers; a subpage may be served from another origin with a weaker policy. Fix source-to-sink flows and deploy CSP as an additional defense layer.

### 5.3. HttpOnly does not prevent same-origin script injection

A session cookie can be protected:

```http
Set-Cookie: __Host-session=OPAQUE_ID; Path=/; Secure; HttpOnly; SameSite=Lax
```

`HttpOnly` prevents scripts from reading the cookie directly via `document.cookie`. However, scripts already executing in the page can still send requests; the browser attaches matching cookies automatically. Therefore, preventing eval-like injection remains critical even when cookies are HttpOnly.

## 6. Why do libraries need dynamic evaluation?

Some older libraries or systems use dynamic evaluation for historical reasons:

- Template engines compiling templates into JavaScript functions at runtime.
- Framework development modes generating dynamic functions or expressions to aid debugging.
- Expression libraries letting users enter formulas.
- Legacy instrumentation tools or sandboxes using eval to execute configs.
- Adapters or plugins using the Function constructor to generate callbacks.
- Certain runtimes/WebAssembly loaders requiring separate compilation permissions.

Do not assume every framework requires `'unsafe-eval'`. Needs depend on version, build mode, plugins, and configuration. The same library may use dynamic evaluation in development while not needing it in production if using precompiled builds.

### 6.1. Finding dependencies that require unsafe-eval

Practical workflow:

1. Read the CSP violation in Console and note the violated directive.
2. Inspect the stack trace to find the caller of `eval`, `Function`, or string timers.
3. Determine whether the file belongs to the application or a dependency.
4. Check the dependency's version and production configuration.
5. Look for precompile modes, interpreters, build-time transforms, or an eval-free library release.
6. Write tests confirming features still work when the policy lacks `'unsafe-eval'`.
7. Consider an exception only if no reasonable alternative exists and the risk is accepted.

Never enable `'unsafe-eval'` site-wide simply to silence an unanalyzed console error.

### 6.2. Development vs. production

Some dev tools use dynamic code to generate source maps, hot reload, or debug functions. That is no reason for production to keep this privilege.

- Use production builds and appropriate compiler configurations.
- Precompile templates at CI/build time.
- Strip dev-only runtimes, debug helpers, and unnecessary plugins.
- Inspect final bundles, not just source code.
- Run smoke tests under the real production CSP.

If a dependency only works with `'unsafe-eval'`, consider upgrading, replacing, or isolating that feature onto a separate origin with minimal data/privileges. A separate origin reduces blast radius but does not make dynamic evaluation safe.

## 7. Alternatives to unsafe-eval

### 7.1. Use JSON.parse for JSON data

Do not use eval to parse JSON:

```js
// Unsafe and unnecessary.
const settings = eval("(" + jsonText + ")");

// Appropriate for JSON.
const settings = JSON.parse(jsonText);
```

After parsing, validate the schema:

```js
function readSettings(text) {
  const value = JSON.parse(text);

  if (
    value === null ||
    typeof value !== "object" ||
    Array.isArray(value)
  ) {
    throw new TypeError("Settings must be an object");
  }

  if (!["light", "dark"].includes(value.theme)) {
    throw new TypeError("Invalid theme");
  }

  return { theme: value.theme };
}
```

`JSON.parse` does not execute functions, getters, or JavaScript expressions. Still, do not trust fields merely because parsing succeeded; structure, types, and bounds must be validated.

### 7.2. Use a dispatch table instead of the Function constructor

If input selects an action, use an object/Map holding predefined callbacks:

```js
const handlers = new Map([
  ["save", () => saveDocument()],
  ["preview", () => showPreview()],
  ["cancel", () => cancelEdit()],
]);

function handleAction(name) {
  const callback = handlers.get(name);

  if (!callback) {
    throw new TypeError("Invalid action");
  }

  callback();
}
```

Input only picks an allowed key. It cannot supply new code.

### 7.3. Use a restricted parser/interpreter for expressions

If the product genuinely needs users to input expressions, never pass those strings straight to eval or Function. Use a parser producing an AST and an interpreter supporting only necessary nodes, such as:

- Numeric literals.
- Addition/subtraction/multiplication/division.
- Variables on an allowlist.
- Pre-selected math functions.
- Limits on depth, node count, and computation time.

Never expose `window`, `document`, `fetch`, constructors, or prototypes to expressions. Parsers/interpreters need dedicated review and testing; a naive custom sandbox can introduce new vulnerabilities.

### 7.4. Precompile templates at build time

If a template engine compiles templates into JavaScript:

- Compile templates in the build pipeline.
- Ship pre-generated functions/modules.
- Never compile user-submitted templates inside the browser.
- If user-authored templates are supported, process them in a strictly bounded sandbox without granting main-origin privileges.

Precompilation removes the need for production to generate source code from strings at runtime while letting templates be checked before release.

### 7.5. WebAssembly: use narrower permission when needed

If the application needs to compile WebAssembly at runtime, evaluate `'wasm-unsafe-eval'` in supporting browsers rather than granting the broader `'unsafe-eval'`. WebAssembly sources must still be controlled, integrity-verified, and restricted in what capabilities they can access from the page.

Do not assume WebAssembly is automatically safe simply because it is not JavaScript. Modules can still consume CPU/memory or act through imports provided by the application.

## 8. Sample CSP policy without unsafe-eval

A policy can start from:

```http
Content-Security-Policy: default-src 'self'; script-src 'self' 'nonce-{RANDOM_NONCE}'; object-src 'none'; base-uri 'none'; frame-ancestors 'none'
```

In the HTML response, the nonce must be a cryptographically random value, fresh per response, and matching between the header and authorized script elements:

```html
<script nonce="RESPONSE_NONCE">
  initializeApplication();
</script>
```

The example illustrates structure only. Applications may need `connect-src`, `img-src`, `style-src`, `font-src`, `form-action`, or other directives per actual features. Avoid adding `'unsafe-inline'` or `'unsafe-eval'` to resolve errors without analysis.

### 8.1. Do not use fixed nonces

Nonces must be unpredictable and never reused across responses. If a nonce is hardcoded in HTML or shared across sessions, an attacker can predict or recover the nonce and weaken the policy.

Generate the nonce on the server and insert the exact same value into the CSP header and authorized script elements in the exact response. Do not log nonces alongside sensitive data unnecessarily.

### 8.2. Combining with other directives

`'unsafe-eval'` does not replace other directives. A hardened policy typically considers:

| Directive | Purpose |
|---|---|
| `object-src 'none'` | Blocks unnecessary plugins/objects |
| `base-uri 'none'` | Prevents changing base URL via base tag |
| `frame-ancestors 'none'` | Prevents embedding if business needs do not require it |
| `form-action 'self'` | Restricts where forms submit |
| `connect-src` | Restricts fetch/XHR/WebSocket/EventSource |
| `script-src` | Restricts script sources and eval-like execution |

Tailor policies to actual architecture. For example, `frame-ancestors 'none'` does not fit if the product must be embedded in a partner portal; in that case, allowlist specific frame ancestors.

## 9. Report-Only and violation reporting

Before enforcing a policy across a large application, you can deploy `Content-Security-Policy-Report-Only`:

```http
Content-Security-Policy-Report-Only: default-src 'self'; script-src 'self'; object-src 'none'; report-uri /csp-report
```

A Report-Only policy logs violations without blocking behavior. It helps uncover legitimate scripts, dependencies, or legacy features using dynamic evaluation.

### 9.1. Collecting reports

Modern CSP reporting mechanisms can use `Reporting-Endpoints` with the `report-to` directive; `report-uri` is an older mechanism still helpful for browser compatibility.

Illustrative configuration example:

```http
Reporting-Endpoints: csp-endpoint="https://reports.example.com/csp"
Content-Security-Policy-Report-Only: default-src 'self'; script-src 'self'; report-to csp-endpoint; report-uri /csp-report
```

Report delivery depends on browser, version, and endpoint configuration. Test in practice rather than assuming every browser sends the exact same format.

### 9.2. Reports may contain sensitive data

CSP reports can include document URLs, blocked URLs, directives, source files, or location info. Before storing:

- Strip sensitive query strings or fragments from URLs if unneeded.
- Do not record cookies, authorization headers, or tokens.
- Limit request size and validate the receiving report endpoint.
- Protect against spam and rate-limit.
- Restrict access to logs/reports.
- Never treat report data as commands or unescaped HTML.

Report-Only is an observation tool; never treat it as evidence that the policy blocked behavior.

### 9.3. Transitioning from Report-Only to enforcement

1. Collect reports over a period representative of traffic.
2. Group by directive and source file.
3. Determine whether violations stem from legitimate features or unwanted code.
4. Fix dependencies/code to remove eval-like execution.
5. Re-test on production builds.
6. Switch to enforcing CSP.
7. Continue monitoring reports and running regression tests.

Do not add `'unsafe-eval'` to the policy just to make reports vanish. The goal is eliminating the need for dynamic evaluation.

## 10. Multiple CSP policies and effective behavior

A browser can receive multiple CSP policies, such as from the server and a proxy. Enforcing policies apply simultaneously; an additional policy typically **tightens** permissions rather than relaxing an earlier policy.

Example of a response with two headers:

```http
Content-Security-Policy: script-src 'self' 'unsafe-eval'
Content-Security-Policy: script-src 'self'
```

The second policy still blocks eval-like execution. Adding a new header with `unsafe-eval` cannot reopen a permission blocked by another policy.

This matters when debugging: inspect all CSP headers, CDN/reverse-proxy policies, and policies of embedded pages. A meta CSP can add a policy to a document, yet cannot relax a header policy already sent.

### 10.1. Headers and meta elements

Prefer HTTP response headers:

```http
Content-Security-Policy: default-src 'self'; script-src 'self'
```

Meta elements can be useful for demos or static environments:

```html
<meta http-equiv="Content-Security-Policy"
      content="default-src 'self'; script-src 'self'">
```

Meta CSP has limitations: it does not support Report-Only, cannot apply to content already parsed before the meta tag, and does not support certain directives such as `frame-ancestors`. Thus, production should deliver policies via response headers.

## 11. Trusted Types and unsafe-eval

Trusted Types adds data-type controls for certain sinks that could accept untrusted source code or HTML. When supported by the browser, CSP can require trusted types for script sinks:

```http
Content-Security-Policy: require-trusted-types-for 'script'; trusted-types app
```

Trusted Types is not a way to let arbitrary input flow through eval. A `createScript()` policy must perform substantive validation; a passthrough policy that returns input verbatim does not make content safe.

For string timers or dynamic code, the best solution remains removing source strings and passing function callbacks. Trusted Types is only an added control layer for browser-supported sinks; specific enforcement depends on the browser.

Do not confuse `trusted-types` with `'unsafe-eval'`:

- `'unsafe-eval'` grants permission for string-compiling APIs.
- `require-trusted-types-for 'script'` requires trusted types at supported sinks.
- `trusted-types app` restricts which policy names are allowed to be created.
- Neither directive replaces designing data flows that do not turn data into code.

## 12. Hands-on: verifying unsafe-eval locally

This lab uses a local HTML page with two buttons. The first button calls a string timer with a benign payload that simply sets a `data-eval-demo` attribute on body. The second button uses a callback function.

### 12.1. Create the lab file

Create `unsafe-eval-lab.html`:

```html
<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>unsafe-eval lab</title>
  <meta http-equiv="Content-Security-Policy"
        content="default-src 'self'; script-src 'unsafe-inline'">
</head>
<body>
  <h1>CSP unsafe-eval lab</h1>
  <label for="value">Data:</label>
  <input id="value" size="60" value="Hello">
  <button id="string-timer">String timer</button>
  <button id="function-timer">Function callback</button>
  <p id="output"></p>

  <script>
    const input = document.getElementById("value");
    const output = document.getElementById("output");

    function show(value) {
      output.textContent = value;
    }

    document.getElementById("string-timer").addEventListener("click", () => {
      const code = "show('" + input.value + "')";
      setTimeout(code, 0);
    });

    document.getElementById("function-timer").addEventListener("click", () => {
      const value = input.value;
      setTimeout(() => show(value), 0);
    });
  </script>
</body>
</html>
```

Open the file in the browser. The meta policy allows inline scripts so the lab can start, while omitting `'unsafe-eval'`. The Function callback button will work; the String timer button is blocked by CSP in browsers supporting that enforcement.

### 12.2. Testing a benign payload

Enter the following string into the Data field:

```text
'); document.body.dataset.evalDemo='yes'; show('
```

Click **String timer**. Because CSP disallows eval-like execution, the browser must refuse to compile the string. Check Console to see the violation message; the `data-eval-demo` attribute is not created.

Click **Function callback** after reloading the page, using the same string. The content is displayed via `textContent`; no code is created from input.

### 12.3. Enabling unsafe-eval to observe the difference

Only in the local file, change the meta policy to:

```html
<meta http-equiv="Content-Security-Policy"
      content="default-src 'self'; script-src 'unsafe-inline' 'unsafe-eval'">
```

Reload the page and click String timer with the payload above. The browser can compile the string and set `data-eval-demo="yes"`. This proves `'unsafe-eval'` granted permission to the sink; it does not prove that payload is the only exploitation method.

After observing, remove `'unsafe-eval'` and keep the callback function approach. Never deploy this test policy onto a public website.

### 12.4. Extending checks for eval and Function

To test other APIs, add two buttons to the local page and place the calls inside the page's own script:

```html
<button id="test-eval">Test eval</button>
<button id="test-function">Test Function</button>
```

```js
document.getElementById("test-eval").addEventListener("click", () => {
  output.textContent = String(eval("1 + 2"));
});

document.getElementById("test-function").addEventListener("click", () => {
  const calculate = new Function("return 1 + 2");
  output.textContent = String(calculate());
});
```

When the policy lacks `'unsafe-eval'`, CSP-supporting browsers block these string compilation operations. When `'unsafe-eval'` is added, they can run. Test via event handlers inside the page; evaluating expressions directly in DevTools Console can be handled differently and is not a reliable test of the page's policy.

### 12.5. Observing CSP reports

To test Report-Only, change the CSP header on a local server. Report-Only must be delivered via an HTTP response header:

```http
Content-Security-Policy-Report-Only: default-src 'self'; script-src 'self'; report-uri /csp-report
```

Observe Console and the report-receiving endpoint if configured. Do not use a meta element to simulate `Content-Security-Policy-Report-Only`; browsers do not implement Report-Only via meta tags.

## 13. unsafe-eval review checklist

1. **Policy:** Is `'unsafe-eval'` present in `script-src` or inherited via fallback from `default-src`?
2. **APIs:** Does source code use `eval`, `Function`, string timers, or other string-compiling APIs?
3. **Sources:** Do strings come from URLs, forms, messages, storage, server responses, or user configuration?
4. **Dependencies:** Does the caller belong to the app or a third-party library? Does the production build still need eval?
5. **Build:** Can templates/compilers be precompiled at build time?
6. **Data model:** Can expression strings be replaced with JSON, enums, dispatch tables, or a bounded AST interpreter?
7. **Timers:** Do all `setTimeout`/`setInterval` calls accept function callbacks?
8. **CSP:** Can `'unsafe-eval'` be removed without breaking functionality?
9. **WebAssembly:** If only WebAssembly compilation is needed, can the narrower `'wasm-unsafe-eval'` be used?
10. **Trusted Types:** Have sink coverage and policies been tested on target browsers?
11. **Report-Only:** Have violations been observed across representative traffic and root causes classified?
12. **Headers:** Do CDN, reverse proxy, and application server emit consistent CSP headers?
13. **Multiple policies:** Is a second policy tightening or changing the effective outcome?
14. **Regression:** Have tests running under production CSP without `'unsafe-eval'` been added to the pipeline?
15. **Monitoring:** Does the report endpoint have rate limiting, sensitive data filtering, and access control?

## 14. Common misconceptions

| Misconception | Correct understanding |
|---|---|
| "'unsafe-eval' only enables the eval function." | It permits multiple string-compiling APIs, including Function and string timers. |
| "'unsafe-inline' and 'unsafe-eval' are the same." | One directive deals with inline code; the other deals with dynamic compilation. |
| "A nonce for scripts also allows eval." | Nonces authorize specific script elements, not string compilation. |
| "strict-dynamic replaces unsafe-eval." | strict-dynamic governs trust when loading scripts; it does not permit eval. |
| "JSON.parse requires unsafe-eval." | JSON.parse parses JSON, not executing JavaScript source. |
| "Every framework needs unsafe-eval." | Needs depend on dependency, version, build, and configuration. |
| "Report-Only blocks eval." | Report-Only only reports; it does not enforce blocking. |
| "Adding a new CSP header can reopen blocked permissions." | Policies apply simultaneously; extra policies can tighten further. |
| "Trusted Types makes eval safe." | Trusted Types only guards supported sinks and does not replace callbacks/safe data flows. |
| "WebAssembly always needs unsafe-eval." | Browsers supporting `wasm-unsafe-eval` can grant a narrower permission for WebAssembly compilation. |
| "Removing unsafe-eval is just editing a header." | Dependencies or runtimes may break; dynamic evaluation needs must be identified and replaced. |
| "If input is encoded, eval is safe." | Data still becomes code; encoding does not replace avoiding string execution. |

## 15. Review questions

1. Which group of behaviors does `'unsafe-eval'` in `script-src` allow?
2. Why is `setTimeout(string)` considered an eval-like sink?
3. What is the difference between `'unsafe-eval'` and `'unsafe-inline'`?
4. Do nonces and hashes authorize `eval()`?
5. Does `script-src-elem` replace `script-src` for controlling eval?
6. Why is `JSON.parse()` usually the right choice over `eval()` for reading JSON?
7. When can `wasm-unsafe-eval` be used instead of `unsafe-eval`?
8. Why might a development dependency need eval while a production build does not?
9. How does Report-Only assist policy rollout?
10. Why check for multiple CSP headers in a response?
11. Does Trusted Types replace refactoring string timers?
12. If removing `unsafe-eval`, what should be tested before release?

**Guided answers:** (1) eval, Function constructor, string timers, and related string compilation mechanisms. (2) The browser compiles the string into JavaScript source when the timer runs. (3) Inline allows certain inline code; unsafe-eval allows dynamic compilation. (4) No. (5) No; eval-like checks bind to script-src/fallback. (6) JSON.parse reads a data format without executing expressions. (7) When only WebAssembly compilation is required and the browser supports the narrower keyword. (8) Development tools may generate dynamic functions, whereas production bundles can precompile. (9) Collects violations without blocking to find dependencies and fix code. (10) Policies apply simultaneously and can tighten one another. (11) No; passing callback functions remains the root fix. (12) Flows using templates, timers, libraries, WebAssembly, build functionality, and target browsers.

## 16. References

- [W3C — Content Security Policy Level 3](https://www.w3.org/TR/CSP3/): Definition of `script-src`, eval checks, source expressions, and CSP reporting.
- [MDN — CSP: script-src](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Content-Security-Policy/script-src): Script sources, `unsafe-eval`, `wasm-unsafe-eval`, nonces, and hashes.
- [MDN — Content Security Policy](https://developer.mozilla.org/en-US/docs/Web/HTTP/CSP): Deploying CSP via headers, Report-Only, and directives.
- [MDN — eval()](https://developer.mozilla.org/en-US/docs/Web/JavaScript/Reference/Global_Objects/eval): Risks of eval and alternatives.
- [MDN — Function() constructor](https://developer.mozilla.org/en-US/docs/Web/JavaScript/Reference/Global_Objects/Function/Function): Creating functions from source strings and security notes.
- [MDN — setTimeout()](https://developer.mozilla.org/en-US/docs/Web/API/Window/setTimeout): String callbacks and function callbacks.
- [MDN — Trusted Types API](https://developer.mozilla.org/en-US/docs/Web/API/Trusted_Types_API): Trusted types and controlling DOM/script sinks.
- [OWASP — DOM based XSS Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/DOM_based_XSS_Prevention_Cheat_Sheet.html): Keeping data out of code and avoiding execution sinks.
- [OWASP — Content Security Policy Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Content_Security_Policy_Cheat_Sheet.html): Designing, deploying, and monitoring CSP.

**Connection to the web security model:** `'unsafe-eval'` grants permission to turn strings into JavaScript source within a document. If untrusted data reaches an eval-like sink, code can run under the application's origin; SOP, CORS, and HttpOnly cannot fix that data flow. Eliminating dynamic evaluation, using callbacks or structured data, precompiling dependencies, and deploying CSP without `'unsafe-eval'` help narrow the XSS attack surface.
