# Stored XSS: malicious code stored and executed when data is displayed

## Learning objectives

After this lesson, learners will be able to:

1. Explain **Stored Cross-Site Scripting (Stored XSS)**, data sources, storage locations, display points (*sinks*), and the trust boundary crossed.
2. Distinguish Stored XSS from Reflected XSS, DOM-based XSS, HTML injection, and template injection; recognize cases where multiple forms can combine.
3. Understand why a string stored safely in a database can still cause XSS when interpreted by the browser as **HTML, JavaScript, or executable content**.
4. Apply **context-aware output encoding**, DOM text APIs, and framework auto-escaping for data that only needs to be displayed as text.
5. Use **allowlist-based HTML sanitization** when the product genuinely supports rich text, while handling URL schemes, attributes, SVG, Markdown, editors, and post-sanitization processing steps.
6. Design defense in depth with CSP, Trusted Types, cookie flags, authorization, and feature restrictions without mistaking them for root-cause fixes.
7. Create tests from **data write → read back → browser render**; confirm that payloads cannot become active elements/attributes or invoke unintended code.

This lesson belongs to the **XSS and HTML injection** chapter of the **SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION** module. The module scope covers injection vulnerabilities where untrusted data is interpreted as commands, queries, or executable syntax: SQL/NoSQL, OS command, LDAP, XPath, template, XSS, and prompt injection; along with parameterization, output encoding, testing, and context-aware defense. The direct focus of this document is **Stored XSS**: untrusted input is persisted, then interpreted as executable content when another user or the submitter opens the page.

## 1. What is Stored XSS?

**Cross-Site Scripting (XSS)** is a class of vulnerabilities that allows data controlled by an untrusted party to be interpreted by a browser or web component as executable content in the application's context, rather than merely as data. **Stored XSS** occurs when that data **is saved or persists through an intermediate step**, and is subsequently displayed unsafely to one or more users.

For example, a forum with a comment feature:

1. User A submits a comment containing HTML/JavaScript syntax that the system ought to display as text.
2. The API writes the comment to the database.
3. User B opens the article page; the backend or frontend fetches the comment from the database.
4. Rendering code passes the comment into an unsafe **HTML sink**.
5. The browser interprets that portion of data as markup and may trigger unintended behavior.

~~~mermaid
flowchart LR
    A["Untrusted source: comment, profile, webhook"] --> B["Ingestion API"]
    B --> C[("Database / cache / file / queue")]
    C --> D["Read API"]
    D --> E{"Rendered in which context?"}
    E -->|Text API / proper encoding| F["Safe text"]
    E -->|Raw HTML / script sink| G["Browser parses as markup or code"]
    G --> H["Stored XSS: impact within application origin"]
~~~

The word **stored** describes the *data's path and lifecycle*: the payload does not need to appear in the URL of the affected user's page. It can reside in a database, CMS, logs, object storage, customer support system, import results, or content returned by an external service.

Not every stored HTML string is a vulnerability. A problem arises only when untrusted strings enter a **context capable of interpreting them as markup, code, or unintended behavior** without proper encoding, sanitization, or restrictions.

## 2. Distinguishing Stored XSS from adjacent issues

| Type | Where does data pass through? | Key distinction |
|---|---|---|
| **Stored XSS** | Saved/persisted then rendered on a later view | One write can affect multiple viewers |
| **Reflected XSS** | Request is reflected into the current response | Usually requires crafting a request/link delivering data to the sink |
| **DOM-based XSS** | Client-side JavaScript processes data and writes to a DOM sink | The bug lies in the DOM processing flow; the source may be stored data |
| **HTML injection** | Data becomes unintended HTML structure | Can cause UI redressing/phishing even without script execution |
| **Server-side template injection** | Data becomes template syntax on the server | The attacked interpreter is the template engine, not necessarily the browser |

These labels are **not mutually exclusive**. For example: a piece of content is stored in the database and the API returns it as JSON; client-side JavaScript calls `innerHTML` to display it. This simultaneously has **stored** (persisted source) and **DOM-based** (client-side sink) elements.

Conversely, if the API returns data containing HTML syntax yet the frontend only assigns it to `textContent`, the payload remains text and does not automatically become XSS.

## 3. Trust boundary: storing data safely does not mean it is safe to render

An application may use SQL parameter binding, an ORM, or a NoSQL query builder properly:

~~~text
User input
  -> SQL prepared statement or query builder
  -> database stores exact value
  -> API reads exact value
  -> frontend displays
~~~

**Parameter binding protects the database query syntax**; it does not perform HTML output encoding. Data can still contain characters that the HTML parser treats as markup structure when placed into an unsafe location.

Risk analysis pattern:

| Where data resides | Actual trust form | Risk when moving to the next step |
|---|---|---|
| HTTP request | User-controlled | May be stored as a string |
| Database row | Persisted user-controlled | Does not automatically become trusted just by being in the database |
| Cache or search index | Copy of data from another source | Results may be reused across multiple screens |
| JSON response | Data serialization | Does not cause XSS by itself unless rendered into an active sink |
| HTML text node | Text content | Safe when assigned via DOM text APIs or properly encoded |
| HTML attribute/URL | Context with its own syntax and policy | Requires fixed attribute name, encoding, and URL validation |
| HTML markup / script | Browser may interpret behavior | Must avoid raw HTML; if markup is needed, sanitize properly |

**Security invariant:** data from an untrusted source must remain *data* **each time it is output or re-interpreted**.

## 4. Commonly overlooked Stored XSS sources

Stored XSS does not only appear in public comments. A system has many write and display paths:

- **User profiles:** display name, bio, company name, job title, address, signature.
- **Community content:** comments, reviews, posts, messages, questions, answers.
- **CMS and rich-text editors:** HTML, Markdown, embedded content, images, tables, links.
- **Filenames and metadata:** filename, title, EXIF description, folder name, imported documents.
- **Business data:** order description, contract notes, report titles, product options.
- **Logs and admin pages:** HTTP headers, user-agent, URL, error messages, audit events.
- **Third-party integrations:** webhooks, CRM, support tickets, email imports, RSS, CSV, data syncs.
- **AI-generated content:** responses, summaries, citations, information pulled from users' web/files.
- **Drafts and caches:** may be displayed to multiple people even if the initial input form is used by one person.

An **admin** page is not safe just because the submitter and viewer have different roles. Log data created by an untrusted request may be viewed by an admin; that increases the impact if the log page renders raw HTML.

A payload can also bypass controls on a secondary display path. For example, content is properly encoded on the article page yet rendered as raw HTML in an email preview, dashboard, mobile WebView, or search results.

## 5. End-to-end bug example: a comment stored and displayed back

Suppose an application receives a comment as JSON:

~~~json
{
  "postId": "post-42",
  "body": "Very helpful article!"
}
~~~

Example test payload containing markup and an event handler **for isolated test environments only**:

~~~html
<img src="missing-image" onerror="console.log('stored-xss-probe')">
~~~

This is an example illustrating **data capable of becoming active HTML**, without needing information-stealing code or destructive effects to understand the issue.

The backend writing the comment can be completely safe against SQL injection:

~~~javascript
// Illustrative model: values are passed separately to the SQL driver.
await db.query(
  "INSERT INTO comments (post_id, author_id, body) VALUES ($1, $2, $3)",
  [postId, auth.userId, validatedBody]
);
~~~

Then the API returns data:

~~~json
{
  "id": "comment-17",
  "body": "<img src=\"missing-image\" onerror=\"console.log('stored-xss-probe')\">"
}
~~~

The frontend makes an error:

~~~javascript
// WRONG: comment.body is parsed by the browser as HTML.
const container = document.getElementById("comments");
container.innerHTML += comment.body;
~~~

If the browser is allowed to execute inline event handlers, the newly created image element can trigger the handler when the image fails to load. If CSP blocks inline handlers, that specific behavior may be blocked, yet **raw HTML injection still exists**; testing must verify both the DOM and the CSP policy, not just whether one payload runs.

### Proper fix for plain-text comments

~~~javascript
const container = document.getElementById("comments");
const paragraph = document.createElement("p");
paragraph.className = "comment-text";

// RIGHT: data is text, does not go through the HTML parser.
paragraph.textContent = comment.body;
container.appendChild(paragraph);
~~~

The browser displays the exact `<img ...>` string as text. If the comment has multiple lines, use CSS:

~~~css
.comment-text {
  white-space: pre-wrap;
  overflow-wrap: anywhere;
}
~~~

`white-space: pre-wrap` preserves line breaks when displaying text; there is no need to turn newlines into `<br>` tags by concatenating HTML.

### Two other flaws in the illustrative code

Beyond XSS, the code must validate `postId` and comment posting permission; `authorId` must come from the authenticated session, not from the request body. **Authorization** and **output safety** are two independent defense layers, both necessary.

## 6. How does Stored XSS cause impact when executed by the browser?

When untrusted content becomes script or active markup within the application's origin, impacts can include:

1. Reading or modifying parts of the DOM accessible to scripts, creating fake UI, and performing actions within the page's capabilities.
2. Sending requests to the backend using the viewer's current session, within cookie, CORS, CSP, and server-control limits; may alter state if endpoints lack proper authorization checks.
3. Reading data already rendered on the page or API responses that same-origin scripts can invoke and read.
4. Exfiltrating data outward if network/CSP policies and other mechanisms allow; do not assume every payload can exfiltrate.
5. Altering links, forms, UI, or communication content to deceive users.
6. Causing repeated impact across many users or higher-privileged users viewing the same stored record.

**`HttpOnly` cookies do not make XSS harmless.** They prevent JavaScript from directly reading the flagged cookie, yet script running in the origin can still perform actions using the user's session permissions, depending on APIs and other defenses.

Similarly, `SameSite`, CSRF tokens, multi-factor authentication, CSP, and backend authorization are layers that mitigate impact or control actions. They **do not replace handling XSS at the output**.

## 7. Output encoding: “escape” in the right place, not arbitrary character replacement

When user content only needs to be displayed as text, the priority defense is **context-aware output encoding**. The same data string may be inserted into multiple contexts:

| Context | Example display position | Defense method |
|---|---|---|
| HTML text | Between `<p>` and `</p>` | HTML text encoding or `textContent` |
| HTML attribute | `title="..."`, `alt="..."` | Attribute encoding + always quote + fixed attribute name |
| URL attribute | `href="..."`, `src="..."` | Validate URL scheme/destination + attribute-safe insertion |
| JavaScript string in HTML | Value embedded in `<script>` | Avoid inline JS; use HTML-context-safe JSON serialization |
| CSS/style | `style="..."`, stylesheet | Avoid raw CSS; pick from allowlisted class/value |
| Rich HTML fragment | WYSIWYG, Markdown supporting HTML | Allowlist-based HTML sanitizer at the appropriate sink |
| DOM text | `element.textContent` | Text API, no manual HTML escaping needed |

**There is no single `escapeEverything()` function safe for every context.** HTML text encoding does not protect URL schemes like `javascript:`; URL encoding does not substitute for HTML attribute encoding; JavaScript string escaping does not ensure safety while content still passes through the HTML parser.

### Example server-side HTML text encoding

In Node.js, a proper HTML encoder can turn special characters into entities when inserted into HTML text. Below is a minimal illustrative function **for HTML text context only**:

~~~javascript
function encodeHtmlText(value) {
  return String(value)
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;");
}

const safeText = encodeHtmlText(comment.body);
const fragment = "<p>" + safeText + "</p>";
~~~

This function **must not be used for HTML attributes, JavaScript, CSS, or URLs**. In production applications, prefer the encoding/escaping utilities of a maintained template framework and safe DOM APIs. Do not write a multi-context escaping utility yourself and assume it covers every parser.

## 8. DOM APIs to avoid with untrusted data

| API or pattern | Issue |
|---|---|
| `element.innerHTML = raw` | Passes raw string into the HTML parser |
| `element.outerHTML = raw` | Replaces element with parsed markup |
| `element.insertAdjacentHTML(..., raw)` | Parses HTML string into nodes |
| `document.write(raw)` | Writes markup into document parsing context |
| `DOMParser.parseFromString(raw, "text/html")` | Creates DOM from markup; no sanitization included |
| `Range.createContextualFragment(raw)` | Converts string into document fragment containing markup |
| Framework escape bypasses like `dangerouslySetInnerHTML` | Explicitly bypasses default escaping path |

This list identifies **sinks that must be controlled**, not that every call is always exploitable. They are valid when the source is approved HTML and the corresponding sanitization/protection pipeline has been verified.

### APIs to prefer for plain-text data

~~~javascript
// DOM text node:
node.textContent = untrustedText;

// Explicit text node:
node.appendChild(document.createTextNode(untrustedText));

// Input value:
input.value = untrustedText;

// Fixed-name attribute, not an event handler:
image.alt = untrustedText;
image.title = untrustedText;
~~~

`setAttribute("title", rawText)` normally places data into a fixed-name attribute; however, **do not apply this rule** to `onload`, `onclick`, `srcdoc`, dangerous URL schemes, or client-chosen attribute names. API safety also depends on **which attribute** is assigned.

## 9. Attribute context: quoting, attribute name allowlisting, and URL checks

Unsafe server-side HTML string example:

~~~javascript
// WRONG: user display name is in an unquoted/unencoded attribute.
const html = "<input value=" + profile.displayName + ">";
~~~

Even when quotes wrap the value, code must use an encoder **designed for HTML attributes**; if the string contains the same quote type as the attribute delimiter without encoding, the tag structure can be altered.

Safer client-side design:

~~~javascript
const input = document.createElement("input");
input.type = "text";
input.value = profile.displayName;

const img = document.createElement("img");
img.alt = profile.displayName;
~~~

Do not let users choose attribute names for `setAttribute(userKey, userValue)` without an allowlist. Many attribute names carry semantics that trigger behavior or access resources.

### Unsafe URLs despite attribute encoding

Suppose the app renders a user-provided link:

~~~html
<a href="UNTRUSTED_URL">View profile</a>
~~~

Merely HTML-encoding quotes does not stop a URL with a disallowed scheme; the browser still processes the URL according to its own semantics. Define a policy, for example allowing only HTTPS URLs to approved hosts:

~~~javascript
const APPROVED_HOSTS = new Set([
  "docs.example.com",
  "help.example.com"
]);

function approvedLink(rawUrl) {
  if (typeof rawUrl !== "string" || rawUrl.length > 2048) {
    throw new Error("Invalid URL");
  }

  let url;
  try {
    url = new URL(rawUrl);
  } catch {
    throw new Error("Invalid URL");
  }

  if (url.protocol !== "https:" ||
      !APPROVED_HOSTS.has(url.hostname)) {
    throw new Error("URL not allowed");
  }
  return url.href;
}

const anchor = document.createElement("a");
anchor.textContent = profile.linkLabel;
anchor.href = approvedLink(profile.linkUrl);
anchor.rel = "noopener noreferrer";
~~~

In this example, `example.com` is an illustrative host to be replaced with actual permitted domains. If the product allows any external HTTPS link, the policy may differ; what matters is **deliberate URL validation**, not treating every encoded string as safe. Check redirects, permissions, and resources if the application or proxy fetches the URL server-side.

## 10. JavaScript, JSON, and data embedded in scripts

A common mistake is using templates to embed input directly into JavaScript:

~~~html
<script>
  // WRONG if userName is not handled for the exact context.
  const userName = 'USER_INPUT_HERE';
</script>
~~~

The HTML parser analyzes script content in the document before the JavaScript engine runs; HTML comment/script terminators and JavaScript string quoting create **multiple grammar layers**. One cannot merely call an HTML text encoder and insert into JavaScript source.

### Preferred approach: pass data via API/DOM

~~~javascript
// Endpoint returns application/json with a schema-validated structure.
const response = await fetch("/api/profile", {
  credentials: "same-origin"
});
if (!response.ok) throw new Error("Cannot load profile");

const profile = await response.json();
document.getElementById("display-name").textContent =
  profile.displayName;
~~~

A JSON response does not clean data by itself. Safety here comes from **never treating JSON fields as code or HTML**; they are passed into `textContent`.

### When JSON must be embedded in server-rendered HTML

Do not concatenate raw JSON into a script element and assume JSON serialization is safe enough. Browsers still follow HTML parsing rules, where `<` and script-closing sequences matter. Use the serialization mechanism provided by the framework specifically for **JSON in an HTML/script context**, tested with `<`, `>`, `&`, and required escapes.

A convenient alternative is placing JSON in a separate response, or structuring hydration data handled by the framework with an approved serializer. Do not build JavaScript statements via string interpolation from user data.

## 11. Stored XSS via Markdown: Markdown is not automatically safe

Markdown is often used to allow simple formatted content. However, support for raw HTML, links, images, extension syntax, and plugins varies across converters.

~~~text
User-submitted Markdown content
   |
   v
Markdown renderer
   |
   v
HTML string
   |
   v
HTML sanitizer / DOM policy
   |
   v
Rendered page
~~~

Easily overlooked points:

- Some Markdown parsers allow raw HTML by default or via options.
- Link destinations may contain schemes the product does not want to allow.
- Markdown extensions may support HTML attributes or embedded syntax.
- Autolink/linkify running **after** sanitization can generate new uncontrolled HTML.
- Highlighting, syntax plugins, preview renderers, and email exporters can create separate display paths.
- Browser rendering and server rendering may use two different parsers or policies.

**Priority:** disable raw HTML in Markdown if unneeded. If the product needs rendered HTML, sanitize the **HTML output with an appropriate library** and ensure no subsequent step invalidates its safety.

## 12. Rich text: when textContent alone cannot suffice

A WYSIWYG editor may need to allow:

- Paragraphs, headings, and line breaks.
- Bold, italic, emphasis, lists.
- Safe links.
- Possibly tables or images from managed sources.

Rendering everything as text strips formatting. **HTML sanitization** is a solution for *permitted formatted HTML fragments*, provided the policy is tightly designed:

1. Allow only elements suited to the product.
2. Allow only required attributes; strip event handlers and out-of-contract features.
3. Validate URL protocols and destinations.
4. Handle namespaces, encodings, nesting, DOM parsing, and HTML parser variants.
5. Do not trust HTML produced by an editor simply because the editor has a limited toolbar; attackers can call the API directly.
6. Sanitize at the **appropriate storage/output boundary**, accounting for different render paths, parser versions, and policy upgrades.

**A sanitizer is not a DIY regex filter.** HTML is a language with complex parsing and error recovery; using string-replacement patterns easily misses nested tags, attribute quoting, entities, and namespaces.

## 13. Using a maintained sanitization library

Illustrative example with **DOMPurify** in a browser environment; assumes the project has installed, pinned, and updated a trusted library version:

~~~javascript
import DOMPurify from "dompurify";

function renderRichText(target, untrustedHtml) {
  if (typeof untrustedHtml !== "string") {
    throw new TypeError("Invalid rich text");
  }

  const sanitized = DOMPurify.sanitize(untrustedHtml, {
    ALLOWED_TAGS: [
      "p", "br", "strong", "em", "ul", "ol", "li", "a"
    ],
    ALLOWED_ATTR: ["href", "title"]
  });

  // Only assign HTML sanitized under a reviewed policy.
  target.innerHTML = sanitized;
}
~~~

This is an **example of library usage**, not a complete policy for every application. Check the DOMPurify documentation and version to understand exact URL scheme, attribute, parser, and runtime behavior. If the app needs to block hosts or restrict outbound links, **add a URL check per your own policy**; `ALLOWED_ATTR` only lists attribute names and does not replace all URL rules.

### Conditions for sanitization to be effective

- Run the sanitizer on the **final HTML intended for rendering**, with a supported DOM/parser and policy.
- If rendering on the server, use a **DOM implementation/adapter supported and kept up to date by the library**, without assuming merely installing one package suffices.
- Do not modify, concatenate raw HTML, or pass content back through an untrusted parser **after sanitization**.
- Inspect editor/Markdown modes involving SVG, MathML, `iframe`, `srcdoc`, `style`, `data:` URLs, or embed markup.
- Ensure link schemes and image sources match policy; do not arbitrarily accept event attributes.
- Do not mark a string as trusted HTML from a controller/API just because it passed through a sanitizer during a previous save; policies and usage paths may have changed.

For fields that only need plain text such as title or username, **do not use `innerHTML` only to rely on a sanitizer afterward**. `textContent` is simpler and stronger.

## 14. Dangers when HTML is processed multiple times

HTML parsing is not merely converting `<tag>` strings into elements. Browsers perform error recovery, decode entities, and process SVG/MathML namespaces. A string filtered by one parser and rebuilt by another in the browser can produce an unintended DOM structure.

A bug class to know is **mutation-based XSS (mXSS)**: content can change shape across DOM parse/serialize passes, causing the result after a processing step to differ from the structure checked earlier. This is why you must not use regex, incompatible HTML parsers, or simple string replacements as a sanitizer.

### Processing path to review

~~~text
User-submitted raw HTML
  -> parse to DOM
  -> sanitize
  -> serialize to HTML
  -> Markdown/linkify/syntax highlight
  -> innerHTML / template / iframe
~~~

Even if the sanitizer at step three works properly, a plugin running at step five can **generate additional HTML** that has not passed the policy. You must know all transformations occurring after sanitization, or order the pipeline so the **final markup** is sanitized right before entering the HTML sink.

Points to confirm when designing a sanitizer:

1. Does the browser/DOM parser supported by the library behave identically to the target environment?
2. Are SVG/MathML, `foreignObject`, `iframe`, `srcdoc` intentionally supported or excluded?
3. Do any custom hooks/plugins automatically add attributes or tags after sanitization?
4. Is there any HTML entity decoding, URL decoding, or secondary Markdown conversion after processing?
5. Is sanitized content concatenated with raw HTML in the same `innerHTML`?
6. Are the sanitization library and DOM implementation guaranteed to be updated when new vulnerabilities appear?

## 15. Sanitize on save or on display?

This is a design decision depending on the data and usage contexts.

### Plain-text data

**Prefer storing data as text**, validating type/length/format/authorization on receipt, and encoding or using text APIs per the **specific display context**. If HTML-encoded on save:

- The same value may need to be used in JSON, PDF, plain-text email, SQL, and HTML attributes.
- **Double encoding** can happen when templates autoescape again (`&lt;` becomes `&amp;lt;`).
- Another developer might decode it to “fix display,” creating a new unsafe path.
- You can lose original data, breaking search and business processing.

Do not rely on “already escaped in the database” to skip output escaping.

### Rich HTML data

For data the product truly treats as an HTML fragment, you can sanitize on ingestion **to reject disallowed content early**, store a canonical version per policy, and also apply protection at the **render path/HTML sink** as needed. Maintain provenance, sanitizer/policy version, a migration plan, and tests when policies change.

The key point is not a slogan like “only sanitize on save” or “only sanitize on display,” but rather:

> **Every place that passes untrusted content into an HTML-capable sink must ensure the content meets the right policy for that sink.**

An HTML snippet sanitized for a **comment body** is not automatically safe when concatenated into an **attribute**, **script**, **style**, **URL**, or **email template**. Those contexts require separate controls.

## 16. What frameworks protect by default and where they are bypassed

Most frameworks have default escaping for **dynamic text in templates**, yet all provide APIs to render raw HTML when business logic requires it. Those escape-bypass APIs require special review.

| Framework / engine | Safe direction for text | API to watch |
|---|---|---|
| React | JSX text expression `{comment.body}` | `dangerouslySetInnerHTML` |
| Vue | Interpolation `{{ comment.body }}` | `v-html` |
| Angular | Interpolation and DOM binding handled contextually by framework | `[innerHTML]` requires understanding sanitization; `bypassSecurityTrustHtml` disables it |
| Svelte | Default text interpolation | `{@html ...}` |
| Thymeleaf | `th:text` | `th:utext` |
| Django templates | Autoescaping when configured enabled | `safe`, `mark_safe` |
| Jinja2 | Autoescape enabled for HTML templates | `safe`, using renderer with autoescape disabled |
| EJS | `<%= expression %>` HTML-escapes | `<%- expression %>` raw output |
| Handlebars | Double braces `{{value}}` | Triple braces `{{{value}}}` |

Features and escape rules can vary by framework version/context. **Do not treat this table as proof that any binding in a framework is safe:** URLs, styles, properties/attributes, and manual DOM manipulation still require separate inspection.

### React: safe text vs raw HTML

~~~jsx
// RIGHT for plain-text comments:
function Comment({ comment }) {
  return <p className="comment-text">{comment.body}</p>;
}

// RISKY if comment.body is not sanitized per policy:
function RawComment({ comment }) {
  return (
    <div dangerouslySetInnerHTML={{ __html: comment.body }} />
  );
}
~~~

React normally escapes text interpolations to avoid turning data into markup in the first case. `dangerouslySetInnerHTML` is a raw HTML rendering path; the API name intentionally reminds developers that data must be trusted at the **HTML fragment policy** level.

### Vue: interpolation differs from v-html

~~~html
<!-- RIGHT for text -->
<p>{{ comment.body }}</p>

<!-- NEEDS sanitization if comment.body is rich text -->
<div v-html="comment.body"></div>
~~~

Normal Vue interpolation renders data as text. `v-html` puts data into the element's HTML content, opening XSS surface if the source is uncontrolled.

### Angular: understand security contexts

Angular has context-aware sanitization for certain bindings like HTML, and template interpolation is handled differently from raw DOM APIs. However, calling `DomSanitizer.bypassSecurityTrustHtml` explicitly **marks content as trusted to skip corresponding sanitization**; do not use it with untrusted HTML.

Do not assume `[innerHTML]` and `textContent` mean the same thing. Angular generally sanitizes HTML bindings per the framework's policy, yet when a product requires rich text, you still must define tag/attribute policies, URLs, allowed display data, and handle bypasses marked trusted.

### Thymeleaf: th:text and th:utext

~~~html
<!-- RIGHT for text: Thymeleaf escapes HTML on render -->
<p th:text="${comment.body}">Fallback text</p>

<!-- ONLY when fragment has been sanitized per HTML policy -->
<div th:utext="${comment.safeRichHtml}">Fallback</div>
~~~

`th:text` outputs escaped text; `th:utext` is unescaped text, which makes the browser interpret markup. For plain text, do not use `th:utext`.

### Express + EJS

~~~ejs
<!-- RIGHT for HTML text -->
<p><%= comment.body %></p>

<!-- ONLY use when content is properly sanitized HTML -->
<div><%- comment.safeRichHtml %></div>
~~~

If the template is placed in an attribute, JavaScript, or URL context, apply the corresponding rules instead of assuming “text escaping” solves everything.

## 17. Spring Boot + Thymeleaf: Stored XSS example across application flow

Suppose an API saves a comment:

~~~java
// Service illustration: schema validation + authorization occur before saving.
public Comment createComment(
        AuthContext auth,
        String postId,
        String body) {

    if (body == null || body.length() > 5000) {
        throw new IllegalArgumentException("Invalid comment body");
    }

    postAccess.requireCanComment(auth, postId);

    Comment comment = new Comment();
    comment.setPostId(postId);
    comment.setAuthorId(auth.userId());
    comment.setBody(body); // Store plain text verbatim.

    return commentRepository.save(comment);
}
~~~

`AuthContext`, `Comment`, `postAccess`, and `commentRepository` are hypothetical components that must be implemented per business logic. Using an ORM avoids manual SQL concatenation but **is not an HTML encoding control**.

When rendered via Thymeleaf:

~~~html
<section>
  <article th:each="comment : ${comments}">
    <p th:text="${comment.body}">Comment content</p>
  </article>
</section>
~~~

This is an appropriate choice if `body` is defined as plain text. Strings looking like HTML tags are escaped in HTML output. For client-side JavaScript reading comments via JSON, `textContent` or an equivalent mechanism is still required.

### Secondary paths must not be overlooked

Even when the server-side HTML page is safe, an admin page might do:

~~~javascript
// WRONG: another display path bypasses escaping.
adminPreview.innerHTML = comment.body;
~~~

Stored XSS can appear on a **secondary display path** of the same record. Check every place the `body` field is used, not only the public page template.

## 18. HTML injection without JavaScript still has impact

Content rendered as raw HTML can cause **spoofed UI**, obscure buttons, alter prompt text, create forms/requests for information, or add navigation links to unintended destinations, even when CSP blocks inline scripts.

Example:

~~~html
<div class="notice">
  Please review the information in your account.
</div>
~~~

If an attacker is allowed to insert raw markup into a notice displayed as system content, viewers can misinterpret the **origin/authority** of the message. This is HTML injection and can lead to phishing or UI redressing even without code execution.

Therefore, sanitization policies must consider **UI semantics**, not only stripping `<script>`. For instance, forms, iframes, styles that overlay UI, elements carrying privileged visual styling, or attributes altering navigation may all be inappropriate in a comment.

## 19. SVG, MathML, file uploads, and embedded content

Formats like SVG are XML/markup capable of much more than a static raster image. If a user uploads an SVG and the application serves it in a way the browser can interpret as a document within the primary origin, the risk differs from rendering a normal PNG image.

Design should consider:

1. **Which formats to allow?** If only avatars are needed, prefer PNG/JPEG/WebP or use safe image transcoding/re-encoding.
2. **Serving origin:** user-uploaded resources potentially containing active content should be served from an appropriately isolated origin, not by default on the main application origin.
3. **MIME and headers:** return accurate `Content-Type`, `X-Content-Type-Options: nosniff` where appropriate; for files not meant to be rendered as web content, consider `Content-Disposition: attachment`.
4. **Iframe/embed:** use sandbox policies, origin isolation, and embed source allowlists when features require them.
5. **Sanitizer:** do not assume a simple HTML sanitizer is safe for all SVG/MathML content, namespaces, or `foreignObject`.
6. **File metadata:** filenames, captions, and image descriptions can also contain strings needing output encoding.

`<img src="...">` loads an image source and does not carry the same semantics as inserting raw SVG markup directly into the DOM or navigating to an SVG document. However, upload security, content sniffing, and browser variations still need product-level controls.

### Iframe containing untrusted rich content

If rendering user-supplied HTML documents is mandatory, running them inside an iframe with an **isolated origin** and a **restrictive sandbox policy** can reduce impact. Do not casually combine `allow-scripts` and `allow-same-origin` and assume the iframe acts as a strong same-origin sandbox; actual isolation depends on how the document is served and which flags are enabled.

This is an **additional defense** for active content, not a substitute for checking origin, permissions, sanitization, and link/navigation policies.

## 20. Content Security Policy (CSP): defense in depth

**Content Security Policy (CSP)** is a browser policy distributed by the server, typically via an HTTP header, to restrict script sources and other loading/execution capabilities. A tightly designed CSP can mitigate the impact of many forms of XSS, yet **does not fix the root cause of raw HTML rendering**.

Illustrative policy skeleton for an application whose scripts carry a random per-response nonce:

~~~http
Content-Security-Policy: script-src 'nonce-RANDOM_PER_RESPONSE' 'strict-dynamic'; object-src 'none'; base-uri 'none'
~~~

The string `RANDOM_PER_RESPONSE` is a **teaching placeholder**, not a nonce to use verbatim. In practice, nonces must be unpredictable, unique per response, and inserted accurately onto legitimate scripts. Directives must be tailored to the application, browser support, and compatibility; `default-src`, `connect-src`, `img-src`, `style-src`, `frame-ancestors`, `form-action`, and other policies may be needed.

### What CSP does not replace

- CSP cannot be used as an excuse to insert raw HTML from comments.
- Even when inline scripts are blocked, HTML injection/UI spoofing can still occur.
- A misconfigured or overly broad CSP—such as allowing arbitrary inline scripts—can undermine effectiveness.
- Some XSS flows can leverage scripts/features permitted by the application; review both code and CSP.
- `Content-Security-Policy-Report-Only` observes violations but **does not block behavior**.
- CSP reports are useful for monitoring, not as the sole test method.

Prioritize fixing at the **sink** (encoding, safe DOM APIs, policy-compliant sanitization), then use CSP to limit impact when undetected bugs remain.

## 21. Trusted Types: reducing arbitrary strings passed to HTML sinks

**Trusted Types** is a browser mechanism designed to restrict certain DOM injection sinks. When supported and enforced via policy, an application can require sinks like `innerHTML` to accept **trusted** values produced by a defined policy rather than arbitrary strings.

Example directive:

~~~http
Content-Security-Policy: require-trusted-types-for 'script'
~~~

Do not assume this directive is supported identically across all browsers or automatically eliminates every type of XSS. Evaluate compatibility and the scope of sinks the browser enforces. Defining a **Trusted Types policy that returns raw HTML unchanged** merely renames the risk without sanitizing anything.

Proper design:

~~~text
Untrusted rich HTML
  -> sanitizer with reviewed policy
  -> TrustedHTML via proper Trusted Types policy
  -> allowed sink
~~~

When adopting with frameworks/sanitizers, consult integration guides and matching versions; avoid writing a permissive policy just to “silence errors” when enabling enforcement. For plain-text data, `textContent` remains the priority solution and does not need trusted HTML.

## 22. Cookie security, CSRF, and access control do not replace XSS prevention

Stored XSS is often underestimated with the claim: “The cookie has `HttpOnly`, so it isn't serious.” Distinguish carefully:

| Control | What does it protect? | Limitation against Stored XSS |
|---|---|---|
| `HttpOnly` cookie | Prevents JavaScript from directly reading that cookie | Script can still interact with the page and certain APIs under session permissions |
| `Secure` cookie | Sends cookie only over appropriate secure connections | Does not prevent DOM script execution |
| `SameSite` cookie | Reduces certain cross-site requests | Script already running in the application's origin is not automatically blocked |
| CSRF token | Reduces forged requests from other origins | XSS within the origin can affect request flows depending on design |
| Backend authorization | Blocks out-of-scope actions/resources for the viewer | Does not stop code from running under the viewer's own permissions |
| CSP/Trusted Types | Reduces active HTML/DOM injection capability | Does not replace handling data at output |
| Output encoding/sanitization | Prevents data from becoming markup/code | Must be applied **matching context and sink** |

A secure design must **prevent XSS directly** and **limit blast radius** when mistakes occur. Especially for administrator UIs, customer support staff, or accounts with broad data access, inspect both the content they can view and the action APIs the browser can invoke.

## 23. Multi-tenant, authorization, and admin display paths

A multi-tenant system may allow user A to store a note viewed by user B in the same tenant. If data is rendered as raw HTML on an admin dashboard, XSS can impact users with higher privileges than the data author.

Verify simultaneously:

1. **Who can write content?** Authors, partners, email senders, webhooks, file imports, and users with edit permissions.
2. **Who can read?** Owners, tenant users, support teams, administrators, operations staff.
3. **Which screens does content pass through?** User pages, admin pages, previews, search, exports, notifications, emails, WebViews.
4. **Which sinks do those screens use?** Text interpolation, raw HTML, attributes, URLs, scripts, Markdown renderers.
5. **Are there sensitive APIs in the origin?** E.g., permission configuration, data export, or account actions.

Stored XSS can have amplified impact if a low-privilege user creates data regularly opened by high-privilege users. Thus, a **non-public** record can still be a high-risk vector in an operations dashboard.

### Authorization remains mandatory

~~~text
CanCreateComment(user, post)
CanReadComment(viewer, comment)
SafeRender(comment.body, HTML_TEXT_CONTEXT)
~~~

These three decisions are independent. Output encoding does not grant permission to read comments. Authorization does not stop an authorized-to-read comment from becoming code in the browser. Every tenant/resource scope must be verified by the backend, not trusted from a self-declared `tenantId` in the request.

## 24. Stored XSS test matrix

| Case | Input source or display path | Expected |
|---|---|---|
| Normal comment | Plain text | Displays exact content |
| Less-than/greater-than | `<b>hello</b>` in plain text | Displays as text, creates no `b` element |
| HTML with event handler | `img` string with `onerror` | No executable handler appears in DOM |
| Script-like string | `<script>...</script>` in text | No script element created from data |
| Double quotes | Display name containing `"` | Does not break HTML attribute structure |
| Single quotes | Display name containing `'` | Does not alter JavaScript/HTML context |
| Entity encoded | `&lt;img...&gt;` | Not decoded and parsed into unintended markup |
| Unicode/HTML entities | Content with escapes and Unicode chars | Consistent decoding/rendering |
| Unapproved URL scheme | `href` from user content | Scheme blocked or link not created |
| Valid link | HTTPS to approved destination | Renders link with validated URL |
| Markdown raw HTML | User submits HTML in Markdown | Disabled or sanitized per policy |
| Markdown plugin/linkify | Tool generates HTML after renderer | Final markup still passes policy |
| Valid rich text tags | `<strong>`, `<em>`, `<p>` | Allowed formatting preserved |
| Event attributes in rich text | `onload`, `onerror` | Stripped |
| SVG/MathML | Special-namespace markup | Blocked or handled under reviewed policy |
| `iframe`/`srcdoc` | Embedded content | Not implicitly permitted outside policy |
| DOM clobbering | HTML with sensitive `id`/`name` | Does not alter DOM-dependent API/logic |
| Admin dashboard | User notes viewed by admin | Creates no active markup/script |
| Search preview | Summary from database/index | Encoded properly on results page |
| JSON API → DOM | Client receives JSON and renders | Uses `textContent`, not raw `innerHTML` |
| Email/report preview | Data fetched back from database | Rendered under channel-appropriate policy |
| File metadata | Untrusted filename/description | Does not become HTML |
| SVG upload | User file served back | Content type, origin, attachment/sandbox match policy |
| CSP blocks handler | Inline event does not execute | Still assert DOM contains no unsafe HTML |
| Two tenants | Same record ID across scopes | Cannot view unauthorized data and renders safely |
| Sanitizer version change | Legacy content saved under old version | Regression and migration policy tests |
| Oversized input | Many HTML nodes/nested content | Length/complexity limits enforced |

**Important:** a test checking “JavaScript did not execute” can **false-pass** because CSP or browser behavior temporarily blocked one payload form while the application still renders raw HTML. Assert both **DOM structure** and **absence of unintended behavior**.

## 25. Unit test: textContent keeps HTML strings as data

JavaScript example in a DOM/browser environment; the test snippet can run in a frontend test setup with `document` and a suitable assertion framework.

~~~javascript
function renderComment(container, body) {
  if (typeof body !== "string") {
    throw new TypeError("Comment body must be a string");
  }

  const paragraph = document.createElement("p");
  paragraph.className = "comment-text";
  paragraph.textContent = body;
  container.replaceChildren(paragraph);
}

function assertSafePlainTextRendering() {
  const container = document.createElement("div");
  const payload =
    '<img src="missing-image" onerror="console.log(1)">';

  renderComment(container, payload);

  const paragraph = container.querySelector(".comment-text");
  if (!paragraph || paragraph.textContent !== payload) {
    throw new Error("Plain text content was not preserved");
  }
  if (container.querySelector("img") !== null) {
    throw new Error("Data was parsed as an HTML element");
  }
  if (container.querySelector("[onerror]") !== null) {
    throw new Error("An event-handler attribute appeared");
  }
}
~~~

This test focuses on the **DOM contract**: no `img` element is created from the data string. It does not need to trigger harmful behavior. You can move `renderComment` into application source and write DOM unit tests in Jest/Vitest with a configured DOM environment.

### Testing with a pure function without DOM

If the backend uses an HTML text encoder, it can be unit tested:

~~~javascript
import test from "node:test";
import assert from "node:assert/strict";

test("HTML text encoder escapes markup boundaries", () => {
  const raw = '<b title="x">A&B</b>';
  const encoded = encodeHtmlText(raw);

  assert.equal(
    encoded,
    '&lt;b title="x"&gt;A&amp;B&lt;/b&gt;'
  );
});

test("ordinary text is preserved", () => {
  assert.equal(encodeHtmlText("Hello"), "Hello");
});
~~~

Here `encodeHtmlText` is the function from section 7, which must be imported/declared in the same test module. **Do not use this function as an HTML sanitizer** or encoder for attribute/script contexts.

## 26. Integration test: write data, reload page, and inspect in browser

Stored XSS is characterized by a **persisted payload read back by another route**. A test that merely renders a string directly skips bugs in reading, transformation, caching, and templates. Therefore, an integration test can follow this pattern:

~~~text
Seed or POST comment with test content
   -> confirm backend writes successfully
   -> reopen page or API from a session with view permission
   -> verify DOM contains intact text
   -> verify no disallowed element/event handler is created
   -> verify no unintended JavaScript side effects
~~~

Illustrative **Playwright example** (the project must supply login, routes, and test database fixtures):

~~~javascript
import { test, expect } from "@playwright/test";

test("stored comment stays text after save and reload", async ({ page }) => {
  // Login fixture must be set up in the test environment.
  const probe =
    '<img src="missing-image" ' +
    'onerror="window.__storedXssProbe = true">';

  // Illustrative app route; use authorized account and post fixture.
  const create = await page.request.post(
    "/api/posts/post-42/comments",
    { data: { body: probe } }
  );
  expect(create.ok()).toBeTruthy();

  const { id } = await create.json();

  await page.addInitScript(() => {
    window.__storedXssProbe = false;
  });
  await page.goto("/posts/post-42");

  // UI fixture has data-comment-id pointing to the exact record.
  const comment = page.locator('[data-comment-id="' + id + '"]');
  await expect(comment).toContainText(probe);
  await expect(comment.locator("img")).toHaveCount(0);
  await expect(comment.locator("[onerror]")).toHaveCount(0);
  expect(
    await page.evaluate(() => window.__storedXssProbe)
  ).toBe(false);
});
~~~

This code is a **test template**: a real application must define login, endpoints, response shapes, and selectors. Use synthetic data in a test database; do not use real admin accounts, do not send data externally, and do not run against production.

If the product **rejects saving HTML at validation** per contract, the test can assert that the API rejects the input. If the product allows storing markup as text, the test must confirm it is saved yet when rendered **creates no active HTML**. Both contracts can be safe if designed and tested consistently.

### Testing rich text

For permitted HTML features, test that:

- `<p>`, `<strong>`, and `<em>` still render properly.
- Event attributes are absent from the DOM.
- Links do not use schemes outside policy.
- SVG/MathML/iframes are stripped or subject to separate policy.
- No dangerous DOM changes occur after linkify, syntax highlighting, or custom rendering steps.
- Parsers/browsers supported by the product yield consistent results.

A rich-text sanitizer test checking only the library's output string is **insufficient** if the UI transforms markup in a later stage.

## 27. Detecting Stored XSS in code review

An effective review traces from **source** to **sink**:

~~~text
Source:
  req.body.comment
  req.query.title
  upload.filename
  webhook.description
  stored log event
  AI-generated summary

Persistence:
  database / search index / cache / CMS / object storage / queue

Transformation:
  markdown / rich editor / sanitize / linkify / highlight / template

Sink:
  innerHTML / th:utext / dangerouslySetInnerHTML / v-html
  HTML attribute / href / script / srcdoc / raw template
~~~

Do not overlook data from **logs, exceptions, third-party integrations, support tickets, or agent/AI-synthesized content**. These sources can carry externally controlled text even when the object is saved by an internal service.

### Questions to answer

1. Who can modify the rendered field?
2. Where is the field stored and through which APIs/consumers is it read back?
3. Is the field rendered as text, attribute, URL, JavaScript, or HTML fragment?
4. In which display path are there raw HTML APIs, escape bypasses, or templates with autoescape disabled?
5. If a sanitizer is used, does it run **before the final parse** or are there markup-generating steps afterward?
6. Are there policies for allowed tags/attributes/URLs/SVG/iframes and library versions?
7. Where does the frontend use direct browser APIs outside framework control?
8. Are there admin/support/email preview pages reusing the data under a different policy?
9. Are CSP and Trusted Types enforced and tested, or only in report-only mode?
10. Are there write → read → render tests asserting DOM and behavior?

### Code patterns to inspect

~~~text
innerHTML
outerHTML
insertAdjacentHTML
document.write
dangerouslySetInnerHTML
v-html
{@html ...}
th:utext
|safe
mark_safe
<%- ... %>
{{{ ... }}}
srcdoc
DOMParser.parseFromString
createContextualFragment
~~~

These are **leads for finding review targets**, not a list of APIs to delete unconditionally. Many sites can be legitimate if the HTML source is controlled. The goal is to verify trust boundaries along every path.

## 28. Remediating an existing Stored XSS flaw

When a data field is found to be rendered unsafely, remediation should include:

1. **Scope the sinks:** identify every place reading the same field, including public pages, admin panels, email previews, and other apps.
2. **Stop parsing data as HTML** where only text is needed; use autoescaping or DOM text APIs.
3. **Design a rich HTML policy** where markup is genuinely needed; choose a maintained sanitizer rather than DIY regex.
4. **Limit side effects:** review CSP, Trusted Types, API permissions, cookie flags, sandboxes, and serving origins.
5. **Assess existing stored data:** legacy records may still contain dangerous markup. Fixing a new input path **does not clean existing records** or other consumers.
6. **Do not corrupt valid data:** during migration/sanitization, test content with quotes, Unicode, `<`, `&`, Markdown, and allowed rich text.
7. **Add regression tests** across the save → read → render workflow, including admin paths.
8. **Monitor violations and controlled logs**, without exposing payloads/secrets; follow incident response procedures if there is evidence XSS was exploited.

### Should every record in the database be modified directly?

There is no “always” answer. For plain text, keeping original data and ensuring **every sink escapes properly** is usually simpler than migrating all values into HTML entities. For rich HTML, **re-sanitizing legacy data** under the new policy may be necessary if current display paths cannot ensure records carry a compatible policy version.

If migrating, take backups, test on sample data, handle encoding accurately, and avoid automatically decoding records of unclear provenance. The fix must align with the product schema and all consumers.

## 29. Common mistakes

| Mistake | Why it is wrong | Solution |
|---|---|---|
| “We use SQL prepared statements so there's no XSS” | Database queries differ from HTML rendering | Encode/sanitize per sink |
| “Data fetched from DB is trusted” | Users/third parties may have written it earlier | Preserve trust provenance across the whole flow |
| “Blocking `<script>` strings suffices” | Many markup/attribute forms and parser behaviors exist | Text APIs or dedicated sanitizer |
| “HTML-encoded so safe in href” | URL schemes/destinations still have their own semantics | URL policy + attribute-safe insertion |
| “Sanitized on input so no need to check admin page” | Different sinks and legacy data still exist | Review all render paths |
| “CSP exists so raw innerHTML is fine” | CSP does not prevent all HTML injection | Fix raw HTML sinks |
| “Cookie has HttpOnly so XSS is harmless” | Script can still act within the origin | Prevent XSS and minimize privileges |
| “Markdown isn't HTML” | Renderers can produce HTML, raw HTML, or links | Disable raw HTML, sanitize final fragment |
| “Rich editor only has bold/italic buttons” | Clients can call APIs directly | Clear server/client policies |
| “Sanitizer only needs regex stripping event handlers” | HTML parsers, nesting, entities, namespaces are complex | Maintained library + allowlist |
| “JSON response prevents XSS by itself” | Frontend can still call `innerHTML` | Safe DOM APIs |
| “HTML-escaping on save is optimal everywhere” | Double encoding and multiple output contexts | Store data, encode at output |
| “Once sanitized, linkify afterward doesn't matter” | Subsequent steps create new markup | Sanitize final markup |
| “Admin page takes no direct user input” | Logs/tickets/webhooks come from untrusted sources | Review data lineage |
| “Test payload didn't run means flaw is gone” | CSP or browser may block that specific payload | Assert DOM structure, policy, and behavior |

## 30. Stored XSS code review checklist

1. Which fields can be modified by users, partners, webhooks, file uploads, or AI?
2. Are those fields stored in a database/cache/CMS/index before display?
3. Is there an inventory of all consumers (public, admin, export, preview, email, WebView) of the same field?
4. Does plain-text data pass through HTML text encoding or DOM text APIs?
5. Does the template framework autoescape in the right context? Are there bypasses like `th:utext`, `v-html`, `dangerouslySetInnerHTML`?
6. Are HTML attributes quoted, encoded for attribute context, and using **fixed attribute names**?
7. Are URLs validated for scheme/host/destination per business logic?
8. Is raw JavaScript/CSS/script data concatenated from user input?
9. If Markdown/rich text exists, does raw HTML need to be enabled? Does the sanitizer have a concrete allowlist?
10. Are there SVG, MathML, `iframe`, `srcdoc`, uploaded HTML, or active content?
11. After sanitization, do any transformations generate new HTML?
12. Is there a policy for legacy data and prior sanitizer versions?
13. Are CSP/Trusted Types appropriate and tested on supported browsers?
14. Does the backend check writer/viewer permissions, tenant, and resource scope?
15. Do sensitive API actions require server-side authorization rather than relying on UI?
16. Is plain text stored as data rather than pre-encoded for one output context in the database?
17. Do tests cover **save → read → display**, checking DOM and execution capability?
18. Are admin/support paths and sources like logs/filenames/third parties tested?
19. Are size, HTML depth/complexity, media, and output limits enforced?
20. Are legacy records, other templates, and untested browser environments tracked as residual risk?

## 31. Scenario exercise: comments, reviews, and admin panel

A transaction management platform has:

- A customer screen to post comments on orders.
- A user page displaying comment lists in React.
- An admin page displaying comments in Thymeleaf.
- Notification emails to support staff containing a preview snippet.
- A rich-text notes feature exclusively for support-authorized staff.

The comment creation API receives:

~~~json
{
  "orderId": "order-2048",
  "body": "<b>Order has been processed</b>"
}
~~~

Requirements:

1. Customer comments are **plain text**: strings with `<b>` must be kept as displayed data, without creating bold elements in the UI.
2. Staff notes are **restricted rich text**: allow `p`, `strong`, `em`, `ul`, `li`, valid HTTPS links; disallow event handlers, iframes, or executable HTML.
3. `orderId` must fall within the submitter's and viewer's permission scope; do not grant access merely based on a format-valid ID.
4. React must render plain-text comments using JSX text; Thymeleaf uses `th:text`.
5. Email previews must be encoded for the email template/client context; do not arbitrarily insert raw rich HTML from requests.
6. Admins must not view active HTML content just because that field was stored in the database.
7. Include tests with payloads containing quotes, `<img ... onerror=...>`, `<script>`, and out-of-policy URL schemes in a test environment.
8. Include tests from POSTing a comment through to admin viewing the stored data, confirming DOM and API permissions remain intact.
9. Provide a mechanism to upgrade sanitizer/policy without turning legacy records into XSS sources when re-rendered.
10. Include CSP, cookie flags, and sandbox/attachment policies to mitigate blast radius if flaws still occur.

### Suggested design diagram

~~~mermaid
flowchart TD
    A["User enters plain-text comment"] --> B["Validate type/length + order permission"]
    B --> C[("Store text intact")]
    C --> D["API returns JSON data"]
    D --> E["React JSX text / textContent"]
    C --> F["Thymeleaf th:text"]
    C --> G["Encoded email text/HTML template"]
    H["Staff enters rich text"] --> I["Validate permission + HTML policy"]
    I --> J[("Store rich content by schema")]
    J --> K["Sanitize final HTML"]
    K --> L["Render via controlled HTML sink"]
~~~

### Evaluation criteria

A solution meets expectations when it clearly specifies **each field's trust source**, **storage location**, **output context**, **encoding/sanitization method**, **viewer permissions**, and **practical tests** proving a stored payload does not cause the browser to create unintended active content.

## 32. Self-check questions

1. Where in the data lifecycle does Stored XSS differ from Reflected XSS?
2. Can a Stored XSS simultaneously be DOM-based XSS? Give an example.
3. Why does storing data with prepared SQL statements not automatically prevent Stored XSS?
4. Does a JSON API returning an HTML string automatically cause XSS? What determines it?
5. How does `textContent` differ from `innerHTML` when assigning user-written comments?
6. Why does HTML text encoding not replace URL scheme validation?
7. When an HTML attribute is quoted, is context-aware encoding/validation still needed?
8. Why is banning `<script>` tags insufficient to handle all HTML injection?
9. In what ways can a Markdown renderer generate dangerous HTML?
10. For rich text, when should a sanitizer be used and when do text APIs suffice?
11. Why should an HTML sanitizer not be written with a few regexes?
12. What problems can a linkify or highlight step after sanitization cause?
13. What considerations apply to uploaded SVGs served from the same origin?
14. What do `dangerouslySetInnerHTML`, `v-html`, `th:utext`, and `|safe` have in common?
15. Why do `HttpOnly`, `SameSite`, and CSP help reduce impact yet not replace fixing XSS?
16. What does Trusted Types help with, and why is a policy passing through raw HTML insufficient?
17. Why is a comment shown only on an admin page still a concern?
18. Should HTML encoding be applied at save time for all fields or per output context? Why?
19. Are sanitizer unit tests sufficient to prove there is no Stored XSS after rendering?
20. How should a Playwright Stored XSS test verify both the save/read flow and the DOM?
21. If CSP blocks an event handler, can you conclude the raw HTML sink is safe?
22. When patching XSS, how must legacy stored records and other preview/export pages be handled?

## Conclusion

**Stored XSS** is a trust boundary violation **across time and storage**: untrusted data is persisted and later interpreted by the browser as markup or executable content upon display. Being in a database, cache, log, CMS, or JSON API does not automatically make data safe. For plain text, prioritize **autoescaping, context-aware output encoding, and DOM text APIs**; for genuinely required rich HTML, use a **maintained allowlist sanitizer**, validate URLs, and protect every transformation step before the sink. Combine CSP, Trusted Types, backend authorization, cookie policies, and isolation to mitigate impact, without treating them as patches replacing proper output handling. Prove defenses with testing **from data write through browser re-rendering**, covering public, admin, and all other consumers. Only when content remains data at every boundary is Stored XSS sustainably prevented.
