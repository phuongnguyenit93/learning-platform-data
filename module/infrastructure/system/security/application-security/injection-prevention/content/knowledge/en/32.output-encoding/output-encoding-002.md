# HTML Encoder — Context-Aware HTML Output Encoding to Prevent Data from Becoming Executable Code

> **Chapter:** Output encoding  
> **Lesson:** HTML encoder  
> **Scope:** Application Security — Injection Prevention  
> **Focus:** Untrusted data must be emitted as **text or attribute values**, never allowed to become HTML structure, event attributes, or JavaScript code.

## Learning Objectives

After this lesson, you can:

1. Explain the differences between **HTML encoding**, input validation, URL encoding, JavaScript string encoding, and HTML sanitization.
2. Identify the **output context** when data enters a text node, quoted attribute, URL, CSS, JavaScript, or a DOM sink.
3. Understand why `&`, `<`, `>`, `"`, and `'` must be encoded according to context and why **HTML entity encoding is not a universal XSS filter**.
4. Use appropriate escaping APIs/templates in **JavaScript, React, Vue, Angular, Python, Django/Jinja, PHP, Java, .NET, and Go**.
5. Design a data pipeline of **untrusted input → validate → store as data → encode at the output sink** without introducing double encoding.
6. Test cases for **stored/reflected/DOM XSS**, malicious URL inputs, dynamic attribute names, event handlers, Markdown/HTML previews, and rich-text sanitization.
7. Write unit/integration/browser tests proving that input is **rendered as text**, without creating unexpected elements or event handlers.
8. Use CSP, Trusted Types, sandboxing/iframes, and content policies as supporting layers rather than substitutes for context-aware output encoding.

## 1. What Is an HTML Encoder?

An **HTML encoder** transforms characters with syntactic meaning in HTML into **entity references** or equivalent encoded forms so that the browser interprets them as **displayed data** rather than elements or attributes of the document.

For example, suppose a user enters:

```text
<b>Xin chào</b>
```

If the application concatenates that string directly into HTML:

```html
<div class="message"><b>Xin chào</b></div>
```

the browser creates a `b` element, even though the application may have only intended to display the literal text.

If an encoder processes the input before placing it in an **HTML text context**:

```html
<div class="message">&lt;b&gt;Xin chào&lt;/b&gt;</div>
```

the browser displays the exact string `<b>Xin chào</b>` as text.

**Invariant:** Users may determine the **displayed content**, but must never determine the **HTML structure or executable behavior** of the page.

## 2. Why Does HTML Encoding Belong in Injection Prevention?

Injection vulnerabilities arise when data from a less-trusted source is treated by an interpreter as a command, query, or privileged syntax.

For HTML:

- **Source:** Form input, comments, profiles, APIs, webhooks, databases, CMS, filenames, search results, or AI-generated data.
- **Boundary:** Template renderer, server-side HTML builder, DOM API, or web component.
- **Interpreter:** Browser HTML parser, DOM, and related processors.
- **Impact:** Altering page structure, adding event handlers, or leading to **cross-site scripting (XSS)** when data is used in dangerous contexts.

An HTML encoder is a form of **output encoding**, not a general-purpose sanitizer. It is especially useful when the business purpose is **displaying plain text**.

### Simple Example

```javascript
// UNSAFE: userText is untrusted.
container.innerHTML = userText;

// SAFE for displaying text.
container.textContent = userText;
```

When using `textContent`, the browser builds a text node without parsing `userText` as HTML. This is usually better than writing an encoder yourself and concatenating HTML strings on the client.

## 3. Data Flow and Encoder Placement

```mermaid
flowchart LR
    A[Untrusted input / stored data] --> B[Type + business validation]
    B --> C[Store as data]
    C --> D{Output context}
    D -->|HTML text| E[Text-node API / HTML text encoder]
    D -->|Quoted attribute| F[Safe attribute API / attribute encoder]
    D -->|URL attribute| G[URL policy + quoted attribute]
    D -->|JavaScript/CSS| H[Do not use HTML encoder alone]
    E --> I[Browser DOM]
    F --> I
    G --> I
    H --> J[Context-specific safe API]
    J --> I
```

Two moments must be distinguished:

1. **Input boundary:** Validate type, length, shape, and business rules; reject invalid values early.
2. **Output boundary:** Know **which context** the value is entering, then pick the matching encoder/API.

**Do not HTML-encode every value before storing it in the database.** Doing so mixes business data with presentation, invites double encoding, and fails to protect data when reused in JSON, SQL, JavaScript, or URLs.

## 4. The HTML Parser Has Multiple Contexts, Not Just One

A string can appear in many positions:

```html
<p>TEXT</p>
<input value="ATTRIBUTE_VALUE">
<a href="URL_VALUE">LINK_TEXT</a>
<script>JAVASCRIPT_SOURCE</script>
<style>CSS_SOURCE</style>
<div style="CSS_PROPERTY_VALUE"></div>
```

Each position has its **own syntax and risks**.

| Position | Preferred Handling | Is an HTML Encoder Alone Enough? |
| --- | --- | --- |
| **HTML text node** | `textContent` / auto-escaping template | Yes, when used strictly in an HTML text context |
| **Quoted text attribute** | Safe attribute API or attribute encoder | Yes for keeping the value as data, not for every attribute |
| **`href`/`src`** | Validate URL scheme/destination + attribute escaping | No |
| **`onload`/`onclick`** | Never place user strings into event handler source | No |
| **`style`/CSS** | Typed CSS API + value allowlist | No |
| **`<script>`** | Never insert untrusted data into script source | No |
| **`srcdoc`/HTML fragment** | Avoid or sanitize in an appropriate sandbox | No |
| **HTML comment** | Avoid inserting untrusted text directly | No |
| **Rich HTML** | Allowlist-based HTML sanitization | Pure encoder renders markup as text |

**Context dictates the encoder**, not the file extension, variable name, or the fact that data "already passed through an escaper" elsewhere.

## 5. Characters Commonly HTML-Encoded

Characters to consider include:

| Original Character | Common Entity | Why Attention Is Needed |
| --- | --- | --- |
| `&` | `&amp;` | Starts character references |
| `<` | `&lt;` | Starts HTML tags/markup |
| `>` | `&gt;` | Closes tags; commonly escaped defensively |
| `"` | `&quot;` | Closes double-quoted attributes |
| `'` | `&#39;` or `&#x27;` | Closes single-quoted attributes |

In an **HTML text context**, at minimum `&` and `<` are critical to avoid altering syntax; escaping `>` is also commonly provided by libraries. In an **attribute context**, the matching quote character wrapping the value must be encoded.

**You neither need nor should hand-roll a replacement table as a production solution.** Use a maintained encoder or an API/template that enforces the right context.

### Example Output

```text
Input:     5 < 7 & "A" > 'B'
Encoded:   5 &lt; 7 &amp; &quot;A&quot; &gt; &#39;B'
Displayed: 5 < 7 & "A" > 'B'
```

Exact encoded forms may vary by library, such as using `&#x27;` instead of `&#39;`. **Evaluate by safety and resulting DOM**, rather than requiring every encoder to emit identical bytes.

## 6. Why Must `&` Be Encoded?

Suppose the original data contains:

```text
&copy; và <b>in đậm</b>
```

If the application wants to display those exact characters as text, the encoder must ensure `&` does not start an input-created entity, and `<` does not open a tag.

The encoded HTML text result may be:

```html
&amp;copy; và &lt;b&gt;in đậm&lt;/b&gt;
```

The browser renders `&copy; và <b>in đậm</b>` as literal characters.

If you write a multi-step encoder yourself and encode `&` **last**, you can accidentally turn `&lt;` into `&amp;lt;` (double encoding), causing the UI to display `&lt;` instead of `<`.

**Do not treat replacement-order examples as a reason to write your own encoder.** Proper libraries handle this, including quotes and Unicode behavior, with clear context boundaries.

## 7. HTML Text Context: The Simplest Usage

Template example:

```html
<p>Xin chào, USER_NAME</p>
```

If `USER_NAME` is client-controlled data, it must be inserted as text:

- **Server template:** Interpolation with HTML auto-escaping enabled.
- **Client DOM:** `textContent` or `document.createTextNode`.
- **Frontend framework:** Default text-binding syntax (if the framework performs text escaping).

JavaScript:

```javascript
const userName = "<i>Lan</i>";

const paragraph = document.createElement("p");
paragraph.textContent = "Xin chào, " + userName;

document.querySelector("#profile").append(paragraph);
```

The resulting DOM is a `p` element containing text; **no `i` element is created**.

### A Special Case

Inside `textarea` or `title`, the HTML parser uses the **RCDATA** state, which differs from a regular text node. Use standard APIs/templates rather than guessing manual escaping; never concatenate user-generated literal `</textarea>` into an HTML response.

## 8. HTML Attributes: Always Wrap Values in Quotes

An input placed inside:

```html
<input value="USER_VALUE">
```

must be encoded for a **quoted HTML attribute value**. Otherwise, a `"` in the input can terminate the value early.

Example input:

```text
Lan" data-test="unexpected
```

Do not concatenate directly:

```javascript
// UNSAFE:
const html = '<input value="' + userValue + '">';
```

Preferred approach in the browser:

```javascript
const input = document.createElement("input");
input.type = "text";
input.value = userValue;
```

Server rendering approach:

```html
<!-- TEMPLATE: use the framework's attribute encoder/autoescape -->
<input value="{{ user_value }}">
```

The template line is an illustrative notation for a template engine with proper autoescaping, **not a claim that every `{{ }}` across every framework is automatically safe**. You must verify the specific engine/configuration and ensure escaping is not disabled.

**Quotes are mandatory in safe design patterns.** Never design unquoted attribute values for external data.

## 9. Unquoted Attributes: A Design to Avoid

Example:

```html
<input value=USER_VALUE>
```

In an unquoted attribute context, whitespace, `=`, `>`, quotes, backticks, and syntactic characters can alter how the parser splits attributes, even if a text encoder escapes certain characters.

**Do not try to patch this with an ad hoc forbidden-character list.** Change the template to:

```html
<input value="ENCODED_ATTRIBUTE_VALUE">
```

and then use an **HTML attribute encoder** or framework safe binding.

### Do Not Confuse Quote Escaping with URL/JS Safety

A value kept safely inside an attribute can still be dangerous if the attribute itself is:

```html
<a href="...">...</a>
<button onclick="...">...</button>
<div style="..."></div>
```

Quoted attribute encoding prevents **breaking the attribute syntax**, not whether the value is an allowed URL or safe code.

## 10. Dynamic Attribute Names Must Not Come from Users

An application might concatenate:

```javascript
// UNSAFE: user chooses the attribute name.
const html = "<div " + userAttributeName + '="' +
  encodedValue + '"></div>';
```

Even if `encodedValue` is perfectly encoded, the **attribute name** can carry special meaning: event handlers, `style`, `srcdoc`, URL-bearing attributes, and so on.

The right approach:

- Tag names and attribute names are **owned by the application**.
- If customization is needed, map an input enum to approved attribute names.
- Use DOM APIs with **allowlisted attribute names** and field-specific validation.
- Do not let untrusted data generate `on*` event handler names.
- Do not let clients arbitrarily create `href`/`src`/`srcdoc`/`style`.
- For CSS classes, use appropriate enum/class mappings rather than privileged raw class logic.

**HTML encoding handles data inside an attribute value; it does not protect when an attacker dictates the HTML structure itself.**

## 11. Event Handler Attributes Are a JavaScript Context

Example:

```html
<button onclick="DO_SOMETHING">Gửi</button>
```

The contents of `onclick` are processed by the browser under JavaScript handler rules. Therefore:

```javascript
// UNSAFE:
const html =
  '<button onclick="' + encodeHtml(userCode) + '">Gửi</button>';
```

does not become safe simply because `encodeHtml` escapes quotes or `<`. The browser can decode entities into the attribute value and then execute it as event handler source.

**Never use inline event handlers containing user data.** Use a function owned by application code:

```javascript
const button = document.createElement("button");
button.textContent = "Gửi";

button.addEventListener("click", () => {
  submitFormSafely();
});
```

If the handler needs a value, keep the value in a variable/state and pass it as an **argument**, never turning the value into JavaScript source content.

## 12. URL Attributes: Encoding Does Not Evaluate the Scheme

Example:

```html
<a href="USER_URL">Xem tài liệu</a>
```

A URL might contain no `<`, `"`, or `'` yet still violate linking policy—for instance, using a non-HTTP(S) scheme or redirecting to an unauthorized host.

**Two independent steps are required:**

1. **URL policy:** Parse the URL, allow schemes/hosts/paths per business rules, and prevent unintended navigation.
2. **HTML attribute safety:** Place the approved URL into a quoted attribute via DOM API/template encoder.

JavaScript example:

```javascript
function approvedExternalLink(rawUrl) {
  if (typeof rawUrl !== "string" || rawUrl.length > 2048) {
    throw new TypeError("Invalid URL");
  }

  const parsed = new URL(rawUrl);
  if (!["https:", "http:"].includes(parsed.protocol)) {
    throw new TypeError("Unsupported URL scheme");
  }

  // If the product only accepts one partner, add a host allowlist
  // instead of allowing every HTTP(S) URL.
  return parsed.href;
}

const anchor = document.createElement("a");
anchor.textContent = "Xem tài liệu";
anchor.href = approvedExternalLink(userSuppliedUrl);
anchor.rel = "noopener noreferrer";
anchor.target = "_blank";
```

**This example only enforces scheme policy**; it does not yet include a host allowlist, redirect/callback policy, or SSRF controls. For server-side fetches, you must also validate DNS/IP/redirects/network egress per your SSRF threat model; an HTML encoder does none of that.

## 13. JavaScript Source: An HTML Encoder Is Not Enough

Inserting data into `<script>` is a dangerous context:

```html
<script>
  const name = "USER_NAME";
</script>
```

If user data is concatenated into JavaScript source, the application must handle **two parser layers**: the HTML parser recognizing the `script` tag and the JavaScript parser interpreting the content inside.

Even using JSON serialization for a string is insufficient for arbitrary embedding inside HTML script tags, because the **HTML parser can recognize `</script>` inside raw script content** before JavaScript runs.

**Preference:** Do not insert untrusted data into JavaScript source. Deliver data via a JSON API and read it as values, or place text into the DOM using safe APIs.

Client example:

```javascript
const response = await fetch("/api/profile", {
  credentials: "same-origin"
});
if (!response.ok) throw new Error("Profile request failed");

const profile = await response.json();
document.querySelector("#name").textContent = profile.displayName;
```

If server rendering of initial state inside a script tag is strictly required, use a **reviewed framework serializer dedicated to HTML-embedded JSON/JavaScript contexts** that handles HTML end-tag/parser hazards and CSP. Never use bare `JSON.stringify` and concatenate it into an HTML string.

## 14. CSS Context Must Not Be Treated Like HTML Text

A value inside:

```html
<div style="USER_STYLE"></div>
```

is interpreted by the browser's CSS parser. HTML attribute escaping may preserve quotes, yet it does not restrict CSS properties, URL functions, or other ways of altering UI/behavior.

**Do not accept user-supplied raw CSS declarations** merely because they were HTML-encoded. For simple needs, validate typed values and choose application-owned properties.

```javascript
const size = Number(userPreferredSize);
if (!Number.isInteger(size) || size < 12 || size > 24) {
  throw new TypeError("Invalid font size");
}

element.style.fontSize = size + "px";
```

Another approach: map `theme = "light" | "dark"` to CSS class constants. `CSS.escape` is designed for escaping certain **CSS identifiers/selectors**, **not** as a sanitizer for raw style declarations or URL policy.

## 15. HTML Comments, `srcdoc`, and Raw HTML Fragments

The following contexts require dedicated review:

```html
<!-- USER_TEXT -->
<iframe srcdoc="USER_HTML"></iframe>
<template>USER_CONTENT</template>
```

- **HTML comment:** Data containing a comment-closing sequence can alter parser state; do not put raw input into comments thinking "it isn't visible."
- **`iframe srcdoc`:** The value is interpreted as **an inner HTML document**, not plain text. Outer attribute encoding does not automatically make the inner document safe.
- **`template`:** Content is parsed into a DOM subtree; it can become dangerous if the application extracts and inserts/activates it through unsafe logic.
- **Raw fragments:** `innerHTML`, `outerHTML`, and `insertAdjacentHTML` are HTML parsing sinks; never pass raw untrusted strings into them.

**Simplest rule:** If you only need text, use text nodes; if you need structure, build the DOM with `createElement`/`append`; if you genuinely allow rich HTML, you need a sanitizer and a separate policy.

## 16. How HTML Encoding, Sanitization, Validation, and CSP Differ

| Layer | Purpose | Example |
| --- | --- | --- |
| **Validation** | Accept only business-valid values | ID ≤ 64 ASCII, HTTPS URL to approved host |
| **Encoding** | Place data into the **exact output context** | `&lt;` in HTML text |
| **Sanitization** | Permit a controlled **subset of HTML markup** | Only `p`, `strong`, `a` with safe href |
| **Safe DOM/template API** | Avoid string concatenation creating HTML syntax | `textContent`, autoescape |
| **CSP** | Reduce ability to execute unauthorized scripts | Nonce/hash, restrict script sources |
| **Trusted Types** | Constrain selected DOM sinks on supported platforms | Policy for `innerHTML` |
| **Sandbox/origin isolation** | Reduce blast radius when rendering complex content | Sandboxed iframe / separate origin |

**No layer replaces all the others.** A short, valid input can still trigger XSS if placed directly into HTML source; CSP does not fix unsafe data-binding; a sanitizer does not replace backend URL/authorization checks.

## 17. Encode at Output, Do Not Store Entity-Encoded Data as Business Data

Suppose a user enters:

```text
Tom & Jerry
```

If the application saves `Tom &amp; Jerry` to the database, every consumer of that field must know it is already HTML-encoded:

- JSON APIs may return `Tom &amp; Jerry`, distorting the original string.
- Plain-text emails display raw entities.
- HTML templates autoescape it again into `Tom &amp;amp; Jerry`.
- Search/indexing comparisons fail to match.
- A component that decodes it before passing it to `innerHTML` can create XSS.

**Store the literal data** per business policy, with valid normalization if needed. At each output sink, choose the **context encoder or safe API** required.

```mermaid
flowchart TD
    A[User input: Tom & Jerry] --> B[Type/length/business validation]
    B --> C[DB: Tom & Jerry]
    C --> D[JSON API: JSON serializer]
    C --> E[HTML: text encoder / textContent]
    C --> F[SQL: bound parameter]
    C --> G[Log: structured serializer]
    C --> H[CSV: CSV escaping + formula policy]
```

This is the **encode for the sink** rule, not "encoded once means usable everywhere."

## 18. Reflected, Stored, and DOM XSS Share the Same Root in Output Context

Three common categories:

- **Reflected XSS:** HTTP input is echoed immediately into HTML without proper handling.
- **Stored XSS:** Data is persisted (comments, profile names, descriptions, filenames, etc.) and later rendered unsafely when read back.
- **DOM-based XSS:** Client-side JavaScript reads an untrusted value and passes it to a DOM parsing/execution sink.

Example of reflected risk:

```javascript
// UNSAFE:
res.send("<p>Kết quả: " + req.query.term + "</p>");
```

Example of stored risk:

```text
User A saves comment
→ Database stores comment
→ User B opens dashboard
→ Template inserts comment as raw HTML
→ Browser interprets comment as markup
```

Example of DOM risk:

```javascript
// UNSAFE:
const raw = new URLSearchParams(location.search).get("message");
document.querySelector("#message").innerHTML = raw ?? "";
```

**All fixes start by knowing the sink context**, not whether the comment came from a database, an internal API, or a seemingly harmless URL path.

## 19. JavaScript DOM: Choose APIs That Do Not Parse HTML

When the goal is to display user-provided content, prefer building the DOM using **constant element names** and text nodes:

```javascript
function renderComment(container, comment) {
  if (typeof comment !== "string" || comment.length > 2_000) {
    throw new TypeError("Invalid comment");
  }
  const article = document.createElement("article");
  const paragraph = document.createElement("p");
  paragraph.textContent = comment;
  article.append(paragraph);
  container.replaceChildren(article);
}
```

- `article` and `p` are chosen by the application, not the user.
- `comment` is assigned to `textContent`, never interpreted by the HTML parser.
- `replaceChildren` accepts nodes rather than markup strings.
- The length limit protects resources; it is **not the primary XSS defense**.

**Not every DOM property is a safe sink for every kind of data.** `textContent`/`input.value` are text; `href`, `onclick`, `style.cssText`, `innerHTML`, and `srcdoc` carry different semantics.

## 20. Node.js/Express: Server-Side HTML Text Encoding

When you must build an HTML string on the backend, use a maintained encoder such as the `escape-html` package:

```javascript
import express from "express";
import escapeHtml from "escape-html";

const app = express();
app.get("/greeting", (req, res) => {
  const name = typeof req.query.name === "string"
    ? req.query.name
    : "";
  if (name.length > 100) {
    return res.status(422).send("Invalid name");
  }
  res.type("html").send(
    "<!doctype html><p>Xin chào, " + escapeHtml(name) + "</p>"
  );
});
```

Here `escapeHtml` is used for an **HTML text context**. The package must be installed and version-pinned. This is an illustrative snippet, not a server equipped with AuthN/CSRF/rate limits.

If output includes attributes:

- Use a context-appropriate attribute encoder and **wrap values in quotes**.
- Tag names/attribute names must be constants/allowlisted.
- `href`/`src` require a URL policy.
- Never use a text encoder for JS/CSS source.
- Never encode business data before storing it in the DB.

For larger projects, prefer server templates with **autoescaping** over concatenating HTML strings.

## 21. React: JSX Interpolation and the Raw HTML Escape Hatch

In React, values rendered normally inside JSX are treated as data:

```jsx
function Profile({ user }) {
  return (
    <section>
      <h2>{user.displayName}</h2>
      <p>{user.biography}</p>
    </section>
  );
}
```

If `user.biography` contains `<b>Lan</b>`, the output appears as text without creating a `b` element.

**Never pass raw user HTML to `dangerouslySetInnerHTML`:**

```jsx
// UNSAFE when user.biography is unsanitized.
function BadProfile({ user }) {
  return <div dangerouslySetInnerHTML={{ __html: user.biography }} />;
}
```

If a rich-text feature truly exists, use a sanitizer with an explicit allowlist:

```jsx
import DOMPurify from "dompurify";

function RichBiography({ user }) {
  const safeHtml = DOMPurify.sanitize(user.biography, {
    ALLOWED_TAGS: ["p", "strong", "em", "ul", "li", "a"],
    ALLOWED_ATTR: ["href", "title"]
  });
  return <div dangerouslySetInnerHTML={{ __html: safeHtml }} />;
}
```

Run the sanitizer in the proper runtime/version, enforce URL schemes, and never concatenate raw content after sanitization. If rich HTML is unnecessary, **render normal JSX text**.

Even JSX `href={user.link}` requires URL validation; autoescaping is not a URL allowlist.

## 22. Vue: `v-text` vs. `v-html`

Vue text binding:

```html
<template>
  <div>
    <p>{{ profile.displayName }}</p>
    <p v-text="profile.biography"></p>
  </div>
</template>
```

`{{ }}` and `v-text` are for text. Conversely:

```html
<!-- AVOID with raw untrusted content -->
<div v-html="profile.biography"></div>
```

`v-html` inserts markup into an HTML context, so only use it when rich HTML content has been sanitized and controlled.

URL bindings such as `:href="profile.websiteUrl"` require a separate URL scheme/destination policy.

## 23. Angular: Interpolation and Security Contexts

Angular supports text interpolation and property binding:

```html
<p>{{ profile.displayName }}</p>
<input [value]="profile.displayName">
```

Angular provides sanitization across certain security contexts, including HTML bindings such as:

```html
<div [innerHTML]="profile.richDescription"></div>
```

However:

- If you only need text, prefer interpolation.
- Never construct dynamic template source from untrusted strings.
- Never use `bypassSecurityTrustHtml` or other `bypassSecurityTrust...` methods to skip sanitization on user data.
- URL/resource URL contexts carry different risks and policies.
- Test against your actual framework version/config and escape hatches.

**Angular sanitization does not replace authentication, authorization, and URL allowlisting.**

## 24. Python: `html.escape`

Python standard library:

```python
from html import escape

user_name = '<b>Lan & "Bạn"</b>'
encoded = escape(user_name, quote=True)

assert encoded == "&lt;b&gt;Lan &amp; &quot;Bạn&quot;&lt;/b&gt;"
```

`quote=True` encodes quote characters, making it suitable for inserting data into text or **quoted attributes with constant attribute names**.

```python
def render_name(name: str) -> str:
    if not isinstance(name, str) or len(name) > 100:
        raise ValueError("Invalid name")
    return "<p>" + escape(name, quote=True) + "</p>"
```

Never use `html.escape` in place of URL policy, SQL binding, or CSS/JS protection. When a template already autoescapes, do not pre-encode to avoid double encoding.

## 25. Django Templates: Autoescaping and `format_html`

In standard Django template usage, interpolation is autoescaped:

```django
<p>Xin chào, {{ user.display_name }}</p>
<input type="text" value="{{ user.display_name }}">
```

Audit `{% autoescape off %}`, the `|safe` filter, and Python `mark_safe(...)`: they can bypass escaping and must never be applied to raw user input.

```python
from django.utils.html import format_html

def profile_label(display_name):
    return format_html(
        '<span class="name">{}</span>',
        display_name
    )
```

`format_html` escapes arguments, but **the format string must be owned by the developer**. Attribute values still require quotes; JS/CSS/URL contexts require separate handling.

## 26. Jinja2: Autoescape Configuration and `safe`

Jinja2 allows configuring HTML autoescaping:

```python
from jinja2 import Environment, select_autoescape

environment = Environment(
    autoescape=select_autoescape(["html", "htm", "xml"])
)
template = environment.from_string("<p>{{ name }}</p>")
result = template.render(name="<b>Lan</b>")
assert "&lt;b&gt;Lan&lt;/b&gt;" in result
```

Do not use:

```jinja2
{# AVOID with raw user data #}
{{ biography | safe }}
```

`Markup` from MarkupSafe and `|safe` are **trust assertions**, not sanitizers. Never build template source or format strings from user input.

## 27. PHP: `htmlspecialchars`

PHP example:

```php
<?php
function renderDisplayName(string $raw): string {
    if (mb_strlen($raw, "UTF-8") > 100) {
        throw new InvalidArgumentException("Name too long");
    }
    $safe = htmlspecialchars(
        $raw,
        ENT_QUOTES | ENT_SUBSTITUTE | ENT_HTML5,
        "UTF-8",
        true
    );
    return "<p>" . $safe . "</p>";
}
```

- `ENT_QUOTES` encodes single and double quotes.
- `ENT_SUBSTITUTE` replaces invalid sequences per policy; strict rejection requires separate checks.
- `ENT_HTML5` defines doctype behavior.
- `double_encode=true` is appropriate when the source is original data (including entity-like text).
- `mb_strlen` requires the mbstring extension.

Never use `htmlspecialchars` for SQL/shell/URL policy or JavaScript source. `htmlentities` is not automatically "safer for every context."

## 28. Java: OWASP Java Encoder

OWASP Java Encoder provides APIs per HTML context:

```java
import org.owasp.encoder.Encode;

public final class ProfileHtml {
    public static String paragraph(String rawText) {
        return "<p>" + Encode.forHtmlContent(rawText) + "</p>";
    }
    public static String textInput(String rawValue) {
        return "<input value=\"" +
            Encode.forHtmlAttribute(rawValue) +
            "\">";
    }
}
```

- `forHtmlContent` is for HTML text.
- `forHtmlAttribute` is for HTML attribute values.
- Tag/attribute names and quote delimiters are controlled by code.
- `Encode.forHtml` also exists, but selecting explicit context-specific APIs helps auditing.
- URL-bearing attributes require a URL policy before encoding.
- Never pass HTML-encoded text into JS/CSS source.

## 29. ASP.NET Core/Razor: Default Encoding and `Html.Raw`

Razor normally HTML-encodes string values rendered via expressions:

```cshtml
@model ProfileViewModel

<h2>@Model.DisplayName</h2>
<input type="text" value="@Model.DisplayName" />
```

If `DisplayName` comes from the client, Razor encodes the value instead of emitting raw markup into HTML. Escape hatches requiring review:

```cshtml
@* AVOID with raw user biography *@
<div>@Html.Raw(Model.Biography)</div>
```

`Html.Raw` trusts the string as HTML and **does not sanitize**.

### When Encoding from .NET Code

```csharp
using System.Text.Encodings.Web;

string raw = "<b>Lan & Bạn</b>";
string encoded = HtmlEncoder.Default.Encode(raw);
```

`HtmlEncoder` is for HTML context; it does not replace URL validation or JavaScript/CSS protection. Do not pre-encode data and then let Razor autoencode it again, as that causes double encoding.

With `IHtmlContent`/raw markup helpers, verify the trust source. **"Marked HTML safe" does not mean users are allowed to supply markup.**

## 30. Go: `html/template` with Contextual Escaping

The `html/template` package supports HTML output with contextual escaping, unlike `text/template` which is for general text:

```go
package render

import (
    "html/template"
    "io"
)

var profileTemplate = template.Must(
    template.New("profile").Parse(
        "<h2>{{.DisplayName}}</h2>" +
        "<input value=\"{{.DisplayName}}\">",
    ),
)

type ProfileData struct {
    DisplayName string
}

func RenderProfile(w io.Writer, name string) error {
    return profileTemplate.Execute(w, ProfileData{
        DisplayName: name,
    })
}
```

`html/template` handles the HTML/attribute/URL/JS/CSS contexts it supports. However:

- Never wrap raw user input in `template.HTML`/`template.JS` or trusted typed wrappers.
- URL schemes/destinations still require business policy.
- Template source must be owned by the developer.
- Do not concatenate raw HTML after `Execute`.
- Do not switch to `text/template` assuming `{{.Name}}` will still be HTML-escaped.
- You still must enforce input length, authentication, and authorization.

## 31. Thymeleaf and Twig: Escaped vs. Unescaped Text

Many template engines have distinct APIs for text vs. raw markup:

- Thymeleaf: `th:text` escapes text, `th:utext` outputs unescaped markup.
- Twig: `{{ displayName }}` is escaped in HTML templates when autoescape is enabled; `|raw` bypasses escaping.

Twig example:

```twig
<p>{{ displayName }}</p>
```

Risk:

```twig
{# AVOID with raw user content #}
<div>{{ biography | raw }}</div>
```

In Thymeleaf, fragments using `th:utext` also require a trust/sanitization policy. If only text is needed, use `th:text`.

**Do not assume every template engine enables autoescape across every template type.** HTML templates, JavaScript templates, and plaintext templates may behave differently.

## 32. `data-*` and `aria-*`: Values Can Be Reinterpreted at Another Sink

Text/metadata attributes can be set via DOM APIs:

```javascript
const card = document.createElement("article");
card.setAttribute("aria-label", userLabel);
card.dataset.label = userLabel;
```

With fixed attribute names, they do not require building markup strings. However, data read back remains untrusted:

```javascript
const label = card.dataset.label ?? "";

// UNSAFE: second HTML interpretation.
otherElement.innerHTML = label;

// RIGHT when displaying plain text.
otherElement.textContent = label;
```

**Having once resided in an attribute does not make a string trusted HTML.** Every time data enters a new interpreter, the appropriate sink policy must be chosen.

## 33. Rich Text: When to Encode, When to Sanitize?

Two different features:

**A. Plain-text comment**

```text
Input:  <strong>Quan trọng</strong>
Output: Displays literal string with < > characters
```

→ HTML text encoding or `textContent`.

**B. Rich-text description**

```text
Input:  <strong>Quan trọng</strong>
Output: Text rendered in bold
```

→ HTML sanitization per tag/attribute/URL allowlist.

| Need | Handling Approach |
| --- | --- |
| Name, label, error message | Text binding/encoding |
| Text-only comment | Text binding/encoding |
| Markdown | Markdown parser + sanitizer/content policy |
| Rich text editor | HTML allowlist sanitizer |
| App HTML email | Template autoescape for external data |
| Third-party HTML document preview | Separate origin/sandbox |
| Unrestricted arbitrary HTML | Reject without an appropriate trust boundary |

**Encoders keep data as text** and would strip rich formatting. **Sanitizers preserve a valid subset of markup**, but require careful configuration and testing.

## 34. Sanitization Uses a Parser and Allowlist, Not Just Regex

A rich HTML sanitizer should:

1. Parse HTML using a maintained library.
2. Retain only valid tags/attributes; do not merely strip `script`.
3. Block `on*` event handler attributes.
4. Validate URL schemes/destinations for `href`/`src`/`srcset` where present.
5. Restrict `style`, SVG/MathML/foreign content if unneeded.
6. Define iframe/form/embed/object/media policies.
7. Insert output only at an intentional sink.
8. Never concatenate raw input back **after** sanitization.
9. Test browser parsing edge cases and URLs.
10. Keep the library updated; consider re-sanitizing stored content when policy changes.

```mermaid
flowchart LR
    A[Raw rich HTML] --> B[Input size limits]
    B --> C[HTML parser + allowlist sanitizer]
    C --> D[Policy-controlled HTML fragment]
    D --> E[Controlled DOM insertion]
    F[URL/content policy] --> C
```

**Never write a regex finding/removing `<script>` as an HTML sanitizer.** Browser HTML parsers have numerous contexts and states that cannot be modeled by a few string replacements.

## 35. Markdown Can Become HTML

Markdown typically supports links, images, code fences, and sometimes raw HTML:

```markdown
**Quan trọng**: Xem [tài liệu](https://example.test/docs).
```

When converting user-supplied Markdown into HTML:

- Disable raw HTML if unnecessary.
- Sanitize rendered HTML per policy.
- Validate link/image schemes and destinations.
- Cap input/rendered size and nesting depth.
- Test that code fences render code literally without running scripts.
- Review plugins such as syntax highlighters and autolinkers.
- If previews use iframes, enforce an origin/sandbox policy.
- Do not copy rendered HTML between systems and assume it is trusted.

**Markdown-to-HTML is an interpreter transition.** Escaping all input before the parser can alter semantics; use a clear parse/sanitize/render pipeline instead.

## 36. HTML Email, PDF, WebView, and Previews Are Independent Sinks

The same `displayName` in the DB can flow into:

- HTML email.
- PDF generators using HTML templates.
- Admin dashboards.
- Helpdesk/ticketing viewers.
- Mobile WebViews.
- HTML exports.
- Third-party CMSs.

```text
DB: displayName = "<b>Lan</b>"
    ↓
HTML email template with autoescape
    ↓
Email client renders the exact string as text
```

**Never copy raw HTML fragments across systems assuming they share the same policy.** WebView/PDF renderers may support different script/network/file access capabilities and require dedicated isolation/resource controls.

## 37. Quoted Attribute Encoding Protects Syntax, Not Meaning

Some attributes remain risky even when values are properly quoted and encoded:

| Attribute | Remaining Issue |
| --- | --- |
| `value` in text input | May expose PII without authorization |
| `title`/`aria-label` | Misleading UI/privacy |
| `href` | URL scheme/host/redirect policy |
| `src`/`srcset` | Resource destinations, tracking |
| `class` | UI logic/class names that could be abused |
| `id`/`name` | DOM collisions and DOM clobbering |
| `style` | CSS parser/value policy |
| `onclick` | JavaScript source; never accept raw user data |
| `srcdoc` | Inner HTML document |
| `formaction` | URL/action semantics |

**DOM clobbering** can arise if users are permitted to create elements, especially with IDs/names that affect lookups on `DOM`/`window`/`form` collections. HTML attribute encoding **does not stop** users from choosing allowed DOM structures. Use trusted markup, constant selectors, and an appropriate sanitizer.

## 38. Entity Decoding and Second-Order DOM XSS

Suppose the server returns a properly encoded attribute:

```html
<div data-label="&lt;b&gt;Lan&lt;/b&gt;"></div>
```

Once the HTML parser processes it, `dataset.label` returns the text value `<b>Lan</b>`. If a component later assigns it to `innerHTML`, the text is parsed back into markup.

```javascript
const label = document.querySelector("div").dataset.label;

// UNSAFE: parsed a second time.
target.innerHTML = label;

// RIGHT when displaying plain text:
target.textContent = label;
```

**Once encoded in an attribute does not permanently stamp a string as safe.** Every time it is decoded or enters a new parser, the trust boundary and sink must be re-evaluated.

## 39. JSON in HTML: `<script type="application/json">` Still Involves the HTML Parser

Some SSR frameworks embed initial state:

```html
<script type="application/json" id="initial-state">
  USER_JSON_DATA
</script>
```

Even though `type="application/json"` prevents the script block from executing as JavaScript, **the HTML parser still detects the `</script>` closing tag**. Concatenating raw `JSON.stringify(object)` into HTML lets JSON carry strings that alter the HTML document structure.

Preferred approach:

1. Deliver data via a JSON API and read it with `fetch`/`response.json()`.
2. If SSR hydration is mandatory, use the framework serializer designed for **HTML-embedded JSON**.
3. Handle parser hazards such as `<` and script end-tags; do not rely solely on JSON quote escaping.
4. Never construct inline JS code with raw user string interpolation.
5. Never place secrets/authorization-only data into initial state.
6. Test page rendering with data containing HTML end-tag-like text.
7. Apply CSP and suitable caching/privacy policies.

**JSON serialization protects JSON syntax; putting JSON into HTML adds an HTML parser layer.** Regular HTML encoders also cannot be arbitrarily applied to JavaScript source while preserving valid data/execution.

## 40. CSP and Trusted Types: Defense in Depth

**Content Security Policy (CSP)** can restrict script sources and execution behaviors via HTTP response headers. A policy with proper nonces/hashes for app-owned inline scripts helps mitigate XSS.

**Trusted Types** on supported browsers can require applications to pass trusted typed values into selected DOM injection sinks, reducing the chance of arbitrary strings becoming HTML/script source.

However:

- CSP does not turn `innerHTML = untrusted` into a sound design.
- CSP `Report-Only` **only reports**, without enforcing.
- `unsafe-inline`/wildcards or overly broad policies weaken effectiveness.
- Trusted Types policies **do not sanitize on their own**; a policy creating trusted HTML from raw user input remains dangerous.
- Browser support and framework integration vary; do not rely on Trusted Types as the sole defense.
- An overly permissive default policy can defeat the goal.
- CSP does not block all forms of UI redressing/data exposure if the app builds wrong markup.

### Recommended Rollout Order

1. Eliminate unnecessary HTML/JS source string concatenation.
2. Use autoescaping/templates and safe DOM APIs.
3. If rich HTML is needed, apply an allowlist sanitizer.
4. Layer on CSP, Trusted Types, and sandbox/origin isolation per threat model.
5. Test in real browsers and monitor violation reports.
6. Do not log secrets/raw payloads simply because CSP reports a violation.

## 41. When Using a Manual HTML Encoder, Define the Helper's Contract

An internal helper named `escape` invites confusion:

```typescript
function escape(value: string): string {
  // ...unclear if it is for HTML, SQL, URL, or JS?
}
```

During review, ask:

- **Context:** HTML text or quoted attribute?
- **Encoding:** How are UTF-8/Unicode and malformed sequences handled?
- **Entity handling:** Is data already containing `&lt;` treated as raw or pre-encoded?
- **Null/type:** Could `null` unintentionally turn into the string `"null"`?
- **Markup trust:** Does the helper return a plain string or a safe-HTML wrapper?
- **Next sink:** Will it later be decoded/reinserted into an HTML parser?
- **Library version:** Which encoder is used, and is there a regression suite?
- **Attribute semantics:** Does it handle URLs, event handlers, CSS? If not, what must callers do?

Name functions explicitly, such as `encodeHtmlText` or `encodeHtmlAttributeValue`, and **never promise safety across all sinks**.

### Prefer APIs Over Helpers

```javascript
// Usually better than building a fragment string:
node.textContent = untrustedText;

// Rather than having to remember which encoder to use:
node.innerHTML = '<span>' + encodeHtmlText(untrustedText) + '</span>';
```

The first option reduces transitions through the HTML parser and is easier to test.

## 42. Taint Tracking: Data Passing Through the DB Is Not Automatically Trusted

A string can flow through:

```mermaid
flowchart TD
    A[External input] --> B[Validation]
    B --> C[Database]
    C --> D[REST/GraphQL API]
    D --> E[Browser component]
    E --> F{Sink}
    F -->|textContent| G[Text node]
    F -->|innerHTML| H[HTML parser]
    I[Safe HTML encoder / sanitizer] --> H
    J[Source provenance + review] --> F
```

Data in the DB may have been created by another user, a webhook, or a compromised integration. **Source provenance and input validation do not grant markup privileges at output.**

Check:

- Is stored raw text HTML-encoded in templates?
- Does an API return JSON that the client assigns directly to `innerHTML`?
- Does the admin dashboard bypass escaping to show "full" details?
- Do email/report exports use a different renderer?
- Is data passed into URL/CSS/JS contexts without policy checks?
- Is sanitizer output concatenated with raw content during post-processing?

**Every path to an HTML sink must have matching controls.** Never declare safety merely because one page was fixed.

## 43. Testing Encoders: Verify DOM Behavior, Not Just Entity Strings

When testing output encoding, assert:

1. If a user enters `<b>Lan</b>`, the UI displays the exact text.
2. The DOM contains **no new `b` element** created from the input.
3. A string containing `&` is neither dropped nor corrupted.
4. Single/double quotes do not break quoted attributes.
5. Entity-like text `&lt;` still renders literally when required.
6. Text with Unicode/emoji and combining characters is preserved.
7. Text with newlines obeys the display policy.
8. `null`/missing fields fall back without emitting raw markup.
9. The same data flowing through server render, client hydration, and export has no unencoded sink.
10. No other code path uses raw HTML helpers.

A unit test checking only for `"&lt;"` in the encoded string helps catch regressions, but **is not enough to prove the DOM creates no nodes/event handlers**. Use DOM tests or browser integration tests for critical cases.

## 44. Vitest + jsdom: Input Rendered as Text

Unit test example under jsdom:

```javascript
// @vitest-environment jsdom
import { describe, expect, it } from "vitest";

function renderComment(container, comment) {
  const paragraph = document.createElement("p");
  paragraph.textContent = comment;
  container.replaceChildren(paragraph);
}

describe("safe text rendering", () => {
  it("keeps markup-like input as text without creating elements", () => {
    const root = document.createElement("div");
    const input = '<span id="unexpected-element">Lan</span>';

    renderComment(root, input);

    expect(root.textContent).toBe(input);
    expect(root.querySelector("#unexpected-element")).toBeNull();
    expect(root.querySelectorAll("span")).toHaveLength(0);
  });

  it("preserves ampersand and entity-like text literally", () => {
    const root = document.createElement("div");
    const input = "Tom & Jerry &lt;3";
    renderComment(root, input);
    expect(root.textContent).toBe(input);
  });

  it("preserves quotes and Unicode in text", () => {
    const root = document.createElement("div");
    const input = 'Lan "A" & bạn 😀';
    renderComment(root, input);
    expect(root.textContent).toBe(input);
  });
});
```

**Limitation:** jsdom is not a full browser engine; this test verifies the behavior of `textContent` and DOM structure. Browser E2E tests are still needed for template rendering, URL handling, sanitizers, and CSP policies.

## 45. Testing Server HTML Encoding in Python

With `html.escape`:

```python
from html import escape

def render_paragraph(value: str) -> str:
    return "<p>" + escape(value, quote=True) + "</p>"

def test_html_text_encoding():
    value = '<em title="hello">Lan & bạn</em>'
    output = render_paragraph(value)

    assert "<em" not in output
    assert "&lt;em" in output
    assert "&amp;" in output
    assert "&quot;" in output

def test_entity_like_input_is_not_pre_trusted():
    output = render_paragraph("&lt;script&gt;")
    assert "&amp;lt;script&amp;gt;" in output
```

This test checks the HTML output string, not how a browser fully builds the DOM. For Django/Jinja/Flask, add integration tests on the **real template engine**, because autoescape configurations and `safe` flags may differ from unit helpers.

### Testing Quotes in Attributes

When using an attribute encoder, render:

```text
Input:    Lan" data-extra="unexpected
Expected: value remains a single attribute
```

**Do not only assert byte-level quote encoding**: parse the output with an HTML parser in the test and prove no unintended `data-extra` attribute is created.

## 46. Java/.NET/Go/PHP: Verifying the Right Encoder at Runtime

Stack test matrix:

| Runtime | API to Test | Invariant |
| --- | --- | --- |
| Java | `Encode.forHtmlContent` | Input does not create HTML tags |
| Java | `Encode.forHtmlAttribute` | Does not break out of quoted attributes |
| .NET | `HtmlEncoder.Default.Encode` | Raw text does not become markup |
| ASP.NET Razor | `@Model.DisplayName` | Autoencoding remains enabled |
| Go | `html/template.Execute` | Contextual encoding active |
| PHP | `htmlspecialchars` + flags | Quotes/ampersand/less-than encoded |
| Django | Template interpolation | No unintended `safe`/`autoescape off` |
| Jinja | HTML autoescape | Correct environment/template type |

Short Go example:

```go
package render

import (
    "bytes"
    "strings"
    "testing"
)

func TestRenderProfileEscapesMarkup(t *testing.T) {
    var out bytes.Buffer
    raw := "<strong>Lan</strong>"

    if err := RenderProfile(&out, raw); err != nil {
        t.Fatal(err)
    }

    if strings.Contains(out.String(), "<strong>") {
        t.Fatal("untrusted markup became raw HTML")
    }
    if !strings.Contains(out.String(), "&lt;strong&gt;") {
        t.Fatal("expected escaped markup text")
    }
}
```

**This test code assumes importing `RenderProfile` from the same package as section 30.** A large bypass payload is unnecessary; simple markup characters suffice to distinguish text from tags.

## 47. Browser E2E: Proving No Unintended Nodes Are Created

Playwright example against a test app seeded with a marker comment:

```javascript
import { test, expect } from "@playwright/test";

test("comment markup is displayed as text", async ({ page }) => {
  // Fixture: a comment with literal content
  // '<span id="injected-marker">demo</span>'.
  await page.goto("/comments/test-fixture");

  const comment = page.locator("[data-testid='comment-content']");
  await expect(comment).toContainText(
    '<span id="injected-marker">demo</span>'
  );

  await expect(page.locator("#injected-marker")).toHaveCount(0);
});
```

This test requires the application's fixtures/database and `baseURL`. When content varies by viewer, rerun under regular/admin roles and across email/preview paths if those renderers are separate.

### What E2E Tests Must Observe

- Does the content display literally?
- Does the DOM generate any unexpected elements/attributes?
- Do URL-bearing elements adhere to the scheme/host policy?
- Are there CSP violations or errors from broken escaping?
- Are there server-render vs. client-hydration mismatches?
- Does rich-text sanitization retain permitted formatting while stripping unsafe attributes?
- Can unauthorized users see private data?

**Never treat "no alert fired" as sufficient**: an application can suffer DOM structure injection or data leakage missed by execution-only checks.

## 48. Output-Context Testing Matrix

| Case | Output Sink | Expected Result |
| --- | --- | --- |
| `<b>Lan</b>` in displayName | HTML text | Renders text, no `b` tag created |
| `Tom & Jerry` | HTML text | Preserves `&` |
| `&lt;` as literal input | HTML text | Renders literal `&lt;`, not unexpectedly decoded to markup |
| Quotes `"` and `'` | Quoted attribute | Does not terminate attribute early |
| Input containing `=`/space | Unquoted attribute | Do not use unquoted layout for data |
| Dynamic attribute name | HTML builder | Client cannot choose attribute name |
| Event-handler-like input | `onclick` | Not concatenated into handler source |
| Disallowed URL scheme | `href` | Rejected or fallback policy applied |
| HTTPS URL to disallowed host | `href` | Rejected when host allowlist is enforced |
| URL with query containing `&` | `href` | URL policy then attribute encoding |
| Client-sent CSS declaration | `style` | Do not use raw CSS string |
| Numeric CSS size 12–24 | `element.style.fontSize` | Apply typed range, constant property |
| Raw HTML in comment | `innerHTML` | Do not insert; switch to `textContent` |
| HTML-like text in `data-label` | `dataset` | Can store text; use text sink when reading back |
| `</script>` in initial JSON | HTML-embedded JSON | Dedicated serializer or JSON API |
| String inside `<script>` source | JS context | Do not rely on HTML text encoder for protection |
| Raw HTML in iframe `srcdoc` | Inner HTML | Separate policy/sandbox/sanitization |
| HTML comment with closing marker | HTML comment | Avoid inserting raw untrusted data |
| SVG/MathML in rich content | HTML sanitizer | Reject if unneeded |
| `on*` event attributes in rich content | Sanitizer | Stripped per allowlist policy |
| Markdown raw HTML | Markdown renderer | Disable/sanitize per policy |
| Dangerous Markdown URL scheme | Link renderer | Do not create active URL |
| React ordinary JSX text | Browser DOM | Text escaped |
| React raw `dangerouslySetInnerHTML` | DOM parser | Blocked in code review/tests |
| Vue `v-html` with raw input | DOM parser | Unused unless sanitized |
| Django `\|safe` on user data | Server template | Never marked trusted |
| Razor `Html.Raw` on user data | Server template | Never bypasses encoding |
| Go `template.HTML` on user data | Server template | Never bypasses contextual escaping |
| External HTML email template | Email renderer | Data properly autoescaped |
| Preview/WebView | Rich HTML renderer | Origin/sandbox/content policy |
| Stored comment from another tenant | Admin UI | Still encoded, do not trust DB |
| Oversized input | Validation | Reject/cap per business rules, does not replace output encoding |
| Permissive CSP policy | Browser defense | Never rely on CSP as sole defense |
| Double-encoded entity | UI regression | Renders exact literal data |
| Output decoded then reinserted | DOM sink | Re-evaluate context, never raw `innerHTML` |

**The matrix must be applied to all real product renderers**: a value safe on the profile page might fail in email, notifications, PDF, or the admin dashboard.

## 49. Canonicalization, Entity Decoding, and Double Encoding

### Do Not Auto-Decode "for Better Display"

Suppose the user's original input is:

```text
&lt;script&gt;
```

If the application stores this exact string, displaying it as text must output **the literal characters `&lt;script&gt;`**, not decode it into markup structure.

When rendered by an autoescaping template, `&` is encoded:

```html
&amp;lt;script&amp;gt;
```

The browser displays the exact string the user submitted.

However, if middleware invokes an entity decoder before assigning `innerHTML`, it can turn text into markup. Therefore:

- Know exactly when entity decoding/HTML parsing occurs.
- Never decode input repeatedly without a contract.
- Never HTML-encode data before DB storage and then template-encode it again.
- Never use `html.unescape`, `decodeEntities`, or equivalents as a "data cleanup" step.
- If migrating legacy pre-encoded data, establish a clear **migration/canonicalization policy** instead of silently guessing per value.
- Test the full round trip: input → storage → API → HTML text → browser `textContent`.

**Double encoding usually corrupts display; double decoding or unsafe re-parsing can introduce vulnerabilities.** Distinguish the two phenomena.

## 50. Anti-Patterns to Look For During Code Review

Frontend warning signs:

```javascript
// AVOID with raw untrusted strings.
element.innerHTML = userDescription;
element.outerHTML = userDescription;
element.insertAdjacentHTML("beforeend", userDescription);
document.write(userDescription);
```

Template warning signs:

```text
React: dangerouslySetInnerHTML with raw user data
Vue: v-html with raw user data
Angular: bypassSecurityTrustHtml without a trust boundary
Jinja: |safe, Markup(raw_input)
Django: |safe, mark_safe(raw_input), autoescape off
Razor: Html.Raw(raw_input)
Twig: |raw
Thymeleaf: th:utext
Go: template.HTML(raw_input)
Server string building: "<div>" + raw_input + "</div>"
```

**Not every occurrence of these APIs is automatically a bug.** The output might be a developer-owned HTML fragment or sanitizer output. Reviewers must trace provenance and verify policy rather than concluding solely from function names.

Questions to ask immediately:

1. Where does the value come from, and can another user/tenant control it?
2. Is it being placed into text, an attribute, a URL, JS, CSS, a comment, or rich HTML?
3. Does it pass through the right context encoder? Is it decoded/re-parsed afterward?
4. Is a "safe" helper being used to bypass escaping?
5. Are CSP/Trusted Types being used as an excuse to inject raw HTML?
6. Does the same field appear on other pages, emails, or exports?
7. Do tests verify DOM structure rather than just "no alert fired"?

## 51. Case Study: Comments and Notifications on a Multi-Tenant Platform

A learning platform lets users post comments, displays lesson titles, sends notification emails, and lets admins view an audit dashboard.

### Legacy Design

- API only checks that comments do not exceed 2,000 characters.
- DB stores the raw comment.
- Lesson page uses `innerHTML` to display comments.
- Admin dashboard uses template `|safe` to "preserve formatting."
- HTML email concatenates comments into strings manually.
- A modal component copies `data-comment` into `innerHTML` when opened.
- `Content-Security-Policy` is configured but allows broad inline scripting.
- Tests only verify that comments are saved and returned in API JSON.

Risks:

- **Stored XSS** on the lesson page or dashboard.
- **DOM XSS** when the modal re-interprets data.
- HTML emails differ across renderers, easily breaking layout or displaying unintended data.
- Multi-tenant exposure if authorization is also missing.
- Length validation does not prevent markup injection.

### Improved Design

1. **Input:** `comment` is plain text with clear type/length/business policy.
2. **Storage:** Store literal text without pre-HTML-encoding.
3. **API:** Use a standard JSON serializer without inserting HTML entities into default payloads.
4. **Lesson page:** React JSX text or `textContent`; no `innerHTML`.
5. **Admin dashboard:** Server template autoescaping; no `|safe`.
6. **Modal:** Read data and assign `textContent`, no HTML parsing.
7. **Email:** HTML template engine with autoescape enabled for comments.
8. **Rich formatting:** If the product expands to Markdown, add a separate parser/sanitizer pipeline instead of switching everything to raw HTML.
9. **Links:** URL attributes enforce scheme/host policies and proper attribute handling.
10. **Authorization:** Users/tenants may read comments only per resource authorization, independent of output encoding.
11. **Defense in depth:** CSP and Trusted Types where supported, without sacrificing safe APIs.
12. **Testing:** Test markup-like input, quotes, ampersands, entity-like text, Unicode; test all renderers and admin paths.

```mermaid
flowchart TD
    A[User comment] --> B[Validation + AuthZ]
    B --> C[Store plain data]
    C --> D[JSON API]
    C --> E[Email template autoescape]
    D --> F[React JSX text / textContent]
    D --> G[Admin template autoescape]
    F --> H[Safe browser rendering]
    G --> H
    E --> I[Email client]
    J[Rich HTML optional] --> K[Parser + sanitizer + policy]
    K --> H
```

**Result:** A comment containing HTML-looking text renders literally everywhere; no path allows it to become markup or handler source outside design boundaries.

## 52. Encoding Does Not Replace Authentication, Authorization, or Privacy Policy

A value can be flawlessly HTML-encoded and **still must not be sent to the viewer**.

Example:

```json
{
  "email": "private@example.test",
  "salary": "confidential"
}
```

If a user from another tenant is unauthorized to receive these fields, encoding them as text does not fix the data exposure bug.

Separate layers:

- **AuthN:** Who is the caller?
- **AuthZ:** Is the caller authorized for this object/field?
- **Validation:** Does the value match type/length/grammar?
- **Output encoding:** Does the browser treat data as data rather than markup/source?
- **Logging privacy:** Is data leaked via logs/analytics/telemetry?
- **CSP/sanitization:** Does it reduce impact when rich content must be rendered?

**A good security review does not just hunt for `innerHTML`**, it also checks whether the caller is authorized to view the data placed on the page. XSS and data exposure are related yet independent security axes.

## 53. Common Misconceptions

| Misconception | Correct Understanding |
| --- | --- |
| "Just validate that input has no `<script>`." | XSS depends on output context; input filters do not replace encoders. |
| "HTML encoders work for JavaScript/CSS/URLs." | Each interpreter has its own syntax and policy. |
| "Escaping `<` is enough." | Ampersands, quotes, and context-specific syntax also matter. |
| "Encoders automatically rescue unquoted attributes." | Use quoted attribute values and the right encoder. |
| "Escaping the attribute makes `onclick` safe." | The browser still parses the handler value as JavaScript source. |
| "An encoded `href` is an approved URL." | A scheme/host/destination policy is still required. |
| "A string from the DB is trusted." | Stored data may still originate from external users. |
| "`JSON.stringify` protects initial state in HTML." | HTML script end-tag/parser hazards remain. |
| "HTML-encoding before saving is right." | Causes double encoding, breaks APIs, and fails other sinks. |
| "Having `innerHTML` is always a bug." | Valid with trusted/sanitized HTML; check provenance and policy. |
| "Sanitizers only need to strip script tags." | Event attrs, URL schemes, SVG/MathML, and complex markup remain. |
| "Markdown is plain text." | Parsers can produce HTML, links, and resource loads. |
| "React JSX is as dangerous as `innerHTML` by default." | Ordinary interpolation escapes text; raw HTML APIs need review. |
| "Angular `bypassSecurityTrustHtml` is a sanitizer." | It is a trust bypass, not a way to make raw strings safe. |
| "Django `\|safe` cleans data." | It marks data safe without sanitizing it. |
| "Razor `Html.Raw` just skips encoding once, harmlessly." | It can feed user-chosen markup directly to the HTML parser. |
| "Go `text/template` HTML-escapes like `html/template`." | The two packages have completely different security contracts. |
| "CSP blocks all XSS so escaping isn't needed." | CSP is defense in depth, with configuration/support/bypass nuances. |
| "Trusted Types cleans HTML automatically." | Policies creating trusted values must themselves be safe. |
| "No popup/alert means it's safe." | DOM structure injection and data leaks need no popup. |
| "Encoded text in `data-*` is trusted for any use." | When read back into a new sink, it must be re-controlled. |
| "Returning text safely means the user may view it." | AuthZ is independent of output encoding. |

## 54. HTML Encoder Review Checklist

- [ ] Identified all output contexts where untrusted strings are displayed?
- [ ] Distinguished HTML text, quoted attributes, URLs, JS, CSS, comments, raw HTML, and `srcdoc`?
- [ ] Rendered all HTML text via template autoescaping or text DOM APIs?
- [ ] Always wrapped attribute values in quotes with proper attribute encoding/binding?
- [ ] Kept tag names and attribute names app-owned, never from raw user input?
- [ ] Avoided concatenating raw user text into inline event handler attributes?
- [ ] Enforced a URL policy on `href`/`src`/`formaction` beyond HTML escaping?
- [ ] Kept untrusted strings out of `style` declarations and raw CSS source?
- [ ] Avoided inserting raw user strings into `<script>` / HTML-embedded JSON via bare `JSON.stringify`?
- [ ] Avoided using an HTML text encoder as a defense against SQL, command, LDAP, XPath, or prompt injection?
- [ ] Preserved original meaning in DB storage without blanket pre-HTML-encoding?
- [ ] Detected and prevented double encoding or decoding and re-parsing at another sink?
- [ ] Avoided assigning raw untrusted values to `innerHTML`/`outerHTML`/`insertAdjacentHTML` on the frontend?
- [ ] Preferred `textContent`/`createTextNode`/constant element names in DOM code?
- [ ] Continued treating data read back from `data-*`/`aria-*` as untrusted?
- [ ] Avoided React `dangerouslySetInnerHTML` for raw user data?
- [ ] Avoided Vue `v-html` with raw untrusted data?
- [ ] Avoided Angular `bypassSecurityTrust` APIs for user strings?
- [ ] Avoided Django/Jinja/Twig `safe`/`raw`/`autoescape off` outside a trust policy?
- [ ] Avoided Razor `Html.Raw` for inserting user strings?
- [ ] Used `html/template` for Go HTML output and avoided casting user input to `template.HTML`?
- [ ] Used PHP `htmlspecialchars` with explicit flags/encoding and quote escaping?
- [ ] Used context-accurate Java HTML text/attribute encoders?
- [ ] Used a maintained HTML sanitizer with tag/attribute/URL allowlists and tests if rich HTML is permitted?
- [ ] Applied raw HTML/link/image policies and proper sanitization for Markdown rendering?
- [ ] Established a threat model and origin/sandbox policy for SVG/MathML/iframe/`srcdoc`/HTML email/WebView?
- [ ] Treated CSP and Trusted Types as supplemental defense rather than replacements for escaping?
- [ ] Tested reflected, stored, and DOM paths, not just the current request?
- [ ] Verified in DOM tests that no new elements/attributes are created from input?
- [ ] Tested entity-like input, ampersands, quotes, Unicode, newlines, and long values?
- [ ] Checked public pages, admin pages, and email/preview paths with browser E2E tests?
- [ ] Tested the same data across SSR, hydration, JSON API, and DOM re-renders?
- [ ] Avoided logging raw malicious payloads/secrets into validation errors, audit logs, or analytics?
- [ ] Enforced field/object authorization before emitting private information?
- [ ] Required regression tests and code review for raw HTML escape hatches whenever adding components/templates?

## 55. Key Takeaways

An **HTML encoder** helps browsers treat data from untrusted sources as **text or attribute values** rather than markup/behavioral syntax. Its effectiveness depends on the **output context**.

Eight essential principles:

1. **Know the exact context:** HTML text, quoted attributes, URLs, JavaScript, CSS, comments, and rich HTML are different.
2. **Prefer safe APIs:** `textContent`, JSX interpolation, and framework/template autoescaping reduce the need to manually pick encoders.
3. **Keep HTML attributes safe:** Quote values, keep attribute names fixed, and use context-accurate encoders.
4. **Do not treat URLs/JS/CSS as HTML text:** They carry different semantics and policies; event handler source must never hold untrusted text.
5. **Encode at output:** Store business data as data; avoid pre-encoding, double encoding, and unsafe re-decoding.
6. **Rich HTML needs a sanitizer:** Permit a controlled subset of markup; never build regex `script` filters.
7. **Defense in depth:** CSP/Trusted Types/sandboxing, input limits, and authorization complement rather than replace output encoding.
8. **Test the DOM and every output path:** Stored/reflected/DOM, admin UI, email, previews, JSON hydration, browser E2E, and multi-tenant isolation.

**Most important invariant:** **Users may supply data content per contract, but must never be able to turn that data into HTML syntax, JavaScript/CSS source, unauthorized URLs, or an execution directive in the browser.**
