# Contextual Output Encoding for HTML, Attributes, URLs, and JavaScript

## Lesson Objectives

A web application may receive display names, comment content, link paths, or API return values and place them into the user interface. If a user-controlled string is interpreted by the browser as **HTML structure**, **attributes**, **executable URL semantics**, or **JavaScript code**, the application can suffer **cross-site scripting (XSS)**. No single character replacement is safe for every display position: the defense must depend on the **context in which the browser will parse the data**.

This lesson belongs to the **Browser Security** chapter of the **DEVSECOPS_SAST_DAST** module. The focus is choosing contextual output encoding, validating URLs, using safe DOM APIs, distinguishing encoding from HTML sanitization, and combining **SAST using Semgrep/CodeQL** with **DAST using OWASP ZAP** to detect, verify, and triage alerts. When performing dynamic testing, operate strictly on authorized test systems and data.

After this lesson, you will be able to:

- Distinguish **HTML text**, **HTML attribute**, **URL**, and **JavaScript** contexts when rendering untrusted data on a page.
- Explain why **HTML escaping is insufficient** inside URLs, event handlers, or JavaScript.
- Choose safe APIs such as **`textContent`**, `createTextNode`, `URLSearchParams`, and template engine auto-escaping mechanisms.
- Recognize sinks requiring review: `innerHTML`, `outerHTML`, `insertAdjacentHTML`, `srcdoc`, `eval`, and inline event handlers.
- Validate **scheme, origin, host, and purpose of a URL** before assigning to `href`/`src` or performing navigation.
- Distinguish **output encoding**, **input validation**, **HTML sanitization**, **CSP**, and **Trusted Types**.
- Read XSS findings from SAST/DAST, classify false positives, verify fixes, and integrate tests into CI/CD.

## 1. Why Must “String Escaping” Be Context-Dependent?

Browsers do not interpret every position on a page under the same grammar. The HTML parser handles text and tags; attribute syntax has its own delimiter rules; the URL parser breaks down scheme/host/path; and the JavaScript engine evaluates expressions and statements.

For example, a user-controlled input string:

~~~text
<strong>A & B</strong>
~~~

This same value might be placed into:

- Text content between two tags, where **`<`**, **`>`**, **`&`** must be treated as text.
- An HTML attribute value, where in addition to those characters, **quotes** and **attribute boundaries** matter.
- A URL component, where **`&`**, **`?`**, **`#`** carry query/fragment delimiter meaning.
- A JavaScript string, where **quotes**, backslashes, and the surrounding `<script>` tag context follow different rules.

Encoding for HTML text and then inserting the result into a JavaScript string does not guarantee safety, because JavaScript and HTML have **two different parsers**. Conversely, `encodeURIComponent` is meant for **URL components** and does not replace HTML attribute encoding when the result is injected into HTML source.

### Context Map

| Destination Position | Preferred Protection | Common Mistake |
| --- | --- | --- |
| Text content between HTML tags | Template auto-escape for HTML text or `textContent` | Using `innerHTML` with untrusted strings |
| Regular HTML attribute value | Attribute auto-escape, **wrapped in quotes**, fixed attribute name | Interpolating into unquoted attributes or generating attribute names dynamically |
| `href`/`src`/`formaction` value | **Validate URL scheme/destination** + URL API + attribute encoding if generating HTML source | Only escaping quotes while still accepting dangerous schemes |
| Query parameter in URL | `URLSearchParams` or `encodeURIComponent` **per component** | Concatenating raw input into URL or encoding the entire URL in the wrong place |
| Data passed into JavaScript | Avoid inline interpolation; pass via JSON response/data channel, use safe DOM APIs | Inserting string into `<script>` or event handler and only HTML-escaping |
| User-formatted HTML content | Maintained **HTML sanitizer**, configured per use case | Writing custom regex tag filters or expecting HTML escaping to preserve formatting |
| CSS/inline style | Style property APIs and appropriate value allowlists; avoid concatenating CSS | Assuming HTML escaping covers all CSS contexts |

**Rule of thumb:** whenever possible, **do not build HTML/JavaScript source from strings**. Pass data into **APIs with explicit text, URL, or property semantics**, so the browser never parses it as code.

## 2. Relationship to XSS Variants

| XSS Type | Where Data Flows | Role of Contextual Encoding |
| --- | --- | --- |
| **Reflected XSS** | Request parameters immediately echoed into page | Encode according to display position when rendering response |
| **Stored XSS** | Database-stored data appears on subsequent views | Encode at **every output point**; never treat stored data as trusted |
| **DOM-based XSS** | JavaScript reads data from URL, message, storage, or API and writes to DOM | Use safe DOM sinks and control data before dangerous sinks |

**Sources** include query parameters, fragments, JSON APIs, database nicknames, `localStorage`, or `postMessage` payloads. **Sinks** are places where data is interpreted as code/markup, such as `innerHTML` or script contexts.

~~~mermaid
flowchart LR
    A["Untrusted source: request/API/database/URL"] --> B["Controller / template / JS frontend"]
    B --> C{"Which context does data enter?"}
    C --> D["HTML text or attribute"]
    C --> E["URL / navigation"]
    C --> F["JavaScript / DOM"]
    D --> G["Escape or safe text sink"]
    E --> H["Validate scheme/origin and URL API"]
    F --> I["Avoid code interpolation; safe DOM API"]
    G --> J["Response and browser testing"]
    H --> J
    I --> J
~~~

Not every string containing **`<`** is XSS. If a user enters an HTML-like string and the page displays it as text, that is usually the correct behavior. Conversely, a string containing no HTML tags can still be dangerous if used as a navigation URL or event attribute name.

## 3. HTML Text Context: Displaying Data as Text

HTML text context is the ordinary content region of an element, such as inside a `<p>` or `<span>` tag (not special content like `<script>` or `<style>`).

### 3.1. Characters Typically Requiring Escaping

When manually building HTML source for text context, notable characters are:

| Data Character | Common HTML Entity Form | Reason |
| --- | --- | --- |
| `&` | `&amp;` | Prevents recognition as start of an entity |
| `<` | `&lt;` | Prevents recognition as tag opening |
| `>` | `&gt;` | Reduces ambiguity with markup syntax |
| `"` | `&quot;` | Critical for attribute context |
| `'` | `&#x27;` | Critical for single-quoted attributes |

In the table above, entity forms are **written with an extra escaping layer so entity names read clearly** in Markdown: for example, the entity name for the less-than sign is **`&lt;`** when written in plain text. In applications, use the framework's proven encoder rather than hand-rolling character replacements and missing edge cases.

**Recommendation:** let the framework or template engine auto-escape text, or use `textContent`. There is no need to “HTML-encode before saving to the database” as a blanket fix; storing raw data and encoding at each exact output context avoids **double encoding** and allows reusing data in other contexts.

### 3.2. Dangerous Example: `innerHTML`

~~~html
<div id="display-name"></div>
~~~

~~~javascript
const nameFromApi = "<strong>A & B</strong>"; // Untrusted sample data.
const target = document.querySelector("#display-name");

// UNSAFE if value is arbitrary API/user data:
target.innerHTML = nameFromApi;
~~~

Here, the DOM parser creates a real `<strong>` tag instead of displaying the text string. If controlled externally, assigning `innerHTML` feeds markup into an HTML parsing sink.

### 3.3. Proper Approach: `textContent`

~~~javascript
const nameFromApi = "<strong>A & B</strong>";
const target = document.querySelector("#display-name");

// Content is displayed literally as text.
target.textContent = nameFromApi;
~~~

**`textContent`** does not require the developer to HTML-escape the string beforehand. The browser places the value into a text node without parsing it as HTML. When using `textContent`, do not pre-encode into entity strings out of habit, or users will see literal **`&lt;`** text if data was already encoded once.

Other safe DOM APIs include **`document.createTextNode`**, elements built with **`document.createElement`** combined with `textContent`, and framework text-binding mechanisms.

## 4. HTML Attribute Context: Quoting and Fixed Attribute Names

HTML attribute values have their own context:

~~~html
<input type="text" value="USER DATA">
~~~

When generating HTML source, wrap attributes in **quotes** and escape values for attribute context. Missing quotes allow spaces, equals signs, or other characters to alter HTML structure. Template engine auto-escaping typically supports attributes under recommended syntax, but verify context documentation and ensure escaping is not disabled.

### 4.1. Do Not Concatenate Directly into HTML Source

~~~javascript
const displayValue = getDisplayNameFromApi();

// RISKY: building an attribute via string without context-proper encoding.
container.innerHTML = '<input value="' + displayValue + '">';
~~~

Replace with DOM APIs:

~~~javascript
const input = document.createElement("input");
input.type = "text";
input.value = getDisplayNameFromApi();
container.replaceChildren(input);
~~~

Here `input.value` is an **element property**, not string-based HTML source generation. Values containing quotes, `<`, or spaces remain plain input field data.

### 4.2. Not All Attributes Are Safe

| Attribute / Position | Why Caution Is Needed |
| --- | --- |
| `title`, `alt`, `value` | Normally text data; use proper binding/properties |
| `href`, `src`, `action`, `formaction` | **URLs**: must check scheme, destination, navigation/resource-loading permissions |
| `onclick`, `onload`, attributes starting with `on` | **Event handler JavaScript context**; never pass untrusted data here |
| `style` | **CSS context**, not just HTML attribute context |
| `srcdoc` | Contains an **HTML document** requiring separate control/sanitization |
| Attribute name constructed from input | Client could pick dangerous attributes such as event handlers |

Never pass client-supplied attribute names freely into `setAttribute`. For example, **`setAttribute("onclick", input)`** still creates a code execution point with event-handler semantics; it does **not** become safe merely by using a DOM API.

To write to a text attribute, prefer dedicated APIs/properties like `input.value`, `image.alt`, or `element.title`; for a dynamic attribute set, allowlist attribute names and handle URL/style attributes separately.

## 5. URL Context: Encoding Does Not Replace Scheme Validation

A URL has its own structure: **`scheme://host/path?query#fragment`**. HTML attribute escaping preserves quotes in HTML source, but **does not block URLs with dangerous schemes**. A URL-shaped string can still carry executable or unintended navigation semantics after the browser decodes entities and parses the URL.

### 5.1. Common Example

~~~html
<!-- Risky if userLink is unvalidated, even when attribute-escaped. -->
<a href="CLIENT URL DATA">Open link</a>
~~~

Instead of asking “was `href` HTML-escaped?”, ask:

1. May the link point only to **this application**, a trusted domain group, or any HTTPS site?
2. Which schemes are accepted: **`https:`**, or also **`http:`** per business requirements?
3. Are **relative URLs**, fragments, queries, ports, or subdomains accepted?
4. Can the client supply **`javascript:`**, **`data:`**, or unapproved schemes?
5. If opening a new tab, is **`rel="noopener noreferrer"`** required by policy and browser support?
6. If the server fetches or redirects to the URL, are **SSRF/open redirect** controls also needed?

### 5.2. Constructing URLs from Approved Components

~~~javascript
const url = new URL("/search", window.location.origin);
const searchTerm = "A & B?";

url.searchParams.set("q", searchTerm);

const anchor = document.createElement("a");
anchor.href = url.href;
anchor.textContent = "View results";
document.querySelector("#links").append(anchor);
~~~

**`URLSearchParams`** handles encoding for **query parameter values**. It prevents concatenation from turning **`&`** inside `searchTerm` into a new parameter. There is no need to call `encodeURIComponent` again before `searchParams.set`.

If building URLs from string segments is unavoidable, **`encodeURIComponent`** can encode an individual query or path segment in the right context. Never apply `encodeURIComponent` to an **entire URL**, as it will encode structural delimiters like colons and slashes.

### 5.3. Validating Client-Supplied URLs

Example policy permitting **same-origin** HTTP(S) navigation only:

~~~javascript
function approvedSameOriginHref(rawValue) {
  if (typeof rawValue !== "string" || rawValue.length > 2048) {
    return null;
  }
  try {
    const candidate = new URL(rawValue, window.location.origin);
    const schemeAllowed =
      candidate.protocol === "https:" || candidate.protocol === "http:";
    if (!schemeAllowed || candidate.origin !== window.location.origin) {
      return null;
    }
    return candidate.href;
  } catch {
    return null;
  }
}

const approved = approvedSameOriginHref(linkFromApi);
if (approved !== null) {
  const anchor = document.createElement("a");
  anchor.href = approved;
  anchor.textContent = "Read more";
  document.querySelector("#links").append(anchor);
}
~~~

In this example, the `URL` parser resolves scheme and origin. It rejects cross-origin targets even when input is a protocol-relative `//` URL. If business logic allows external URLs, design an explicit host/scheme allowlist rather than simply deleting the origin check.

**Limitation:** this is a **browser-side** URL validation example for links. Systems performing server-side redirects/fetches require their own URL, destination DNS/IP, redirect-chain, and network-boundary controls against SSRF/open redirects. Client validation does not replace server checks.

### 5.4. Caution with `href`, `src`, and `iframe`

- With **`a.href`**, the scheme can decide whether a URL executes or navigates.
- With **`img.src`**, the primary goal is typically restricting load sources, protecting referrer data, and content policy; do not assume every `src` value equals script execution.
- With **`iframe.src`** and **`form.action`**, evaluate target origin, sandbox, navigation permissions, and triggered actions.
- With **`iframe.srcdoc`**, the content is HTML and can carry active markup; apply trusted-HTML boundaries or avoid using it.

**Never apply one generic “safe URL” list to every element**: navigation links, image loads, and server-side requests have different threat models.

## 6. JavaScript Context: Avoid Injecting Data into Code

When data is placed directly into an **inline script**, two parsing layers apply:

1. The HTML parser determines the boundaries of the `<script>` tag.
2. The JavaScript engine evaluates expressions within that script region.

Escaping JavaScript quotes **does not solve** HTML parser boundaries, such as a string containing a closing script tag. Conversely, HTML-escaping does not preserve valid syntax and semantics of a JavaScript string literal.

### 6.1. Error-Prone Example

~~~html
<!-- UNSAFE if template interpolates data directly into script. -->
<script>
  const displayName = "USER VALUE CONCATENATED DIRECTLY HERE";
</script>
~~~

If a server-rendered app replaces the placeholder with user data without a **safe encoder for JavaScript inside an HTML script context**, data can break literal boundaries or affect how the HTML parser closes the script.

**Default recommendation:** avoid inserting untrusted data into JavaScript source. Keep code in separate JavaScript files, fetch data via JSON API or a safe data channel, and display it using `textContent`/appropriate properties.

### 6.2. Passing Data via a JSON API

The server returns properly formatted data, for example:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json; charset=utf-8
X-Content-Type-Options: nosniff

{"displayName":"<strong>A & B</strong>"}
~~~

On the frontend:

~~~javascript
async function showProfile() {
  const response = await fetch("/api/me/profile");
  if (!response.ok) {
    throw new Error("Profile unavailable");
  }
  const profile = await response.json();
  const name = typeof profile.displayName === "string"
    ? profile.displayName
    : "";

  document.querySelector("#profile-name").textContent = name;
}
~~~

**JSON serialization** transports structured data at the HTTP layer; **`textContent`** ensures data enters the DOM as text. If `innerHTML` is used after reading JSON, DOM XSS risk returns.

### 6.3. If Embedding JSON in HTML Is Unavoidable

Some server-rendered apps embed initial state in a script tag. Using raw **`JSON.stringify`** and concatenating straight into an inline script can collide with script-closing boundaries handled by the HTML parser. If the design requires embedding, use a **serializer safe for HTML script context**, including handling `<` so closing script sequences never appear verbatim in HTML source.

Conceptual example of JavaScript serialization before rendering through a trusted system:

~~~javascript
// Illustrates one component of protection when embedding JSON in HTML.
const serialized = JSON.stringify(initialState).replace(/</g, "\\u003c");
~~~

This converts **`<`** in JSON into a JavaScript Unicode escape, preventing literal script-closing sequences in HTML source. Still, follow the full encoder/serializer and real template engine rules, and assess other special characters, content types, and CSP. **Never treat a single-character replacement as a general security library.** Unless an inline script is genuinely required, using a JSON API with external JavaScript files is simpler.

### 6.4. Avoid String-Executing Sinks

Never pass external data into:

- **`eval(...)`**, **`new Function(...)`**;
- **`setTimeout(string, ...)`** or **`setInterval(string, ...)`**;
- HTML event handlers such as `onclick="..."`;
- Concatenating JavaScript into URL attributes or DOM sinks that interpret scripts;
- Generating JavaScript source code from data and inserting it into `<script>` tags.

If business logic needs to pick an action, use a **map of action → pre-written callback**, never letting the client submit code strings.

## 7. DOM Context: Key Data Sources and Sinks

DOM-based XSS can happen entirely on the frontend without the server reflecting any payload into HTML source.

| Common Source | Risk If Trusted by Default |
|---|---|
| `location.search`, `location.hash` | URL controlled by visitor or external link |
| `document.referrer` | Value depends on navigation source and referrer policy |
| `postMessage` `event.data` | May come from another frame/window; must verify origin and structure |
| `localStorage`/`sessionStorage` | May contain data previously written by user or other code |
| JSON API, WebSocket | Server-returned data may still contain content created by other users |
| Database data rendered to DOM | Storage origin does not make content trusted HTML |

Sinks to classify:

| Sink / API | Parses HTML/Script? | Recommendation |
|---|---|---|
| `element.textContent` | Sets text; does not parse HTML | Preferred for display data |
| `document.createTextNode` | Creates text node | Preferred when building DOM structure |
| `input.value`, `element.title` | Assigns corresponding property | Use per property semantics |
| `element.innerHTML`, `outerHTML` | Parses HTML string | Avoid with untrusted input; use trusted/sanitized HTML only when truly needed |
| `insertAdjacentHTML` | Parses HTML string | Similar to `innerHTML`; requires trusted HTML boundary |
| `iframe.srcdoc` | Parses HTML document | Restrict, sanitize properly, and configure appropriate sandbox |
| `eval`, `Function`, string timers | Interprets JavaScript string | Never pass external data |
| `anchor.href`, `location.href` | URL parsing/navigation | Validate scheme/host/origin per policy |
| `setAttribute` for event handlers | Can create handler code | Never use with untrusted data |

### Potential DOM XSS Example

~~~javascript
const banner = document.querySelector("#banner");
const message = new URLSearchParams(location.search).get("message") || "";

// RISKY: URL data enters HTML parsing sink.
banner.innerHTML = message;
~~~

Fix:

~~~javascript
const banner = document.querySelector("#banner");
const message = new URLSearchParams(location.search).get("message") || "";

banner.textContent = message;
~~~

With `postMessage`, verify **`event.origin`** and appropriate sender conditions, plus check the type of `event.data` before using it. Even a message from an allowed origin must not be treated automatically as a trusted HTML source.

## 8. When Is HTML Sanitization Needed Instead of Encoding?

Some products allow users to write rich-text posts (bold, links, lists). If everything is HTML-escaped, users see raw tag syntax and lose formatting. When rendering **an allowed subset of HTML** is genuinely required, the app needs **HTML sanitization**.

| Technique | Purpose | Example |
|---|---|---|
| **Output encoding** | Display data as text/literal in one context | `textContent` for nickname |
| **Input validation** | Check type, length, structure, and business rules | Allow only enums and domain-matched URLs |
| **HTML sanitization** | Strip/transform disallowed HTML structures while keeping safe markup | Rich-text article with `strong`/`em` tags |
| **CSP** | Restrict script/resource origins and execution as defense-in-depth | `script-src` with nonce/hash or matching policy |
| **Trusted Types** | Control where code may pass strings to supported DOM XSS sinks | `TrustedHTML` policy in supporting browsers |

### Example Rendering Restricted HTML

~~~javascript
// Conceptual example: DOMPurify must be installed and properly configured.
const untrustedRichText = getRichTextFromApi();
const sanitizedHtml = DOMPurify.sanitize(untrustedRichText);

richTextContainer.innerHTML = sanitizedHtml;
~~~

Here `innerHTML` remains an HTML sink, but the input has passed through a dedicated sanitizer. In real apps, use a **maintained library version**, configure explicit tag/attribute allowlists, and review interactions with other libraries that may mutate the DOM **after** sanitization. Never write custom regexes to strip `<script>` tags and call it safe.

If browser policy enforces Trusted Types, integrate the sanitizer with **`TrustedHTML`/policies** matching the environment's API and support level. Never simply disable Trusted Types to keep passing strings to `innerHTML`.

### Common Mistakes

- Passing **HTML-sanitized output** into a JavaScript string or CSS thinking protection transfers across contexts.
- Configuring a sanitizer too permissively, allowing event handlers or unsafe URL schemes.
- Sanitizing once on the server while a frontend widget concatenates uncontrolled HTML afterward.
- HTML-encoding rich-text content once and arbitrarily decoding it on the client.
- Treating input validation (such as length limits) as a substitute for output encoding.

## 9. Framework Auto-Escaping: Know When It Is Disabled

Modern template frameworks typically encode text or attribute positions when using standard binding syntax. However, every framework has mechanisms for **rendering raw HTML**; those mechanisms must be reviewed individually.

### 9.1. Spring MVC and Thymeleaf

Assuming `th:object` is set to the profile object on a parent element:

~~~html
<!-- Renders as text: safe choice for untrusted bio. -->
<p th:text="*{bio}">Placeholder bio</p>

<!-- Caution: th:utext can render unescaped HTML. -->
<div th:utext="*{bio}">Placeholder rich text</div>
~~~

**`th:text`** outputs escaped text; **`th:utext`** outputs unescaped text. If rich-text HTML is required, route data through a verified sanitizer before unescaped rendering. Similarly, URL attributes like `th:href` still require **URL validation**, even though the template engine escapes quotes properly.

### 9.2. React

~~~jsx
function ProfileName({ name }) {
  // Data renders as text, not HTML.
  return <span>{name}</span>;
}
~~~

Intentional HTML rendering with **`dangerouslySetInnerHTML`** requires reviewing source and sanitization:

~~~jsx
function RichText({ sanitizedHtml }) {
  // Use only with an appropriate trusted/sanitized HTML boundary.
  return <div dangerouslySetInnerHTML={{ __html: sanitizedHtml }} />;
}
~~~

In React, **do not assume every prop is text**: URLs in `href`/`src` and DOM APIs outside React rendering still need separate handling. Bypasses or direct DOM manipulation libraries can break auto-escaping assumptions.

### 9.3. Vue and DOM Libraries

~~~html
<!-- Standard text interpolation is escaped. -->
<span>{{ displayName }}</span>

<!-- v-html renders raw HTML: requires separate control. -->
<div v-html="richTextFromApi"></div>
~~~

In Vue, **`v-html`** renders HTML content; never pass unsanitized user content into it. With DOM libraries or jQuery, distinguish **`text()`** from **`html()`** according to function.

### 9.4. General Rules

- Use **standard binding syntax** and verify which contexts the framework actually auto-escapes.
- Avoid “marking safe” or bypassing sanitizers just to fix UI rendering issues.
- Control URLs and special props/attributes with dedicated policies.
- When reviewing hybrid server-rendered + SPA code, inspect both where the server returns data and where the frontend inserts it into the DOM.

## 10. CSP and Trusted Types: Defense-in-Depth Layers

**Content Security Policy (CSP)** restricts script sources, inline script usage, and certain resource types. A well-designed, monitored policy reduces the impact of many XSS vectors. However, CSP **does not make a dangerous DOM HTML sink safe in all scenarios**.

Key takeaways:

- Prefer external script files or proper **nonce/hash** mechanisms instead of allowing all inline scripts.
- Avoid adding **`unsafe-inline`** and **`unsafe-eval`** without a documented technical justification.
- Verify directives per environment and compatibility with CDNs, libraries, and iframes.
- Use **Report-Only** to observe before enforcing, while remembering Report-Only does not block behavior.
- Browsers not supporting a directive do not automatically enforce an equivalent control.

**Trusted Types**, in supporting environments, requires dangerous DOM sinks to accept typed trusted objects rather than arbitrary strings. This reduces unvalidated string flows to XSS sinks, provided policies are safe and root code is fixed rather than deploying a blanket passthrough policy.

**Priority order:** architecture avoiding dangerous sinks → context-specific encoding/validation/sanitization → CSP/Trusted Types defense-in-depth → continuous testing.

## 11. SAST Analysis: Finding Sources, Propagation, and Sinks

**SAST** locates places in code where external data may enter a dangerous sink. Read along the chain **source → propagation → sink → protection**, rather than concluding from a single keyword.

### 11.1. Indicators to Search in Repositories

| Code Type | Notable Sources | Sinks / Review Points |
|---|---|---|
| Frontend JavaScript/TypeScript | `location.search/hash`, API JSON, `localStorage`, `postMessage` | `innerHTML`, `outerHTML`, `insertAdjacentHTML`, `eval` |
| Server-side template | Request params, database fields, DTOs | Unescaped/raw rendering, inline script interpolation |
| React/Vue | Props, state, API data | `dangerouslySetInnerHTML`, `v-html`, URL props, DOM libraries |
| Spring + Thymeleaf | Model attributes, comment/profile data | `th:utext`, inline scripts, URL attributes |
| Rich-text editor | User-authored HTML | Sanitizer configuration and unescaped render points |

An `innerHTML` match **does not prove XSS** if the value comes solely from application-controlled static markup or a proper sanitizer. Conversely, observing safe `textContent` on one page does not rule out passing the same data into `innerHTML` on another page.

### 11.2. Structural Semgrep Rule Example

Illustrative rule locating operations that assign HTML strings into DOM sinks:

~~~yaml
rules:
  - id: demo.javascript.html-parsing-sink
    languages: [javascript, typescript]
    severity: WARNING
    message: >-
      HTML string assigned to DOM sink.
      Check data source and sanitizer; if only plain text
      display is needed, prefer textContent or safe DOM APIs.
    pattern-either:
      - pattern: $EL.innerHTML = $VALUE
      - pattern: $EL.outerHTML = $VALUE
      - pattern: $EL.insertAdjacentHTML(..., $VALUE)
    metadata:
      category: security
      confidence: MEDIUM
      cwe:
        - "CWE-79: Improper Neutralization of Input During Web Page Generation"
~~~

The rule **matches structurally only**; it does not prove `$VALUE` comes from a user, does not fully model sanitization, and can miss wrappers/aliases/frameworks. Before using as a CI gate, test the rule and check syntax/scope against your project's Semgrep version.

### 11.3. CodeQL and Dataflow

In JavaScript/TypeScript, XSS-related CodeQL security queries analyze dataflow paths to sinks depending on the active query pack and version. When reading reports:

1. Verify whether the **source** is genuinely externally controlled.
2. Inspect **propagation** through variables, functions, callbacks, and component props.
3. Distinguish **HTML parsing**, **JavaScript execution**, and **URL navigation** sinks.
4. Assess whether framework auto-escape, sanitization, or validation ran **before the sink and for the right context**.
5. Cross-check commits, built bundles, feature flags, and deployed URLs.

SAST may not track data completely across dynamically generated code, external libraries, or runtime configs. A pattern-matching query also differs from a taint-proving query. Reports should state limitations rather than labeling every match “exploitable”.

## 12. DAST Testing with OWASP ZAP

**DAST** observes HTML/DOM and responses from the **running application**, complementing SAST on deployment config, CSP, real client paths, and runtime error handling.

### 12.1. Preconditions and Scope

- Use only staging or owner-authorized test environments.
- Use test accounts and synthetic data; never send content impacting real users.
- Restrict host/path, methods, total requests, RPS, concurrency, and duration.
- Establish authenticated state so the scanner reaches profile, comment, or report pages.
- Prevent ZAP from following redirects to out-of-scope third-party services.
- Ensure headers/cookies/tokens are scrubbed from exported reports and HTTP history.

### 12.2. Testing with Non-Executing Markers

Example test value to inspect server response:

~~~text
<em>qa-marker-001</em> & "quoted"
~~~

If the app only needs to show a comment author's name as text, the browser should **display the literal string**. If an `em` tag is created from that input, the app is rendering **HTML instead of text**, requiring further checks on restrictions and impact. Seeing an `em` tag alone **does not prove malicious code execution**.

Test plan:

1. Submit the marker to an approved test endpoint/field.
2. Open the display page with a test account; inspect the HTML response and actual DOM.
3. Identify whether the marker sits in **text, attribute, URL, or script** context.
4. Check if the browser creates unexpected HTML nodes.
5. Verify how the framework escapes and what CSP/Trusted Types are enforced.
6. If XSS is suspected, verify using an approved, **harmless, scope-limited** method with clear evidence.
7. After remediation, re-run the same test case confirming context-safe display.

ZAP provides **passive scanning** for response signals and **active scanning** when authorized. However, never assume a default scan covers every DOM XSS or SPA flow; supplement with browser-based tests, targeted rules, and controlled manual checks as needed.

### 12.3. Signals Easily Misinterpreted

| Observed Signal | Possible Meaning | How to Verify |
|---|---|---|
| Marker containing `<` appears in response | Normal reflection or HTML parsing | Inspect position in HTML and DOM, not substring search |
| Response has `&lt;` in text context | Escaped HTML text | Inspect rendered DOM; avoid double encoding |
| URL in `href` is HTML-escaped | Attribute quoted/escaped | Inspect **scheme, origin, and click behavior** |
| Script block holds server-generated JSON | Valid or broken script boundary | Inspect serializer and script-closing sequences in source |
| CSP blocks probe execution | A mitigation layer is active | Fix root sink; never treat CSP as a replacement for encoding |
| Page returns 200 for test request | Request was processed | Does not prove presence or absence of XSS |
| Scanner sees only login page | Broken session/auth config | Reconfigure role/session before claiming coverage |

## 13. Triaging XSS Findings: Flagged Line Is Not the Whole Story

Suppose CodeQL or Semgrep reports:

~~~text
Tool        : CodeQL / Semgrep (illustrative)
Rule        : possible-dom-xss
Source      : location.search
Propagation : URLSearchParams.get("message")
Sink        : banner.innerHTML
Location    : src/ui/banner.js:24
Revision    : sample-commit
Status      : needs-review
~~~

Verification steps:

1. **Right code and deployed build?** File/line, commit, source maps/bundles, and feature flags must match.
2. **Right source?** Can an external user or link dictate the `message` parameter?
3. **Right propagation?** Do conditional branches, transforms, or sanitizers alter the data?
4. **Right sink?** Is `innerHTML` invoked at runtime, or is it dead code?
5. **Right context?** Does the browser parse it as HTML, attribute, URL, or JavaScript?
6. **Valid sanitizer?** If present, where is it applied, under what config and version?
7. **CSP/Trusted Types?** How do they defend, and do they alter impact?
8. **Reachability/impact?** Which URL/role accesses the path and what data is exposed?
9. **Safe verification:** test on staging with a marker; inspect real DOM and behavior rather than guessing from severity.
10. **Fix and retest:** replace `innerHTML` with `textContent` when plain text suffices; rerun unit/integration/SAST/DAST.

### Conclusion Categories

| Verdict | Criteria |
|---|---|
| **True positive** | Untrusted data reaches an HTML/script sink without context-appropriate protection along a reachable path |
| **False positive** | Evidence shows source is controlled or sink is context-safely protected before use; rule matched too broadly |
| **Needs information** | Missing details on sanitizer, deploy revision, permissions, or execution path |
| **Duplicate** | Multiple rules reporting the exact same source → same sink and same root cause |
| **Risk accepted** | Verified risk formally accepted by authorized owner with conditions and review expiry |

**False positive differs from “low risk”.** A flawed sink reachable only in an internal feature can still be a true positive; exposure simply affects remediation priority.

## 14. Unit Tests and Regression Testing

Tests should assert on the **final DOM** or produced structure, not merely raw HTML strings.

### 14.1. Testing DOM Text with Jest/JSDOM or Equivalent Runner

~~~javascript
function renderDisplayName(element, value) {
  element.textContent = value;
}

test("untrusted markup stays text", () => {
  const node = document.createElement("div");
  const marker = "<em>qa-marker-001</em> & quoted";

  renderDisplayName(node, marker);

  expect(node.textContent).toBe(marker);
  expect(node.querySelector("em")).toBeNull();
});
~~~

If code uses `innerHTML`, this test reveals an `em` node was created, catching the difference between text rendering and HTML rendering. The test uses only a harmless marker without executing external code.

### 14.2. Testing URL Validation

~~~javascript
test("same-origin link validator rejects unsafe or external URL", () => {
  expect(approvedSameOriginHref("javascript:void(0)")).toBeNull();
  expect(approvedSameOriginHref("https://untrusted.example.test/path")).toBeNull();
  expect(approvedSameOriginHref("/account")).toBe(
    new URL("/account", window.location.origin).href
  );
});
~~~

This test assumes **`window.location.origin`** is configured in JSDOM. Example URLs use `.test` domains and send no network requests. Beyond unit tests, still verify real browser behavior and redirect policies on deployed builds.

### 14.3. Context-Based Regression Matrix

| Context | Non-Executing Test Data | Expected |
|---|---|---|
| HTML text | String with `<`, `>`, `&`, quotes | Displays as text, creates no unintended nodes |
| HTML attribute text | Quotes and whitespace | Value stays within single attribute/property; creates no extra attributes |
| URL query | String with `&`, `?`, `#` | Remains inside **one query value** via `URLSearchParams` |
| URL `href` | Allowed relative URL, cross-origin URL, disallowed scheme | Assigns links only per policy |
| JavaScript/JSON | Data containing script-closing sequence in string | Does not break HTML/script structure when embedded; prefer JSON API |
| Rich text | Valid `strong`/`em` and disallowed markup | Sanitizer preserves only allowed markup |
| DOM `postMessage` | Wrong-origin or invalid-schema message | Rejected / never reaches sink |

Some cases require **browser integration tests** because HTML parsing, DOM, URLs, and CSP depend on real browser behavior that escape-function unit tests cannot fully replace.

## 15. CI/CD Integration

~~~mermaid
flowchart LR
    A["Pull request"] --> B["Semgrep + CodeQL: XSS sinks/taint"]
    B --> C["Unit tests: text/URL/sanitizer"]
    C --> D["Build frontend + backend"]
    D --> E["Deploy staging with synthetic data"]
    E --> F["Browser tests + authorized ZAP passive / active"]
    F --> G["Triage findings and coverage"]
    G --> H{"Policy met and verified?"}
    H -->|No| I["Fix code/tests and rerun"]
    I --> A
    H -->|Yes| J["Report, cleanup, and release gate"]
~~~

### Responsibility Split by Stage

| Step | Goal | Expected Evidence |
|---|---|---|
| SAST on PR | Find raw HTML sinks, code interpolation, or unvalidated URLs | Commit, rule ID, source/sink, analysis results |
| Unit tests | Verify text, attribute/URL handling, and sanitizer wrappers | Tests with markers, input types, clear assertions |
| Build/template review | Keep user data out of raw templates/scripts | Template diff and auto-escaping config |
| Browser integration | Inspect real DOM and data paths | Assertions verifying no unintended nodes/handlers |
| DAST/ZAP on staging | Check responses/runtime/CSP and behavior on test inputs | Scope, role, URL, secret-redacted requests/responses |
| Triage and retest | Verify real findings, fix root causes | Owner, fix, fresh SAST/DAST results |

### CI Statuses Never to Conflate

- **Completed without findings:** nothing detected in the tested portion; **not a security certification**.
- **Completed with findings:** alerts require triage/resolution per policy.
- **Incomplete authentication:** scanner could not reach role/session-protected pages.
- **Incomplete coverage:** missed routes, DOM states, browser flows, or required XSS rules.
- **Tool/build failure:** no proof the scan succeeded; must not pass.
- **Stopped for safety:** halted due to scope, load, or data impact; resolve before re-running.

For newly verified XSS findings with an untrusted data path to a dangerous sink, organizational policy may block merge/release. For pattern rules flagging `innerHTML`, separate **code needing review** from **proven vulnerabilities** to avoid excessive noise.

## 16. Case Study Exercise: One Datum, Four Contexts

An app lets users change their display name, add a personal website link, and view notices. User-entered profile data may be viewed by others.

The frontend currently uses:

~~~javascript
// A: Display name.
nameBox.innerHTML = profile.displayName;

// B: Populate input field.
const html = '<input value="' + profile.displayName + '">';
formHost.innerHTML = html;

// C: Personal link.
personalLink.href = profile.website;

// D: Notice read from URL.
const msg = new URLSearchParams(location.search).get("notice");
noticeBox.innerHTML = msg;
~~~

### Questions

1. What root risk do A and D share?
2. Which API/property fixes B without building HTML source strings?
3. Is C safe simply because it uses the `href` property?
4. If `profile.displayName` contains an `em` tag, how should it display?
5. Which tests are needed before declaring the fixes complete?

### Reference Solutions

| Pattern | Issue | Fix |
|---|---|---|
| **A** | Untrusted profile data enters HTML parsing sink | Use **`nameBox.textContent`** |
| **B** | Data concatenated into **HTML attribute source** | `createElement("input")` then assign **`input.value`** |
| **C** | URL property can still carry disallowed schemes/destinations | Validate **scheme and origin/host** per policy before assigning |
| **D** | URL input enters `innerHTML` | Use **`noticeBox.textContent`** |

For a display name containing an `em` tag, the typical requirement is **literal text display**, creating no `em` node. After remediation, run unit tests, browser DOM tests, URL scheme checks, audit other sinks consuming the same data, and rerun SAST/DAST on the deployed build.

## 17. Common Mistakes

| Mistake | Consequence | Remedy |
|---|---|---|
| “Escape once” on database save | Causes double encoding or fails in other contexts | Store appropriate raw data; encode at output for exact context |
| Using HTML escaping for inline JavaScript | Fails to protect script/HTML parser syntax | Avoid inline interpolation; use JSON APIs |
| Assigning `href` via DOM property without URL validation | Dangerous schemes/destinations remain accepted | Validate scheme, host/origin, and link purpose |
| Calling `encodeURIComponent` on full URLs | Breaks URL structure and routing | Encode individual components or use `URLSearchParams` |
| Using `innerHTML` just to display text | HTML parser interprets user data | Use `textContent`/`createTextNode` |
| Stripping dangerous tags with custom regex | Misses complex syntax/encodings | Use a maintained HTML sanitizer |
| Believing CSP eliminates all XSS | Risk persists at sinks or under relaxed configs | Fix source/sink; treat CSP as defense-in-depth |
| Believing frameworks escape everything | Misses raw HTML APIs, URL props, inline scripts | Audit escape hatches and individual contexts |
| Concluding XSS from seeing `<` in response | False positive | Check DOM, context, and actual interpretation |
| Scanning only anonymous pages | Misses stored/DOM XSS behind auth | Configure roles/sessions and browser flows |
| Running active scans on production without permission | Risks data mutation and overload | Use authorized staging, synthetic data, and rate limits |
| Suppressing findings because CSP blocks one probe | Leaves root cause unfixed | Triage risk, fix unsafe sink, and retest |

## 18. Checklist Before Closing a Finding

**Context Identification**

- [ ] Identified the data source, intermediate functions, and sink.
- [ ] Distinguished **HTML text, attribute, URL, JavaScript, and rich HTML**.
- [ ] Applied context-appropriate controls at output, not just generic validation on input.
- [ ] Avoided `innerHTML`/`eval`/event handlers when only plain text or fixed actions are needed.
- [ ] Validated URL scheme, origin/host, redirects, and link purpose.

**Fix Verification**

- [ ] Preserved framework auto-escaping and avoided unnecessary raw rendering mechanisms.
- [ ] Where rich HTML is needed, sanitizer is up to date and intentionally configured.
- [ ] CSP/Trusted Types, where present, are treated as defense-in-depth rather than a substitute for the fix.
- [ ] Added unit and browser tests covering HTML characters, quotes, URLs, and JSON markers.
- [ ] Verified actual DOM rather than comparing HTTP status codes or raw strings alone.
- [ ] Re-ran SAST and DAST on the exact commit/deployment and recorded any uncovered areas.

**Reporting and Operations**

- [ ] Documented rule ID, tool version, file/line, URL, role, evidence, and owner.
- [ ] Classified true positive, false positive, duplicate, or needs information with rationale.
- [ ] Excluded cookies, tokens, real user data, and sensitive paths from artifacts.
- [ ] Ran DAST strictly within authorized scope with rate limits and stop conditions.
- [ ] Release/closure decisions rest on verified fixes and evidence.

## Key Takeaways

**Contextual output encoding** is one of the most important boundaries for preventing XSS. HTML text must be inserted as **text**, attribute values must be **quoted/escaped for attribute context**, URLs must have **scheme and destination validated** alongside component encoding, and JavaScript must avoid interpolating input into source code. When user-authored HTML is genuinely needed, use a **dedicated sanitizer**; CSP and Trusted Types serve strictly as additional defense layers. Use **Semgrep/CodeQL** to trace source–sink paths in code, **OWASP ZAP** and browser tests to verify runtime behavior, and persist evidence, coverage, and regression tests in CI/CD.
