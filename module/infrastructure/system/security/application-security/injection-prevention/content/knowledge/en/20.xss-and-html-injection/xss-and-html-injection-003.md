# DOM-based XSS: When untrusted data becomes code in the browser

## 1. What is DOM-based XSS?

**DOM-based Cross-Site Scripting (DOM-based XSS)** is a vulnerability that occurs when code running in the browser retrieves data from an **untrusted source** and passes that data into a **DOM sink** or another API capable of interpreting content as HTML, JavaScript, a URL, or executable syntax. Content meant purely as data can then alter page structure, execute scripts, or affect application behavior in unauthorized ways.

The defining characteristic of DOM-based XSS is that the **dangerous operation happens client-side**, within the JavaScript/DOM processing flow. The payload may arrive from the URL, `location.hash`, `location.search`, `postMessage`, storage, API data, or saved text. It **does not necessarily need to be concatenated directly into the HTML response by the server**.

This lesson belongs to the **XSS and HTML injection** chapter in the **SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION** module. The module studies injection when untrusted data is interpreted as commands, queries, or executable syntax; its scope covers SQL/NoSQL, OS command, LDAP, XPath, template, XSS, and prompt injection, along with defenses via parameterization, output encoding, testing, and context-aware controls. Here, the focus is the **trust boundary between JavaScript data and browser interpreters**, choosing safe DOM APIs, and supplementary defensive layers.

### Learning objectives

After this lesson, you will be able to:

1. Explain the **source → transformations → sink → execution** mechanism of DOM-based XSS.
2. Distinguish DOM-based XSS from reflected XSS, stored XSS, and HTML injection that does not lead to script execution.
3. Identify sources such as URLs, messages, storage, and API responses, and sinks such as `innerHTML`, `insertAdjacentHTML`, `document.write`, and `eval`.
4. Use `textContent`, `createElement`, and appropriate DOM APIs to **keep text as text**.
5. Validate schemes/origins/paths before passing data into URL-bearing attributes or navigation APIs.
6. Use sanitization, **Trusted Types**, and **Content Security Policy (CSP)** in their proper roles, without treating them as replacements for fixing sinks.
7. Build tests and review workflows for client-side data flows, including routes, messages, and persisted data.

## 2. DOM, source, and sink: the most critical boundary

The **Document Object Model (DOM)** is the object representation of a document that JavaScript can read and modify. The exact same string can become:

- A harmless **text node** if passed to `textContent`.
- A fragment of **HTML markup** if passed to `innerHTML`.
- A **navigable URL** if passed to `href` or `location`.
- A piece of **JavaScript source** if passed to `eval` or a string-evaluating code API.

Therefore, “already having a string variable” does not mean content will always be treated as data. **The sink determines the grammar in which the string is interpreted**.

~~~mermaid
flowchart TD
    A["Untrusted source: URL, message, storage, API"] --> B["JS reads data"]
    B --> C["Transform: decode, concatenate, template, routing"]
    C --> D{"Which DOM / JS sink?"}
    D -->|"textContent or text node"| E["Browser renders literal text"]
    D -->|"innerHTML or document.write"| F["HTML parser builds nodes from input"]
    D -->|"eval or string-based API"| G["JavaScript interpreter reads input as code"]
    D -->|"href/navigation/script URL"| H["URL parser and navigation behavior"]
    F --> I["May create active content"]
    G --> I
    H --> I
    E --> J["Still need permission and data checks"]
~~~

### 2.1. Data source vs trusted source

A **source** does not have to be direct keystrokes from the current user. Data may travel through multiple steps:

~~~text
URL fragment -> JavaScript router -> state store -> component -> innerHTML
API response -> cache -> formatter -> HTML preview -> insertAdjacentHTML
cross-origin message -> event handler -> DOM update
stored profile name -> backend JSON -> browser render
~~~

A source that has passed through an API or database **does not automatically become trusted**. Every path must be evaluated based on **who controls the content** and **how the final sink handles it**.

### 2.2. One source can reach multiple sinks

A `displayName` value might simultaneously be displayed via a text node, used in an HTML email preview, and used as a URL query parameter. Each path requires its own mechanism. Escaping performed for a URL is not inherently suitable for HTML or JavaScript; HTML sanitization likewise does not authorize a value to become a function name or destination URL.

## 3. How does DOM-based differ from reflected and stored XSS?

Two classifications are commonly used, and they are **not completely mutually exclusive**:

- **Reflected XSS:** a value from a request is reflected into the response in a way that can become executable content.
- **Stored XSS:** a payload is saved somewhere such as a database and served to viewers later.
- **DOM-based XSS:** the vulnerability lies in the **client-side data flow**, where JavaScript/DOM APIs feed a value into a dangerous interpreter.

Examples:

| Scenario | Dangerous point | Useful classification |
| --- | --- | --- |
| Server concatenates raw query param into HTML response | Builds unsafe HTML response | Reflected XSS. |
| Server saves comment then renders raw into HTML | Builds HTML response from stored data | Stored XSS. |
| JavaScript reads URL fragment and assigns to `innerHTML` | Client-side DOM sink | DOM-based XSS. |
| API returns saved name via JSON, JavaScript assigns to `innerHTML` | Client-side DOM sink, source is stored data | **Stored delivery + DOM-based sink** can coexist. |
| JavaScript reads URL parameter then calls `eval` | Client-side JS code-evaluation sink | DOM-based/client-side XSS by source and execution location. |

**Do not conclude “DOM-based means the server is uninvolved.”** The server can provide JSON or HTML containing data, configure CSP, or enforce permissions. However, in the DOM-based code path, turning data into dangerous syntax occurs inside the browser.

### 3.1. HTML injection does not equal XSS in every case

Injecting unauthorized HTML can spoof UI, create phishing forms, or alter links even when no script runs. When HTML injection triggers JavaScript behavior or affects the browser execution context accordingly, it can constitute XSS.

Also do not assume every `<script>` tag inserted into `innerHTML` automatically executes: some insertion/parsing paths prevent script elements from running directly. **That does not prove `innerHTML` is safe**, because event handler attributes, certain URLs, or other active constructs can still create execution paths depending on browser/context.

## 4. Minimal example: URL fragment to innerHTML

Suppose a profile page displays a greeting taken from the URL fragment.

### 4.1. Unsafe version

~~~html
<div id="welcome"></div>
<script>
  const label = decodeURIComponent(location.hash.slice(1));
  document.getElementById("welcome").innerHTML =
    "Hello, " + label;
</script>
~~~

The fragment after `#` is typically handled in the browser and **is not automatically sent to the server as part of normal HTTP requests**. Thus, the server can return the exact same clean HTML while client-side JavaScript feeds the fragment into the HTML parser.

Example test input in a development environment:

~~~text
/profile#<img src=x onerror=alert(1)>
~~~

This string illustrates how markup with an **event handler** can be created at an HTML sink. In real URLs, characters may be percent-encoded; the example is solely to clarify the trust boundary, not for unauthorized testing on other websites.

**Root cause:** `innerHTML` receives untrusted data at an **HTML syntax position**.

### 4.2. Fixing with textContent

~~~html
<div id="welcome"></div>
<script>
  const label = decodeURIComponent(location.hash.slice(1));
  document.getElementById("welcome").textContent =
    "Hello, " + label;
</script>
~~~

`textContent` sets a **text node**. Characters like `<`, `>`, quotes, and strings resembling event handlers are displayed as text, **not interpreted by the HTML parser as elements or attributes**.

In production, you must also handle `decodeURIComponent` throwing on invalid percent-encoding, validate length, and enforce the fragment contract. **However, parsing/input-bounds errors and injection bugs are separate issues:** switching the sink to a text node is the primary defense against HTML interpretation.

### 4.3. Example with a structured fragment

If the application needs a `#name=Alice` fragment, use a suitable parser:

~~~javascript
function renderWelcomeFromHash() {
  const params = new URLSearchParams(location.hash.slice(1));
  const rawName = params.get("name") ?? "";

  if (rawName.length > 100) {
    throw new RangeError("Name is too long");
  }

  document.querySelector("#welcome").textContent =
    "Hello, " + rawName;
}

renderWelcomeFromHash();
window.addEventListener("hashchange", renderWelcomeFromHash);
~~~

`URLSearchParams` parses query-like data; it is **not an HTML sanitizer**. Output must still use `textContent`. Once data has been decoded by the URL parser, do not decode repeatedly in a loop not specified by the contract.

## 5. Common sources in DOM-based XSS

| Source | Reading example | Trust notes |
| --- | --- | --- |
| URL query | `new URLSearchParams(location.search).get("q")` | Anyone opening or sharing a link can choose the query. |
| URL fragment | `location.hash` | Controllable via link; handled client-side, usually not sent to server. |
| URL path | `location.pathname` | May hold route data; distinguish path vs encoded segments. |
| Referrer | `document.referrer` | Depends on referrer policy and navigation source; do not trust as HTML. |
| Window name | `window.name` | Value can persist/change across navigations per browser behavior; do not trust as safe config. |
| Cross-window message | `messageEvent.data` | Sender and content depend on origin/source; must validate both. |
| Web storage | `localStorage.getItem(...)`, `sessionStorage` | Data may have been written by earlier same-origin scripts, extensions, or other flows. |
| JS-readable cookies | `document.cookie` | Not sanitized data and should not be used as HTML source. |
| API response | `response.json()`, `response.text()` | Server return does not guarantee fields are safe HTML; data may be user-stored. |
| Existing DOM | `element.dataset.value`, `input.value` | May originate from server HTML, extensions, or users. |
| Third-party widget | Callback/event/SDK return data | Do not pass straight into HTML or code sinks. |

**Do not apply identical suspicion mechanically to every source.** Exact boundaries depend on architecture, input policies, and actors. Yet whenever content can be influenced by outsiders or low-privilege accounts, treat it as **data** and do not pass it to an interpreter as syntax.

### 5.1. Indirect and second-order sources

A room/order name saved in the database, returned by the backend in JSON, and formatted by the frontend as HTML is a **stored source**. A client-side cache storing markup from a previous load can also create **second-order DOM XSS** when another component reuses it through a dangerous sink.

### 5.2. Do not substitute “authenticated” for safe

An authenticated actor can write content that another actor views. A role permitted to edit a profile does not imply permission to embed scripts into viewers' pages. Authorization and sink safety must be designed **independently**.

## 6. Dangerous sinks in the browser

### 6.1. HTML parsing sinks

| API / property | Purpose | Problem with raw untrusted HTML |
| --- | --- | --- |
| `element.innerHTML` | Replace element's HTML content | HTML parser creates nodes/attributes that may carry active behavior. |
| `element.outerHTML` | Replace entire element with HTML | Creates unintended markup and structure. |
| `element.insertAdjacentHTML(...)` | Insert HTML at specified position | Still parses HTML source from string. |
| `document.write(...)` / `writeln` | Write content into document parser | Risk of HTML/script interpretation and document modification. |
| `DOMParser.parseFromString(html, "text/html")` | Parse HTML into Document | Parsed copy is normally inert for scripts at parse time, yet **does not make untrusted HTML safe when moved into the live DOM**. |
| Framework raw HTML directives | `dangerouslySetInnerHTML`, `v-html`, `{@html}` | Bypasses default escaping; requires separate policy/sanitization. |

With APIs like `innerHTML`, assigning a raw string from an untrusted source is a **pattern requiring review**, not proof that any arbitrary payload executes in every browser. Impact must be tested in the specific context.

### 6.2. JavaScript evaluation sinks

~~~javascript
// UNSAFE if expression/code comes from URL or message.
eval(untrustedSource);
new Function(untrustedSource)();
~~~

These sinks turn strings into **JavaScript source**, without passing through the HTML parser. In the browser, timers accepting string code are also sinks to eliminate:

~~~javascript
// Discouraged: browser may evaluate string as code.
setTimeout(untrustedSource, 1000);

// Better: use a fixed callback.
setTimeout(() => renderKnownState(), 1000);
~~~

If you only need to parse JSON from a response, use `JSON.parse` and a schema instead of `eval`. If choosing an action, use an allowlist dispatch table; do not let input define function names or code.

### 6.3. URL and navigation sinks

Assigning untrusted data to `a.href`, `location.href`, `location.assign(...)`, or window-opening APIs can create risks such as **URL scheme injection**, navigating to disallowed destinations, or open redirects. Not every URL manipulation is XSS; you must determine scheme, browser context, and navigation semantics.

~~~javascript
// RISKY: raw user-chosen URL.
link.href = untrustedUrl;
~~~

You must **parse the URL and enforce scheme/origin/path policy**; HTML escaping is insufficient to block a disallowed scheme.

### 6.4. Event-handler and executable-semantics attributes

~~~javascript
// UNSAFE: attribute name makes this an active sink.
element.setAttribute("onclick", untrustedString);
~~~

`setAttribute` **is not automatically a safe sink** for every attribute. A `title` attribute with plain text is completely different from `onclick`, `srcdoc`, or `href`. Do not let clients arbitrarily choose attribute names and values.

### 6.5. CSS and multi-context sinks

A string inserted into CSS, `style`, `srcset`, HTML attributes, or URLs can carry different semantics depending on browser and parser. Some paths cause **data exfiltration or UI redressing** without necessarily executing JavaScript; they still need separate policies. If the business only allows choosing colors/themes, prefer a **theme token allowlist** rather than accepting raw stylesheets.

## 7. Safe sinks: keeping input in the role of text

### 7.1. textContent and document.createTextNode

~~~javascript
const name = new URLSearchParams(location.search).get("name") ?? "";
const container = document.querySelector("#welcome");

container.textContent = "Hello, " + name;
~~~

This is the direct and usually preferred method when only displaying text. There is no need to manually HTML-escape before setting `textContent`; double-encoding can cause `&lt;` to display as an unwanted literal string.

An equivalent option:

~~~javascript
const node = document.createTextNode(name);
container.replaceChildren(node);
~~~

### 7.2. createElement and assigning known properties

~~~javascript
function buildUserCard(user) {
  if (!user || typeof user !== "object" ||
      typeof user.displayName !== "string" ||
      user.displayName.length > 100) {
    throw new TypeError("Invalid user data");
  }

  const card = document.createElement("article");
  const heading = document.createElement("h2");
  heading.textContent = user.displayName;
  card.append(heading);
  return card;
}

document.querySelector("#profiles").replaceChildren(
  buildUserCard(apiUser)
);
~~~

The key point is that **element names are decided by code**, while input is strictly a text value. If you allow clients to choose tag names, attributes, or an HTML fragment, you reopen control over structure.

### 7.3. Using form controls via value properties

~~~javascript
const input = document.querySelector("#searchTerm");
input.value = userSearchText;
~~~

`input.value` assigns a **form control's value**, without parsing as HTML. Even so, the input value may be passed into other sinks upon submission or rendering; **do not promote the data's trust level** to trusted after this step.

### 7.4. textContent differs from innerText in purpose

`innerText` reflects text according to layout/rendering semantics and can interact with style/layout; `textContent` directly manipulates text node content. When simply inserting a string from an untrusted source, `textContent` is generally clearer and less layout-dependent.

## 8. Building markup UI without innerHTML

If a user's name needs to be bold, **there is no need to construct an HTML string**.

### 8.1. Anti-pattern

~~~javascript
// UNSAFE: name enters the HTML parser.
box.innerHTML =
  "<strong>" + name + "</strong> logged in.";
~~~

### 8.2. Replacing with DOM construction

~~~javascript
function showLogin(box, name) {
  if (typeof name !== "string" || name.length > 100) {
    throw new TypeError("Invalid name");
  }

  const strong = document.createElement("strong");
  strong.textContent = name;

  box.replaceChildren(
    strong,
    document.createTextNode(" logged in.")
  );
}
~~~

The `<strong>` structure is **defined by the developer**, while `name` goes into a **text sink**. Data containing `<img ...>` displays as characters without creating an image or event handler.

### 8.3. Using classes instead of raw CSS

~~~javascript
const allowedThemes = new Set(["light", "dark", "contrast"]);

function setTheme(element, requestedTheme) {
  if (!allowedThemes.has(requestedTheme)) {
    throw new TypeError("Unsupported theme");
  }

  element.classList.remove("theme-light", "theme-dark", "theme-contrast");
  element.classList.add("theme-" + requestedTheme);
}
~~~

The theme name only selects a **fixed allowlisted class**. This is far more appropriate when the feature does not require users to write CSS.

## 9. Each output context has different rules

This is why you cannot “escape once for everywhere.”

| Context / sink | How is data interpreted? | Priority strategy |
| --- | --- | --- |
| Text node | DOM text | `textContent`, `createTextNode`. |
| HTML fragment | Markup/DOM structure | Reject raw HTML; if mandatory, HTML-sanitize and apply limits. |
| Standard HTML attribute | Attribute value | Assign **fixed and safe** property/attribute after type validation. |
| URL in `href`/`src` | Scheme, authority, path | Parse URL, allowlist scheme/origin/resource, then assign property. |
| JavaScript string/code | JS source | Do not interpolate raw strings into code; use data serialization/API. |
| CSS/style | CSS grammar | Class/theme token, or separate CSS parser/policy if needed. |
| JSON | Typed data | `JSON.parse` + schema, never `eval`. |

### 9.1. Why HTML encoding is insufficient for URLs

A URL string can contain zero `<` or `>` characters yet still use a disallowed scheme. HTML escaping only preserves HTML structure, not URL semantics.

### 9.2. Why URL encoding is insufficient for HTML

`encodeURIComponent` encodes a URL component. It is **not an HTML sanitizer**. Having been percent-encoded does not guarantee a string will not later be decoded and passed to `innerHTML`.

### 9.3. Why JavaScript escaping is unnecessary when using textContent

If text is assigned directly into a text node, the browser does not parse it as JavaScript or HTML. Manually building a “JS-escaped” string can corrupt data and confuse developers about context. **Choosing a safe sink is usually stronger than trying to escape for an interpreter that does not need to be invoked.**

## 10. URL validation before attaching links

Many applications let users add links. This use case differs from a text node: you must define **which URLs are permitted for navigation**.

### 10.1. Example restricting to HTTPS and a fixed domain

~~~javascript
function validateHelpLink(rawUrl) {
  if (typeof rawUrl !== "string" || rawUrl.length > 2048) {
    throw new TypeError("Invalid URL");
  }

  let parsed;
  try {
    parsed = new URL(rawUrl);
  } catch {
    throw new TypeError("Malformed URL");
  }

  if (parsed.protocol !== "https:" ||
      parsed.hostname !== "docs.example.test" ||
      parsed.port !== "" ||
      parsed.username !== "" ||
      parsed.password !== "") {
    throw new TypeError("URL is outside the allowlist");
  }

  return parsed.href;
}

function setHelpLink(anchor, rawUrl) {
  anchor.href = validateHelpLink(rawUrl);
  anchor.textContent = "View guide";
}
~~~

This is an example of a **fixed policy**: accepting only HTTPS to the hypothetical host `docs.example.test` on the default port. If the product allows multiple domains/ports or relative URLs, a dedicated policy is required. Do not use `includes("example.test")` or `endsWith("example.test")` checks lacking domain boundaries, as they can accept unintended hostnames.

**Note:** URL hosts are normalized by the URL parser; for sensitive systems also inspect redirect chains, target origins, DNS/IPs, and resource authorization per API. A URL allowed as a link **does not mean it is safe for the backend to fetch**; server-side fetches require additional SSRF protection.

### 10.2. Internal links via route allowlist

When supporting only known internal application routes, mapping a business key is simpler:

~~~javascript
const routes = Object.freeze({
  home: "/",
  profile: "/account/profile",
  help: "/help"
});

function navigateTo(key) {
  if (!Object.hasOwn(routes, key)) {
    throw new TypeError("Unsupported destination");
  }
  location.assign(routes[key]);
}
~~~

Users pick `profile`/`help` rather than choosing a scheme or raw URL. You still must check permissions on the target page/endpoint; a client-side route allowlist is not server-side authorization.

## 11. postMessage: validate sender and message structure before rendering

`window.postMessage` enables windows/frames to communicate, including cross-origin when parties use the API properly. A `message` event contains `data`, `origin`, and `source`. **Never assume every message is trusted simply because it arrives via a browser event**.

### 11.1. Anti-pattern

~~~javascript
window.addEventListener("message", (event) => {
  document.querySelector("#notice").innerHTML = event.data;
});
~~~

The code fails to check the sender and passes the raw message into an HTML sink. Two trust boundaries are skipped.

### 11.2. Verify origin, source, schema, and use a safe sink

~~~javascript
const allowedOrigin = "https://widget.example.test";
const widgetFrame = document.querySelector("#trustedWidget");
const notice = document.querySelector("#notice");

window.addEventListener("message", (event) => {
  if (event.origin !== allowedOrigin) return;
  if (event.source !== widgetFrame.contentWindow) return;

  const data = event.data;
  if (!data || typeof data !== "object" || Array.isArray(data)) {
    return;
  }
  if (data.type !== "status-text" ||
      typeof data.text !== "string" ||
      data.text.length > 200) {
    return;
  }

  notice.textContent = data.text;
});
~~~

Here:

- `origin` is compared **strictly** by scheme, host, and port as an origin string, not via loose `endsWith`.
- `source` must match the expected window/frame, narrowing the sender.
- `data` is validated as a typed object with `type` matching the contract.
- `textContent` keeps message text as data.

**Checking `event.origin` alone is not sufficient to prove a message is authorized in every workflow.** Same-origin scripts in an iframe or iframe state after navigation can change; services must design message identity/authorization, nonces, or correlation when the use case requires.

### 11.3. Restrict targetOrigin when sending messages too

~~~javascript
widgetFrame.contentWindow.postMessage(
  { type: "set-theme", theme: "light" },
  "https://widget.example.test"
);
~~~

Avoid using targetOrigin `"*"` when messages carry sensitive data or workflows require restricting recipients. An allowlisted origin **does not make message content safe HTML**; you must still choose the sink according to data type.

## 12. Client-side routing, query, and fragment

Single-page applications often use the URL to select routes, tabs, filters, or page titles. Routing is a legitimate use case, yet you must separate **route identifiers** from **raw template/HTML content**.

### 12.1. Select view by enum

~~~javascript
const tabs = new Map([
  ["overview", document.querySelector("#overviewPanel")],
  ["activity", document.querySelector("#activityPanel")],
  ["settings", document.querySelector("#settingsPanel")]
]);

function showTabFromUrl() {
  const params = new URLSearchParams(location.search);
  const requestedTab = params.get("tab") ?? "overview";

  const selected = tabs.has(requestedTab) ? requestedTab : "overview";
  for (const [name, panel] of tabs) {
    panel.hidden = (name !== selected);
  }
}
~~~

The URL only **selects among fixed panels**. Do not construct `"<div id='" + tab + "'>"` and assign to `innerHTML`; do not load arbitrary scripts/modules from `tab`.

### 12.2. Decode at the right layer then validate

`URLSearchParams` already handles query string percent-encoding rules. If another layer calls `decodeURIComponent` multiple times or HTML-decodes and then renders as markup, a string that started as data can become structure after transformation. Define:

1. Which URL parser is responsible for parsing/percent-decoding?
2. What type and length does each field have?
3. Do transformations preserve “data” semantics?
4. Does the final sink re-parse HTML/JS/URL?

**Do not use encoded input as proof of safety.** Sink defenses must be applied after transformations before the result reaches an interpreter.

### 12.3. Browser history API is not a sanitizer

`history.pushState`, `history.replaceState`, and `location` modify URL/state under their own rules; they are not responsible for sanitizing data for HTML rendering. A “stored” route state still requires a safe sink if later displayed.

## 13. Storage, APIs, and DOM data: “stored” does not mean trusted

Suppose an application saves a user-entered note:

~~~javascript
localStorage.setItem("note", untrustedNote);
~~~

Then on a later page load:

~~~javascript
// UNSAFE: note is still untrusted data.
document.querySelector("#note").innerHTML =
  localStorage.getItem("note") ?? "";
~~~

This is a **stored → DOM sink** path. Having passed through storage does not turn the note into trusted HTML.

Fix:

~~~javascript
document.querySelector("#note").textContent =
  localStorage.getItem("note") ?? "";
~~~

### 13.1. Do not treat localStorage as secure secret storage

In an XSS scenario, script running in the origin can access many APIs and data allowed to the application, including data readable via JavaScript. Therefore, besides fixing DOM sinks, review how tokens/PII are stored, apply least privilege, and review data-sharing paths across same-origin applications.

`HttpOnly` cookies can restrict JavaScript from reading cookies directly, yet **do not render XSS harmless**: script in a valid origin can still perform actions allowed by the logged-in session without additional protections.

### 13.2. An API returning JSON with the right content type can still be fed into HTML wrongly

~~~javascript
const response = await fetch("/api/profile");
const profile = await response.json();

// UNSAFE if displayName originates from a user.
document.querySelector("#profileName").innerHTML =
  profile.displayName;
~~~

A JSON response only defines **transport/data format**. When `profile.displayName` is passed to the HTML parser, data can become syntax. Fix with `textContent` and schemas to avoid unexpected types/values.

### 13.3. DOM datasets and attributes are also sources

~~~javascript
const label = document.querySelector("#widget").dataset.label;
document.querySelector("#title").textContent = label ?? "";
~~~

`data-label` may have been server-rendered from another source or updated by a script. Do not assume that because it is “already in the DOM” it is safe HTML. If forwarding to a URL, validate the URL; if forwarding to text, use a text sink.

## 14. DOM clobbering: element naming bugs can affect JavaScript logic

**DOM clobbering** is a situation where markup creates elements/attributes that cause JavaScript code to unintentionally read a DOM object or unexpected value via `id`/`name` or implicit lookups. It can become a link in an XSS chain or logic flaw, especially when an application permits a degree of user-controlled HTML.

Example design prone to ambiguity:

~~~javascript
// RISKY when global properties can be influenced by the DOM.
const config = window.appConfig || { destination: "/home" };
navigateTo(config.destination);
~~~

Do not assume `window.appConfig` is always a trusted configuration object if code does not control its assignment source and DOM environment.

Better:

~~~javascript
// Configuration isolated from global properties that DOM can influence.
const appConfig = Object.freeze({
  destination: "/home"
});

navigateTo(appConfig.destination);
~~~

When reading the DOM, use known selectors/references and validate type/state. If rich HTML is permitted, the sanitizer must also enforce policies on `id`/`name` and nodes/attributes that could affect code; avoid APIs relying on global object properties derived from markup.

**Distinction:** DOM clobbering is not identical to DOM-based XSS. It can act as an **enabling condition** leading to a dangerous sink. Do not report every DOM clobbering finding as XSS without a concrete path to code execution or specific security impact.

## 15. When rich HTML is genuinely needed: context-aware sanitization

Some products need to render rich-text content such as articles, product descriptions, notes with bold text, or a limited set of HTML tags. In such cases, `textContent` does not satisfy the requirement; however, **you should still never pass raw user HTML into `innerHTML`**.

Safer strategies in order of preference:

1. Store content as a **structured document/DSL** with allowlisted components; the renderer builds DOM using fixed nodes.
2. If HTML must be accepted, use a **maintained HTML sanitizer with a configured policy** for tags, attributes, URL schemes, DOM clobbering, SVG/MathML, and custom elements.
3. Restrict where HTML is permitted to render; do not reuse sanitized HTML outputs as code, CSS, URL, or attribute sources.
4. Combine CSP/Trusted Types, validation, and real-browser testing.
5. Do not alter sanitized HTML strings by concatenating unprotected data.

### 15.1. Using DOMPurify to sanitize HTML per policy

DOMPurify is a widely used library for sanitizing HTML/SVG/MathML in supported environments. Illustrative example using a library installed from a trusted source in the right runtime:

~~~javascript
import DOMPurify from "dompurify";

function renderApprovedRichText(container, rawHtml) {
  if (typeof rawHtml !== "string" || rawHtml.length > 10000) {
    throw new TypeError("Invalid HTML content");
  }

  const cleanHtml = DOMPurify.sanitize(rawHtml, {
    USE_PROFILES: { html: true },
    ALLOWED_TAGS: ["p", "strong", "em", "ul", "ol", "li", "br"],
    ALLOWED_ATTR: []
  });

  // Use HTML sink only because this is a rich HTML feature
  // with sanitizer/policy; for normal text, use textContent.
  container.innerHTML = cleanHtml;
}
~~~

**Limitations to understand:**

- A sanitizer only protects within its **configured scope and intended context**; do not treat `cleanHtml` as safe for `eval`, CSS, JavaScript strings, or URLs.
- If the app enforces CSP **Trusted Types**, assigning a string directly to `innerHTML` may be rejected; use a suitable **TrustedHTML policy** as in section 16.
- Use a minimal tag set when the product only needs basic rich text. Cases needing links, images, or complex HTML require separate URL/resource policies.
- Libraries and dependencies must stay updated; if using DOMPurify server-side, ensure a safe supported DOM implementation/version.
- Do not treat a sanitizer as defense against authorization bugs, data leakage, SSRF, or resource exhaustion.

### 15.2. If links are needed, validate link destinations too

When permitting `<a href="...">`, the sanitizer must have matching scheme and attribute policies. Depending on the use case, restricting **origin** or domain may be necessary rather than merely banning dangerous schemes. Do not rely on homemade regex to parse HTML and strip allegedly dangerous tags.

### 15.3. “Sanitize then concatenate” can introduce new bugs

~~~javascript
// DISCOURAGED: untrusted title is concatenated after sanitization.
const cleanHtml = DOMPurify.sanitize(untrustedRichText);
container.innerHTML = cleanHtml + "<h2>" + untrustedTitle + "</h2>";
~~~

The solution is to create the additional heading with DOM APIs:

~~~javascript
const heading = document.createElement("h2");
heading.textContent = untrustedTitle;
container.append(heading);
~~~

If sanitized rich HTML must also be used, manage the sink properly and configure Trusted Types. **One sanitized value does not automatically make values concatenated afterward safe.**

## 16. Trusted Types: constraining certain DOM sinks to approved values

**Trusted Types** is a browser mechanism that helps restrict passing **arbitrary strings** directly into certain dangerous HTML- and script-related sinks. When supported and enforced via CSP, sinks like `innerHTML` can require a type such as `TrustedHTML` instead of a raw string.

Trusted Types does not sanitize HTML on its own. It forces the application to produce values through a **policy**; safety depends on the logic inside that policy.

### 16.1. Example creating a policy with a sanitizer

~~~javascript
import DOMPurify from "dompurify";

const trustedPolicy = window.trustedTypes?.createPolicy(
  "app-html",
  {
    createHTML: (rawInput) => DOMPurify.sanitize(rawInput, {
      USE_PROFILES: { html: true },
      RETURN_TRUSTED_TYPE: false
    })
  }
);

function setRichHtml(element, rawInput) {
  if (typeof rawInput !== "string" ||
      rawInput.length > 10000) {
    throw new TypeError("Invalid HTML");
  }

  if (trustedPolicy) {
    element.innerHTML = trustedPolicy.createHTML(rawInput);
  } else {
    // Fallback still uses sanitizer; never fall back to raw input.
    element.innerHTML = DOMPurify.sanitize(rawInput, {
      USE_PROFILES: { html: true }
    });
  }
}
~~~

**Explanation:** `RETURN_TRUSTED_TYPE: false` is used inside the `createHTML` callback because the callback is expected to return a sanitized string for the policy to construct a `TrustedHTML`. In other integrations, DOMPurify can return a TrustedHTML directly when configured and supported by the runtime. Choose a consistent integration approach for your actual version.

### 16.2. Illustrative CSP example

~~~http
Content-Security-Policy: script-src 'self' 'nonce-{RANDOM_PER_RESPONSE}'; object-src 'none'; base-uri 'none'; require-trusted-types-for 'script'; trusted-types app-html
~~~

`{RANDOM_PER_RESPONSE}` is an **illustrative placeholder**, not a nonce permitted for verbatim production use. Each response needs a properly formatted, unpredictable nonce matching the permitted scripts.

In browsers supporting Trusted Types enforcement, `require-trusted-types-for 'script'` restricts raw strings at a set of sinks. `trusted-types app-html` restricts the policy names that may be created. Do not open wide policies that simply return raw input without sanitizing: that defeats the control's purpose.

### 16.3. Limitations of Trusted Types

- **Browser support is uneven**; check support and fallback plans. Do not assume this policy is enforced by every browser.
- Trusted Types mainly targets **specific injection sinks**; it does not validate message origins, destination URLs, or data permissions.
- A `TrustedHTML` produced by a weak policy can still be dangerous.
- Do not grant policy creation rights arbitrarily to untrusted modules.
- Do not write a “bypass” policy just to silence errors without fixing the data flow.
- Test policies in **Report-Only before enforcing** if the application has many legitimate `innerHTML` assignments.

For most text in the UI, **`textContent` remains a simpler solution than TrustedHTML**.

## 17. CSP: mitigating XSS impact, not replacing source-to-sink fixes

**Content Security Policy (CSP)** helps browsers restrict script sources and certain dangerous activities. A `script-src` policy using appropriate nonces/hashes—without enabling `unsafe-inline` and `unsafe-eval` unless required—can limit many forms of script execution.

~~~http
Content-Security-Policy: default-src 'self'; script-src 'self' 'nonce-{RANDOM_PER_RESPONSE}'; object-src 'none'; base-uri 'none'
~~~

This is an **illustrative** skeleton. A production policy must also account for `connect-src`, `img-src`, `style-src`, `frame-ancestors`, `form-action`, and directives suited to the use case. Nonces must be generated freshly and randomly and applied only to authorized scripts.

### 17.1. Why CSP is not sufficient alone

- Policies may be insufficiently strict or relaxed for legacy code compatibility.
- CSP does not guarantee preventing all **HTML injection, UI manipulation, data exfiltration**, or business-logic abuse.
- It does not protect sinks identically across all browsers/runtimes.
- It does not replace **authorization** or URL policies.
- If the application keeps assigning untrusted strings to `innerHTML`, the trust boundary flaw still exists even if one specific payload is blocked by CSP.

### 17.2. Step-by-step rollout

1. Inventory inline scripts, event handlers, and HTML/JS sinks.
2. Fix flows that can use text nodes or DOM construction.
3. Apply CSP **Report-Only** and observe violation reports.
4. Remove `unsafe-inline`/`unsafe-eval` dependencies; move legitimate scripts to nonces/hashes or trusted-origin modules.
5. Add Trusted Types policies when supported by the platform and needed to reduce risk from remaining HTML sinks.
6. Enforce the policy, test target browsers, and measure impact during rollout.
7. Do not log full URLs containing sensitive data in CSP reports unnecessarily.

**CSP is defense in depth**, not a mechanism that makes arbitrary strings safe data.

## 18. Guidance by frontend framework

Frameworks normally auto-encode data in **text interpolation**, yet almost all have escape hatches for raw HTML. When reviewing DOM-based XSS, inspect **the exact API and version**, rather than relying solely on the framework name.

### 18.1. React

React normally renders text via JSX expressions as text nodes:

~~~jsx
function ProfileName({ name }) {
  return <p>{name}</p>;
}
~~~

When `name` is a string, React escapes text to avoid treating it as raw markup. Conversely:

~~~jsx
// RISKY if htmlContent lacks policy/sanitization.
function RichContent({ htmlContent }) {
  return (
    <div dangerouslySetInnerHTML={{ __html: htmlContent }} />
  );
}
~~~

`dangerouslySetInnerHTML` bypasses the text-escaping mechanism. Use it only for rich HTML needs with an appropriate sanitizer/policy. Also validate URL props like `href` or `src` per contract; **JSX text encoding does not replace a URL allowlist**.

### 18.2. Vue

Interpolation normally renders text:

~~~vue
<template>
  <p>{{ displayName }}</p>
</template>
~~~

The `v-html` directive allows content to be inserted as HTML:

~~~vue
<!-- RISKY if htmlContent is uncontrolled. -->
<template>
  <div v-html="htmlContent"></div>
</template>
~~~

Do not pass raw user HTML into `v-html`. If rich text is needed, use component structures or an official sanitizer and verify versions/configurations.

### 18.3. Angular

Angular template interpolation such as:

~~~html
<p>{{ displayName }}</p>
~~~

normally places data in a text context. Angular also has sanitization for certain binding contexts, yet **you should not assume every context and every bypass method are safe**. Specifically, APIs like `DomSanitizer.bypassSecurityTrustHtml` indicate **the developer intentionally trusts a value**; do not call them on untrusted data just to suppress warnings.

When HTML is needed, use framework mechanisms with clear policies, verify versions, and do not bypass the sanitizer by declaring raw sources trusted.

### 18.4. Svelte

Normal text interpolation:

~~~svelte
<p>{displayName}</p>
~~~

Svelte also has raw HTML syntax:

~~~svelte
<!-- RISKY if rawHtml comes from an untrusted source. -->
<div>{@html rawHtml}</div>
~~~

This is a sink requiring review and sanitization/capability policy if genuinely necessary.

### 18.5. Web components, template literals, and DOM libraries

Any helper that ultimately calls `innerHTML` or constructs markup from template literals interpolating raw user data requires inspection. With libraries offering **text binding** or default-escaped template parts, prefer those and avoid directives equivalent to `unsafeHTML`.

**General rule:** Frameworks help prevent many default mistakes, yet **escape hatch + untrusted source** remains a combination requiring threat modeling.

## 19. Case study: search highlighting without innerHTML

A search page displays results with the keyword highlighted. A common yet unsafe approach:

~~~javascript
// UNSAFE: resultText or term may be untrusted.
preview.innerHTML =
  resultText.replace(term, "<mark>" + term + "</mark>");
~~~

If `resultText` or `term` contains markup, assigning HTML can turn data into unintended DOM nodes. Replace with DOM construction.

### 19.1. Safe way to create highlighting

~~~javascript
function highlightFirstMatch(container, fullText, term) {
  if (typeof fullText !== "string" ||
      typeof term !== "string") {
    throw new TypeError("Expected strings");
  }
  if (fullText.length > 10000 || term.length > 100) {
    throw new RangeError("Input is too large");
  }

  if (term === "") {
    container.textContent = fullText;
    return;
  }

  const position = fullText.indexOf(term);
  if (position === -1) {
    container.textContent = fullText;
    return;
  }

  const before = document.createTextNode(
    fullText.slice(0, position)
  );
  const mark = document.createElement("mark");
  mark.textContent = fullText.slice(
    position, position + term.length
  );
  const after = document.createTextNode(
    fullText.slice(position + term.length)
  );

  container.replaceChildren(before, mark, after);
}
~~~

This example only highlights the **first occurrence** using case-sensitive comparison to focus on the data–HTML boundary. Real systems may need Unicode-aware search, multiple matches, and accessibility, yet can still be built with code-created nodes **without concatenating HTML from raw input**.

### 19.2. Key invariants

- `term` only determines **which text content is highlighted**, not tags/attributes.
- The `mark` tag is a developer-defined constant.
- `fullText` is text, never HTML-parsed.
- If `term` is not found, data still goes strictly to `textContent`.
- No need to blacklist `<`, `>`, quotes, or asterisks in `term`.

## 20. Another scenario: notifications from an iframe

Suppose a widget iframe sends order status to the parent application. The app wants to display `"Processed"` without letting the widget supply HTML or invoke arbitrary actions.

A good contract:

~~~json
{
  "type": "order-status",
  "orderId": "ORD-123",
  "status": "processed"
}
~~~

Steps:

1. Check `event.origin` and `event.source` against the expected iframe.
2. Validate object schema and length/characters if needed.
3. Verify `orderId` corresponds to an order the viewer is authorized to see.
4. Allowlist `status` values such as `pending`, `processed`, `failed`.
5. Map status to **application-defined message text**.
6. Assign via `textContent`, not via HTML parsing.

~~~javascript
const STATUS_TEXT = Object.freeze({
  pending: "Processing",
  processed: "Processed",
  failed: "Failed"
});

function applyStatusMessage(data, target) {
  if (!data || data.type !== "order-status" ||
      !Object.hasOwn(STATUS_TEXT, data.status)) {
    throw new TypeError("Unsupported message");
  }

  // Authorization for orderId must be checked in a separate layer.
  target.textContent = STATUS_TEXT[data.status];
}
~~~

**Origin verification does not replace authorization.** An iframe from a valid origin does not get to pick arbitrary order IDs; and an authorized message must still go through a safe sink when rendered.

## 21. Defense in depth for DOM-based XSS

| Defensive layer | Purpose | Limitations |
| --- | --- | --- |
| **Safe DOM sinks** | Keep data as text/nodes/values | Does not automatically check URLs or access permissions. |
| **Schema/type validation** | Block invalid types, lengths, enums, or structures | Does not make `innerHTML` with raw strings safe. |
| **Context-specific encoding** | Protect target sink's grammar | Must be applied for the right context and at the right time. |
| **HTML sanitization** | Allow a limited HTML subset when business needs it | Does not replace URL/SSRF/authorization policies; requires proper config. |
| **Trusted Types** | Reduce raw strings entering certain injection sinks | Limited browser support; policies can be miswritten. |
| **CSP** | Restrict script execution capability | Does not fix data flows or block all HTML/UI attacks. |
| **Message origin/source checks** | Narrow event/message sources | Content still needs schema validation and a safe sink. |
| **Authorization** | Prevent reading/writing out-of-scope actor/tenant/action data | Does not replace XSS prevention. |
| **Least privilege/secret handling** | Reduce impact of unintended script execution | Does not make an app immune once XSS occurs. |
| **Tests/monitoring** | Catch regressions and rarely used routes | Does not replace fixing source-to-sink flaws. |

### 21.1. Prefer fixing the root cause over filtering payloads

If you only want to display text, a PR changing:

~~~javascript
element.innerHTML = userValue;
~~~

to:

~~~javascript
element.textContent = userValue;
~~~

eliminates an **entire class of HTML interpretation issues at the sink**. This approach is stronger than adding multiple regexes to strip `<script>` or `onerror`, because browsers support diverse HTML/attribute/encoding syntaxes.

### 21.2. Do not use a WAF as primary defense

DOM-based XSS can use fragments not sent in HTTP requests, data in storage, or cross-window messages. Thus a server-side WAF **may never see the actual source entering the DOM sink**. WAFs, HTTP validation, and logging can assist, yet do not replace code review and fixing client-side sinks.

### 21.3. Reducing impact if XSS still occurs

Applications should avoid keeping secrets in JS-accessible storage unnecessarily; use proper session, CSRF defense, authorization, and API permissions. CSP restricts scripts per policy, and logging/auditing helps detect abnormal behavior. However, **XSS running in a valid origin context can leverage many permissions of the session**, so these layers must not delay fixing sinks.

## 22. Testing: prioritize the invariant that data is not HTML-parsed

Test in development, staging, or authorized environments. You do not need to prove a flaw by exposing data: you can measure **DOM structure**, event flows, CSP violations, and unintended API calls.

### 22.1. Source-to-sink matrix

| Test case | Input | Outcome to prove |
| --- | --- | --- |
| Query containing HTML chars | `?name=<b>Alice</b>` | Text renders literally; no `b` element created from data. |
| Fragment containing markup | `#name=<img ...>` | No elements/handlers created outside defined structure. |
| Value containing quotes | String with `'` and `"` | Does not alter HTML attributes or JS source. |
| Unicode and brackets | Emoji, special chars, combining chars | Preserves text without turning into markup. |
| Percent-encoded query | Encoded input through router | After parsing, still goes into safe sink. |
| Stored data | API returns note/profile string | Client does not pass it into raw HTML. |
| localStorage | Existing value containing markup | Does not become an element on reload. |
| Foreign postMessage origin | Spoofed message from different origin | Does not update DOM or state. |
| Valid-origin postMessage, bad schema | Payload missing type/fields | Rejected before sink. |
| Abnormal URL | Scheme/host outside allowlist | Not attached as link/navigation. |
| Valid rich HTML | `<strong>Hi</strong>` | Creates only policy-permitted tags/attributes. |
| Rich HTML with handler | HTML containing event attribute | Sanitizer strips active constructs per policy. |
| Framework raw HTML directive | User prop passed to raw HTML | Does not bypass sanitizer/approval. |
| Trusted Types enforcement | Attempt assigning raw string to protected sink | Blocked in supported browsers; valid app uses policy. |
| CSP | Out-of-policy inline script | Not executed, appropriately reported. |
| DOM clobbering | HTML with id/name matching config names | Does not alter config objects/permissions/sinks. |
| Cross-tenant data | Tenant B's profile/note | User A cannot read/edit B, even if markup is safe. |

### 22.2. Unit test for safe DOM construction

~~~javascript
function testShowLogin() {
  const target = document.createElement("div");
  const userInput = "<img src=x onerror=alert(1)>";

  showLogin(target, userInput);

  const strong = target.querySelector("strong");
  if (!strong) throw new Error("Missing strong element");
  if (strong.textContent !== userInput) {
    throw new Error("Text content changed");
  }
  if (target.querySelector("img") !== null) {
    throw new Error("Untrusted markup became an image");
  }
}
~~~

This test relies on `showLogin` from section 8. It inspects **DOM structure** instead of waiting for an alert to appear. jsdom or simulated DOM tests can verify shape, yet **do not replace browser integration tests** for CSP, URL behavior, and concrete HTML parsing.

### 22.3. Integration test with a real browser

Example using Playwright (paths and selectors are illustrative placeholders to adapt to your application):

~~~javascript
import { test, expect } from "@playwright/test";

test("profile fragment is displayed as text", async ({ page }) => {
  const sample = "<b>Untrusted</b>";
  const fragment = "#name=" + encodeURIComponent(sample);

  await page.goto(
    "http://localhost:3000/profile" + fragment
  );

  const target = page.locator("#welcome");
  await expect(target).toContainText(sample);
  await expect(target.locator("b")).toHaveCount(0);
});

test("unapproved URL is rejected", async ({ page }) => {
  await page.goto("http://localhost:3000/links");

  // Adapt test fixture to the application's API.
  const decision = await page.evaluate(() => {
    try {
      validateHelpLink("javascript:alert(1)");
      return "allowed";
    } catch {
      return "rejected";
    }
  });

  expect(decision).toBe("rejected");
});
~~~

**Note on test self-containment:** these two tests depend on the app having the route and a `validateHelpLink` function accessible from the test page. For real E2E tests, trigger public UI/APIs rather than directly invoking global helpers absent from production pages. The goal here is to illustrate **observable invariants**: displayed text, non-creation of nodes, and rejection of out-of-policy URLs.

### 22.4. Testing multi-step rendering cases

Some bugs surface only after a string goes through multiple transformations:

~~~text
URLSearchParams
   -> router state
   -> localStorage
   -> shared formatting helper
   -> framework component
   -> raw HTML directive
~~~

Test **the entire real path**. A unit test on the formatter does not prove the final component avoids `innerHTML`. Design tests simulating route changes, refreshes, message events, and data fetches.

### 22.5. Checking side effects instead of only HTTP status

An HTTP 200/400 is insufficient to conclude whether the browser ran unintended code/navigation. Integration tests should capture:

- Actual DOM nodes/attributes after rendering.
- Browser console and CSP/Trusted Types violations.
- Out-of-allowlist navigation or network requests.
- Unexpected API actions invoked within the test session.
- Interactions across frames/origins and message sources.

For complex systems, use a browser security test harness and mock data to avoid affecting real data.

## 23. Code review: find sources and trace to sinks

Searching for API names is a first step, yet you must reconstruct the **data flow**.

### 23.1. Starting points to inventory

**Sources:**

~~~text
location.hash / location.search / location.pathname
document.URL / document.referrer
window.name / postMessage event.data
localStorage / sessionStorage / cookies
fetch / XMLHttpRequest / WebSocket data
DOM input.value / dataset / third-party SDK
~~~

**Sinks:**

~~~text
innerHTML / outerHTML / insertAdjacentHTML
document.write / DOMParser.parseFromString
eval / Function / string timers
event-handler attributes
href / srcdoc / navigation APIs
framework raw-HTML features
HTML-to-PDF / rich-preview adapters
~~~

This list is **not exhaustive for every browser/framework**. A library may wrap `innerHTML` inside a helper named `renderContent`; inspect implementations or trace runtime sinks.

### 23.2. Key review questions

1. Can this input come from a URL shared by someone else or API data entered by a user?
2. What decoding, storage, interpolation, or transformations has it undergone?
3. Does the sink expect **text, HTML, URL, CSS, or JavaScript**?
4. Is there a safe API for the same feature?
5. If rich HTML is mandatory, is the sanitizer/policy tested and applied **right at the sink**?
6. Is data assigned to `href`, `srcdoc`, `onclick`, or dynamic attribute names?
7. Does `postMessage` verify origin/source/schema and authorization?
8. Does the framework use raw HTML directives/escape hatches?
9. Are CSP/Trusted Types actually enforced or only reporting/configured on some browsers?
10. Are there untested browser routes, previews, Shadow DOM, iframes, or legacy widgets?
11. Is data from database/storage rendered a second time as HTML/template?
12. On parse errors or missing fields, is there a “quick” fallback to `innerHTML`?

### 23.3. Desired outcome of a fix

A good PR should prove at least:

- No raw untrusted data reaches unsafe sinks along the fixed path.
- Data fields have proper types, bounds, and permissions.
- The UI still works with text containing special characters.
- Complex URLs/HTML, if permitted, have explicit policies.
- Regression tests run against sources actually controllable by external actors.
- No new dangerous capabilities are opened via sanitizer bypasses or overly permissive Trusted Types default policies.

## 24. Incident response and recurrence prevention

When a DOM-based XSS path is discovered:

1. **Pinpoint exact source and sink:** URL fragment, query, message, or stored data; ultimately entering `innerHTML`, JS evaluation, URL attribute, or which API?
2. **Assess controllability:** who can supply data to the source, what victim interaction is needed, are privileges required?
3. **Assess impact:** what actions can script perform in the origin, which JS-readable data is accessible, what network/destinations exist?
4. **Contain:** if needed, temporarily disable preview/rich content features or restrict affected routes.
5. **Fix root cause:** replace with safe sinks, or sanitizer/capability policy if rich HTML rendering is mandatory.
6. **Audit same pattern:** search other call sites using the same wrapper or raw HTML component.
7. **Strengthen defenses:** CSP/Trusted Types where appropriate, minimize sensitive frontend data, tighten message/URL controls.
8. **Add regression tests:** verify DOM structure, URLs, messages, and stored data.
9. **Monitor:** audit anomalous events and handle security reports per organizational policy.

One test payload is insufficient to determine scope of impact. Consider **context, permissions, interaction, and actual browser behavior**, while also not treating the absence of an `alert()` as proof of total safety.

## 25. Common misconceptions

**“The server doesn't reflect data so there cannot be XSS.”** DOM-based XSS can arise entirely in client-side code after receiving fragments, messages, or stored data.

**“We use a JSON API so there's no more XSS.”** JSON is a data format. JavaScript can extract a string from JSON and assign it to `innerHTML`.

**“URL-encoded strings are safe for HTML.”** URL encoding does not replace HTML sink safety. After parsing/decoding, data can still be interpreted by the HTML parser.

**“Just block `<script>`.”** Many HTML/DOM constructs and other JS/URL sinks do not require an explicitly inserted script tag. Token blocking via regex is not a root-cause fix.

**“innerHTML doesn't execute script tags so it's always safe.”** No. Some script elements do not execute when inserted that way, yet event handlers/active markup and other behaviors can still be dangerous.

**“setAttribute is always a safe sink.”** Depends on the attribute name: `title` differs from `onclick`, `href`, or `srcdoc`.

**“Using textContent in one place makes the whole app safe.”** A value may travel to many other sinks; inspect all important data paths.

**“Modern frameworks eliminate XSS.”** Frameworks typically escape text by default, yet have raw HTML directives, URL bindings, and escape hatches that must be controlled.

**“CSP or Trusted Types replaces sanitization.”** No. CSP is an execution restriction layer; Trusted Types governs creation paths for trusted values at certain sinks. Policies/sanitization must still be right.

**“DOMPurify makes any string safe in any context.”** No. HTML sanitization does not make text safe as a URL, CSS, or JS; configuration and output context must match.

**“If postMessage comes from an allowlisted origin, its data can be used as HTML.”** No. Origin/source checks and schema validation differ from HTML sink safety.

**“Data in localStorage was written by the app itself so it's trusted.”** Data may originate from users or other scripts; passing through storage does not sanitize it.

**“An HTML display bug that doesn't run JS isn't worth worrying about.”** HTML injection can still alter UI, links, or forms, leading to phishing/other capabilities; assess impact and control it.

**“XSS is only dangerous because it reads cookies.”** Script in the origin can perform many actions allowed by the session, read JS-readable data, and interact with APIs; HttpOnly cookies do not eliminate all consequences.

**“No alert appeared in testing so XSS is fixed.”** You must inspect DOM structure, script execution paths, network/navigation, and relevant browsers/contexts.

## 26. Pre-merge checklist

1. **Source:** Are URL query/fragment/path, messages, storage, referrer, API data, or DOM datasets read?
2. **Data flow:** Is data transformed, decoded, or persisted and fed to another sink?
3. **Sink:** Are there `innerHTML`, `outerHTML`, `insertAdjacentHTML`, `document.write`, `eval`, or raw HTML directives?
4. **Text first:** When only displaying text, are `textContent` or text nodes used?
5. **DOM construction:** Is HTML structure built by code via `createElement`/`append` instead of concatenating markup?
6. **HTML needed:** If rich text is genuinely needed, is there a maintained sanitizer and tag/attribute allowlist?
7. **Post-sanitize:** Do you avoid appending raw strings after sanitization or re-rendering data as source?
8. **URL:** Are protocol/host/origin/path parsed and allowlisted before links/navigation/fetch?
9. **Dynamic attributes:** Are clients barred from deciding `on...`, `srcdoc`, or arbitrary attribute names?
10. **Messages:** Does `postMessage` have exact origin/source/schema checks and the right `targetOrigin`?
11. **Storage:** Is data from local/session storage treated as untrusted on every render?
12. **Framework:** Are escape hatches like `dangerouslySetInnerHTML`, `v-html`, `{@html}`, or sanitizer bypasses used?
13. **DOM clobbering:** Does code rely on named globals affected by markup or unvalidated properties?
14. **CSP:** Is there a policy restricting scripts/inline/eval, tested per browser?
15. **Trusted Types:** If enabled, does the policy actually sanitize rather than creating a default bypass?
16. **Authz:** Are actor/tenant/resource/action verified server-side independently of safe rendering?
17. **Secrets:** Are JS-readable data/tokens minimized and API permissions scoped?
18. **Quota:** Are input/rich HTML/output sizes and rendering resources bounded?
19. **Testing:** Are there tests for text containing HTML, fragments, messages, storage, URLs, frameworks, and rich HTML?
20. **Monitoring:** Are CSP/Trusted Types violations and browser/network side effects observed without logging PII?
21. **Regression:** Have other render paths using the same component/helper been reviewed?
22. **Context:** Are text, HTML, URL, JS, CSS, and secondary parsers distinguished?
23. **Failure mode:** If sanitize/parse fails, does it fail closed rather than falling back to raw `innerHTML`?
24. **Dependencies:** Are sanitizer/framework/browser support and security updates monitored?

## 27. Review questions

**Question 1.** Why can a page have DOM-based XSS even when the server returns static HTML and does not reflect the fragment in the response?

**Answer:** Client-side JavaScript can read `location.hash` and pass it into `innerHTML` or another sink. Browser code itself turns fragment data into syntax without needing the server to reflect the value.

**Question 2.** What is the most important difference between `textContent` and `innerHTML`?

**Answer:** `textContent` treats content as a text node; `innerHTML` uses the HTML parser to create DOM from a markup string. For data that only needs literal display, `textContent` is the preferred choice.

**Question 3.** Can a schema-valid JSON response still create DOM-based XSS?

**Answer:** Yes, if a string inside the JSON is extracted and passed into an unsafe HTML/JS sink. Data format and schema do not protect a sink that interprets the value as markup.

**Question 4.** Does using `setAttribute("href", value)` instead of `innerHTML` handle all risks?

**Answer:** Not yet. `href` is a URL-bearing attribute; you must parse the URL and enforce scheme/origin/resource policies. Whether `setAttribute` is safe depends on **the attribute and value semantics**.

**Question 5.** If `postMessage` properly checks `event.origin`, can `event.data` be assigned to `innerHTML`?

**Answer:** Not by default. Origin checks validate the event source; schema/authorization and a safe sink are still needed. Use `textContent` if the message only carries text.

**Question 6.** Why does Trusted Types not automatically replace an HTML sanitizer?

**Answer:** Trusted Types requires values for certain sinks to be produced via a policy; it does not guarantee the policy cleans properly. A trustworthy sanitizer/capability policy and corresponding browser tests are still needed.

**Question 7.** A React app safely uses JSX `{name}` for text; can the same `name` be passed to `dangerouslySetInnerHTML`?

**Answer:** No. JSX text interpolation and raw HTML have different sink semantics. `dangerouslySetInnerHTML` requires a rich HTML policy/sanitization if mandatory; do not pass arbitrary untrusted strings into it.

**Question 8.** Why test two assertions: a text node containing literal `<b>` and a DOM query finding no `b` element created from input?

**Answer:** Because that proves **input remains in the role of data** and was not parsed into markup by the HTML parser. Tests checking only whether an alert appears can miss other execution paths or UI manipulation.

## 28. Key takeaways

**DOM-based XSS occurs at the boundary where JavaScript feeds untrusted data into a DOM/JavaScript/URL sink capable of interpreting it as syntax.** URL fragments, queries, storage, API responses, `postMessage`, or DOM datasets can all be sources; passing through JSON, the server, or a cache does not make data safe HTML.

**The priority defense is choosing the right API to keep data as data:** `textContent`, text nodes, and `createElement` for regular UI; URL parsers and allowlists for navigation; schema/origin checks for messages; structured renderers or HTML sanitizers with clear policies when rich HTML is genuinely required. Trusted Types, CSP, least privilege, authorization, and browser testing are supporting layers—**they do not replace eliminating source → unsafe sink paths**. This principle aligns with the entire injection prevention module: **low-trust sources must never decide the syntax, behavior, or permissions of an interpreter**.
