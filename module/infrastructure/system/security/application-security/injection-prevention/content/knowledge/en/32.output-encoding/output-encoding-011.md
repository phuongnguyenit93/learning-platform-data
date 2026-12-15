# Reviewing Encoding Sinks: Auditing Output Points for Context-Aware Injection Prevention

## 1. What Is Reviewing Encoding Sinks?

**Reviewing encoding sinks** is the practice of tracing data from where it is received, stored, or transformed all the way to **the final point where an interpreter processes that data**, and verifying whether the application used a **safe API, encoding, validation, or sanitization matching the actual context**. In web application security, common sinks include HTML text nodes, HTML attributes, URL attributes, JavaScript code/strings, CSS values, DOM insertion APIs, rich-text renderers, and template engines.

Benign-looking data can still cause injection if placed into a **syntactic slot** that a browser or interpreter evaluates as code. For example, a display name containing `<` is harmless when rendered as text, yet can generate unintended markup if concatenated into `innerHTML`.

This lesson belongs to the **Output encoding** chapter of the **SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION** module. The module examines injection when untrusted data is interpreted as commands, queries, or executable syntax: SQL/NoSQL, OS command, LDAP, XPath, template, XSS, and prompt injection, alongside parameterization, output encoding, testing, and context-aware defense.

**Core message:** Never ask merely "was input escaped?" Instead ask: **"What is the actual sink; which parser receives it; does the escape/safe API match that exact syntactic slot; and does the data cross a second interpreter afterward?"**

### 1.1. Learning Objectives

After this lesson, you can:

1. Trace **source → transforms → sink → interpreter** across frontends, backends, templates, and APIs.
2. Distinguish **output encoding, input validation, HTML sanitization, parameterization, and authorization**.
3. Recognize **HTML text, HTML attribute, JavaScript string, URL, CSS, and JSON-in-HTML** contexts and their differences.
4. Separate safer DOM sinks like `textContent` from sinks needing special caution like `innerHTML`, `outerHTML`, and `insertAdjacentHTML`.
5. Properly review auto-escaping in React, Vue, Angular, Jinja2, and other template engines.
6. Audit URL schemes, attribute names, rich HTML, CSP, and Trusted Types as **distinct defense layers**.
7. Spot double encoding, wrong decoding order, template trust boundaries, and stored/second-order XSS.
8. Design a test matrix, code review checklist, and acceptance criteria for a sink.

## 2. Source → Transform → Sink Model

~~~mermaid
flowchart LR
    A["Untrusted source: request, DB, partner, URL, postMessage"] --> B["Transforms: parse, join, format, decode, template"]
    B --> C{"Sink receiving data"}
    C --> D["Text node: textContent / template escaped"]
    C --> E["HTML parser: innerHTML / raw template"]
    C --> F["URL parser + navigation/fetch"]
    C --> G["JS parser: inline script / event handler"]
    C --> H["CSS parser: style / stylesheet"]
    D --> I["Data treated as text"]
    E --> J["Needs sanitizer or eliminate HTML parsing"]
    F --> K["Needs scheme/origin/path policy"]
    G --> L["Avoid code context; separate data from source"]
    H --> M["Property/value allowlist and CSSOM"]
~~~

### 2.1. A Source Is Any Data Whose Meaning Is Unverified

Not just forms or query parameters:

- User data stored in the database (**stored XSS**).
- Product names, reviews, comments, or profiles submitted by partners.
- API responses from lower-privilege services.
- URL data from `location.search`, `location.hash`, or `document.referrer`.
- `postMessage` payloads from unverified origins.
- Errors and log lines displayed on admin dashboards.
- Template sources or HTML fragments pulled from CMSs, plugins, or AI models.

**Data already residing in the database does not automatically become trusted HTML.** Original provenance and edit privileges govern trust.

### 2.2. Transforms Do Not Automatically Make Data Safe

A field may go through `JSON.parse`, `trim`, Unicode normalization, URL decoding, or string concatenation. These operations **do not turn text into HTML-safe, URL-safe, or JavaScript-safe data**. If an earlier step encoded data and a later step decoded it, syntactically active characters can reappear.

### 2.3. The Sink Determines Required Handling

Same `displayName` value:

~~~javascript
const displayName = profile.displayName;

// Text sink: never parsed as HTML.
document.querySelector("#name").textContent = displayName;

// HTML sink: input can be interpreted as markup.
document.querySelector("#name").innerHTML = displayName;
~~~

The critical difference lies not in the data's origin, but in the **final receiving API**.

### 2.4. Taint-Flow Sketch During Review

~~~text
HTTP body.name
    -> length validation
    -> database users.display_name
    -> GET /profile JSON
    -> frontend state.profile.displayName
    -> template interpolation / DOM API
    -> browser HTML/JS/URL/CSS parser
~~~

During review, write a **one-sentence sink description**: "The value `displayName` ultimately goes into `textContent` of a `span` element," or "The value is interpolated into an anchor's `href` via string template." Those two descriptions lead to different defenses.

## 3. Encoding, Validation, Sanitization, Parameterization Are Not Synonyms

| Measure | Primary Effect | Does Not Guarantee |
| --- | --- | --- |
| **Output encoding** | Represents data characters so they do not break syntax in one output context. | Does not grant authorization or validate URL schemes. |
| **Safe DOM sink** | Inserts data as text/value instead of HTML/JS source. | Does not verify URL targets or business permissions. |
| **Input validation** | Rejects types/lengths/values outside the data contract. | Does not replace output encoding at a markup sink. |
| **HTML sanitization** | Reduces untrusted HTML to a policy-permitted markup subset. | Cannot serve as escaping for SQL/JS/URLs. |
| **SQL parameterization** | Separates SQL values from SQL source. | Does not produce HTML-safe text for page rendering. |
| **URL policy** | Restricts allowed schemes/origins/paths/resources. | Does not replace attribute encoding when building HTML source strings. |
| **CSP / Trusted Types** | Adds a layer restricting script execution or dangerous sink inputs. | Does not replace fixing data flows or authorization. |
| **Authorization** | Decides whether an actor can access/act on a resource. | Does not make valid data safe at an HTML sink. |

### 3.1. "Escape Input Once" Is a Broken Design

A value saved in the database may render in **HTML text**, an **HTML attribute**, a **JSON response**, and a **CSV export**. HTML-encoding **when writing to the DB** corrupts JSON or search outputs; adding another escaping layer later causes double encoding.

**Prefer storing canonical semantic data**, validating against domain rules, and **encoding once the final target is known**. Exceptions like storing sanitized HTML require an explicit contract, versioned sanitizer policy, and never passing that HTML indiscriminately into other sinks.

### 3.2. One Encoding Applies to Only One Grammar

The HTML entity `&lt;` renders a less-than sign in HTML text, yet offers zero protection before a SQL parser; URL percent-encoding is not JavaScript string escaping. Never slap a generic `isSanitized` label on a string and reuse it everywhere.

## 4. Encoding Sink Classification Table

| Final Position | Example | Preferred Option | Warning |
| --- | --- | --- | --- |
| HTML text | `<p>TEXT</p>` | Framework auto-escape or `textContent`. | Never concatenate into `innerHTML`. |
| Quoted HTML attribute | `title="VALUE"` | Template attribute encoding or DOM property/attribute API for fixed attr names. | Never take attribute names from input; avoid event attrs. |
| URL-bearing attribute | `href="URL"` | Parse URL + scheme/origin allowlist, then assign DOM property. | HTML encoding **does not** block `javascript:`. |
| JavaScript string/source | `<script>...VALUE...</script>` | Avoid embedding in source; pass data via JSON/text-safe channels. | JS string escaping alone does not handle HTML `</script>`. |
| Event-handler attribute | `onclick="CODE"` | `addEventListener` with fixed handler. | Never insert data into handler code. |
| CSS value | `style="color:VALUE"` | Property allowlist + typed CSSOM/style property. | CSS values can hold URLs or other syntax. |
| Raw HTML fragment | `innerHTML = VALUE` | Avoid if only text is needed; dedicated sanitizer if rich HTML is needed. | Never trust homegrown `replace("<", ...)`. |
| JSON API response | `application/json` | Standard JSON serializer, accurate Content-Type. | Never drop JSON straight into HTML/JS source. |
| SQL query | `WHERE id = VALUE` | Bind parameter. | HTML escaping does not prevent SQL injection. |
| Log/CSV/header | Other formats | Format-specific encoding/validation. | HTML escaping does not block CRLF or CSV formulas. |

**Note:** Using DOM APIs often eliminates manual **HTML syntax** escaping, yet **does not guarantee value semantics are safe**. `anchor.href = userInput` still requires URL protocol/origin checks; `setAttribute("onclick", userInput)` still injects event-handler code in supporting environments.

## 5. HTML Text Context: Text Nodes Are the Easiest to Protect

The goal in an HTML text node is **displaying characters literally**, keeping client-submitted characters from becoming unintended tags or entity syntax.

### 5.1. Safe Server-Side Template Example

~~~html
<p>Xin chào, {{ displayName }}</p>
~~~

In a template engine with **HTML auto-escaping enabled** where `{{ displayName }}` interpolates into HTML text, values containing `<` or `&` render safely as text. **Never assume every template engine or file extension enables autoescaping automatically.**

### 5.2. DOM `textContent`

~~~javascript
const label = document.querySelector("#welcome-name");
label.textContent = response.displayName;
~~~

`textContent` assigns text to the node rather than asking the HTML parser to evaluate source. When input needs to display as text, this is usually the **single best API**.

### 5.3. Anti-Pattern with `innerHTML`

~~~javascript
const label = document.querySelector("#welcome-name");

// AVOID: untrusted data becomes HTML source.
label.innerHTML = response.displayName;
~~~

With `innerHTML`, the browser parses an HTML fragment. Depending on content, browser, tags/attributes, and policy, it can create unintended DOM nodes, load resources, or lead to XSS. Never cite "scripts inserted via `innerHTML` usually don't run" as proof a sink is safe: many other execution vectors exist.

### 5.4. HTML Text Escaping Does Not Replace URL Policy

If a string containing `javascript:...` is rendered inside `<p>`, it is plain text. If that same string enters `href`, it becomes a URL needing validation. **Behavior depends on the sink, not whether the string looks like a payload.**

## 6. HTML Attribute Context: Quoting and Fixed Attribute Names

Attribute values in HTML source have a different grammar from HTML text: quotes, whitespace, equals signs, and how the parser terminates attributes depend on **quoted vs. unquoted contexts**.

### 6.1. Prefer Quoted Attributes and Template Autoescape

~~~html
<img alt="{{ productName }}" src="/assets/default.png">
~~~

With quoted attribute values and a template engine performing **attribute-safe HTML escaping**, `productName` cannot break out to add a new attribute. Never omit quotes around user-controlled interpolations.

### 6.2. Never Put Untrusted Values in Unquoted Attributes

~~~html
<!-- AVOID -->
<div data-note={{ userNote }}></div>
~~~

Whitespace, `=`, backticks, quotes, and special characters can alter syntax when unquoted. Use `data-note="{{ userNote }}"` with autoescape, or create a DOM element and assign `dataset.note`.

### 6.3. Attribute Names Are Structure, Not Data Values

~~~javascript
// AVOID if attrName is client-chosen.
element.setAttribute(attrName, attrValue);
~~~

Names like `onclick`/`onerror` belong to event handlers capable of executing values as code; others like `href` or `srcdoc` invoke distinct parsers/capabilities. Use a **server/developer-defined allowlist of attribute names**.

### 6.4. DOM APIs Eliminate HTML Quote Syntax, Not Semantic Risks

~~~javascript
element.setAttribute("title", userNote);
element.dataset.note = userNote;
~~~

With fixed, non-executable attribute names, DOM APIs assign the value as data so you do not manually escape quotes as HTML entities. However:

~~~javascript
// AVOID: value can be evaluated as handler code.
element.setAttribute("onclick", userNote);
~~~

That is an **event-handler sink**, not an ordinary text attribute.

### 6.5. Ordinary Attributes vs. URL Attributes

`title` and `alt` are normally text. `href`, `src`, `action`, `formaction`, `poster`, and certain SVG attributes drive **navigation or resource loading**. Even though `setAttribute` prevents breaking HTML source, **scheme, origin, asset ownership, and URL policies** still apply.

## 7. URL Attributes: Encoding Must Pair with URL Validation

Using a user-chosen URL as `href` or `src` can cause phishing, open redirects, backend SSRF, or code execution depending on scheme and context. **URL encoding and HTML attribute encoding do not automatically forbid dangerous schemes.**

### 7.1. Anti-Pattern

~~~javascript
const a = document.createElement("a");
a.href = profile.link; // Avoid if link has not passed scheme/policy checks.
a.textContent = "Xem hồ sơ";
~~~

Assigning `href` is not raw HTML injection, yet `profile.link` can hold an unauthorized scheme. What happens when a user clicks the link depends on protocol, browser, and policy.

### 7.2. Example URL Policy for External Profile Links

~~~javascript
function safeExternalProfileUrl(value) {
  if (typeof value !== "string" || value.length > 2048) {
    throw new TypeError("Invalid URL");
  }

  let url;
  try {
    url = new URL(value);
  } catch {
    throw new TypeError("Malformed URL");
  }

  if (url.protocol !== "https:") {
    throw new TypeError("Unsupported scheme");
  }

  const allowedHosts = new Set([
    "profiles.example.test",
    "community.example.test"
  ]);

  if (!allowedHosts.has(url.hostname)) {
    throw new TypeError("Unapproved host");
  }

  if (url.username || url.password) {
    throw new TypeError("Credentials in URL are not allowed");
  }

  return url.href;
}

function renderProfileLink(anchor, userValue) {
  anchor.href = safeExternalProfileUrl(userValue);
  anchor.textContent = "Mở hồ sơ";
  anchor.rel = "noopener noreferrer";
}
~~~

**Example limits:** The host list is illustrative. If the URL is **server-fetched**, add DNS/IP-range/redirect/network controls and an SSRF threat model; a browser-link allowlist **cannot be reused as-is for SSRF defense**. For outbound links, design UX, referrer policies, targets, and phishing mitigations per product.

### 7.3. Relative URLs and Origins

If an endpoint expects an internal path only, you can use `new URL(value, trustedBase)` while **verifying the resolved result remains within the permitted origin and path prefix**. Never assume "starts with `/`" suffices: `//` is a network-path reference in URL parsing, and percent-encoding/normalization can alter paths.

### 7.4. Never Use Percent-Encoding as a Generic Sanitizer

`encodeURIComponent` helps insert a **data component** into a code-constructed query string:

~~~javascript
const searchUrl =
  "/search?q=" + encodeURIComponent(searchTerm);
~~~

This differs completely from taking a **full URL** from a user and percent-encoding it for `href`. Never encode an entire URL as a query component when the contract expects a URL; parse and validate the URL first.

### 7.5. Data URLs, Blob URLs, and SVG

Schemes like `data:` and `blob:` have legitimate uses yet should not be permitted by default at every URL-bearing sink. If uploads allow SVG/HTML, file contents can act as an **active document** depending on serving and rendering; enforce media-type handling, `Content-Disposition`, sandboxing, and sanitization per threat model. A simple `https:` allowlist only fits features specifically designed for it.

## 8. JavaScript Source Context: Avoid Embedding Data as Code

An HTML template might contain:

~~~html
<script>
  const welcomeMessage = "UNTRUSTED_VALUE";
</script>
~~~

This involves **two nested interpreters**: the HTML parser first, then the JavaScript parser. A value escaped for HTML text is not necessarily safe as a **JavaScript string literal**, and a valid JSON string is not automatically safe when placed directly between `<script>...</script>`.

### 8.1. Do Not Concatenate Input into JavaScript Source

~~~javascript
// AVOID: data becomes JavaScript code.
const code = 'showMessage("' + userInput + '")';
eval(code);
~~~

Even without `eval`, building inline handlers or `new Function` from input grants code syntax power to data. Use a **fixed function and pass data as an argument**:

~~~javascript
function showMessage(value) {
  document.querySelector("#status").textContent = value;
}

showMessage(userInput);
~~~

### 8.2. Inline Event Handlers Are JavaScript Sinks

~~~html
<!-- AVOID when userValue is concatenated into handler source. -->
<button onclick="showMessage('USER_VALUE')">Xem</button>
~~~

Prefer:

~~~javascript
const button = document.querySelector("#show-message");
button.addEventListener("click", () => {
  showMessage(userValue);
});
~~~

### 8.3. If Server State Must Be Embedded, Separate It from Code

The preferred architecture is an **external JS file + JSON API**, or passing data via **element text/`data-*` attributes** encoded for that context. When embedding JSON directly into HTML, guard against **HTML script termination** before browser parsing; see the next section.

### 8.4. JavaScript Escaping Does Not Handle All HTML Contexts

Escaping literal `"`/`'` for a JS string does not prevent `</script>` from closing the script tag at the **HTML parser stage**. Never write a custom "escape quotes" regex and assume script embedding is safe. Reduce parser layers and use a serializer/encoding built for the **JSON-in-HTML context**.

## 9. JSON Embedded in HTML: The Script-Closing Trap

A server might render bootstrap state into a tag:

~~~html
<script type="application/json" id="boot-data">JSON_DATA</script>
~~~

`type="application/json"` prevents normal JavaScript execution of the script data, **yet the HTML parser still matches `</script>` as closing the element**. Never insert raw JSON containing unchecked text without handling HTML-sensitive characters.

### 9.1. Serialization Example for Script Data Slots

~~~javascript
function jsonForScriptData(data) {
  // JSON.stringify turns object data into JSON source.
  // Escape < as a JSON escape so the string never holds
  // literal "</script" at the HTML parser layer.
  return JSON.stringify(data).replace(/</g, "\\u003c");
}
~~~

Server template using **exact raw output from the dedicated script-data serializer**:

~~~text
HTML source:
<script type="application/json" id="boot-data">SAFE_JSON_TEXT</script>

Browser JS:
const raw = document.getElementById("boot-data").textContent;
const bootstrap = JSON.parse(raw);
~~~

**Important:** `SAFE_JSON_TEXT` is output from the proper JSON-in-HTML serializer, **not raw user JSON**. If the template engine HTML-escapes the entire JSON string, it can yield **unparseable data**; use a dedicated, verified renderer and test this embedding slot. Never enable raw interpolation broadly elsewhere.

### 9.2. When Should Other Characters Be Escaped?

Some implementations also escape `>`, `&`, U+2028/U+2029, or other special characters for compatibility. What is mandatory is identifying **the HTML parser context + serializer + target browser/runtime**, never copying a generic escape helper expecting it to handle every template/JS/CSS context.

### 9.3. Passing Data via `fetch` Is Easier to Review

When no performance constraint demands inline bootstrap state, use:

~~~javascript
const response = await fetch("/api/bootstrap", {
  credentials: "same-origin"
});
const bootstrap = await response.json();
renderDashboard(bootstrap);
~~~

The API channel still needs **authorization, response type checks, and validation**, yet keeps JSON source out of the HTML/JS parser boundary.

### 9.4. `Content-Type: application/json` Does Not Solve HTML Embedding

A standalone JSON response with `Content-Type: application/json` differs from **JSON text inside HTML source**. Copying an API payload into `<script>` or `innerHTML` changes the context and requires reviewing the sink again.

## 10. CSS Context: Properties and Values Have Their Own Semantics

CSS is a language with its own grammar and capabilities such as loading resources via `url(...)`. Never let users dictate arbitrary stylesheet text or property names simply because data cannot inject `<script>` directly.

### 10.1. Anti-Pattern: Building Style Text from Input

~~~javascript
// AVOID: userChoice becomes unconstrained CSS source.
node.setAttribute("style", "background: " + userChoice);
~~~

Here you face not just HTML attribute context, but also the **CSS parser**. Depending on position and API, a value can inject tokens, URLs, or multiple declarations.

### 10.2. Prefer Enums and CSSOM Property Assignment

~~~javascript
const COLORS = {
  ocean: "#135a8c",
  forest: "#216e39",
  sunset: "#a74c12"
};

function setBadgeColor(node, choice) {
  if (!Object.prototype.hasOwnProperty.call(COLORS, choice)) {
    throw new TypeError("Unsupported color");
  }
  node.style.backgroundColor = COLORS[choice];
}
~~~

Never let clients submit arbitrary CSS declarations or URLs; **enum → fixed value mapping** keeps reviews simple.

### 10.3. CSS Custom Properties Also Need Validation

~~~javascript
// A CSS variable is not an automatic sanitizer.
node.style.setProperty("--user-theme", untrustedValue);
~~~

If a custom property is interpolated into `background-image: url(...)` or another stylesheet grammar, it can alter behavior. Review **where the variable is consumed**, not just where it is assigned.

### 10.4. Framework Style Bindings

UI frameworks often assign style properties via DOM/CSSOM rather than concatenating HTML source. This avoids HTML injection, yet **property values like URLs, fonts, and resources** still require their own policies; never treat framework auto-escaping as a reason to accept arbitrary user CSS.

## 11. DOM Sink Map: Safe APIs vs. Raw HTML Parsing

Frontend reviews should audit both **DOM sinks** and custom application wrappers around them.

| API or Pattern | Primary Parser/Sink | Review Guidance |
| --- | --- | --- |
| `node.textContent = value` | Text node | Preferred for displaying untrusted text. |
| `document.createTextNode(value)` | Text node | Suitable for text content. |
| `input.value = value` | Input control value | Does not parse HTML; verify data contract and downstream use. |
| `node.dataset.note = value` | `data-*` attribute | Does not become HTML source itself; review dataset consumers later. |
| `node.setAttribute("title", value)` | Fixed text attribute | No manual HTML quote escaping needed via DOM API; keep attr name fixed. |
| `node.href = value` | URL parser/navigation | Check scheme, origin, path, and policy. |
| `node.setAttribute("onclick", value)` | Event-handler code | Never pass untrusted input. |
| `node.innerHTML = value` | HTML fragment parser | Avoid when text suffices; sanitizer/trusted policy for rich HTML. |
| `node.outerHTML = value` | HTML parser + DOM replacement | Same risks as raw HTML insertion. |
| `node.insertAdjacentHTML(..., value)` | HTML fragment parser | Requires matching HTML policy. |
| `new DOMParser().parseFromString(value,"text/html")` | HTML parser | Handle parsed result safely; never auto-trust untrusted markup. |
| `document.write(value)` | HTML document parser | Avoid untrusted input. |
| `iframe.srcdoc = value` | Embedded HTML document | Strict document/sandbox policy; never direct user text. |
| `eval(value)` / `new Function(value)` | JavaScript parser/runtime | Never execute untrusted data. |
| `setTimeout(value, ms)` with string | JS execution in supporting environments | Pass a fixed callback function instead of source string. |
| `node.style.cssText = value` | CSS parser | Reject arbitrary stylesheets/declarations. |
| `node.style.color = approvedValue` | CSS property setter | Allow validated values only; smaller surface than `cssText`. |

### 11.1. Safe-Looking Wrappers Can Hide Unsafe Sinks

~~~javascript
function showStatus(value) {
  document.getElementById("status").innerHTML = value;
}

// Call site looks harmless:
showStatus(apiResponse.message);
~~~

If a reviewer only searches controllers for `innerHTML`, the bug hides inside `showStatus`. Perform **interprocedural data-flow tracing**, including helpers like `renderMessage`, `renderMarkdown`, or `setTooltip`.

### 11.2. A Safe First Sink Can Be Undone Downstream

~~~javascript
const el = document.createElement("div");
el.textContent = userText; // Safe at this step.

const serialized = el.innerHTML;
anotherElement.innerHTML = serialized;
~~~

Here `serialized` is the HTML-escaped text emitted by the browser from the element, yet **this double parse/serialize design is unnecessary and fragile during future edits**. Never use this pattern as an **HTML sanitizer**. Trace the full lifecycle rather than stamping a variable "escaped."

### 11.3. Other HTML-Parsing APIs to Audit

Do not overlook HTML parsing in **template compilation**, server-side hydration, markdown-to-HTML, dynamic component/render functions, tooltip/popper libraries, WYSIWYG editors, or third-party widgets. Even without literal `innerHTML`, wrappers often invoke parsers beneath library layers.

## 12. React: JSX Text Interpolation and `dangerouslySetInnerHTML`

React normally keeps data inside **text/attribute values** when JSX interpolation is used properly, yet not all props or escape hatches are safe in every context.

### 12.1. Text Display Example

~~~jsx
function ProfileName({ profile }) {
  return <strong>{profile.displayName}</strong>;
}
~~~

With a string value, React creates text rather than treating it as HTML source. This is usually the right way to render API data.

### 12.2. Escape Hatches Requiring Review

~~~jsx
function Comment({ comment }) {
  // AVOID when comment.html comes from unsanitized user data.
  return (
    <div dangerouslySetInnerHTML={{ __html: comment.html }} />
  );
}
~~~

The name `dangerouslySetInnerHTML` signals an **HTML insertion sink**. If the product truly needs rich text, apply an approved allowlist sanitizer with a clear policy; never assume `comment.html` is HTML-safe simply because it arrived via a JSON API.

### 12.3. URL Props Still Require Policy

~~~jsx
function ProfileLink({ profile }) {
  const href = safeExternalProfileUrl(profile.url);
  return <a href={href}>Mở hồ sơ</a>;
}
~~~

The framework handles DOM property/attribute syntax, yet **URL scheme/origin** remains application policy. Never assign `href` from arbitrary input without verifying permission.

### 12.4. JSX Is Not a SQL Query Builder

React escaping applies only to DOM/HTML rendering in context. If input data is sent to the backend and concatenated into SQL, **React cannot prevent server SQL injection**. Review each interpreter boundary independently.

### 12.5. Spread Props on Privileged Elements

~~~jsx
// Needs review if props come from untrusted client/config:
<button {...untrustedProps}>Xác nhận</button>
~~~

Even with modern React's constraints on event handlers and encoding, never let untrusted data choose **property names, navigation targets, component behavior, or privileged callbacks**. Pass permitted props explicitly:

~~~jsx
<button title={validatedTitle} disabled={isDisabledByServerPolicy}>
  Xác nhận
</button>
~~~

## 13. Vue, Angular, and Template Bindings

### 13.1. Vue: Interpolation Is Normally Safer Than `v-html`

~~~html
<!-- Vue template: interpolation uses text escaping -->
<p>{{ profile.displayName }}</p>

<!-- AVOID with untrusted HTML -->
<div v-html="comment.content"></div>
~~~

`v-html` passes the value into HTML rendering; arriving from an API or database does not prove it was sanitized. If HTML is needed, run a policy-backed sanitizer before this sink.

### 13.2. Vue URL/Style Bindings Need Semantic Review

~~~html
<a :href="approvedProfileUrl">Xem hồ sơ</a>
<div :style="{ color: approvedColor }">Nội dung</div>
~~~

Bindings avoid manual HTML string concatenation, yet `approvedProfileUrl` must pass URL policy and `approvedColor` must pass an allowlist/validator. Never let clients pass arbitrary style objects with unchecked keys and values.

### 13.3. Angular: Interpolation and Bypass APIs

~~~html
<!-- Angular text interpolation -->
<p>{{ profile.displayName }}</p>

<!-- [innerHTML] enters HTML insertion context. -->
<div [innerHTML]="trustedRichHtml"></div>
~~~

Angular applies sanitization across defined **security contexts**. Still, reviewers must verify **the binding's actual context, data source, framework version, and any bypass APIs**. Methods like `bypassSecurityTrustHtml`/`bypassSecurityTrustUrl` **grant trust** to a value and must never be called on unchecked input just to suppress warnings.

### 13.4. Template Compilation and Dynamic Expressions

If an app lets users edit **template source** and compiles it into a live Vue/Angular template, this is no longer ordinary escaped text interpolation. It is a **template/code compilation trust boundary**; separate template authoring privileges from data entry and avoid runtime compilation from low-trust sources.

### 13.5. Do Not Infer Safety from Framework Names

Using React, Vue, or Angular does not make every sink safe; **raw HTML, dynamic URLs, SVG, styles, iframes, script embedding, and third-party widgets** still need review. Verify actual runtimes and versions rather than trusting technology names.

## 14. Server-Side Template Engines: Autoescape and Raw Blocks

Server-rendered HTML may use Jinja2, Django Templates, Handlebars, EJS, Twig, or other engines. They differ in syntax, default escaping, helper behavior, and raw HTML opt-ins.

### 14.1. Jinja2: Autoescape for HTML Templates

~~~python
from jinja2 import Environment, select_autoescape

env = Environment(
    autoescape=select_autoescape(["html", "htm", "xml"])
)
template = env.from_string("<p>{{ display_name }}</p>")
html = template.render(display_name=user_supplied_name)
~~~

This illustrates **HTML text interpolation** with autoescaping configured. If the app uses filters or markers like `safe` to bypass escaping, review **who decides content is "safe" and which sanitizer policy verified it**.

### 14.2. Jinja2 Does Not Replace a Rich HTML Sanitizer

~~~html
<!-- Needs review if rich_html is not genuinely trusted. -->
<div>{{ rich_html | safe }}</div>
~~~

`safe` does not inspect HTML to strip event handlers or unsafe URLs; it **marks** a value as allowed into HTML source unescaped. Never use it merely to preserve user formatting.

### 14.3. Handlebars: Triple Braces

~~~handlebars
<p>{{displayName}}</p>

{{!-- Audit source/sanitizer when rendering raw HTML --}}
<div>{{{commentHtml}}}</div>
~~~

In Handlebars, triple-stash syntax is the raw HTML escape hatch. Custom helpers or `SafeString` can also alter escaping behavior; audit all helpers.

### 14.4. EJS and Escape Options

~~~ejs
<p><%= displayName %></p>

<!-- Raw output: never use with untrusted HTML -->
<div><%- commentHtml %></div>
~~~

In EJS, output tags have distinct escaped vs. unescaped semantics. Check the engine/app's **escape function configuration** and template context; never copy syntax across engines assuming equivalence.

### 14.5. Template Autoescape Does Not Cover Every Context

A template engine with strong HTML escaping at **text nodes** may not know an interpolation sits inside **JavaScript string source**, **CSS source**, or **URL navigation**. If interpolating there is unavoidable, use the proper context encoder/API; even safer, **avoid nested languages**.

## 15. Rich HTML: Intentional Sanitization, Not Homegrown Regex

Some use cases genuinely need to preserve a **subset of user-authored markup**: comments with links, article descriptions, WYSIWYG content. Turning everything into plain text breaks product needs. Use a dedicated **HTML sanitizer**.

### 15.1. Difference Between Encoding and Sanitization

Suppose input contains:

~~~html
<b>Xin chào</b>
~~~

- With **output encoding**, the browser renders the literal text `<b>Xin chào</b>`, **not bold text**.
- With **HTML sanitization** under a policy allowing `b`, the browser renders bold text.
- Passing raw HTML straight to the parser with no policy lets arbitrary structures, attributes, or URLs enter.

### 15.2. Example Restricted Policy

For a commenting feature:

~~~text
Allowed tags: p, br, strong, em, ul, ol, li, a
Allowed attributes: href on a; no onclick, style, srcdoc
URL schemes: https:, mailto: only if genuinely needed
Allowed link targets: per product; rel protects external links
No script, iframe, form, svg, math, custom elements
No untrusted styles or CSS resources
Max input length and sanitizer output length
~~~

This is an **example policy**, not suitable for every application. If images, videos, embeds, or tables are needed, expand carefully per feature and threat model.

### 15.3. Use a Well-Maintained Sanitizer

In matching environments, a library like DOMPurify processes HTML per configured policy. Illustrative example:

~~~javascript
import DOMPurify from "dompurify";

function sanitizeCommentHtml(untrustedHtml) {
  return DOMPurify.sanitize(untrustedHtml, {
    ALLOWED_TAGS: ["p", "br", "strong", "em", "ul", "ol", "li", "a"],
    ALLOWED_ATTR: ["href"]
  });
}
~~~

**Important note:** This illustrates design direction, not proof that a production config blocks every URL scheme or edge case. Verify **library version, DOM environment, URI policy, sanitizer hooks, and end-to-end output sink**. For server-side DOM sanitization, pick a maintained, regularly updated DOM implementation and test on your deployed version.

### 15.4. Never Sanitize with Blacklist Regexes

~~~javascript
// UNSAFE: not an HTML sanitizer.
function removeScripts(html) {
  return html.replace(/<script.*?>.*?<\/script>/gi, "");
}
~~~

HTML parsers handle numerous syntactic constructs, encodings, malformed markup, and behavioral attributes. Blocking one tag with regex **does not define a safe markup policy**.

### 15.5. Sanitize Before Inserting into HTML, Never After

Once raw HTML enters the live DOM, side effects like resource loads or event execution may already trigger. Sanitize **before** passing to an HTML parsing sink, or render as text if markup is unneeded.

### 15.6. Sanitized HTML Is Not Trusted Everywhere

A string sanitized for rendering as an HTML fragment **is not automatically safe** when embedded in JavaScript source, CSS values, SQL queries, or HTTP headers. When moving to another sink, review from scratch.

### 15.7. Do Not Mutate Markup After Sanitization in Ways That Reopen Risk

If code sanitizes HTML and then **concatenates raw attributes or runs string replacements**, it can violate the invariants the sanitizer just established. Treat sanitizer output as a policy-bound artifact; minimize post-processing and test all transforms.

## 16. SVG, MathML, and Complex HTML Content

HTML parsers and browsers support **namespaces**/contexts such as SVG, MathML, templates, and foreign content. Certain elements/attributes allow navigation, resource loading, or script execution depending on browser/runtime.

### 16.1. Do Not Treat SVG as "Just an Image"

An SVG file can serve as an image resource in `<img>`, an embedded document via `iframe`/`object`, or inline SVG in the DOM; **behavior differs across embedding methods**. Thus you cannot say "SVG always runs scripts" or "SVG is always harmless." Define **media type, serving headers, sanitization, and embedding context**.

### 16.2. Untrusted SVG Markup Is an HTML/XML-Related Sink

~~~javascript
// AVOID if user-supplied svgMarkup has not been vetted.
container.innerHTML = svgMarkup;
~~~

If business logic only needs approved icons, use **asset IDs or static components** rather than accepting arbitrary SVG XML markup.

### 16.3. MathML/`foreignObject` Can Open Extra Contexts

A sanitizer allowing SVG/MathML or `foreignObject` must handle namespacing, URL attributes, and HTML nesting rules. If a comment box only needs `b`/`i`/`a`, **do not enable SVG/MathML support** for unnecessary flexibility.

## 17. `iframe`, `srcdoc`, and Embedded Documents

An `iframe` loads or embeds **a separate document**. When clients control `src` or `srcdoc`, the issue goes beyond text encoding.

### 17.1. `srcdoc` Is an HTML Document Sink

~~~javascript
// AVOID: srcdoc is treated as HTML source.
iframe.srcdoc = userContent;
~~~

An iframe can be sandboxed with explicit permissions, yet sandbox config, origin, and permissions must be accurate; **never treat user-submitted `srcdoc` as safe content by default**.

### 17.2. External `iframe.src` Needs an Allowlist

An `iframe.src` pointing to a user-chosen URL can display untrusted content, enabling phishing, clickjacking, or unintended interactions; verify origin and `sandbox`/`allow` attributes per use case. Never grant `allow-scripts`, `allow-same-origin`, or other permissions without understanding their combinations and consequences.

### 17.3. Avoid Building Templates/Source from Users

If previewing user-authored HTML is required, use an **isolated preview system**, CSP/sandbox policies, and least privilege. On main pages holding sensitive data, prefer rendering sanitized rich HTML inside a policy-governed container or isolating untrusted content on a separate site/origin.

## 18. Nested Contexts: One Value Can Cross Multiple Parsers

A common review finding is applying **one accurate encoding step for the wrong parser layer**.

Example of HTML source holding JavaScript source, where JavaScript then creates HTML:

~~~text
HTTP text
   |
   v
HTML template source
   |
   v
<script> JavaScript literal </script>
   |
   v
JavaScript runtime uses innerHTML
   |
   v
HTML fragment parser again
~~~

Even if data was encoded at the HTML template layer, it can be decoded and later fed into `innerHTML`. **Every time data crosses into a new parser/sink, re-evaluate the trust boundary.**

### 18.1. Do Not Hunt for One Universal Encoder

- HTML text: text escaping.
- Quoted HTML attribute: attribute escaping or DOM API.
- JavaScript string: proper literal serialization plus outer HTML protection if inside `<script>`.
- URL component: URL component encoding plus URL scheme/origin policy.
- CSS property: typed/allowlisted value; avoid arbitrary CSS text.
- SQL: parameters, not HTML escaping.

### 18.2. Encoding Normally Belongs at Final Output Generation

If input is HTML-encoded when saved to the DB and later passed to `textContent`, users see unwanted entity strings. If code then HTML-decodes to "fix" display, it can expose syntactically active characters at another sink.

### 18.3. Do Not Encode in the Wrong Context First and Assume You Are Done

~~~javascript
const htmlEncoded = "&lt;example&gt;";

// With textContent, the entity string renders literally.
node.textContent = htmlEncoded;
~~~

**Do not "fix" this by switching to `innerHTML`** just to decode entities. Keep the **original literal source string** and use `textContent`.

### 18.4. An HTML-Safe String Can Still Be URL-Unsafe

`javascript:...` needs no `<` to be a URL that must be blocked in `href`. **HTML escaping and URL validation are two independent layers.**

## 19. Double Encoding, Unicode, and Decode Order

### 19.1. Double Encoding Corrupts Display and Confuses Trust

If `<note>` is HTML-encoded to `&lt;note&gt;` and HTML-encoded again, the UI shows entity strings like `&amp;lt;note&amp;gt;`. Teams may add manual decoding and accidentally reopen a parser boundary.

### 19.2. Encoding Is Not Cryptography or General Canonicalization

URL percent-encoding, HTML entities, JSON string escapes, CSS escapes, and Unicode normalization **follow different grammars**. A string holding percent signs/encoded bytes can change meaning after one or more decode steps if layers disagree on contracts.

### 19.3. Decode Strictly per Protocol, Never Loop Until "Clean"

Data arriving via URL may already have been percent-decoded once by the framework. If code calls `decodeURIComponent` unconditionally again, it introduces another interpretation step. Subsequent HTML parsing can then shift context. Review **exactly who decoded at which layer**.

### 19.4. Unicode and Normalization

A username with combining characters, emoji, or visually similar characters is not XSS by itself, yet affects validation/identifier policy. **Never confuse Unicode normalization with output encoding**: NFC does not make a string HTML-safe, and output encoding does not check whether two account names are confusable.

### 19.5. Encode per Sink, Never Stamp a String "Permanently Safe"

You can use **typed wrappers** to prevent mixing untrusted data with HTML-safe fragments—for instance, `SafeHtml` constructed exclusively by a sanitizer. Still, policy must control who can construct wrappers, never letting a user-supplied `isSafe=true` flag act as proof of trust.

## 20. Stored XSS: One Value, Many Consumers

An application may save `user.displayName` and consume it in:

1. Profile page text display;
2. Welcome HTML emails;
3. PDF reports generated from HTML;
4. Mobile app WebViews;
5. Admin dashboard log viewers;
6. CSV exports;
7. JavaScript bootstrap state;
8. Search indexes or notification templates.

**Escaping at consumer A does not protect consumer B.** Every consumer passing data into HTML or another parser must encode/sanitize for **its own exact sink**.

### 20.1. Data from the DB Is Not Trusted HTML

A `display_name` column can hold old user input or data imported from another system. Databases guarantee persistence/integrity per DB policy, not HTML safety.

### 20.2. HTML Emails Have Their Own Context

When generating HTML emails, templates must escape names/fields in HTML text/attributes, validate link URLs, and avoid raw markup. Email clients may block active content, yet **never rely on email client quirks** to skip encoding.

### 20.3. HTML-to-PDF and WebViews

An HTML fragment fed into a PDF/headless-browser renderer or WebView can still load resources or interact with the environment depending on configuration. Enforce **HTML sanitization, network/filesystem restrictions, URL policies, and sandboxing** on conversion services; never dismiss output as "just a PDF so it can't be dangerous."

### 20.4. Previously Sanitized Data May Need Re-Evaluation

When sanitizer policies, browsers, or rendering paths change, an old stored HTML fragment may be interpreted differently. Maintain a versioning/re-sanitization strategy when migrating CMS content or upgrading rich-text renderers.

## 21. DOM XSS from URLs, Storage, and `postMessage`

Not all XSS goes through server-rendered HTML. **DOM-based XSS** occurs when frontend JavaScript reads untrusted data and passes it into a sink capable of interpreting code or markup.

### 21.1. `location.search` and `location.hash`

~~~javascript
const params = new URLSearchParams(window.location.search);
const searchTerm = params.get("q") ?? "";

// Right: display as text.
document.querySelector("#query-label").textContent = searchTerm;
~~~

Never assign `innerHTML = searchTerm` or build template source from `searchTerm`. `URLSearchParams` parses query components; **it does not sanitize HTML**.

### 21.2. Storage Is an Untrusted Source

`localStorage`/`sessionStorage` can hold data written by earlier scripts, browser extensions, or client states. Never mark it trusted merely because it was "saved in the user's browser." Values flowing from storage into `innerHTML` still need full external-input review.

### 21.3. `postMessage`

~~~javascript
window.addEventListener("message", (event) => {
  if (event.origin !== "https://widget.example.test") return;

  if (!event.data ||
      typeof event.data !== "object" ||
      typeof event.data.label !== "string" ||
      event.data.label.length > 100) {
    return;
  }

  document.querySelector("#widget-label").textContent =
    event.data.label;
});
~~~

This snippet illustrates **origin check + data shape + safe sink**, though production must also check **source window, expected message type, and nonce/session binding** if required by threat model; even a trusted origin may relay user-supplied data. Never treat `event.data.html` as raw markup solely because the origin matched.

### 21.4. DOM Clobbering and Selector Targets

If an app lets users insert HTML with unchecked IDs/names, DOM lookups or global named properties can resolve to unintended elements. **HTML sanitization policies** should govern `id`/`name` attributes, and apps should avoid relying on global properties auto-created from DOM names for permissions or handlers.

## 22. Contexts Not to Solve via Output Escaping

Certain slots give input control over **syntactic structure** rather than data values. The safer choice is **keeping input out of those slots entirely**.

### 22.1. Tag Names or Attribute Names

~~~html
<!-- Never let users pick HTML tag/attr syntax directly. -->
<USER_TAG USER_ATTR="value"></USER_TAG>
~~~

These tokens define HTML grammar. Use an **allowlist of component/tag/attribute names** and build DOM nodes via APIs with fixed names.

### 22.2. JavaScript Code, Property Access, and Dynamic Imports

Never treat a user-supplied function name or module path as harmless string data if the app uses it to **invoke a function or import a module**. Use a code-defined operation enum/dispatch table instead of building source strings.

### 22.3. CSS Selectors and Stylesheet Source

If clients choose arbitrary CSS selectors, they can control which elements get styled or queried. With `querySelector`, strings are parsed under CSS selector grammar and can trigger syntax errors or unintended selector scope. When business logic only needs an element ID, use data lookup/`getElementById` with policy checks instead of generating selector source.

### 22.4. HTML Comments

~~~html
<!-- USER_VALUE -->
~~~

Never treat comments as "non-executing so safe." Strings can terminate the comment, alter document structure, and introduce markup afterward. When holding untrusted text, use a DOM text node or data outside HTML source; never interpolate into comment syntax.

### 22.5. Script Templates in HTML

`<template>` and `<script type="text/x-template">` tags can still be consumed later by parsers/renderers depending on the framework. Never assume "not running immediately" guarantees safety when a library later compiles/renders the fragment into the live DOM.

## 23. Output Encoding vs. Template Injection and Code Injection

An application can be safe against **HTML XSS when displaying strings**, yet still vulnerable if it lets users dictate **template source**.

### 23.1. Data Interpolation in a Trusted Template

~~~text
Trusted template: "Xin chào {{ name }}"
Untrusted data:  name = "An"
Result:          text "Xin chào An"
~~~

With an autoescaping template engine, data remains a value.

### 23.2. Untrusted Template Source

~~~text
Untrusted input: template_source
Application:     compile_template(template_source)
Then:            render with privileged application context
~~~

This is a **server-side template injection (SSTI) / code interpretation boundary** if the engine exposes capable expressions, objects, or functions. HTML output encoding **after the template runs** does not stop side effects triggered during rendering.

### 23.3. Context-Accurate Defenses

- Template definitions come exclusively from authorized developers/admins.
- If users must customize content, use a **limited placeholder DSL** or data-only editor.
- Never expose service objects or secrets to untrusted template contexts.
- Restrict compute/network/file capabilities and enforce sandboxing/isolation if an engine genuinely permits user templates.
- After rendering, still encode/sanitize for the final output sink.

**Injection prevention is a chain of interpreter boundaries**, not a single HTML escape at the end of the pipeline.

## 24. Content Security Policy (CSP): Mitigating Impact, Not Fixing Sinks

**CSP** is a server-sent browser policy restricting script/style/frame/resource origins and certain execution behaviors. Strictly deployed, it reduces the severity of many XSS bugs.

### 24.1. Example Nonce Policy (Illustrative)

~~~http
Content-Security-Policy: default-src 'self'; script-src 'self' 'nonce-EXAMPLE_PER_RESPONSE_NONCE'; object-src 'none'; base-uri 'self'
~~~

**The nonce here is a placeholder only.** In real applications, nonces must be strong, randomly generated **fresh per response**, and placed only on server-trusted script elements. Never hardcode a literal nonce in production; verify interactions with caching, frameworks, and inline scripts.

### 24.2. Never Add `unsafe-inline` to "Fix" Framework Errors

If CSP blocks an app-created inline handler, do not rush to add `'unsafe-inline'`. Switch to `addEventListener` or external/nonced scripts, reducing code sinks and clarifying execution privileges.

### 24.3. CSP Is Not a Sanitizer

An HTML fragment can still contain navigation links, forms, resource loads, or phishing markup that CSP does not completely block. CSP does not enforce **actor authorization**, fix stored HTML, or replace context-aware output encoding.

### 24.4. Test CSP in Real Browsers

Support for directives, nonces, and hashes varies across browser versions. Roll out using **Report-Only** to observe behavior, then enforce and monitor violation reports (with redaction/privacy controls). Never assume Report-Only actively blocks scripts.

## 25. Trusted Types: Guardrails for HTML/Script Injection Sinks

**Trusted Types** is a browser mechanism requiring **policy-produced typed values** when assigning to governed DOM injection sinks. It centralizes security review at policy creation sites.

### 25.1. Guardrails for `innerHTML`

In supporting browsers with matching CSP, `require-trusted-types-for 'script'` blocks plain strings from reaching selected dangerous sinks.

~~~http
Content-Security-Policy: require-trusted-types-for 'script'; trusted-types app-html
~~~

This is a **policy illustration**, not guaranteed across every browser. Check feature detection/fallbacks, audit all third-party libraries, and avoid an unconditional default policy blessing arbitrary strings.

### 25.2. Policies Must Genuinely Inspect Content

~~~javascript
// Illustrates a browser with Trusted Types and a trusted sanitizer.
const policy = trustedTypes.createPolicy("app-html", {
  createHTML(input) {
    return DOMPurify.sanitize(input);
  }
});

const safeHtml = policy.createHTML(userRichHtml);
container.innerHTML = safeHtml;
~~~

This assumes `trustedTypes` and `DOMPurify` exist in the runtime; verify the exact **sanitizer policy and browser/library integration**. `TrustedHTML` shows a value passed through a **policy**, not that the policy is sound if its callback simply returns input unchanged.

### 25.3. Avoid Overly Permissive Policies

~~~javascript
// UNSAFE: merely marks raw input as trusted.
const badPolicy = trustedTypes.createPolicy("bad", {
  createHTML: (input) => input
});
~~~

That defeats Trusted Types. Review **who creates policies, what sources they accept, the sanitizer version, and which sinks consume each policy**.

### 25.4. Trusted Types Does Not Cover Every URL or Business Semantic

Even when HTML sinks require `TrustedHTML`, `anchor.href`, resource URLs, CSS values, server-rendered HTML, and SQL/NoSQL injection bugs still need context-specific controls. Never advertise Trusted Types as "XSS completely solved."

## 26. API Responses, MIME Types, and Output Encoding

A backend can return the same data in multiple formats; review **response types** and how consumers use them.

### 26.1. JSON Responses

~~~javascript
// Node/Express illustration:
res.type("json").json({
  displayName: profile.displayName
});
~~~

Proper JSON serialization separates string data from JSON syntax. Yet if the frontend receives the response and executes `element.innerHTML = data.displayName`, XSS still triggers at the **consumer sink** even though the API returned valid JSON.

### 26.2. HTML Responses

When an endpoint renders HTML, the template engine needs context-aware escaping and an appropriate CSP. Never serve untrusted HTML as `text/html` if the product only wants clients to view/download text; content type and rendering behavior belong to the threat model.

### 26.3. `Content-Disposition` and File Previews

When users upload HTML/SVG, downloads and previews need policies for `Content-Type`, `Content-Disposition`, domain isolation, sandboxing, and `X-Content-Type-Options: nosniff` as appropriate. Never assume renaming an extension to `.txt` guarantees browsers render it as text in all cases.

### 26.4. JSONP and Callback Names

A JSONP endpoint puts data into **JavaScript source**, carrying different risks from ordinary JSON. Never let clients choose arbitrary callback names without an explicit grammar/allowlist; in new apps, prefer JSON APIs with proper CORS and authorization instead of executable script responses.

## 27. Step-by-Step Encoding Sink Review Process

Structure a review as an evidence-backed trace:

### Step 1 — Inventory Sources

Locate every data entry point: HTTP params/bodies, databases, GraphQL/APIs, URL fragments, `postMessage`, storage, admin configs, and third-party feeds. Record **who can control the data**, including from prior writes.

### Step 2 — Find the Real Sink

Never stop at the controller calling a helper. Locate the final API or language: `textContent`, JSX interpolation, `innerHTML`, URL navigation, CSSOM, raw template output, HTML-to-PDF, script source, or logs.

### Step 3 — Record the Exact Parser Context

For example: "HTML quoted attribute `title`," "HTML script data inside `<script type=application/json>`," "CSS `background-image` value," "URL in `a.href`." **The more specific the context name, the easier it is to prove the defense.**

### Step 4 — Determine Whether Data Really Needs Markup

If only text is needed: use `textContent`/framework interpolation. If rich HTML is needed: choose an allowlist-based sanitizer. If a URL is needed: parse and enforce scheme/origin policy.

### Step 5 — Verify All Transforms

Who decodes, normalizes, encodes, concatenates, or serializes? Is sanitizer output later concatenated with raw text? Does a second interpreter follow the encoding step?

### Step 6 — Check All Escaping Bypasses

Search for `dangerouslySetInnerHTML`, `v-html`, `|safe`, triple braces, unescaped EJS, direct DOM HTML APIs, custom render helpers, dynamic stylesheet/template compilation, and Trusted Types bypass policies.

### Step 7 — Check Permissions and Provenance of Templates and Assets

Can clients alter template source, class/function names, file paths, URL origins, or tenant scopes? Encoding does not replace trust policies or authorization.

### Step 8 — Pick the Minimal Control at the Right Spot

Prefer **APIs that do not parse code** over adding unnecessary sanitizers. For URLs/HTML genuinely needing parsers, add validators/sanitizers scoped to the use case.

### Step 9 — Test End-to-End with Real Browsers/Parsers

Test special characters, nested contexts, stored flows, and framework-specific behavior. For XSS checks, you never need dangerous exploit payloads: **sentinel text/markup** plus DOM assertions suffice to prove text stays text without creating unintended elements or handlers.

### Step 10 — Lock Down Regressions

Add lint/taint-flow rules, component wrappers, and review ownership around dangerous sinks. When migrating frameworks or template engines, rerun tests because output behavior can shift.

## 28. Case Study: Customer Comments Appearing in Three Sinks

An application accepts user comments. It stores raw text in the database, then renders it on the product page, an admin dashboard, and notification emails.

### 28.1. Vulnerable Legacy Flow

~~~text
POST /reviews (user-controlled text)
  -> DB reviews.body
  -> API JSON
  -> Product page: component.innerHTML = review.body
  -> Admin dashboard: table renderer raw HTML helper
  -> Email: server template unescaped insertion
~~~

Data is parsed as JSON and even capped at 2,000 characters, yet **all three consumers have raw HTML paths**. Length validation does not stop browsers or email clients from interpreting markup.

### 28.2. Design When Comments Only Need Text

~~~javascript
function renderReview(container, review) {
  container.textContent = review.body;
}
~~~

On the dashboard, use equivalent escaped JSX/templating; in HTML emails, use **autoescaped text interpolation**. All three consumers render the string as text, needing no HTML sanitizer.

### 28.3. Design When Comments Allow Rich Formatting

If `strong`/`em`/links are allowed, define a **rich-text policy**, sanitize HTML via a verified library, enforce URL allowlists, and review each consumer individually. You may store Markdown or a data-only structure and convert/sanitize at render time, recognizing that **Markdown renderer output is an HTML sink**, not automatically trusted.

### 28.4. Post-Fix Tests

- Comments with `<`, `>`, `"`, `'`, and `&` render literally as text when the contract is plain text.
- Comments resembling HTML tags create no extra elements when plain text.
- Links using off-policy schemes are rejected or rendered as text.
- Email, admin dashboard, and product page preserve identical data semantics per sink.
- No consumer adds `|safe` or a raw HTML helper "to fix HTML entities."

### 28.5. Lesson

**A single stored value can have multiple sinks.** Reviews must cover every consumer, not just the input endpoint or the first place data was encoded.

## 29. Encoding Sink Review Test Matrix

The goal of testing is not "did a scary-looking payload get mutated?" but **whether the output is treated by the interpreter as unintended syntax**, while valid values still render or function accurately.

| Sink/Source | Input / Condition | Expected Result |
| --- | --- | --- |
| HTML text | `<b>Demo</b>` from API | Displays literal text when plain text only. |
| HTML text | `&`, `"`, `'`, `<`, `>` | Creates no unintended tags/attributes; displays accurately. |
| Quoted attr | Value with quotes | Creates no second attribute. |
| Unquoted attr | Interpolation inside unquoted attr | Review requires switching to quoted attr/DOM API. |
| Attribute name | Client selects `onerror` | Rejected because outside allowlist. |
| Event handler | Value entering `onclick` | No path inserting user data into handler source. |
| Safe DOM | Using `textContent` | No elements created from input. |
| HTML fragment | Using `innerHTML` with plain text | Disallowed; switch to text sink. |
| Rich HTML | `<strong>Chữ đậm</strong>` | Sanitizer keeps permitted markup. |
| Rich HTML | `onclick` attribute in fragment | Sanitizer strips per policy. |
| Rich HTML URL | `href` using forbidden scheme | URL rejected/stripped/demoted to text per policy. |
| Script data JSON | JSON holding literal `</script>` in string | Script data never closes early. |
| JS event logic | Callback receives user string as argument | Never builds executable source from string. |
| URL link | HTTPS URL on approved host | Allowed after validation. |
| URL link | `javascript:` scheme | Rejected by URL policy. |
| URL link | Protocol-relative `//other.example` | Blocked by internal origin/path policy. |
| URL link | URL with userinfo/encoded delimiters | Handled properly by URL parser and policy. |
| CSS value | User picks `forest` enum | Maps to fixed color. |
| CSS value | User sends arbitrary CSS declaration | Never enters `cssText`/style source. |
| SVG upload | Untrusted SVG served/embedded | Context-accurate media/sandbox policy applied. |
| iframe `srcdoc` | Untrusted raw HTML | Never assigned directly to document sink. |
| React | JSX text interpolation | Does not render HTML tags from strings. |
| React | `dangerouslySetInnerHTML` | Allowed only with approved sanitized fragment/policy. |
| Vue | `v-html` | Never accepts raw input directly. |
| Angular | `bypassSecurityTrustHtml` | Never called on untrusted sources to bypass sanitizer. |
| Jinja2 | `{{ name }}` in HTML | Autoescape active. |
| Jinja2 | `|safe` on user text | Removed from data path or backed by sanitizer proof. |
| Stored XSS | Same value across web/admin/email | Each consumer defends its own sink. |
| URL hash | `location.hash` rendered | Uses text sink; never parsed as HTML. |
| `postMessage` | Data from wrong origin | Rejected before use. |
| Nested contexts | HTML template → JS → DOM | Every parser boundary reviewed. |
| Double encoding | One text value across multiple renders | No broken entity strings or unsafe re-decoding. |
| CSP | Disallowed inline handler injected | Policy enforces without adding `unsafe-inline`. |
| Trusted Types | Plain string passed to protected sink | Rejected when enforced on supporting browsers. |
| Downstream | String from JSON entering SQL | SQL parameterized, never using HTML escaping. |
| Error view | Server stack trace/error string | No raw HTML rendering or secret leakage. |

### 29.1. Positive Tests Matter as Much as Negative Tests

Over-encoding can make customer names show `&amp;lt;` or mangle valid links. Tests must confirm **accurate content semantics** on valid cases, not merely "every tag disappeared."

### 29.2. Test New Sinks Against All Data Sources

The same `renderComment` may accept data from APIs, caches, local storage, or feature flags. If a sink is safe along only one path, a refactor can expose a bug. Encode source trust and sink contracts directly in tests.

### 29.3. Test in the Matching Browser/Runtime

A string-comparison test cannot prove the browser parser avoids creating elements or event handlers. Use **DOM assertions and integration tests** on real browsers/renderers, including server-side template engines. Harmless sentinel strings suffice without executing dangerous exploits.

## 30. Unit Test Examples: Text Sinks and URL Policy

Examples use JavaScript DOM in a test environment providing `document`. They demonstrate testing **DOM structure**, without running attack code.

### 30.1. Testing `textContent` Creates No HTML Elements

~~~javascript
function renderLabel(target, value) {
  if (typeof value !== "string" || value.length > 1000) {
    throw new TypeError("Invalid label");
  }
  target.textContent = value;
}

function testTextLabel() {
  const element = document.createElement("div");
  const sample = '<b>Demo & "quote"</b>';

  renderLabel(element, sample);

  // Value keeps its meaning as text.
  console.assert(element.textContent === sample);
  console.assert(element.querySelectorAll("b").length === 0);
  console.assert(element.childElementCount === 0);
}
~~~

If code later swaps `textContent` for `innerHTML`, the assertion checking for newly created `<b>` tags catches the regression.

### 30.2. Testing URL Policy Rejects Disallowed Schemes

~~~javascript
function testProfileUrlPolicy() {
  const allowed = safeExternalProfileUrl(
    "https://profiles.example.test/u/123"
  );
  console.assert(
    new URL(allowed).hostname === "profiles.example.test"
  );

  const invalid = [
    "javascript:void(0)",
    "data:text/html,test",
    "http://profiles.example.test/u/123",
    "https://other.example.test/u/123",
    "//other.example.test/u/123"
  ];

  for (const value of invalid) {
    let rejected = false;
    try {
      safeExternalProfileUrl(value);
    } catch {
      rejected = true;
    }
    console.assert(rejected, "Must reject: " + value);
  }
}
~~~

Rejected values are used **purely inside validation**, never placed into the DOM for clicking or navigation. If relative URLs are supported, test their behavior and origin constraints separately.

### 30.3. Testing JSON-in-HTML Serialization

~~~javascript
function testScriptDataEncoding() {
  const value = { message: "</script><b>demo</b>" };
  const serialized = jsonForScriptData(value);

  console.assert(!serialized.includes("</script>"));
  console.assert(JSON.parse(serialized).message === value.message);
}
~~~

This tests the **core property** of the serializer in section 9; production should add browser-level integration tests with the real template engine to verify escaping/raw insertion never shifts.

### 30.4. Unit Tests Do Not Replace End-to-End Sink Tests

If a framework/SSR engine auto-escapes again, or a CDN/browser alters content types, unit tests on isolated helpers can pass while the live app renders broken or unsafe output. Test **final rendered HTML**, DOM, and real links, not just string utilities.

## 31. Static Analysis, Taint Tracking, and Code-Review Conventions

### 31.1. Locating Dangerous Sinks

During code review, start by searching for terms such as:

~~~text
innerHTML
outerHTML
insertAdjacentHTML
document.write
srcdoc
eval
new Function
setTimeout(string)
dangerouslySetInnerHTML
v-html
bypassSecurityTrustHtml
|safe
{{{...}}}
<%- ... %>
style.cssText
setAttribute(dynamicName, ...)
~~~

**This list is suggestive only.** UI libraries may wrap sinks inside helpers or use framework-specific APIs. Code search does not replace data-flow analysis and source review.

### 31.2. Taint Tracking

A taint-flow rule can be framed as:

~~~text
Sources:
  request fields, API response, location, storage, postMessage

Propagators:
  concatenation, mapping, formatting, JSON parse, database fetch

Dangerous sinks:
  raw HTML, script source, event attributes, CSS source,
  URL navigation, dynamic template compilation

Sanitizers/guards:
  context-specific safe API or validated trusted policy
~~~

Never treat every `escapeHtml` or `sanitize` function with a similar name as a universal sanitizer. **Guards must match the exact sink and everything happening to the data afterward.**

### 31.3. Component APIs That Prevent Risk

Instead of letting every developer call `innerHTML` directly, provide:

~~~text
renderText(container, rawString)
renderExternalLink(anchor, validatedUrl)
renderRichHtml(container, sanitizedTrustedHtml)
renderBadgeColor(element, approvedColorEnum)
~~~

Design the wrappers to prevent **raw strings from entering `renderRichHtml` without passing policy**. If using branded types or Trusted Types, guard constructors carefully rather than allowing arbitrary public casts.

### 31.4. Reviewing Framework Upgrades and Third-Party Widgets

A component library upgrade can switch from text interpolation to rich HTML for search highlighting, or add a tooltip powered by raw HTML. That is a **sink change**, requiring renewed testing with untrusted data and reviewing release notes/security advisories for the upgraded dependency.

## 32. Incident Handling When Output Encoding Targets the Wrong Sink

### 32.1. Scope the Data Flow

Document:

1. Which sources can be edited by clients or partners?
2. Is data persisted in DBs, caches, or queues?
3. Which consumers read the same value?
4. Which browsers, templates, or parsers actually receive it?
5. Could sensitive privileges be exposed or actions triggered?
6. Do existing CSP, Trusted Types, sanitizers, and versions limit impact?

### 32.2. Prioritize the Fix

If only text is needed, swap the raw HTML sink for **`textContent`/escaped template interpolation**. If rich HTML is required, define a sanitizer policy, check library versions, and verify data ownership. For URLs, add parsing + scheme/origin allowlists. **Never merely add a character blacklist** to input and call it fixed.

### 32.3. Stored Content and Other Consumers

If payloads are already stored, identify every place that renders them—admin dashboards, emails, exports, mobile clients, headless renderers—and evaluate whether **historical data needs re-sanitizing or quarantine** under the new policy. Never destroy evidence or bulk-alter records before understanding business impact.

### 32.4. Monitoring and Evidence

Log **request IDs, sink/component names, sanitized-policy versions, and decision codes** appropriately without logging raw credentials/PII. In real incidents, check browser telemetry/CSP reports and the privilege level of affected pages, though never take an absence of CSP reports as proof that no XSS exists.

### 32.5. Regression Guards

Add unit/integration tests using sentinel strings, static checks for raw sinks, and mandatory review gates for escape hatches like `dangerouslySetInnerHTML` or `|safe`. Patching one line without locking down other consumers risks reintroducing the bug in future refactors.

## 33. Common Misconceptions

**"Schema-validated data doesn't need output encoding."** False. Valid display names can still hold HTML-sensitive characters; rendering context decides.

**"Escaping all input on arrival is a durable solution."** No. One value can flow to HTML, JSON, CSS, URLs, and SQL; defend at each sink while keeping semantic data intact.

**"HTML entity encoding is enough for `href`."** No. `javascript:` needs no HTML tag characters to be a URL that must be blocked.

**"`setAttribute` is always safe."** No. Attribute names like `onclick` and URL-bearing attributes carry distinct semantics. Use only approved attribute names and enforce value policies.

**"Assigning `textContent` and `innerHTML` are equivalent if input has no `script`."** No. `innerHTML` parses markup; `textContent` creates text. Never check only for literal `<script>`.

**"`JSON.parse` handles all frontend risks."** No. JSON parsers return data; consumers may still feed it to `innerHTML` or script source.

**"Calling `JSON.stringify` and dropping it into a `<script>` tag is safe."** Not by default. The HTML parser can spot literal `</script>` inside script data; use context-accurate JSON-in-HTML serialization.

**"An HTML sanitizer just needs to strip `script` tags."** No. Event handler attributes, URLs, SVG/MathML, malformed markup, and other features require an allowlist policy.

**"DOMPurify in one consumer protects every consumer."** No. Every sink and every post-sanitizer transform must be reviewed.

**"Sanitized HTML is safe inside SQL/URLs/JS."** No. HTML sanitization targets HTML fragment policies, not other interpreters.

**"Framework X always escapes everything."** No. Raw HTML escape hatches, URL/style props, template compilation, and third-party components each have distinct scopes.

**"Using React lets us accept arbitrary `href`."** No. JSX escaping does not govern protocol, origin, or target policies.

**"Angular `bypassSecurityTrustHtml` just silences warnings."** No. It marks a value trusted for a context, bypassing sanitization; never use it casually.

**"A string inside an HTML comment can't affect the parser."** No. Comment syntax can still be terminated by input, altering HTML structure when interpolated raw.

**"SVG is always a static image with no behavior."** Cannot be generalized. How SVGs are embedded/served and their attributes govern their capabilities.

**"URL percent-encoding is HTML/JS encoding."** No. It belongs to URL component grammar and does not replace scheme/origin validation.

**"CSP replaces encoding."** No. CSP is defense in depth, never classifying every markup, URL, or permission check.

**"Trusted Types automatically guarantees a flawless sanitizer."** No. A pass-through policy returning input verbatim defeats protection.

**"Stored values in the DB are safe by default."** No. Stored XSS triggers whenever a consumer renders user-submitted data unsafely.

**"More layers of double encoding make it safer."** No. It corrupts data and pushes downstream code toward manual decoding.

**"Reviewing one `innerHTML` call site finishes the job."** No. Trace helpers, framework renderers, and all other consumers sharing the source.

**"HTML-to-PDF output doesn't need HTML input review."** No. Headless browsers/PDF renderers can still parse markup and load resources depending on configuration.

**"A test spotting `&lt;` proves safety."** No. Assert DOM structure, URL/attribute behavior, and exact consumer context rather than comparing strings alone.

## 34. Pre-Merge Checklist

1. **Source:** Who can control the data now or via prior storage?
2. **Sink:** Have you identified the exact final API/parser receiving the data?
3. **Trust boundary:** Is there a second interpreter after the current escaping step?
4. **Data-only:** When only text is needed, are `textContent`/escaped interpolation used?
5. **HTML text:** Is raw HTML avoided for plain text?
6. **HTML attrs:** Are values quoted or set via DOM APIs with fixed attribute names?
7. **Attribute names:** Are clients blocked from choosing event attributes or privileged names?
8. **Event handlers:** Is data kept out of inline JS/event handler code?
9. **URL scheme:** Are URLs parsed and enforced against a scheme allowlist?
10. **URL origin:** Do external/internal links obey origin/path/ownership policies?
11. **Resource URLs:** Do server fetchers enforce dedicated SSRF controls rather than browser-link validators?
12. **JS source:** Are `eval` and input concatenation into JavaScript/template code avoided?
13. **JSON-in-HTML:** Is script data safely serialized for the HTML parser context?
14. **CSS:** Are property names/values constrained, rejecting arbitrary `cssText`?
15. **DOM sinks:** Are `innerHTML`/`outerHTML`/`insertAdjacentHTML` kept free of untrusted sources?
16. **Framework escaping:** Are raw HTML escape hatches used, and is their policy verified?
17. **Templates:** Is autoescape enabled in HTML contexts without careless `|safe`/triple braces?
18. **Rich HTML:** Is a maintained sanitizer used with tag/attribute/URL allowlists?
19. **Sanitizer order:** Are post-sanitizer concatenations/decodes/mutations avoided so invariants hold?
20. **SVG/MathML:** Are unnecessary capabilities disabled and direct user markup blocked?
21. **iframe/`srcdoc`:** Are untrusted documents blocked or isolated per policy?
22. **`postMessage`:** Are origin/source/shape verified before use?
23. **URL/storage:** Are `location` and client storage treated as untrusted sources?
24. **Stored content:** Are web, admin, email, PDF, WebView, and exports reviewed individually?
25. **Decode order:** Are double decoding and treating encoded strings as universally trusted avoided?
26. **CSP:** Is an appropriate policy active without enabling `unsafe-inline` to mask bugs?
27. **Trusted Types:** If used, do policies genuinely sanitize/validate instead of passing through?
28. **Data integrity:** Is output encoding kept separate from domain validation and authorization?
29. **Downstream SQL/NoSQL:** Are values bound/typed rather than using HTML escaping as DB defense?
30. **Headers/logs/CSV:** When the same value goes to other formats, are format-specific controls applied?
31. **Tests:** Are DOM structure, attributes, URLs, and positive rendering asserted?
32. **Dependency upgrades:** Do renderer/sanitizer/template updates trigger regression tests?
33. **Telemetry:** Are secrets kept out of errors, logs, and CSP reports?
34. **Ownership:** Do raw HTML sinks and Trusted Types policies have clear owners?
35. **Review evidence:** Are `source → transforms → sink` and sink-level defenses clearly documented?

## 35. Self-Assessment Questions

**Question 1.** How does reviewing encoding sinks differ from "escaping input"?

**Answer:** Reviewing encoding sinks traces data to the **exact interpreter** and applies a context-matching defense—usually a safe API. Escaping input once cannot protect HTML, URL, JS, CSS, and SQL sinks alike.

**Question 2.** Why is `textContent` normally safer than `innerHTML` for user names?

**Answer:** `textContent` creates text; `innerHTML` parses an HTML fragment capable of introducing unintended DOM nodes and attributes. Plain text needs no raw HTML parsing.

**Question 3.** Why does `setAttribute("href", userValue)` still require review?

**Answer:** The DOM API prevents breaking HTML attribute syntax, yet the URL parser/navigation still evaluates `userValue`. Check scheme, origin, and resource policies.

**Question 4.** Does safely parsed JSON guarantee safety when passed to React `dangerouslySetInnerHTML`?

**Answer:** No. JSON data can contain HTML-like strings; `dangerouslySetInnerHTML` is an HTML insertion sink needing a sanitizer policy when rich HTML is genuinely supported.

**Question 5.** Why does `</script>` inside a JSON string matter when embedded in `<script type="application/json">`?

**Answer:** The HTML parser still matches the script closing tag at the HTML source level, regardless of whether the type runs JS. Serialize accurately for the JSON-in-HTML context or serve state via a JSON API.

**Question 6.** How do HTML sanitization and HTML encoding differ?

**Answer:** Encoding displays markup as text; sanitization permits an approved subset of markup to render as HTML while stripping disallowed structures, attributes, and URLs.

**Question 7.** Do CSP/Trusted Types replace output encoding?

**Answer:** No. They add a layer constraining or blocking certain sinks, yet source-to-sink defenses and context-accurate policies must still be applied.

**Question 8.** Why is an HTML-encoded database column not a good solution for every consumer?

**Answer:** Data may flow to JSON, emails, CSV, search, or URLs. HTML entities corrupt semantics, cause double encoding, and tempt re-decoding; encode properly at the final sink instead.

**Question 9.** Does a comment displayed safely on the main website guarantee safety on the admin dashboard?

**Answer:** No. The dashboard might use a raw HTML helper or a different third-party widget. Every consumer must be reviewed and tested at its own sink.

**Question 10.** What control fits when users pick "green/forest/ocean" for a badge color?

**Answer:** Map an enum/allowlist to fixed CSS values and assign via CSSOM/style property. Never accept arbitrary style source or property names.

**Question 11.** Why must a sanitizer producing `TrustedHTML` still be audited?

**Answer:** Trusted Types confirms a value passed through a policy, not that the policy removed dangerous content. A pass-through policy provides no protection.

**Question 12.** What test helps prove no unintended HTML parsing occurs?

**Answer:** Render a sentinel string resembling markup, verify `textContent` stays intact and the DOM adds zero new elements; supplement with integration tests against the final framework, template, and browser.

## 36. Key Takeaways

**Reviewing encoding sinks means checking whether untrusted data reaches a point where it can be interpreted as syntax or behavior, and whether the defense matches that exact parser context.** HTML text, quoted attributes, URL navigation, JavaScript source, CSS values, raw HTML fragments, and outputs like email/PDF/WebView are **distinct sinks**.

**Priority order:** when only text is needed, use **safe DOM APIs or auto-escaped framework interpolation**; when URLs are needed, enforce scheme/origin/resource policies; when rich HTML is needed, use a verified allowlist sanitizer; when crossing multiple languages/parsers, protect **each boundary** instead of trusting one generic encoding. CSP, Trusted Types, validation, authorization, and testing are supporting layers—not replacements for picking the right sink.

This lesson applies the core principle of **SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION**: **untrusted data must never become commands, queries, executable syntax, or privileges**. A reviewer can only conclude safety after demonstrating the complete chain **source → transformations → final sink → interpreter behavior**, across every consumer and future context shift.
