# DOM Source — Identifying Data Sources Entering Browser-Side Applications

> **Chapter:** DOM security  
> **Objective:** Identify data sources in the browser environment, understand which data can be controlled by users or external websites, trace data through processing steps, and evaluate it before it reaches a DOM sink or sensitive API. This lesson focuses on accurately identifying sources to detect and defend against DOM XSS.

## 1. What Is a DOM Source?

In DOM security analysis, a **source** is a point where data enters the page's JavaScript processing flow. Data can come from the URL, cross-window messages, browser storage, the existing DOM, forms, APIs, or another component of the application.

Example:

```js
const params = new URLSearchParams(location.search);
const displayName = params.get("name");
```

Here, `location.search` is a source. The `name` value is chosen by whoever sends the URL, so it must be treated as untrusted data until the application establishes safe usage rules.

A source **is not a vulnerability by itself**. A source becomes part of an attack path when controllable data reaches a dangerous operation without proper handling. Example:

```js
const name = new URLSearchParams(location.search).get("name") ?? "";
document.querySelector("#welcome").textContent = name;
```

This snippet reads a source but displays the data as text. If `textContent` is replaced with `innerHTML`, the browser parses the data as markup and can create DOM XSS.

When reviewing code, ask three questions:

1. Where does the data originate and who can influence it?
2. Through which components is the data transformed, stored, or passed?
3. In which sink is it used, and with what semantics?

## 2. Source, Transform, and Sink in a Data Flow

A DOM XSS flow is typically analyzed using this model:

```mermaid
flowchart LR
  A["Source: URL / message / storage / DOM / API"] --> B["Transform: parse / decode / concatenate / map"]
  B --> C{"Appropriate validation and policy?"}
  C -->|No| D["Dangerous sink"]
  C -->|Yes| E["Sink suited to the data"]
  D --> F["Can cause DOM XSS or unintended behavior"]
  E --> G["Data is used with proper semantics"]
```

**Source** indicates where data enters. **Transform** indicates what the code does with the data. **Sink** is where the data is consumed: an HTML parser, JavaScript execution, URL navigation, CSS, form submission, or another API.

Example of a path:

```js
const value = new URLSearchParams(location.search).get("q");
const decoded = decodeURIComponent(value ?? "");
const html = "<p>Result: " + decoded + "</p>";
document.querySelector("#result").innerHTML = html;
```

Here:

- The source is the query parameter `q`.
- The transform is decoding and string concatenation.
- The sink is `innerHTML`.

`decodeURIComponent` does not make data safe. Because `URLSearchParams` already decodes percent-encoding when retrieving the value, decoding a second time can also reveal syntax characters that an earlier check did not see.

Not every source can be exploited remotely. Some sources require user interaction, an extension, a compromised same-origin page, or previously stored data. Determine the **realistic control model** rather than blindly flagging every data-reading API as a vulnerability.

## 3. URL Sources: location, query, fragment, and pathname

URLs are a major source category because users or other websites can craft links containing arbitrary data.

| Source | Returned Data | Security Characteristics |
| --- | --- | --- |
| `location.href` | Full URL of the current document | Can contain scheme, host, path, query, and fragment |
| `location.search` | Query string, typically starting with `?` | Parameters can be chosen by the link sender |
| `location.hash` | Fragment, typically starting with `#` | Not sent in standard HTTP requests, but readable by JavaScript |
| `location.pathname` | Document path | Can contain user-controlled segments if the server routes by path |
| `location.host` / `hostname` | Current host and hostname | Do not use as verified identity without proper parsing and validation |
| `document.URL` / `document.documentURI` | Document URL | Must be treated as input when used to generate content or navigate |

Example of reading a query:

```js
const params = new URLSearchParams(window.location.search);
const searchTerm = params.get("q") ?? "";
const page = params.get("page") ?? "1";
```

`URLSearchParams` parses the query according to URL rules, but it does not validate business-logic correctness. If `page` must be a positive integer, parse and check its value range. If `q` is only for display, pass it to a text sink; if used to build another URL, validate the URL against the destination policy.

### Fragments Do Not Reach the Server, Yet Are Still Sources

Example:

```text
https://app.example.test/search#<strong>hello</strong>
```

Fragments are typically not sent in HTTP requests to the server. However, JavaScript on the page can read `location.hash` and process it. Therefore, data in the fragment can still cause DOM XSS if passed to a dangerous sink.

Fragments are commonly used for tabs, filters, element anchors, or client-side routing. Never assume “the server does not receive it” means “there is no risk.”

### Do Not Decode URLs Multiple Times

`URLSearchParams` already decodes query values according to its rules. Calling `decodeURIComponent` again without reason can cause double-decoding:

```js
const value = new URLSearchParams(location.search).get("q") ?? "";

// Do not automatically decode a second time.
renderSearchText(value);
```

Only perform additional decoding when the data protocol explicitly specifies another encoding layer and the application applies corresponding validation. Each decode pass can expose characters meaningful to a downstream parser.

## 4. Referrer and Navigation Information

`document.referrer` provides the URL of the document that navigated the user to the current page, if the browser sends that information under the Referrer Policy and navigation context.

Example:

```js
const sourcePage = document.referrer;
document.querySelector("#came-from").textContent = sourcePage;
```

The referrer may be stripped down to the origin, omitted completely, or altered by security policies. When present, it can still contain data controlled by the previous website. Do not use referrer as proof of user authentication, authorization, or partner identity.

When request origin checks are needed for CSRF, the server should use `Origin` and/or `Referer` headers per endpoint policy, combined with tokens and authorization. Client-side `document.referrer` does not replace server-side checks.

## 5. postMessage: Sources from Cross-Origin Windows and Iframes

`window.postMessage` allows browsing contexts to exchange data across origin boundaries. Data received in the `message` event is a source:

```js
window.addEventListener("message", (event) => {
  const message = event.data;
  // message is input data and must be validated before use.
});
```

Not every message originates from the window the application expects. Verify:

- Does `event.origin` match an explicit, allowed origin?
- Is `event.source` the expected window/iframe?
- Does `event.data` match the expected type, structure, length, and business values?
- Is the message type in the list of actions supported by the application?

Example:

```js
const partnerOrigin = "https://widget.partner.example";
const partnerFrame = document.querySelector("#partner-frame");

window.addEventListener("message", (event) => {
  if (event.origin !== partnerOrigin) return;
  if (event.source !== partnerFrame.contentWindow) return;

  const data = event.data;
  if (!data || typeof data !== "object") return;
  if (data.type !== "DISPLAY_STATUS") return;
  if (typeof data.value !== "string") return;
  if (data.value.length > 100) return;

  document.querySelector("#partner-status").textContent = data.value;
});
```

Checking the origin does not turn the message into safe HTML. An authorized partner application can still send buggy, malformed, or compromised data. Treat the message as data and pass it into an appropriate sink.

### Beware of Opaque Origins

Some sandboxed documents or special URLs have an opaque origin. In that case, `event.origin` can be the string `"null"`. Do not accept every message with origin `null` as a trusted group: many unrelated documents can also have an opaque origin. If communicating with an opaque iframe is necessary, design a dedicated source and data verification protocol for that scenario; do not rely solely on the origin string.

## 6. Browser Storage: Data Persisting Across Executions

Common storage APIs are also sources:

| Source | Lifecycle | Things to Note |
| --- | --- | --- |
| `localStorage` | Usually persists across browser sessions | Users, extensions, or same-origin XSS can modify it |
| `sessionStorage` | Tied to the browsing context/tab and tab session lifecycle | Old data may no longer be valid for the current session |
| IndexedDB | Structured storage, potentially long-lived | Data may have been created by an older app version or user content |
| Cache API | Stores responses/resources | Cached responses are not guaranteed to be fresh or authenticated |
| Cookie | Sent by the browser per cookie policy | Cookie contents may be set by server or client; do not read cookies as trusted data without verification |

Example:

```js
const raw = localStorage.getItem("profile");
let profile;

try {
  profile = raw ? JSON.parse(raw) : null;
} catch {
  profile = null;
}
```

`JSON.parse` only checks JSON syntax. After parsing, the application still needs schema validation, permission checks, and sink-appropriate data handling. Never trust a `role` or `isAdmin` field in storage to make access-control decisions.

### The storage Event Is Also a Data Source

The `storage` event fires in other browsing contexts when storage changes. Data in `event.key`, `event.newValue`, and `event.oldValue` must be validated just like data read directly from storage:

```js
window.addEventListener("storage", (event) => {
  if (event.key !== "ui-preference") return;
  const value = event.newValue;
  if (value !== "compact" && value !== "comfortable") return;
  applyLayout(value);
});
```

Do not use storage data to grant permissions, confirm transactions, or restore user identity without server-side verification.

## 7. Existing DOM: Attributes, dataset, Forms, and Text

Data inside the DOM can also be a source. Example:

```html
<div id="profile" data-display-name="User-supplied name"></div>
<input id="search" value="Entered keyword">
```

JavaScript can read:

```js
const profile = document.querySelector("#profile");
const displayName = profile.dataset.displayName;
const searchValue = document.querySelector("#search").value;
```

These values are not automatically trustworthy. They may have been rendered by the server, a CMS, user-generated data, another script, or modified via DevTools. `dataset` is only a way to access `data-*` attributes; it is not a sanitizer.

Common DOM sources:

- `element.value` of input, textarea, and select elements.
- `element.getAttribute(...)` and `element.dataset`.
- `element.textContent` or `innerText` of nodes holding external content.
- `id`, `name`, and named properties that can affect how code looks up DOM elements.
- `document.forms`, `form.elements`, and upload data such as file names.

Even `textContent`, when used as a source, can contain untrusted data. `textContent` is a safe sink for displaying text inside normal elements, but reading from it does not make the data “cleaned” for every other sink.

### DOM Clobbering and id/name

HTML can create named properties on certain DOM objects. If code relies on globals or window properties named via `id`/`name`, untrusted markup can cause the code to retrieve the wrong object.

Avoid:

```js
// Do not rely on named globals created by id/name in markup.
const config = window.config;
```

Prefer explicit lexical/module variables and specific selectors:

```js
const configElement = document.querySelector("[data-app-config]");
const configText = configElement?.textContent ?? "";
```

Then parse and validate the schema. Never use DOM names controlled by external data as verified configuration.

## 8. Form Input, Files, Clipboard, and User Interactions

Form input is a direct source because users can enter arbitrary data:

```js
const email = document.querySelector("#email").value;
const comment = document.querySelector("#comment").value;
```

Validate according to business requirements, and the server must still re-validate. Client-side checks mainly improve UX and reduce errors; they are not a security boundary because requests can be sent outside the UI.

Other sources:

- `File.name`: file name set by the user or source system; do not use as a trusted path.
- Clipboard and paste: content may contain text, URLs, or markup from another application.
- Drag-and-drop: `DataTransfer` can contain data from external websites or applications.
- Device inputs: QR codes, cameras, or peripherals can provide data requiring parsing.

If clipboard data or a file name is inserted into the DOM, it still must be handled according to the sink. If a file name is used to build a storage path on the server, normalize it and generate a safe storage name server-side; do not rely on the client-side file name.

## 9. API and Server Data Is Not Safe by Default

A common misconception is that server responses are always trustworthy because they come from the application's domain. APIs can return data entered by other users, partner data, CMS content, legacy records, or data modified by lower-privileged accounts.

Example:

```js
const response = await fetch("/api/comments");
const comments = await response.json();

for (const comment of comments) {
  const item = document.createElement("li");
  item.textContent = comment.body;
  document.querySelector("#comments").append(item);
}
```

In this example, the comment body is still treated as untrusted data, yet it is passed to a text sink. If replaced with `item.innerHTML = comment.body`, user-generated data can become DOM XSS.

When receiving responses:

1. Check HTTP status and content type per protocol.
2. Parse data with error handling.
3. Validate schema, types, lengths, and business values.
4. Enforce authorization on the server; do not rely on role/permission fields received and stored by the client.
5. Pass data into the DOM or APIs with proper semantics.

HTTPS protects confidentiality and integrity in transit to an authenticated server; it does not prove that every data field in the response is safe to parse as HTML or code.

## 10. window.name, opener, and Browsing Context

`window.name` is a value attached to a browsing context and can be used to pass data across navigations in some flows. Partitioning and reset behaviors have changed across browsers and versions, so do not rely on assumptions that this value is always cleared or always shared.

If the application reads `window.name`:

```js
const contextData = window.name;
```

treat it as untrusted data and validate its structure before use. Do not store login tokens or long-lived secrets in `window.name`.

Similarly, `window.opener` and messages from opened windows must be evaluated across origin boundaries. When opening external links with `target="_blank"`, use `rel="noopener noreferrer"` as appropriate to reduce window control relationships. If the application intentionally uses opener/postMessage, verify origin, source, and message schema.

## 11. Sources Have Different Trust Levels

Not all sources are alike. When threat modeling, explicitly document who can control them and how:

| Source | Who Can Influence It? | Initial Trust Level |
| --- | --- | --- |
| Query/fragment | URL sender, user, navigating page | Untrusted |
| Form input/file name | Current user | Untrusted |
| postMessage | Sending window/iframe | Untrusted until origin, source, and schema are verified |
| localStorage/IndexedDB | Same-origin scripts, user, extensions, old session data | Untrusted |
| DOM data attributes | Server templates, CMS, users, or other scripts | Depends on creation source; usually requires verification |
| API response | Server, user/partner data stored by server | Verify schema; text content remains untrusted for HTML |
| document.referrer | Previous page and browser policy | Do not use for authentication |
| window.name | Browsing context and navigation flows | Untrusted |

“Untrusted” does not mean the data is definitely malicious. It means the code must not assume the data satisfies sink rules or business permissions without verification.

## 12. Canonicalization and Validation at the Source

A source can have multiple representations: percent-encoding, Unicode, uppercase/lowercase, delimiters, or differing data types. The application must normalize according to the protocol before applying an allowlist.

Example validating a tab:

```js
const params = new URLSearchParams(location.search);
const requestedTab = params.get("tab");
const allowedTabs = new Set(["overview", "orders", "settings"]);

const activeTab = allowedTabs.has(requestedTab)
  ? requestedTab
  : "overview";

showTab(activeTab);
```

Example validating a destination URL:

```js
function parseAllowedDestination(rawValue) {
  const url = new URL(rawValue, location.origin);
  const allowedOrigins = new Set([
    location.origin,
    "https://help.example.com",
  ]);

  if (url.protocol !== "https:") {
    throw new Error("Disallowed scheme");
  }
  if (!allowedOrigins.has(url.origin)) {
    throw new Error("Disallowed origin");
  }
  if (url.username || url.password) {
    throw new Error("Userinfo in URL is not accepted");
  }

  return url;
}
```

Validation must be purpose-driven:

- Enum: exact allowlist.
- Number: parse into a number, verify integer/range.
- Boolean: accept only defined representations; do not rely on string truthiness.
- URL: parse using the URL API, validate scheme/origin/port/path per business rules.
- Message: validate origin/source/schema/type/size.
- JSON/storage: parse with error handling and validate schema.

Validation at the source eliminates invalid business data, yet **does not replace output encoding or choosing a safe sink**. A valid display name must still be rendered as text, not HTML.

## 13. Do Not Confuse Sources with Sinks

In code review, APIs can appear in either role depending on the flow:

| API/Property | Common Role | Notes |
| --- | --- | --- |
| `location.search` | Source | Data from URL |
| `location.hash` | Source | Fragment data |
| `event.data` | Source | `postMessage` payload |
| `localStorage.getItem` | Source | Stored data |
| `element.value` | Source | Form value |
| `element.dataset` | Source | Data attribute value |
| `innerHTML` | Sink | Parses string as HTML |
| `outerHTML` | Sink | Parses and replaces node |
| `insertAdjacentHTML` | Sink | Parses HTML and inserts |
| `textContent` | Usually a safe text sink | Does not parse as HTML in ordinary elements |
| `element.href` | Sink/navigation target | Must validate URL before assignment |
| `setAttribute` | Attribute-dependent | Attribute name and semantics determine risk |
| `eval` / `Function` | Code execution sink | Do not use untrusted data |

A variable can be both the output of an earlier step and the source for a later step. For example, data read from an API is written to localStorage, then read back on a subsequent page load. Trace **data provenance** across write/read cycles, not just variable names.

## 14. Methodology for Reviewing Sources in a Codebase

A practical process:

1. **Locate source APIs.** Search for `location.`, `document.referrer`, `postMessage`, `localStorage`, `sessionStorage`, `indexedDB`, `window.name`, `.value`, `dataset`, and response parsing.
2. **Document where data enters.** For each source, record who controls it, whether login is required, how long the data persists, and whether it can be modified client-side.
3. **Trace transforms.** Find decoding, parsing, concatenation, templates, mapping, storage, and event handlers.
4. **Locate sinks.** Inspect HTML parsers, JS execution, URL attributes, CSS, navigation, and state-changing APIs.
5. **Evaluate context.** The same data may be safe when displayed as text yet dangerous when used as HTML or a URL.
6. **Check trust boundaries.** Verify origin, source window, session, API permissions, and server authorization where relevant.
7. **Fix in the right place.** Choose safe sinks first; validate per business rules; sanitizers, Trusted Types, and CSP are additional layers when needed.

Do not just search for the string `innerHTML` and conclude you have found all DOM XSS. Wrappers, framework bindings, third-party libraries, and indirect flows can obscure sources or sinks.

## 15. Practice: Tracing DOM Sources with DevTools

Perform this on a lab page you control. Use harmless display data; no JavaScript execution payload is needed.

### Step 1 — Create the Test Page

```html
<!doctype html>
<html lang="en">
  <meta charset="utf-8">
  <title>DOM source lab</title>
  <h1 id="welcome"></h1>
  <pre id="debug"></pre>
  <script>
    const params = new URLSearchParams(location.search);
    const query = params.get("q") ?? "";
    const fragment = location.hash.slice(1);

    document.querySelector("#welcome").textContent = query;
    document.querySelector("#debug").textContent = JSON.stringify({
      search: location.search,
      query,
      fragment,
      referrer: document.referrer,
    }, null, 2);
  </script>
</html>
```

Open the page with a query and fragment containing special but harmless characters, for example:

```text
?q=DOM%20source%20test#tab=profile
```

Observe that both the query and fragment are readable by JavaScript, yet the fragment is not included in normal HTTP requests to the server.

### Step 2 — Set Breakpoints at Sources

In DevTools → Sources:

1. Set a breakpoint on the line reading `location.search`.
2. Reload the page with a different query.
3. Inspect the `params` value and the result of `params.get("q")`.
4. Set a breakpoint on the line reading `location.hash` and compare.

### Step 3 — Inspect Storage and Messages

In the Console, create a test value in storage and read it back:

```js
localStorage.setItem("demo", JSON.stringify({ label: "Storage test" }));
const value = JSON.parse(localStorage.getItem("demo") ?? "null");
console.log(value);
```

Try modifying the value in Application → Local Storage and reloading. This demonstrates that storage data can change independently of the current code.

If the page has a lab iframe, send a structured message and inspect `event.origin`, `event.source`, and `event.data`. Do not use `"*"` as targetOrigin when sending sensitive data.

### Step 4 — Trace Source to Sink

Search the code for sink APIs such as:

```text
innerHTML
outerHTML
insertAdjacentHTML
document.write
srcdoc
eval
new Function
setTimeout("...")
setInterval("...")
href / src / action
```

For each flow, record the source, transform, and sink. If the goal is only to display text, switch to `textContent` or structured DOM APIs. If the goal is a URL, parse and allowlist the URL; if the goal is rich HTML, use a maintained sanitizer and an appropriate policy.

### Step 5 — Record Findings

| Field | What to Record |
| --- | --- |
| Source | API/property and code location |
| Controller | User, external page, server, extension, or same-origin script |
| Transform | Decode, parse, concat, storage, or mapping |
| Sink | HTML, JS, URL, CSS, navigation, or API |
| Validation | Schema, enum, URL policy, origin/source check |
| Remediation | Safe sink, output encoding, sanitizer, CSP, Trusted Types, or server check |
| Result | Data displays with proper semantics and creates no unintended markup/actions |

## 16. Common Misconceptions

| Misconception | Accurate Understanding |
| --- | --- |
| “A source is a vulnerability.” | A source is only where data enters; controllability and the final sink must be analyzed. |
| “Fragments are not sent to the server, so they are safe.” | JavaScript can still read `location.hash` and pass it into a sink. |
| “URLSearchParams sanitizes data.” | It parses the query; it does not validate business logic or encode for HTML. |
| “Data from our own API is always trustworthy.” | APIs may return content controlled by users or partners. |
| “JSON.parse makes data safe.” | It only parses JSON syntax; schema and semantics still require validation. |
| “postMessage from a partner origin is safe.” | You must check source, schema, and handle the payload according to the sink. |
| “localStorage belongs to the origin, so it cannot be modified.” | Same-origin scripts, extensions, or the user can alter the data. |
| “textContent always cleans data.” | It is an appropriate sink for displaying text; data read back from it may still be unsafe for other sinks. |
| “Searching only for innerHTML finds all DOM XSS.” | There are many sinks, wrappers, framework bindings, and indirect data paths. |

## 17. Self-Check Questions

1. What is a DOM source and why is a source not a vulnerability by itself?
2. Distinguish source, transform, and sink using an example that reads data from a query.
3. Why is `location.hash` still a source even though it is not sent in HTTP requests?
4. What does URLSearchParams solve and what does it not solve?
5. Why is `document.referrer` not proof of authentication?
6. When receiving `postMessage`, which properties must be checked before using the data?
7. Why do data in localStorage and API responses still require validation?
8. How can DOM clobbering affect code that relies on `id`/`name`?
9. Why does validation at the source not replace choosing a safe sink?
10. How do you trace an indirect source that was stored in storage and used on a subsequent page load?

**Key takeaway:** A DOM source is where data enters a page's JavaScript: URL, referrer, messages, storage, DOM, forms, or APIs. A source becomes part of a vulnerability only when controllable data reaches an unsafe sink. Identify who controls the data, trace provenance across parsing/transform/storage steps, validate against business rules, and choose semantically appropriate sinks. For HTML, prefer text APIs or sanitizers; for URLs, parse and allowlist; for messages, verify origin/source/schema; and always keep authorization on the server.
