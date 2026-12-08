# DOM-based XSS — when JavaScript turns untrusted data into executable code

> **Chapter:** XSS and DOM  
> **Goal:** Identify data flows from untrusted sources to dangerous interpretation points (sinks), understand how DOM APIs can create DOM-based Cross-Site Scripting (DOM XSS), choose safe APIs, validate URLs and cross-origin messages, apply sanitizers/Trusted Types/CSP, and verify in DevTools.

## 1. What is DOM-based XSS?

**DOM-based XSS** occurs when client-side JavaScript reads data controllable by a user or external party and passes that data into an API that causes the browser to interpret it as HTML, JavaScript, or executable content. The resulting malicious code runs in the application's origin, holding the privileges of scripts in that origin.

For example, a page displays a greeting based on a URL parameter:

```js
const params = new URLSearchParams(location.search);
const name = params.get("name");

document.querySelector("#welcome").innerHTML = "Hello " + name;
```

If the URL contains:

```text
https://app.example.com/?name=<strong>Minh</strong>
```

the browser interprets `<strong>Minh</strong>` as HTML instead of text. This example illustrates HTML injection using a harmless formatting tag; the same type of sink can be abused to inject dangerous content if the application fails to control the data.

DOM XSS is often discussed as client-side XSS because the data source and insertion point lie within DOM processing logic. It can combine with server-reflected or stored data, but the defining factor is that **client-side JavaScript passes untrusted data into a dangerous sink**.

## 2. The source → transform → sink model

To find DOM XSS, trace three components:

1. **Source:** where untrusted data enters the application.
2. **Transform:** steps that parse, concatenate, decode, normalize, filter, or convert data.
3. **Sink:** an API that consumes data in a way the browser may interpret as HTML, script, URL, or active content.

```mermaid
flowchart LR
  S["Source: URL, postMessage, storage, DOM"] --> T["Transform: decode, parse, concatenate"]
  T --> V{"Controlled for context?"}
  V -->|No| D["Dangerous sink: innerHTML, eval, srcdoc"]
  V -->|Yes| Safe["Safe sink: textContent, createTextNode"]
  D --> X["DOM XSS / execution in app origin"]
  Safe --> O["Display data as data"]
```

Not every transform makes data safe. For example:

- `decodeURIComponent` only decodes percent-encoding; it does not make HTML safe.
- `JSON.parse` converts JSON into JavaScript data, but values inside remain untrusted.
- `replace("<", "&lt;")` is not a general sanitizer for all HTML contexts.
- Regex string checks are rarely sufficient to handle HTML, URL, or JavaScript grammars.

**Safety depends on the sink and final usage context**, not merely on whether the data has been processed once.

## 3. Common sources in the browser

A source is anywhere external data can enter client logic. Sources to audit include:

| Source | Examples | Notes |
| --- | --- | --- |
| URL query | `location.search`, `URLSearchParams` | Users can edit queries or send links with chosen values |
| URL fragment | `location.hash` | Fragments are typically not sent to the server in HTTP requests, yet remain readable by JavaScript |
| Full URL | `location.href` | May contain user-controlled scheme, host, path, and query |
| Referrer | `document.referrer` | Depends on the referring page and Referrer-Policy; not trusted data |
| Messages | `message` event from `postMessage` | Must verify origin, source, and message structure |
| Browser storage | `localStorage`, `sessionStorage`, IndexedDB | Data stored in prior sessions may be altered or come from older app versions |
| Existing DOM | `element.dataset`, attributes, text in nodes | Content may come from users, servers, or other scripts |
| Window name | `window.name` | Can persist across navigations; do not treat as trusted data |
| API data | JSON responses, dynamic configuration | Server responses are not inherently safe to insert into HTML |

Example reading a fragment:

```js
const tab = new URLSearchParams(location.hash.slice(1)).get("tab");
showTab(tab);
```

If `showTab` only compares against a fixed list of tabs, it may be safe. If it concatenates the value into `innerHTML` or uses it as a URL without validation, the data can become a DOM XSS path or another security flaw.

### Data from postMessage

Cross-origin messages must be treated as untrusted until verified:

```js
window.addEventListener("message", (event) => {
  if (event.origin !== "https://widget.partner.example") return;
  if (event.source !== expectedFrame.contentWindow) return;
  if (!event.data || event.data.type !== "DISPLAY_NAME") return;
  if (typeof event.data.value !== "string") return;

  document.querySelector("#display-name").textContent = event.data.value;
});
```

Verify `event.origin`, `event.source`, and the data schema. Do not use `event.origin.endsWith("partner.example")` for verification because a spoofed hostname can end with the same string. Even messages from an allowed origin must be treated as data; do not pass them directly into HTML or execution sinks.

## 4. Dangerous sink: HTML parser

The following APIs can cause the browser to parse strings into HTML:

| Sink | Risk |
| --- | --- |
| `element.innerHTML` | Parses HTML string and replaces element's inner content |
| `element.outerHTML` | Parses HTML and replaces the element itself |
| `insertAdjacentHTML()` | Parses HTML and inserts into the DOM at a specified position |
| `document.write()` / `writeln()` | Writes strings into the document parser |
| `Range.createContextualFragment()` | Parses string into a DocumentFragment according to context |
| `iframe.srcdoc` | Loads string as an HTML document inside an iframe |
| Some `DOMParser.parseFromString()` flows | Parses HTML; data becomes dangerous if nodes/attributes are moved into an active document |

Same source, two ways of displaying:

```js
const message = new URLSearchParams(location.search).get("message") ?? "";

// Dangerous: browser parses data into markup.
document.querySelector("#preview").innerHTML = message;

// Safer when only text display is needed.
document.querySelector("#preview").textContent = message;
```

If the product requirement is simply displaying names, comments, or notices, use `textContent` or `createTextNode`. Do not invoke an HTML parser just to add a couple of formatting tags.

### Not every API with "HTML" executes scripts immediately

Some APIs parse documents in an inert mode or have special behaviors; that does not make the data safe. Once nodes or attributes are moved into the active DOM, handlers, URLs, and other behaviors can become dangerous. The practical rule is to avoid parsing untrusted HTML unless a trusted sanitizer and clear business justification exist.

## 5. Dangerous sink: JavaScript execution

APIs that can compile or execute strings as JavaScript code must be avoided with untrusted data:

| Sink | Why dangerous |
| --- | --- |
| `eval(input)` | Interprets string as JavaScript |
| `new Function(input)` | Compiles string into a function |
| `setTimeout("...", delay)` | String form is interpreted as code |
| `setInterval("...", delay)` | Same as string-form `setTimeout` |
| Assigning script content and inserting node into DOM | Can create dynamic scripts and execute on the page |

Instead of:

```js
// Do not use strings as code.
setTimeout("refreshDashboard()", 1000);
```

pass a function:

```js
setTimeout(() => {
  refreshDashboard();
}, 1000);
```

Do not use `eval` to parse JSON. Use `JSON.parse` and still validate the data schema after parsing. Valid JSON does not imply business-valid data.

## 6. URL sinks and DOM attributes

Not every sink parses HTML. Some attributes take URLs or trigger behavior when the browser navigates or loads resources:

- `a.href`, `area.href`, `form.action`.
- `iframe.src`, `script.src`, `object.data`.
- `img.src`, `video.src`, and other resource-loading attributes.
- `iframe.srcdoc` accepts HTML, not a standard URL.
- Event attributes like `onclick`, `onerror` can execute JavaScript when assigned via applicable APIs.

For example, assigning an unchecked string to `href` can allow a dangerous scheme or navigate to a spoofed website. Parse the URL and allowlist the scheme/origin:

```js
function setSafeLink(anchor, rawValue) {
  const url = new URL(rawValue, window.location.origin);

  // Policy example: allow HTTPS links only.
  if (url.protocol !== "https:") {
    throw new Error("Only HTTPS links are accepted");
  }

  anchor.href = url.href;
  anchor.rel = "noopener noreferrer";
}
```

If only in-app navigation is allowed, verify `url.origin === location.origin`. If partners are allowed, use an explicit origin allowlist. Do not use `includes()` or `endsWith()` on raw URLs to verify destinations.

`setAttribute` is not always safe:

```js
// Unsafe: attribute name and value are data-controlled.
element.setAttribute(untrustedName, untrustedValue);

// Do not assign data to event-handler attributes.
element.setAttribute("onclick", untrustedValue);
```

When setting attributes, hardcode attribute names in code and validate values per attribute type. For text, use `textContent`; for URLs, use a URL parser and allowlist; for events, use `addEventListener` with functions defined in code.

## 7. Safe sinks and building DOM from data

When the goal is displaying text, prefer:

```js
const title = document.createElement("h2");
title.textContent = apiData.title;

const description = document.createElement("p");
description.append(document.createTextNode(apiData.description));

const card = document.querySelector("#cards");
card.replaceChildren(title, description);
```

These APIs create nodes and attach data as text, without requiring the browser to parse strings into markup.

| Need | Preferred API |
| --- | --- |
| Display text | `textContent`, `createTextNode` |
| Create elements | `document.createElement` |
| Attach nodes | `append`, `appendChild`, `replaceChildren` |
| Register events | `addEventListener` with a function |
| Select from allowed values | Enum allowlist before updating UI |
| Navigate/load URLs | `new URL()`, validate scheme and origin, then assign URL property |
| Render user-authored HTML | Maintained HTML sanitizer, appropriately configured and tested |

A "safe sink" always depends on usage. For example, `textContent` is safe for displaying text in a normal element, but should not be used to set the content of a `script` node and then append that node to the document. Choose nodes and APIs by purpose, not merely by function name.

## 8. Context matters: encode for the right context

A string can be safe in a text context yet unsafe when used as a URL, JavaScript, or CSS. Encoding must match where the data is interpreted:

| Context | Handling approach |
| --- | --- |
| HTML text node | Use text APIs; for server-side template rendering, use standard HTML text escaping |
| HTML attribute | Use DOM APIs to set fixed attributes, and encode for attribute context when server-rendering |
| URL | Parse URL, allowlist scheme/origin; percent-encoding does not replace validation |
| JavaScript | Do not concatenate untrusted data into code; pass data via safe JSON/data channels |
| CSS | Avoid putting arbitrary data into CSS; allowlist required tokens/values |
| Rich HTML | Use a maintained HTML sanitizer, then place output into a controlled sink |

Do not use one generic escape function across all contexts. For instance, HTML escaping does not make a string a safe URL, and URL encoding does not stop JavaScript injection if the data is later inserted into a script.

Modern frameworks generally auto-escape data in template text bindings. However, APIs that bypass this mechanism—such as `dangerouslySetInnerHTML`, `v-html`, or raw HTML bindings—can still cause DOM XSS. Audit these "escape hatches" and inspect data flows before using them.

## 9. When HTML must be displayed: use a sanitizer

Some products need to render user-entered rich text, such as article descriptions or formatted comments. In such cases, `textContent` alone cannot suffice if the requirement is rendering markup. A dedicated, up-to-date HTML sanitizer configured for your requirements is needed.

Example with DOMPurify:

```js
// DOMPurify must be installed and imported from a managed dependency.
const cleanHtml = DOMPurify.sanitize(untrustedHtml, {
  USE_PROFILES: { html: true },
});

document.querySelector("#article").innerHTML = cleanHtml;
```

The sanitizer must:

- Retain only the tags and attributes the product actually needs.
- Strip event handlers and dangerous URL schemes.
- Be kept updated as bypasses are discovered or browsers change.
- Be configured and tested for the exact HTML context.
- Not be negated after sanitization by concatenating more strings or altering nodes unsafely.

**Sanitizing does not mean the data can be used in any context.** Cleaned HTML output still should not be placed into JavaScript, CSS, or URLs. If switching contexts, re-process according to the appropriate policy.

Do not hand-write a sanitizer using regex. HTML has complex syntax, parsers repair malformed markup using specific rules, and mutation cases can cause the parsed output to differ from the original string.

## 10. Trusted Types: controlling paths into DOM sinks

**Trusted Types** is a browser mechanism that restricts passing arbitrary strings into certain XSS-risky sinks. Instead of accepting any string, a protected sink can require a typed object such as `TrustedHTML`, `TrustedScript`, or `TrustedScriptURL`.

Trusted Types does not clean data automatically. The application must create policies containing validation/sanitization logic; that policy serves as the critical security boundary.

Example HTML policy using DOMPurify:

```js
const htmlPolicy = trustedTypes.createPolicy("app-html", {
  createHTML(input) {
    return DOMPurify.sanitize(input, {
      USE_PROFILES: { html: true },
      RETURN_TRUSTED_TYPE: false,
    });
  },
});

const trustedHtml = htmlPolicy.createHTML(untrustedHtml);
document.querySelector("#article").innerHTML = trustedHtml;
```

In this example, the sanitizer returns a cleaned string to the policy; Trusted Types wraps the result as `TrustedHTML`. Do not create a policy that returns the raw input unchanged, because doing so merely turns untrusted strings into a "pass-through ticket" to the sink.

Enforcement can be enabled via CSP:

```http
Content-Security-Policy: require-trusted-types-for 'script'; trusted-types app-html
```

`require-trusted-types-for 'script'` requires Trusted Types on supported sinks; `trusted-types app-html` restricts the policy names allowed to be created. Browsers that do not yet support Trusted Types will not enforce the directive like supporting browsers, so independent safe defenses must still remain in place.

### Phased rollout

1. Inventory sinks such as `innerHTML`, `outerHTML`, `insertAdjacentHTML`, and related APIs.
2. Locate every data flow entering those sinks and replace with text APIs wherever possible.
3. For genuinely required HTML, funnel through a sanitizer and narrow policy.
4. Test CSP enforcement in staging; address remaining legitimate sinks.
5. Monitor compatibility issues on target browsers and do not create a broad default policy just to silence errors.

Trusted Types is especially valuable for large applications with multiple teams and code paths, as it turns certain DOM XSS bugs into runtime-detectable errors.

## 11. CSP as a supplemental mitigation layer

Content Security Policy (CSP) can restrict which scripts are loaded and executed. A strict policy might start with:

```http
Content-Security-Policy: default-src 'self'; script-src 'self' 'nonce-RANDOM_PER_RESPONSE'; object-src 'none'; base-uri 'self'; require-trusted-types-for 'script'; trusted-types app-html
```

`RANDOM_PER_RESPONSE` is a placeholder: the server must generate a fresh, unpredictable nonce for each response and place the same value in both the header and allowed scripts. Never use a fixed nonce.

CSP helps reduce the impact of some injection types, but does not replace:

- Preventing untrusted data from reaching dangerous sinks.
- Context-appropriate output encoding.
- Sanitizers for rich HTML.
- Trusted Types for controlling sinks in supporting browsers.
- Testing DOM paths and third-party dependencies.

If a CSP includes unnecessary `'unsafe-inline'` or `'unsafe-eval'`, its mitigation effect can weaken significantly. Do not add these exceptions just to make errors go away without assessing execution sources.

## 12. DOM clobbering and indirect DOM paths

Not every DOM issue involves assigning a string to `innerHTML`. **DOM clobbering** can occur when HTML elements created from untrusted content use an `id` or `name` that collides with a property/global name expected by code. This can cause code to retrieve a DOM node instead of the intended object or value.

Example of vulnerable code:

```js
// Relies on a named property/global that the DOM can affect.
const config = window.config;
initialize(config);
```

Use explicit lexical/module variables, retrieve nodes via specific selectors, validate types and schemas, and do not rely on global named properties created from markup `id` or `name` attributes.

Other indirect paths:

- Client templates rendering raw HTML.
- Plugins or libraries accepting untrusted data callbacks.
- Mutation observers processing nodes inserted from user content.
- Data stored in `localStorage` reused across multiple app versions.
- Message handlers trusting iframe data without verifying the source.

Reviewing DOM XSS requires inspecting **the entire data flow**, not just searching for a few occurrences of `innerHTML`.

## 13. Complete example: fixing DOM XSS in a search page

Suppose a page displays a search keyword:

```js
function renderSearchHeading() {
  const query = new URLSearchParams(location.search).get("q") ?? "";
  const heading = document.querySelector("#search-heading");

  // Dangerous: query is interpreted as HTML.
  heading.innerHTML = "Results for: " + query;
}
```

If only the keyword needs to be displayed, fix it to:

```js
function renderSearchHeading() {
  const query = new URLSearchParams(location.search).get("q") ?? "";
  const heading = document.querySelector("#search-heading");

  heading.textContent = "Results for: " + query;
}
```

If the UI needs a fixed formatting tag:

```js
function renderSearchHeading() {
  const query = new URLSearchParams(location.search).get("q") ?? "";
  const heading = document.querySelector("#search-heading");
  const label = document.createElement("span");

  label.className = "search-term";
  label.textContent = query;
  heading.replaceChildren("Results for: ", label);
}
```

Here, the markup is created by the application via DOM APIs; the query value is always placed as text. No HTML sanitizer is needed because the application does not need to render user-supplied HTML.

## 14. Testing DOM XSS in DevTools

Perform this in a lab application you control, with dummy data. You do not need a JavaScript-executing payload to detect an HTML sink.

### Step 1 — Locate sources

Find places reading:

- `location.search`, `location.hash`, `location.href`.
- `document.referrer`, `window.name`.
- `message` events, `localStorage`, `sessionStorage`.
- API responses and user-controlled DOM data.

Document the source, where data is decoded/parsed, and any intermediate variables.

### Step 2 — Locate sinks

Search the codebase for these API names:

```text
innerHTML
outerHTML
insertAdjacentHTML
document.write
createContextualFragment
srcdoc
eval
new Function
setTimeout(
setInterval(
```

This is a starting list, not an exhaustive one. Also check wrapper functions and framework APIs such as raw HTML bindings.

### Step 3 — Test harmless markup

Open the lab page with the query:

```text
?q=%3Cstrong%3EDOM%20test%3C%2Fstrong%3E
```

If the text "DOM test" renders unexpectedly in bold, the data may be getting parsed as HTML. If the literal `<strong>DOM test</strong>` appears, the page may be using a text sink. This result alone does not prove the entire application is free of DOM XSS; inspect all relevant sources and sinks.

### Step 4 — Use DevTools Sources and breakpoints

1. Set a breakpoint where query/hash/message is read.
2. Trace the value through transform functions.
3. Set a breakpoint at the DOM assignment or sink API call.
4. Confirm whether data is processed appropriately for the context.
5. Try switching to `textContent` or safe DOM APIs and re-run.

### Step 5 — Check CSP and Trusted Types

In a supporting browser, enable CSP Trusted Types in a test environment. Watch the Console when code passes plain strings into protected sinks. Fix each flow with a text sink or an approved sanitizer policy; do not create a pass-through policy just to bypass enforcement.

## 15. DOM-based XSS defense checklist

- Identify sources: URL, referrer, messages, storage, APIs, and DOM.
- Trace data from source to sink; do not assume decoding/parsing cleaned the data.
- Prefer `textContent`, `createTextNode`, `createElement`, and structured DOM APIs.
- Avoid `innerHTML`, `outerHTML`, `document.write`, and HTML sinks unless necessary.
- Never use `eval`, `Function`, or string-based timers with untrusted data.
- Parse URLs with the `URL` API; allowlist scheme and origin; validate redirect destinations.
- For `postMessage`, verify origin, source, and schema.
- If rich HTML is required, use a maintained sanitizer like DOMPurify with minimal configuration.
- Consider Trusted Types to enforce sink controls in supporting browsers.
- Use strict CSP as a mitigation layer; avoid unnecessary inline/eval exceptions.
- Audit raw HTML escape hatches in frameworks and third-party code.
- Test sources/sinks using DevTools, unit tests, and target browsers.

## 16. Self-check questions

1. How does DOM-based XSS differ from the server reflecting data directly into HTML?
2. Why is `location.hash` still a source even though the fragment is not sent in HTTP requests?
3. Name three sources and three sinks that can form a DOM XSS flow.
4. Why do `decodeURIComponent` or `JSON.parse` not automatically make data safe?
5. When should `textContent` be used instead of `innerHTML`?
6. Why is `setAttribute` unsafe if the attribute name or value is user-controlled?
7. What part does DOMPurify solve, and why must sanitized output still be used in the right context?
8. What does Trusted Types do, and why is a policy that returns raw input dangerous?
9. How does CSP reduce DOM XSS impact, and why does it not replace fixing source-to-sink flows?
10. Why does being same-site yet cross-origin not make a message from a sibling subdomain automatically trustworthy?

**Key takeaways:** DOM-based XSS arises when untrusted data flows from a **source** to a **sink** causing the browser to interpret data as markup or code. Prefer DOM APIs that turn data into text, validate URLs and messages with allowlists, use an HTML sanitizer only when rich HTML is genuinely required, and layer on Trusted Types and CSP to govern remaining paths. Effective defense begins with understanding and controlling source-to-sink flows across the entire application.
