# DOM Sink: Identifying and Controlling Data Insertion Points into the DOM

**Chapter:** DOM security  
**Module:** `SECURITY_APPLICATION_SECURITY_BROWSER_SECURITY` — analyzing security boundaries between the browser, origin, cookies, and web applications to understand the Same-Origin Policy (SOP), CORS, and isolation mechanisms; practicing defense against XSS, CSRF, and clickjacking using CSP, Trusted Types, security headers, and verifying real-world behavior.

A **DOM sink** is an API or property that an application uses to insert data into the DOM, where the browser can interpret that data as HTML, JavaScript, a URL, CSS, or a structure capable of creating behavior. If untrusted data enters an interpreting sink without context-appropriate validation, encoding, or sanitization, the application may become vulnerable to DOM-based Cross-Site Scripting (DOM XSS) or other injection flaws.

For example, `element.textContent = userInput` normally inserts data as text. Conversely, `element.innerHTML = userInput` instructs the browser to parse the string as HTML. Both lines of code may display the exact same normal content, yet they have very different security boundaries.

To defend against DOM XSS, you must trace **source → intermediate variable → sink**: which URL, message, storage, or API the data comes from; how it is transformed; and finally which API it is passed to. A safe-sounding function name is not enough to draw conclusions. You must examine what context the sink interprets the value in and whether the data has been handled appropriately.

## 1. Learning Objectives

After this lesson, you can:

1. Explain DOM sinks and the source-to-sink model in DOM XSS.
2. Identify dangerous sink categories: HTML, script, URL, CSS, event handler, and navigation.
3. Choose safer APIs such as `textContent`, `createElement`, `append`, and appropriate DOM properties.
4. Understand why output encoding is context-dependent and why HTML encoding is insufficient for URLs or JavaScript.
5. Apply sanitizers and Trusted Types to reduce the likelihood of arbitrary data entering HTML/script sinks.
6. Use CSP as a defense-in-depth layer and test the policy's impact on the application.
7. Write tests verifying that malicious data is rendered as text rather than executed or creating unintended nodes.

## 2. The Source → Transform → Sink Model

An application typically receives data from many sources:

- URL: `location.search`, `location.hash`, path parameters, query strings.
- Messages: `postMessage`, BroadcastChannel, messages from workers.
- Storage: `localStorage`, `sessionStorage`, IndexedDB, cache.
- APIs: JSON, CMS data, user-generated content, third-party data.
- Existing DOM: attributes, dataset, node content, form fields.
- Runtime data: clipboard, drag-and-drop, file names, input values.

A source is not malicious by default, but it must be treated as **untrusted** if a user or an external party can influence it. Even data from an internal API may contain content created by another user.

A DOM XSS example:

```javascript
const params = new URLSearchParams(location.search);
const name = params.get("name") || "";

document.querySelector("#welcome").innerHTML =
  "Hello " + name;
```

An attacker can craft a URL whose `name` value contains markup. When the victim opens the link, the page's JavaScript reads the query itself and passes the string into an HTML sink. The server does not need to reflect the payload into the HTML response; therefore, this is DOM-based XSS.

Analysis model:

```mermaid
flowchart LR
  A["Source<br/>URL, API, storage, message"] --> B["Transform<br/>parse, validate, encode"]
  B --> C{"Sink"}
  C -->|"Text sink"| D["textContent / createTextNode"]
  C -->|"HTML sink"| E["innerHTML / insertAdjacentHTML"]
  C -->|"URL sink"| F["href / src / action"]
  C -->|"Code sink"| G["eval / Function / script"]
  D --> H["Displayed text"]
  E --> I["HTML parser"]
  F --> J["Navigation / resource load"]
  G --> K["JavaScript execution"]
```

What must be determined is **what behavior the sink can interpret the data into**. A value that is safe when displayed as text can be dangerous when used as HTML; an HTML-encoded string can still be dangerous if placed into a URL scheme or script context.

### 2.1. Taint Does Not Disappear Just by Assigning to Another Variable

Example:

```javascript
const value = new URLSearchParams(location.search).get("q");
const normalized = value.trim();
const cached = normalized;

render(cached);
```

`trim()` only removes whitespace; it does not remove HTML or JavaScript. Naming a variable `safeValue`, `clean`, or `trusted` does not make the data trustworthy either. Trace the entire path and only mark data as processed after an explicit check with a clear purpose suited to the exact sink.

Not every source must be rejected. An application may allow users to submit text, URLs, or rich text. What matters is preserving the data type and only transitioning to an interpreting context once validated or sanitized using the corresponding rules.

## 3. DOM Sink Classification

The following table serves as an initial identification map. Actual risk depends on the data, browser, context, sanitizer, and how the API is used.

| Sink Category | API/Example | Primary Risk |
| --- | --- | --- |
| HTML parser | `innerHTML`, `outerHTML`, `insertAdjacentHTML()` | String is parsed as HTML and can create dangerous markup/behavior |
| Document writer | `document.write()`, `document.writeln()` | Writes strings into the document parser, easily causing HTML/script injection |
| Fragment parser | `Range.createContextualFragment()` | Parses a string into a DocumentFragment |
| Script execution | `eval()`, `Function()`, `setTimeout(string)`, `setInterval(string)` | Interprets strings as JavaScript code |
| Script/resource URL | `script.src`, dynamic import, worker URL | Loads or executes code from a dynamically chosen source |
| Navigation/resource URL | `location.href`, `window.open()`, `a.href`, `form.action`, `iframe.src` | Navigates/sends requests to unintended URLs; can lead to phishing or dangerous schemes |
| Event handler | `setAttribute("onclick", value)`, inline handler | String can become event-handling code |
| CSS/style | `style.cssText`, `setAttribute("style", value)` | CSS injection, external resource loading, UI spoofing, or leaks depending on context |
| HTML document parse | `DOMParser.parseFromString(input, "text/html")` | Builds a DOM tree from HTML; risky when nodes are moved into a live document without sanitization |

**Note:** Not every API in the table automatically executes JavaScript in every browser/context. For example, scripts created via `innerHTML` usually do not run like parser-inserted scripts, yet event handlers, dangerous URLs, SVG/HTML active content, and other paths can still introduce risk. Do not rely on this behavioral difference as a security control.

## 4. HTML Sinks: When the Browser Becomes an HTML Parser

### 4.1. `innerHTML` and `outerHTML`

`innerHTML` replaces an element's child content by parsing a string as HTML. `outerHTML` replaces the element itself with parsed HTML. They are appropriate for controlled HTML templates or sanitized rich text content, but not directly for untrusted strings.

Unsafe example:

```javascript
const comment = new URLSearchParams(location.search).get("comment");
document.querySelector("#comments").innerHTML = comment;
```

If the goal is only to display the comment as plain text:

```javascript
const comment = new URLSearchParams(location.search).get("comment") ?? "";
document.querySelector("#comments").textContent = comment;
```

If you need to create structure:

```javascript
const item = document.createElement("li");
item.textContent = comment;
document.querySelector("#comments").append(item);
```

Using DOM APIs to create nodes separates **application-controlled structure** from **user-supplied data**.

### 4.2. `insertAdjacentHTML()`

This API parses an HTML string and inserts it at a position relative to the element:

```javascript
target.insertAdjacentHTML("beforeend", htmlString);
```

The method name includes “insert,” yet it is still an HTML sink. If the content is text, use `append(document.createTextNode(value))` or create an element and assign `textContent`.

### 4.3. `document.write()` and Parser Sinks

`document.write()` writes content into the document stream. In many scenarios it can overwrite the document or interact with the parser depending on call timing, making behavior unpredictable. Do not use it to render user data. For modern applications, prefer creating nodes and appending them to a defined container.

`Range.createContextualFragment()` and other HTML parsing APIs must also be treated as HTML sinks. Creating a fragment does not mean it is safe: nodes can be attached to the live document afterward. Sanitize before inserting rich HTML into the DOM.

### 4.4. `DOMParser.parseFromString()`

`DOMParser.parseFromString(input, "text/html")` creates a separate document to parse HTML. This document is inert during parsing, but the data inside remains untrusted HTML. If the application takes nodes from that document and inserts them into the active document, event handler attributes, dangerous URLs, or unintended structures can still cause issues. Sanitize before transferring nodes to the live DOM; do not treat parsing into an inert document as a sanitizer.

## 5. URL Sinks: Data That Can Navigate or Load Resources

A URL sink accepts a string that the browser can then navigate to, load resources from, or send requests to. Common examples:

- `a.href` and `location.href`;
- `window.open(url)`;
- `form.action`;
- `iframe.src`, `img.src`, `script.src`;
- `link.href` for stylesheets;
- `video.src`, `audio.src`, and other resource attributes.

A string containing no HTML can still be dangerous if the URL scheme or host is uncontrolled. For example, `javascript:` can execute code in certain navigation contexts; external URLs can lead to phishing or loading untrusted content.

### 5.1. Parsing URLs and Allowlisting Schemes

Do not validate URLs with ad-hoc regexes or only check that a string starts with `https`. Use `URL` to parse:

```javascript
function safeNavigationUrl(rawValue) {
  let url;

  try {
    url = new URL(rawValue, window.location.origin);
  } catch {
    return null;
  }

  if (url.protocol !== "https:" && url.protocol !== "http:") {
    return null;
  }

  // This example allows general HTTP(S) links.
  // If only internal links are permitted, compare url.origin against an allowlist.
  return url.href;
}

const destination = safeNavigationUrl(userProvidedUrl);
if (destination !== null) {
  link.href = destination;
} else {
  link.removeAttribute("href");
}
```

If only internal navigation is allowed, compare `url.origin` with `window.location.origin`. If partner destinations are permitted, use an exact origin allowlist covering scheme, host, and port. Do not use `endsWith("example.com")` to trust a domain, as it may accept spoofed hostnames or out-of-scope subdomains.

### 5.2. Controlling Destinations per URL Type

A syntactically valid URL is not necessarily suitable for the intended purpose. An `img.src` may need to allow only a CDN; `form.action` needs to point to a defined application endpoint; `script.src` needs a managed script source. Create separate validation functions per purpose rather than one generic `sanitizeUrl` function used everywhere.

External link example:

```javascript
const url = new URL(userProvidedUrl, location.href);

if (url.protocol === "https:" && allowedLinkOrigins.has(url.origin)) {
  const link = document.createElement("a");
  link.href = url.href;
  link.target = "_blank";
  link.rel = "noopener noreferrer";
  link.textContent = "Open link";
  container.append(link);
}
```

`noopener` prevents the newly opened page from controlling the opener object. `noreferrer` further restricts sending the referrer. Choose based on product requirements and privacy policy.

### 5.3. Iframe and srcdoc

`iframe.src` is a navigation/resource URL. You should allowlist the target origin, and consider sandboxing and CSP `frame-src`. `iframe.srcdoc` is an HTML sink: its content is parsed into a document inside the iframe. If passing untrusted content into `srcdoc`, sanitize it and configure an appropriate sandbox; a careless sandbox configuration can defeat the intended isolation boundary.

`iframe.srcdoc` with `sandbox` and without `allow-same-origin` typically creates a document with an opaque origin. However, adding both `allow-scripts` and `allow-same-origin` for content sharing the parent's origin can weaken the sandbox. Grant the minimum required iframe permissions and validate `postMessage` communication by explicit origin, source, and payload.

## 6. Script Sinks: Do Not Interpret Data as Code

The following APIs are code sinks when passed a string to be executed:

```javascript
eval(userInput);
new Function(userInput)();
setTimeout(userInput, 1000);
setInterval(userInput, 1000);
```

`setTimeout(callback, delay)` and `setInterval(callback, delay)` with a function callback do not need to parse a code string; use the callback form:

```javascript
setTimeout(() => {
  updateStatus();
}, 1000);
```

Avoid constructing JavaScript code via string concatenation. If you need to choose behavior based on data, use a map of predefined functions:

```javascript
const actions = {
  save: () => saveDraft(),
  cancel: () => closeDialog()
};

const action = actions[userAction];
if (typeof action === "function") {
  action();
}
```

This restricts input to the set of actions intentionally defined by the application.

### 6.1. Script URLs and Dynamic Import

Assigning arbitrary data to `script.src` or using `import(userControlledUrl)` can cause the application to load and execute code from an external source. Do not treat script URLs as ordinary display data. Use a build/deploy-managed manifest or asset allowlist, CSP `script-src`, and appropriate integrity mechanisms for static CDN scripts.

Unsafe example:

```javascript
const script = document.createElement("script");
script.src = new URLSearchParams(location.search).get("module");
document.head.append(script);
```

If you need to load a module by name, map valid names to fixed URLs:

```javascript
const modules = {
  chart: "/assets/chart-module.js",
  editor: "/assets/editor-module.js"
};

const moduleUrl = modules[selectedModule];
if (moduleUrl) {
  await import(moduleUrl);
}
```

Do not use dynamic `import()` with arbitrary URLs taken from query strings, messages, or APIs.

### 6.2. CSP Does Not Turn a Code Sink into a Safe API

CSP can block inline scripts, eval-like execution when `'unsafe-eval'` is disallowed, and restrict script loading sources. However, weak policies, leaked nonces, overly broad host allowlists, or legitimate scripts exploited as XSS gadgets can still leave the application vulnerable.

Keeping code sinks free of untrusted data is the primary control. CSP is a mitigation layer and should be tested in report-only mode before enforcement if an existing application has many dependencies.

## 7. Event Handler and Attribute Sinks

### 7.1. Avoid Creating Event Handlers from Strings

Do not use:

```javascript
element.setAttribute("onclick", userInput);
element.onclick = new Function(userInput);
```

Use an event listener with an application-defined function:

```javascript
button.addEventListener("click", () => {
  submitForm();
});
```

`setAttribute()` is not always a dangerous sink. For example, setting `data-id` or `title` with plain text does not parse into code. However, the attribute name and context determine behavior. Attributes starting with `on` are event handlers; `href`/`src`/`action` are URLs; `style` is CSS. Never allow user-controlled attribute names.

### 7.2. Attribute Names Must Also Be Controlled by the Application

Do not let input determine the attribute name:

```javascript
// Risk: attacker can choose a dangerous attribute name.
element.setAttribute(userProvidedAttributeName, userProvidedValue);
```

If attributes must be set dynamically, use a fixed allowlist:

```javascript
const allowedAttributes = new Set(["title", "aria-label", "data-state"]);

if (allowedAttributes.has(attributeName)) {
  element.setAttribute(attributeName, String(value));
}
```

Even when the attribute name is on the allowlist, still validate the value according to the attribute's semantics. `title` can accept text; `href` must pass a URL policy; `style` should be replaced with specific permitted CSS properties.

## 8. CSS and Style Sinks

`element.style.cssText` and `setAttribute("style", value)` parse a string into CSS declarations. In modern browsers, CSS injection does not directly equate to JavaScript execution as in some legacy browsers, but it can still cause resource loading, UI spoofing, content hiding, local clickjacking, or signal leakage in specific contexts.

If only a predefined property needs to change, use its dedicated property and restrict the values:

```javascript
const allowedColors = new Set(["navy", "teal", "gray"]);
const color = allowedColors.has(userColor) ? userColor : "gray";

element.style.color = color;
```

Do not concatenate CSS strings from untrusted data:

```javascript
// Avoid if userInput can control CSS syntax or url().
element.style.cssText = "background-image: " + userInput;
```

If a numeric value is needed, parse it as a number, check bounds, and assign it via the appropriate property. For example, width accepting only numbers from 0 to 100:

```javascript
const width = Number(inputWidth);
if (Number.isFinite(width) && width >= 0 && width <= 100) {
  element.style.width = width + "%";
}
```

CSP `style-src` helps restrict stylesheet sources and inline styles by policy, but it does not replace validating style data.

## 9. Output Encoding and Validation Must Match the Context

There is no single encoding function that is safe for every sink. Handling depends on where the data will be interpreted:

| Context | Preferred Approach | Avoid |
| --- | --- | --- |
| HTML text | Assign via `textContent` or create a text node | String concatenation into `innerHTML` |
| HTML attribute | Use fixed properties/attributes and typed values; let DOM APIs handle escaping | Manually concatenating HTML attribute strings |
| URL | Parse with `URL`, validate scheme and origin/host against an allowlist | HTML-encoding only and assigning to `href` |
| JavaScript | Do not embed untrusted data into code; pass data via JSON/APIs and handle as values | Concatenating into inline scripts, `eval`, or `Function` |
| CSS | Assign individual properties with parsed/allowlisted values | Concatenating CSS strings or `cssText` from input |
| Rich HTML | Sanitize with a dedicated library, then use Trusted Types if available | Custom regex tag stripping or homegrown sanitizers |

HTML escaping only protects certain HTML contexts. It does not validate URL schemes, does not make a string safe JavaScript, and does not replace a sanitizer for rich HTML.

### 9.1. Why Is HTML Encoding Insufficient for URLs?

For example, a string might contain no special HTML characters yet still be a disallowed URL scheme. When assigned to `a.href`, the browser processes it as a URL. Therefore, you must:

1. Parse the string using `new URL(value, base)`.
2. Reject URLs that fail to parse.
3. Check `protocol` against an allowlist (typically only `https:` and possibly `http:`).
4. If only specific hosts are permitted, check `origin` or hostname against an exact allowlist.
5. Assign the validated URL to the appropriate property.

`encodeURIComponent()` only encodes a single URI component; it is not a URL validation function and does not prevent dangerous schemes if used in the wrong place.

### 9.2. Do Not Concatenate Data into Inline Scripts

Do not do this:

```html
<script>
  const userName = "SERVER_INSERTED_DATA";
</script>
```

Even if the data has been HTML-escaped, the context inside a script has its own escaping rules. A simpler approach is to pass the data via a JSON endpoint or a clearly structured element, then read it with DOM APIs; you still must validate its type and avoid passing the value into a dangerous sink afterward.

## 10. Rich HTML: Sanitizers and DOMPurify

Some products need to allow formatted content such as paragraphs, links, lists, or images. Use `textContent` whenever possible. If the business logic truly requires rich HTML, use a maintained sanitizer such as DOMPurify with an appropriate allowlist configuration.

A sanitizer must understand the HTML parser and complex contexts such as SVG, MathML, attributes, URLs, and mutation XSS. Regexes that strip `<script>` or replace `onerror` strings are not enough: payloads can use many forms of markup, entities, namespaces, or browser HTML repair behaviors.

Example with DOMPurify:

```javascript
const cleanHtml = DOMPurify.sanitize(untrustedHtml, {
  USE_PROFILES: { html: true }
});

container.innerHTML = cleanHtml;
```

This is a basic example for the HTML content profile. You must configure the allowlist according to actual functionality; if styles, iframes, SVG, or forms are not needed, do not allow them. Do not modify the string after sanitization by appending untrusted markup, as that operation can break the sanitizer's guarantees.

### 10.1. Sanitization Is Not Encoding

- **Encoding** transforms characters so they are displayed as data in a specific context.
- **Sanitization** parses content and removes disallowed structures/attributes according to a policy.
- **Validation** checks whether data meets a format or business rule.

These three operations solve different problems. For example, if you only display a username, you do not need an HTML sanitizer; use `textContent`. If you render rich-text articles, an HTML sanitizer is necessary. If you accept an avatar URL, parse the URL and allowlist the scheme/host.

After sanitizing, use the result only in the context for which the sanitizer was designed. Do not take sanitized HTML and pass it into a JavaScript, CSS, or URL context.

## 11. Trusted Types: Controlling String Insertion into Sinks

Trusted Types is a Web API that helps applications distinguish ordinary strings from values created through a trusted policy. When the browser supports it and CSP enables enforcement, certain sensitive sinks such as `innerHTML` require an appropriate Trusted Types type instead of arbitrary strings.

Core types:

- `TrustedHTML`: value permitted for HTML injection sinks.
- `TrustedScript`: value for certain JavaScript execution sinks.
- `TrustedScriptURL`: URL permitted for certain script-loading sinks.

Trusted Types **does not sanitize data on its own**. The application defines policies to create trusted values; a policy must invoke a sanitizer or apply appropriate validation rules. An “accept any string” policy merely shifts the problem elsewhere.

### 11.1. Creating a Policy with DOMPurify

Illustrative example when the application needs sanitized HTML:

```javascript
const htmlPolicy = trustedTypes.createPolicy("app-html", {
  createHTML(input) {
    return DOMPurify.sanitize(input, {
      USE_PROFILES: { html: true },
      RETURN_TRUSTED_TYPE: false
    });
  }
});

const safeHtml = htmlPolicy.createHTML(untrustedHtml);
container.innerHTML = safeHtml;
```

`RETURN_TRUSTED_TYPE: false` tells DOMPurify to return a string inside the `createHTML` callback; the Trusted Types policy wraps the result into a `TrustedHTML`. This configuration must be verified against the actual DOMPurify version and target browsers. Do not create a single default policy for all sinks if different parts of the application have different requirements.

### 11.2. Enforcing with CSP

A CSP can enable Trusted Types enforcement:

```http
Content-Security-Policy:
  default-src 'self';
  script-src 'self' 'nonce-{RANDOM_NONCE_PER_RESPONSE}';
  object-src 'none';
  base-uri 'self';
  require-trusted-types-for 'script';
  trusted-types app-html;
```

- `require-trusted-types-for 'script'` requires supported sinks to receive Trusted Types.
- `trusted-types app-html` restricts which policy names may be created.
- The nonce must be random, unpredictable, and unique per response; the example above is only a placeholder.
- CSP must be delivered via an HTTP response header in real deployments. Some directives may have varying browser support.

Start with `Content-Security-Policy-Report-Only` to collect violations, fix sinks/dependencies, and then switch to enforcement. Do not add `'unsafe-eval'` or a wildcard policy name just to silence console errors without understanding the root cause.

### 11.3. Browser Support and Fallbacks

Trusted Types does not currently have uniform support across all browsers. Check your target browsers/versions and do not rely on this API as your sole defense. For unsupported browsers, keep the same core principles: do not pass untrusted strings into HTML/script sinks; use safe DOM APIs and sanitizers.

Trusted Types does not replace CSP in general, output encoding, server-side validation, or access control. It helps detect and restrict paths that pass strings into sinks within the application.

## 12. CSP and DOM Defense Layers

Content Security Policy (CSP) restricts which resource sources and behaviors a document is permitted to use. For DOM security, commonly relevant directives include:

| Directive | Role |
| --- | --- |
| `script-src` | Restricts script sources and certain forms of script execution |
| `object-src` | Restricts plugins/objects; typically set to `'none'` |
| `base-uri` | Restricts the base URL that a `<base>` tag may set |
| `style-src` | Restricts stylesheet sources and inline styles per policy |
| `img-src` | Restricts image sources |
| `frame-src` | Restricts document sources the page is allowed to embed |
| `require-trusted-types-for 'script'` | Enables Trusted Types enforcement for supported sinks |
| `trusted-types` | Restricts allowed Trusted Types policy names |

Illustrative policy for an application with same-origin script bundles and a nonce for a bootstrap script:

```http
Content-Security-Policy: default-src 'self'; script-src 'self' 'nonce-{RANDOM_NONCE_PER_RESPONSE}'; object-src 'none'; base-uri 'self'; img-src 'self' https://images.example.test; frame-src https://video.example.test; style-src 'self'; require-trusted-types-for 'script'; trusted-types app-html
```

This is a single-line header with a nonce placeholder. The server must generate a random nonce per response and attach the same nonce to the exact permitted script tags. Never use placeholder strings in production. A real policy must be designed around the application's dependencies, styles, APIs, workers, and iframes; if enabling Trusted Types, every sink and policy name used by legitimate libraries must be handled.

### 12.1. CSP Is Not a Sanitizer

CSP can block certain payloads or reduce the ability to load/execute code, but it does not make an HTML string safe to insert into the DOM. A weak CSP may still allow scripts from trusted hosts to be exploited; some XSS gadgets can abuse functionality in legitimate scripts.

### 12.2. Report-Only Before Enforcement

When adding CSP to a running application:

1. Start with `Content-Security-Policy-Report-Only` using the planned policy.
2. Collect violations from legitimate flows and categorize them by directive, URL, and route.
3. Fix sinks, dependencies, or the policy according to minimum needs.
4. Re-test critical flows.
5. Switch to `Content-Security-Policy` to enforce once the impact is understood.

Do not allowlist every external source just to stop reports. Verify the owner and necessity of each source.

## 13. Testing DOM Sinks and DOM XSS

Testing must confirm both **intended output** and **absence of unintended behavior**. Do not merely search for the payload string in HTML source.

### 13.1. Safety Test for Text Sinks

With a payload containing markup, `textContent` must preserve it as plain text:

```javascript
const payload = '<img src=x onerror="window.__xssExecuted=true">';
const output = document.querySelector("#output");

output.textContent = payload;

console.assert(output.textContent === payload);
console.assert(output.querySelector("img") === null);
console.assert(window.__xssExecuted !== true);
```

This test verifies that the browser does not create an image node and does not execute handlers from the string.

### 13.2. Testing HTML Sinks with a Sanitizer

If the application needs rich HTML, write tests against the chosen allowlist. For example, if the policy allows `strong` but forbids event handlers and dangerous URL schemes:

```javascript
const dirty = '<strong>Hello</strong><img src=x onerror="window.__xssExecuted=true">';
const clean = DOMPurify.sanitize(dirty, {
  USE_PROFILES: { html: true }
});

container.innerHTML = clean;

console.assert(container.querySelector("strong")?.textContent === "Hello");
console.assert(container.querySelector("[onerror]") === null);
console.assert(window.__xssExecuted !== true);
```

Add tests for every markup type the product explicitly permits: links, images, lists, tables, styles if any, and SVG/MathML if required. The broader the policy, the more contexts the test suite must cover.

### 13.3. Testing URL Sinks

Create tests for valid and invalid URLs:

```javascript
const cases = [
  { input: "https://docs.example.test/guide", allowed: true },
  { input: "javascript:doSomething()", allowed: false },
  { input: "data:text/html,<h1>test</h1>", allowed: false },
  { input: "https://evil.example.test/", allowed: false }
];

for (const testCase of cases) {
  const result = validateHelpUrl(testCase.input);
  console.assert((result !== null) === testCase.allowed);
}
```

`validateHelpUrl` must be the application's dedicated URL validation function: parsing with `URL`, and allowlisting exact schemes and origins. Tests should include relative URLs, different ports, userinfo, deceptive hostnames, Unicode/IDNA, and malformed URLs if such forms can appear in the product.

### 13.4. End-to-End DOM XSS Testing

With browser automation, create a test page with sources such as query strings or postMessage, pass them through the real router/render logic, and observe the final DOM. Assertions should include:

- text is displayed accurately as data;
- no elements outside the allowlist are created;
- no unintended event handler attributes exist;
- no unexpected script/resource load requests occur;
- no execution markers are set;
- the console has no unexpected Trusted Types/CSP violations;
- legitimate routes and valid rich-text features continue to work.

Place the test payload into the URL using proper encoding to test query parsing as well. Do not skip the source step just because unit tests call the render function directly.

### 13.5. Evaluating Sinks in Code Review

When reviewing changes that touch the DOM, search for sensitive APIs:

- `innerHTML`, `outerHTML`, `insertAdjacentHTML`;
- `document.write`, `createContextualFragment`, `srcdoc`;
- `eval`, `Function`, string forms of `setTimeout`/`setInterval`;
- `setAttribute` with dynamic attribute names or `on*` attributes;
- `href`, `src`, `action`, `location`, `window.open`;
- `cssText` and CSS properties that accept strings.

For each location, identify the source, transform, sink, context type, and tests proving the policy. If no valid reason exists to use an interpreting sink, replace it with a safer text/DOM API.

## 14. Lab: Observing HTML Sinks and Text Sinks

The lab is a static HTML file run locally in the browser. It uses an on-page marker instead of popups or outbound requests. The goal is to observe whether an event handler is interpreted when a string enters an HTML sink.

Create `dom-sink-lab.html`:

```html
<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>DOM sink lab</title>
</head>
<body>
  <h1>DOM sink lab</h1>
  <label for="payload">Test input</label>
  <textarea id="payload" rows="4" cols="70"><img src="missing-image.png" onerror="document.querySelector('#unsafeStatus').textContent='HANDLER EXECUTED'"></textarea>
  <p>
    <button id="unsafe">Insert into innerHTML</button>
    <button id="safe">Insert into textContent</button>
    <button id="reset">Reset</button>
  </p>

  <h2>HTML sink</h2>
  <div id="unsafeOutput"></div>
  <p id="unsafeStatus">Handler not run</p>

  <h2>Text sink</h2>
  <div id="safeOutput"></div>
  <p id="safeStatus">No data yet</p>

  <script>
    const input = document.querySelector("#payload");
    const unsafeOutput = document.querySelector("#unsafeOutput");
    const safeOutput = document.querySelector("#safeOutput");

    document.querySelector("#unsafe").addEventListener("click", () => {
      // Only for observing a dangerous sink in a local lab.
      unsafeOutput.innerHTML = input.value;
    });

    document.querySelector("#safe").addEventListener("click", () => {
      safeOutput.textContent = input.value;
      document.querySelector("#safeStatus").textContent =
        safeOutput.querySelector("img") === null
          ? "No img node created; data displayed as text"
          : "Unexpected element";
    });

    document.querySelector("#reset").addEventListener("click", () => {
      unsafeOutput.replaceChildren();
      safeOutput.replaceChildren();
      document.querySelector("#unsafeStatus").textContent = "Handler not run";
      document.querySelector("#safeStatus").textContent = "No data yet";
    });
  </script>
</body>
</html>
```

Open the file in a browser. Click **Insert into innerHTML**: the browser parses the string into an image; because the image does not exist, the `error` event can run and change the marker to `HANDLER EXECUTED`. Click **Reset**, then **Insert into textContent**: the entire markup string is displayed as plain text, no image is created, and no handler runs.

### 14.1. Modifying Inputs to Self-Check

- Change the content to `<strong>Hello</strong>`. With `innerHTML`, the text becomes a bold node; with `textContent`, the tags are shown as literal characters.
- Try a `javascript:...` URL string in the input and send it to the text sink. It is just text; if assigned to `href`, separate URL validation is required.
- Try a string with a different event handler attribute. Observe that an HTML sink can create many unexpected node/attribute types.
- Open DevTools → Elements to compare the DOM tree after each action; open Console to observe image load errors and marker status.

The lab intentionally includes a button using unsafe `innerHTML` for demonstration. Only open the file locally, do not put this payload on real websites, and do not deploy the lab to a public server. When finished, close the tab or delete the lab file.

## 15. Common Misconceptions

**“Only `script` tags cause DOM XSS.”** False. Event handlers, URL schemes, SVG/HTML active content, and other sinks can create dangerous behavior.

**“Scripts added via `innerHTML` do not run, so `innerHTML` is safe.”** False. Not executing script tags under certain parser behaviors does not eliminate risks from event handlers, URLs, or other markup.

**“Every `setAttribute()` call is dangerous.”** False. Risk depends on attribute name and context; `title` differs from `onclick`, `href`, or `style`.

**“HTML-encoding once is safe everywhere.”** False. HTML text, attributes, URLs, JavaScript, and CSS each have different interpretation rules.

**“DOMPurify or Trusted Types automatically makes every string safe.”** False. A sanitizer must be configured for the specific use case; Trusted Types requires a policy that produces trusted values and does not sanitize by itself.

**“CSP can replace fixing the sink.”** False. CSP is defense-in-depth; unsafe sinks still need to be removed or have their inputs controlled.

**“Data from internal APIs is always trustworthy.”** False. APIs can return content created by users, a CMS, or third parties.

**“If testing shows no alert, there is no XSS.”** False. XSS can perform actions without showing a popup. Tests should use markers and inspect DOM, events, network, and side effects.

## 16. DOM Sink Control Checklist

Before releasing a feature that renders dynamic data, verify:

1. **Source inventory:** identify whether data comes from URLs, APIs, storage, postMessage, clipboard, DOM, or user input.
2. **Taint flow:** trace through intermediate variables and functions to the sink; do not trust variable names or simple trimming.
3. **HTML sink:** prefer `textContent`/DOM construction; if rich HTML is required, use a maintained sanitizer.
4. **URL sink:** parse with `URL`; allowlist scheme and origin/host per purpose.
5. **Script sink:** do not use eval, Function, or string timers; do not load scripts from arbitrary URLs.
6. **Event attributes:** do not build `on*` handlers from strings; use addEventListener with fixed callbacks.
7. **Attribute names:** use an allowlist; validate values according to attribute semantics.
8. **CSS sink:** avoid cssText from input; parse and bound values, then assign individual properties.
9. **Iframe:** control src/srcdoc, sandbox, frame-src, and postMessage.
10. **Sanitizer:** configure the allowlist for the required content; do not mutate sanitized HTML with untrusted data.
11. **Trusted Types:** enable enforcement if supported by target browsers; allow only policies with clear purposes and proper sanitizers.
12. **CSP:** test report-only then enforce; unique nonce per response, narrow allowlists, no arbitrary unsafe directives.
13. **Automated tests:** test text, HTML, URLs, scripts, event handlers, and final DOM; assert no execution markers or side effects.
14. **Code review:** locate sensitive sinks in diffs and require explanation of source, context, policy, and tests.
15. **Browser coverage:** test across target browsers/versions and third-party dependencies.

## 17. Self-Check Questions

**Q1.** Why is `innerHTML` more dangerous than `textContent` when data comes from the query string?  
**Answer:** `innerHTML` parses the string as HTML; `textContent` creates text content and does not interpret markup.

**Q2.** Can HTML-encoded data be assigned directly to `a.href`?  
**Answer:** No. URLs must be parsed and validated for scheme and origin according to their purpose.

**Q3.** Do `setAttribute("title", value)` and `setAttribute("onclick", value)` carry the same risk?  
**Answer:** No. `title` is an ordinary text attribute; `onclick` is an event handler context.

**Q4.** Does Trusted Types automatically strip malicious event handlers from HTML?  
**Answer:** No. Trusted Types enforces the type of values entering sinks; the policy must invoke an appropriate sanitizer.

**Q5.** Can you use DOMPurify and then concatenate an unsanitized string onto the result?  
**Answer:** No. Appending untrusted markup after sanitization can break the sanitizer's guarantees.

**Q6.** If CSP blocks an XSS payload, can you leave the dangerous sink unchanged?  
**Answer:** No. CSP is a supplementary layer; you must fix the source-to-sink path and control the data.

**Q7.** Why are `http://localhost:3000` and `http://localhost:4000` unsuitable for cross-site testing?  
**Answer:** Different ports are cross-origin but usually still same-site; testing cross-site SameSite cookies requires different hostnames/sites.

## 18. Key Takeaways

A DOM sink is a place where data enters the DOM and can be interpreted by the browser as structure or behavior. Defense begins with tracing source-to-sink and choosing context-appropriate APIs: use `textContent`/DOM construction for text, parse and allowlist URLs for navigation/resources, avoid code sinks, and use a sanitizer when rich HTML is genuinely required.

Trusted Types helps restrict strings entering sensitive sinks when enforced by CSP; policies must produce values from a sanitizer or trustworthy validation rules. CSP, sanitizers, and Trusted Types are complementary layers alongside safe DOM coding, output encoding, and testing. **No single encoding function or single header can make every DOM sink safe.**

### References

- [OWASP — DOM based XSS Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/DOM_based_XSS_Prevention_Cheat_Sheet.html).
- [OWASP — Cross Site Scripting Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Cross_Site_Scripting_Prevention_Cheat_Sheet.html).
- [MDN — Element.innerHTML](https://developer.mozilla.org/en-US/docs/Web/API/Element/innerHTML).
- [MDN — Trusted Types API](https://developer.mozilla.org/en-US/docs/Web/API/Trusted_Types_API).
- [MDN — Content Security Policy](https://developer.mozilla.org/en-US/docs/Web/HTTP/Guides/CSP).
- [DOMPurify — project documentation](https://github.com/cure53/DOMPurify).
- [W3C — Trusted Types](https://w3c.github.io/trusted-types/dist/spec/).
