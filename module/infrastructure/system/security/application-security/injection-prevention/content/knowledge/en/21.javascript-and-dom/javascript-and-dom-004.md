# DOM source: Identifying untrusted data sources in JavaScript and the DOM

## 1. What is a DOM source?

A **DOM source** is a location, API, property, or event from which browser-side JavaScript **reads data** that can influence how the application processes logic, builds UI, or performs actions. In **DOM-based injection** analysis, a *source* is where data is first observed in the processing flow; a *sink* is where data is used in a way that can carry dangerous semantics, such as **interpretation as HTML, JavaScript, navigation URLs, or selectors**.

Familiar DOM sources include `location.search`, `location.hash`, `document.referrer`, `window.name`, `postMessage` event data, `localStorage`, form values, `dataset`, `fetch` responses, and WebSocket data. Each source has **different controllability**, potentially influenced by the current user, someone sharing a link, another website, a same-origin script, a partner application, or a previously saved record.

**A source itself is not a vulnerability.** Reading a query string or receiving a message is normal web app behavior. Risk arises when the application **treats data as more trustworthy than it actually is** or passes data to an interpreter without context control—for instance, from `location.hash` to `innerHTML`.

This lesson belongs to the **JavaScript and DOM** chapter of module **SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION**. The module explores injection when untrusted data is interpreted as commands, queries, or executable syntax—covering SQL/NoSQL, OS command, LDAP, XPath, template, XSS, and prompt injection—alongside parameterization, output encoding, testing, and context-aware defenses. The focus here is **classifying and tracing DOM sources**, identifying trust boundaries, and applying proper handling before every sink.

### Learning Objectives

After this lesson, you can:

1. Distinguish **source, transformation, validation, sink**, and **trust boundary** in JavaScript data flows.
2. Identify DOM sources across **URLs, document, window, events, storage, DOM nodes, network, and workers**.
3. Explain who can control each source, and why **same-origin, JSON parsing, or storing in browser storage** do not automatically make data safe.
4. Trace paths from source to sink, including through routers, state stores, formatters, components, and caches.
5. Design source reading using **appropriate parsers, schema/type validation, allowlists, and authorization**.
6. Choose **safe DOM APIs** for output and control URLs, messages, HTML, or code per context.
7. Build regression test suites proving untrusted data **cannot dictate syntax or privileges outside the contract**.

## 2. Source, transformation, and sink are not the same concept

A web system may have the flow:

~~~text
URL: ?name=Alice%20%28QA%29
        |
        v
new URLSearchParams(location.search)
        |
        v
String value: "Alice (QA)"
        |
        v
UI formatter: "Hello, " + name
        |
        v
textContent  -> displays literal text
innerHTML    -> HTML parser interprets string as markup
~~~

Both branches receive **the exact same data source**. The difference lies in **how data is handled at the sink**. Therefore, finding `location.search` in code is **not yet proof of XSS**; you must trace where it goes.

| Role | Examples | Question to answer |
| --- | --- | --- |
| **Source** | `location.hash`, `event.data`, API response | Who can influence the value? |
| **Transformation** | Decode, parse JSON, split, concatenate, map | Does data keep its boundary or get rebuilt into syntax? |
| **Validation** | Check type, enum, length, origin | Are data contract and privileges genuinely enforced? |
| **Sink** | `textContent`, `innerHTML`, `location.assign`, `eval` | Which interpreter receives the data, in what context? |
| **Outcome** | Text, navigation, request, script execution | Does data produce unintended behavior? |

~~~mermaid
flowchart TD
    A["DOM sources: URL / message / storage / API / form"] --> B["Parse and normalize per protocol"]
    B --> C["Validate schema, length, enum"]
    C --> D{"Where does the app use the value?"}
    D -->|"Text UI"| E["textContent / createTextNode"]
    D -->|"URL/navigation"| F["URL parser + scheme/origin policy"]
    D -->|"Mandatory rich HTML"| G["Sanitizer / structured renderer"]
    D -->|"Business action"| H["Authorization + action allowlist"]
    D -->|"Raw JS or HTML expression"| I["Source-to-sink injection risk"]
    E --> J["Result adheres to contract"]
    F --> J
    G --> J
    H --> J
~~~

**Source analysis does not mean banning all external data.** The goal is **knowing which source can control which part of the application**, then keeping it in the role of data values.

## 3. Map of key DOM sources

| Category | Representative sources | Who can influence? | Review focus |
| --- | --- | --- | --- |
| URL | `location.search`, `location.hash`, `location.pathname` | Link creator/sharer, router, navigation code | Decoding, route selection, DOM rendering, redirects. |
| Document metadata | `document.URL`, `document.referrer`, `document.baseURI` | Navigation, referrer policy, base element/context | Used as URL, route name, or markup. |
| Window state | `window.name`, `history.state` | Navigation, prior code execution, cross-step app links | Is old state still valid for tenant/role? |
| Cross-window messages | `messageEvent.data` | Window/frame/worker sending message | Check source/origin, schema, actions. |
| Browser storage | `localStorage`, `sessionStorage`, IndexedDB, Cache API | Same-origin JS, saved state, extensions/other flows per env | Stale or user-controlled data entering new sink. |
| JS-readable cookies | `document.cookie` | Application/session flows and same-origin JS | Do not treat cookie value as HTML or proof of privilege. |
| DOM/form | `input.value`, `dataset`, `getAttribute`, `textContent` | User input, server-rendered data, other scripts | Nested sources and secondary renderers. |
| Network | `fetch`, XHR, WebSocket, EventSource | Backend, partners, stored user data, network protocol | Do JSON/strings in response become HTML or code? |
| Browser events | Clipboard, drag/drop, file input, custom events | User, application, other components | File/content parsing, schema, destination. |
| Workers/channels | Service Worker/Worker messages, BroadcastChannel | Scripts/channels within allowed scope | Origin alone cannot replace actor/permission info. |

The table above **does not cover every source in every browser**. API support, read permissions, and specific content depend on platform, browser version, CSP, iframe sandboxing, and application design.

## 4. URL sources: location.search, hash, pathname, and href

### 4.1. Query string: location.search

Example URL:

~~~text
https://app.example.test/search?q=blue%20chair&page=2
~~~

In the browser:

~~~javascript
const params = new URLSearchParams(window.location.search);
const query = params.get("q") ?? "";
const pageText = params.get("page") ?? "1";
~~~

`query` is a **string from the URL**, influenceable by whoever creates the URL. `pageText` is also a string even though it looks numeric. **`URLSearchParams` parses data; it does not authenticate values**.

A contract-safe version of reading the source:

~~~javascript
function readSearchParams() {
  const params = new URLSearchParams(location.search);
  const q = params.get("q") ?? "";
  const pageRaw = params.get("page") ?? "1";

  if (q.length > 100) {
    throw new RangeError("Search query too long");
  }
  if (!/^[1-9][0-9]{0,3}$/.test(pageRaw)) {
    throw new TypeError("Invalid page");
  }

  const page = Number(pageRaw);
  return { q, page };
}

const { q, page } = readSearchParams();
document.querySelector("#queryLabel").textContent = q;
~~~

This code **does not strip `<` or `>` merely because they can appear in queries**. When the value is displayed, `textContent` keeps it as text; when used for API requests, encode/serialize via URL/request builder and the server must re-validate.

### 4.2. Query parameters can be repeated

~~~text
/search?q=first&q=second
~~~

`URLSearchParams.get("q")` returns the **first value** per interface API; `getAll("q")` can return multiple values. Backends/frameworks may choose **first, last, or a list**. When a query parameter affects sensitive logic, define a **duplicate parameter policy** so layers do not interpret differently.

Example:

~~~javascript
const params = new URLSearchParams(location.search);
const values = params.getAll("q");

if (values.length > 1) {
  throw new Error("Duplicate q parameter is not supported");
}
~~~

**Do not use the frontend as a security authority**: if `q` affects authorization or data access on the server, the server must enforce its own policy.

### 4.3. Fragment: location.hash

~~~text
https://app.example.test/profile#tab=activity
~~~

`location.hash` holds the fragment (usually starting with `#`). In standard HTTP requests, browsers **do not send the fragment to the server** as part of the request target. However, any script on the page can read and use the fragment.

~~~javascript
const hashText = location.hash.slice(1);
const options = new URLSearchParams(hashText);
const tab = options.get("tab") ?? "overview";

const allowedTabs = new Set(["overview", "activity", "settings"]);
const selectedTab = allowedTabs.has(tab) ? tab : "overview";
~~~

In an SPA, the fragment may represent a route or data. Do not turn the fragment into **raw HTML, a script/module name, or a selector/query snippet**.

**Note:** `URLSearchParams` fits when the fragment is designed in query-like `key=value` format. If the router uses fragments like `#/users/123`, a dedicated route parser per contract is needed instead of assuming every fragment contains key/value pairs.

### 4.4. Pathname: location.pathname

`location.pathname` can contain resource names or route segments:

~~~javascript
const parts = location.pathname.split("/").filter(Boolean);
~~~

A segment may contain encoding or data from a link. If using segments to:

- look up a record on the server → requires authorization by resource ID;
- select a component → use a route table/allowlist;
- construct a query selector → handle per selector context;
- build a file path or URL → validate per resource namespace.

**Do not use path segments as HTML snippets or JavaScript source.**

### 4.5. href, origin, host, and protocol

`location.href` represents the full URL; `location.origin`, `hostname`, or `protocol` help analyze navigation source/host in appropriate use cases. Yet **the current page's URL does not validate query/fragment content**, and a matching host does not mean every user opening that URL is authorized to view the resource.

## 5. document.URL, referrer, and baseURI

### 5.1. document.URL and document.documentURI

`document.URL` and `document.documentURI` provide information about the document's URL. They can be used in analytics, breadcrumbs, or routing, but should not be inserted raw into HTML markup.

~~~javascript
const currentUrl = document.URL;
document.querySelector("#currentPage").textContent = currentUrl;
~~~

If links are needed, use a URL parser and destination policy. Displaying text does not turn the URL into an authorized destination.

### 5.2. document.referrer

`document.referrer` is referrer information provided by the browser. It can be **empty, truncated, or affected by `Referrer-Policy`**, and is not reliable evidence that the user came from a specific authentication step.

~~~javascript
const referrer = document.referrer;

document.querySelector("#referrerLabel").textContent =
  referrer === "" ? "No referrer" : referrer;
~~~

**Do not use `document.referrer` as an authorization check or sole anti-CSRF control.** Referrers can be absent due to privacy policies, navigation, and browser settings; when server actions need protection, proper server-side identity/CSRF mechanisms are required.

### 5.3. document.baseURI

`document.baseURI` is the base URL used by the browser to resolve relative URLs; it can be influenced by a `<base>` element in the document. If untrusted HTML can inject `<base>` into the document, relative URL resolution can change.

When handling URLs:

~~~javascript
const resolved = new URL("/help", location.origin);
~~~

Use an **application-chosen** base when requirements demand pinning to origin, rather than defaulting to `baseURI` in places potentially affected by markup. Do not assume every successfully resolved URL is permitted for navigation; scheme/origin/path policies are needed.

**Distinction:** altering base URI can cause unexpected navigation or resource loading, without necessarily being DOM-based XSS itself. It becomes an injection issue if there is a path from data to a sink capable of unintended interpretation or execution.

## 6. window.name and history.state

### 6.1. window.name

`window.name` is a string tied to a browsing context. It may have been set by the application or a previous page in certain navigation flows; modern browsers apply restrictions or reset `window.name` across different cross-site scenarios. **Do not rely on uniform historical behavior across all browsers.**

~~~javascript
const savedName = window.name;

if (typeof savedName === "string" && savedName.length <= 100) {
  document.querySelector("#nameHint").textContent = savedName;
}
~~~

If the app needs state across navigations, prefer dedicated state mechanisms with schemas. `window.name` is **not a trusted configuration source** merely because the browser manages the property.

### 6.2. history.state

An SPA uses:

~~~javascript
history.pushState(
  { selectedTab: "activity" },
  "",
  "/account?tab=activity"
);
~~~

When handling `popstate`:

~~~javascript
window.addEventListener("popstate", (event) => {
  const state = event.state;
  const tab = state?.selectedTab;

  if (tab === "overview" || tab === "activity") {
    showKnownTab(tab);
  }
});
~~~

`history.state` or `event.state` is not authentication of role/tenant. State could be written by other code in the application or persist from an earlier navigation; verify **type, enum, state version, and resource permissions** before use.

### 6.3. Do not equate "app-created state" with "authorized state"

A state object containing `isAdmin: true` is not a trusted source for server-side authorization decisions. The frontend can use state to render UI, yet endpoints handling sensitive data must verify identity and permissions based on server-side context. This is an **authorization trust boundary**, not just DOM XSS.

## 7. postMessage: event.data is a source with a sender

A message from another window or iframe can be received via:

~~~javascript
window.addEventListener("message", (event) => {
  // event.data is data from the sender.
});
~~~

`event.data` can be a string, object, or other structured-clone-supported data type; **it must not be assumed to be trusted text**. `event.origin` indicates the sender's origin at send time; `event.source` helps identify the sending browsing context where supported.

### 7.1. Anti-pattern: raw message becomes HTML

~~~javascript
// UNSAFE: sender unverified and raw data assigned to HTML sink.
window.addEventListener("message", (event) => {
  document.querySelector("#status").innerHTML = event.data;
});
~~~

There are two separate flaws: **unverified message source** and **unsafe HTML sink**.

### 7.2. Validate sender, schema, then display as text

~~~javascript
const widgetFrame = document.querySelector("#partnerWidget");
const trustedOrigin = "https://widget.example.test";
const statusNode = document.querySelector("#status");

window.addEventListener("message", (event) => {
  if (event.origin !== trustedOrigin) return;
  if (event.source !== widgetFrame.contentWindow) return;

  const data = event.data;
  if (data === null || typeof data !== "object" ||
      Array.isArray(data)) return;

  if (data.type !== "status-text" ||
      typeof data.text !== "string" ||
      data.text.length > 200) return;

  statusNode.textContent = data.text;
});
~~~

The steps have **distinct roles**:

1. `event.origin` restricts accepted origins.
2. `event.source` restricts to the specific frame/window.
3. `data.type` and type/length check the **message protocol**.
4. `textContent` keeps the value in a **text sink**.

A matching origin does not mean the message is permitted to operate on **every resource**. If a message requests opening an order or transferring funds, check actor, target, and action on the server, applying synchronization/nonce logic when the protocol requires it.

### 7.3. Choose proper targetOrigin when sending too

~~~javascript
widgetFrame.contentWindow.postMessage(
  { type: "request-status", requestId: "view-1" },
  "https://widget.example.test"
);
~~~

When a message contains sensitive content, avoid `targetOrigin="*"` unless the use case has been specifically evaluated. **`targetOrigin` is the sending policy**, whereas `event.origin`/`source` is the receiving policy.

### 7.4. Message data may already be parsed

`postMessage` normally transfers objects via structured clone, requiring no `JSON.parse` if `event.data` is already an object. If the protocol intentionally sends a JSON string, parse **exactly once per contract** and validate schema afterward. Never use `eval` to "convert string to object".

## 8. Browser storage: stored data is still a source

### 8.1. localStorage and sessionStorage

`localStorage` and `sessionStorage` store string key–value pairs in the browser within their scope. A note saved from a form remains **user-generated data**:

~~~javascript
localStorage.setItem("draftNote", textFromUser);

const saved = localStorage.getItem("draftNote") ?? "";
document.querySelector("#draft").textContent = saved;
~~~

Merely reading from storage **does not sanitize content**. If another component uses `innerHTML = saved`, risk reappears at that sink.

### 8.2. Storage is not a place to store proof of privilege

`localStorage.getItem("role")` or `sessionStorage.getItem("tenantId")` cannot replace server-side authentication and authorization. Browser storage can be altered by same-origin scripts or by users via developer tools; such values are only suitable as **UI preferences or cached data subject to re-verification**.

### 8.3. JSON in storage

~~~javascript
function readUiPreferences() {
  const raw = localStorage.getItem("ui-preferences");
  if (raw === null || raw.length > 2048) {
    return { theme: "light" };
  }

  let value;
  try {
    value = JSON.parse(raw);
  } catch {
    return { theme: "light" };
  }

  if (!value || typeof value !== "object" ||
      Array.isArray(value) ||
      !["light", "dark"].includes(value.theme)) {
    return { theme: "light" };
  }

  return { theme: value.theme };
}
~~~

`JSON.parse` only parses **data structure**; it does not prove values are authorized. Do not use parsed objects as CSS/HTML templates or arbitrary function dispatch.

### 8.4. IndexedDB, Cache API, and service-worker storage

These sources can hold responses and objects persisted across sessions. Data may be stale, user-entered, or dependent on another API. When reading back into UI, still ensure:

- Verify version/schema and current policy.
- Verify tenant/account context after user account switches.
- Do not pass raw cached text to HTML/JS sinks.
- Limit caching responses containing PII/secrets and control retention duration.

**Cross-account cache risk** can be an authorization/data exposure issue without involving XSS. Source inventory should record both **data scope and reuse locations**.

## 9. Cookies readable by JavaScript

`document.cookie` returns a string representing cookies that scripts are permitted to read, excluding `HttpOnly` cookies. This is a data source **with a specific format**, not an HTML-safe string.

~~~javascript
const cookiesText = document.cookie;
document.querySelector("#cookieDebug").textContent =
  cookiesText === "" ? "(empty)" : "[cookies present]";
~~~

Do not display full cookie/token contents on UI or in production logs. Cookies may hold session identifiers or sensitive data; `HttpOnly` prevents JavaScript from directly reading the corresponding cookie, yet **does not render XSS harmless** if scripts can call APIs or perform actions within the valid origin.

### 9.1. Cookies are not trusted authorization input on the frontend

Server privileges must be determined by formal session/token mechanisms and authorization logic. A cookie value read by JavaScript, a claim decoded on the frontend, or a UI flag should never serve as sufficient proof to authorize sensitive tasks.

### 9.2. Parse per contract, do not use eval

A cookie may contain an encoded JSON string per application agreement. Parse with an appropriate decoder/parser and schema, not `eval`; handle duplicate cookie names or encoding mismatches per policy instead of assuming every layer reads the exact same value.

## 10. DOM nodes and form fields can be data sources

### 10.1. input.value, textarea.value, select.value

Someone can enter any UI-valid text. The browser does not evaluate that text as JavaScript at read time:

~~~javascript
const value = document.querySelector("#displayName").value;
~~~

It becomes a problem if code does:

~~~javascript
// UNSAFE: passes form data to the HTML parser.
document.querySelector("#preview").innerHTML = value;
~~~

Fix:

~~~javascript
document.querySelector("#preview").textContent = value;
~~~

If the value is sent to the server, the server must **re-validate**; frontend validation helps UX but is not a backend authorization control.

### 10.2. dataset and getAttribute

~~~html
<div id="card" data-label="Greeting"></div>
~~~

~~~javascript
const card = document.querySelector("#card");
const label = card.dataset.label;
const rawId = card.getAttribute("data-record-id");
~~~

`data-*` stores strings, not validated content. Values could be server-rendered from a database, CMS, template, or another script. When assigning to a text node, handle as text; when used as a resource ID, require validation and authorization.

### 10.3. element.textContent can also be a source

`textContent` is generally a **safe sink when writing**, yet when **reading**, it returns a string that may have come from untrusted content:

~~~javascript
const existingText = document.querySelector("#note").textContent;

// Still not recommended:
preview.innerHTML = existingText;

// Better if only displaying text:
preview.textContent = existingText;
~~~

**The exact same API can be a sink on write and a source on read.** Security analysis must follow **data flow and usage context**, rather than mechanically labeling "every use of `textContent` is safe".

### 10.4. FormData and file inputs

`FormData` can hold strings or File objects. `File.name`, `File.type`, and file contents can all be influenced by the sender; declared MIME type is not proof a file is safe.

~~~javascript
const form = document.querySelector("#uploadForm");
const data = new FormData(form);
const file = data.get("attachment");

if (file instanceof File) {
  document.querySelector("#fileName").textContent = file.name;
}
~~~

If the app reads text/HTML/CSV/XML files and renders them, distinguish **file data source**, **file parser**, and **browser/HTML sink**. Do not display raw HTML from an uploaded file just because it was picked via a file picker.

## 11. Network data: fetch, XHR, WebSocket, and EventSource

### 11.1. Responses from fetch

~~~javascript
const response = await fetch("/api/profile");
if (!response.ok) throw new Error("Profile unavailable");

const data = await response.json();
const displayName = data.displayName;

if (typeof displayName !== "string" ||
    displayName.length > 100) {
  throw new TypeError("Invalid displayName");
}

document.querySelector("#profileName").textContent = displayName;
~~~

**Same-origin fetch** applies same-origin policies and sends credentials per appropriate mechanisms, yet does not guarantee the `displayName` field is **HTML-safe**. It may originate from a user who saved a profile. `response.json()` is a data parser, not an HTML/JS/URL sanitizer.

### 11.2. XMLHttpRequest

In legacy apps, `xhr.responseText` is a network string source. If a response is untrusted HTML, do not assign it verbatim to `innerHTML` merely because the server sent `Content-Type: text/html`; know who produced the data and whether tags/attributes are permitted.

### 11.3. WebSocket

~~~javascript
socket.addEventListener("message", (event) => {
  const raw = event.data;
  // raw is data from server/protocol, may contain text sent by another user.
});
~~~

A WebSocket message is data from an established connection, **not automatically trusted content**. Check message type, fields, and resource permissions; avoid HTML sinks when displaying chat text.

### 11.4. Server-Sent Events (EventSource)

~~~javascript
events.addEventListener("notice", (event) => {
  const message = event.data;
  document.querySelector("#notice").textContent = message;
});
~~~

`event.data` is a string per event protocol; if payload is JSON, parse per contract. **Stream/event sources can still forward data entered by other tenants or users**, requiring field-level policies and safe sinks.

### 11.5. CORS and HTTPS are not HTML sanitizers

HTTPS protects transport integrity/confidentiality per the TLS model; CORS restricts certain ways scripts on other origins read responses. Neither **turns strings in responses into safe markup**. A trusted server can still return data controlled by another user.

## 12. Workers, BroadcastChannel, and other message sources

### 12.1. Dedicated Worker or Service Worker

Messages from a Worker or Service Worker can contain processed data:

~~~javascript
worker.addEventListener("message", (event) => {
  const result = event.data;
  // Validate schema before using in UI.
});
~~~

A Worker created by the app is not proof that every returned field is safe for HTML. Workers may process **payloads from URLs, files, APIs, or storage**, and that data still needs to be kept in its proper role when brought back to the main thread.

### 12.2. BroadcastChannel

`BroadcastChannel` allows contexts within appropriate scope to communicate by channel name. A message from a channel can be sent by a **same-origin script in a different tab or component**; it does not carry complete business identity/authorization.

~~~javascript
const channel = new BroadcastChannel("ui-settings");

channel.addEventListener("message", (event) => {
  const payload = event.data;
  if (!payload || payload.type !== "theme" ||
      !["light", "dark"].includes(payload.value)) {
    return;
  }
  applyKnownTheme(payload.value);
});
~~~

Use `BroadcastChannel` to synchronize valid UI state, not as a channel to request privileged operations based solely on message data.

### 12.3. CustomEvent.detail

~~~javascript
document.addEventListener("product-selected", (event) => {
  const selected = event.detail;
});
~~~

`CustomEvent.detail` can hold objects passed by another component or SDK. Even though it stays within the same page, it can originate from untrusted sources. If used to call important APIs, **each handler must verify the contract and permissions**, not just trust the event name.

### 12.4. Clipboard and drag-and-drop

Clipboard text, `DataTransfer.getData(...)`, and dragged-and-dropped files are created by the user or other applications, and thus must be treated as sources. Clipboard API access depends on browser permissions and user activation. Do not render HTML from clipboard/drop using raw `innerHTML`; if the product genuinely supports pasting rich text, use a sanitizer or policed document model.

## 13. Source trustworthiness: provenance is not permission

A system should not merely divide sources into "from server = trusted" and "from URL = untrusted". You must identify **what kind of trust is being required**.

For example:

- **Transport integrity:** data received over HTTPS may be protected against transit tampering, yet content can still be a user-submitted post.
- **Message sender:** valid origin and source identify the sender, yet do not prove the message is permitted to operate on every record.
- **Schema validity:** JSON parsed into a well-typed object does not indicate the caller is authorized to pick arbitrary IDs or actions.
- **Presence in DOM:** an element with `data-role="admin"` is just data, not proof of the user's role.
- **Persistence:** values in IndexedDB or `localStorage` could still belong to another user, a same-origin script, or an older session.

### 13.1. A minimal evaluation model

| Criterion | Question | Example |
| --- | --- | --- |
| **Origin/provenance** | Who can create or modify the value? | An external link can alter `location.search`. |
| **Integrity** | Can it be modified in transit/storage? | HTTPS, storage permissions, and message boundaries. |
| **Type/shape** | Does the value adhere to the contract? | `page` must be an integer within a defined range. |
| **Purpose** | What feature is the value allowed to control? | `tab` only selects a panel, not an executable module. |
| **Authorization** | Does the user have rights to the resource/action? | Does `orderId` belong to the current tenant? |
| **Output context** | Does the value go to text, HTML, URL, or JS sink? | `name` uses `textContent` instead of `innerHTML`. |

**No single `trusted` label can replace the six questions above.** An input can pass type validation yet still lack authorization or remain dangerous when used at another sink.

### 13.2. Why does client-side validation not grant backend authority?

JavaScript runs in the user's browser. Users can alter URLs, send requests directly, edit storage, use developer tools, or bypass the frontend. Therefore frontend checks help **UI correctness and error reduction**, yet the backend must independently verify actor, tenant, resource, and action before returning or modifying sensitive data.

## 14. Transformations do not erase untrusted provenance

In source-to-sink analysis, data often flows through multiple helpers and state layers:

~~~text
location.search
    |
    v
URLSearchParams -> string
    |
    v
decode/trim/lowercase
    |
    v
Redux/Pinia/Zustand/custom store
    |
    v
formatter -> template literal
    |
    v
component prop
    |
    v
innerHTML or textContent
~~~

After every transformation, the question to keep is: **who controls the meaning of the data, and at which layer will it be used as syntax?**

### 14.1. Parsing data does not mean sanitizing

| Transformation | What does it do? | What does it NOT guarantee? |
| --- | --- | --- |
| `URLSearchParams` | Parses key-value query/fragment | Does not validate type/role or make HTML-safe. |
| `decodeURIComponent` | Decodes percent-encoding | Does not prove input is trusted; can throw on bad encoding. |
| `JSON.parse` | Converts JSON text to JS values | Does not block objects with dangerous fields in later logic. |
| `String(...)` | Coerces value to string | Does not restrict HTML/JS/URL interpretation at sink. |
| `trim()/toLowerCase()` | Normalizes text | Does not block markup or grant permissions. |
| `encodeURIComponent` | Encodes URL component | Not an HTML/JS sanitizer. |
| `DOMPurify.sanitize` | Strips HTML constructs per policy | Does not authorize output for other JS/CSS/URL sinks. |

### 14.2. Decode exactly once per protocol

A query parameter can contain valid percent-encoding. `URLSearchParams` already handles query-string decoding rules; if code manually calls `decodeURIComponent` a second time, it can **alter the semantics** of the data and cause parser mismatches across layers.

~~~javascript
const params = new URLSearchParams(location.search);
const label = params.get("label") ?? "";

// Do not automatically call decodeURIComponent(label) in a loop.
// Input contract must specify whether nested encoding layers exist.
document.querySelector("#label").textContent = label;
~~~

More importantly, even without double decoding, **the source must still go into the right sink**. Avoid treating "decoded successfully" as a safety criterion.

### 14.3. String concatenation and template literals

~~~javascript
const name = new URLSearchParams(location.search).get("name") ?? "";
const greeting = "Hello, " + name;
~~~

`greeting` is the result of concatenation, yet **user controllability remains**. If assigned to `textContent`, it is treated as text; if assigned to `innerHTML`, the browser parses HTML. Template literals neither inherently create vulnerabilities nor automatically sanitize:

~~~javascript
// Safe as text because of the sink:
greetingNode.textContent = greeting;

// Risky if input is an untrusted source:
greetingNode.innerHTML = greeting;
~~~

### 14.4. Per-field taint on objects

Suppose an API returns:

~~~json
{
  "userId": "u-100",
  "displayName": "<b>Alice</b>",
  "isVerified": false
}
~~~

Do not judge the entire object as "trusted" just because the response succeeded. `displayName` may have been entered by a user; `userId` must be checked for authorization when used in API calls; `isVerified` only carries meaning per backend verification policy. **Taint/provenance can differ per field**, and **security semantics change by sink**.

## 15. The DOM can carry data from server-side rendering and hydration

Frameworks with server-side rendering (SSR), static-site generation, or hydration may pass data from server to client via HTML attributes, script blocks, or bootstrap state.

Example:

~~~html
<div id="user" data-display-name="Alice"></div>
~~~

JavaScript reads:

~~~javascript
const userNode = document.querySelector("#user");
const displayName = userNode.dataset.displayName ?? "";
document.querySelector("#heading").textContent = displayName;
~~~

If the server renders `data-display-name` from user data, the server must **safely encode when writing into HTML attribute context**, while the client must still **choose a safe sink** when reading it back. These are two distinct boundaries; neither can be skipped.

### 15.1. JSON bootstrap state and script context

Some frameworks inject serialized state into HTML. If data is interpolated directly into `<script>` without context-proper serialization/encoding, it can create **XSS right inside server-rendered HTML**, before the client reads any source.

To design safely:

1. Prefer framework serialization APIs verified for the exact context.
2. Do not concatenate raw user objects/strings into script source.
3. Restrict fields included in HTML bootstrap payloads; do not embed secrets.
4. During hydration, use only schema- and scope-valid state.
5. If state flows onward into a DOM sink, still apply that sink's protections.

**Important:** Safely serialized state from the backend **does not mean string contents are allowed in `innerHTML`**. Serialization and HTML rendering are two separate problems.

### 15.2. Template elements and DOMParser

A document may contain `<template>` or HTML parsed in a region not directly displayed. If code takes `template.innerHTML` or the output of `DOMParser.parseFromString(...)` and moves nodes into the active DOM, inspect HTML capabilities/sanitization.

A source stored in the DOM in an "unexecuted" state **does not automatically become safe after moving to another sink**. Data-flow analysis must cover parsing, cloning, appending, and node activation.

## 16. Sources at framework layers: router, props, and state stores

In an SPA, `location.search` may appear only in a router module, while the sink appears in a component many files away. Example:

~~~text
window.location.search
  -> router.query.banner
  -> state.ui.bannerText
  -> component.props.banner
  -> richTextRenderer(banner)
  -> dangerouslySetInnerHTML / v-html / innerHTML
~~~

If a reviewer only greps for `location.search` and concludes it never calls `innerHTML`, they will miss the data path across abstractions.

### 16.1. React

A React component normally renders text values safely via text escaping:

~~~jsx
function Welcome({ name }) {
  return <h1>Hello, {name}</h1>;
}
~~~

Yet if the same `name` flows into `dangerouslySetInnerHTML`, that is a raw HTML sink needing review. Props are **a conduit between components**, not automatic sanitization.

### 16.2. Vue

Router query params can pass through a store or computed property to the UI. Normal interpolation displays text, whereas `v-html` allows raw markup. Data originating from URLs or APIs is not automatically sanitized when stored in reactive state.

### 16.3. Angular

Route params and HTTP client responses can pass through observables, services, and template bindings. Interpolation is generally handled safely per context, yet **trust/sanitizer bypass** APIs can remove that protection. Inspect exact binding types and policies per framework version.

### 16.4. Svelte and other libraries

Ordinary Svelte text interpolation differs from `{@html}`. Web components, legacy jQuery helpers, or WYSIWYG libraries may hide sinks inside helpers. **Frameworks are part of the data flow, not proof that sources are trusted**.

## 17. Controlling sources per use case: read little, define clearly

Instead of creating a helper returning "all query params" and passing that object everywhere, create feature-specific **source adapters**. A useful adapter should:

- Know the exact source and parser;
- Return domain-typed data;
- Reject or default unsupported fields;
- Limit size and complexity;
- Avoid taking on out-of-scope functionality;
- Never label freshly parsed data as security-authorized.

### 17.1. Source adapter example for UI preferences

~~~javascript
function readDisplayModeFromUrl(currentLocation) {
  const params = new URLSearchParams(currentLocation.search);

  if (params.getAll("mode").length > 1) {
    throw new Error("Duplicate mode parameter");
  }

  const requested = params.get("mode") ?? "list";
  const modes = new Set(["list", "grid"]);

  return modes.has(requested) ? requested : "list";
}

const mode = readDisplayModeFromUrl(window.location);
document.querySelector("#results").dataset.mode = mode;
~~~

`mode` has only two values chosen from an allowlist; setting `data-mode` helps CSS/UI represent state. However, if a server API depends on mode and access privileges, the backend must verify independently.

### 17.2. Source adapter for profile summary from API

~~~javascript
function parseProfileSummary(raw) {
  if (!raw || typeof raw !== "object" ||
      Array.isArray(raw)) {
    throw new TypeError("Invalid profile object");
  }
  if (typeof raw.displayName !== "string" ||
      raw.displayName.length > 100) {
    throw new TypeError("Invalid displayName");
  }
  if (typeof raw.publicId !== "string" ||
      !/^[A-Za-z0-9_-]{1,64}$/.test(raw.publicId)) {
    throw new TypeError("Invalid publicId");
  }

  return {
    displayName: raw.displayName,
    publicId: raw.publicId
  };
}
~~~

This code restricts shape, yet **does not verify whether the current user is authorized to read that profile**. Authorization must be enforced at the endpoint and data retrieval layer.

### 17.3. DTOs should not carry privileged functions or objects

An API response sent to the frontend should only return necessary data. Do not pass objects containing tokens, secrets, internal metadata, or action capabilities merely because the component might ignore them. **Data minimization** limits damage if an XSS path appears later.

## 18. Sources entering URLs, selectors, and actions: not just HTML

A lesson on DOM sources cannot check `innerHTML` alone. Values from URL/storage/message can also control **destinations, DOM elements, or business actions**.

### 18.1. URL destinations are a separate sink type

~~~javascript
function parseAllowedDestination(input) {
  if (typeof input !== "string" ||
      input.length < 1 ||
      input.length > 2048) {
    throw new TypeError("Invalid destination");
  }

  const parsed = new URL(input, location.origin);

  if (parsed.protocol !== "https:" ||
      parsed.origin !== "https://app.example.test") {
    throw new Error("Disallowed destination");
  }

  return parsed.pathname + parsed.search + parsed.hash;
}
~~~

In this example, the application only permits navigation to the hypothetical origin `https://app.example.test`. Because `new URL` is used with a base, relative URLs are permitted yet still checked. If only a few routes are needed, mapping a **route key** to constant paths is simpler.

**Note:** Checking origin does not automatically restrict **sensitive paths**; if users can choose routes that change state or load cross-tenant data, dedicated authorization and action policies are required.

### 18.2. CSS selectors from input

`querySelector` uses CSS selector syntax. If the user only picks an ID, do not concatenate raw input into a selector:

~~~javascript
// Prone to producing unintended selectors if userId contains special characters.
const node = document.querySelector("#" + userId);
~~~

When needing to select an element by ID, a clearer API is:

~~~javascript
const node = document.getElementById(userId);
~~~

If dynamically building a selector is mandatory, use `CSS.escape` on the **selector fragment**, combined with validation and element-scope allowlisting:

~~~javascript
const safeId = CSS.escape(userId);
const node = document.querySelector("#" + safeId);
~~~

`CSS.escape` protects selector fragment syntax; it **does not grant permission** to access a sensitive element. **Selector injection** typically causes wrong node selection or logic bugs; call it XSS only when there is a path to an execution sink or specific security behavior.

### 18.3. Action dispatch from message data

~~~javascript
const allowedActions = Object.freeze({
  refresh: () => refreshCurrentView(),
  close: () => closeCurrentDialog()
});

function dispatchUiAction(action) {
  if (!Object.hasOwn(allowedActions, action)) {
    throw new TypeError("Unsupported action");
  }
  allowedActions[action]();
}
~~~

Do not use raw message actions as `eval(action)` or `window[action](...)`. A dispatch map restricts behavior, and sensitive actions still require policies on actor, state, and privileges.

### 18.4. File paths, report IDs, and backend requests

A DOM source can flow into `fetch("/api/report/" + reportId)`. Using a URL builder and ID validation keeps the request properly formatted; **the server must enforce authorization** for that `reportId`. Otherwise, the bug may be IDOR/BOLA rather than DOM-based XSS.

## 19. Choosing the right parser does not grant permission to trust data

Many apps use a parser/decoder per source type. The distinction between parsing and trust needs explicit expression:

~~~text
Raw bytes/string
      |
      v
Contract parser: URL / JSON / HTML / CSV / XML / file
      |
      v
Typed value or tree
      |
      v
Schema validation and business policy
      |
      v
Use in context-appropriate sink
~~~

### 19.1. JSON objects with unexpected keys

An object from `JSON.parse` may contain field names the application did not intend to use. Even with no code execution inside `JSON.parse`, merging unchecked objects into config or state can cause **logic injection, prototype-related issues, or privilege abuse**, depending on code paths.

The solution is to **extract only known fields**, avoiding passing raw objects to functions expecting constrained data structures. When doing object lookups, prefer `Map` or checking own properties and avoid getter/prototype assumptions in complex paths.

### 19.2. HTML-like content from APIs

If an API returns a `descriptionHtml` field, the application must decide whether it is:

- **Text:** needs only literal display via `textContent`;
- **Structured rich content:** rendered from a DSL/component allowlist;
- **Permitted raw HTML:** must have a sanitizer/capability policy matching the HTML context.

A field name ending in `Html` is **not proof the content is clean**. In some products, that field might come from markdown, a WYSIWYG editor, or untrusted imports.

### 19.3. Data validation and output encoding differ

Validation answers "does the value match type/range/shape/domain?"; output encoding or a safe sink answers "does the value remain data when processed by the interpreter?". For instance, a name `O'Connor <QA>` can be valid and should not be banned merely for quotes or brackets. `textContent` displays it verbatim without stripping those characters.

## 20. DOM source inventory: mapping sources for an application

A reviewer can build a structured table for each significant source:

| Source ID | Read path | Who controls? | Transform | Sink | Invariant |
| --- | --- | --- | --- | --- | --- |
| S1 | `location.search: q` | Link creator | `URLSearchParams` parse | Search API, label text | Query bounded; text never becomes HTML. |
| S2 | `location.hash: tab` | Link creator | Route parser | Panel selection | Only allowlisted tabs chosen. |
| S3 | `message.data` | Partner frame | Sender + schema check | Notice text | Approved origin/source/type only. |
| S4 | `localStorage: draft` | Same-origin user/script | Read string | Editor preview | Draft never rendered as raw HTML. |
| S5 | `fetch("/api/profile")` | Backend/user-saved field | JSON parse + DTO | Profile component | Name is text; authz on server. |
| S6 | `element.dataset.orderId` | DOM/server/script | Validate ID | Order API request | Server checks permissions on order. |
| S7 | `document.referrer` | Browser/nav context | URL parser | Analytics label | Never used as proof of permission. |
| S8 | `BroadcastChannel message` | Same-origin tab/script | Schema + enum | Theme selection | Accepts no raw HTML/JS. |

### 20.1. Collect code paths rather than only keywords

Useful keywords to start a review:

~~~text
location.search / location.hash / location.pathname / location.href
document.referrer / document.URL / document.baseURI
window.name / history.state / popstate
addEventListener("message") / postMessage
localStorage / sessionStorage / document.cookie
fetch / XMLHttpRequest / WebSocket / EventSource
dataset / getAttribute / input.value / textContent
BroadcastChannel / worker.onmessage
clipboard / DataTransfer / FileReader
~~~

Then search for sinks, e.g.:

~~~text
innerHTML / outerHTML / insertAdjacentHTML / document.write
eval / Function / string-based timer
href / srcdoc / location.assign / window.open
CSS selectors / dynamic attributes / raw HTML directives
dynamic import / script loader / template compilation
~~~

**The list is not exhaustive across all frameworks/browsers.** Track wrappers and helpers—for example, `renderRichText` or `navigateSafely` may internally use less obvious sinks.

### 20.2. Document "what remains uncontrolled"

Do not write just one line saying "source sanitized". Write explicitly:

~~~text
Source: URL parameter "banner"
Parsed as: string by URLSearchParams
Validation: max length 120
Output: textContent in #banner
HTML interpretation: no
Authorization: none needed for banner text
Remaining risks: excessive URL length handled by routing layer
~~~

If the source feeds into a URL destination, document scheme/origin/redirect policy. If the source drives an API request, document server authorization. Such mapping is easier to review and regression-test than a "trusted" label.

## 21. Data flow and taint analysis: finding paths across multiple functions

**Taint analysis** traces data from untrusted sources through transformations to a sink. Static/dynamic analysis tools can flag common sources/sinks, yet **results depend on frameworks, custom wrappers, and tool modeling**.

### 21.1. Example of an indirect path

~~~javascript
function readBanner() {
  return new URLSearchParams(location.search).get("banner") ?? "";
}

function formatBanner(raw) {
  return "Notice: " + raw.trim();
}

function showBanner(target, formatted) {
  target.innerHTML = formatted; // Sink needing fix.
}

showBanner(
  document.querySelector("#banner"),
  formatBanner(readBanner())
);
~~~

Source and sink reside in **three different functions**. A sink-focused fix:

~~~javascript
function showBanner(target, formatted) {
  target.textContent = formatted;
}
~~~

`trim`, text prefixes, and parameter passing do not make a value HTML-safe. Taint still flows from source to rendered string.

### 21.2. Taint tracking needs context awareness

A tool may flag `innerHTML` receiving URL data; this is a strong signal needing review. Yet with `href`, the question is scheme/origin policy; with `querySelector`, it is selector grammar and node scope; with `fetch`, it may be authorization or backend SSRF. **Same source, multiple risk classes.**

### 21.3. Custom sources in applications

In real codebases, a `getRouteQuery()` helper may wrap `URLSearchParams`; a state store may wrap `localStorage`; a component prop may carry an API response. When configuring SAST/taint tooling, model **specific wrappers** to avoid missing propagation paths.

Do not treat "no alerts" as complete proof of safety. Combine static analysis, code review, and browser tests.

## 22. Defenses by source and sink: a decision matrix

| Source | Contract to check upfront | Preferred sink | Additional layer |
| --- | --- | --- | --- |
| URL query/fragment | Parse proper format, enum/length/type | Text node or route table | Never use URL field for permissions. |
| Document/referrer | Presence, URL shape, policy | Text label/analytics fields | Do not rely on referrer for authz. |
| `postMessage` | Exact origin/source, type/schema | Text node/action allowlist | Permission/correlation if sensitive. |
| local/session storage | Version/type/range, account scope | Safe DOM APIs | Clear/rescope on logout/tenant switch. |
| DOM input/dataset | Type/length/domain value | Text node/typed request builder | Server revalidation/authz. |
| API response | JSON schema/DTO, data classification | Safe component/text | Server field-level authorization. |
| WebSocket/EventSource | Event type/schema, actor/resource scope | Text node/known UI action | Rate limits and protocol authz. |
| File/clipboard/drop | File/content type policy, size | Text or parser/structured renderer | Sandbox/quotas, permissions. |
| Worker/BroadcastChannel | Schema and producer/context | Action allowlist, text node | Do not equate same-origin with actor identity. |

### 22.1. When is a sanitizer needed?

If business strictly requires permitting a set of **rich HTML text**, a maintained HTML sanitizer like DOMPurify can apply an appropriate tag/attribute/URL policy. This is a control for **HTML context**, not a substitute for URL parsing, authorization, JS sandboxing, or CSP. If only text is needed, **do not pass the source into an HTML parser at all**.

### 22.2. Where do Trusted Types and CSP fit?

**Trusted Types** help restrict arbitrary strings from entering certain DOM injection sinks in supporting browsers, with policies creating appropriate `TrustedHTML`/`TrustedScript`. **CSP** can reduce off-policy script execution. They are **defense in depth**, do not verify data source authorization, do not replace schema validation, and do not make raw input safe at every sink.

### 22.3. What is NOT a sanitizer?

- `JSON.parse` / `URLSearchParams`: parsers.
- `encodeURIComponent`: URL component encoder.
- `String(value)`: type conversion.
- `trim`/`normalize`: text transformations.
- HTTPS/CORS: transport/origin access mechanisms.
- Same-origin message: sender provenance info, not output safety.
- Saving to cache or DB record: persistence, not validation.

Each processing step solves only one specific task.

## 23. Testing each DOM source instead of just one payload

Test in authorized environments using synthetic data. The goal does not necessarily require triggering an `alert()`; verify **DOM shape, actions, and resource access**.

| Test case | Source/condition | Desired invariant |
| --- | --- | --- |
| HTML-like query | `?name=<b>Test</b>` | Displayed literally, no `b` element created from input. |
| Differently formatted hash | `#unexpected=...` | Route parser rejects or intentionally falls back. |
| Duplicate param | `?mode=list&mode=grid` | Explicit duplicate rule, no layer mismatch. |
| Malformed percent-encoding | Fragment with invalid `%` | Error handled if decoder called, no raw HTML fallback. |
| Empty document referrer | Referrer-Policy restricts referrer | UI does not treat missing referrer as authz error. |
| Old `window.name` | Text state from prior navigation | Re-validate and never use for permissions. |
| Mistyped `history.state` | Object with unexpected fields | Do not dispatch actions outside enum. |
| Wrong `postMessage` origin | Unapproved frame/window | Message ignored, DOM/actions unchanged. |
| Valid origin, bad schema `postMessage` | Unknown `data.type`, `text` is object | Rejected before sink. |
| `localStorage` with markup | Draft `<img ...>` | Creates no elements or event handlers on display. |
| Storage from old account | User logs out/into another account | Do not reuse wrong PII/scope. |
| Abnormal DOM dataset | Invalid `data-record-id` | Does not call APIs outside allowed target. |
| API returns text with special chars | Name containing `<`, `>`, quotes | Rendered as text without generating markup. |
| WebSocket user chat text | Content sent by another user | Safe sink; do not assign raw HTML. |
| Clipboard/file | Filename containing markup | Displayed literally; parse files per allowed formats. |
| Selector from input | ID containing selector chars | Selects only allowed element; does not alter selector semantics. |
| URL navigation | Out-of-allowlist scheme/host | Does not navigate to forbidden destination. |
| JSON object with unknown fields | Data from cache/API | Parser/adapter accepts only permitted fields. |
| SSR/hydration | Bootstrap field containing markup | Server encodes per context and client uses safe sink. |
| CSP/Trusted Types | Raw HTML string at protected sink | Blocked in supporting browsers, no policy bypass. |

### 23.1. Simple unit test for URL source adapter

~~~javascript
function testDisplayModeParsing() {
  const original = readDisplayModeFromUrl;

  const list = original({ search: "?mode=list" });
  const grid = original({ search: "?mode=grid" });
  const fallback = original({ search: "?mode=unexpected" });

  if (list !== "list" || grid !== "grid" ||
      fallback !== "list") {
    throw new Error("Unexpected display mode");
  }

  let duplicateRejected = false;
  try {
    original({ search: "?mode=list&mode=grid" });
  } catch {
    duplicateRejected = true;
  }
  if (!duplicateRejected) {
    throw new Error("Duplicate mode was accepted");
  }
}
~~~

This test uses `readDisplayModeFromUrl` defined in section 17, does not depend on browser DOM, and needs no real query string. In real codebases, Jest/Vitest or equivalent test frameworks can be used.

### 23.2. Unit test by DOM structure invariant

~~~javascript
function renderName(target, name) {
  if (typeof name !== "string") {
    throw new TypeError("Invalid name");
  }
  target.textContent = name;
}

function testNameDoesNotCreateHtml() {
  const node = document.createElement("div");
  const input = "<strong>Untrusted</strong>";

  renderName(node, input);

  if (node.textContent !== input) {
    throw new Error("Text was modified");
  }
  if (node.querySelector("strong") !== null) {
    throw new Error("Input became HTML node");
  }
}
~~~

The test measures **keeping data in text context**, rather than relying on browser alerts. Tests with jsdom or DOM mocks are a first step; for URL, CSP, Trusted Types, or DOM parser behaviors that vary across browsers, **browser integration tests** are needed.

### 23.3. Integration test for message source

In an authorized test harness, create a test iframe on a simulated origin, send valid and invalid messages, and verify:

~~~text
Arrange:
  - App receives messages from approved iframe.
  - UI #status initially shows "Waiting".
Act:
  - Send message from a different origin.
  - Send message from valid origin but data.text is an object.
  - Send message with valid origin/source/schema, text is "<b>OK</b>".
Assert:
  - First two messages do not update UI.
  - Third message displays literal "<b>OK</b>".
  - DOM has no b element created from text.
  - No API actions occur outside contract.
~~~

**Do not test only HTTP status.** Both source origin and sink reside in the browser; inspect actual DOM, message handling, and actions.

## 24. Planning review and regression for an SPA

A team can execute the workflow in four passes:

1. **Source inventory:** list APIs/routes/state/events/DOM nodes reading external data, along with owners and use cases.
2. **Data-flow tracing:** identify formatters, caches, state stores, custom hooks/services, and components passing data.
3. **Sink classification:** categorize DOM text, HTML, URL, JS evaluation, CSS, selectors, and business actions.
4. **Guardrails/tests:** fix unsafe sinks, add source adapters, schema/URL/message policies, and invariant tests.

### 24.1. Risk prioritization

Paths to prioritize:

- Sources easily controlled from external links, e.g., `location.hash`/`search`.
- `postMessage` receivers lacking origin/source validation.
- API content entered by other users rendered as raw HTML.
- Storage/cached content flowing through HTML-displaying helpers.
- Code using raw messages/URLs to choose actions, modules, or external URLs.
- Legacy code using `document.write`, `innerHTML`, `eval`, `new Function`.

**Do not assume every keyword hit is a real vulnerability.** Inspect source control, transforms, sink context, browser behavior, and privileges.

### 24.2. Modeling custom wrappers

If the project has:

~~~text
getQueryValue()
readWidgetMessage()
getCachedDraft()
formatRichContent()
renderHtml()
navigateByKey()
~~~

then scanners/source inventories must model **both source wrappers and sink wrappers**. Passing data through multiple functions does not strip its origin.

### 24.3. Error paths and fallbacks

Code may use a safe renderer in normal cases yet fall back to `innerHTML` if parsing fails:

~~~javascript
try {
  renderStructuredContent(data);
} catch {
  container.innerHTML = rawContent; // Not recommended.
}
~~~

This is an example of **fail open** at a sink. If data fails schema validation, show an error message using a safe text node, or reject/hide the component. Never fall back to a higher-capability renderer when input is rejected.

## 25. Distinguishing vulnerabilities related to DOM sources

| Phenomenon | Nature | What must be proven? |
| --- | --- | --- |
| DOM-based XSS | Data reaches HTML/JS/URL execution sink | Input can be interpreted as unintended executable syntax. |
| HTML injection without script | Data creates unintended markup/UI | Input-controlled UI or content alteration. |
| DOM clobbering | Markup causes code to read wrong object/property | Impact on downstream logic and sinks. |
| Open redirect | URL input navigates outside policy | Destination can be attacker-controlled out of scope. |
| Selector injection | Input alters CSS selector meaning | Selects wrong node/logic; not automatically XSS. |
| IDOR/BOLA | Client picks resource ID, server lacks authz | Reading/modifying resources outside actor/tenant. |
| Client-side prototype pollution | Raw object merge/property paths affect prototype/state | Affects logic, connected to sink if present. |
| Code injection | String passed into `eval`/`Function` or interpreter | Data becomes program code. |
| SSRF | Backend fetches out-of-policy URL | Network boundary; not automatically DOM XSS. |
| Prompt injection | Content treated by LLM/workflow as privileged instruction | Do not let low-trust sources control tools/policies. |

**The same DOM source can participate in multiple bug classes**, depending on sink and context. Accurate classification helps choose the right defense, rather than applying a generic regex or filter.

## 26. Pre-merge DOM source inspection checklist

1. **Inventory:** Are all sources from URLs, window/document, messages, storage, DOM/forms, network, and workers listed?
2. **Provenance:** Who can control each value, at which step, and within which tenant scope?
3. **Data format:** Are proper parsers (URL/JSON/file) used instead of `eval` or mismatched parsers?
4. **Decode policy:** Is repeated decoding outside contract avoided, and are duplicate parameters defined?
5. **Types:** Do fields have types, enums, lengths, sizes, and schema versions?
6. **Source adapters:** Are raw URL/state/message objects kept from spreading across uncontrolled components?
7. **Message sender:** Does `postMessage` have exact origin/source checks where appropriate?
8. **Message payload:** Does `event.data` have schema, type, action allowlist, and correlation if needed?
9. **Storage:** Is cached/local/session storage data revalidated, account/tenant-scoped, and never treated as privilege?
10. **DOM nodes:** Are `dataset`, `getAttribute`, `textContent` treated as sources when read?
11. **Network:** Are JSON/WebSocket/SSE values from other users still kept as data?
12. **Safe sink:** Does text UI use `textContent`/`createTextNode` instead of raw HTML?
13. **HTML needed:** Does rich HTML have a structured renderer or context-appropriate sanitizer?
14. **URL destination:** Are scheme, origin, route/target, and permissions parsed/allowlisted?
15. **Dynamic selector:** Are raw string selectors avoided or `CSS.escape` used in the right position?
16. **Actions:** Does untrusted data avoid choosing arbitrary functions/modules/code?
17. **Authorization:** Does the frontend avoid deciding backend permissions from URL/state/cookies?
18. **Hydration:** Is SSR/bootstrap data encoded for the right context and prevented from becoming HTML on a second pass?
19. **Transforms:** Is taint tracked across decoding, helpers, state stores, and caches?
20. **Failure mode:** Do parser/validation errors avoid falling back to unsafe sinks?
21. **Defense in depth:** Are CSP/Trusted Types properly supported without weak-policy bypasses?
22. **Tests:** Are there regressions for URLs, fragments, messages, storage, APIs, DOM attributes, and browser behavior?
23. **Observability:** Are source/sink errors and CSP violations logged without exposing tokens/PII?
24. **Dependencies:** Are router, framework, sanitizer, and browser/runtime versions reviewed upon updates?

## 27. Review questions

**Q1.** Why is merely finding `location.hash` in JavaScript insufficient to conclude DOM-based XSS?

**Answer:** `location.hash` is a controllable source. XSS requires a data path to a sink capable of interpreting input as HTML/JS or dangerous syntax. If displayed solely via `textContent`, data stays as text.

**Q2.** Does `URLSearchParams.get("q")` return data already sanitized for HTML?

**Answer:** No. The API only parses query parameters per URL rules. The value still needs contract validation and a safe sink/context-appropriate encoding when displayed or used.

**Q3.** Can `document.referrer` be used as proof that the user came from the login screen?

**Answer:** No. Referrer can be empty/truncated and is not an authentication mechanism. Authorization must rely on session/identity and server-side checks.

**Q4.** Can `postMessage` data be trusted if `event.origin` matches the allowlist?

**Answer:** Not completely. Origin checks help identify the sender source, yet you still must verify `event.source` when appropriate, schema, action permissions, and sink safety. Never pass `event.data` straight into `innerHTML`.

**Q5.** Why must a note read from `localStorage` still be treated as untrusted?

**Answer:** Data may have been created by another user/script and persisted across sessions. Persistence does not sanitize; rendering still requires text nodes or an appropriate rich HTML policy.

**Q6.** Can `textContent` be a source?

**Answer:** Yes. When **writing**, it is a safe text sink; when **reading**, it returns a string that may originate from user/server. If that string is subsequently assigned to `innerHTML`, risk reappears at the new sink.

**Q7.** An ID obtained from `dataset.orderId` is used to call an API. Is validating the ID format on the frontend enough?

**Answer:** No. Validation keeps the request well-formed; the server must still verify the actor/tenant has access rights to that order ID. Otherwise, the flaw can be broken object-level authorization even without XSS.

**Q8.** Why can data arriving via `response.json()` still participate in DOM XSS?

**Answer:** JSON parsing only produces JavaScript values; strings in the response can still be user-generated content. If the frontend passes them to the HTML parser, data can be interpreted as markup.

**Q9.** Why does `CSS.escape(userId)` not prove the entire feature is safe?

**Answer:** It only protects selector fragment syntax. It does not verify the user is permitted to select a specific element/resource or control an action.

**Q10.** A component receives a `banner` prop from the router and passes it to `dangerouslySetInnerHTML`. Where is the source and which layer has the issue?

**Answer:** The source may start at the URL/router; the prop is merely an intermediate data hop. The issue is the path from that source to the raw HTML sink in the component. Switch to text rendering if only text is needed, or use a rich HTML policy/sanitization when markup is genuinely required.

## 28. Remember

**A DOM source is a point where JavaScript reads data that can affect application behavior**, not a "vulnerability" label by itself. URLs, fragments, referrers, window state, `postMessage`, storage, cookies, forms, DOM attributes, network, and worker messages can all carry data from low-trust sources. Data passing through parsers, JSON, caches, framework state, or a same-origin service **does not automatically become authorized or HTML-safe**.

The defense is to **identify who controls the source, parse/validate per contract, trace every transformation to the sink, keep data in text/typed APIs, and check permissions for every action/resource**. For HTML, URL, selector, or JavaScript sinks, apply context-appropriate controls, combine with CSP/Trusted Types, and test real flows. This expresses the module-wide principle of **SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION**: **never let untrusted sources dictate an interpreter's syntax, behavior, or privileges**.
