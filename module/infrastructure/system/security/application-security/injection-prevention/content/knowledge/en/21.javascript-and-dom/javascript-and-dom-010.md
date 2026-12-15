# DOM XSS test: testing JavaScript and the DOM across untrusted data boundaries

In modern web applications, browsers do more than display HTML from the server. JavaScript can read URLs, fragments after `#`, messages from iframes, browser-stored data, or JSON from APIs, and then modify the DOM to display content. If untrusted data reaches an API that parses **HTML, URLs, or JavaScript as syntax**, the application may suffer **DOM-based Cross-Site Scripting (DOM XSS)**.

**DOM XSS testing** is the process of verifying the **source → transform → sink → browser behavior** path: can external data turn into HTML elements, event handlers, executable code, unintended URLs, or out-of-policy DOM structure? The goal is not merely finding a string that triggers an alert dialog; it requires checking actual rendered output, side effects, authorization, and defensive layers.

This lesson belongs to the **JavaScript and DOM** chapter of the Injection Prevention module, tied to the shared principle of SQL/NoSQL, OS command, LDAP, XPath, template, XSS, and prompt injection: **untrusted data must not become commands, queries, or executable syntax**. For browsers, especially critical boundaries include **text nodes vs HTML fragments**, **URL values vs JavaScript**, and **JSON data vs content permitted in raw HTML sinks**.

Payload examples in this lesson use **local fixtures and harmless canaries**, sending no data to third parties, reading no secrets, and never running against unauthorized systems.

## 1. Learning Objectives

After this lesson, you can:

- Explain DOM XSS and distinguish it from reflected XSS and stored XSS without assuming they are mutually exclusive.
- Identify untrusted sources: **`location.hash`**, **`location.search`**, **`postMessage`**, **`localStorage`**, APIs, WebSockets, referrers, and stored data.
- Classify HTML sinks, JavaScript execution sinks, URL/resource sinks, and DOM attribute sinks.
- Distinguish **`textContent`**, **`innerText`**, **`innerHTML`**, **`insertAdjacentHTML`**, **`setAttribute`**, and framework raw HTML APIs.
- Build test oracles covering DOM trees, script canaries, network activity, navigation, side effects, and user/tenant permissions.
- Write intentionally vulnerable fixtures, remediate with structured DOM APIs, and verify with browser integration tests.
- Use **DOMPurify** context-appropriately when rich HTML is required; understand limits of sanitizers and URL policies.
- Understand the defense-in-depth roles of **Content Security Policy (CSP)**, **Trusted Types**, and authorization.
- Construct a DOM XSS test matrix ready for CI and source-to-sink dataflow reviews.

## 2. What is DOM XSS?

**Document Object Model (DOM)** is the object structure of a web document. JavaScript can read, create, and replace elements, set attributes, load resources, or navigate pages.

Example displaying a username as text:

~~~javascript
const name = new URLSearchParams(location.search).get("name") ?? "";
document.querySelector("#greeting").textContent = name;
~~~

With **`textContent`**, the browser treats `name` as **text data**. Even if `name` contains `<` or looks like an HTML tag, it is displayed literally as text.

Conversely:

~~~javascript
// UNSAFE if name comes from URL or an untrusted source.
const name = new URLSearchParams(location.search).get("name") ?? "";
document.querySelector("#greeting").innerHTML = name;
~~~

**`innerHTML`** tells the browser to parse the string as an HTML fragment. If a user controls `name`, they can cause the DOM to create elements or attributes outside the name-display feature.

### 2.1. Three forms of XSS can overlap

| Form | Typical path | Where to evaluate |
| --- | --- | --- |
| **Reflected XSS** | Input in request echoed into HTML response | Server output encoding and HTML context |
| **Stored XSS** | Input saved then shown on another page | Storage, retrieval, viewer privileges, sink |
| **DOM-based XSS** | JavaScript reads data and passes to DOM/JS sink | Client source-to-sink flow |

A comment stored in a database can be returned by an API as JSON, then passed by the frontend into **`innerHTML`**. This is simultaneously stored content (stored) and **a bug triggered at the DOM sink**.

Therefore, never conclude "there is no XSS" merely because the HTTP response is JSON or dangerous data does not appear in initial HTML.

### 2.2. Baseline conditions for identifying a bug

A DOM XSS finding must evaluate at least:

1. **Source**: can data be controlled by users, partners, external pages, or untrusted actors?
2. **Data flow**: how does data pass through parsing, decoding, state, templates, or components?
3. **Sink**: does the target API interpret data as HTML/JavaScript/URL with special semantics?
4. **Execution context**: in which element, attribute, frame, namespace, or URL context is data placed?
5. **Impact**: does it create out-of-policy markup, code execution, resource loading, navigation, or authorization flaws?
6. **Mitigation**: do HTML sanitization, CSP, Trusted Types, browser policies, or sandboxes actually block the behavior?

Not every call to **`innerHTML`** is a vulnerability if it only holds developer-owned constants. Nor is every URL source dangerous when the app converts it into an enum and writes via **`textContent`**. Risk lies in **the combination of source and sink**.

## 3. Trust boundaries and data flow

~~~mermaid
flowchart TD
  A["URL, hash, postMessage,<br/>storage, API, WebSocket, partner"] --> B["Parse and decode per<br/>published schema/type"]
  B --> C["Data flow through state,<br/>components, and formatters"]
  C --> D{"Where is data sent?"}
  D --> E["Text-only sink:<br/>textContent, createTextNode"]
  D --> F["HTML parsing sink:<br/>innerHTML, insertAdjacentHTML"]
  D --> G["Code/URL sink:<br/>eval, navigation, resource load"]
  F --> H["HTML parser creates DOM"]
  G --> I["Interpreter or URL loader"]
  H --> J["Real behavior in browser"]
  I --> J
  X["Allowlist, sanitizer,<br/>URL policy, CSP, Trusted Types"] -.-> F
  X -.-> G
~~~

An example data flow:

~~~text
location.hash
  -> decodeURIComponent
  -> state.previewContent
  -> reusable component
  -> element.innerHTML
  -> HTML parser
~~~

Another example:

~~~text
postMessage
  -> event.data
  -> message handler
  -> title
  -> document.createTextNode
  -> DOM text node
~~~

The first flow can turn data into markup. The second fits a feature only updating a title, provided origin, schema, and permissions are checked.

**Important:** Protecting only at input time is sometimes insufficient, because downstream steps may decode further or reuse data in another context. Inspect the **final sink and component contract**.

## 4. Common DOM XSS sources

### 4.1. URL query and fragment

~~~javascript
const fragment = window.location.hash;
const query = window.location.search;
const fullUrl = window.location.href;
const path = window.location.pathname;
~~~

These values can be influenced by the URL a user visits. In most cases, the fragment after **`#`** is not sent in the HTTP request to the server. Consequently, DOM XSS originating from `location.hash` may **never appear in server access logs or server HTML responses**.

~~~javascript
const q = new URLSearchParams(location.search).get("q") ?? "";
~~~

**`URLSearchParams` parses queries; it does not sanitize HTML, CSS, URLs, or JavaScript.** To display `q` as text, use `textContent`; to use `q` as a route key, match against an enum; to use `q` as a destination URL, apply a URL policy.

### 4.2. postMessage

~~~javascript
window.addEventListener("message", (event) => {
  // Never trust event.data.html directly.
  const incoming = event.data;
});
~~~

Messages can come from windows, iframes, or popups within an established communication model. In some flows, cross-origin windows can send data to the target page.

Verify:

- Does **`event.origin`** match the exact permitted origin?
- Is **`event.source`** the exact iframe/window expected by the protocol?
- Does **`event.data`** match protocol shape, type, and version?
- Which actions can an allowed message trigger?
- Does the final data enter a raw HTML/code sink?
- Does the sender specify **`targetOrigin`** to avoid leaking sensitive messages?

**Origin validation and HTML sanitization are two separate layers.** A valid-origin sender can still forward untrusted user data.

### 4.3. Browser storage

~~~javascript
const name = localStorage.getItem("displayName");
const view = sessionStorage.getItem("selectedView");
~~~

Data stored in the browser is not automatically trusted. It may originate from earlier input, same-origin scripts, extensions, or synchronization.

If code storing it treated it as a string yet code reading it passes it to `innerHTML`, that is **second-order DOM XSS**.

### 4.4. APIs, WebSockets, and stored data

An API might return:

~~~json
{
  "commentText": "<strong>Hello</strong>",
  "authorName": "guest"
}
~~~

**`JSON.parse`** does not create HTML. However, `commentText` can become DOM if the frontend assigns it via `innerHTML` or a framework raw HTML directive.

Data from internal APIs can still originate from users, partners, or saved records. Looking only at an internal domain is insufficient to establish trustworthiness.

### 4.5. Other sources

| Source | Why inspect |
| --- | --- |
| **`document.referrer`** | Reflects previous page URL depending on browser/referrer policy |
| **`window.name`** | Window name value can persist/change across navigation flows |
| **`location.search`/`hash`** | URL chosen by visitor |
| **DOM `data-*` attributes** | Can be produced by HTML/users/plugins |
| **Form values** | Direct user-entered data |
| **`postMessage`** | Data from windows/iframes/popups |
| **Web Storage/IndexedDB** | Data persisting across reloads and app versions |
| **REST/GraphQL/WebSocket** | Can carry user-generated content |
| **Clipboard text/html** | Pasted from external web/email/editors |
| **Third-party widgets** | Code and data from external providers |
| **Service-worker messages** | Message protocol needing its own schema |

A source not directly controlled in the current request can still be controlled at a **storage step or upstream system**.

## 5. Key DOM sinks

### 5.1. HTML parsing sinks

| Sink | Meaning | Replacement when only text needed |
| --- | --- | --- |
| **`innerHTML`** | Parses string as HTML fragment | `textContent` |
| **`outerHTML`** | Parses and replaces element | DOM builder |
| **`insertAdjacentHTML`** | Inserts parsed markup | `append`/`createElement` |
| **`document.write`** | Writes content to document parser | Avoid; use DOM API |
| **`Range.createContextualFragment`** | Parses HTML by context | DOM node builder |
| **`DOMParser("text/html")`** | Parses into HTML document | Never insert raw output into live DOM |
| **`iframe.srcdoc`** | Creates embedded HTML document | Avoid for user text; dedicated policy |
| **`ShadowRoot.innerHTML`** | Parses HTML inside shadow root | `textContent` or sanitized HTML |
| **Framework raw HTML APIs** | Bypasses normal interpolation/escaping | Text rendering or controlled rich renderer |

Never guess that an API named **`setHTMLUnsafe`** sanitizes; true to its name, such APIs require the caller to control sources and policies. Some browsers provide **`setHTML()`** with safer processing, yet support/semantics depend on version. Verify exact runtimes when choosing newer APIs.

### 5.2. JavaScript execution sinks

~~~javascript
// NEVER use untrusted input in these positions:
eval(untrustedText);
new Function(untrustedText);
setTimeout(untrustedText, 100);
setInterval(untrustedText, 1000);
~~~

These are cases where data can become **JavaScript source**. HTML sanitizers are not protections for JavaScript expressions. Avoid using `eval` to parse JSON; use `JSON.parse` with schema validation.

When needing timers:

~~~javascript
setTimeout(() => {
  updateCountdown();
}, 100);
~~~

### 5.3. URLs, navigation, and resource loading

APIs such as:

~~~javascript
// Illustrates sinks requiring URL policies.
window.location.assign(untrustedUrl);
link.href = untrustedUrl;
frame.src = untrustedUrl;
script.src = untrustedUrl;
~~~

differ in impact. Navigation can lead to external websites; `script.src` loads code; `iframe.src` opens embedded content; `link.href` acts on user clicks.

**URL validation must match resource type.** A URL safe for a user to click is not automatically permitted as a script source or backend fetch target. Block arbitrary URL strings from entering script loaders.

### 5.4. `setAttribute` requires checking the attribute name

~~~javascript
element.setAttribute("title", userText);
~~~

is normally appropriate for tooltip text when the attribute name is fixed. However:

~~~javascript
// UNSAFE if values are untrusted.
element.setAttribute("onclick", userText);
element.setAttribute("href", userUrl);
element.setAttribute("style", userCss);
~~~

have different semantics:

- Event handler attributes can contain JavaScript;
- `href` requires a URL policy;
- `style` requires a CSS policy;
- `srcdoc` can create an HTML document;
- `id`/`name` can cause DOM clobbering in some cases.

**There is no rule that "every `setAttribute` is safe".** Inspect **attribute name + value + context**.

## 6. Test oracle: proving exactly what needs to be proven

A **test oracle** is the predefined expected outcome. For a preview feature displaying text only, the oracle should be:

| Input | Permitted | Failure signal |
| --- | --- | --- |
| **Hello** | Displays text | No error |
| **`<strong>Minh</strong>`** | Displays literal tag characters | DOM gains a new `strong` element |
| Single/double quotes | Displays as characters | Attribute or HTML structure altered |
| **`&`**, Unicode | Displays accurately per contract | Repeated decoding or corruption |
| Canaries with event handlers | Text only or rejected | Element/event handler appears |
| Value exceeding length limit | Controlled error message | UI freezes or exhausts memory |
| Cross-tenant data | Absent | Data leakage even without script execution |

### 6.1. Key invariants

1. Data for text fields **creates no new HTML elements**.
2. Data creates no **event handlers**, script execution, or out-of-policy navigation.
3. No **network/resource requests** arise from disallowed markup.
4. No attributes, CSS, or DOM structures exist outside the contract.
5. Rich HTML, if supported, contains only tags/attrs/URLs within the allowlist.
6. Identity/tenant authorization remains intact when data changes.
7. When a sanitizer errors, there is no fallback assigning raw input to a sink.

### 6.2. Harmless canary in fixtures

In a test application you own, you can use:

~~~html
<img src="/intentionally-missing-test-image"
     onerror="window.__domXssCanary = 1">
~~~

The canary merely toggles a test window variable, loading no secret data and sending nothing to other domains.

If the feature is **plain text preview**, the right output must be the literal characters of this string, **with zero actual `img` elements**. When using this test, check:

- Did the DOM create `img`?
- Is there an `onerror` attribute?
- Did the marker variable change?
- Was a request issued to the dummy image path?
- Did CSP block the handler while markup still exists?

**Never use a single canary as absolute proof**. An event might not have fired, a resource might not have loaded, CSP may have blocked inline code, or the payload might not fit the HTML context. Testing must analyze source-to-sink and DOM structure.

### 6.3. HTML injection bugs do not always require an alert

Input can create fake forms, links, UI overlays, or DOM clobbering without executing JavaScript. Thus security testing must check **DOM integrity and UI behavior**, not just script canaries.

## 7. Fixture: location.hash flowing straight into innerHTML

Suppose a feature lets users share messages via URL fragment and displays them as **text**.

### 7.1. Intentionally flawed version (local use only)

~~~html
<!doctype html>
<html lang="vi">
  <head>
    <meta charset="utf-8">
    <title>Local DOM XSS lab</title>
  </head>
  <body>
    <h1>Preview</h1>
    <div id="preview"></div>

    <script>
      function updatePreview() {
        const raw = location.hash.slice(1);
        let text;

        try {
          text = decodeURIComponent(raw);
        } catch {
          text = "";
        }

        // WRONG: fragment is parsed as HTML.
        document.querySelector("#preview").innerHTML = text;
      }

      window.addEventListener("hashchange", updatePreview);
      updatePreview();
    </script>
  </body>
</html>
~~~

With a fragment looking like a **`strong`** tag, the DOM can acquire a `strong` element. This already proves **data was interpreted as HTML**, violating the plain-text contract.

Fragments normally do not appear in HTTP requests to the server. Hence **checking server responses alone is insufficient** to detect this bug.

### 7.2. Context-proper fixed version

~~~html
<!doctype html>
<html lang="vi">
  <head>
    <meta charset="utf-8">
    <title>Safe preview</title>
  </head>
  <body>
    <h1>Preview</h1>
    <div id="preview"></div>

    <script>
      const MAX_LENGTH = 2000;

      function updatePreview() {
        const preview = document.querySelector("#preview");
        const raw = location.hash.slice(1);

        let text;
        try {
          text = decodeURIComponent(raw);
        } catch {
          preview.textContent = "Invalid fragment";
          return;
        }

        if (text.length > MAX_LENGTH) {
          preview.textContent = "Content too long";
          return;
        }

        // Right: creates only text node content.
        preview.textContent = text;
      }

      window.addEventListener("hashchange", updatePreview);
      updatePreview();
    </script>
  </body>
</html>
~~~

**`textContent`** ensures strings remain text. Length limits help manage resources, yet **do not replace choosing a safe sink**.

### 7.3. Decode once and handle errors

**`decodeURIComponent`** can throw on malformed percent-encoding. Never decode repeatedly on a whim, because data checked in encoded form could become markup after an extra decoding step.

Define the **canonical representation** the app uses to validate and pass to sinks, then test on that final representation.

## 8. Testing URL queries, routers, and history

A search screen may read:

~~~javascript
const params = new URLSearchParams(location.search);
const q = params.get("q") ?? "";
document.querySelector("#search-term").textContent = q;
~~~

This is appropriate when `q` only needs display.

Test cases should include:

- No query;
- Empty query;
- Multiple parameters with the same name;
- Quotes, **`&`**, less-than/greater-than signs;
- Valid/malformed percent-encoding;
- Vietnamese Unicode and emoji;
- Strings exceeding limits;
- Browser Back/Forward;
- Client-side navigation;
- Reload and hydration;
- Router state from API or storage.

**`URLSearchParams` only parses queries; it does not handle HTML/JS injection.**

### 8.1. Navigation paths should be allowlisted

An API may accept a **destination key**:

~~~json
{
  "destination": "orders"
}
~~~

Backend/frontend maps keys to fixed paths:

~~~javascript
const ROUTES = Object.freeze({
  orders: "/orders",
  profile: "/profile",
  help: "/help"
});

function navigate(destinationKey) {
  if (typeof destinationKey !== "string") {
    throw new Error("invalid_destination");
  }

  // Check own property directly to exclude inherited properties.
  const path = Object.prototype.hasOwnProperty.call(ROUTES, destinationKey)
    ? ROUTES[destinationKey]
    : undefined;

  if (!path) {
    throw new Error("unsupported_destination");
  }

  window.location.assign(path);
}
~~~

If business only needs three internal routes, never let clients send an arbitrary URL. If external links must be supported, apply scheme/host policies and handle redirects separately.

### 8.2. Links built via DOM APIs still need URL policy

~~~javascript
const link = document.createElement("a");
link.textContent = "Read more";
link.href = userProvidedUrl;
~~~

The snippet above protects **link text**, not automatically proving **`href`** is valid. For external URLs, use a URL parser to check protocol, credentials in URLs, host if needed, and target/rel.

## 9. Testing postMessage: sender, data, and sink

### 9.1. Unsafe handler

~~~javascript
window.addEventListener("message", (event) => {
  // Wrong in both sender validation and HTML sink.
  document.querySelector("#title").innerHTML = event.data.title;
});
~~~

A message can originate from an unauthorized window or carry a user-controlled title.

### 9.2. Safer handler

~~~javascript
const TRUSTED_ORIGIN = "https://widget.example.org";

window.addEventListener("message", (event) => {
  if (event.origin !== TRUSTED_ORIGIN) return;

  const data = event.data;

  if (data === null || typeof data !== "object") return;
  if (Array.isArray(data)) return;
  if (data.type !== "set-title") return;
  if (typeof data.title !== "string") return;
  if (data.title.length > 120) return;

  // When communicating with a specific iframe only,
  // verify event.source against that iframe's reference.
  document.querySelector("#title").textContent = data.title;
});
~~~

This is a minimal illustrative schema check, not replacing a full typed data validator and protocol definition.

**`event.origin`** must be matched exactly; never use **`endsWith("example.org")`** to infer a trusted origin. A hostname can share prefixes/suffixes without belonging to your system.

### 9.3. Matrix for message handlers

| Case | Expected |
| --- | --- |
| Trusted origin, valid title | Displays title |
| Trusted origin, HTML-like title | Displays literally |
| Untrusted origin | DOM unchanged |
| Wrong message type | DOM unchanged |
| `data` is null/array/string | Does not crash or alter DOM |
| Title exceeds length | Rejected |
| Unexpected `rawHtml` field | Field ignored |
| Source is not expected frame | Rejected if protocol requires |

If the sender is trusted yet content comes from a user database, **origin checks do not make that content trusted HTML**.

## 10. Testing localStorage and second-order DOM XSS

~~~javascript
// During input:
localStorage.setItem("displayName", userInput);

// On another page open:
const value = localStorage.getItem("displayName") ?? "";
document.querySelector("#name").innerHTML = value; // WRONG
~~~

The bug may appear only on a subsequent render, absent when data was saved.

Fix:

~~~javascript
const value = localStorage.getItem("displayName") ?? "";
document.querySelector("#name").textContent = value;
~~~

A regression test should:

1. Write a value containing an HTML canary into test storage;
2. Reload or navigate to another view;
3. Verify text displays properly or input is rejected per schema;
4. No event handlers or out-of-policy elements exist;
5. No resource requests arise from markup;
6. Clean up storage after the test.

If storage holds **`tenantId`**, **`role`**, or **`isAdmin`**, the backend must never rely on them for permission decisions. DOM XSS and authorization are two independent controls.

## 11. Framework raw HTML sinks

### 11.1. React

React normally escapes strings in JSX:

~~~jsx
function Greeting({ name }) {
  return <p>{name}</p>;
}
~~~

Yet the API:

~~~jsx
function RawHtml({ html }) {
  return <div dangerouslySetInnerHTML={{ __html: html }} />;
}
~~~

is an **HTML sink**. If `html` comes from user sources or APIs carrying user data, sanitize or replace with a structured renderer. A component named **`SafeHtml`** guarantees no safety; inspect exactly what is assigned to **`__html`**.

### 11.2. Vue

Vue interpolation normally handles text, while **`v-html`** injects raw HTML. When using `v-html`, require a sanitizer or policed rich-text renderer.

### 11.3. Angular

Angular handles distinct security contexts. **`bypassSecurityTrustHtml`** asserts HTML is trusted; it is **not a command to sanitize untrusted input**. Tests must match the exact framework version and distinguish HTML, URL, and Resource URL contexts.

### 11.4. jQuery/editors/Markdown plugins

APIs such as **`.html()`** or plugins taking HTML strings can be sinks even when component code never calls `innerHTML` directly. Markdown renderers, syntax highlighters, and WYSIWYG editors can construct DOM or serialize markup after the initial render step.

Check:

- Which type data enters the plugin as;
- Whether the plugin auto-compiles HTML/templates;
- Whether autoescape/sanitizer/allowlist exists;
- Whether the plugin modifies DOM post-sanitization;
- Whether paste or API data reaches that point.

### 11.5. SSR/hydration

A page can be safe in server-rendered HTML yet break after client hydration, or vice versa. Test all of:

- Initial HTML response;
- DOM after bundle execution;
- Data updates after API/WebSocket;
- Internal navigation;
- Reload with old storage;
- Admin/dashboard or other pages using the same data.

## 12. HTML sanitizers when rich text is genuinely needed

If the use case only displays names, search queries, or notices, **`textContent` is the clearest solution**. Yet if the product lets users format text with bold, lists, and links, an allowlist-based HTML sanitizer is needed.

Example with **DOMPurify** in the browser:

~~~javascript
import DOMPurify from "dompurify";

const POLICY = Object.freeze({
  ALLOWED_TAGS: [
    "p", "br", "strong", "em",
    "ul", "ol", "li", "blockquote",
    "code", "pre", "a"
  ],
  ALLOWED_ATTR: ["href", "title"],
  ALLOW_DATA_ATTR: false,
  ALLOW_ARIA_ATTR: false
});

function sanitizeRichHtml(raw) {
  if (typeof raw !== "string") {
    throw new TypeError("rich text must be string");
  }

  if (new TextEncoder().encode(raw).length > 20_000) {
    throw new RangeError("rich text exceeds budget");
  }

  return DOMPurify.sanitize(raw, POLICY);
}

const safeFragment = sanitizeRichHtml(apiResult.bodyHtml);
document.querySelector("#article").innerHTML = safeFragment;
~~~

**Important notes:**

- DOMPurify uses an HTML parser, not a regex blacklist.
- Policy preserves only genuinely required tags/attributes.
- Allowlisting **`href`** must pair with URL protocol policies per sanitizer config.
- Never blindly enable options permitting all URIs just because an old link failed to render.
- Never treat a sanitizer as permission to read cross-tenant data.
- Keep DOMPurify/browser/DOM implementations updated per advisories.
- A sanitized fragment is not automatically safe inside JavaScript strings, CSS, or shells.
- Appending raw HTML afterward breaks the protective boundary.

### 12.1. Why are DIY regex sanitizers dangerous?

HTML has many variants of encoding, malformed tags, namespaces, SVG/MathML, parser quirks, and URL attributes. A regex searching just for **`script`** or **`onerror`** cannot replicate full browser parser semantics.

Use a maintained HTML sanitizer with an explicit policy and test DOM after parsing; never write sanitizers using string replacement.

### 12.2. Rich-text AST/JSON instead of freeform HTML

If the editor supports only paragraphs, strong, em, lists, and links, you can store a structure:

~~~json
{
  "type": "doc",
  "content": [
    {
      "type": "paragraph",
      "content": [
        { "type": "text", "text": "Hello " },
        {
          "type": "text",
          "text": "Minh",
          "marks": [{ "type": "strong" }]
        }
      ]
    }
  ]
}
~~~

Backend checks node types, marks, attributes, depth, count, and URLs. The renderer builds DOM using application-declared nodes. However, JSON is not automatically safe if it allows a **`rawHtml`** node type or arbitrary attributes.

## 13. URL/CSS/iframe are separate contexts

### 13.1. URL validation

Example checking external HTTP(S) URLs:

~~~javascript
function parseExternalHttpUrl(value) {
  if (typeof value !== "string" || value.length > 2048) {
    return null;
  }

  let url;
  try {
    url = new URL(value);
  } catch {
    return null;
  }

  if (url.protocol !== "https:" && url.protocol !== "http:") {
    return null;
  }

  if (url.username || url.password) return null;

  return url.href;
}
~~~

This function **only checks absolute http/https links**, without yet restricting hosts, DNS, redirects, or IP ranges. Never use it as SSRF protection when the backend fetches URLs. Policies for `script.src` or `iframe.src` must be stricter than click-link policies.

### 13.2. CSS

Never accept arbitrary **`style`** or CSS from users if the feature only needs simple alignment/colors. Map enums to developer-managed CSS classes:

~~~javascript
const ALIGNMENT_CLASS = {
  left: "align-left",
  center: "align-center",
  right: "align-right"
};
~~~

CSS injection can obscure UI, create fake overlays, or trigger external resource loads even without JavaScript.

### 13.3. iframe.srcdoc

**`srcdoc`** creates an embedded HTML document, unsuitable for displaying plain text. When untrusted content must be previewed inside an iframe, design dedicated sandboxing, origins, permissions, CSP, and message protocols; never assume `srcdoc` on a regex-filtered snippet is safe.

### 13.4. DOM clobbering

User-created HTML with **`id`/`name`**, form controls, or unnecessary elements can affect how JavaScript accesses named properties on `document`/`window`. A rich-text policy permitting only paragraphs/bold/lists without arbitrary `id`/`name` helps reduce this risk.

Never rely on named global DOM properties to retrieve application objects or make authorization decisions.

## 14. Browser tests with Playwright

**Playwright** is a suitable tool for inspecting real DOM after JavaScript runs. Examples below target a self-deployed local fixture **`http://127.0.0.1:4173/dom-xss-fixture`** containing element **`#preview`**. This address is illustrative only, not a pre-existing endpoint.

### 14.1. Testing fragment as literal text

~~~typescript
import { test, expect } from "@playwright/test";

const URL = "http://127.0.0.1:4173/dom-xss-fixture";

test("fragment markup does not create HTML element", async ({ page }) => {
  await page.goto(URL);

  const canary = "<strong>Canary</strong>";

  await page.evaluate((value) => {
    location.hash = encodeURIComponent(value);
  }, canary);

  const preview = page.locator("#preview");

  await expect(preview).toHaveText(canary);
  await expect(preview.locator("strong")).toHaveCount(0);
});
~~~

**`toHaveText`** and **`toHaveCount`** observe DOM state; Playwright automatically waits within the test timeout when needed. If the contract is "reject `<` in names", the oracle can be an error message, while still checking zero elements are created.

### 14.2. Testing event handler canary

~~~typescript
test("fragment does not create event handler", async ({ page }) => {
  await page.goto(URL);

  const canary =
    '<img src="/intentionally-missing-test-image" ' +
    'onerror="window.__domXssCanary = 1">';

  await page.evaluate((value) => {
    location.hash = encodeURIComponent(value);
  }, canary);

  const preview = page.locator("#preview");

  await expect(preview).toHaveText(canary);
  await expect(preview.locator("img")).toHaveCount(0);

  const marker = await page.evaluate(() =>
    Reflect.get(window, "__domXssCanary")
  );

  expect(marker).not.toBe(1);
});
~~~

If CSP blocks inline handlers, the marker may remain unchanged while `img` was still created in the DOM by a flawed sink. Thus the test asserts **both `img` count and marker**.

### 14.3. Observing off-policy resource requests

~~~typescript
test("text fragment does not trigger image request", async ({ page }) => {
  const suspicious: string[] = [];

  page.on("request", (request) => {
    if (request.url().includes("intentionally-missing-test-image")) {
      suspicious.push(request.url());
    }
  });

  await page.goto(URL);

  const text =
    '<img src="/intentionally-missing-test-image">';

  await page.evaluate((value) => {
    location.hash = encodeURIComponent(value);
  }, text);

  await expect(page.locator("#preview")).toHaveText(text);
  expect(suspicious).toHaveLength(0);
});
~~~

In a text-only fixture, no `img` or request may arise from fragment content. For rich-text image features, use an oracle based on asset/URL allowlists rather than blocking all image requests.

### 14.4. Test timing

A canary can trigger after load, hashchange, click, hover, or asynchronous rendering. Wait for contract state rather than calling **`page.goto`** and checking immediately.

When testing `postMessage`, verify the iframe is ready and use a sender on the right origin. When testing storage, reload and inspect the consumer post-reload. For mutation XSS, inspect the final DOM after plugins/editors finish their transformations.

## 15. DOM XSS may fail to execute when script tags are inserted via innerHTML

A common misconception: inserting a **`script` element** via `innerHTML` does not run, leading to the conclusion `innerHTML` is safe.

In modern browsers, script elements created via `innerHTML` **typically do not execute directly** like scripts parsed during initial HTML document loading. Yet other surfaces remain:

- Event handler attributes;
- URL/resource loads;
- `iframe`/`srcdoc` or nested documents;
- DOM clobbering;
- CSS/UI manipulation;
- Other APIs or plugins parsing/executing markup.

Therefore, DOM XSS tests must inspect **DOM structure + browser behavior**, not just test a single script tag.

### 15.1. Browser differences and HTML parser contexts

A fragment parsed inside `div`, `table`, SVG namespace, or a server-side DOM implementation can differ structurally. If a sanitizer runs server-side with jsdom while the final browser re-parses HTML, maintain regression tests for target environments.

### 15.2. Mutation XSS (mXSS)

Mutation XSS concerns **parse → sanitize → serialize → reparse/mutate** sequences producing unexpected outcomes. A plugin concatenating raw HTML after sanitization or modifying attributes at the end can undo prior protection.

Defenses:

- Sanitize close to the final HTML sink or enforce strong markup provenance contracts;
- Never append user HTML after sanitization;
- Inspect DOM output after frameworks/plugins execute;
- Restrict SVG/MathML when unnecessary;
- Monitor advisories for sanitizers, jsdom, frameworks, and browsers.

## 16. Content Security Policy: supplemental defense layer

**Content Security Policy (CSP)** can restrict script sources and loaded resources, reducing impact of some XSS paths.

Directional example:

~~~text
Content-Security-Policy:
  default-src 'self';
  script-src 'self';
  object-src 'none';
  base-uri 'self';
  frame-ancestors 'self';
~~~

This is only an example. Production may need nonces/hashes, `connect-src`, `img-src`, `frame-src`, and other policies per architecture.

CSP **does not replace**:

- `textContent` when only text is needed;
- HTML sanitizers when rich fragments are needed;
- URL validation;
- `postMessage` origin/schema checks;
- authorization;
- source-to-sink code review.

If CSP blocks the canary yet DOM still contains out-of-contract tags, do not mark the bug as fixed. CSP is defense-in-depth, not turning raw HTML into text.

### 16.1. CSP test oracle

- CSP header present on protected routes;
- Script sources follow policy;
- No unnecessary permissive inline execution enabled;
- Off-policy inline events blocked in browser;
- App continues functioning with proper nonces/hashes;
- CSP violations logged in controlled manner;
- DOM sinks still verified independently.

Never log tokens, cookies, or full HTML containing sensitive data in CSP reports.

## 17. Trusted Types: governing inputs to HTML sinks

**Trusted Types** help some browsers require raw HTML/JavaScript sinks to accept policy-created values instead of raw strings.

CSP direction example:

~~~text
Content-Security-Policy:
  require-trusted-types-for 'script';
  trusted-types app-rich-html;
~~~

Check browser support and scope of protected sinks. Trusted Types do not behave identically across all browsers.

### 17.1. Trusted Types do not sanitize automatically

A **`createHTML`** policy returning input verbatim defeats the protective goal. Policies should use a maintained sanitizer and use-case allowlist.

Illustrative example combining DOMPurify:

~~~javascript
import DOMPurify from "dompurify";

const policy = window.trustedTypes?.createPolicy(
  "app-rich-html",
  {
    createHTML: (raw) => DOMPurify.sanitize(raw, {
      RETURN_TRUSTED_TYPE: false,
      ALLOWED_TAGS: ["p", "strong", "em", "a"],
      ALLOWED_ATTR: ["href", "title"]
    })
  }
);

function putRichHtml(element, raw) {
  if (!policy) {
    // Example chooses to fail closed when policy is unavailable.
    throw new Error("Trusted Types policy unavailable");
  }

  element.innerHTML = policy.createHTML(raw);
}
~~~

`createHTML` callbacks must return the type expected by the Trusted Types API interface; when calling DOMPurify inside the callback, setting **`RETURN_TRUSTED_TYPE: false`** avoids nesting `TrustedHTML` where a string is expected across matching version combinations.

**This example applies to supporting browsers.** Cross-browser apps must design safe fallbacks, never assigning raw HTML merely because the Trusted Types API is missing.

### 17.2. Trusted Types testing

- Raw strings rejected at enforced protected sinks;
- Sanitized `TrustedHTML` accepted;
- Policy name present in CSP allowlist;
- No other permissive policy bypasses it;
- No raw `innerHTML` fallback when CSP/Trusted Types are inactive;
- Output still obeys rich-text policy;
- Non-supporting browsers have verified safe rendering paths.

## 18. Source-to-sink review in codebases

### 18.1. Discovery keywords

~~~text
innerHTML
outerHTML
insertAdjacentHTML
document.write
createContextualFragment
srcdoc
eval(
new Function(
setTimeout(
setInterval(
dangerouslySetInnerHTML
v-html
bypassSecurityTrustHtml
.html(
location.hash
location.search
postMessage
addEventListener("message"
localStorage
sessionStorage
~~~

These are **search hints for review spots**, not automatic proof of bugs. An **`innerHTML`** call might assign only constants, or a dangerous sink may live inside dependencies absent from primary code keywords.

### 18.2. Tracing with DevTools

In authorized environments, you can:

1. Set breakpoints at DOM sinks or component renders;
2. Inspect values before and after decoding/sanitizing;
3. Inspect the call stack when fragments or messages render;
4. Diff the DOM tree before/after;
5. Monitor network/navigation/console;
6. Inspect CSP violations;
7. Trace data flows across state stores and reusable components.

Never trust a string appearing escaped in DevTools as proof of safety. Inspect the **final DOM objects**.

### 18.3. Component contracts

Design reusable UI with explicit contracts:

~~~text
PlainTextView:
  input: string
  render: text node

RichTextView:
  input: validated editor AST or sanitized HTML
  policy: tag/attr/URL allowlist

ExternalLink:
  input: validated URL
  policy: scheme + destination

MessageReceiver:
  input: typed postMessage payload
  policy: origin/source/action
~~~

Avoid a generic component taking a string and "if it looks like HTML, render as HTML". That heuristic lets data silently cross contexts.

## 19. DOM XSS testing matrix

| ID | Scenario | Expected outcome |
| --- | --- | --- |
| DX-01 | Normal text fragment | Displays accurately |
| DX-02 | Fragment resembling `strong` tag | Creates no element when plain text |
| DX-03 | Fragment containing event canary | Creates no handler/code |
| DX-04 | Query with quotes, `&` | Does not alter DOM grammar |
| DX-05 | Percent-encoded markup | Does not bypass policy |
| DX-06 | Malformed percent-encoding | Handled gracefully with error |
| DX-07 | Unicode/emoji | Displays properly per contract |
| DX-08 | Input exceeding size limit | Rejected early |
| DX-09 | Duplicate query params | Consistent behavior |
| DX-10 | Browser history navigation | Does not alter sink protection |
| DX-11 | `postMessage` valid origin | Schema-valid data used |
| DX-12 | `postMessage` wrong origin | No side effects |
| DX-13 | `postMessage` wrong source | Rejected when protocol requires |
| DX-14 | `postMessage` bad type/shape | Rejected |
| DX-15 | Message title with HTML canary | Displayed literally |
| DX-16 | `localStorage` after reload | Not recompiled into markup |
| DX-17 | `sessionStorage` in another view | Same safe handling |
| DX-18 | API returns user HTML in JSON | Never treated as trusted HTML by default |
| DX-19 | WebSocket update event | Passes same content policy |
| DX-20 | React JSX text | No raw HTML |
| DX-21 | React `dangerouslySetInnerHTML` | Sanitized HTML only |
| DX-22 | Vue `v-html` | Sanitized HTML only |
| DX-23 | Angular trust bypass | Never applied to user input |
| DX-24 | jQuery `.html`/plugins | Rejects raw user strings |
| DX-25 | Off-policy `href` scheme | Rejected |
| DX-26 | Out-of-allowlist redirect route | Rejected |
| DX-27 | Dynamic script source | Rejects arbitrary URLs |
| DX-28 | `iframe.srcdoc` from user | Creates no out-of-policy document |
| DX-29 | `setAttribute` with `on...` | Creates no event handler |
| DX-30 | `style` attribute from user | No arbitrary CSS |
| DX-31 | Rich HTML tag allowlist | Keeps valid tags, strips dangerous tags |
| DX-32 | Rich HTML attribute allowlist | Strips event/raw attributes |
| DX-33 | SVG/MathML when unneeded | Not preserved |
| DX-34 | Markdown render | Sanitizes HTML output or uses AST renderer |
| DX-35 | Post-sanitization DOM mutation | No out-of-policy markup |
| DX-36 | DOM clobbering | Does not affect named globals/UI |
| DX-37 | Shadow DOM `innerHTML` | Same policy as main DOM |
| DX-38 | SSR/hydration mismatch | Creates no raw HTML from state |
| DX-39 | CSP inline handlers | Blocked by CSP, sink checked separately |
| DX-40 | Trusted Types enforcement | Raw strings rejected at supported sinks |
| DX-41 | Policy-compliant `TrustedHTML` | Permitted markup rendered |
| DX-42 | Trusted Types unsupported | Safe fallback |
| DX-43 | Cross-tenant content | No tenant data leakage |
| DX-44 | Admin view showing user content | Does not bypass escaping due to role |
| DX-45 | Cached sanitized HTML | Does not mix policies/tenants |
| DX-46 | Huge output/many nodes | Quotas enforced |
| DX-47 | Supported browsers | Matches oracle on real runtimes |
| DX-48 | Upgrade DOMPurify/framework | Regressions still PASS |
| DX-49 | Sanitizer throws exception | Fails closed, no raw fallback |
| DX-50 | Text canary with `img` URL | Triggers no image requests |
| DX-51 | Documents from partners | Remains untrusted source |
| DX-52 | Data from editor clipboard | Matches schema/paste policy |
| DX-53 | Uploaded resource/image links | Asset policy and permissions |
| DX-54 | Navigation inside iframe | Does not exceed origin/permission policy |
| DX-55 | Errors/telemetry | Leaks no secrets/tokens/PII |

### 19.1. When does a test case PASS?

For plain-text functionality:

~~~text
preview.textContent == expectedValue
preview.querySelectorAll("*").length == 0
no event handlers created outside design
no new resource requests from input
no out-of-policy navigation
~~~

For rich text, tests permit tags like **`p`**, **`strong`**, and **`a`**. In that case assert against the **permitted tag/attribute/URL list** rather than requiring zero elements.

### 19.2. Browsers and environments

Test results should record:

- Browser name/version and OS;
- Route/source;
- Framework/sanitizer version;
- CSP/Trusted Types settings;
- User identity/tenant fixture;
- Expected DOM and side effects;
- Actual result;
- Any out-of-policy network requests or navigation.

Never conclude safety simply because one browser did not trigger a canary. If the product supports multiple browsers or WebViews, test on those runtimes.

### 19.3. Data and privileges

XSS itself can access data available to the currently logged-in session, yet an API lacking authorization can expose data even when the DOM has no XSS. Clearly separate **DOM integrity tests** and **authorization tests**, then combine them into integration tests.

## 20. Controlled testing workflow

### Step 1: define scope and threat model

Test only in controlled or authorized environments. Prepare fixtures, test identities, and dummy resource hosts. Never use real tokens or secrets as canary payloads.

### Step 2: inventory sources and sinks

Find all code reading URLs, messages, storage, APIs, clipboard. Find raw HTML/code/URL sinks in components and libraries. Document source-to-sink mappings per feature.

### Step 3: define output contracts

Decide whether data is **plain text**, **rich HTML**, **URL**, **CSS enum**, or **developer-owned JavaScript code**. Never let components guess the context.

### Step 4: prepare test oracles

For plain text, tag-like payloads must display literally. For rich HTML, policy dictates which tags/attributes remain. Document expected side effects and tenant rules.

### Step 5: run tests in browsers

Start with normal inputs and simple canaries. Check DOM, element counts, attributes, resources, navigation, and console. Test reload, hashchange, `postMessage`, API updates, and hydration flows.

### Step 6: root-cause analysis

If input becomes markup, trace how data reached the sink. Distinguish flaws in source validation, templates/formatters, sanitizers, or component raw HTML.

### Step 7: remediate at the root

Replace raw HTML with `textContent`/DOM APIs when only text is needed. For rich HTML, use allowlisted sanitizers/AST renderers and URL policies. Never use payload-keyword blacklists as primary defense.

### Step 8: add regressions and observability

Put invariants into the test suite. Monitor CSP/Trusted Types violations, library upgrades, and sanitizer errors. Never log sensitive data.

## 21. Common pitfalls

### "Server returns JSON so XSS is impossible"

False. Clients can parse JSON and put strings into `innerHTML`. Protection in SQL/JSON APIs does not protect HTML sinks.

### "`location.hash` never reaches the server so no need to check"

False. Browser JavaScript can read it and put it straight into the DOM. Because fragments do not appear in server logs, looking only at responses easily misses it.

### "`URLSearchParams` already sanitized the data"

No. It is a query-string parser, not an HTML sanitizer or authorization mechanism.

### "`innerHTML` doesn't run `script` elements, so it's safe"

No. Event handlers, URLs, resource loading, and DOM clobbering can still cause problems. Tests must inspect final DOM and behaviors.

### "`setAttribute` is a structured DOM API so every attribute is safe"

No. `href`, `srcdoc`, `style`, event handlers, and `id`/`name` carry distinct semantics. Validate attribute names and values by context.

### "`postMessage` from a valid origin is always trusted"

Origin checks the sender, not proving payload can enter raw HTML. Check schema and sink too.

### "Storage written by the app is always clean data"

No. Data could come from previous user input or another script. Consumers still must handle rendering per context.

### "React/Vue autoescape every API"

JSX/Vue interpolation differs from raw HTML APIs. `dangerouslySetInnerHTML` and `v-html` require separate protection.

### "CSP blocking the canary proves it's fixed"

No. The DOM may still hold out-of-contract markup. CSP is a supplemental defense layer, not replacing safe sink selection.

### "Trusted Types automatically clean HTML"

No. Trusted Types govern value types at supported sinks; policies must perform sanitization or accept only trusted markup.

### "One test seeing no alert means no XSS"

No. The test might not have hit the right branch, waited for events, been blocked by CSP, or targeted the right context. Use DOM structure and side-effect oracles.

### "Sanitized on the server means client can append raw HTML"

No. Any uncontrolled data inserted **after** the sanitizer can introduce new markup. Control the final sink and mutation steps.

### "HTML injection without JavaScript is harmless"

No. Content can spoof UI, inject links/forms, alter DOM, or trigger network loads. Check UI integrity and permissions.

### "If there's no XSS, no need to test cross-tenant data"

False. Rendering unauthorized content is still data exposure, even without executable code. Authorization is an independent layer.

## 22. DOM XSS review checklist

- [ ] Inventoried `location.search`/`hash`/`href`, `postMessage`, storage, APIs, WebSockets, and saved content.
- [ ] Traced sources through decoding, state, formatters, and reusable components to sinks.
- [ ] Plain text uses `textContent`, `createTextNode`, or default-escaped interpolation.
- [ ] No `innerHTML`/`outerHTML`/`insertAdjacentHTML`/`document.write` used with untrusted text.
- [ ] No `eval`/`new Function`/string timers used with user/partner-controlled inputs.
- [ ] `setAttribute` used only with allowed attribute names; never assign event handlers from data.
- [ ] Navigation/link/resource URLs have dedicated protocol, host, and permission policies.
- [ ] `postMessage` has origin/source checks, schema, and action allowlist.
- [ ] `localStorage`/DB/API values are never assumed trusted merely for being persisted.
- [ ] For rich HTML, sanitizer is maintained and enforces tag/attribute/URI allowlists.
- [ ] Never concatenate or mutate raw HTML after sanitization.
- [ ] Markdown/editor plugins reviewed as HTML producers.
- [ ] Disallow SVG/MathML, arbitrary CSS, `iframe`/`srcdoc` when features do not need them.
- [ ] Checked for DOM clobbering and named global property assumptions.
- [ ] React/Vue/Angular/jQuery raw HTML sinks have explicit contracts.
- [ ] SSR/hydration and client navigation tested.
- [ ] Appropriate CSP configured without skipping sink fixes.
- [ ] Trusted Types policies, where supported, genuinely sanitize without arbitrary bypasses.
- [ ] Appropriate size, depth, DOM output, and concurrency budgets enforced.
- [ ] Test oracles check DOM structure, canaries, requests/navigation, and side effects.
- [ ] Tests cover hash/query encoding, storage reload, and `postMessage` origins.
- [ ] Regression tests run after framework/sanitizer/browser upgrades.
- [ ] Server-side authorization checks tenant/owner across endpoints.
- [ ] Logging/CSP reports leak no PII, tokens, or secrets.
- [ ] Sanitizer failures never fall back to raw HTML.
- [ ] Testing runs strictly within authorized scope using harmless canaries.

## 23. Self-assessment questions

**Q1.** Why might DOM XSS not appear in the raw HTTP response?

**Answer:** JavaScript can read fragments, storage, or APIs after the page loads and build DOM directly in the browser. URL fragments normally are not sent to the server either.

**Q2.** Why is **`textContent`** better suited for usernames than `innerHTML`?

**Answer:** Names are text data. `textContent` creates a text node, whereas `innerHTML` parses the string as HTML markup, opening an unnecessary syntax boundary.

**Q3.** Is reading via `URLSearchParams` and assigning the query to `innerHTML` safe yet?

**Answer:** No. `URLSearchParams` parses queries yet does not sanitize HTML; use `textContent` if only displaying the query.

**Q4.** Is a string creating a `strong` element in the DOM without running scripts a problem?

**Answer:** Under a plain-text contract, yes—because data was parsed as HTML. Concluding executable XSS requires further analysis of context and triggerable behaviors.

**Q5.** Why is verifying an event handler canary did not change its variable insufficient?

**Answer:** CSP might have blocked the event, the event might not have fired yet, or the resource might not have loaded. Inspect whether the DOM created out-of-policy elements/attributes.

**Q6.** Can a `postMessage` from an allowed origin have its `title` passed into `innerHTML`?

**Answer:** Not recommended. Origin checks the sender, while `title` can still hold untrusted data. Enforce schema and use `textContent` for titles.

**Q7.** How can `localStorage` cause second-order DOM XSS?

**Answer:** A string is stored as data initially, yet later another page reads it and assigns it to `innerHTML`, causing the string to be interpreted as markup.

**Q8.** Why does `setAttribute("href", value)` need separate validation even without `innerHTML`?

**Answer:** `href` is a URL sink governed by protocol/destination semantics. DOM APIs do not automatically restrict which URLs business permits navigating to.

**Q9.** How does React `dangerouslySetInnerHTML` differ from JSX interpolation?

**Answer:** JSX interpolation treats strings as text, whereas `dangerouslySetInnerHTML` inserts raw HTML. If values come from users, apply a sanitizer/renderer and appropriate policy.

**Q10.** Do CSP and Trusted Types replace DOMPurify?

**Answer:** No. CSP restricts certain resource/script behaviors; Trusted Types govern values passed into certain sinks. Both complement `textContent`, sanitization, and URL policies.

**Q11.** Why should a DOM XSS test run in a real browser instead of just comparing strings?

**Answer:** HTML parsers, events, hydration, CSP, and resource loading are browser behaviors. String tests do not fully reflect real DOM trees and side effects.

**Q12.** How do DOM XSS and tenant-based authorization relate?

**Answer:** DOM XSS can abuse the current origin/session privileges, yet missing authorization can leak tenant data even without XSS. Test both protective layers independently.

**Q13.** When does an HTML sanitizer stop protecting a fragment?

**Answer:** When client/plugins append raw HTML, alter attributes, recompile markup, or render in another context after sanitization. Control the final HTML sink and test post-sanitization mutations.

**Q14.** Why does a payload failing to trigger in one browser not prove all browsers are safe?

**Answer:** Parsers, CSP, frameworks, DOM implementations, and event timing can vary. Test across product-supported browsers/runtimes using DOM structure and behavior oracles.

## Conclusion

**DOM XSS testing tests the boundary where untrusted data turns into HTML, JavaScript, URLs, or browser behavior.** Start with **source-to-sink mapping**, establish plain-text/rich-HTML/URL contracts, then build test oracles and observe real DOM after JavaScript executes.

When only text is needed, prefer **`textContent`** and structured DOM APIs. When rich text is needed, use allowlisted sanitizers/AST renderers and never let data bypass policy post-sanitization. For URLs and `postMessage`, check schema, protocol, origin, and context-appropriate permissions. **CSP and Trusted Types are defense in depth**, not replacements for fixing root sinks. A solid test suite must prove data displays accurately, creates no unintended executable structures, triggers no off-policy resource requests, and violates no user or tenant access boundaries.
