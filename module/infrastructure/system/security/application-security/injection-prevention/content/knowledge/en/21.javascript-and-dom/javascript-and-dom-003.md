# DOM sink — where untrusted data becomes HTML, JavaScript, or browser behavior

> **Chapter:** JavaScript and DOM  
> **Lesson:** DOM sink  
> **Scope:** Application Security — Injection Prevention

## Learning Objectives

After this lesson, you can:

1. Explain what a **DOM sink** is in the **source → transformation → sink** flow, especially with **DOM-based Cross-Site Scripting (DOM XSS)**.
2. Distinguish **text-writing** sinks, **HTML-parsing** sinks, **JavaScript-accepting** sinks, **URL-handling** sinks, **attribute/event-handler** sinks, and related surfaces.
3. Choose safer DOM APIs: `textContent`, `createTextNode`, `createElement`, `append`, `replaceChildren`, fixed attribute assignment, and allowlist-based CSS manipulation.
4. Identify the risks of `innerHTML`, `outerHTML`, `insertAdjacentHTML`, `document.write`, `srcdoc`, `DOMParser`, `Range.createContextualFragment`, and DOM insertion through libraries/frameworks.
5. Apply **HTML sanitization** when rich text is genuinely needed; understand the exact roles of **DOMPurify**, **Trusted Types**, and **Content Security Policy (CSP)**.
6. Control **URL attributes**, `javascript:`, `data:`, event attributes, `postMessage`, URL fragment/query data, storage, and other untrusted sources.
7. Build unit/integration test suites using harmless test data, detect data being parsed into markup, and verify protective policies in real browsers.

## 1. What is a DOM sink?

**DOM (Document Object Model)** is the object representation of an HTML/XML document in the browser. JavaScript can read and modify DOM structure to build dynamic UIs.

A **sink** is an API or processing point where data is delivered. In application security, we are particularly concerned with sinks that **interpret strings as syntax capable of creating DOM, executing code, changing URLs, or triggering behavior**.

Example:

```javascript
const note = new URLSearchParams(window.location.search).get("note");

// UNSAFE: untrusted string is parsed as HTML.
document.querySelector("#message").innerHTML = note ?? "";
```

If `note` contains markup, the browser parses it and creates DOM nodes. Depending on the markup, context, and security policies, the new content can carry **event handlers, dangerous URLs, or unintended interactive behaviors**.

Safe approach when only displaying text:

```javascript
const note = new URLSearchParams(window.location.search).get("note");
document.querySelector("#message").textContent = note ?? "";
```

`textContent` sets **text**, without interpreting `<` and `>` as HTML elements.

**Core point:** The same string produces different impacts because **the sink determines the interpreted language**. Prior to the sink, the data may have passed through JSON, URL decoding, `localStorage`, or a database; the fact that data is "already a string" does not make it trustworthy.

## 2. Source → transformation → sink

DOM XSS is typically analyzed in three components:

- **Source:** where data originates without privilege to create code/markup, e.g., URL, `postMessage`, form, storage, JSON API, WebSocket, DOM attribute, CMS content.
- **Transformation:** intermediate processing steps, e.g., `decodeURIComponent`, `JSON.parse`, string concatenation, Markdown formatting, variable assignment, or storing into state.
- **Sink:** where the string is interpreted under a specific grammar, such as `innerHTML`, `document.write`, JavaScript evaluation, URL attributes, or framework raw HTML directives.

```mermaid
flowchart TD
    A[Query / hash / postMessage / API / storage] --> B[Untrusted data]
    B --> C[Parse / decode / normalize / state]
    C --> D{Final sink}
    D -->|textContent or Text node| E[Display text]
    D -->|innerHTML or HTML parser| F[Parse HTML, create DOM]
    D -->|eval or string timer| G[Interpret JavaScript]
    D -->|href / src / location| H[Navigate or load resource]
    F --> I[Evaluate XSS and DOM privileges]
    G --> I
    H --> I
```

Example of data passing through intermediate steps:

```javascript
const fragment = window.location.hash.slice(1);
const value = decodeURIComponent(fragment);
const title = JSON.parse(value).title;

// Still untrusted; JSON.parse does not sanitize HTML.
target.innerHTML = title;
```

`JSON.parse` only parses JSON into JavaScript values. It does not check whether that value is permitted to become HTML.

### Relationship to XSS categories

| Type | Where data usually comes from | Dangerous interpretation point |
| --- | --- | --- |
| Reflected XSS | Request data echoed in response | Server-rendered HTML/JS or client sink |
| Stored XSS | Content saved in DB/CMS/comments | Template/server output or DOM sink when redisplayed |
| DOM-based XSS | URL, message, response, or client state | JavaScript passing data to dangerous sink |

These types **can overlap**. A comment saved in a database can become **DOM-based XSS** when the frontend fetches it via API and assigns it to `innerHTML`.

## 3. Not all DOM APIs carry the same risk level

| API group | Examples | What does the browser do? | Defense direction |
| --- | --- | --- | --- |
| Text writing | `textContent`, `createTextNode` | Creates text node, no HTML parsing | Preferred for text |
| Form value writing | `input.value`, `textarea.value` | Sets input value | Use for form data |
| Element creation | `createElement`, `append` | Builds structure via API | Element/attribute names chosen by app |
| HTML injection | `innerHTML`, `outerHTML` | Parses HTML fragment | Do not use with raw untrusted HTML |
| HTML insertion | `insertAdjacentHTML`, `document.write` | Parses markup into DOM | Avoid or sanitize + policy |
| HTML parsing | `DOMParser`, `Range.createContextualFragment` | Creates markup tree | Do not treat output as sanitized |
| Executable JavaScript | `eval`, `Function`, string timer | Interprets code string | Do not pass input into code |
| Event handler attribute | `setAttribute("onclick", ...)` | Sets code/event logic string | `addEventListener` with fixed function |
| URL/navigation | `href`, `src`, `location` | Processes URL, loads/navigates | Parse + allowlist scheme/origin/destination |
| Embedded document | `iframe.srcdoc` | Parses child document HTML | Fixed document or sanitize + sandbox |
| Framework HTML escape hatch | React `dangerouslySetInnerHTML`, Vue `v-html` | Inserts raw HTML into DOM | Avoid when only text needed; sanitize rich text |

**This table describes major risk groups, not absolute conclusions for every case.** For instance, assigning `href` does not automatically mean script runs, yet a policy-invalid URL or dangerous scheme can alter behavior when clicked or navigated.

## 4. The trust boundary lies at the sink, not in data shape

The same value:

```text
<b>Important</b>
```

If assigned to a text sink:

```javascript
box.textContent = "<b>Important</b>";
```

the user sees the characters `<b>` and `</b>`. However:

```javascript
box.innerHTML = "<b>Important</b>";
```

the browser creates a `b` element and renders bold text.

Safety cannot be decided merely by inspecting whether the string has angle brackets, quotes, or tags. One must know **whether it is placed into HTML text, HTML attribute, URL, CSS, JS code, or a separate parser**.

**Separating data from syntax** is the overarching principle of injection prevention:

- SQL uses prepared statements.
- XPath uses variable binding.
- Shell avoids command string concatenation.
- Templates keep templates fixed and pass data into context.
- DOM uses text-node APIs when the goal is displaying text.

Do not build a single generic `sanitizeEverything` function for all contexts. Each sink has a different grammar and policy.

## 5. innerHTML: the most common sink

The `Element.innerHTML` property sets or gets markup inside an element. When assigned a string, the browser parses an HTML fragment.

Anti-pattern:

```javascript
function showWelcome(name) {
  const container = document.getElementById("welcome");
  container.innerHTML = "<h2>Hello " + name + "</h2>";
}
```

If `name` comes from a URL, JSON, or user content, string concatenation injects data into **HTML syntax**.

Correct approach if only displaying the name:

```javascript
function showWelcome(name) {
  const container = document.getElementById("welcome");
  const heading = document.createElement("h2");
  heading.textContent = "Hello " + String(name);
  container.replaceChildren(heading);
}
```

- `createElement("h2")`: element name is an application constant.
- `textContent`: `name` becomes a text node.
- `replaceChildren`: replaces content with created nodes; does not parse an HTML string.

**Technical note:** Some `<script>` tags inserted via `innerHTML` do not execute the way beginners often expect. **That does not make `innerHTML` safe**: other markup, especially event attributes, elements/URLs, and interaction chains, can still lead to XSS. Do not use testing with only a `script` tag as proof of safety.

## 6. outerHTML and insertAdjacentHTML

Two other APIs frequently missed when searching only for `innerHTML`:

```javascript
// UNSAFE if htmlFromApi is untrusted.
node.outerHTML = htmlFromApi;

// UNSAFE with untrusted raw HTML.
list.insertAdjacentHTML("beforeend", htmlFromApi);
```

`outerHTML` replaces the element itself with new markup; `insertAdjacentHTML` parses the string and inserts it at the specified position. Position names like `beforeend` are API constants, yet the **content** remains HTML source.

If a list only contains text labels:

```javascript
function appendLabel(list, label) {
  const item = document.createElement("li");
  item.textContent = label;
  list.append(item);
}
```

If the goal is replacing the entire element:

```javascript
const replacement = document.createElement("div");
replacement.className = "result";
replacement.textContent = userText;
oldNode.replaceWith(replacement);
```

Do not fix by swapping `innerHTML` for `insertAdjacentHTML` while keeping the same untrusted HTML string; both are **HTML parser sinks**.

## 7. document.write, document.writeln, and string-generated HTML

`document.write` and `document.writeln` write markup into the document stream. Their behavior depends on page load state and can cause errors or overwrite content unexpectedly.

```javascript
// UNSAFE; also an outdated DOM design.
document.write("<p>" + inputFromQuery + "</p>");
```

Replacement direction:

```javascript
const p = document.createElement("p");
p.textContent = inputFromQuery;
document.querySelector("#content").append(p);
```

For most modern UIs, avoid `document.write` for dynamic data. Beyond XSS, this API makes render logic harder to predict and complicates performance, CSP, and UI structure management.

When reading legacy code, also check for indirect calls via libraries/plugins, not just direct calls in application code.

## 8. Range.createContextualFragment, DOMParser, template.innerHTML

The following APIs look different from `innerHTML` yet still allow **parsing a string into DOM**:

```javascript
// Creates a fragment from an HTML string, NOT a sanitizer.
const range = document.createRange();
const fragment = range.createContextualFragment(htmlFromUser);

// Creates a Document from markup, does NOT prove markup is safe.
const parsed = new DOMParser().parseFromString(
  htmlFromUser,
  "text/html"
);

// template usually does not trigger all behaviors immediately on parse,
// but can become dangerous when content is inserted into the page.
const tpl = document.createElement("template");
tpl.innerHTML = htmlFromUser;
```

Some parsers create a **detached/inert document** during parsing. However:

- It still retains markup, attributes, URLs, and structure created by the untrusted source.
- `DOMParser` itself is not an HTML sanitizer.
- When nodes are imported/adopted/inserted into the active DOM, **context and behavior can change**.
- Resource loading may occur depending on environment/API/browser; do not use the term "inert" as a guarantee against network side effects.
- In SVG/XML processing, separate grammars and referencing capabilities also exist.

**Better approach:** For text, create text nodes. For rich HTML, use a dedicated sanitizer with appropriate configuration before entering a sink, even when there is an intermediate parse step.

## 9. iframe.srcdoc and embedded documents

`iframe.srcdoc` accepts an HTML string as the iframe's content:

```javascript
// NOT RECOMMENDED if content is freeform HTML from an untrusted source.
iframe.srcdoc = content;
```

Essentially, this is **an HTML parsing point creating a child document**. Risk and side effects depend on factors like `sandbox`, origin, iframe permissions, CSP, and content.

If user-created HTML previews are required:

1. Determine whether the feature genuinely needs **custom HTML** or only restricted text/Markdown.
2. Sanitize per HTML policy.
3. Consider iframe `sandbox` with **least privilege**, avoiding permission combinations that negate isolation.
4. Consider previewing on a **separate origin** if users can create complex documents.
5. Do not expose main application secrets, sessions, or capabilities to the preview area.
6. Restrict size, resources, network, and window-opening/navigation behaviors.
7. Test in real browsers, rather than relying on simple DOM mocks.

**Sanitization and iframe sandbox are two different layers.** An iframe sandbox does not clean HTML automatically, and a sanitizer does not replace origin and permission policies for the child document.

## 10. Event-handler attributes: code strings in HTML

HTML supports event attributes such as `onclick`, `onerror`, and `onload` in many contexts. External input should not be used to create or assign these attributes:

```javascript
// UNSAFE: input becomes event handler attribute code.
button.setAttribute("onclick", userProvidedCode);
```

Correct way when behavior is fixed:

```javascript
const button = document.createElement("button");
button.type = "button";
button.textContent = "View details";

button.addEventListener("click", () => {
  showDetailsForCurrentUser();
});
```

Here, **the code path is decided by the application**; client data is not used as JavaScript source. If the callback needs data like `reportId`, validate the ID and check authorization in the server API when the request runs.

### Do not accept arbitrary attribute names

```javascript
// Risky: client-supplied attribute name could be an event attribute.
node.setAttribute(userAttributeName, userValue);
```

A safer approach is specifying a **fixed set of attributes**:

```javascript
const ALLOWED_TEXT_ATTRIBUTES = new Set(["title", "aria-label"]);

function setDisplayAttribute(node, key, value) {
  if (!ALLOWED_TEXT_ATTRIBUTES.has(key)) {
    throw new Error("Disallowed attribute");
  }
  if (typeof value !== "string" || value.length > 200) {
    throw new Error("Invalid value");
  }
  node.setAttribute(key, value);
}
```

Do not automatically pass every JSON key into `setAttribute`. Names like `on...`, `srcdoc`, `href`, `src`, and `style` require dedicated policies if actually used.

## 11. JavaScript execution sinks are not just HTML sinks

Some APIs accept strings of **JavaScript source**:

```javascript
// UNSAFE if source comes from request, URL, or storage.
eval(userExpression);
new Function(userExpression);
setTimeout(userExpression, 1000);
setInterval(userExpression, 1000);
```

These are **JavaScript code evaluation sinks** closely related to DOM XSS, even though they are not necessarily DOM markup insertion APIs.

Correct approach:

```javascript
// Handler is an application function, not a code string.
setTimeout(() => {
  refreshStatus();
}, 1000);
```

If the app wants users to choose a task:

```javascript
const ACTIONS = new Map([
  ["refresh", () => refreshStatus()],
  ["preview", () => previewCurrentDocument()]
]);

function runAllowedAction(action) {
  if (!ACTIONS.has(action)) throw new Error("Unsupported action");
  ACTIONS.get(action)();
}
```

`ACTIONS` is a developer-controlled allowlist. An `action` string never becomes an arbitrary method name, code fragment, or `eval` call.

**Blocking `<script>` does not prevent JavaScript injection**, because JS code sinks have their own grammar without needing HTML tags.

## 12. URL sinks: href, src, location, and window.open

A URL commonly appears in the DOM:

```javascript
link.href = rawUrl;
image.src = rawUrl;
window.location.href = rawUrl;
window.open(rawUrl, "_blank");
```

These APIs are **not identical** in consequences, yet all require inspecting destination and scheme. For instance, an `href` link can carry `javascript:`, whereas `img.src` has its own rules on URLs and content handling. An unintended HTTPS URL can lead to **open redirect, phishing, data leakage via requests, or server-side SSRF** if forwarded to the backend.

**HTML attribute escaping does not replace URL validation.**

### Internal links: accept only same-origin HTTP(S)

```javascript
function setInternalLink(anchor, rawUrl) {
  if (typeof rawUrl !== "string" || rawUrl.length > 2048) {
    throw new Error("Invalid URL");
  }

  const parsed = new URL(rawUrl, window.location.origin);

  if (!["http:", "https:"].includes(parsed.protocol)) {
    throw new Error("Disallowed scheme");
  }
  if (parsed.origin !== window.location.origin) {
    throw new Error("Only internal URLs are allowed");
  }

  anchor.href = parsed.href;
  anchor.textContent = "View details";
}
```

When the goal is strictly in-app navigation, it can be safer to accept a **resource ID** and use a route builder rather than accepting a raw URL.

### External links: destination allowlist

```javascript
const ALLOWED_HOSTS = new Set([
  "docs.example.test",
  "help.example.test"
]);

function setApprovedExternalLink(anchor, rawUrl) {
  const u = new URL(rawUrl);

  if (
    u.protocol !== "https:" ||
    !ALLOWED_HOSTS.has(u.hostname) ||
    u.username !== "" ||
    u.password !== ""
  ) {
    throw new Error("External link is not supported");
  }

  anchor.href = u.href;
  anchor.target = "_blank";
  anchor.rel = "noopener noreferrer";
}
```

This is a **host allowlist illustration**. Production needs to consider ports, redirects, IDN/punycode, URL normalization, and specific domains. If the client selects an endpoint for the **server** to call, that is also an **SSRF** surface requiring DNS, egress, and redirect controls on the backend.

## 13. URL strings can be normalized or decoded multiple times

Input through URLs can contain percent-encoding, Unicode, or representations normalized by the browser/URL parser.

Anti-pattern:

```javascript
// NOT RECOMMENDED: comparing prefix before full URL parsing.
if (rawUrl.startsWith("https://docs.example.test")) {
  anchor.href = rawUrl;
}
```

A string with a valid prefix does not prove host, scheme, username, port, and path are interpreted as expected.

Correct direction:

1. Parse with `new URL` and an appropriate base.
2. Check **parsed fields** such as `protocol`, `origin`, `hostname`.
3. Canonicalize via the URL API; avoid manual splitting by `:`, `@`, or `/`.
4. Check scheme and destination per **specific feature**, avoiding one universal allowlist for all URLs.
5. Do not decode and then pass the decoded value to another parser without re-checking semantics.
6. For links opening in new tabs, define `target`/`rel` policies and navigation permissions.

Do not write a full URL parser with regex. How browsers handle special schemes or characters also depends on the target API.

## 14. Safe DOM construction: instead of building HTML with strings

Example needing to render a list of names from a JSON API:

```json
{
  "users": [
    {"id": "u-1", "displayName": "Lan <Admin>"},
    {"id": "u-2", "displayName": "Minh & An"}
  ]
}
```

Do not concatenate strings and pass into `innerHTML`:

```javascript
// UNSAFE if displayName contains markup.
list.innerHTML = users
  .map((u) => "<li>" + u.displayName + "</li>")
  .join("");
```

Use DOM APIs:

```javascript
function renderUsers(list, users) {
  if (!Array.isArray(users) || users.length > 100) {
    throw new Error("Invalid list");
  }

  const fragment = document.createDocumentFragment();

  for (const u of users) {
    if (
      !u ||
      typeof u.id !== "string" ||
      typeof u.displayName !== "string" ||
      u.displayName.length > 120
    ) {
      throw new Error("Invalid user data");
    }

    const li = document.createElement("li");
    li.dataset.userId = u.id; // Stores text only; do not use to decide permissions.
    li.textContent = u.displayName;
    fragment.append(li);
  }

  list.replaceChildren(fragment);
}
```

**Remember:** `dataset` stores strings and does not execute code when assigned. Yet if another piece of code reads `dataset` and puts it into `innerHTML`, `eval`, or an uncontrolled URL sink, the risk reappears at the later sink. That is **second-order DOM injection**.

### Text nodes and child APIs

APIs suitable for building data-only UI:

```javascript
const title = document.createElement("h2");
title.append(document.createTextNode(userTitle));

const wrapper = document.createElement("section");
wrapper.append(title);

document.querySelector("#main").replaceChildren(wrapper);
```

Tag names here are all application constants. If the client can choose tag names/namespaces or attribute names, a dedicated allowlist must be defined per UI policy.

## 15. textContent, innerText, value, and nodeValue

Text-writing APIs have differing characteristics:

| API | Purpose | Notes |
| --- | --- | --- |
| `element.textContent` | Set entire content as text | Preferred for displaying data |
| `document.createTextNode(text)` | Create text node | Suitable when building DOM via API |
| `textNode.nodeValue` | Write text node content | Does not parse HTML |
| `input.value` | Set control value | Use for `input`/`textarea` |
| `element.innerText` | Layout/display-affected text | Usually unnecessary when just setting text |
| `element.innerHTML` | Parse HTML string | Unsafe for raw untrusted text |

**`innerText` generally does not carry the HTML parsing risk of `innerHTML`**, yet has different layout/rendering behaviors; `textContent` usually states intent more clearly when simply assigning text.

Example:

```javascript
const input = document.querySelector("#searchBox");
input.value = searchTerm;

const label = document.querySelector("#searchLabel");
label.textContent = searchTerm;
```

**Do not use text APIs to mask authorization bugs**: displayed text can still be unauthorized data if the API returned the wrong thing. A text sink protects DOM syntax, not data access permissions.

## 16. setAttribute and DOM properties: decide by specific attribute

`setAttribute` cannot be labeled broadly "safe" or "dangerous" across all attributes:

```javascript
el.setAttribute("title", userText); // Text in title attribute.
el.setAttribute("onclick", userText); // Risk: event handler source.
a.setAttribute("href", userText); // URL needing scheme/destination policy.
iframe.setAttribute("srcdoc", userText); // HTML source.
```

Therefore, do not write a generic `safeSetAttribute(name, value)` wrapper accepting arbitrary names from the client and only escaping `value`.

**Per-attribute policy:**

- `title`, `aria-label`: text with length limits; attribute name is constant.
- `href`, `src`, `action`: URL parser + allowlist tailored to each destination.
- `on...`: never assign from input; use `addEventListener`.
- `srcdoc`: HTML document source; requires template/sanitization/isolation control.
- `style`: apply only approved properties/values, never accept arbitrary CSS strings.
- `data-*`: store controlled strings; never treat as a trusted source for later sinks.

**A URL property may be canonicalized by the browser differently from the original string.** When validating a URL, run the URL parser first and assign the approved value, avoiding "checking one string, assigning another".

## 17. CSS, style, and sinks that do not directly run JavaScript

An application might want to change color or size based on data:

```javascript
// NOT RECOMMENDED to accept full CSS declarations from client.
el.setAttribute("style", cssFromRequest);
```

CSS is not like JavaScript code, yet can cause UI issues, component-level clickjacking, external resource loading, context-dependent data leakage, or affect interactivity.

For color selection:

```javascript
const COLOR_BY_LEVEL = new Map([
  ["info", "#2563eb"],
  ["warning", "#d97706"],
  ["danger", "#b91c1c"]
]);

function setLabelLevel(el, level) {
  const color = COLOR_BY_LEVEL.get(level);
  if (!color) throw new Error("Invalid level");
  el.style.color = color;
}
```

Or prefer fixed classes:

```javascript
const CLASS_BY_LEVEL = {
  info: "notice-info",
  warning: "notice-warning",
  danger: "notice-danger"
};

function setNoticeClass(el, level) {
  if (!Object.prototype.hasOwnProperty.call(CLASS_BY_LEVEL, level)) {
    throw new Error("Invalid level");
  }
  el.className = CLASS_BY_LEVEL[level];
}
```

Do not assume `element.style` automatically validates every CSS value against application policy. If the client can enter CSS URLs, custom properties, or complex values, per-property policy is needed. For theme switching, an **enum/class map** is usually simpler and easier to test.

## 18. Rich-HTML text: when markup is genuinely required

A product may allow users to write articles, formatted comments, or marketing emails. When the requirement is **rich HTML**, `textContent` will show tags literally and may fail business requirements.

At that point, a **dedicated HTML sanitizer** with clear configuration is needed:

- Which tags are allowed, such as paragraphs, emphasis, lists, links.
- Which attributes are allowed per tag.
- `href`/`src` policy, scheme/destination, and URL content.
- No event-handler attributes.
- No script, iframe, form, or out-of-policy embedded content.
- Consideration of SVG/MathML and unnecessary namespaces.
- Limits on length, depth, node count, and media size.
- Policy for stripped content and user notification.

**A sanitizer is not a mere HTML encoder.** It parses and strips/adjusts markup per policy, while an encoder turns special characters into safe text at the output position.

Example data to render:

```html
<p>Hello <strong>everyone</strong>!</p>
```

If only text is needed, still use `textContent`. If the requirement truly is to allow `p` and `strong`, use a dedicated sanitizer before reaching the HTML sink.

## 19. DOMPurify: sanitizing HTML when an HTML sink cannot be avoided

**DOMPurify** is a widely used HTML sanitization library in web applications. When genuinely needing to accept an **HTML fragment** from users, the sanitizer can be used with a narrow tag/attribute policy.

Illustrative example in a **browser** environment:

```javascript
import DOMPurify from "dompurify";

const TAGS = ["p", "br", "strong", "em", "ul", "ol", "li", "a"];
const ATTRS = ["href", "title"];

function renderApprovedRichText(target, untrustedHtml) {
  if (typeof untrustedHtml !== "string" ||
      untrustedHtml.length > 20_000) {
    throw new Error("Invalid content");
  }

  const fragment = DOMPurify.sanitize(untrustedHtml, {
    ALLOWED_TAGS: TAGS,
    ALLOWED_ATTR: ATTRS,
    RETURN_DOM_FRAGMENT: true
  });

  // Fragment created by sanitizer; do not concatenate raw HTML after sanitizing.
  target.replaceChildren(fragment);
}
```

Here, the **safer pattern** is having the sanitizer output a **DocumentFragment** and using DOM APIs rather than passing raw source to `innerHTML`. Configuration permits only a small set of tags/attributes suited for articles.

Things to remember:

- Use an **up-to-date DOMPurify version** and monitor releases/security advisories periodically.
- Set tag/attribute policies per business need; do not enable unnecessary namespaces or tags.
- If URLs require same-origin/trusted-host restrictions, apply an **additional URL policy**; default sanitizers do not know every business requirement.
- Do not pass sanitized content through a formatter/plugin that **adds raw markup** afterward; later operations can break safety invariants.
- Do not write a custom sanitizer with a few regexes to replace a real HTML parser.
- When running a sanitizer in **server-side JavaScript**, use a maintained DOM implementation and verify compatibility/security; do not assume browser settings work unchanged on the server.
- Do not manually label raw input as `safe` or `TrustedHTML` just to bypass sink checks.

### URL policy on sanitized fragments

Example if rich-text links **may only point to two hosts**:

```javascript
const APPROVED_LINK_HOSTS = new Set([
  "docs.example.test",
  "help.example.test"
]);

function restrictRichTextLinks(fragment) {
  for (const link of fragment.querySelectorAll("a[href]")) {
    try {
      const raw = link.getAttribute("href");
      const url = new URL(raw, window.location.origin);
      const approved =
        url.protocol === "https:" &&
        APPROVED_LINK_HOSTS.has(url.hostname) &&
        url.username === "" &&
        url.password === "";

      if (!approved) {
        link.removeAttribute("href");
      } else {
        link.setAttribute("href", url.href);
        link.setAttribute("rel", "noopener noreferrer");
      }
    } catch {
      link.removeAttribute("href");
    }
  }
  return fragment;
}
```

This function must be called **before inserting the fragment into the DOM**; it does not replace tag/attribute sanitization. Allowing relative or fragment-only URLs must be explicitly designed if business requires it, rather than silently allowing everything.

## 20. Do not modify raw HTML after sanitization

An anti-pattern:

```javascript
const safeMarkup = DOMPurify.sanitize(untrustedHtml);

// NOT RECOMMENDED: concatenating uncontrolled input into the HTML string again.
target.innerHTML = safeMarkup + "<p>" + untrustedFooter + "</p>";
```

The first step may clean `untrustedHtml`, yet the subsequent part introduces `untrustedFooter` into HTML syntax.

Instead:

```javascript
const cleanFragment = DOMPurify.sanitize(untrustedHtml, {
  ALLOWED_TAGS: ["p", "strong", "em", "br"],
  RETURN_DOM_FRAGMENT: true
});

const footer = document.createElement("p");
footer.textContent = untrustedFooter;

target.replaceChildren(cleanFragment, footer);
```

**Rule:** Classify each data stream by trust boundary, and **do not downgrade from a safe text sink back to an HTML parser sink** in a later step.

A variable named `sanitized` or `safeHtml` is **not proof** that content was sanitized. You must know who produced the value, which sanitizer, which version, which policy, and whether any post-sanitization transformation occurred.

## 21. Trusted Types: controlling string passing into injection sinks

**Trusted Types** is a mechanism provided by supporting browsers to reduce accidentally passing **plain strings** into certain DOM injection sinks. When `require-trusted-types-for` is enforced, certain sinks require a trusted-type value such as `TrustedHTML` instead of an arbitrary string.

**Trusted Types do not sanitize HTML themselves.** The **policy** creating `TrustedHTML` must ensure input is properly handled.

Conceptual example:

```javascript
import DOMPurify from "dompurify";

const htmlPolicy = window.trustedTypes?.createPolicy(
  "app-sanitized-html",
  {
    createHTML: (input) => DOMPurify.sanitize(input, {
      ALLOWED_TAGS: ["p", "strong", "em", "br", "ul", "li"],
      ALLOWED_ATTR: [],
      RETURN_TRUSTED_TYPE: false
    })
  }
);

function renderRichTextWithTrustedTypes(target, html) {
  if (typeof html !== "string" || html.length > 20_000) {
    throw new Error("Invalid content");
  }

  if (!htmlPolicy) {
    // This example chooses to fail closed if the feature is unavailable.
    // Production may use a sanitized DOM fragment path
    // designed specifically for browsers without Trusted Types support.
    throw new Error("Browser does not support Trusted Types");
  }

  target.innerHTML = htmlPolicy.createHTML(html);
}
```

**Subtle point:** Inside the `createHTML` callback, DOMPurify is instructed to return a **string** via `RETURN_TRUSTED_TYPE: false`. The Trusted Types policy wrapper itself creates `TrustedHTML`. If using `RETURN_TRUSTED_TYPE: true` in another API, integration may differ; check the library/version rather than combining flags arbitrarily.

### Policy management rules

1. Use specific policy names, e.g., `app-sanitized-html`.
2. Never write a policy like `createHTML: (x) => x` for untrusted external data.
3. Only create policies in reviewed modules; do not expose APIs for every component to call freely.
4. Use an up-to-date sanitizer and allowlist configuration.
5. Control policy names via CSP in supporting browsers.
6. Do not add a permissive **default policy** just to "silence errors" during migration.
7. Monitor violations in report-only mode before enforcing.
8. Test both supporting and non-supporting browsers per compatibility matrix.

**Trusted Types are defense-in-depth.** They do not replace authorization, output encoding across all contexts, URL policies, sanitizers, or avoiding HTML sinks when only text is needed.

## 22. CSP: impact-reduction layer, does not replace source → sink fixes

**Content Security Policy (CSP)** helps browsers restrict certain script sources, resources, and behaviors. A well-configured policy can reduce the likelihood of injected script execution and support Trusted Types.

**Illustrative header example**, not a configuration to copy verbatim for every application:

```http
Content-Security-Policy: default-src 'self'; script-src 'self' 'nonce-REPLACE_PER_RESPONSE'; object-src 'none'; base-uri 'none'; require-trusted-types-for 'script'; trusted-types app-sanitized-html
```

In real deployments:

- Nonces must be **unpredictable random values generated fresh per response**, attached strictly to approved scripts; never use the literal string `REPLACE_PER_RESPONSE`.
- `script-src` should not permit `unsafe-inline` casually.
- Other directives (`connect-src`, `img-src`, `frame-src`, `form-action`...) must be tailored to real needs.
- Support for `require-trusted-types-for` and related directives **varies across browsers**.
- CSP can run in **Report-Only** mode to observe violations without blocking yet.
- Test both application code and third-party libraries before enforcing.

**CSP does not make `innerHTML = userData` a safe API.** It can block some execution paths, yet the bug of untrusted data entering the HTML parser remains. The primary direction remains **replacing the sink with a text API or sanitizing HTML when genuinely needed**.

### Multi-layered defense chain

```mermaid
flowchart LR
    A[Untrusted data] --> B{Markup needed?}
    B -->|No| C[textContent / DOM nodes]
    B -->|Yes| D[Sanitizer + allowlist]
    D --> E[Trusted Types policy if supported]
    E --> F[Controlled HTML sink]
    G[CSP + permission + monitoring] --> F
```

Starting from the choice **not to use the HTML parser** makes reliance on complex mechanisms much smaller.

## 23. postMessage: check source, schema, and sink

`window.addEventListener("message", ...)` receives messages from other windows/frames. Event data is not automatically trustworthy merely because it arrives inside a JavaScript object.

Anti-pattern:

```javascript
window.addEventListener("message", (event) => {
  document.querySelector("#notice").innerHTML = event.data.text;
});
```

Better pattern if the message is only for displaying text:

```javascript
const TRUSTED_ORIGIN = "https://widgets.example.test";
const frame = document.querySelector("#trustedFrame");
const notice = document.querySelector("#notice");

window.addEventListener("message", (event) => {
  if (event.origin !== TRUSTED_ORIGIN) return;
  if (event.source !== frame.contentWindow) return;

  const message = event.data;
  if (
    !message ||
    typeof message !== "object" ||
    Array.isArray(message) ||
    message.type !== "notice" ||
    typeof message.text !== "string" ||
    message.text.length > 500
  ) {
    return;
  }

  notice.textContent = message.text;
});
```

- `event.origin` must be compared against the **exact origin**; do not check with `includes` or `endsWith` on uncontrolled domains.
- `event.source` adds verification of the expected window where appropriate.
- Payload must match schema (type, length, fields).
- **Origin/source checks do not replace sink safety**: even an authorized sender can forward user-entered text.
- When **sending** sensitive messages, specify `targetOrigin` instead of `"*"` if the destination is known.

If a message actually requests opening a link or performing an action, require an **operation allowlist and authorization**, rather than accepting raw HTML, JavaScript source, or arbitrary method names.

## 24. URL fragment, query, pathname, referrer, and history state

Common frontend sources:

```javascript
window.location.hash
window.location.search
window.location.pathname
document.referrer
window.history.state
new URLSearchParams(window.location.search)
```

Do not trust them merely because they are browser APIs. URLs can be crafted or altered by visitors, redirects, or contexts capable of controlling the URL.

Example of a simple route:

```javascript
const params = new URLSearchParams(window.location.search);
const tab = params.get("tab") ?? "overview";

const ALLOWED_TABS = new Set(["overview", "activity", "settings"]);

if (!ALLOWED_TABS.has(tab)) {
  throw new Error("Unsupported tab");
}

document.querySelector("#selectedTab").textContent = tab;
```

Here, `tab` is a UI enum, **not a template path, dynamic import path, or function name**. If using `tab` to select a module/component, map it to fixed handlers/components.

### Do not manually concatenate URLs into HTML anchors

```javascript
// UNSAFE:
container.innerHTML = '<a href="' + rawUrl + '">Open</a>';
```

Replace with:

```javascript
const anchor = document.createElement("a");
setInternalLink(anchor, rawUrl);
anchor.textContent = "Open";
container.replaceChildren(anchor);
```

`setInternalLink` is the function defined in section 12. Data that is merely URL-encoded **does not mean** it is safe to interpolate into an HTML attribute.

## 25. localStorage, sessionStorage, and data received via API

Data sources that can be manipulated before reaching a sink:

- `localStorage` / `sessionStorage`.
- IndexedDB or data caches.
- JSON fetched from partner APIs or CMS.
- WebSocket/SSE messages.
- Browser extensions or third-party scripts.
- Data in `data-*` attributes or hidden inputs.
- Data that has already gone through one render or deserialization.

```javascript
const storedNote = localStorage.getItem("note") ?? "";

// Still must be handled as text:
document.querySelector("#savedNote").textContent = storedNote;
```

Local storage does not guarantee provenance or integrity. In the web application threat model, same-origin scripts can read/write many parts of client storage; an XSS bug elsewhere can turn storage into a persistence channel for payloads used later.

**Do not store secrets needing protection from scripts in `localStorage` just for frontend convenience.** Deciding storage for tokens/sessions requires a dedicated threat model (cookie flags, CSRF, XSS, expiration, and privileges).

### APIs returning JSON can still lead to DOM XSS

```javascript
const response = await fetch("/api/profile");
const json = await response.json();

// UNSAFE even though server returns Content-Type application/json.
profileCard.innerHTML = json.bio;
```

`response.json()` only turns JSON into an object. The sink decides whether `json.bio` is treated as HTML or strictly text.

## 26. DOM clobbering: markup can also alter how code looks up objects

**DOM clobbering** is a class of issues where HTML markup can affect name/id-based lookups or properties that the application assumes belong to JavaScript/global objects.

Ambiguous code example:

```javascript
// Do not rely on global named properties from the DOM.
const config = window.appConfig || {};
```

In contexts with DOM named access, elements with certain names or IDs can influence lookups; extent depends on browser and application logic. If untrusted markup is inserted into the DOM, this risk can arise even without direct JavaScript strings.

Defenses:

1. Do not let user data create arbitrary `id` or `name` tags/attributes when unnecessary.
2. Do not rely on `window.someName` to retrieve application configuration variables.
3. Use module-scoped constants and explicitly initialized objects.
4. When finding elements, use `document.getElementById` or specific selectors and check expected position/element.
5. For rich HTML, sanitize attributes and structures that alter lookup names/paths per policy.
6. Test with DOMs containing duplicate IDs, named elements, and elements inserted in unusual positions.

**DOM clobbering and DOM XSS are related but not identical.** It can corrupt control variables, leading to URL/HTML sinks or unintended logic; trace to the final sink.

## 27. Mutation XSS and parse–serialize–reparse cycles

**Mutation XSS (mXSS)** refers to scenarios where browser/sanitizer/parser transforms markup during parsing, serialization, or DOM mutation and produces dangerous structures in ways initial string checks did not anticipate.

Cannot be reliably solved by:

```javascript
// Insufficient: regex checking markup strings.
const safe = input.replace(/<script.*?>/gi, "");
target.innerHTML = safe;
```

Defensive principles:

- Use a maintained sanitizer that understands HTML parsers and namespaces.
- Do not write custom HTML sanitizers with regex.
- Allow only necessary tags/attributes.
- Restrict SVG/MathML/foreign content when the feature does not require them.
- Do not serialize and re-parse through another engine without reviewing policy.
- Do not append raw HTML or mutate dangerous attributes after sanitization.
- Test on target browsers, especially with rich-text editors, Markdown → HTML, and SVG.
- Track library, browser, and security patch changes.

**Sanitization is a semantic structural step**, not simply deleting a `<script>` substring from input.

## 28. DOM sinks in frontend frameworks

Frameworks generally provide safe text interpolation by default **and** an escape hatch to insert raw HTML.

### React

```jsx
// Normally rendered as text; React handles appropriate encoding:
function Note({ note }) {
  return <p>{note}</p>;
}

// Dangerous if note is raw untrusted HTML:
function RichNote({ note }) {
  return <div dangerouslySetInnerHTML={{ __html: note }} />;
}
```

When business needs rich text, sanitize per appropriate policy before using `dangerouslySetInnerHTML`; authorization, URL policy, and CSP are still required. Avoid passing raw HTML across many components where each place decides on its own whether it is "safe".

### Vue

```vue
<template>
  <!-- Interpolated as text -->
  <p>{{ note }}</p>

  <!-- Inserts HTML; source must be controlled/sanitized -->
  <div v-html="note"></div>
</template>
```

The `v-html` directive should not be used for ordinary display. If a component receives raw HTML from an API/CMS, control it at an explicit boundary.

### Angular

```html
<p>{{ note }}</p>
<div [innerHTML]="richText"></div>
```

Angular has **contextual sanitization** for certain bindings such as `[innerHTML]`, so one should not claim every `[innerHTML]` is identical to raw DOM `innerHTML`. Still, review data paths, URL/resource contexts, and especially **`bypassSecurityTrust...`** APIs: using a bypass with untrusted data can nullify the boundary the framework establishes.

### Svelte

```svelte
<p>{note}</p>
<div>{@html richText}</div>
```

The `{@html ...}` directive is for raw HTML; do not use with unprocessed untrusted sources. String values in ordinary text interpolation use the framework's escaping mechanism.

### Common points

| Framework | Normal text display | Escape hatch needing review |
| --- | --- | --- |
| React | `{value}` | `dangerouslySetInnerHTML` |
| Vue | `{{ value }}` / `v-text` | `v-html` |
| Angular | `{{ value }}` | `[innerHTML]`, especially `bypassSecurityTrustHtml` |
| Svelte | `{value}` | `{@html value}` |
| Vanilla DOM | `textContent` | `innerHTML`, `outerHTML`, HTML parsers |

**Frameworks escape per designed context, which does not mean any string placed into URL/style/event or raw template source is safe.** Always verify the specific API/semantics.

## 29. SSR, hydration, and client re-rendered content

An application can render data safely on the server, yet **client hydration/DOM updates** use an unsafe HTML sink.

Example:

```text
Server: escapes comment into HTML text
     ↓
Browser: receives and displays safely
     ↓
Client script: reads comment from dataset/API
     ↓
Client updates via innerHTML
     ↓
Data can be re-parsed as HTML
```

Therefore, the server having HTML-escaped once does not prove all subsequent DOM updates are safe.

Other issues:

- Frameworks and third-party libraries internally using raw HTML APIs.
- Markdown renderers turning text into HTML without properly sanitizing output.
- Partial updates, toasts, modals, tooltips, or rich-text editors having separate sinks.
- Content previews rendered by a different engine than the main page.
- Data passing through `template`/`DOMParser` and being re-inserted.

**Trace data flows to the final sink**, even when data has passed through multiple transformations or render layers.

## 30. CSP and Trusted Types when rolling out on existing apps

An organization wanting to reduce DOM XSS on legacy applications usually cannot turn on strict CSP/Trusted Types in a single step.

Practical workflow:

1. **Inventory sinks:** `innerHTML`, `outerHTML`, `insertAdjacentHTML`, `document.write`, `srcdoc`, string timers, dynamic scripts, framework raw HTML.
2. **Classify requirements:** text or rich HTML; whether dynamic navigation/URLs are needed.
3. **Fix text sinks first:** replace with `textContent`, DOM node creation, or framework text bindings.
4. **Centralize unavoidable HTML sinks** through a reviewed sanitizer, a single policy or small set of policies.
5. **Enable CSP Report-Only** to observe script/sink usage, inspect environments and libraries.
6. **Adopt Trusted Types** where browsers support it, restrict policy names, and address violations.
7. **Enforce gradually** after functional regression testing; avoid permissive default policies that defeat the purpose.
8. **Protect URL, event, and script sinks separately**, rather than focusing only on `innerHTML`.
9. **Add tests into CI**, re-verifying after every framework/editor/sanitizer upgrade.
10. **Keep server authorization** as the real boundary for data and actions, rather than relying on the browser.

A policy that makes UI "stop reporting errors" by letting any string pass does not achieve the security goal. **Fixing the sink site comes first; enforcement mechanisms are an additional layer.**

## 31. Path from DOM XSS to real-world impact

DOM XSS is often described as "injecting a piece of code into the page". Real-world impact in an application can be larger or smaller depending on:

- In which origin and under which CSP can the script run?
- Who is logged in and what actions are they authorized to perform?
- Which sensitive info/DOM/API responses can the page read?
- Are there same-origin APIs permitting data writes, transactions, or settings changes?
- Are tokens or session data stored where scripts can access them?
- Do state-changing requests have additional server-side authorization, CSRF, and proper confirmation?
- Is there a boundary between widgets/iframes/origins?

**Do not infer that an HTML-rendering payload equals account takeover or server-side RCE.** Distinguish **HTML injection**, **real DOM XSS with script execution**, and **business impact** based on evidence.

To reduce damage, beyond sink safety you also need:

- Least privilege for users and APIs.
- Proper cookie flags/CSRF and avoiding storing secrets exposed unnecessarily to scripts.
- Per-action authorization checks on the backend.
- CSP/Trusted Types and monitoring.
- Origin isolation for elevated untrusted content.

## 32. Unit testing: text sink does not create new elements

A unit test can build a DOM fixture and confirm markup-like data remains text. Example with a DOM test environment:

```javascript
import { describe, it, expect } from "vitest";

function setMessage(element, message) {
  element.textContent = message;
}

describe("DOM text sink", () => {
  it("preserves user-entered markup as text", () => {
    const box = document.createElement("div");
    const userText = "<strong>Hello</strong>";

    setMessage(box, userText);

    expect(box.textContent).toBe(userText);
    expect(box.querySelector("strong")).toBeNull();
  });

  it("does not create img element from HTML-like text", () => {
    const box = document.createElement("div");
    const userText = '<img src="x" alt="marker">';

    setMessage(box, userText);

    expect(box.querySelector("img")).toBeNull();
    expect(box.textContent).toBe(userText);
  });
});
```

These tests prove **text is not parsed into HTML** inside the tested helper. They do not prove the rest of the application has no other sinks.

### Testing sanitization

```javascript
import DOMPurify from "dompurify";

function sanitizeRichText(html) {
  return DOMPurify.sanitize(html, {
    ALLOWED_TAGS: ["p", "strong", "em", "a"],
    ALLOWED_ATTR: ["href", "title"],
    RETURN_DOM_FRAGMENT: true
  });
}

it("strips event attributes from rich text", () => {
  const fragment = sanitizeRichText(
    '<p onclick="alert(1)">Note</p>'
  );

  const p = fragment.querySelector("p");
  expect(p).not.toBeNull();
  expect(p.hasAttribute("onclick")).toBe(false);
  expect(p.textContent).toBe("Note");
});
```

These examples require a runner with a compatible DOM environment; Vitest configuration may use jsdom/happy-dom, but do not rely on a simulated DOM to conclude script execution, CSP, or Trusted Types behave identically to a browser.

## 33. Integration testing with Playwright and real browsers

For DOM XSS, integration tests with a real browser generally provide stronger evidence regarding sinks, events, and CSP enforcement.

Playwright example verifying UI displays input as text:

```javascript
import { test, expect } from "@playwright/test";

test("query message displays as text, does not create HTML tag", async ({ page }) => {
  const value = "<strong>Test marker</strong>";

  await page.goto(
    "/messages?note=" + encodeURIComponent(value)
  );

  await expect(page.locator("#message")).toHaveText(value);
  await expect(page.locator("#message strong")).toHaveCount(0);
});
```

This is an **illustrative test**, assuming the application has a `/messages` route using `textContent` and a configured test server. There is no need to run destructive payloads to prove data does not become HTML.

### Testing sanitizer errors

You can pass a test HTML snippet containing an event attribute into a test environment and verify dangerous attributes are removed **after sanitization and before insertion**. Tests should not only compare strings if output can be normalized by the browser.

### Testing CSP and Trusted Types

In Chromium or supporting browsers:

- Configure CSP headers in responses of the test environment.
- Verify assigning raw strings to sinks is restricted by Trusted Types when enforced.
- Verify approved policies create `TrustedHTML` properly.
- Verify no permissive default policy re-opens raw HTML.
- Test other browsers per support matrix and safe fallback paths.
- Monitor CSP/Trusted Types violation reports using synthetic data.

**Note:** jsdom does not execute all scripts/events by default like a real browser; "script did not run" in jsdom is **not** proof of a safe DOM sink.

## 34. Matrix for testing DOM sinks and untrusted data

| Scenario | Sink/source | Expected result |
| --- | --- | --- |
| String `<b>hello</b>` in message | `textContent` | Displayed as text, no `b` node |
| Data containing `<`, `>`, `&` | Text node | Does not become tags/attributes |
| JSON API data containing markup | UI component | Not automatically passed to `innerHTML` |
| URL fragment string with markup | Location source | Does not create new HTML |
| String from `localStorage` | DOM update | Remains data |
| String from unknown-origin `postMessage` | Message event | Rejected |
| `postMessage` valid origin, invalid payload | Schema | Rejected |
| `postMessage` valid text | `textContent` | Updates text only |
| `href` with out-of-allowlist protocol | Link URL policy | Rejected before assignment |
| URL with unapproved host | Link policy | Rejected |
| URL with username/password or complex redirect | URL validation | Handled per policy |
| Event attribute from input | `setAttribute` | Must not be assigned |
| Dynamic attribute name | Generic DOM binder | Allowed names only |
| Raw CSS string from client | Style API | Rejected; map class/property |
| Rich HTML with event attribute | Sanitizer | Strips attribute |
| Rich HTML containing out-of-allowlist tag | Sanitizer | Strips out-of-policy tag/markup |
| Rich HTML containing dangerous URL | Link policy | Prevents unintended navigation |
| Sanitized content concatenated with raw HTML later | Rendering pipeline | Test detects and blocks |
| Template/fragment parsed from user HTML | DOMParser/template | Do not treat as sanitized |
| `iframe.srcdoc` from external source | Embedded document | Template/HTML policy and isolation |
| React raw HTML escape hatch | Component | Sanitized content only if genuinely needed |
| Vue `v-html` / Svelte `@html` | Component | Review/sanitize per policy |
| Angular `bypassSecurityTrustHtml` from input | Trust bypass | Do not use with untrusted values |
| Duplicate IDs and named elements | DOM clobbering | Does not alter control variables |
| CSP Report-Only violations | Browser | Telemetry/analysis present |
| Trusted Types enforcing | Chromium | Plain strings blocked per policy |
| Safe SSR output yet client re-renders | Hydration/DOM update | Does not re-parse raw HTML |
| Cross-tenant data | API/DOM | Backend does not supply outside privileges |
| Very long data | UI/render | Size/resource limits |
| Upgrading sanitizer/framework/browser | Regression | Does not open unintended sinks |

Use **synthetic data, authorized test systems**, and never attack real users to confirm these invariants.

## 35. Tooling and how to review code

When reviewing a frontend codebase, prioritize searching for these API groups:

```text
innerHTML / outerHTML / insertAdjacentHTML
document.write / document.writeln
createContextualFragment / DOMParser / template.innerHTML
srcdoc
eval / new Function / setTimeout(string) / setInterval(string)
setAttribute("on...")
href / src / action / location / window.open
dangerouslySetInnerHTML / v-html / [innerHTML] / @html
bypassSecurityTrust...
```

This list is only **search hints**, not exhaustive for every framework/library. Calls may be wrapped in helpers like `renderHtml`, `showToast`, `applyContent`, or `insertSnippet`; trace the real source and behavior.

For each match, answer:

1. **Which source** can influence the value?
2. Can it be controlled by users/partners/AI/URLs/storage?
3. Through which **transformations** does it pass before the sink?
4. **Which language** does the sink actually parse?
5. If only text is needed, can it be changed to `textContent` or framework interpolation?
6. If rich HTML is needed, are **sanitizer, policy, version, trust boundary** sufficiently clear?
7. If URL/event/script, is there a **dedicated policy** instead of using an HTML sanitizer as a catch-all?
8. Are CSP/Trusted Types configured properly and monitored?
9. Has data been **authorized** server-side?
10. Which tests prove safe behavior in a real browser?

### Notes on static analysis

Lint/CodeQL/ESLint rules can spot dangerous APIs, yet:

- Not every use of `innerHTML` with a **trusted constant** is an exploitable vulnerability.
- Not every `setAttribute` is dangerous.
- An API wrapper can hide a sink.
- A variable named `escaped` does not prove the value is safe.
- Data can cross multiple files, event handlers, or state management before the sink.

Combine static analysis, dataflow review, testing, and runtime configuration.

## 36. Common misconceptions

| Misconception | Accurate understanding |
| --- | --- |
| "Data is JSON so it cannot cause DOM XSS." | JSON is transport; when put into `innerHTML` it becomes HTML source. |
| "`innerHTML` does not run `script` tags so it is safe." | Other HTML carries event handlers/URLs and DOM XSS risk. |
| "Replacing `innerHTML` with `insertAdjacentHTML` solves it." | Both parse HTML. |
| "`DOMParser` is a sanitizer." | The parser builds a DOM tree; it does not automatically strip dangerous markup. |
| "Just delete `<script>`." | There remain attributes, URLs, SVG/MathML, and parser mutations. |
| "Block `<` everywhere." | Does not replace URL/JS policy and can break valid data. |
| "`textContent` means data is authorized." | It only prevents HTML parsing at the current sink. |
| "`setAttribute` is always safe." | Depends on attribute name and value; `onclick`/`srcdoc` are especially dangerous. |
| "Data in `dataset` is always safe in every step." | It can be passed into a dangerous sink later. |
| "If a URL is HTML-escaped, `javascript:` is safe." | HTML escaping does not check protocol/scheme. |
| "Checking that a URL starts with HTTPS is enough." | Must parse and check origin/host/port per policy. |
| "CSP fixes all DOM XSS." | CSP is defense-in-depth, not a replacement for fixing source → sink. |
| "TrustedHTML means HTML is automatically clean." | Value depends on the policy creating `TrustedHTML`. |
| "Once sanitized, concatenating any raw HTML is fine." | Appended strings re-open injection. |
| "Framework escapes text so raw HTML directives are also safe." | Escape hatches must be reviewed per framework. |
| "Angular `[innerHTML]` and raw DOM `innerHTML` are identical." | Angular has contextual sanitization; bypass alters protection. |
| "jsdom test sees no script run means safe." | Simulated DOM does not replace browser security behavior. |
| "Only URL query is an untrusted source." | Storage, messages, APIs, WebSockets, and saved content are also sources. |
| "Any HTML injection is automatically account takeover." | Must verify script execution, privileges, origin, and actual impact. |

## 37. Comprehensive scenario: multi-tenant notes and notifications app

An application allows users to create formatted notes, receive notifications from a partner widget, and open documentation links.

### Design by data type

1. **Plain-text notifications:** `message` from API displayed via `textContent`, not `innerHTML`.
2. **Rich HTML notes:** Server stores content per policy; frontend uses sanitizer and tag/attribute allowlist, then inserts fragment. Inspect content in both preview and main flows.
3. **Documentation links:** API returns resource ID; app builds URL via route or URL parser with same-origin/host allowlist.
4. **Partner widget:** `postMessage` verifies `origin` and expected source window; data schema allows only permitted operations.
5. **CSS/theme:** User picks `info/warning/danger` enum; app maps to fixed classes.
6. **Complex HTML preview:** Runs in properly sandboxed iframe/separate origin; granted no unnecessary cookies, secrets, or capabilities.
7. **Authorization:** Backend does not return tenant B's notes to a tenant A principal, even when frontend uses only a text sink.
8. **CSP/Trusted Types:** Reduces risk of new raw HTML sinks appearing; roll out report-only then enforce per browser support.
9. **Caching:** Do not share rendered HTML across tenants or out-of-policy principals.
10. **Testing:** Text, rich HTML, URL, message, policy, sanitizer upgrades, multi-tenant, and real browsers.

```mermaid
flowchart LR
    A[Client API / postMessage / storage] --> B[Validate source + schema]
    B --> C[AuthZ data / operation]
    C --> D{Content type}
    D -->|Text| E[textContent]
    D -->|Rich HTML| F[Sanitize + Trusted Types]
    D -->|URL| G[URL parser + allowlist]
    D -->|Action| H[Operation registry]
    E --> I[DOM / UI]
    F --> I
    G --> I
    H --> I
    J[CSP + monitoring + browser tests] --> I
```

**Highlight:** A single frontend can have multiple sink types, each needing **its own policy**. Passing all input through a single `escapeHtml` function and using it everywhere is not a secure architecture.

## 38. DOM sink review checklist

- [ ] Identified sources: query/hash, `postMessage`, JSON API, WebSocket, storage, DOM attributes, saved data?
- [ ] Traced data flow to the final sink, including through formatters/state/DOM round-trips?
- [ ] For plain-text data, used `textContent`, `createTextNode`, or framework text interpolation?
- [ ] Removed unnecessary `innerHTML`, `outerHTML`, `insertAdjacentHTML`, and `document.write`?
- [ ] Audited `DOMParser`, `createContextualFragment`, `template.innerHTML`, and `iframe.srcdoc`?
- [ ] Avoided `eval`, `Function`, and string timers with user-supplied data?
- [ ] Avoided event-handler attributes and used `addEventListener` with fixed callbacks?
- [ ] Are element/attribute/class/option names allowlisted instead of freely chosen by the client?
- [ ] Are URLs parsed and checked for scheme, origin/host/port, and redirects per business rules?
- [ ] Do CSS/styles use approved classes/properties with validated values?
- [ ] Does rich HTML use a maintained sanitizer, appropriate tag/attribute policy, and separate URL policy?
- [ ] Avoided modifying or concatenating raw markup after sanitization?
- [ ] Considered SVG/MathML, templates/partials, DOM clobbering, and mutation XSS?
- [ ] Do Trusted Types policies genuinely sanitize, without permissive default policies?
- [ ] Is CSP configured per browser support, without relying solely on CSP?
- [ ] Have framework raw HTML escape hatches been reviewed (React/Vue/Angular/Svelte)?
- [ ] Is `postMessage` data handled safely with exact origin/source/schema checks?
- [ ] Has the backend checked tenant/owner/field permissions and actions before supplying data?
- [ ] Are there limits on data size, render rate, node count, and resources?
- [ ] Are caches and background rendering scoped properly without mixing tenants?
- [ ] Do errors/logs/APM avoid leaking tokens, sensitive raw HTML, or unauthorized data?
- [ ] Do unit tests prove text creates no HTML nodes and sanitizers strip event attributes?
- [ ] Do integration tests run in real browsers with CSP/Trusted Types and authorized synthetic data?
- [ ] Are there regression tests after updating browsers, sanitizers, frameworks, and rich-text editors?

## 39. Remember

A **DOM sink** is where data is passed to browser or framework APIs to **display, parse markup, choose URLs, or perform behaviors**. An untrusted string can be completely normal when entering `textContent`, yet become dangerous if used as **HTML source, JavaScript source, event handler, or out-of-policy URL**.

Effective defenses in order:

1. **Choose a safe sink:** Text enters `textContent`/text nodes; DOM structure is built via APIs and fixed tags/attributes.
2. **Only parse HTML when genuinely needed:** Rich text goes through an allowlisted sanitizer; control URLs and do not append raw input after sanitizing.
3. **Separate policies by context:** JS execution, event handlers, URLs, CSS, iframes, and framework raw HTML directives require distinct protections.
4. **Defense-in-depth:** Trusted Types and CSP, server authorization, resource limits, real-browser testing, and monitoring.

**Invariant to maintain:** External data may only describe **permitted content or business choices**, and must never determine **HTML/JavaScript syntax, navigation targets, or privileged actions** executed by the browser and application.
