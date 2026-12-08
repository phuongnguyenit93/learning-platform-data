# setTimeout string: Dynamic Code Execution Risks in Timers

## 1. What Is setTimeout string?

In browser JavaScript, `setTimeout()` is used to schedule a callback to run after at least a specified duration. The callback is normally a function:

```js
setTimeout(() => {
  console.log("Timeout elapsed");
}, 1000);
```

The legacy API also allows passing a **string of JavaScript code** instead of a function:

```js
setTimeout("console.log('Timeout elapsed')", 1000);
```

When given a string, the browser parses and executes that string as JavaScript code when the timer fires. This behaves like a form of indirect `eval()`: data is processed as **source code** rather than ordinary data.

If the string is constructed from query parameters, form data, messages, storage, or external data, an attacker can alter the syntax of the executed code. This flaw is commonly called **string timer injection** and can lead to DOM-based XSS or code injection within the page.

**Safety rule:** pass a function callback to `setTimeout()` or `setInterval()`. Never pass a JavaScript code string and never construct source code from user data.

This article belongs to the **DOM security** chapter of the **SECURITY_APPLICATION_SECURITY_BROWSER_SECURITY** module. The topic connects DOM execution sinks with XSS, output encoding, CSP, Trusted Types, cookies, and sessions. Defense requires keeping data as data, using safe DOM APIs, and restricting dynamic code compilation mechanisms.

After this lesson, you can:

- Distinguish `setTimeout(function, delay)` from `setTimeout(string, delay)`.
- Explain why a string timer is an execution sink similar to `eval()` and `Function()`.
- Identify the source → string construction → timer sink flow.
- Refactor string timers into callbacks, closures, or callback arguments.
- Understand that `setInterval()` carries the same risk when passed a string.
- Explain how CSP `unsafe-eval` affects string timers.
- Understand the role and limitations of Trusted Types.
- Verify the behavior in a local lab and build a DOM sink review checklist.

## 2. Two Callback Forms of setTimeout

### 2.1. Function Callback — The Preferred Form

`setTimeout()` accepts a callable function and a delay in milliseconds:

```js
function showMessage(message) {
  document.querySelector("#output").textContent = message;
}

const message = "Done";
setTimeout(() => showMessage(message), 500);
```

The browser holds a reference to the function. When the timer fires, the function is invoked. The `message` data remains a data value passed into the function, not parsed as JavaScript code.

Arguments can be passed directly after the delay:

```js
function showMessage(message) {
  document.querySelector("#output").textContent = message;
}

setTimeout(showMessage, 500, "Done");
```

This is useful when the callback does not need a closure. With a closure, the callback can access variables in its lexical scope:

```js
const currentUser = { displayName: "An" };

setTimeout(() => {
  renderUser(currentUser);
}, 500);
```

### 2.2. String Callback — Avoid Using

Example:

```js
setTimeout("showMessage('Done')", 500);
```

The string must be compiled as code. It runs in the global execution context associated with the timer environment, not the closure of the call site. Therefore, local variables in lexical scope are not naturally available:

```js
function schedule() {
  const secretLabel = "private";

  // A string does not close over schedule()'s lexical scope.
  setTimeout("console.log(secretLabel)", 0);
}
```

A function callback can access local variables:

```js
function schedule() {
  const label = "public";

  setTimeout(() => {
    console.log(label);
  }, 0);
}
```

Do not rely on this scope difference as a security control. The key point is that a string callback turns a string into code, whereas a function callback preserves the boundary between code written in the application and runtime data.

### 2.3. setInterval Also Has a String Form

`setInterval()` has the same callback options:

```js
// Unsafe: string is executed as code.
setInterval("refreshDashboard()", 5000);

// Safer: pass a function.
setInterval(refreshDashboard, 5000);
```

If data needs to be passed:

```js
setInterval(() => {
  refreshDashboard(currentAccountId);
}, 5000);
```

Other timer APIs in web or runtime environments can behave similarly. During review, look for any place passing a string into a callback-accepting API, not only `setTimeout`.

## 3. Why Do String Timers Create Vulnerabilities?

### 3.1. Data Strings Are Turned into Source Code

Suppose an application reads a message from the URL and wants to display it after a delay. An incorrect implementation might be:

```js
const message = new URLSearchParams(location.search).get("message") ?? "";

setTimeout("showMessage('" + message + "')", 100);
```

The application is interpolating data into the middle of a JavaScript code string. If the input contains quotes or JavaScript syntax, an attacker can terminate the string, add new expressions or statements, and alter the source code executed by the timer.

The problem is not waiting 100 milliseconds. The problem is **placing data in a source code position**.

### 3.2. Conceptual Exploitation Chain

```mermaid
flowchart TD
    A["Untrusted source<br/>query / form / message / storage"] --> B["Application concatenates JavaScript string"]
    B --> C["setTimeout(string)"]
    C --> D["Browser compiles string as code"]
    D --> E["Code runs in the page"]
    E --> F["DOM XSS / actions under current origin"]
```

When the script executes, it holds the privileges of the running page environment. If this is `https://app.example.com`, the code executes in that origin and can access DOM/APIs that same-origin scripts are permitted to use.

### 3.3. Source and Sink

| Component | Example | Role |
|---|---|---|
| Source | `location.search`, `location.hash`, `postMessage`, form input | Data an attacker can control |
| Data flow | String concatenation, encode/decode, variable storage, template string | Transforms or transfers data |
| Sink | `setTimeout(string)`, `setInterval(string)` | Compiles and executes string as code |
| Impact | Modify DOM, call APIs, read same-origin data | Acts with the page's privileges |

Not every string timer is a vulnerability. If the string is a fixed literal controlled by the application and contains no untrusted data, direct injection risk is lower. Still, a string timer remains a dynamic code execution sink that increases attack surface, complicates CSP deployment, and makes reviews harder.

## 4. Vulnerable Examples and Fixes

### 4.1. Unsafe Example

```js
const name = new URLSearchParams(location.search).get("name") ?? "";

// Unsafe: data is concatenated into JavaScript source.
setTimeout("renderGreeting('" + name + "')", 250);
```

If `name` is ordinary data, the application appears to work. However, input can contain syntax that closes the string literal constructed by the application. When the timer fires, the browser parses the entire string as JavaScript.

### 4.2. Fixing with a Closure

```js
const name = new URLSearchParams(location.search).get("name") ?? "";

// Safer: pass a function; data remains an argument.
setTimeout(() => {
  renderGreeting(name);
}, 250);
```

No JavaScript source is built from `name`. Even if `name` contains quotes, semicolons, or code-like strings, it is still passed as a value.

### 4.3. Fixing with Callback Arguments

```js
const name = new URLSearchParams(location.search).get("name") ?? "";

setTimeout(renderGreeting, 250, name);
```

The timer API supports forwarding additional arguments to the callback. This is clean when the callback already exists and no closure is needed.

### 4.4. Fixing with Safe DOM APIs

`renderGreeting()` itself must also handle data properly:

```js
function renderGreeting(name) {
  const output = document.querySelector("#greeting");
  output.textContent = "Hello, " + name;
}

const name = new URLSearchParams(location.search).get("name") ?? "";
setTimeout(renderGreeting, 250, name);
```

`textContent` inserts data into the DOM as text. If `renderGreeting()` goes on to concatenate `name` into `innerHTML`, `eval()`, or another sink, the vulnerability can still exist at that sink. Fixing the string timer does not replace reviewing the entire data flow.

### 4.5. If Dynamic Action Selection Is Needed

Do not construct function names or source code from input. Use an allowlist mapping external values to predefined callbacks:

```js
const actions = {
  refresh: () => refreshDashboard(),
  help: () => openHelpPanel(),
  close: () => closeDialog(),
};

function scheduleAction(actionName) {
  const action = actions[actionName];

  if (typeof action !== "function") {
    throw new TypeError("Unsupported action");
  }

  setTimeout(action, 100);
}
```

Input only selects an action from the predefined set. It cannot generate arbitrary JavaScript statements.

## 5. String Timers and Dynamic Code Execution APIs

`setTimeout(string)` is not the only API capable of turning data into code.

| API / Pattern | Risk | Preferred Approach |
|---|---|---|
| `setTimeout(string, delay)` | String is compiled and executed | Function callback |
| `setInterval(string, delay)` | Repeatedly compiles/executes string | Function callback |
| `eval(string)` | Executes dynamic source code | Avoid; handle structured data |
| `new Function(string)` | Creates function from source string | Predefined functions or allowlist |
| `setTimeout("...")` via wrapper | Sink can be hidden behind abstraction | Pass function through wrapper |
| `setTimeout(() => eval(input), delay)` | Type-safe callback yet still calls eval | Remove eval and handle input as data |

Safe wrapper example:

```js
function schedule(callback, delay, ...args) {
  if (typeof callback !== "function") {
    throw new TypeError("Callback must be a function");
  }

  return setTimeout(callback, delay, ...args);
}
```

A wrapper can enforce conventions in an application, but it cannot rescue cases where the caller already constructs source code via `eval()` before passing a callback.

### 5.1. setTimeout Can Receive a Function That Is Still Dangerous

This example no longer uses a string timer, yet is still vulnerable:

```js
setTimeout(() => {
  eval(userInput);
}, 100);
```

Switching from a string callback to a function callback does not automatically make everything inside the callback safe. You must eliminate dynamic code execution sinks inside the callback and treat input as data.

### 5.2. Do Not Use JSON or Encoding to Build Code

Common broken fixes involve `JSON.stringify(input)`, URL-encoding, or escaping quotes and then continuing to concatenate into `setTimeout`. This preserves the dangerous architecture: data is still being embedded into source code.

Pass values as function arguments or keep them in closures. JSON is a data format; it is no reason to turn data into JavaScript source code.

## 6. CSP and String Timers

**Content Security Policy (CSP)** can block dynamic code compilation mechanisms. The `script-src` directive (or appropriate fallback) controls whether eval-like APIs are permitted.

Example policy disallowing eval-like execution:

```http
Content-Security-Policy: default-src 'self'; script-src 'self'
```

With this policy, modern browsers block dynamic code execution forms such as `eval()`, `Function()`, and string timers. Regular function callbacks continue working if the script containing the callback is loaded from an allowed source.

### 6.1. unsafe-eval Weakens CSP

If `'unsafe-eval'` is added:

```http
Content-Security-Policy: default-src 'self'; script-src 'self' 'unsafe-eval'
```

the browser allows string-compiling APIs such as `eval()`, `Function()`, and string timers. This removes an important protective layer against injection.

Never add `'unsafe-eval'` just to keep a legacy library or string timer running. Find ways to replace the library, upgrade versions, or refactor code so string compilation is unnecessary.

### 6.2. unsafe-inline and unsafe-eval Differ

| CSP Source Expression | General Meaning |
|---|---|
| `'unsafe-inline'` | Permits certain inline scripts/event handlers or inline styles depending on directive |
| `'unsafe-eval'` | Permits certain APIs that compile strings into code, including eval-like APIs and string timers |

Allowing inline scripts does not automatically mean allowing string timers. Conversely, adding `'unsafe-eval'` is not a valid fix for a blocked inline script. Identify the exact violation type in the Console.

### 6.3. CSP Does Not Replace Refactoring

CSP is defense in depth. If the application uses `setTimeout(string)`, a policy might block that behavior, yet the code remains an execution sink and can resume operating if the policy is relaxed or another environment lacks an equivalent policy.

Fix the root cause using function callbacks; then maintain a CSP without `'unsafe-eval'` to reduce risk if a similar sink is missed.

## 7. Trusted Types and Script Sinks

**Trusted Types** helps enforce data type rules on certain sinks that can accept executable content. In browsers integrating enforcement for timer strings, a `require-trusted-types-for 'script'` policy can require strings passed to sinks to carry a trusted type such as `TrustedScript`.

Example header:

```http
Content-Security-Policy: require-trusted-types-for 'script'; trusted-types app
```

Sink coverage and support levels depend on browser and version. Test on target browsers, check Trusted Types documentation, and confirm whether `setTimeout`/`setInterval` strings are enforced in that environment.

### 7.1. Do Not Create Passthrough Policies

A policy that simply returns the input verbatim:

```js
const policy = trustedTypes.createPolicy("app", {
  createScript(input) {
    return input;
  },
});
```

does not validate or secure the content. If such a policy is used to keep executing string timers, the application bypasses the protection goal.

For timers, the simple and durable solution remains not creating `TrustedScript` from input. Pass a function callback and keep data as arguments.

### 7.2. Trusted Types Is Not a Substitute for Callbacks

Trusted Types is helpful when a large application needs centralized control over remaining script sinks. However, it does not make dynamic code good design, nor does it replace output encoding, safe DOM APIs, or authorization checks.

If you can eliminate string timers, there is no need to create a policy to permit them.

## 8. Impact on Origin, Cookies, and Sessions

When string timer injection succeeds in a page, code runs with the privileges of that page's environment.

### 8.1. SOP Does Not Stop Code Running in the Same Origin

Same-Origin Policy restricts cross-origin scripts from accessing DOM and data. Yet with string timer injection, the attacker caused the application itself to compile an attacker-influenced string into code inside the page. That code runs in the application's origin, so SOP does not treat it as a script from another website.

CORS also does not protect against same-origin scripts. Same-origin scripts can call APIs without needing CORS permission to read same-origin responses.

### 8.2. HttpOnly Reduces Cookie Reading, Not Actions

Session cookies should have appropriate attributes:

```http
Set-Cookie: __Host-session=OPAQUE_ID; Path=/; Secure; HttpOnly; SameSite=Lax
```

`HttpOnly` prevents JavaScript from directly reading cookie values via `document.cookie`. However, the browser still attaches cookies automatically on matching requests. Scripts running in the page can call APIs under the user's session and manipulate data within current permissions.

Therefore, string timer injection can have severe consequences even when the session cookie is HttpOnly. Prevent XSS at the root, enforce server-side authorization limits, and add extra confirmation for sensitive actions.

### 8.3. Protect State-Changing Requests Too

If an injected script issues state-changing requests, the server still needs to verify CSRF tokens, Origin/Fetch Metadata per the appropriate model, and per-action authorization. However, CSRF protection is not a defense against same-origin XSS: a script already running in the origin can read tokens provided to the page by the application and send valid requests.

The primary defense remains preventing untrusted data from becoming JavaScript source.

## 9. Practice: Reproducing String Timer Injection Locally

This lab uses a local HTML file. The first button intentionally concatenates input into a `setTimeout` string; the second button passes a function callback. The payload only modifies `data-injected` on the local page for observation.

### 9.1. Create the Lab File

Create `settimeout-string-lab.html`:

```html
<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>String timer lab</title>
</head>
<body>
  <h1>setTimeout string lab</h1>

  <label for="message">Message:</label>
  <input id="message" size="70" value="Hello">
  <button id="unsafe">Run string timer</button>
  <button id="safe">Run function callback</button>

  <p id="output" aria-live="polite"></p>
  <p id="status" aria-live="polite"></p>

  <script>
    const input = document.getElementById("message");
    const output = document.getElementById("output");
    const status = document.getElementById("status");

    function showMessage(message) {
      output.textContent = message;
    }

    document.getElementById("unsafe").addEventListener("click", () => {
      // VULNERABLE DEMO: input is concatenated into JavaScript source.
      const code = "showMessage('" + input.value + "')";
      setTimeout(code, 0);
      status.textContent = "Scheduled string timer.";
    });

    document.getElementById("safe").addEventListener("click", () => {
      const message = input.value;
      setTimeout(() => showMessage(message), 0);
      status.textContent = "Scheduled function callback.";
    });
  </script>
</body>
</html>
```

Open the file in a browser. With normal input, both buttons display the content. The first button builds source code from input; the second passes input as data.

### 9.2. Harmless Verification Payload

Enter the exact string below into the Message field and click **Run string timer**:

```text
'); document.body.dataset.injected='yes'; showMessage('
```

The generated source code looks like:

```js
showMessage(''); document.body.dataset.injected='yes'; showMessage('')
```

Open DevTools Console and inspect:

```js
document.body.dataset.injected
```

The result on the vulnerable demo path is `"yes"`. To test the safe approach, reload the page first, enter the same payload, and click **Run function callback**. The string is displayed as plain text; the `data-injected` attribute is not created.

Run this experiment only on a local page. Never send payloads to websites, accounts, or systems without testing authorization.

### 9.3. Observing the Call Stack and DOM

In DevTools:

1. Open the **Elements** tab and watch the `data-injected` attribute on `<body>`.
2. Open **Console** to check query results.
3. Set breakpoints inside the event listeners of the string timer button and function callback button.
4. Compare the `code` variable with the `message` variable.
5. Observe that the string timer callback is compiled as source, whereas the function callback is a function already existing in the application.
6. Try inputs with quotes, semicolons, and JavaScript-like strings; in the safe approach, they remain plain text.

## 10. Verifying CSP with String Timers

You can test CSP by adding a meta element at the top of `<head>` in the lab file:

```html
<meta http-equiv="Content-Security-Policy"
      content="default-src 'self'; script-src 'unsafe-inline'">
```

This policy lets the lab's inline script run so you can click the buttons, yet disallows string compilation. When clicking **Run string timer**, the browser displays a CSP error regarding eval-like execution; the function callback button continues to work.

To observe the difference, solely in the local environment, change the policy to:

```html
<meta http-equiv="Content-Security-Policy"
      content="default-src 'self'; script-src 'unsafe-inline' 'unsafe-eval'">
```

Now the string timer can run because the policy enabled `'unsafe-eval'`. After the experiment, remove `'unsafe-eval'` and keep the code using function callbacks.

Note: in production, deliver CSP via HTTP response headers, avoid `'unsafe-inline'`, use nonces/hashes for legitimate scripts, and do not enable `'unsafe-eval'`. Meta CSP has limitations compared to response headers and does not support every directive; for instance, meta cannot be used to deploy `frame-ancestors` or full CSP reporting as header configuration does.

## 11. Checklist for Reviewing setTimeout and setInterval

When reviewing JavaScript, check for:

1. Does `setTimeout(` or `setInterval(` take a string or string-producing expression as its first argument?
2. Does the string concatenate `location`, query parameters, hash, form input, messages, or storage?
3. Are template literals used to build source code?
4. Do any wrappers accept callbacks yet internally call `eval()` or `Function()`?
5. Is an actual callback function passed, rather than the result of an immediate function invocation?
6. Can data be passed through a closure or additional timer arguments?
7. Does the callback pass data into `innerHTML`, `document.write`, `eval`, or another sink?
8. Is displayed data handled with `textContent` or appropriate DOM APIs?
9. Does CSP avoid `'unsafe-eval'`?
10. If the application uses Trusted Types, do policies validate data and has sink coverage been tested?
11. Are inputs with quotes, parentheses, semicolons, and Unicode characters tested?
12. Do any logs or telemetry inadvertently record sensitive content from queries/messages?

Searching strings in source code helps locate candidates, yet reviews must follow data flow. A sink can be hidden behind helpers or abstractions, and a `setTimeout` call receiving a function can still invoke eval internally.

## 12. Common Misconceptions

| Incorrect Belief | Accurate Understanding |
|---|---|
| "setTimeout only accepts functions." | Browsers also support string callbacks, though this form should be avoided. |
| "The string only runs after a delay so it isn't XSS." | When the timer fires, the string is compiled and executed as JavaScript. |
| "URL-encoding input is enough." | Data may be decoded before being concatenated into source code. |
| "Escaping quotes makes string timers safe." | It remains an architecture turning data into source; error-prone as syntax changes. |
| "Function callbacks are always safe." | A callback can call eval or feed input into another dangerous DOM sink. |
| "setInterval differs from setTimeout in security." | Both can accept strings and create similar risks. |
| "'unsafe-inline' enables string timers." | String compilation needs eval-like permission such as `'unsafe-eval'`; the two directives differ. |
| "If CSP blocks the sink, code fixes aren't needed." | Policies may be relaxed or absent in other environments; refactoring remains necessary. |
| "Trusted Types automatically fixes string timers." | Trusted Types only enforces browser-integrated sinks; it does not replace using callbacks. |
| "HttpOnly stops all XSS impact." | Scripts can still call APIs with cookies automatically sent by the browser. |
| "SOP blocks scripts created from input." | The script runs in the vulnerable page, under the application's origin. |
| "JSON.stringify then concatenating into a timer is safe." | The string is still turned into source code; pass data via function arguments. |

## 13. Review Questions

1. What is the fundamental difference between `setTimeout(function, delay)` and `setTimeout(string, delay)`?
2. Why is a string timer considered an eval-like execution sink?
3. How can data from `location.search` create a vulnerability when concatenated into a string timer?
4. Why can a function callback access local variables in a closure while a string callback cannot?
5. What risk does `setInterval(string, delay)` carry?
6. Why are quote-escaping or URL-encoding not root fixes?
7. How do you pass data to a callback without constructing source code?
8. Why can a function callback still contain XSS if it calls `eval(input)`?
9. How does CSP `'unsafe-eval'` affect string timers?
10. How do `'unsafe-inline'` and `'unsafe-eval'` differ?
11. What role does Trusted Types play, and why must sink coverage be tested?
12. Do HttpOnly and SOP prevent script injection within the same origin?

**Guided answers:** (1) Function callbacks invoke a predefined function; string callbacks are compiled into code by the browser. (2) Because the string becomes JavaScript source. (3) An attacker can break out of the string literal and add statements. (4) Closures capture the lexical environment; strings execute in the timer's global context. (5) The same risk, repeated periodically. (6) Because data is still embedded in source and encoding does not match all syntax rules. (7) Closures or additional arguments after delay. (8) Because eval still compiles input into code. (9) Permits string-compiling APIs such as eval, Function, and string timers. (10) One relates to inline code, the other to dynamic compilation. (11) Can require TrustedScript on supported sinks in supporting browsers; verify specific implementations. (12) No; scripts run same-origin, and HttpOnly only blocks direct cookie reading.

## 14. References

- [MDN — setTimeout()](https://developer.mozilla.org/en-US/docs/Web/API/Window/setTimeout): Timer syntax, function callbacks, string callbacks, and notes.
- [MDN — setInterval()](https://developer.mozilla.org/en-US/docs/Web/API/Window/setInterval): Repeating timers and callbacks.
- [WHATWG HTML — Timers](https://html.spec.whatwg.org/multipage/timers-and-user-prompts.html#timers): Web platform timer model.
- [MDN — eval()](https://developer.mozilla.org/en-US/docs/Web/JavaScript/Reference/Global_Objects/eval): Risks and alternatives to dynamic code execution.
- [MDN — Content Security Policy](https://developer.mozilla.org/en-US/docs/Web/HTTP/CSP): CSP and controlling eval-like execution.
- [MDN — CSP script-src](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Content-Security-Policy/script-src): `'unsafe-eval'`, inline scripts, and script sources.
- [MDN — Trusted Types API](https://developer.mozilla.org/en-US/docs/Web/API/Trusted_Types_API): Trusted data types for supported DOM/script injection sinks.
- [OWASP — DOM based XSS Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/DOM_based_XSS_Prevention_Cheat_Sheet.html): Sources, sinks, and keeping data out of code.
- [OWASP — Cross Site Scripting Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Cross_Site_Scripting_Prevention_Cheat_Sheet.html): Preventing XSS with output encoding and safe APIs.

**Connection to the web security model:** `setTimeout(string)` and `setInterval(string)` turn string data into JavaScript source. When request or message data enters these sinks, scripts can run under the application's origin; SOP, CORS, and HttpOnly do not fix the root flaw. Passing function callbacks, keeping input as arguments, using safe DOM APIs, and maintaining a CSP without `'unsafe-eval'` are the core controls.
