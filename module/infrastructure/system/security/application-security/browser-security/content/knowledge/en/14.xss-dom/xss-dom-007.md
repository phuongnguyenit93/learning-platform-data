# JavaScript context: handling data safely inside JavaScript code

## 1. What is JavaScript context?

**JavaScript context** is a location where data is inserted and interpreted by the JavaScript parser as part of the code. The same string can be safe when displayed as text yet become executable code or alter program structure when inserted into a JavaScript position.

For example, suppose an application wants to greet a user by a name obtained from a request:

~~~js
const name = "An";
document.querySelector("#welcome").textContent = "Hello, " + name;
~~~

This approach places data into the DOM as text. However, if the server concatenates data directly into generated JavaScript code:

~~~html
<script>
  const name = "USER_INPUT";
  document.querySelector("#welcome").textContent = name;
</script>
~~~

then `USER_INPUT` sits inside a **JavaScript string literal**. If the data contains quotes, backslashes, or sequences that escape the string context, the parser can interpret the remainder as new JavaScript syntax. This is a form of **cross-site scripting (XSS)**.

Protecting the JavaScript context requires knowing exactly where data is being inserted: script body, quoted string, template literal, event handler attribute, URL with an executable scheme, or a DOM sink. **There is no single generic escape function safe for all contexts.**

This lesson belongs to the **XSS and DOM** chapter of module **SECURITY_APPLICATION_SECURITY_BROWSER_SECURITY**. It explains how the HTML parser and JavaScript parser interact, why context-mismatched encoding remains dangerous, how to pass data without generating dynamic code, and the roles and limits of CSP and Trusted Types.

### Learning objectives

After this lesson, learners can:

1. Distinguish HTML text context, HTML attribute context, JavaScript string context, and JavaScript code context.
2. Explain why data placed inside a `SCRIPT` element undergoes both HTML parsing and JavaScript parsing.
3. Identify the risks of inserting data into string literals, template literals, event handlers, and JavaScript URLs.
4. Understand why `JSON.stringify` is useful yet not automatically safe when embedded into an HTML script.
5. Choose safe data-passing options: DOM text APIs, external JavaScript, JSON responses, or properly escaped serialization.
6. Identify dangerous sinks such as `innerHTML`, `eval`, `Function`, `setTimeout(string)`, and `document.write`.
7. Understand how CSP and Trusted Types help mitigate risk and what they do not solve.
8. Verify source-to-sink flows using DevTools with harmless test data.

## 2. One piece of data can pass through multiple parsers

When a server returns HTML containing an inline script, the browser processes the content in multiple layers:

1. The HTTP response is received and decoded.
2. The HTML parser recognizes the `script` tag and script content.
3. The HTML parser has special rules for script content; a closing `</script>` sequence can terminate the `script` element.
4. The script content is parsed and executed by the JavaScript engine.
5. JavaScript may further pass the data into the DOM, URLs, CSS, requests, or another execution API.

~~~mermaid
flowchart TD
    A["Untrusted input"] --> B["Server template / client code"]
    B --> C["HTML parser"]
    C --> D{"Position in document?"}
    D -->| "Text node" | E["HTML text parsing"]
    D -->| "Attribute" | F["HTML attribute parsing"]
    D -->| "Script body" | G["JavaScript parser"]
    G --> H{"JS position"}
    H --> I["String / template literal"]
    H --> J["Code / expression"]
    H --> K["Event handler / JS URL"]
    I --> L["Runtime value"]
    J --> M["Code execution"]
    K --> M
~~~

A value can pass through the **HTML parser first**, and only then reach the JavaScript parser. Consequently, escaping only according to JavaScript rules while forgetting the HTML parser can still lead to XSS.

For example, the `SCRIPT` element is an HTML element. The browser identifies the `script` tag before the JavaScript engine processes the strings inside. A sequence looking like `</script>` can close the `script` element even if the template author assumed it sat safely inside JavaScript quotes.

## 3. Distinguishing output contexts

| Context | Example | Parser/interpretation | Preferred approach |
| --- | --- | --- | --- |
| HTML text | `<p>USER_INPUT</p>` | HTML parser builds text/markup | Template auto-escaping or text API. |
| Standard HTML attribute | `<input value="USER_INPUT">` | HTML attribute parser | Attribute encoding matching quote context; appropriate DOM property/API. |
| JavaScript string in script | `const x = "USER_INPUT";` | HTML script handling then JavaScript parser | Avoid direct insertion; pass safe JSON or fetch data via API. |
| JavaScript template literal | Template source containing dynamic data | JavaScript parser with interpolation | Never insert data directly into source; use runtime variables. |
| JavaScript expression/code | `doSomething(USER_INPUT)` | JavaScript parser treats input as syntax | Never turn input into code; use data structures and allowlists. |
| Event handler attribute | `<button onclick="doThing('USER_INPUT')">` | HTML attribute + JavaScript handler | Avoid inline handlers; use `addEventListener`. |
| JavaScript URL | `href="javascript:USER_INPUT"` | URL scheme and JavaScript execution | Never use; allow only safe URL schemes via allowlist. |
| DOM HTML sink | `element.innerHTML = value` | HTML fragment parser | Use `textContent`; if HTML is mandatory, sanitize. |

Core rule: **encoding must match the final context**. HTML encoding does not replace JavaScript string encoding; JavaScript string encoding does not replace URL validation; URL encoding does not replace HTML attribute encoding.

## 4. JavaScript string context: quotes are not a security boundary

Suppose the server produces:

~~~html
<script>
  const displayName = "An";
</script>
~~~

If a template concatenates strings from input, quotes in the data can break syntax or escape the string. Significant characters to watch for include:

- Single and double quotes.
- Backslashes.
- Newlines and control characters.
- Syntax delimiters, parentheses, and operators.
- Sequences that can make the HTML parser close the `script` tag, such as `</script>`.

Do not write a custom function that only replaces double quotes:

~~~js
function escapeJs(value) {
  return value.replaceAll('"', '\\"');
}
~~~

This function misses many cases and ignores the HTML parser. Escaping double quotes alone is insufficient for all JavaScript contexts.

### 4.1. Flaw example when concatenating data into a string

~~~js
// Server-side template illustrating an anti-pattern:
const html = "<script>const userName = '" + userInput + "';</script>";
~~~

Data can contain quotes, backslashes, newlines, or script-terminating sequences. Depending on the input and how the template serializes it, the generated code can diverge from what was intended.

**Best practice:** never insert untrusted data into JavaScript source. Pass data as data, and let JavaScript read it at runtime.

## 5. Passing data safely instead of generating dynamic JavaScript

### 5.1. Use DOM text APIs when only displaying text

~~~html
<p id="welcome"></p>
<script src="/assets/welcome.js" defer></script>
~~~

External script:

~~~js
const params = new URLSearchParams(location.search);
const name = params.get("name") ?? "";

document.querySelector("#welcome").textContent =
  "Hello, " + name;
~~~

Data from the query is kept as a string and assigned via `textContent`, never parsed as HTML or JavaScript source.

### 5.2. Fetch data from a JSON endpoint

An application can load data via an API:

~~~js
const response = await fetch("/api/profile", {
  credentials: "same-origin",
  headers: { "Accept": "application/json" }
});

if (!response.ok) {
  throw new Error("Could not load profile");
}

const profile = await response.json();
document.querySelector("#welcome").textContent =
  "Hello, " + profile.displayName;
~~~

The JSON response is parsed into a data object. However, JSON data is still not automatically safe for every sink: if `profile.displayName` is later assigned to `innerHTML` or executed as JavaScript code, risk still arises.

### 5.3. Use `data-*` attributes for small, non-sensitive data

~~~html
<div id="app" data-display-name="An"></div>
<script src="/assets/app.js" defer></script>
~~~

External script:

~~~js
const root = document.querySelector("#app");
const displayName = root.dataset.displayName ?? "";

document.querySelector("#welcome").textContent = displayName;
~~~

When the server renders the HTML attribute, the template engine must properly encode the attribute context. `data-*` does not make input safe on its own; it is merely a way to store data in the DOM.

Never place secret tokens or sensitive data in `data` attributes just because they do not appear in the URL.

## 6. Embedding JSON in HTML: safer, but requires proper serialization

A common pattern is embedding JSON data inside a `script` element with a non-executable type:

~~~html
<script id="initial-data" type="application/json">
{"displayName":"An","theme":"dark"}
</script>
~~~

JavaScript reads the content:

~~~js
const node = document.querySelector("#initial-data");
const initialData = JSON.parse(node.textContent);

document.querySelector("#welcome").textContent =
  initialData.displayName;
~~~

`type="application/json"` makes the `script` element a **data block**, not JavaScript executed like an ordinary script. However, the HTML parser still processes the `script` element's content under script-data rules; a `</script>` sequence can still close the element. Therefore, **never simply call `JSON.stringify` and concatenate the result into HTML without handling characters that can close the script**.

### 6.1. `JSON.stringify` is not HTML script escaping

`JSON.stringify` serializes an object into valid JSON. However, if a string inside contains `<`, the output can contain a literal `</script>`. The HTML parser does not know that this closing tag sits inside a JSON string; it can still close the `script` element.

Example data:

~~~js
const data = {
  displayName: "</script><script>console.log('demo')</script>"
};

console.log(JSON.stringify(data));
~~~

If serialized and embedded directly into an HTML script data block, the HTML parser can spot the closing `script` tag before `JSON.parse` is ever called.

### 6.2. If JSON must be embedded, escape characters that can close the script

A common technique is to serialize JSON and then replace `<` with the Unicode escape `\u003c` before placing it into the HTML script context:

~~~js
function serializeJsonForHtmlScript(value) {
  return JSON.stringify(value)
    .replace(/</g, "\\u003c");
}

const json = serializeJsonForHtmlScript({
  displayName: "</script><script>demo()</script>"
});
~~~

When embedding the result into a script data block:

~~~html
<script id="initial-data" type="application/json">
{"displayName":"\u003c/script>\u003cscript>demo()\u003c/script>"}
</script>
~~~

The HTML parser no longer sees `<` starting a `</script>` sequence; when JavaScript calls `JSON.parse`, the Unicode escape is decoded back to the original data character.

In real-world implementations, prefer template framework helpers designed to **safely serialize JSON in an HTML context**. Complete rules also consider other special characters, charsets, CSP, and how the framework produces output. Do not assume a single short string replacement covers every context.

### 6.3. A JSON data block is not a secret area

Content inside `script type="application/json"` still resides in the DOM and can be read by scripts on the same page. Do not embed passwords, session secrets, access tokens, or data the current user is not permitted to view.

## 7. Template literals and interpolation

Template literals use backticks and support interpolation via an expression between `${` and `}`. If data is concatenated into the **source code** of a template literal, backticks or interpolation markers can alter syntactic structure.

Anti-pattern:

~~~js
// Never concatenate input into template literal source:
const source = "const message = " + String.fromCharCode(96) + userInput + String.fromCharCode(96) + ";";
~~~

The right approach is writing the template literal in fixed code and passing data via runtime variables:

~~~js
const userInput = getUntrustedInput();
const message = "Hello, " + userInput;

document.querySelector("#welcome").textContent = message;
~~~

Do not confuse template literal interpolation with server-side template engines. Server-side templates may be processed before JavaScript reaches the browser; you must understand each template layer and its output context.

## 8. JavaScript expression and code contexts

Data placed in an expression position can be treated by the parser as syntax rather than a value.

Flawed design example:

~~~js
// Anti-pattern: input becomes part of a generated expression.
const code = "calculateTotal(" + userInput + ")";
eval(code);
~~~

If `userInput` is a data string the application needs to compute with, parse it to the expected data type and pass it to a fixed function:

~~~js
const amount = Number(userInput);

if (!Number.isFinite(amount) || amount < 0 || amount > 100000) {
  throw new Error("Invalid value");
}

const total = calculateTotal(amount);
~~~

If choosing an action is needed, use an allowlist:

~~~js
const actions = {
  preview: () => showPreview(),
  refresh: () => refreshData()
};

const requestedAction = getUntrustedInput();
const action = actions[requestedAction];

if (action) {
  action();
}
~~~

Never let input define function names, statements, or expressions to be executed by `eval`.

## 9. Event handler attributes: HTML context nested with JavaScript context

Example:

~~~html
<button onclick="showMessage('hello')">Click</button>
~~~

The `onclick` attribute contains JavaScript code. Inserting input into it passes data through at least two layers: HTML attribute parsing and JavaScript event-handler parsing.

Anti-pattern:

~~~html
<button onclick="showMessage('USER_INPUT')">Click</button>
~~~

HTML-encoding alone or JavaScript-escaping alone may fail to handle both layers properly. Quotes, entity decoding, whitespace, and handler rules can allow input to alter syntax.

**Prefer eliminating inline event handlers:**

~~~html
<button id="greet">Greet</button>
~~~

~~~js
const name = getUntrustedInput();

document.querySelector("#greet").addEventListener("click", () => {
  document.querySelector("#welcome").textContent =
    "Hello, " + name;
});
~~~

Handler code resides in a fixed external script; data is used solely as runtime values. This also makes adopting a strict CSP easier because inline event handlers are avoided.

## 10. JavaScript URLs and navigation context

A URL with the `javascript:` scheme can execute JavaScript when used in certain navigation contexts:

~~~html
<a href="javascript:...">Open</a>
~~~

Never use untrusted data to construct JavaScript URLs. Likewise, do not merely check whether a string starts with `http` or use `includes` to determine whether a URL is safe.

When navigation is needed, parse the URL and allowlist scheme/origin:

~~~js
function safeInternalPath(value) {
  const url = new URL(value, location.origin);

  if (url.origin !== location.origin) {
    throw new Error("Only internal navigation is allowed");
  }

  if (url.protocol !== "https:" && url.protocol !== "http:") {
    throw new Error("Scheme not allowed");
  }

  return url.pathname + url.search + url.hash;
}
~~~

The example above illustrates checking same-origin URLs; production applications must decide which schemes are permitted, how to handle userinfo, special paths, subsequent redirects, and HTTP/HTTPS environments. Never use `javascript:` or `data:` as navigation targets from untrusted input.

## 11. JavaScript sinks to identify

A **sink** is an API or location where data is interpreted in a context capable of creating markup, code, or behavior.

| Sink/API | Interpretation | Recommendation |
| --- | --- | --- |
| `textContent` | Text node | Preferred for displaying text. |
| `innerText` | Layout-aware rendered text | Can be used when visual semantics are needed; not an HTML parser. |
| `innerHTML` | Parses HTML fragment | Avoid with untrusted data; if HTML is needed, sanitize. |
| `outerHTML` | Parses and replaces markup | Avoid untrusted input. |
| `insertAdjacentHTML` | Parses HTML fragment | Contextually sanitize or avoid. |
| `document.write` | Writes/parses HTML into document | Avoid in modern apps, especially with input. |
| `eval` | Parses and executes JavaScript source | Never use with input; rarely needed. |
| `Function` | Compiles function from string | Avoid generating code from data. |
| `setTimeout(string)` | Can evaluate string as code | Use a callback function. |
| `setInterval(string)` | Can evaluate string as code | Use a callback function. |
| `setAttribute("onclick", ...)` | Can create event-handler code | Use `addEventListener`. |
| `location = value` | Navigates to URL | Parse and allowlist-validate scheme/origin. |

### 11.1. Use callbacks instead of strings for timers

Do not use:

~~~js
setTimeout("refreshDashboard()", 1000);
~~~

Use:

~~~js
setTimeout(() => refreshDashboard(), 1000);
~~~

A callback is a function already parsed in source code; there is no need to turn a string into JavaScript source at runtime.

### 11.2. `setAttribute` does not make every attribute safe

Assigning:

~~~js
element.setAttribute("title", userInput);
~~~

is different from:

~~~js
element.setAttribute("onclick", userInput);
~~~

The `title` attribute is processed as an attribute value; `onclick` has JavaScript event handler semantics. The attribute name and sink determine the context. Never apply the same rule to every attribute.

## 12. Context-specific encoding: why there is no "escape everything"

| Technique | Used for | Does not solve |
| --- | --- | --- |
| HTML text encoding | Data inside HTML text nodes | JavaScript source, URL schemes, SQL. |
| HTML attribute encoding | Values inside quoted HTML attributes | JavaScript event handlers, unsafe URL targets. |
| JavaScript string serialization/escaping | String values in JS context via appropriate serializer | HTML parser closing script tag, other DOM sinks. |
| URL component encoding | A path/query component | Allowing scheme/origin, XSS in HTML/JS. |
| JSON serialization | Converting objects to JSON data | Automatically safe when embedded into HTML script. |
| HTML sanitizer | Permitting a subset of HTML markup | JavaScript code context, URLs outside allowlist, all DOM sinks. |

Example with the same data string:

~~~text
Alice "Admin" & <Manager>
~~~

- If displayed as HTML text, HTML text encoding or `textContent` is needed.
- If placed into an HTML attribute, attribute encoding and proper quoting are needed.
- If placed into a JavaScript string, an appropriate JavaScript serializer and HTML script parser awareness are needed.
- If used as a URL, scheme/origin/path must be parsed and validated.
- If used as a SQL value, parameters must be bound.

One escape function cannot be applied everywhere.

## 13. CSP: reducing the ability to execute injected code

Content Security Policy (CSP) allows the server to define permitted script sources and certain execution behaviors. An example policy:

~~~http
Content-Security-Policy: default-src 'self'; script-src 'self' 'nonce-RANDOM_PER_RESPONSE'; object-src 'none'; base-uri 'none'
~~~

General meaning:

- `default-src 'self'` sets a default source restriction across multiple resource types.
- `script-src` restricts script sources and inline scripts granted a valid nonce.
- `object-src 'none'` disables object/embed plugins.
- `base-uri 'none'` prevents altering the base URL via a `base` tag.

The nonce must be random, unpredictable, and fresh per HTML response; attach it only to scripts created by the trusted application. Never use a static nonce or place a nonce inside untrusted data.

### 13.1. CSP does not replace context-safe output

CSP can block certain ways of executing scripts, but it does not turn inserting input into JavaScript source into a safe design. Alternative execution paths may exist, policies can be misconfigured, or browser support can vary. You must fix source-to-sink flows and avoid generating code from input.

### 13.2. Avoid relying on `unsafe-inline` and `unsafe-eval`

The `unsafe-inline` directive relaxes control over inline scripts/handlers; `unsafe-eval` permits APIs that evaluate strings into code under corresponding CSP conditions.

Do not add them just to "fix CSP errors" when the application can migrate to external scripts, nonces/hashes, and callback functions.

## 14. Trusted Types: governing certain DOM injection sinks

Trusted Types is a mechanism that helps control passing strings into certain DOM XSS sinks in supporting browsers. When enforcement is enabled, the application can require data entering sinks like `innerHTML` to be created via an authorized Trusted Types policy.

Illustrative header:

~~~http
Content-Security-Policy: require-trusted-types-for 'script'; trusted-types appHtml
~~~

The application must define a policy that genuinely sanitizes:

~~~js
const policy = trustedTypes.createPolicy("appHtml", {
  createHTML(input) {
    return DOMPurify.sanitize(input);
  }
});
~~~

Then:

~~~js
target.innerHTML = policy.createHTML(untrustedHtml);
~~~

This is a conceptual example; the sanitizer must be configured for product requirements and kept on a maintained version. Never create a policy that returns raw input unchanged, such as:

~~~js
// Unsafe: policy merely stamps the string without sanitizing.
createHTML(input) {
  return input;
}
~~~

Trusted Types does **not**:

- Automatically sanitize all HTML.
- Protect every JavaScript source context or URL scheme.
- Replace CSP, output encoding, or redirect validation.
- Prevent XSS in browsers that do not support enforcement.
- Prove an HTML value is safe if the application's policy is written poorly.

## 15. JSON and JavaScript contexts in server templates

When a server renders data into HTML, prefer a template engine with accurate auto-escaping and dedicated helpers for JavaScript/JSON contexts. Never use an HTML escape helper and place the output inside a script.

### 15.1. Distinguishing a JSON response from JSON embedded in HTML

JSON response:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
X-Content-Type-Options: nosniff

{"displayName":"An"}
~~~

The browser/client reads the response and parses JSON via API:

~~~js
const data = await response.json();
~~~

This is generally a clean separation of data and code.

Conversely, JSON embedded in HTML:

~~~html
<script type="application/json" id="data">...</script>
~~~

still goes through the HTML parser. A serializer built for the HTML script context is needed, not `JSON.stringify` alone.

### 15.2. Do not confuse `application/json` with executable scripts

`script type="application/json"` is not executed as normal JavaScript. However, it remains a `script` element in the HTML parsing model, so script closing tags must be handled properly. If data can contain `</script>`, failing to escape appropriately can alter the DOM and inject additional markup.

## 16. DOM-based XSS: source, transformation, and sink

DOM XSS is typically analyzed across three components:

- **Source:** data controllable by a user or external party.
- **Transformation:** decoding, concatenation, normalization, or type conversion operations.
- **Sink:** an API/property interpreting data as HTML, JavaScript, URL, or behavior.

Common sources:

- `location.search`, `location.hash`, `location.href`.
- `document.referrer`.
- `postMessage` event data.
- Data from APIs, `localStorage`, `sessionStorage`, or `IndexedDB`.
- Data from the DOM or stored user content.

A dangerous flow:

~~~js
const message = new URLSearchParams(location.search).get("message") ?? "";
target.innerHTML = message;
~~~

A text-first flow:

~~~js
const message = new URLSearchParams(location.search).get("message") ?? "";
target.textContent = message;
~~~

Not every source is always malicious; what matters is whether **input can be controlled** and how the sink interprets it. Data from internal APIs must also be reviewed if it can contain user content.

## 17. Lab A — Observing JavaScript context in script data

Perform on a local file or staging environment you control. Create a test page with fixed JSON data, without running an executable payload:

~~~html
<script type="application/json" id="test-data">
{"message":"hello"}
</script>
<pre id="output"></pre>
<script>
  const data = JSON.parse(
    document.querySelector("#test-data").textContent
  );
  document.querySelector("#output").textContent = data.message;
</script>
~~~

Try replacing `message` with a display data string containing quotes, backslashes, Unicode, and `<`, `>` characters. Observe the DOM and the JSON parse output.

**Goal:** observe that a JSON data block holds parsed data, yet still sits inside the HTML document; never embed secrets or unsafely serialized data.

## 18. Lab B — Comparing `textContent` and `innerHTML` with harmless markup

Create a test page containing:

~~~html
<div id="text-output"></div>
<div id="html-output"></div>
~~~

In Console:

~~~js
const harmless = "<strong>Demo text</strong>";

document.querySelector("#text-output").textContent = harmless;
document.querySelector("#html-output").innerHTML = harmless;
~~~

Inspect the Elements tab:

- The `text-output` region contains a character string.
- The `html-output` region contains a real `strong` element.

No script payload is needed. This test demonstrates that the two sinks have different semantics; user data should enter an HTML parser only when the application genuinely requires markup and applies a proper sanitizer.

## 19. Lab C — Testing inline handlers vs. external handlers

Create two buttons:

~~~html
<button onclick="showDemo()">Inline handler</button>
<button id="external">External handler</button>
~~~

Then move the logic to an external script:

~~~js
function showDemo() {
  document.querySelector("#output").textContent = "Button clicked";
}

document.querySelector("#external").addEventListener("click", showDemo);
~~~

Test a CSP allowing only trusted script sources and valid nonces. Observe the inline handler being blocked per policy while the legitimate external handler continues running.

**Goal:** understand how separating behavior from HTML reduces nested contexts and supports stricter CSPs.

## 20. Lab D — Identifying source-to-sink in DevTools

On the test page, use a query string containing only text:

~~~text
/demo?message=hello%20browser
~~~

Set breakpoints where `location.search` is read and where data is assigned to the DOM. In DevTools:

1. Identify the source.
2. Track the value after parsing/decoding.
3. Identify the sink.
4. Try changing the sink from `innerHTML` to `textContent`.
5. Verify the data renders as text without creating HTML nodes.
6. Check the CSP Console to see which scripts the policy allows or blocks.

Do not run destructive payloads or test on unauthorized systems.

## 21. JavaScript context review checklist

- [ ] Identify the final parser and context for all untrusted data.
- [ ] Avoid concatenating data directly into JavaScript source or inline scripts.
- [ ] Prefer external scripts and pass data via API/JSON or DOM data.
- [ ] If embedding JSON in an HTML script data block, use a serializer safe for the HTML script context; never `JSON.stringify` alone.
- [ ] Remember the HTML parser can close the `script` element upon encountering `</script>` in the content.
- [ ] Never insert input into template literal source; use runtime variables.
- [ ] Avoid inline event handlers; use `addEventListener`.
- [ ] Never use `javascript:` URLs or arbitrary redirect targets.
- [ ] Use `textContent` for text; sanitize when rendering HTML is mandatory.
- [ ] Avoid `eval`, `Function`, and string-based timers.
- [ ] Do not treat `encodeURIComponent`, HTML escaping, or `JSON.stringify` as universal defenses.
- [ ] Apply CSP nonces/hashes and avoid `unsafe-inline`/`unsafe-eval` wherever possible.
- [ ] Enable Trusted Types enforcement along a rollout plan if target browsers support it; policies must genuinely sanitize.
- [ ] Audit sources from query, hash, referrer, `postMessage`, storage, and APIs.
- [ ] Trace data across multiple template/parser layers, not just one escape layer.
- [ ] Never embed secrets or out-of-scope data in HTML/JSON data blocks.
- [ ] Test on target browsers with DevTools, CSP reports, and source-to-sink tests.

## 22. Common misconceptions

| Claim | Assessment | Explanation |
| --- | --- | --- |
| "Putting input inside JavaScript quotes makes it safe." | **False** | Input can break out of the string or alter syntax; an outer HTML parser also exists. |
| "HTML escaping works inside JavaScript strings." | **False** | Each context has its own encoding rules. |
| "`JSON.stringify` is always safe when embedded in a script." | **False** | The `</script>` sequence can terminate the `script` element in the HTML parser. |
| "`script type="application/json"` skips the HTML parser." | **False** | It is a data block, yet still sits within the `script` element parsing model. |
| "Template literals cannot suffer injection." | **False** | Inserting input into template source can break backticks or interpolation. |
| "Inline `onclick` is just an HTML attribute." | **False** | Its value is interpreted as JavaScript event-handler code. |
| "URL encoding is enough to block `javascript:` URLs." | **False** | Scheme and origin must be parsed and allowlisted. |
| "`textContent` and `innerHTML` are equivalent." | **False** | One creates text; the other parses HTML. |
| "CSP makes output encoding unnecessary." | **False** | CSP is an impact-reduction layer, not a replacement for fixing source-to-sink. |
| "Trusted Types sanitizes HTML automatically." | **False** | Application policies must construct safe `TrustedHTML`. |
| "`HttpOnly` stops XSS." | **False** | XSS can still act within the origin and call APIs. |
| "Input from internal APIs is always trustworthy." | **False** | APIs can carry user data or altered data. |

## 23. Summary

JavaScript context is one of the most sensitive positions in web data handling because input can be interpreted by parsers as syntax and executed. A single page can combine an HTML parser, JavaScript parser, URL parser, and DOM APIs; escaping for only one layer does not guarantee data remains safe in the next layer.

Three principles to remember:

1. **Do not turn data into code:** avoid concatenating input into script source, template literal source, event handlers, or `eval`; use runtime variables and safe DOM APIs.
2. **Right context, right serializer:** HTML text, attributes, JavaScript strings, JSON inside scripts, and URLs each have different rules. `JSON.stringify` does not handle HTML script termination automatically.
3. **Defense in depth:** use CSP nonces/hashes, Trusted Types, external scripts, appropriate sanitizers, and backend checks; these layers complement rather than replace proper source-to-sink handling.

When reviewing a template or JavaScript snippet, ask: **where does the input come from, what does the HTML parser see, what does the JavaScript parser see, how does the sink interpret the data, and can data be passed via APIs instead of generating code?** Answering those questions prevents DOM/reflected XSS while keeping data flows clear.
