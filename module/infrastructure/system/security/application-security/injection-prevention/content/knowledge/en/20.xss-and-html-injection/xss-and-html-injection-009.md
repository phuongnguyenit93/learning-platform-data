# Output encoding after validation

## Learning objectives

After this lesson, you will be able to:

- Distinguish **input validation** from **output encoding** and explain why data valid under business rules can still create **Cross-Site Scripting (XSS)** or **HTML injection** if placed in the wrong context.
- Build a processing flow of **controlled parse/decode → normalize when needed → validate schema/permissions → store data values → encode/serialize at the output sink**.
- Choose appropriate protections for **HTML text, HTML attributes, URL attributes, JavaScript, CSS, and DOM APIs**; never use one generic `escape` function for every parser.
- Distinguish **output encoding for text** from **HTML sanitization for rich HTML** and **URL scheme/origin validation**.
- Use template autoescaping, DOM `textContent`, safe attribute APIs, serializers, and supplementary defensive controls such as **Content Security Policy (CSP)** and **Trusted Types** in their proper roles.
- Identify **double encoding** bugs, storing HTML entities too early, decoding after encoding, passing data across multiple contexts, and stored/DOM-based XSS.
- Design unit tests, integration tests, and code review checklists proving valid data **never becomes executable syntax** at the final sink.

This lesson belongs to the **XSS and HTML injection** chapter under module **SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION**. The module examines injection classes where untrusted data is interpreted as commands, queries, or executable syntax (SQL/NoSQL, OS command, LDAP, XPath, template, XSS, prompt injection). For this lesson, the boundary to protect is **data values → HTML/DOM/JavaScript/CSS/URL parsers on output**. No additional requirements from SPECIAL_NOTE.

## 1. Two distinct security questions

Suppose an application receives a display name:

~~~text
Name: <b>An</b>
~~~

If the contract permits any Unicode string up to 80 characters without NUL, this name **may be valid per business rules**. However, when printing the name onto an HTML page, `<` and `>` can be read by the browser as **HTML tag syntax** if the application inserts the data into the page unsafely.

Two questions must be answered independently:

1. **Validation:** Does the value match the business type, format, bounds, state, and permissions?
2. **Output encoding:** When placing the value into a specific output language, does it remain **data**, or can it become syntax interpreted by the browser/engine?

A value can pass step 1 yet fail step 2. Conversely, a properly HTML-escaped value can still violate business rules, carry a disallowed URL, or reference out-of-scope resources.

### Illustration

~~~html
<!-- UNSAFE if displayName is concatenated as raw HTML -->
<div class="name"><b>An</b></div>
~~~

If the intent is to **display the user's exact name**, the desired result is text:

~~~html
<!-- HTML-text-encoded value -->
<div class="name">&lt;b&gt;An&lt;/b&gt;</div>
~~~

The browser renders `<b>An</b>` as a **character string**, without creating a new `b` tag. This is the job of **HTML text encoding** at the output sink.

## 2. The nature of XSS and HTML injection

**HTML injection** occurs when untrusted content is fed into the HTML parser as unintended markup. Consequences can include altering layout, spoofing content, injecting forms/links, or corrupting DOM structure.

**Cross-Site Scripting (XSS)** is the class of issues where untrusted data is ultimately interpreted by the browser as script or unintended executable behavior within the page/origin's context.

Not every HTML injection automatically achieves JavaScript execution. Conversely, XSS can occur without a direct `script` tag—for example, when data enters an event handler, an executable URL scheme, a DOM API, or a JavaScript string.

| Phenomenon | Example of broken boundary | Impact to assess |
| --- | --- | --- |
| HTML injection | Raw user text into `innerHTML` | Markup/DOM modified |
| Reflected XSS | Query parameter into HTML response lacking encoding | Input reflected in browser |
| Stored XSS | Content saved in DB then rendered raw | Affects viewers of stored data |
| DOM-based XSS | Browser JS passes `location.search` into HTML sink | Bug occurs in client code |
| Unsafe URL | `href` from input passed only through HTML escape | Scheme may be dangerous or redirect outside policy |
| Unsafe JavaScript context | Input concatenated into script source | Data becomes part of JavaScript syntax |

**Core property:** Output encoding must address the **target parser**. Checking only “are there `<` characters?” is insufficient to catch every XSS path.

## 3. Proper pipeline: validate first, encode on output

~~~mermaid
flowchart TD
    U["HTTP / JSON / DB / file / API / AI"] --> P["Parse & decode per protocol"]
    P --> N["Deliberate normalization"]
    N --> V["Validate type, schema, range, business rules"]
    A["Authenticated principal"] --> Z["Authorization per resource/field"]
    V --> Z
    Z --> D["Controlled business data"]
    D --> S["Store/read data, never treat as HTML code"]
    S --> C{"What is the output sink?"}
    C -->|"HTML text"| H["HTML text escape / autoescape"]
    C -->|"HTML attribute"| AT["Quoted attribute + attr encoding"]
    C -->|"URL"| URL["URL policy + URL API + HTML attribute encode"]
    C -->|"JavaScript"| JS["Safe serializer or avoid inline script"]
    C -->|"DOM"| DOM["textContent / safe DOM APIs"]
    C -->|"Rich HTML"| SAN["Policy-based sanitizer"]
~~~

Recommended workflow:

1. **Parse and decode exactly once per protocol.** URL query parsers, JSON parsers, or form parsers handle their respective decoding.
2. **Normalize if required by contract.** E.g., Unicode NFC for usernames; must be consistent across validation, storage, and lookup.
3. **Validate data.** Type, length, enum, numeric value, URL policy, object structure; reject unknown fields per schema where appropriate.
4. **Authorization.** Check whether the principal has permission to read/edit the data or resource.
5. **Keep data as data.** Never store HTML entity strings as the sole canonical form of a username.
6. **On output**, determine the final parser/context and apply the matching encoder or API.
7. **Test browser behavior** and storage/output variants, rather than comparing only a single encoded string.

**Do not interpret “after validation” as “HTML-escape once when receiving the request and use forever.”** The same value may appear in HTML text, HTML attributes, JSON responses, logs, or URLs; each output needs its own representation.

## 4. What does validation do and not do?

Validation answers questions about the **data contract**.

Example display name:

~~~js
function validateDisplayName(input) {
  if (typeof input !== "string") {
    throw new Error("displayName must be a string");
  }

  const normalized = input.normalize("NFC");
  const length = [...normalized].length; // count by Unicode code points

  if (length < 1 || length > 80 ||
      /[\u0000-\u001f\u007f]/u.test(normalized)) {
    throw new Error("Invalid displayName");
  }

  return normalized;
}
~~~

This sample policy accepts characters like `<`, `>`, `&`, `"`, `'` provided they do not violate the display name contract. That can be the right choice for applications displaying technical content or names with special characters.

Points to note:

- `[...normalized].length` counts code points rather than user-perceived grapheme clusters; production code may need grapheme counters and byte limits.
- Normalize only when business rules specify clear rules. Unicode normalization can alter comparison/identifier matching results.
- If a field is an email, ID, enum, or number, apply **validation matching that field**; avoid trying to write one generic “anti-XSS” regex.
- If a field is **forbidden** from containing markup by product policy, you may reject markup, yet that **does not replace output encoding** at the sink.

**Validation does not understand on behalf of the browser.** A string passing a regex can still be dangerous if later concatenated into a URL attribute, JavaScript source, or HTML parser.

## 5. What is output encoding?

**Output encoding** converts syntactically significant characters in the **output context** into a representation the parser treats as **literal data**.

In the HTML text context, characters that typically need handling are:

| Data character | Common HTML representation | Why |
| --- | --- | --- |
| `&` | `&amp;` | Starts a character reference |
| `<` | `&lt;` | Can start a tag or markup |
| `>` | `&gt;` | Keeps representation consistent |
| `"` | `&quot;` | Needed in double-quoted attributes; many encoders handle it in text too |
| `'` | `&#39;` | Needed in single-quoted attributes; many encoders handle it in text too |

When rendering a sentence:

~~~text
Data:     5 < 8 & "An"
Encoded:  5 &lt; 8 &amp; &quot;An&quot;
Display:  5 < 8 & "An"
~~~

Users still **see the original data**; the browser does not parse the less-than sign as a new HTML tag.

**Crucial point:** Encoded output does not need to be string-identical across all libraries. Named or numeric entities may be used; the property to preserve is **semantics at the target parser**, not one single entity spelling.

## 6. Output context matrix

| Target/Context | Example output | Preferred handling | Insufficient approach |
| --- | --- | --- | --- |
| **HTML text node** | `<p>{{ message }}</p>` | Template autoescape / HTML text encoding | Input regex blacklist |
| **HTML attribute value** | `title="..."` | Fixed attribute, **always enclosed in quotes**, HTML attribute encoding | Simple HTML text encode for unquoted attributes |
| **URL in attribute** | `href="..."` | Validate protocol/origin, construct URL via API, then attribute encoding | Only URL-encoding or HTML-escaping |
| **JavaScript source** | Value inside `<script>` | Avoid inline injection; use serializer suited for JS+HTML context | Generic HTML escaping |
| **CSS context** | `style="..."`, dynamic stylesheet | Fixed property + typed value/allowlist; avoid raw CSS | HTML encoding |
| **DOM text** | Text on page | `textContent`, `createTextNode` | `innerHTML` |
| **DOM URL attribute** | `a.href` | URL policy + DOM API | Only `setAttribute` |
| **Rich HTML** | Description with `p`, `strong` tags | Allowlist-based HTML sanitizer + DOM policy | Encoding text when markup must be kept, or regex tag stripping |
| **JSON API** | `application/json` | JSON serializer + accurate Content-Type | Manually concatenating into HTML/JS strings |
| **Email HTML** | HTML email body | Corresponding HTML/URL policies | Trusting DB content as already clean |

This table is a map for **choosing defense mechanisms**. Always inspect the next usage step too: a JSON string safe when returned as `application/json` can become XSS if the client reads it and passes it raw to `innerHTML`.

## 7. HTML text context: the simplest case

Suppose a template:

~~~html
<article>
  <h2>Username</h2>
  <p><!-- Data displayed here --></p>
</article>
~~~

When data is displayed between two tags, use an **HTML text encoder** or the template engine's autoescape:

~~~html
<!-- Jinja2 template example: developer-approved source -->
<p>{{ display_name }}</p>
~~~

If `display_name` is `<b>An</b>`, the desired HTML output can be:

~~~html
<p>&lt;b&gt;An&lt;/b&gt;</p>
~~~

### What if not using a template engine?

The function below only illustrates the **HTML text escaping mechanism**, not a complete encoder library for every context:

~~~js
function escapeHtmlText(value) {
  if (typeof value !== "string") {
    throw new TypeError("Expected text");
  }

  const table = {
    "&": "&amp;",
    "<": "&lt;",
    ">": "&gt;",
    '"': "&quot;",
    "'": "&#39;"
  };

  return value.replace(/[&<>"']/g, ch => table[ch]);
}
~~~

Example:

~~~js
const data = '<img src=x onerror="alert(1)">';

console.log(escapeHtmlText(data));
// &lt;img src=x onerror=&quot;alert(1)&quot;&gt;
~~~

In an **HTML text context**, the output above renders as text content without spawning an `img` element.

**Implementation priority:** Use framework autoescaping or a maintained/verified encoder. Never copy a text encoder function and use it for JavaScript, URLs, CSS, HTML tag names, or event handlers.

## 8. HTML attribute context: place inside quotes

An attribute value has a separate parser context from HTML text. Example:

~~~html
<div title="User's name"></div>
~~~

Anti-pattern:

~~~js
// UNSAFE: quotes in userTitle can break attribute structure.
const html = '<div title="' + userTitle + '">View</div>';
~~~

With a **fixed attribute name** and **always-quoted value**, use appropriate HTML attribute encoding or template autoescaping:

~~~html
<!-- Developer-controlled source -->
<div title="{{ user_title }}">View</div>
~~~

Example data:

~~~text
User title:  An "Special" & Friend
HTML attr:   title="An &quot;Special&quot; &amp; Friend"
~~~

The browser decodes entities into the corresponding attribute value without spawning new attributes from quotes in the data.

### Specific rules

1. **Always use quoted attribute values**, even when current data has no spaces.
2. **Attribute names must be fixed or allowlisted.** Never let clients choose attribute names such as `onclick`, `style`, or `srcdoc`.
3. **Value encoding alone is insufficient for attributes with special semantics**: `href` and `src` need URL policies; event-handler attributes carry JavaScript context; `srcdoc` carries HTML document context.
4. For boolean attributes or enum attributes, generate via server logic rather than concatenating free-form strings.
5. When using frameworks, check how the engine handles unquoted, URL, event-handler, and raw-output escape hatches.

## 9. Why are unquoted attributes a trap?

This way of building HTML should be avoided:

~~~html
<!-- DISCOURAGED: unquoted dynamic value. -->
<div title={{ user_title }}></div>
~~~

Even if an encoder replaces angle brackets or quotes, **spaces, equals signs, and other tokenization rules** can split the value into new attributes if the template omits quotes and proper handling.

Verifiable policy:

- All dynamic attribute values use quotes.
- Attribute names are chosen in source code from an allowed set.
- Never construct markup from strings out of `req.query` or DB values.
- With component frameworks, use **property/attribute binding APIs** instead of HTML strings.

**Do not use HTML escaping to allow users to write entire attribute syntax snippets.** Encoding a value differs from granting control over attribute names or event handlers.

## 10. URL attributes: encoding does not replace URL policies

A link has two parsing layers:

~~~html
<a href="DYNAMIC DATA">Open link</a>
~~~

- The HTML parser needs to know **where the attribute value starts and ends**.
- The URL parser and browser need to know **scheme, origin, path, and navigation behavior**.

If data is a URL, HTML-escaping `&` and `"` alone does not block a **disallowed scheme**. You must **validate URL scheme and origin/destination policy**, then encode the value for the HTML attribute.

### Server-side URL policy example

~~~js
const APP_ORIGIN = "https://app.example";

function requireInternalHttpsUrl(raw) {
  if (typeof raw !== "string" ||
      raw.length < 1 || raw.length > 2048) {
    throw new Error("Invalid URL");
  }

  let url;
  try {
    url = new URL(raw, APP_ORIGIN);
  } catch {
    throw new Error("Malformed URL");
  }

  // Strict policy example: only URLs belonging to the app's origin.
  if (url.protocol !== "https:" ||
      url.origin !== APP_ORIGIN ||
      url.username || url.password) {
    throw new Error("External URL not allowed");
  }

  return url.toString();
}
~~~

When inserting the URL into a raw HTML string in a quoted context, **after URL validation** HTML attribute encoding is still needed:

~~~js
const approvedHref = requireInternalHttpsUrl(req.query.next);
const html = '<a href="' +
  escapeHtmlText(approvedHref) +
  '">Continue</a>';
~~~

A better approach uses a template or safe DOM API instead of concatenating HTML manually:

~~~html
<a href="{{ approved_href }}">Continue</a>
~~~

In the example, the server validated the URL before passing it into `approved_href`; the template autoescapes the attribute value under HTML settings.

**Note:** `APP_ORIGIN` is a hypothetical illustrative domain, not a configuration to copy verbatim. For permitted external links, define clear scheme/host allowlists, redirect policies, and appropriate `rel` attributes when opening new tabs.

## 11. URL encoding differs from HTML encoding

Two operations have different objectives:

- **URL component encoding** ensures a data value sits properly inside a path segment or query parameter; use `URL`/`URLSearchParams`/`encodeURIComponent` per position.
- **HTML attribute encoding** ensures the complete URL does not break `href="..."` structure.

Example building a query parameter:

~~~js
const url = new URL("/search", "https://app.example");
url.searchParams.set("q", "An & Binh");

console.log(url.toString());
// https://app.example/search?q=An+%26+Binh
~~~

If this URL is placed in an HTML attribute via template autoescape, characters needing protection in HTML are further handled for the **HTML context**.

**Do not confuse them:** `encodeURIComponent` does not verify scheme/origin and is not an HTML encoder. `escapeHtmlText` does not make a URL an allowed destination. The two layers must be combined in the right order.

## 12. Do not put user data directly into JavaScript source

This context is especially error-prone:

~~~html
<script>
  // UNSAFE if username is concatenated directly into JS string literal.
  const username = "RAW_DATA";
</script>
~~~

At least two parsers are involved here:

1. **The HTML parser** handles the `script` element and its termination condition.
2. **The JavaScript parser** interprets strings, quotes, backslashes, and source code.

Therefore **general HTML escaping is not an adequate defense for JavaScript source context**. In particular, whether a value can form a script-element-closing sequence at the HTML layer must be addressed even if JS string escaping is performed.

### Priority 1: Do not embed data via string concatenation

- Fetch from a JSON API with the right Content-Type.
- Pass data via DOM properties or context-appropriately encoded data attributes.
- Use a dedicated serializer provided by the framework rather than manually escaping select characters.

### Example: safer JSON bootstrapping

When embedding JSON in HTML is unavoidable, the server must **serialize JSON** and **prevent the HTML parser from treating JSON content as markup/script boundaries**.

~~~js
// Illustrates server-side serialization for script data block content.
function serializeForHtmlScriptData(value) {
  return JSON.stringify(value).replace(/</g, "\\u003c");
}

const initialData = {
  username: userDisplayName,
  theme: "light"
};

const safeJsonText = serializeForHtmlScriptData(initialData);
~~~

Server-managed template source:

~~~html
<script id="initial-data" type="application/json">SAFE_JSON_TEXT</script>
~~~

Here `SAFE_JSON_TEXT` is replaced with the **dedicated server-side serializer's output**, never raw input. Use an appropriate output path/trust type so the template engine does not accidentally double-escape JSON or insert unserialized source. Never let the client directly dictate script element content.

The client reads it as data:

~~~js
const node = document.getElementById("initial-data");
const data = JSON.parse(node.textContent);
const label = document.getElementById("username");

label.textContent = data.username;
~~~

Production solutions should prefer **framework-verified serialization helpers**, such as the corresponding JSON-to-script-context template helper. Never copy an HTML-escaped JSON string as if it were a valid JavaScript literal.

## 13. Jinja2: using `tojson` in the right place

Jinja2 provides the `tojson` filter to serialize values for appropriate HTML/script contexts. For example, when a page genuinely needs inline data:

~~~jinja2
<script>
  const pageData = {{ page_data | tojson }};
</script>
~~~

Ensure the template source is **developer-controlled** and the engine configuration/version meets requirements. `tojson` is designed to generate safe output in documented supported contexts, yet **should not be applied mechanically** everywhere.

Specifically, in **double-quoted HTML attributes**, appropriate quoting/escaping rules must apply; Jinja documentation notes `tojson` exceptions inside double-quoted HTML attributes. Rather than stuffing an object into an attribute, use a JSON API or a dedicated data block with an appropriate serializer.

If inline data is unnecessary, **avoid JS source context altogether**. That is usually an easier design to review.

## 14. CSS: escaped HTML does not stop style semantics

Data placed into CSS can alter styles or how the UI renders, even without leading to JavaScript execution in modern browsers.

Anti-pattern:

~~~js
// Do not let users choose free-form CSS declaration text.
element.setAttribute("style", req.body.rawStyle);
~~~

Approach suited for a narrow feature:

~~~js
const COLOR_BY_THEME = Object.freeze({
  normal: "#1f2937",
  warning: "#9a3412",
  success: "#166534"
});

function setThemeColor(element, themeKey) {
  if (typeof themeKey !== "string" ||
      !Object.hasOwn(COLOR_BY_THEME, themeKey)) {
    throw new Error("Theme not allowed");
  }

  element.style.color = COLOR_BY_THEME[themeKey];
}
~~~

If letting users set font size, accept a **bounded integer** and append the unit in code, never raw CSS:

~~~js
function setFontSize(element, px) {
  if (!Number.isInteger(px) || px < 12 || px > 32) {
    throw new Error("Invalid font size");
  }
  element.style.fontSize = String(px) + "px";
}
~~~

**Do not use `CSS.escape` as a generic filter for every CSS value**: it is primarily for CSS identifiers/selectors in supported APIs, not a substitute for policies on style declarations or CSS URLs. Prefer fixed properties, typed/allowlisted values, and DOM style APIs.

## 15. DOM APIs: use `textContent` instead of `innerHTML` for text

If data is only a string to display:

~~~js
// UNSAFE with untrusted content.
document.getElementById("message").innerHTML = userMessage;
~~~

Correct direction:

~~~js
const node = document.getElementById("message");
node.textContent = userMessage;
~~~

Or:

~~~js
const textNode = document.createTextNode(userMessage);
document.getElementById("message").appendChild(textNode);
~~~

With `textContent` and `createTextNode`, data is placed into the DOM as a **text node**, without being interpreted by the HTML parser as new elements.

### Creating structured HTML without concatenating markup

~~~js
function showUserMessage(parent, displayName, message) {
  const paragraph = document.createElement("p");

  const strong = document.createElement("strong");
  strong.textContent = displayName;

  paragraph.appendChild(strong);
  paragraph.appendChild(document.createTextNode(": " + message));
  parent.replaceChildren(paragraph);
}
~~~

This keeps HTML nodes fixed in code and places both dynamic values into text nodes.

## 16. List of DOM sinks to control

| API/Sink | Role | Risk if passed raw user content |
| --- | --- | --- |
| `element.innerHTML` | Parses HTML string | Produces unintended markup |
| `element.outerHTML` | Replaces element with HTML string | Similar HTML parser sink |
| `insertAdjacentHTML` | Parses/inserts HTML string | Can create DOM with dangerous elements |
| `document.write` | Writes HTML to document stream | Causes HTML injection/XSS depending on context |
| `Range.createContextualFragment` | Parses markup fragment | Raw HTML interpreted |
| `iframe.srcdoc` | HTML document source | Data becomes an HTML document |
| `eval`/`new Function` | JavaScript code source | Code injection |
| `setTimeout("code", ...)` in browser | String callback source | Can execute source |
| `element.textContent` | Text node | Suitable for ordinary text |
| `document.createTextNode` | Text node | Suitable for ordinary text |
| `document.createElement("p")` | Creates fixed tag | Safer when tag name is code-decided |
| `element.setAttribute("title", value)` | Value of fixed attribute | Suitable for title text; do not apply blindly to all attribute names |

**Never claim all `setAttribute` APIs are safe sinks.** If the attribute name is `onclick` or `srcdoc`, or an unvalidated URL is placed into `href`, risk remains.

## 17. setAttribute: safety depends on the attribute name

Relatively suitable example:

~~~js
const node = document.createElement("div");
node.setAttribute("title", userProvidedTitle);
~~~

The attribute name `title` is hardcoded. The API accepts the value as an attribute value without requiring manual HTML string concatenation.

However, these two examples still require separate policies:

~~~js
// DISCOURAGED: attribute name decided by client.
node.setAttribute(req.body.attributeName, req.body.value);

// INSUFFICIENT: URL must be validated for scheme/origin first.
link.setAttribute("href", req.body.url);
~~~

Right way for links:

~~~js
const link = document.createElement("a");
const approved = requireInternalHttpsUrl(userProvidedUrl);

link.setAttribute("href", approved);
link.textContent = "Continue";
~~~

Here the URL policy has been enforced; the DOM API needs no raw HTML string. With `target="_blank"`, add `rel="noopener noreferrer"` per policy and browser support needs, though that **does not replace URL scheme validation**.

## 18. When rich HTML is needed: sanitization, not plain-text encoding

A content editor may allow users to enter:

~~~html
<p>Hello <strong>An</strong></p>
~~~

If **HTML text encoding** is used, viewers see literal `<p>`, `<strong>` characters instead of formatted text. That is safe for **text-only**, yet fails rich HTML requirements.

In features genuinely permitting markup, an **HTML sanitizer** with explicit policy is needed:

- Which tags are allowed: e.g., `p`, `strong`, `em`, `ul`, `li`, `a`.
- Which attributes are allowed per tag.
- Which URL protocols/hosts are permitted in `href`/`src`.
- Which elements, event attributes, embeds, SVG/MathML, and inline styles are restricted.
- Policy for handling malformed HTML, entity encoding, and nested markup.
- Whether server-side, client-side, or both sanitizations stay consistent right before the sink.

Illustrative example showing the principle with DOMPurify in a trusted DOM environment with a managed version:

~~~js
// Assumes DOMPurify is imported/initialized properly for the environment.
const allowedHtml = DOMPurify.sanitize(untrustedRichHtml, {
  ALLOWED_TAGS: ["p", "strong", "em", "ul", "ol", "li", "a"],
  ALLOWED_ATTR: ["href", "title"]
});

// Use only after sanitizer/policy has been evaluated for this sink.
target.innerHTML = allowedHtml;
~~~

**Deployment warning:** When DOMPurify runs server-side, a compatible, up-to-date, properly configured DOM implementation is required; if content is **mutated after sanitization** before entering the sink, sanitizer guarantees can break. Neither a library name nor a one-time sanitization guarantees every downstream parser is safe. Test and maintain policies.

When a feature does not need rich HTML, **do not use a sanitizer just to allow `innerHTML`**; using `textContent` is simpler and easier to defend.

## 19. HTML sanitizers differ from tag-stripping regexes

An anti-pattern:

~~~js
// DO NOT USE as an XSS defense.
function removeTags(input) {
  return input.replace(/<[^>]*>/g, "");
}
~~~

This regex is not an HTML parser. HTML involves entity references, comments, attribute quoting, nested elements, malformed markup, and browser error-recovery behavior.

A reliable sanitizer must rely on **HTML parsing and an allowlist policy**, properly handling browser parsing quirks and URL/attribute semantics. In addition:

- If output must be text-only, use text nodes/encoding instead of homemade “tag stripping.”
- If rich text is needed, use a rich-text AST or verified sanitizer.
- Never run `decodeEntities` after sanitization and then feed into a raw HTML sink.
- Never add attributes/event handlers programmatically after sanitization without controls.
- Run regression tests when changing engines, sanitizers, browsers/runtimes, or policies.

## 20. Framework autoescaping: right context and right syntax

Modern templates/frameworks normally encode text values by default, yet **escape hatches** can bypass protections.

### Jinja2 / Flask

~~~jinja2
<!-- Application-approved source -->
<p>{{ comment }}</p>
~~~

With autoescaping enabled properly for HTML templates, `comment` renders as text. Avoid:

~~~jinja2
<!-- DO NOT USE for arbitrary user content -->
<p>{{ comment | safe }}</p>
~~~

The `safe` filter tells the engine the content is already trusted markup; misuse can create XSS.

### EJS (Node.js)

~~~ejs
<!-- Escaped output -->
<p><%= comment %></p>

<!-- Raw/unescaped output: do not use with user input -->
<p><%- comment %></p>
~~~

This is an important distinction when reviewing templates.

### Handlebars

~~~handlebars
<!-- Normally HTML-escaped for values -->
<p>{{comment}}</p>

<!-- Raw HTML, requires rich-content policy -->
<p>{{{comment}}}</p>
~~~

An engine having autoescaping **does not guarantee safety in every position**, especially URL schemes, CSS/JS contexts, dynamic attribute names, values marked safe, or values re-rendered as template source.

## 21. React and Vue: do not break default protections

In React, ordinary JSX treats text values as data:

~~~jsx
function Profile({ displayName }) {
  return <p>{displayName}</p>;
}
~~~

HTML-like strings entered by users render as text, not HTML markup in this position.

Risk appears when using the HTML escape hatch:

~~~jsx
// ONLY use with HTML sanitized per policy.
function UnsafeProfile({ rawHtml }) {
  return (
    <div dangerouslySetInnerHTML={{ __html: rawHtml }} />
  );
}
~~~

In Vue, use text interpolation/`v-text` for text content; `v-html` renders markup and requires a corresponding rich-HTML policy.

**Considerations that still apply even when frameworks auto-escape text:**

- URLs in `href`/`src` still need scheme/host policies.
- Never use raw HTML escape hatches with unsanitized data.
- Never build JS source/eval from values.
- Never trust content from APIs, databases, or AI merely because it is bound in a component.
- Check whether third-party components pass content through an HTML parser.

## 22. Stored XSS: validated on write still requires encoding on read

Common flow:

~~~text
User posts comment:
  "<b>An</b>"

API:
  Validate type, length, posting permission
  Store in database as text

Another user views comment:
  Load text from database
  Render into HTML/DOM

If rendered raw:
  HTML parser can treat data as markup

If rendered as text:
  String renders verbatim
~~~

This is where **stored XSS** occurs whenever a dangerous sink exists. **The database is not an “XSS filter.”** A value valid at save time remains untrusted data at render time.

Design approach:

1. Keep original text/structure matching business needs.
2. Revalidate if records are old and schemas/usage policies have changed.
3. Verify view permissions.
4. Encode **at every output**, matching the specific context.
5. Never reuse HTML-encoded text for JavaScript, URLs, CSS, or logs as if it were the original raw value.

## 23. Do not encode too early: double encoding and data loss

Suppose an app saves `Tom & Jerry` as:

~~~text
Tom &amp; Jerry
~~~

If the template autoescapes again, output can become:

~~~html
Tom &amp;amp; Jerry
~~~

Users see `Tom &amp; Jerry` instead of `Tom & Jerry`. This is **double encoding** and reflects confusing **output representation** with **canonical business data**.

Recommended design:

- In storage, store `Tom & Jerry` (or the corresponding structured data).
- When rendering HTML text, encode to `Tom &amp; Jerry`.
- When returning JSON, let the JSON serializer represent the exact original string.
- When placing into a URL query, encode as a query parameter.
- When sending to another system, handle per the **target protocol**.

**There is no single “sanitized” value suited to every context.** Strings marked safe/HTML in a framework must have controlled provenance and should not be reused arbitrarily.

## 24. Decoding after encoding can undo protection

A dangerous flow:

~~~text
Raw data has < character
   ↓
HTML-encoded to &lt;
   ↓
Another helper decodes HTML entities
   ↓
String reverts to containing <
   ↓
Passed raw into innerHTML
   ↓
HTML parser interprets as markup
~~~

This is an example of **out-of-order transformations**. The same can happen with URL percent-decoding, HTML entity decoding, or Unicode normalization placed **after** validation/escaping.

Principles:

1. Define explicitly which layer handles protocol decoding.
2. If normalizing, perform it deliberately **before validation** on the value to be used.
3. Encode for the **final sink**, never relying on an earlier escaping layer later decoded.
4. Avoid infinite repeated decoding loops to “reach the real data.”
5. Test end-to-end for inputs sent via JSON, query strings, forms, and stored data.

## 25. Canonicalization: one value, one policy

Two representations can look different before and after decode/normalize:

~~~text
HTTP query:        %3C
After URL decode:  <

HTML entity text:  &lt;
After HTML decode: <
~~~

An application might validate the **un-decoded string** yet consume the **decoded string** at the sink. That makes validation and output see two different values.

Good policy:

- Use standard framework parsers for URL queries, forms, or JSON.
- Do not write custom decoders/encoders when maintained APIs exist.
- Define which Unicode normalization applies and why.
- Check length by explicit criteria: bytes, code points, or grapheme clusters.
- Never double-decode strings simply out of “fear of multi-encoded input.”
- Test cases with `&`, `<`, quotes, Unicode, and encoded forms.

**Do not confuse:** Canonicalization manages data representation; it **does not replace** output encoding. Even perfectly normalized data still needs target-parser handling when entering HTML/JS.

## 26. Output encoding and Content-Type

Servers can return many document types:

- `text/html; charset=UTF-8`: browser parses as HTML.
- `application/json`: JSON data should be serialized with a JSON library.
- `text/plain; charset=UTF-8`: plain-text document needing no HTML markup.
- Other content types: XML, SVG, CSV, Markdown, file downloads… each with its own mechanisms and risks.

An API returning JSON must not concatenate raw text into HTML and declare it JSON. Conversely, a JSON string embedded inside `<script>` or an HTML attribute introduces an additional **HTML/JS context** to address.

When designing endpoints:

1. Pick the right Content-Type and serializer.
2. Prevent unexpected MIME-sniffing in controlled contexts; `X-Content-Type-Options: nosniff` can serve as an appropriate risk-reducing layer.
3. Never serve user uploads as active-content-capable HTML/SVG on a privileged origin when the contract only needs file download/text.
4. For user-controlled file uploads, consider separate origins, CSP/sandboxes, and `Content-Disposition` per policy.
5. Evaluate **the consumer's usage path**, not only the initial response.

## 27. CSP: supplementary defense, does not replace encoding

**Content Security Policy (CSP)** lets websites set policies on script sources and certain resource/execution behaviors. A strong CSP can reduce exploitability of some XSS, such as restricting script sources and blocking out-of-policy inline scripts.

Configuration guidance:

- Avoid enabling `unsafe-inline` and `unsafe-eval` unnecessarily.
- Prefer scripts with properly generated and managed nonces/hashes.
- Use directives restricting object embedding and base URLs.
- Use reporting to spot violations, yet never treat zero reports as proof of zero XSS.

**CSP does not replace output encoding or sanitizers**. An application can still suffer HTML injection, data leaks, or other DOM bugs under a strong CSP. CSP must be tested for compatibility with the real environment and browsers.

## 28. Trusted Types: controlling certain DOM sinks

**Trusted Types** is a mechanism on supporting browsers that can require sensitive DOM sinks to receive data types produced via trusted policies instead of raw strings.

Applications can pair Trusted Types with a sanitizer to reduce passing uncontrolled strings into `innerHTML` and corresponding sinks.

However:

- Not all browsers/runtimes support it identically.
- Trusted Types does not replace URL authorization, backend validation, or server-side template safety.
- If a Trusted Types policy returns raw input without sanitizing/validating, it provides no real protection.
- Monitor incompatible code areas and configure proper rollout/testing.

For displaying text, **`textContent` remains simpler** than using Trusted Types just to keep calling `innerHTML`.

## 29. End-to-end example: profile with valid displayName containing HTML characters

Designing a Node.js/Express application with EJS templates.

### 29.1. Receive and validate

~~~js
const express = require("express");
const app = express();

app.use(express.json({ limit: "16kb" }));

app.post("/profile", async (req, res, next) => {
  try {
    const displayName = validateDisplayName(req.body.displayName);

    // currentUser comes from verified authentication middleware.
    const principal = req.currentUser;
    if (!principal) {
      return res.sendStatus(401);
    }

    await profileRepository.updateOwnName(principal.id, displayName);

    return res.status(204).end();
  } catch (error) {
    next(error);
  }
});
~~~

The repository function and authentication middleware are **illustrative components**. Implement transactions, authorization, and error handling per your real codebase; never assume `req.currentUser` is safe simply from its property name.

Key point: **Store post-validation data values**, never pre-stored HTML entities.

### 29.2. Read and render

~~~js
app.get("/profile", async (req, res, next) => {
  try {
    const principal = req.currentUser;
    if (!principal) return res.sendStatus(401);

    const profile = await profileRepository.findOwnProfile(principal.id);
    if (!profile) return res.sendStatus(404);

    return res.render("profile", {
      displayName: profile.displayName
    });
  } catch (error) {
    next(error);
  }
});
~~~

Developer-managed `views/profile.ejs` file:

~~~ejs
<!doctype html>
<html lang="vi">
<head>
  <meta charset="UTF-8">
  <title>Profile</title>
</head>
<body>
  <h1>Profile</h1>
  <p>Display name: <%= displayName %></p>
</body>
</html>
~~~

EJS `<%= ... %>` uses escaping suitable for HTML text in this context. If the value is `<b>An</b>`, viewers see that exact string as text.

### 29.3. A change that breaks protection

~~~ejs
<!-- DO NOT USE with user-supplied data -->
<p>Display name: <%- displayName %></p>
~~~

`<%- ... %>` outputs raw content, allowing the browser to parse data as markup. Lesson: **successful validation never justifies skipping output encoding**.

## 30. Unit test for the HTML text encoder

The unit test goal is proving text is represented as data in an HTML text context:

~~~js
const test = require("node:test");
const assert = require("node:assert/strict");

test("HTML text encoding handles syntax characters", () => {
  assert.equal(
    escapeHtmlText('An & "<b>"'),
    "An &amp; &quot;&lt;b&gt;&quot;"
  );

  assert.equal(
    escapeHtmlText("Tom's <note>"),
    "Tom&#39;s &lt;note&gt;"
  );
});

test("preserves Unicode content", () => {
  assert.equal(
    escapeHtmlText("Hello, Bình"),
    "Hello, Bình"
  );
});

test("rejects non-string input", () => {
  assert.throws(() => escapeHtmlText(null), TypeError);
  assert.throws(() => escapeHtmlText({ value: "x" }), TypeError);
});
~~~

This unit test verifies only **the illustrative text-context function**. It does not confirm:

- All templates use proper escaping.
- Values are not decoded again later.
- URL attributes have valid schemes.
- Post-render DOM spawns no unintended elements/events.
- Authorization was checked.

Integration tests and browser-level behavior tests against real sinks are required.

## 31. Testing URL schemes and origins

Example with the URL policy from section 10:

~~~js
test("allows internal paths", () => {
  const url = requireInternalHttpsUrl("/help?q=An%20Binh");
  assert.equal(
    url,
    "https://app.example/help?q=An%20Binh"
  );
});

test("rejects out-of-policy URLs", () => {
  for (const candidate of [
    "javascript:alert(1)",
    "data:text/html,hello",
    "https://other.example/path",
    "//other.example/path"
  ]) {
    assert.throws(() => requireInternalHttpsUrl(candidate));
  }
});
~~~

Because the `URL` parser normalizes certain representations, tests should compare parsed fields (`protocol`, `origin`, pathname) or normalized URLs per contract rather than assuming every input spelling stays byte-for-byte unchanged.

For products supporting external links, replace the “internal origin only” condition with an approved policy: scheme, host, port, redirect destinations, and necessary restrictions. A rule like `hostname.includes("example")` is not a safe origin check.

## 32. Testing the DOM: textContent spawns no new tags

An integration/browser test can verify **DOM structure**, not just text output.

Suppose the UI has:

~~~html
<div id="message"></div>
~~~

And code:

~~~js
const message = '<img src=x onerror="alert(1)">';
const container = document.getElementById("message");

container.textContent = message;
~~~

Expected:

~~~text
container.textContent === message
container.querySelector("img") === null
~~~

Because data becomes a **text node**, no new `img` element is created from the value.

### Why are browser tests valuable?

An HTML-encoded string may look fine in a unit test yet later be:

- Retrieved by another component and fed into `innerHTML`.
- Passed to a formatter calling an HTML entity decoder after escaping.
- Reused by a client-side helper constructing another attribute/URL.
- Bypassed by a template raw-output escape hatch.
- Re-processed by a third-party Markdown/HTML library.
- Turned from a JSON response into an HTML string by client script.

Testing DOM structure and browser behavior catches these intermediate steps.

## 33. Comprehensive test suite by output context

| Context | Sample input | What to verify |
| --- | --- | --- |
| HTML text | `<b>An</b>` | Renders literally, creates no new `b` tag |
| HTML text | `Tom & Jerry` | No entity/double-encoding bugs |
| Quoted attribute | String with `"`, `'`, spaces | Creates no new attributes |
| Unquoted attribute | Value with spaces | Code generates no dynamic unquoted attributes |
| URL href | Out-of-allowlist scheme | Rejected before output |
| URL query | `An & Bình` | Query parameter accurate after URL serialization |
| JavaScript data | String with tag/script-like text | JSON serialized properly for JS/HTML context, does not break data block |
| DOM text | HTML-looking string | Creates no new elements/events |
| DOM HTML sink | Raw value passed to `innerHTML` | Path eliminated or sanitized per policy |
| Rich HTML | Tags outside allowlist | Stripped or turned into text per policy |
| CSS | Invalid color/unit values | Rejected |
| JSON response | HTML-like string | Valid JSON, accurate Content-Type |
| Stored value | Comment in database | Always encoded when displayed |
| Double decode | URL/HTML-encoded value | Not decoded after escaping then parsed raw |
| Framework raw escape hatch | `safe`/`<%-`/triple braces | Never used with unsanitized data |
| Cross-tenant | User A views B's content | Denied independently of encoding |
| AI output | AI-suggested HTML/JS-like string | Not automatically trusted as markup/script |
| CSP/Trusted Types | DOM sink with policy | Does not alter code's data/syntax boundaries |

## 34. Code review: trace from source to sink

A reviewer can apply this sequence:

1. **Enumerate sources:** HTTP, query, form, JSON, cookies, localStorage, DB, files, webhooks, queues, partner data, AI.
2. **Determine trust level:** who can edit the value, who may view it, and who may author markup?
3. **Inspect validation:** types, enums, bounds, normalization, URL policies, resource permissions.
4. **Locate sinks:** template output, HTML text/attributes, JS strings, CSS, DOM HTML APIs, script data blocks, URLs/redirects.
5. **Identify final parser:** HTML, URL, JavaScript, CSS, JSON, or sanitizer.
6. **Check encoding/serialization:** framework defaults used, context-accurate, raw outputs avoided.
7. **Check post-encoding transforms:** decoding, re-rendering, template compilation, Markdown conversion, DOM rewriting.
8. **Check downstream consumers:** does an API client consume JSON as raw HTML?
9. **Check authorization:** is displayed data/resource within the caller's permissions?
10. **Write regression tests:** DOM structure, URL policy, stored data, Unicode, double-encoding, and browser behavior.

### High-priority code indicators

| Code indicator | Why review? |
| --- | --- |
| `element.innerHTML = userValue` | Raw data interpreted by HTML parser |
| `insertAdjacentHTML(..., data)` | A new HTML fragment is parsed |
| `document.write(data)` | Can write dynamic HTML source |
| `<%- comment %>` or triple braces | Bypasses autoescaping |
| Jinja `|safe` on user data | Marks unverified content as HTML |
| `dangerouslySetInnerHTML` / `v-html` | Requires rich HTML sanitizer policy |
| `href="{{ user_url }}"` | Are URL scheme/origin verified? |
| `onclick="{{ value }}"` | Event handler is JS context, not just attribute text |
| Raw JSON concatenated into `<script>` | JS/HTML parsers may handle differently from data |
| `decodeEntities(encoded)` before `innerHTML` | Escaping may be reversed |
| `replace(/<[^>]*>/g, "")` | Regex is not an HTML sanitizer |
| Stored HTML entities in DB | Prone to double-encoding or wrong-context reuse |
| `style="..."` from input | Can create out-of-contract CSS declarations |
| `iframe.srcdoc = data` | Data becomes an HTML document |
| AI-generated text passed to HTML sink | Source is not inherently trusted |

## 35. Common mistakes

1. **“Validated so escaping is unnecessary.”** Validation decides whether data is valid, not how browsers parse it.
2. **“Just strip `<`.”** XSS can occur in attributes, URLs, JavaScript, or DOM sinks without requiring a direct script tag.
3. **“HTML-encode on input then store in DB.”** Causes double encoding, data loss, and wrong-context use later.
4. **“One escape function suffices for HTML, URL, CSS, and JS.”** Each parser has different rules.
5. **“HTML autoescape fully protects `href`.”** Does not replace scheme/origin URL validation.
6. **“Attributes are quoted so any attribute name is safe.”** Dynamic event handlers or `srcdoc` remain dangerous.
7. **“JSON.parse/JSON.stringify stops XSS everywhere.”** JSON is a data format; embedding in script/HTML requires extra context rules.
8. **“CSP alone is enough.”** CSP reduces risk; it does not fix HTML parsers receiving raw user content.
9. **“Trusted Types makes `innerHTML` safe with any string.”** Requires a proper policy/sanitizer; browser support varies.
10. **“Rich HTML can be sanitized with regex.”** HTML parsing is complex and needs a maintained sanitizer.
11. **“DOMPurify guarantees safety even after modifying the sanitized string.”** Post-sanitize mutations can introduce new bugs.
12. **“Data in the DB is trusted.”** A user may have saved it earlier.
13. **“Output-encoded strings can be copied straight into JavaScript.”** Context changed, encoder must change.
14. **“Just check that no popup appears.”** Dangerous behavior does not have to show a popup.
15. **“No script tags means no XSS.”** DOM sinks, event handlers, and URL semantics can create other paths.
16. **“XSS prevention equals proper authorization.”** XSS and access control are independent bug classes.
17. **“AI content was generated internally so it is trusted.”** AI outputs can contain markup/code-like text or suffer prompt injection.
18. **“Output encoding corrupts original data.”** It is **context-specific representation on output**, not mutating the business identity of the data.

## 36. Self-practice scenarios

**Scenario A — Display name containing HTML.** An API validated max length 80; then used `innerHTML` to render `<b>An</b>`. Is this safe enough?

*Analysis:* Not yet. The name is business-valid yet treated as markup by the HTML parser. Use `textContent` or template HTML text escaping.

**Scenario B — HTML-escaped URL.** Backend built `href` from input, replaced `"` with entities, yet did not check scheme. Sufficient?

*Analysis:* No. Attribute encoding preserves HTML structure, not allowed URL destinations. Apply URL scheme/origin policy then encode for the output context.

**Scenario C — Stored HTML entities.** DB holds `Tom &amp; Jerry`; template autoescapes and users see `Tom &amp; Jerry`.

*Analysis:* Double encoding caused by storing output representation instead of raw data. Store text `Tom & Jerry`; encode on render.

**Scenario D — JSON into script.** Code concatenates a JSON-serialized object directly into `<script>` source without considering the HTML parser. What risk?

*Analysis:* JSON serialization alone is insufficient for all script embedding contexts. Use a script/HTML serializer or avoid inline via a JSON API.

**Scenario E — Rich text.** Users need bold text and lists, yet the team HTML-encodes everything.

*Analysis:* Safe for text-only yet fails rich-content needs. Use a rich-text AST or allowlist-based HTML sanitizer and control URLs/attributes.

**Scenario F — React text.** JSX uses `<p>{comment}</p>` with no raw HTML escape hatches.

*Analysis:* In normal text positions, the framework renders data as text. Still review URLs, CSS, data passed to other helpers, and permissions.

**Scenario G — Using Jinja safe.** Template `{{ comment | safe }}` with user comment, even though input length was validated.

*Analysis:* Can create HTML injection/XSS because `safe` disables HTML escaping. If only text is needed, remove `safe`; if rich HTML is needed, use a sanitizer/policy.

**Scenario H — Decode after escape.** Backend HTML-encodes then frontend decodes entities before assigning `innerHTML`.

*Analysis:* The decode step broke the boundary. Use `textContent` or avoid routing through a raw HTML sink.

**Scenario I — Cross-tenant bug.** HTML templates escape accurately, yet the API returns another tenant's private comments.

*Analysis:* This is an authorization failure, not XSS. Enforce data permissions before rendering.

**Scenario J — Custom CSS.** Users send raw `styleText` to pick colors. The team HTML-escaped before placing into the style attribute.

*Analysis:* HTML escaping does not constrain the CSS language. Use color enums, fixed properties, and typed values.

**Scenario K — AI-generated text.** A model returns strings containing markup; UI assigns to `innerHTML` trusting it as “internal summary text.”

*Analysis:* AI output is not inherently trusted for the HTML parser. Render via text nodes or a sanitizer if rich HTML is genuinely needed.

**Scenario L — Good CSP yet raw rendering.** CSP blocks many scripts, yet users inject fake forms via HTML injection.

*Analysis:* CSP does not solve all forms of HTML injection/phishing. Preserve the data→markup boundary with output encoding/sanitization.

## 37. End-of-lesson checklist

- [ ] Input data has explicit **schema, type, length, normalization, and business validation**.
- [ ] **Authorization** enforced per principal, resource, tenant, and field before returning data.
- [ ] Output handled at the **final sink**; “validated” data is never treated as HTML/JS/CSS-safe automatically.
- [ ] For **HTML text**, template autoescape/HTML text encoder or DOM `textContent` is used.
- [ ] For **HTML attributes**, fixed attribute names, quoted values, and appropriate encoders are used.
- [ ] No dynamic unquoted attributes, event-handler attributes, or `srcdoc` generated from user input.
- [ ] For **URLs**, protocol/scheme and origin/host are checked per policy, built with URL APIs, then encoded when put in HTML attributes.
- [ ] For **JavaScript**, avoided concatenating raw strings into source; preferred JSON APIs, proper serializers, or context-matched data blocks.
- [ ] For **CSS**, allowed only fixed properties and typed/allowlisted values; no raw stylesheets/declarations.
- [ ] For **DOM**, untrusted text never enters `innerHTML`/`outerHTML`/`insertAdjacentHTML` or other HTML parsing sinks.
- [ ] When **rich HTML** is required, a maintained sanitizer and HTML allowlist policy are used; no tag-stripping regexes.
- [ ] Inspected framework escape hatches: Jinja `safe`, EJS `<%-`, Handlebars triple braces, React `dangerouslySetInnerHTML`, Vue `v-html`.
- [ ] HTML entities are not pre-encoded for storage as canonical data; double encoding avoided.
- [ ] No decode/normalize or raw-render steps occur after output encoding that alter safety semantics.
- [ ] Reviewed Content-Type, response serialization, and how clients consume returned JSON.
- [ ] CSP/Trusted Types used as **defense in depth**, not substitutes for output encoding and URL policies.
- [ ] Unit tests exist for HTML text/attr encoders and URL validation per contract.
- [ ] Integration/browser tests observe **DOM structure**, not only response strings or popups.
- [ ] Tested stored XSS, DOM-based XSS, Unicode, encoded input, double-decoding, nested output, and URL attributes.
- [ ] Access control tested independently of XSS; users cannot view out-of-tenant data even when escaped.
- [ ] Data from databases, CMS, files, partners, admins, queues, or AI continues to be treated as **untrusted at the sink**.
- [ ] Any changes to templates, sanitizers, frontend frameworks, browsers/runtimes, or render pipelines have regression tests.

## 38. Key takeaways

- **Validation** checks whether data **meets its contract**; **output encoding** ensures data remains a **literal value at the target parser**. Both **complement rather than replace each other**.
- **Encode at the output sink after data is parsed/validated**; never HTML-escape all inputs and store them permanently as entities.
- **HTML text, quoted attributes, URLs, JavaScript, CSS, and DOM** are distinct contexts. Pick APIs/encoders per the **final context**, not one generic `escape` function.
- **URL policy + attribute encoding** are two independent layers; HTML-escaping a URL does not make a dangerous scheme an allowed destination.
- **Text-only** should use template autoescape or `textContent`; **rich HTML** needs an appropriate sanitizer/allowlist. Avoid raw HTML sinks when features do not need them.
- **Double rendering, decoding after encoding, and reusing encoded data in the wrong context** can erase protection or corrupt data.
- **CSP, Trusted Types, least privilege, and authorization** are supporting layers; they do not fix an HTML/JS sink receiving unintended raw data.
- Stored DB data, AI-generated content, or already-validated data **still requires output encoding** every time it reaches a new HTML/DOM/JS sink.
