# Safe textContent: displaying untrusted data without parsing it as HTML

## Learning Objectives

After this lesson, learners can:

1. Explain accurately what `Node.textContent` does when **reading** from and **writing** to a DOM node.
2. Understand why assigning data to `textContent` of a **text-displaying element** generally prevents DOM-based XSS caused by data being parsed as HTML, whereas `innerHTML` has a different security boundary.
3. Distinguish `textContent`, `innerText`, `innerHTML`, `createTextNode`, `insertAdjacentText`, `value`, and ways of adding nodes via DOM APIs.
4. Build safe UIs with plain text, lists, comments, tables, notifications, and search results in JavaScript without manually concatenating HTML from user data.
5. Recognize an important limitation: `textContent` is **not a universal sanitizer**; writing into `script`, `style`, or using the string in other sinks can still be dangerous.
6. Choose context-appropriate controls for URLs, HTML attributes, CSS, rich HTML, Markdown, framework escape bypasses, and stored content.
7. Write unit/integration tests that verify the **actual DOM structure**, rather than relying solely on whether a test string executes.

This lesson belongs to the **JavaScript and DOM** chapter in module **SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION**. The module studies injection vulnerabilities where untrusted data is interpreted as commands, queries, or executable syntax—covering SQL/NoSQL, OS command, LDAP, XPath, template, XSS, and prompt injection—alongside parameterization, output encoding, testing, and context-aware defenses. The direct topic here is **safe `textContent`**: how to preserve the boundary between data strings and DOM structure when displaying content from untrusted sources.

## 1. Core rule: data must go into a text node

Suppose a service receives a display name from a user:

~~~json
{
  "displayName": "O'Neil <developer>"
}
~~~

A name with quotes, `<`, and `>` can still be **valid data**. The UI goal is to display it verbatim:

~~~text
O'Neil <developer>
~~~

Recommended implementation path:

~~~javascript
const target = document.getElementById("display-name");
const displayName = profile.displayName;

target.textContent = displayName;
~~~

Assigning `textContent` on a normal HTML element such as `div`, `span`, or `p` replaces the element's child content with **a text node containing the data string** (or clears content when assigning an empty string). The browser does not use the HTML parser to turn `<` in the string into a new element.

**The safety lies in the DOM sink**, not in whether the username lacks certain special characters. Characters with HTML syntax are preserved as text.

Compare with the wrong approach:

~~~javascript
// WRONG: untrusted value is processed as HTML markup.
target.innerHTML = displayName;
~~~

With `innerHTML`, the browser parses the string as an HTML fragment. Tags, attributes, links, or event handlers in the data can produce an unintended DOM. Not every string passed to `innerHTML` executes JavaScript, but **an unnecessary HTML interpretation boundary has been opened** for a simple name display requirement.

## 2. Which API does textContent belong to?

`textContent` is a property of **DOM Node**, implemented across many node types such as `Element` and `Text`. Exact behavior depends on the node:

| Node type | Reading `textContent` | Writing `textContent` |
|---|---|---|
| Normal `Element` | Concatenates contents of descendant text nodes (not layout-based) | Replaces child nodes with new text content |
| `Text` | Character content of the text node | Replaces character data in the text node |
| `DocumentFragment` | Retrieves text content from internal nodes | Replaces children with new text |
| `Document` or `DocumentType` | Per DOM API, value is typically `null` | Not the way to update document content |

For **HTML elements displaying text content**, writing `element.textContent = data` is a safe sink for rendering text. This is the scope within which the phrase "`textContent` is safe" holds practical meaning.

Do not interpret that phrase as "any `textContent` anywhere can never lead to code execution". For example, `script` and `style` elements have **distinct semantics** when used by the browser; the lesson will analyze this in a later section.

### Do you need to HTML-escape before assigning textContent?

No. If a string has already been HTML-encoded such as `&lt;developer&gt;` and is then passed into `textContent`, the browser will display the literal characters `&lt;` and `&gt;`, without automatically decoding them into `<` and `>` during this assignment.

~~~javascript
const box = document.createElement("div");

box.textContent = "<b>Hello</b>";
// On screen displays: <b>Hello</b>
// Does not create a <b> element inside box.

box.textContent = "&lt;b&gt;Hello&lt;/b&gt;";
// On screen displays: &lt;b&gt;Hello&lt;/b&gt;
// Causes double-encoding at the display experience level.
~~~

**Principle:** pass the **original text value** to DOM text APIs; use output encoding when *manually building an HTML string* for an appropriate HTML context.

## 3. Data flow and trust boundary crossing points

~~~mermaid
flowchart LR
    A["Untrusted source: input / API / DB / URL / webhook"] --> B["Parse data and validate schema"]
    B --> C["Data string"]
    C --> D{"DOM sink"}
    D -->|textContent or createTextNode| E["Text node: displayed verbatim"]
    D -->|innerHTML or HTML parser| F["HTML element/attribute tree"]
    F --> G["Risk of XSS/HTML injection if uncontrolled"]
    E --> H["Displayed UI"]
    G --> H
~~~

Untrusted data sources are not limited to the current request. They can be:

- Input from forms, query parameters, URL fragments, `postMessage`, or client-side storage.
- JSON APIs, GraphQL responses, database records, caches, search indexes, logs.
- Content from forums, chat, comments, profiles, emails, and external documents.
- CSV/XML import data, filenames, metadata, or responses from an integrated service.
- Content generated by AI/agents, even when returned by an internal backend.

When a source has been stored, an improper rendering path can still produce **Stored XSS**. When the flaw lies in JavaScript manipulating the DOM, it can also be described as **DOM-based XSS**. "Stored" describes the data lifecycle; "DOM-based" describes where the boundary is broken. Both concepts can coexist.

### Invariant rule

~~~text
untrusted source
  -> parse/validate
  -> typed data value
  -> textContent on display element
  -> browser has only a text node, no markup from that value
~~~

If the data is forwarded into a URL, CSS, JavaScript source, or an HTML parser in a later step, **a new boundary** must be evaluated—do not rely on the fact that it previously passed through `textContent`.

## 4. Visual example: same string, two different DOMs

Setup:

~~~html
<section>
  <div id="safe-target"></div>
  <div id="unsafe-target"></div>
</section>
~~~

Illustrative JavaScript:

~~~javascript
const sample =
  '<img src="missing-example.png" onerror="console.log(1)">';

const safe = document.getElementById("safe-target");
const unsafe = document.getElementById("unsafe-target");

safe.textContent = sample;
unsafe.innerHTML = sample; // Demonstrates flaw only; do not use for real input.

console.log(safe.querySelector("img"));   // null
console.log(unsafe.querySelector("img")); // HTMLImageElement
console.log(safe.textContent === sample); // true
~~~

The difference lies in the **DOM structure**:

| Check | Assigning `textContent` | Assigning `innerHTML` |
|---|---|---|
| Does string `<img ...>` appear as text? | Yes | No, parsed into an element |
| Is an `img` node created from data? | No | Yes |
| Is an event-handler attribute created from data? | No | Possibly |
| Is rich HTML sanitization needed? | No, because HTML is not parsed for text | Yes, if HTML source is untrusted and markup is truly needed |
| Can existing descendants be lost? | Yes, setter replaces children | Yes, setter also replaces descendants |

In testing environments, there is no need to rely on whether the event handler executes to conclude injection. A CSP might block the handler while **the DOM is still unexpectedly altered**. Good tests should assert `querySelector("img") === null` on plain-text rendering paths.

## 5. How do textContent, innerHTML, and innerText differ?

| API | Parses string as HTML? | Typical use | Notes |
|---|---|---|---|
| `element.textContent = data` | **No** for ordinary HTML elements | Displaying plain text | Preferred for user-supplied text |
| `element.innerHTML = data` | **Yes** | Rendering HTML fragments | Requires trusted/properly sanitized HTML per policy |
| `element.outerHTML = data` | **Yes** | Replacing element itself with HTML | Can turn data into new structure |
| `element.innerText = data` | Does not interpret string as raw HTML | Displaying text per rendered-text semantics | More layout/CSS-dependent; setter may create line breaks |
| `document.createTextNode(data)` | No | Creating standalone text node | Good when building structured DOM |
| `element.insertAdjacentText(..., data)` | No | Inserting text at specific position | Not equivalent to `insertAdjacentHTML` |
| `element.append(data)` | With string argument: creates text node | Appending text after existing children | Note `Node` arguments are real nodes |
| `element.replaceChildren(data)` | With string argument: creates text node | Replacing children with text | Also accepts node objects; check source |

`innerText` is not a "more secure version" of `textContent`. It reflects **rendered text** and can trigger layout/reflow calculation when read. `textContent` works with text content in the DOM without requiring layout reads. For displaying plain data, `textContent` is usually simpler and more predictable.

### Reading textContent is not equivalent to reading what the user sees

~~~html
<div id="box">
  <span>Visible</span>
  <span hidden>Hidden content</span>
</div>
~~~

~~~javascript
const box = document.getElementById("box");
console.log(box.textContent);
// Includes text in descendants, including hidden elements;
// may include whitespace/newlines produced by HTML source.
~~~

Do not use `textContent` as a basis to determine whether data is allowed to be displayed or exported. It is a **DOM property**, not an authorization check, PII filter, or "read only visible screen text".

## 6. Repeated updates without introducing HTML injection

A notification region can change as requests complete:

~~~html
<p id="status-message" role="status" aria-live="polite"></p>
~~~

~~~javascript
const statusMessage = document.getElementById("status-message");

function setStatus(message) {
  if (typeof message !== "string" || message.length > 500) {
    throw new TypeError("Invalid status message");
  }
  statusMessage.textContent = message;
}

setStatus("Saved: O'Neil <manager>");
~~~

When `setStatus` runs again, old text content is replaced rather than accumulating an HTML string processed by the parser. This works well for toasts, error messages, document names, status labels, search results, and preview text.

However:

- Assigning `textContent` on a parent can delete **all child elements** and event listeners attached directly to those removed children.
- If a parent contains controls, icons, or rich structure, assign text to a **dedicated child element for text**, rather than overwriting the widget root.
- Do not insert raw server error messages containing secrets/stack traces: `textContent` prevents HTML injection, not **internal data leakage**.
- Excessively long content still affects UX/memory/layout; validate length per contract.

## 7. Building structured DOM: createElement + textContent

If the UI needs icons, tags, lists, or links, you do **not** always have to use `innerHTML`. Fixed elements can be created with DOM APIs, placing data into text nodes.

Example rendering a comment:

~~~javascript
function renderComment(comment) {
  if (
    !comment ||
    typeof comment.author !== "string" ||
    typeof comment.body !== "string"
  ) {
    throw new TypeError("Invalid comment");
  }

  const article = document.createElement("article");
  article.className = "comment";

  const author = document.createElement("strong");
  author.className = "comment-author";
  author.textContent = comment.author;

  const body = document.createElement("p");
  body.className = "comment-body";
  body.textContent = comment.body;

  article.append(author, body);
  return article;
}

const root = document.getElementById("comment-list");
const comment = {
  author: 'User <team lead>',
  body: '<img src=x onerror="console.log(1)">'
};

root.appendChild(renderComment(comment));
~~~

In the example:

1. Tag names `article`, `strong`, and `p` are **determined by source code**.
2. Client data goes into `textContent` and does not determine tags, event handlers, or attribute names.
3. `className` has constant values defined by code, not derived from raw `comment.body`.
4. The DOM structure is created explicitly and easily tested with `querySelector`.
5. Even though the comment was retrieved from a database, it must still be treated as untrusted data at the sink.

Regarding authorization, the caller creating a comment needs write permission; the viewer needs read permission. `textContent` handles **rendering**, not checking whether the user is permitted to see this comment.

## 8. Lists and tables: avoid concatenating HTML in loops

Common anti-pattern:

~~~javascript
// WRONG: turns entire array of names into an unencoded HTML string.
list.innerHTML = names
  .map((name) => "<li>" + name + "</li>")
  .join("");
~~~

Safe approach:

~~~javascript
function renderNameList(list, names) {
  if (!Array.isArray(names) ||
      !names.every((name) => typeof name === "string")) {
    throw new TypeError("Expected array of names");
  }

  const fragment = document.createDocumentFragment();

  for (const name of names) {
    const li = document.createElement("li");
    li.textContent = name;
    fragment.appendChild(li);
  }

  list.replaceChildren(fragment);
}
~~~

`DocumentFragment` batches new nodes before inserting into the DOM. It is not a sanitizer, but pairs well with `createElement` and `textContent` to avoid building HTML strings.

### Data tables

~~~javascript
function addTableRow(tbody, row) {
  const tr = document.createElement("tr");
  for (const value of [row.name, row.email, row.status]) {
    const td = document.createElement("td");
    td.textContent = String(value ?? "");
    tr.appendChild(td);
  }
  tbody.appendChild(tr);
}
~~~

This is a **text** rendering pattern. For business data, schema validation is needed before calling `String(value)`; do not let an arbitrary client object be coerced to string and used as a trusted ID or display value. `textContent` does not turn a mistyped object into valid data.

## 9. append, replaceChildren, and insertAdjacentText

The following three approaches can be used when wanting to avoid HTML parsing:

~~~javascript
const box = document.createElement("div");

box.append("Hello ", user.displayName);
// For string arguments, creates text nodes.

box.replaceChildren("New name: ", user.displayName);
// Replaces all children with new text nodes.

box.insertAdjacentText("beforeend", " | Status: " + user.status);
// Inserts text at specified position without parsing HTML.
~~~

Distinguish clearly from:

~~~javascript
// REQUIRES HTML source control/sanitization:
box.insertAdjacentHTML("beforeend", user.displayName);
~~~

`append` and `replaceChildren` also accept **Node objects**. If an external library has already parsed an HTML string into nodes before passing them, the append method cannot automatically "undo" markup and potentially dangerous attributes. Therefore, check the **source of the Node**, not just the name of the append API.

## 10. Special characters and Unicode: preserve data verbatim

For ordinary text elements, the following strings should not be banned merely to prevent XSS:

~~~text
<b>Not bold text</b>
O'Neil "QA"
1 < 2 && 3 > 1
&lt;demo&gt;
Accented name: Nguyễn Ánh
Emoji: 🧩
Example path: C:\Users\Public
~~~

When assigned verbatim to `textContent`, they are displayed as text without parsing HTML entities or tags the way `innerHTML` does. They may still need **business validation** such as length limits, Unicode normalization, stripping out-of-contract control characters, or display policies.

### Do not decode multiple times for "pretty display"

Do not call an HTML-decode function and switch to `innerHTML` to display special symbols. Decoding does not make a string safer, and passing it through an HTML parser afterward can break data boundaries.

If an API returns strings properly formatted as JSON, use a standard JSON parser, validate string types, and assign `textContent`. There is no need to turn data into HTML strings to display Unicode or newlines.

## 11. Important exception: textContent on script and style

An oversimplified piece of advice is "`textContent` is **always** safe". That is inaccurate if the **destination** is an element whose text the browser processes as an **executable language or with special semantics**.

### Do not write untrusted JavaScript code into script.textContent

~~~javascript
// WRONG: untrustedCode becomes the source of a new inline script.
const script = document.createElement("script");
script.textContent = untrustedCode;
document.head.appendChild(script);
~~~

`textContent` here still creates **text content**, yet the browser will treat the text of a **script element attached to the document** as JavaScript according to script type/CSP/browser rules. A dynamically created script can execute when appended; do not rely on the behavior of an already-connected script node to infer that a new script is safe.

The bug is not that a text node was converted by the HTML parser into `<script>`; the bug is that **the destination is a JavaScript code region**. This is a second boundary after the DOM API.

### Do not put arbitrary CSS into style.textContent

~~~javascript
// WRONG if rawCss is controlled by an untrusted source.
const style = document.createElement("style");
style.textContent = rawCss;
document.head.appendChild(style);
~~~

The browser interprets that text as CSS. This does not automatically equate to arbitrary JavaScript execution in modern browsers, but it can lead to **CSS injection, UI manipulation, network requests via permitted CSS features**, or violations of UI policies. Use allowlisted CSS classes and style properties instead of allowing raw CSS source.

### Boundary by destination

| Destination of `textContent` write | Result |
|---|---|
| `p`, `span`, `div`, `li` for displaying text | Data becomes a text node, no HTML parsing |
| Newly document-inserted `script` | Text can become **JavaScript source** |
| Newly document-inserted `style` | Text becomes **CSS source** |
| `textarea` | Replaces child text/default content; for active form values use `.value` |
| `template` or `noscript` | Must understand element semantics and subsequent usage; do not treat as ordinary text rendering |

Therefore, state accurately: **Writing data to `textContent` of ordinary text-displaying elements is a safe way to avoid turning strings into HTML markup at that sink.**

## 12. input, textarea, and form controls: normally use value

For `input` and `textarea`, what the user is editing is usually the **form control value**, not child text nodes.

~~~javascript
const input = document.querySelector("#display-name-input");
input.value = profile.displayName;

const textarea = document.querySelector("#notes");
textarea.value = profile.notes;
~~~

`input.value` and `textarea.value` are APIs meant for data inside controls. They do not parse strings as HTML markup merely because the value contains `<` or `>`.

However:

- Setting `.value` does not prove the user has permission to view/edit the content.
- Do not use `input.value` as proof that a value has been validated for the backend; clients can send arbitrary requests.
- If `.value` is later passed into `innerHTML`, DOM XSS risk returns.
- When creating `<option>`, set `.textContent` for the label and `.value` for the separate identifier, with appropriate mapping/validation.
- When needing to set a placeholder, `input.placeholder = text` sets a data attribute/property with a fixed name; it is not HTML parsing.

Select example:

~~~javascript
function addChoice(select, code, label) {
  if (typeof code !== "string" || typeof label !== "string") {
    throw new TypeError("Invalid choice");
  }
  const option = document.createElement("option");
  option.value = code;        // Form ID/code.
  option.textContent = label; // Text label, no markup parsing.
  select.appendChild(option);
}
~~~

Do not use `select.innerHTML += "<option>..." + label + "</option>"` with untrusted labels.

## 13. textContent does not protect URL sinks

Suppose the UI needs to display a link:

~~~javascript
const link = document.createElement("a");
link.textContent = userProvidedLabel; // Safe text label.
link.href = userProvidedUrl;          // Still requires URL policy.
~~~

Here `link.textContent` only protects the **link label**, not the **destination URL**. A URL with an inappropriate scheme or pointing to a spoofed page can pose an independent risk.

Design example allowing only HTTPS links to approved hosts:

~~~javascript
const ALLOWED_HOSTS = new Set([
  "docs.example.com",
  "help.example.com"
]);

function normalizeApprovedUrl(raw) {
  if (typeof raw !== "string" || raw.length > 2048) {
    throw new TypeError("Invalid URL");
  }

  let url;
  try {
    url = new URL(raw);
  } catch {
    throw new TypeError("Invalid URL");
  }

  if (
    url.protocol !== "https:" ||
    url.username !== "" ||
    url.password !== "" ||
    !ALLOWED_HOSTS.has(url.hostname)
  ) {
    throw new Error("URL is not allowed");
  }

  return url.href;
}

function makeResourceLink(rawLabel, rawUrl) {
  const a = document.createElement("a");
  a.textContent = rawLabel;
  a.href = normalizeApprovedUrl(rawUrl);
  a.rel = "noopener noreferrer";
  return a;
}
~~~

The `example.com` domains are examples only and must be replaced with real product-approved hosts. If the product allows any HTTPS URL, the rules may differ, though phishing/navigation and policy still need review.

**Important:** Browser URL validation does not replace backend SSRF protection if the server will fetch the URL itself. Server-side fetches must additionally check IP/DNS/redirects/ports/protocols, as backend programs have different network access rights than browsers.

## 14. Attributes: setAttribute does not mean every attribute is safe

An element can hold many attributes:

~~~javascript
const image = document.createElement("img");
image.alt = userProvidedCaption;
image.title = userProvidedCaption;
~~~

`alt` and `title` are suitable places for short text per contract. But do not generalize to:

~~~javascript
// WRONG: client chooses both attribute name and value.
element.setAttribute(req.attributeName, req.attributeValue);
~~~

Some attributes relate directly to code and execution semantics:

- `onclick`, `onerror`, and other **event handler attributes**.
- `href`, `src`, `action`, `formaction`, or URL-bearing properties.
- `iframe`'s `srcdoc`, where a string can become an **HTML document**.
- `style`, an area with CSS syntax.
- `id` and `name` in certain structures, which can cause **DOM clobbering** or selector collisions when the app relies on DOM names.

Fix **attribute names** in source code, validate value types/semantics separately, and avoid event-handler/HTML/script sinks. For labels, text, or titles, use appropriate DOM properties; for links, validate URLs as in the previous section.

### DOM clobbering is a different problem

Parsed HTML can create elements with `id` or `name` matching names that JavaScript application code relies on, leading to strange behavior. **`textContent` does not create HTML elements from data**, thus avoiding this path when only displaying text.

However, if the system still accepts raw HTML elsewhere, ID/name collisions, namespaces, and DOM references must be handled in the HTML sanitization policy. Do not treat `textContent` on one screen as proof that other screens are safe.

## 15. When is textContent insufficient because rich text is needed?

If the product genuinely permits:

- Bold, italics, headings, and lists.
- Links, tables, blockquotes.
- Certain content authored with Markdown/WYSIWYG.

then `textContent` will show HTML tags as literal characters, **not preserving formatting**. There are three main approaches:

| Requirement | Appropriate approach |
|---|---|
| No HTML needed, only text and line breaks | `textContent` + CSS `white-space: pre-wrap` |
| Known set of UI components needed | `createElement`, `classList`, `textContent` in a fixed renderer |
| Receiving HTML fragments from a rich editor | **HTML sanitization** via reviewed library and allowlist, then pass only controlled output to HTML sink |

### Do not use regex to filter HTML

HTML has many cases of parser error recovery, entities, attributes, SVG/MathML, nested tags, quoting styles, and DOM mutation. A custom function just finding/removing `<script>` or the word `onerror` cannot protect against all cases.

Example using DOMPurify when rich HTML is genuinely required:

~~~javascript
import DOMPurify from "dompurify";

function showRichFragment(target, rawHtml) {
  if (typeof rawHtml !== "string") {
    throw new TypeError("Expected HTML string");
  }
  const sanitized = DOMPurify.sanitize(rawHtml, {
    ALLOWED_TAGS: [
      "p", "br", "strong", "em", "ul", "ol", "li", "a"
    ],
    ALLOWED_ATTR: ["href", "title"]
  });

  // Only use HTML sink after passing an inspected sanitizer/policy.
  target.innerHTML = sanitized;
}
~~~

Architectural example: must verify URL schemes, host/destination if required by product, sanitizer version, and DOM adapter when used on the server. Do not modify/concatenate raw HTML **after** sanitization. If data does not need rich formatting, do not switch to `innerHTML` just for UI convenience.

### Markdown formats can lead to HTML

When rendering Markdown, some libraries allow raw HTML or extensions generating HTML. If users submit Markdown, the output is an HTML fragment put into the DOM, so check:

1. Does the Markdown renderer enable raw HTML?
2. Are link/image URLs checked for schemes?
3. Do syntax highlighters, linkify, or plugins add markup **after** sanitization?
4. Does the resulting HTML pass through an appropriate sanitizer before assignment to an HTML sink?
5. Do preview, server-render, and email renderer share the same policy?

## 16. Framework interpolation and APIs that bypass default escaping

Many frameworks already provide ways to render text with **equivalent semantics** to `textContent`, even if internal implementations do not necessarily call the same DOM setter.

| Framework | Normal text rendering path | HTML rendering path needing review |
|---|---|---|
| React | JSX `{user.name}` in text position | `dangerouslySetInnerHTML` |
| Vue | `{{ user.name }}` or `v-text` | `v-html` |
| Angular | `{{ user.name }}` and context-aware bindings | Raw DOM APIs, `bypassSecurityTrustHtml` |
| Svelte | Text interpolation | `{@html ...}` |
| Thymeleaf | `th:text` | `th:utext` |
| Handlebars | `{{value}}` | `{{{value}}}` |

### React

~~~jsx
function ProfileName({ user }) {
  return <span className="profile-name">{user.displayName}</span>;
}
~~~

React renders text expressions via its escaping mechanism, not treating `displayName` as HTML source in text position. Do not replace with:

~~~jsx
// REQUIRES HTML from trusted/sanitized source, do not use for displayName.
<span dangerouslySetInnerHTML={{ __html: user.displayName }} />
~~~

### Vue

~~~html
<span>{{ user.displayName }}</span>
<span v-text="user.displayName"></span>
~~~

`v-text` sets text content instead of an HTML fragment. Conversely, `v-html` is a raw HTML rendering path requiring an appropriate HTML policy.

### Angular

Angular template interpolation is generally handled safely by the framework for text. Bindings into HTML/URL/style have **different security contexts**, so do not use "framework has escaping" as proof that all bindings are safe. Calling `DomSanitizer.bypassSecurityTrustHtml` bypasses protection at the corresponding HTML context; do not apply it to untrusted data.

### DOM manipulation outside the framework

A React/Vue/Angular component that is safe in its template can still suffer DOM XSS if external library code directly calls:

~~~javascript
// WRONG: component bypasses default escaping.
document.querySelector("#external-preview").innerHTML =
  apiResult.description;
~~~

Security assessment must follow the **real path to the DOM sink**, including UI libraries, charts, tooltips, editors, Markdown previews, and custom directives.

## 17. Caution with template literals and string interpolation

JavaScript template literals **do not inherently cause injection**. What matters is **where the resulting string is used**.

~~~javascript
const message = "Hello " + userName + "!";

// RIGHT: message goes into a DOM text node.
greeting.textContent = message;

// WRONG: message goes into the HTML parser.
greeting.innerHTML = "<strong>" + message + "</strong>";
~~~

If a `strong` tag is needed:

~~~javascript
const strong = document.createElement("strong");
strong.textContent = "Hello " + userName + "!";
greeting.replaceChildren(strong);
~~~

This is a vital technique: **HTML structure created by the application**, **text content supplied by data**. No need to invent complex escape syntax or strip all special characters from usernames.

### A safe template does not mean every context is text

If the string is used to build a URL, CSS selector, SQL, shell command, regex pattern, JSON inside an inline script, or a DSL, it enters **another interpreter**. In that case, use the protection mechanism of the new context rather than relying on a variable named `message` or the fact that it was previously assigned to a text node.

## 18. JSON responses, localStorage, and postMessage are still not trusted data

Data that has gone through JSON serialization can still contain markup-like strings:

~~~json
{
  "message": "<img src=x onerror=console.log(1)>"
}
~~~

Parsing JSON:

~~~javascript
const response = await fetch("/api/notifications");
if (!response.ok) throw new Error("Cannot load notifications");

const data = await response.json();
if (typeof data.message !== "string") {
  throw new TypeError("Unexpected API response");
}

document.getElementById("notice").textContent = data.message;
~~~

**JSON is a data format**, not a sanitizer and does not determine a safe frontend sink. Assigning `data.message` to `textContent` is what protects the HTML boundary in this example.

Similarly, `localStorage`, `sessionStorage`, `URLSearchParams`, `location.hash`, and `postMessage` can carry content controlled by untrusted parties. When receiving `postMessage`, check origin/source and schema per design; using `textContent` only handles **text rendering**, not replacing message source validation or permitted actions.

### Do not decode and parse HTML to "restore" data

If a system stores `&lt;b&gt;hello&lt;/b&gt;` in a text field due to an old migration, do not use:

~~~javascript
// WRONG: turns text-looking encoded data into HTML parser input.
preview.innerHTML = decodeHtmlEntities(apiValue);
~~~

Define the data schema clearly: **plain text** or **HTML fragment**. If plain text, render as text; if rich HTML, use a properly policed sanitization pipeline. Do not use `innerHTML` as a convenient text converter.

## 19. textContent does not replace authorization and validation

Example of a profile name displayed safely:

~~~javascript
document.getElementById("profile-title").textContent =
  profile.displayName;
~~~

This only ensures the name does not become HTML markup at **this target element**. It does not answer:

- Is the viewer authorized to access that profile?
- Does the data belong to the right tenant/owner?
- Does the field contain personal info the API is not permitted to return?
- Is the name too long, breaking layout or exhausting resources?
- Does the API accept objects/arrays instead of strings?
- Is there a second rendering path for the same field using `innerHTML`?

Schema validation can verify `displayName` is a non-empty string, enforce length limits, and apply Unicode policy. **No need to ban quotes, `<`, or `&` merely out of HTML injection fears** when rendering via text APIs.

Independent controls:

~~~text
Backend authorization: Who is allowed to read the data?
API schema: Is the data the right type/scope?
Frontend DOM sink: Text or HTML markup?
Browser/security policy: Are CSP, Trusted Types, isolation present?
Output handling: Does the data go into another sink afterward?
~~~

No single step replaces all the others.

## 20. How do CSP and Trusted Types help when textContent is already used?

**Content Security Policy (CSP)** and **Trusted Types** are defense-in-depth mechanisms that restrict code execution or passing strings into certain injection sinks.

For text content:

~~~javascript
notice.textContent = untrustedNotice;
~~~

you **do not need to turn the string into `TrustedHTML`** to display it. In fact, trying to use a Trusted Types policy returning raw HTML just to silence `innerHTML` warnings is a design smell that needs fixing.

A strict CSP can reduce the impact of some payloads when an HTML sink still has a bug, yet:

- It does not make `innerHTML = rawText` a proper design for text.
- It may not prevent UI spoofing or unintended DOM changes.
- It does not replace resource authorization, text validation, or rich HTML sanitization.
- It must be tested in real browsers and per deployment policy.

**Trusted Types** restrict browser-supported DOM sinks when enforcement is enabled; it is not an automatic classifier determining which HTML is "business-valid". For text-only UI, using `textContent` directly remains the cleanest and clearest line of defense.

## 21. Chat interface: brief step-by-step case study

A chat application displays new messages received via WebSocket or API. Data sources may be controlled by other users; content may be stored for users to read later.

### Unsafe approach

~~~javascript
socket.addEventListener("message", (event) => {
  const item = JSON.parse(event.data);
  messages.innerHTML +=
    "<p class='message'>" + item.text + "</p>";
});
~~~

Flaws:

- `item.text` is used as **HTML source**, no longer just text.
- `innerHTML +=` reads current markup, concatenates strings, and re-parses everything, causing security and performance risks and losing DOM state/event listeners.
- No schema or message source validation.
- No viewer/channel permission check; this is an authorization flaw independent of XSS.

### Approach using DOM text nodes

~~~javascript
const messages = document.getElementById("messages");

function appendChatMessage(payload) {
  if (
    payload === null ||
    typeof payload !== "object" ||
    typeof payload.text !== "string" ||
    payload.text.length > 5000
  ) {
    throw new TypeError("Invalid chat message");
  }

  const paragraph = document.createElement("p");
  paragraph.className = "message";
  paragraph.textContent = payload.text;
  messages.appendChild(paragraph);
}

socket.addEventListener("message", (event) => {
  let data;
  try {
    data = JSON.parse(event.data);
  } catch {
    return; // Malformed JSON message.
  }

  try {
    appendChatMessage(data);
  } catch {
    // Report error to controlled observability channel; do not log secrets.
  }
});
~~~

This illustrative code only addresses the **shape and sink** of the message. A real application must also authenticate the connection/channel, verify message IDs, enforce rate limits, check conversation read access, handle message ordering, handle duplicates, and check WebSocket origin/scheme.

The key point is that nowhere does `payload.text` become HTML source. For historical data fetched from the database, use the **same text renderer** to avoid a "history" branch rendering differently from real-time messages.

## 22. Search result highlighting without HTML concatenation

A common requirement is highlighting user-searched keywords. Unsafe way:

~~~javascript
// WRONG: raw result and raw term are concatenated into an HTML string.
result.innerHTML =
  rawText.replace(rawTerm, "<mark>" + rawTerm + "</mark>");
~~~

The problem is not only that `rawTerm` has HTML syntax. Both **text before and after the keyword** can also contain HTML characters. If constructing a regex from input, there is additional **regex interpretation** and performance risk without validation/escaping.

A safe approach can use **literal substring search**:

~~~javascript
function highlightFirstMatch(rawText, rawTerm) {
  if (
    typeof rawText !== "string" ||
    typeof rawTerm !== "string" ||
    rawText.length > 10000 ||
    rawTerm.length > 100
  ) {
    throw new TypeError("Invalid text or term");
  }

  const container = document.createElement("span");

  if (rawTerm.length === 0) {
    container.textContent = rawText;
    return container;
  }

  const start = rawText.indexOf(rawTerm);
  if (start === -1) {
    container.textContent = rawText;
    return container;
  }

  const before = rawText.slice(0, start);
  const match = rawText.slice(start, start + rawTerm.length);
  const after = rawText.slice(start + rawTerm.length);

  container.append(document.createTextNode(before));

  const mark = document.createElement("mark");
  mark.textContent = match;
  container.append(mark, document.createTextNode(after));

  return container;
}
~~~

In the example:

1. `mark` is a **fixed element created by code**, not from data.
2. Text segments are created with text nodes.
3. `indexOf` finds literal substrings without compiling `rawTerm` into a regex.
4. No `innerHTML`, `insertAdjacentHTML`, or `eval`.
5. The code only highlights the **first occurrence**; if multiple matches are needed, design an iteration mechanism and limit node count to avoid an oversized DOM.

Testing can use `rawText = "A <b>dog</b> named dog"` and `rawTerm = "dog"`: after rendering, the DOM contains only the `mark` element created by code, and no `b` element from data.

## 23. Stored data: do not trust the database as a sanitizer

Stored XSS often occurs when data is written safely into a database yet rendered through an unsafe HTML sink.

~~~text
Client submits content containing <img ...>
  -> Backend saves via prepared statement
  -> Database stores exact string
  -> GET API returns valid-schema JSON
  -> Frontend:
      A. textContent   => text, does not create img
      B. innerHTML     => HTML parser, can create img
~~~

Case A protects against XSS at the DOM text sink. However, **all display paths** must be reviewed:

- User pages.
- Admin, log management, and customer support pages.
- Search results and autocomplete.
- Toasts, tooltips, modals, notifications.
- Email previews and rich editor previews.
- Mobile WebViews, print views, and HTML exports.

A record may be displayed safely on page A yet cause a bug on page B. Standardize on a shared component for **plain-text rendering** rather than writing ad-hoc rendering code everywhere.

### No need to HTML-encode when storing plain text

For plain-text fields, it is generally best to store the original text with appropriate schema/length; **encode at the output context**. If you always HTML-encode on storage, data becomes mangled in JSON, PDF, search, and `textContent` UIs. Additionally, developers might decode it on another path and inadvertently open an HTML boundary.

If the product genuinely stores rich HTML fragments, that is a **different schema** and needs a dedicated sanitization workflow with its own policy. Do not use an ambiguous field that is sometimes text and sometimes HTML without distinguishing data and usage context.

## 24. Common mistakes assuming "textContent is safe" is enough

| Practice | Why is it still a problem? | Fix |
|---|---|---|
| Assign `textContent` to `p`, then read and use `innerHTML` on another page | Later sink parses HTML again | Continue using text API everywhere text is needed |
| Assign arbitrary source to `script.textContent` | Text becomes JavaScript source when script executes | Do not create scripts from data |
| Assign raw CSS to `style.textContent` | Browser interprets CSS | Use class/style allowlist |
| Set link label via `textContent` while client URL is unvalidated | URL still has distinct semantics | URL policy |
| Assign `textContent` on widget's parent element | Deletes children, state/listeners | Use a dedicated text container |
| Call `textContent` for rich HTML content | Displays markup as text; not a security bug, but breaks requirements | Structured safe renderer or sanitizer |
| Encode HTML entities then assign `textContent` | Displays `&lt;` instead of `<` | Assign validated raw text |
| Use `textContent` yet leak secrets/PII in string | Not XSS, yet still exposes data | Backend projection and authorization |
| Assign to `textContent` then use text as CSS selector/query | Another parser follows | Validate/allowlist for that parser |
| Use `setAttribute` with client-supplied name | Can pick event/URL/HTML attributes | Set only code-approved attributes |
| Trust third-party rich text nodes then `append` | Node already holds active markup | Verify node source and HTML policy |
| Assign `textContent` on non-existent node | Runtime exception, fails to handle data | Check element exists, fail clearly |

### Distinguishing functional bugs from vulnerabilities

If you want to display multiline text and assigning `textContent` makes the screen look like a single line, that is a **CSS/rendering** issue, not a reason to switch to `innerHTML`. You can use:

~~~css
.message-body {
  white-space: pre-wrap;
  overflow-wrap: anywhere;
}
~~~

If you need to attach icons or links, build **fixed elements** with DOM APIs and assign data parts into text nodes. Only choose raw HTML when there is a genuine rich HTML requirement and a strict policy.

## 25. Unit testing: proving strings do not become HTML nodes

Test example running in an environment with `document` (browser or configured test DOM):

~~~javascript
function renderPlainText(container, value) {
  if (!(container instanceof Element)) {
    throw new TypeError("Expected DOM element");
  }
  if (typeof value !== "string") {
    throw new TypeError("Expected string");
  }
  container.textContent = value;
}

function assert(condition, message) {
  if (!condition) throw new Error(message);
}

function testPlainTextRender() {
  const container = document.createElement("div");
  const samples = [
    "Alice",
    "O'Neil <developer>",
    '<b>not bold</b>',
    '<img src=x onerror="console.log(1)">',
    '<script>console.log(1)</script>',
    "&lt;tag&gt;",
    "Hello 🧩"
  ];

  for (const sample of samples) {
    renderPlainText(container, sample);

    assert(
      container.textContent === sample,
      "The original string must be preserved"
    );
    assert(
      container.childNodes.length === 1 &&
      container.firstChild.nodeType === Node.TEXT_NODE,
      "A text node was expected"
    );
    assert(
      container.querySelector("*") === null,
      "No HTML elements may be created from data"
    );
  }
}
~~~

**Note:** this test code does not require running payloads on pages with real data. It directly inspects DOM structure, which is more important than checking whether an `onerror` snippet happened to be executed by the browser in a test environment.

### Testing empty strings and consecutive assignments

~~~javascript
function testReplacesOldChildren() {
  const container = document.createElement("div");
  const oldButton = document.createElement("button");
  container.appendChild(oldButton);

  container.textContent = "<p>new</p>";

  assert(
    container.querySelector("button") === null,
    "Old child elements should be replaced"
  );
  assert(
    container.textContent === "<p>new</p>",
    "Text should be preserved"
  );
  assert(
    container.querySelector("p") === null,
    "Markup must not become elements"
  );

  container.textContent = "";
  assert(container.childNodes.length === 0, "Empty clears children");
}
~~~

A test asserting only `container.textContent === sample` is insufficient if the renderer can retain additional HTML nodes; check both **child node types** and descendants.

## 26. Integration testing: API → DOM → browser

In a real application, a field may pass through several steps:

~~~text
User saves comment
  -> backend validates + authorizes
  -> database stores raw string
  -> API returns JSON
  -> frontend calls renderComment()
  -> DOM text node
  -> another user opens the page
~~~

Unit tests of the render function above do not guarantee **every route** uses it. For instance, the "new comment" path uses `textContent`, while the "load history" path uses `innerHTML`. Thus end-to-end tests are needed along the save → reload → display path.

Example using **Playwright** for a hypothetical application with a message creation endpoint and a `data-message-id` area in the UI:

~~~javascript
import { test, expect } from "@playwright/test";

test("stored message renders as text after reload", async ({ page }) => {
  // Requires login fixture and test data in a real project.
  const payload =
    '<img src="missing.png" ' +
    'onerror="window.__domXssProbe = true">';

  const response = await page.request.post(
    "/api/conversations/test-room/messages",
    { data: { body: payload } }
  );
  expect(response.ok()).toBeTruthy();
  const saved = await response.json();

  await page.addInitScript(() => {
    window.__domXssProbe = false;
  });
  await page.goto("/conversations/test-room");

  // data-message-id determined by app/fixture; do not trust a raw ID.
  const message = page.locator(
    '[data-message-id="' + saved.id + '"]'
  );

  await expect(message).toHaveText(payload);
  await expect(message.locator("img")).toHaveCount(0);
  await expect(message.locator("[onerror]")).toHaveCount(0);
  await expect.poll(
    () => page.evaluate(() => window.__domXssProbe)
  ).toBe(false);
});
~~~

This is a **test template**, not runnable out-of-the-box on every project: it requires test account setup, database fixtures, response shapes, selectors, and cleanup policies. In production code, do not build CSS selectors by concatenating unvalidated raw IDs; use `CSS.escape` or controlled locator APIs when IDs come from untrusted sources. That is the **CSS selector parser boundary**, distinct from HTML XSS.

### Why asserting DOM matters more than asserting a callback didn't run?

A CSP can block inline `onerror` even if the code called `innerHTML` and created an `img` element. If a test only asserts `window.__domXssProbe === false`, you could falsely conclude the rendering path is safe.

With a **text-only contract**, stronger checks are:

1. `textContent` or rendered text matches the original string exactly.
2. No `img`, `script`, `svg`, or any user-data-created element exists inside the text area.
3. No event handler attributes are created from content.
4. No side effects occur when the page renders.
5. Rendering paths after reload, admin routes, and search results share the same invariant if using the same field.

### If rich text truly exists

When the contract permits sanitized HTML, you cannot assert "no descendant elements". Instead, assert only **permitted elements and attributes**, valid link schemes, no event handlers, no executable markup, and no dangerous DOM mutations after plugins run.

## 27. Source-and-sink testing matrix

| Case | Data or behavior | Invariant to confirm |
|---|---|---|
| Plain text | `"Hello"` | Displayed verbatim |
| Name with quote | `"O'Neil"` | Does not become HTML/JS syntax |
| HTML-looking tag as text | `"<b>hello</b>"` | Does not create `b` element |
| Image/event handler | `"<img ... onerror=...>"` | Does not create `img` node |
| Script-looking string | `"<script>...</script>"` | Remains text only |
| HTML entities | `"&lt;b&gt;"` | Not auto-decoded into markup |
| `&`, `<`, `>` characters | Valid string | Data preserved |
| Unicode/emoji | Accented names and emoji | No encoding corruption or lost characters |
| Newlines | Multiline content | Displayed properly via CSS/DOM text |
| Empty | `""` | Clears text container per contract |
| Wrong type | Object/array/null in string field | Schema rejects or handles transparently |
| Very long input | Exceeds UI/API threshold | Bounded, does not freeze UI |
| Consecutive writes | Updating status repeatedly | No leftover HTML nodes from old data |
| Write on widget parent | Container holding icons/buttons | Does not accidentally erase UI structure |
| `createTextNode` | String with HTML syntax | Node type is always `TEXT_NODE` |
| `append` string | String with markup | Does not auto-create elements |
| `append` Node object | Node built by external library | Accepts only nodes under proper policy |
| `insertAdjacentText` | String with HTML tags | Inserts text only, no parsing |
| `innerHTML` | String from user | Exposes sink needing fix or sanitization |
| `script.textContent` | Untrusted source string | Must not be used as executable script |
| `style.textContent` | CSS string from user | Must not determine CSS source freely |
| Input value | String with HTML | Displayed inside control, no `innerHTML` |
| Link label | `textContent = label` | Label safe as text |
| Link destination | Out-of-policy URL | Rejected by URL validation |
| Attribute name | Client sends `onclick` | Cannot choose event handler name |
| Raw HTML preview | Markdown/rich content | Correct sanitizer policy |
| Stored message | Data saved previously | Reading route still uses safe text sink |
| Search highlight | Keyword containing `<` | Only code-created `mark` element |
| Framework template | JSX/Vue interpolation | No raw HTML escape bypass |
| CSS selector from ID | ID containing quotes/`]` | Selector built properly/escaped per API |
| Cross-tenant | Content of unauthorized user | Backend does not return data |
| Admin dashboard | User content shown on admin screen | Same text-only contract |
| CSP blocks event | Payload does not run | Still assert DOM created no markup |

Tests should run on the browsers and framework versions supported by the product. A test in a simulated DOM may differ from real browsers in certain parsing behaviors; unit and browser integration tests complement each other.

## 28. Debugging: look at the real DOM, not just HTML strings

When suspecting DOM injection in a UI region, browser Developer Tools can help distinguish:

~~~javascript
const node = document.getElementById("preview");

console.log(node.textContent);
console.log(node.innerHTML);
console.log(node.childNodes);
console.log([...node.children].map((x) => x.tagName));
~~~

If `textContent` was assigned `"<b>hello</b>"`, then **reading `innerHTML`** may show encoded serialization like:

~~~text
&lt;b&gt;hello&lt;/b&gt;
~~~

This is normal: **reading `innerHTML`** serializes the current DOM into HTML; it does not prove the app ever called the `innerHTML` setter. Conversely, seeing a `b` element in `node.children` means a real HTML element exists, and its creation source must be traced (either fixed code or raw HTML).

### Investigation questions

1. Are child nodes `Text` or `Element`? Are there active attributes?
2. Was the value fetched from `fetch`, database, `location.hash`, `postMessage`, or a library?
3. Is there `innerHTML`, `outerHTML`, `insertAdjacentHTML`, `document.write`, `DOMParser`, or template raw HTML rendering?
4. Does the framework have an escape bypass or does a third-party widget use HTML strings?
5. Does code read back `node.textContent` and pass it into script, style, SQL, URL, or another parser?
6. Does a plugin perform DOM mutation **after** an initially safe renderer?
7. Does the data appear across multiple routes, portals, iframes, or shadow roots?

When debugging, avoid using dangerous payloads on live pages holding real accounts or sensitive data. Use fixtures and harmless test content in authorized environments.

## 29. Performance, accessibility, and user experience

`textContent` is usually a good choice for plain text, yet it still must be used with proper UI architecture.

### Performance

- **Do not concatenate `innerHTML +=` inside loops** to update lists, as each iteration may re-parse lots of markup.
- When creating many items, consider **`DocumentFragment` and `replaceChildren`** as in section 8.
- For very large lists, use pagination/virtualization to limit DOM node counts; `textContent` alone does not solve DOM size.
- `innerText` depends on rendered layout, so reading it can be more expensive than `textContent` in some scenarios.
- Do not repeatedly update `textContent` on a large root if it wipes descendants and forces rebuilding the entire UI.

### Accessibility

- Use semantic elements: `p`, `label`, `li`, `button`, `span`.
- For status announcements, consider `role="status"` or `aria-live` appropriately, avoiding overly noisy updates.
- Do not use raw HTML just to create line breaks; CSS `white-space: pre-wrap` preserves text content and reduces parser bugs.
- If setting text on a button, ensure icons/accessible names are not unintentionally wiped out.
- For links, set `textContent` for a meaningful label and `href` through a URL policy; do not use a safe label as proof of a safe destination.

### Data correctness

Do not manually HTML-escape before assigning text; if data comes from a legacy system that already encoded HTML entities, establish an explicit **migration/data contract**. Do not fix it by switching to `innerHTML`, as that turns a data problem into an injection problem.

## 30. Code review checklist: safe textContent

Use this checklist when reviewing a feature where data is displayed on the web.

1. **Data subject:** Is the displayed field plain text, rich HTML, URL, CSS, or JavaScript? Does the schema clearly distinguish them?
2. **Source:** Can it come from HTTP, query string, database, cache, logs, webhook, `localStorage`, `postMessage`, or AI-generated content?
3. **DOM sink:** Does plain-text content go into `textContent`, `createTextNode`, `insertAdjacentText`, or framework text interpolation?
4. **HTML sinks:** Are there `innerHTML`, `outerHTML`, `insertAdjacentHTML`, `document.write`, `DOMParser`, `Range.createContextualFragment`, or framework raw HTML APIs?
5. **Target element:** Is `textContent` written to `div`/`span`/`p`/`li` or accidentally written to `script`/`style` or another parser context?
6. **DOM structure:** Are tag names and attribute names decided by code rather than user-controlled?
7. **URLs:** Are `href`, `src`, `action`, `formaction` checked for scheme/destination per policy?
8. **Attributes:** Are there event handler attributes, `srcdoc`, or `style` taken from user input?
9. **HTML encoding:** Did anything pre-encode HTML entities before assigning `textContent`, causing corrupted display or later decoding?
10. **Strings with markup:** Do tests with `<b>`, `<img>`, `<script>` confirm no HTML nodes are created when the contract is text?
11. **Framework bypass:** Are there `dangerouslySetInnerHTML`, `v-html`, `{@html}`, `th:utext`, or equivalents?
12. **Rich text:** If HTML is needed, is there a dedicated sanitizer, tag/attribute/URL allowlist, and check for post-sanitization transforms?
13. **Stored data:** Is the same field rendered on admin, search, notification, email preview, or WebView differently?
14. **Data reuse:** Is a string already rendered as text later reused as HTML, SQL, shell, CSS selector, regex, or script source?
15. **Typing:** Do API and frontend validate string vs object/array/null, length, and enums per business rules?
16. **Authorization:** Does the backend check user, tenant, owner, and resource scope before returning data?
17. **DOM updates:** Does assigning `textContent` unexpectedly wipe children/state/handlers? Is there a dedicated child element for content?
18. **UI quality:** Are line breaks, overflow, accessibility, and overly long text handled via CSS/layout rather than raw HTML?
19. **Defense in depth:** Are CSP and Trusted Types properly configured, without being bypassed by permissive policies allowing raw HTML?
20. **End-to-end testing:** Are save/read/render paths, text node types, absence of active attributes, and real-browser behaviors asserted?

A good review must trace **which data flow goes through which sink**, rather than stopping at "used `textContent`, so the whole feature is safe".

## 31. Case study exercise: real-time comments and notifications system

A booking system has these features:

- Users post comments under each transaction.
- A dashboard displays new comments via WebSocket.
- A history page loads old comments from the database.
- An admin page searches within comments and highlights keywords.
- Users can add a support link with a custom label.
- An internal notes field explicitly supports rich text.

The API receives a comment:

~~~json
{
  "transactionId": "tx-2048",
  "authorName": "O'Neil <support>",
  "body": "<b>No HTML formatting</b>",
  "helpLink": "https://help.example.com/article"
}
~~~

### Constraints

1. `authorName` and `body` are **plain text**, may contain quotes and markup-like strings, and must appear verbatim.
2. `helpLink` is a URL. It must be validated against schemes/destinations permitted by the product; the link label is a text node.
3. `transactionId` must be backend-authorized by user/tenant/owner; do not use a syntactically valid ID as proof of permission.
4. New WebSocket messages and HTTP history must use the **same text-rendering component**.
5. The admin page highlights keywords by creating code-determined `mark` elements, not using `innerHTML` from string replacement.
6. Rich text notes have a separate schema and HTML sanitizer; do not turn plain-text comment fields into HTML just for a few tags.
7. Do not allow user data to determine tag names, attribute names, or JavaScript/CSS source.
8. Every page rendering the field must be tested with at least one HTML-element-like string and one string containing quotes.

### Practice steps

**Step 1 — Write a single renderer:**

~~~javascript
function makeCommentCard(comment, rawHelpUrl) {
  if (
    !comment ||
    typeof comment.authorName !== "string" ||
    typeof comment.body !== "string"
  ) {
    throw new TypeError("Invalid comment");
  }

  const card = document.createElement("article");
  card.className = "comment-card";

  const heading = document.createElement("h3");
  heading.textContent = comment.authorName;

  const body = document.createElement("p");
  body.className = "comment-body";
  body.textContent = comment.body;

  const help = document.createElement("a");
  help.textContent = "View guide";
  help.href = normalizeApprovedUrl(rawHelpUrl);

  card.append(heading, body, help);
  return card;
}
~~~

`normalizeApprovedUrl` in section 13 illustrates a URL policy. In a real product, replace the host list and validation logic per contract.

**Step 2 — Test:** use `"O'Neil <support>"`, `"<img src=x onerror=...>"`, and `"I just want to search <b>bold</b>"`. Assert:

- `heading.textContent` and `body.textContent` match the original strings.
- `heading.querySelector("*")` and `body.querySelector("*")` are both `null`.
- `help.href` belongs to allowed schemes/destinations.
- A request with a cross-tenant `transactionId` is rejected before emitting the comment.

**Step 3 — Integration:** create a comment in a test environment, read it back via the history page and real-time panel. Verify neither path produces HTML elements from content.

**Step 4 — Extension:** add search highlighting and rich notes. Document clearly the difference between **DOM elements explicitly created by the app**, **sanitized HTML fragments**, and **user-supplied raw HTML**.

### Extension question

A developer claims using `textContent` anywhere is safe, and proposes:

~~~javascript
const script = document.createElement("script");
script.textContent = ruleFromDatabase;
document.head.append(script);
~~~

Critique this. In this design, `ruleFromDatabase` is **JavaScript source evaluated by the script element**, regardless of whether it was stored in the database. The fix is not HTML-escaping `ruleFromDatabase`; you must **not use data as code**, or replace it with a constrained API/DSL and appropriate execution policy if the application truly needs a rule engine.

## 32. Self-check questions

1. What does `Node.textContent` do when assigned a string on an ordinary `div`?
2. Why does `"<img ...>"` passing through `textContent` not create an `img` element?
3. Does reading `element.innerHTML` mean the application ever assigned `innerHTML`?
4. In what ways does `textContent` differ from `innerText` regarding DOM and layout?
5. Do you need to HTML-encode `<` before assigning to `textContent`? Why?
6. How do `createTextNode`, `insertAdjacentText`, and `append` when receiving strings resemble `textContent`?
7. Why does `append` with a Node object created by an external library require checking its source?
8. Why does `innerHTML +=` introduce both injection risk and DOM update bugs?
9. Is `textContent` on a newly document-inserted `script` safe for raw user code?
10. What kinds of risk can `style.textContent` lead to?
11. Why is `textarea.value` better suited than assigning `textarea.textContent` for content the user is editing?
12. If a link label is set using `textContent`, does `href` still need control?
13. Can assigning `setAttribute(rawName, rawValue)` with client-supplied `rawName` be considered safe?
14. When wanting to highlight keywords, how can `mark.textContent` and text nodes be used?
15. Does an API returning JSON automatically prevent DOM XSS? Which sink decides?
16. Why can data in the database still cause Stored XSS on an admin page?
17. In React/Vue, how does a raw HTML escape bypass differ from text interpolation?
18. When only line breaks are needed, how can `white-space: pre-wrap` be used instead of `innerHTML`?
19. For rich HTML, why is a dedicated sanitizer needed instead of removing a few tags with regex?
20. Why does CSP blocking an event handler not prove the rendering path is safe?
21. What problem do Trusted Types solve, and do they need to be used for `textContent` assignments?
22. Which unit test proves no elements are created from HTML-like strings?
23. Why should integration tests trace from saving data through reloading the page or receiving WebSocket messages?
24. Can an application calling `textContent` safely on one page still have a vulnerability on another page?
25. After a string is displayed via `textContent`, what must be done if it is later passed into a CSS selector, SQL, or shell?

## Conclusion

**`textContent` is one of the most important DOM APIs for displaying untrusted data as plain text.** When assigning a string to `textContent` of an ordinary text-displaying element, the browser creates text content rather than parsing the string as HTML; quotes, `<`, `>`, and tag-like strings remain data. Combine `createElement`, `createTextNode`, `append`, or `replaceChildren` to build structured UIs without concatenating HTML strings. However, `textContent` is **not a universal sanitizer**: writing into `script`/`style`, using values in URLs/other attributes, or passing data to an HTML parser/SQL/shell later all require dedicated protection. For rich HTML, use a sanitizer with an approved policy; for plain text, **no raw HTML is needed**. Verify with tests asserting DOM structure, save–read–render paths, backend authorization, and all consumers of the same data. Keeping data in its proper role at each sink is the sustainable way to prevent DOM/XSS injection.
