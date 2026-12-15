# Never mark untrusted HTML safe: preserving the boundary between data and HTML code

## 1. Why must untrusted HTML never be marked “safe”?

In systems displaying web content, users commonly enter **names, comments, product descriptions, articles, email signatures, or rich-text content**. These values are **data**, even when the string itself contains HTML-like characters such as `<b>`, `<a>`, or `<script>`. Template engines or UI frameworks typically **escape** data before inserting it into HTML, ensuring the browser renders characters literally instead of interpreting them as application-authored markup.

Vulnerabilities appear when developers use an API or flag declaring a string **“already safe”** to **bypass escaping**, while the value can still be controlled by users, partners, uploaded documents, databases, or AI models. The browser can then parse HTML from an untrusted source; if the content can produce scripts/event handlers/dangerous URLs, the application can suffer **Cross-Site Scripting (XSS)** or HTML injection.

Example with Jinja2:

```jinja2
{# Displaying text: autoescaping handles HTML characters. #}
<p>{{ comment }}</p>

{# DANGEROUS if comment is user-supplied and unsanitized: #}
<p>{{ comment | safe }}</p>
```

The `safe` filter does not check whether `comment` is genuinely safe. It **changes how the template engine treats the value**: data is treated as trusted markup, so HTML escaping is skipped at that spot. Across other frameworks, APIs like `mark_safe`, `html_safe`, `raw`, `dangerouslySetInnerHTML`, or `bypassSecurityTrustHtml` create similar issues when misused.

**Core principle:** Never promote an untrusted string to *trusted/safe HTML* merely to preserve formatting or fix display glitches. If content is only text, **keep it as text and let the framework escape it**. If business logic genuinely permits an HTML subset, **sanitize per explicit policy before rendering HTML**, control the display context, and test the output.

### Learning objectives

After this lesson, you will be able to:

1. Explain the differences among **HTML escaping**, **HTML sanitization**, and **marking safe**.
2. Recognize escaping-bypass APIs in Jinja2, Django, Rails, React, Vue, Svelte, and Angular.
3. Distinguish XSS, HTML injection, server-side template injection (SSTI), and adjacent boundaries.
4. Design separate processing paths for **plain text** and **rich-text HTML** according to data trust provenance.
5. Control URLs, attributes, SVG, CSS, HTML fragments, and DOM contexts when sanitizing.
6. Write negative tests ensuring unapproved HTML can never be rendered as executable code.

## 2. Trust boundary: where does a text string become DOM syntax?

An application may receive a comment and display it to many users:

```mermaid
flowchart TD
    A["User / webhook / file / DB / AI output"] --> B["Parse + validate data"]
    B --> C{"What type of display is required?"}
    C -->|"Plain text"| D["Text value + framework autoescaping"]
    C -->|"Permitted rich HTML"| E["Allowlist-based HTML sanitizer"]
    E --> F["Sanitized HTML fragment only"]
    D --> G["HTML / DOM output"]
    F --> G
    C -->|"Mark untrusted input safe"| X["Skip escaping on unvetted data"]
    X --> Y["HTML injection / XSS risk"]
    G --> H["Browser interprets per context"]
```

At least three distinct responsibilities exist here:

- **Input validation:** Is the comment a valid string within length, encoding, and creation/editing permission bounds?
- **HTML output handling:** Should the comment display as text or allow HTML fragments? Where are framework escaping or sanitizers applied?
- **Authorization:** Which content may the user edit, which resources may the viewer access, and does the render include another tenant's data?

Never say “the input went through the backend so it's safe”: a comment saved using a SQL prepared statement **is still untrusted data** when read back for display. SQL parameterization prevents SQL injection at write time, yet **does not turn that string into trusted HTML**.

### The most critical boundary

| String state | Example | What is permitted? |
| --- | --- | --- |
| **Untrusted text** | Username, comment, title | Pass into text nodes or autoescaping templates |
| **Untrusted rich HTML** | WYSIWYG editor content, partner-imported HTML | Parse and sanitize per policy before inserting as HTML |
| **Sanitized HTML fragment** | Output of configured and tested sanitizer | Can enter an **appropriate HTML-fragment sink**, not assumed suitable for every context |
| **Trusted application markup** | Developer-written/reviewed HTML literals | Can render directly in application-owned templates/source |
| **Trusted script/style/URL** | Content for another interpreter | Needs a different policy; HTML-fragment sanitization does not make it safe for JS/CSS/URL |

The keyword `safe` in APIs is usually an **assertion by the programmer**, not a system automatically proving content is clean. Therefore, security reviews must locate the **concrete justification and provenance** behind every value marked “safe.”

## 3. Distinguishing escaping, sanitization, and “marking safe”

### 3.1. HTML escaping: displaying data as text

When `"<b>Hello</b>"` is inserted into an **HTML text context** using output encoding, special characters are represented as HTML entities:

```text
Input:          <b>Hello</b>
HTML-escaped:   &lt;b&gt;Hello&lt;/b&gt;
Browser shows:  <b>Hello</b> (as characters, not a b tag)
```

Output encoding ensures `<` in data is not read as starting an HTML element. In many template engines and UI frameworks, this is the default mode when rendering a **string value** in the right position. Preserve this default for names, text comments, ordinary descriptions, and API values.

### 3.2. HTML sanitization: allowing a controlled markup subset

A rich-text editor may need to support `<strong>`, `<em>`, `<p>`, `<ul>`, and links. Escaping everything would show users raw HTML tags instead of formatting. In this case, an **HTML sanitizer built for untrusted content** can parse the DOM/HTML and keep only policy-permitted elements, attributes, and URLs.

Example product policy:

- Allow `p`, `strong`, `em`, `ul`, `ol`, `li`, `br`, `a`.
- Allow only `href` with appropriate schemes, such as `https:` or contract-accepted relative paths.
- Disallow event attributes like `onclick`, `onerror`; disallow `script`, `iframe`, or elements/mechanisms deemed risky for the feature.
- Disallow arbitrary styles, SVG/MathML, or special URL schemes unless needed and separately controlled.

Sanitizers must be kept updated and tested against real browser/server environments. **A homemade regex stripping `<script>` is not a reliable HTML sanitizer**: HTML parsers have many rules for entities, attributes, fragments, malformed markup, and namespaces.

### 3.3. Mark safe: bypassing the escaping mechanism

`mark_safe`, `|safe`, `html_safe`, or equivalents typically change only the **value's trust status in the framework**. If the value has not been sanitized, this strips away a defensive layer; it **does not sanitize on its own**.

```text
Untrusted input
   ├─> Render as text + escaping              → preferred for text
   ├─> Sanitize HTML via allowlist, then render → used for permitted rich text
   └─> Mark raw input as safe                 → loses escaping layer; XSS risk
```

A sanitized string may fit an **HTML fragment** sink, yet should not be reused verbatim in `<script>`, CSS, URLs, or a new template/expression source. **Safety always depends on the final context**, not a global “safe” label valid everywhere.

## 4. Autoescaping is neither a sanitizer nor SSTI protection

Three concepts often confused:

1. **Autoescaping:** automatically encoding output values for HTML or an engine-supported context by default.
2. **Sanitization:** inspecting, removing, or transforming untrusted markup per permitted element/attribute/URL policy.
3. **SSTI prevention:** preventing untrusted data from becoming **template source** compiled and executed by the template engine.

Jinja2 example:

```python
from jinja2 import Environment

env = Environment(autoescape=True)
template = env.from_string("<p>{{ comment }}</p>")

untrusted = "<b>Hello</b>"
assert template.render(comment=untrusted) == (
    "<p>&lt;b&gt;Hello&lt;/b&gt;</p>"
)
```

With fixed template source, `comment` is strictly a **context value**, never re-parsed by Jinja2 as source. HTML autoescaping protects the text context. Yet if a program concatenates `comment` into source **before compiling**, SSTI—a **server-side** injection class—can appear. Enabling autoescape or omitting `|safe` **does not fix** compiling template source from user input.

Conversely, using a fixed template with `{{ comment | safe }}` can create **XSS** without SSTI. These are two distinct boundaries:

| Boundary | Question | Core defense |
| --- | --- | --- |
| **Server template source** | Is input concatenated into template source before parsing? | Fixed templates + context values |
| **Browser HTML/DOM** | Does output contain user-controlled HTML rendered as markup? | Context-appropriate HTML escaping or sanitization |
| **Script/URL/attribute** | Does the final value enter JavaScript, URLs, or special attributes? | Contextual encoding, value policies, and proper DOM APIs |

During testing, a string containing `{{ 7 * 7 }}` demonstrates SSTI in Jinja2 source; a string containing HTML tags tests HTML output. **Never use a single probe to rule on both vulnerability classes.**

## 5. Common “safe/raw HTML” APIs to recognize

| Platform | Escaping-bypass or HTML-insertion mechanism | Implication with untrusted input |
| --- | --- | --- |
| **Jinja2 / Flask** | `|safe` filter; `markupsafe.Markup` | Marks string as trusted HTML, skipping autoescape for that value |
| **Django templates** | `mark_safe(...)`, `safe` filter | Marks string safe for HTML output even if unsanitized |
| **Ruby on Rails** | `raw(...)`, `html_safe` | Inserts string into HTML output as markup without text escaping |
| **React** | `dangerouslySetInnerHTML` | Passes HTML string to DOM sink; React does not sanitize for you |
| **Vue** | `v-html` directive | Renders raw HTML instead of escaped text interpolation |
| **Svelte** | `{@html ...}` | Renders raw HTML; does not sanitize by default |
| **Angular** | `bypassSecurityTrustHtml(...)` | Explicitly bypasses Angular's protective HTML sanitizer |
| **Handlebars** | Triple-stash `{{{value}}}` or `SafeString` | Skips escaping normally applied by double-stash |
| **DOM APIs** | `innerHTML`, `insertAdjacentHTML` | Feeds string to HTML parser; requires sanitization/trusted input |

**There is no single API to “make a string safe HTML” across all frameworks.** Safe mechanisms are typically **bypasses or trust assertions**, not independent validation steps. Because API names often contain “safe” or “trust,” it is even more critical to trace **where the marked string came from**.

### Fast code-review sweep

Search for occurrences of `safe`, `Markup`, `mark_safe`, `html_safe`, `raw`, `dangerouslySetInnerHTML`, `v-html`, `{@html}`, `bypassSecurityTrustHtml`, `SafeString`, `innerHTML`, and equivalent helpers. At each call site, trace **the inserted value's provenance** and **the policy applied beforehand**.

Do not assume every occurrence is a bug: developer-managed HTML literals or HTML fragments accurately sanitized for a specific context can be valid use cases. Never treat variable names like `safeHtml`, `trustedContent`, or `sanitizedBody` as proof of protection; verify where the value is constructed.

## 6. Jinja2 and MarkupSafe: understanding `|safe` accurately

In Jinja2, autoescaping can be enabled per environment/template type. With `Environment(autoescape=True)`, ordinary variables are escaped when rendered to HTML. The `safe` filter tells the engine the value **is permitted to be inserted as markup**.

```python
from jinja2 import Environment

env = Environment(autoescape=True)
source = "<section>{{ comment }}</section>"
template = env.from_string(source)

untrusted = "<strong>Note</strong>"
escaped = template.render(comment=untrusted)

assert escaped == (
    "<section>&lt;strong&gt;Note&lt;/strong&gt;</section>"
)
```

Changing the template to:

```jinja2
{# UNSAFE if comment is untrusted. #}
<section>{{ comment | safe }}</section>
```

allows `<strong>` to render as real HTML. Yet **any other markup the browser permits parsing can also pass through**, including dangerous constructs if input is user-controlled. Never add `|safe` just because “HTML is showing up as weird literal tags”: that usually signals escaping is working properly.

### Is MarkupSafe.Markup a sanitizer?

No. A `markupsafe.Markup` object attaches **trusted HTML markup** semantics to a value. Wrapping an unsanitized string in `Markup(untrusted_html)` does not strip malicious tags/attributes:

```python
from markupsafe import Markup
from jinja2 import Environment

env = Environment(autoescape=True)

untrusted_html = "<em>Hello</em>"

# DO NOT use with unsanitized user HTML:
unsafe_marked = Markup(untrusted_html)
result = env.from_string("{{ body }}").render(body=unsafe_marked)
assert result == "<em>Hello</em>"
```

This example uses `em` purely to demonstrate **escaping bypass** without needing script execution. In real code, `Markup` strings passed across layers must have **explicit provenance**: application-owned HTML literals, or HTML that passed through a controlled sanitizer.

### Do not confuse HTML escaping with other output contexts

`Markup` pertains primarily to HTML handling within the MarkupSafe ecosystem. Never assume a string escaped as HTML text is automatically safe in CSS, JavaScript, or URLs. Let templates insert values in their proper contexts; specifically avoid putting `|safe` around JavaScript/JSON/URL strings not handled by their own rules.

## 7. Django and Rails: `mark_safe`, `format_html`, `html_safe`, `raw`

### Django: `mark_safe` merely declares a value trusted

Django templates normally enable autoescaping for output values. `django.utils.safestring.mark_safe` turns a string into an object treated as safe HTML, preventing the engine from escaping it in templates.

```python
from django.utils.safestring import mark_safe
from django.utils.html import format_html

def unsafe_badge(untrusted_label: str):
    # UNSAFE: injects value into HTML then marks the whole thing safe.
    return mark_safe("<strong>" + untrusted_label + "</strong>")

def safe_badge(untrusted_label: str):
    # format string is an application-owned literal;
    # format_html escapes untrusted_label before inserting into markup.
    return format_html("<strong>{}</strong>", untrusted_label)
```

Here `format_html` fits the need for **fixed markup + untrusted text**. It escapes ordinary arguments per HTML semantics before building the HTML fragment. However, if a caller mistakenly flagged an untrusted argument as `SafeString` beforehand, this check can be bypassed. Therefore **never mark input safe in another layer and expect `format_html` to fix it**.

An anti-pattern:

```python
from django.utils.html import strip_tags
from django.utils.safestring import mark_safe

def unsafe_html(untrusted_html: str):
    # DO NOT use strip_tags as a security HTML sanitizer.
    return mark_safe(strip_tags(untrusted_html))
```

`strip_tags` is not designed to guarantee HTML content is safe for skipping escaping. If only text is needed, let templates autoescape, or use APIs converting HTML to text explicitly while **still preserving output encoding**. If rich HTML is needed, pick a reliable sanitizer, configure a policy, and test separately.

### Ruby on Rails: `html_safe` and `raw` do not validate input

In Rails view templates, ordinary string variables are HTML-escaped under current rendering mechanics. A developer might try to “fix” HTML tags rendering literally by calling `raw` or `html_safe`:

```erb
<%# Preferred for plain-text comments: %>
<p><%= comment.body %></p>

<%# UNSAFE if comment.body has not passed a sanitizer: %>
<div><%= raw(comment.body) %></div>
<div><%= comment.body.html_safe %></div>
```

Rails offers HTML helpers (such as `sanitize`) that can process HTML per policy; using them requires understanding versions/configs, tag/attribute/scheme policies, and usage contexts. **Never call `html_safe` on user data just because it contains `<br>` tags.** For text with line breaks, use line-rendering components/helpers rather than enabling arbitrary HTML.

### Common ground across template engines

A value wrapped in a type like `SafeString` or `Markup` can pass through multiple helpers without being escaped again. This is why you must trace **who created the trusted label**, rather than looking only at the final render line. Variable names like `trusted_html` prove no sanitization; actual verification traces back to policies and raw inputs.

## 8. React: text interpolation differs from `dangerouslySetInnerHTML`

React renders a string inside JSX via text/escaping mechanisms without interpreting it as a new JSX template:

```tsx
type Comment = { body: string };

function PlainComment({ comment }: { comment: Comment }) {
  // Even if comment.body contains "<img ...>", React treats it as text.
  return <p>{comment.body}</p>;
}
```

By contrast, `dangerouslySetInnerHTML` passes an HTML string into the DOM in a way that crosses the text boundary:

```tsx
function UnsafeComment({ comment }: { comment: Comment }) {
  // UNSAFE when body is user-controlled and unsanitized.
  return <div dangerouslySetInnerHTML={{ __html: comment.body }} />;
}
```

The API name accurately warns of its nature: **React does not sanitize an HTML string passed to `dangerouslySetInnerHTML`**. If the product supports rich-text HTML, a strict sanitization pipeline is required.

### React example with an HTML sanitizer

The example below assumes the project has installed and configured a maintained version of **DOMPurify**:

```tsx
import DOMPurify from "dompurify";

type RichCommentProps = {
  untrustedHtml: string;
};

function RichComment({ untrustedHtml }: RichCommentProps) {
  const sanitized = DOMPurify.sanitize(untrustedHtml, {
    ALLOWED_TAGS: ["p", "strong", "em", "ul", "ol", "li", "br", "a"],
    ALLOWED_ATTR: ["href", "title"],
  });

  return <div dangerouslySetInnerHTML={{ __html: sanitized }} />;
}
```

What matters is not memorizing this exact configuration for every product, but **using a dedicated sanitizer, business-matched allowlists, and passing the result straight to the HTML-fragment sink**. Real systems must also govern URL schemes/protocols and destination links; never expand `ALLOWED_TAGS`/`ALLOWED_ATTR` on ad-hoc requests without risk assessment.

**Example limitations:**

- DOMPurify has defaults guarding many HTML XSS vectors, yet safety depends on version, config, DOM implementation, and usage.
- When sanitizing **on a Node.js server**, merely importing DOMPurify is insufficient in many environments; a supported, up-to-date DOM implementation is normally required. Never use outdated DOM implementations with known parsing flaws.
- Never modify sanitized HTML by concatenating raw input afterward; adding untrusted attributes/content can **reintroduce XSS**.
- Never pass HTML sanitized as an HTML fragment into `<script>`, `style`, URLs, or another interpreter thinking it is “cleaned.”
- A comment policy might only need plain text; when HTML is unneeded, **not using `dangerouslySetInnerHTML`** is the lowest-risk choice.

## 9. Vue, Svelte, and Angular: do not confuse raw rendering with regular bindings

### Vue: interpolation is safer than `v-html` for text

```vue
<script setup lang="ts">
defineProps<{
  comment: string;
  sanitizedRichHtml: string;
}>();
</script>

<template>
  <!-- Normal comment: rendered as text. -->
  <p>{{ comment }}</p>

  <!-- Only use with HTML processed by a sanitizer per policy. -->
  <div v-html="sanitizedRichHtml"></div>
</template>
```

The `v-html` directive renders raw HTML; **it does not verify whether data was sanitized**. Renaming an API string to `sanitizedRichHtml` creates no defense. When comments are plain text, always prefer interpolation.

### Svelte: `{@html ...}` needs protected sources

```svelte
<script lang="ts">
  let comment = "<b>User-entered content</b>";
  let sanitizedRichHtml = "<strong>Approved content</strong>";
</script>

<!-- Ordinary text: framework escapes. -->
<p>{comment}</p>

<!-- Raw HTML: ensure sanitizedRichHtml has trusted provenance. -->
<div>{@html sanitizedRichHtml}</div>
```

Here `sanitizedRichHtml` is illustrative; in production there must be a sanitization step and matching policy. Svelte does not protect HTML content when you explicitly request raw insertion with `{@html}`.

### Angular: do not call `bypassSecurityTrustHtml` to silence warnings

Angular provides sanitization for certain DOM bindings, such as `[innerHTML]` in HTML context. When developers call `DomSanitizer.bypassSecurityTrustHtml`, they explicitly declare the content **already trustworthy enough** to skip that control.

```typescript
import { DomSanitizer, SafeHtml } from "@angular/platform-browser";

class ExampleComponent {
  untrustedHtml = "<b>Provided by API</b>";

  constructor(private sanitizer: DomSanitizer) {}

  unsafeBypass(): SafeHtml {
    // UNSAFE if untrustedHtml is not vetted:
    return this.sanitizer.bypassSecurityTrustHtml(this.untrustedHtml);
  }
}
```

```html
<!-- Angular sanitizes HTML context per framework rules. -->
<div [innerHTML]="untrustedHtml"></div>

<!-- DO NOT use return value of unsafeBypass() as proof of safety. -->
<div [innerHTML]="unsafeBypass()"></div>
```

Never bypass sanitizer warnings with `bypassSecurityTrustHtml` just to retain out-of-policy tags/styles. If rich text requires a specific HTML subset, build a sanitizer/policy verified against business requirements. Angular also distinguishes multiple security contexts like URL, resource URL, style, and HTML: **HTML processed by the framework for one sink is not automatically safe when moved to another sink**.

### Comparison table

| Framework | Plain text | Raw HTML requiring special caution |
| --- | --- | --- |
| React | `<p>{text}</p>` | `dangerouslySetInnerHTML` |
| Vue | `{{ text }}` | `v-html` |
| Svelte | `{text}` | `{@html text}` |
| Angular | `{{ text }}` | Trust-bypass mechanisms; `[innerHTML]` applies HTML-context sanitizer |

Across all four, the control boundary is not component or variable names. It lies in **whether the framework is told to create a text node or parse an HTML string**, and whether that string was processed under the right policy before entering the HTML parser.

## 10. DOM APIs: `textContent` and `innerHTML` have different meanings

In vanilla JavaScript, how data is assigned to the DOM directly impacts XSS:

```js
function showPlainText(container, untrustedText) {
  // Creates a text node; does not parse HTML from data.
  container.textContent = untrustedText;
}

function unsafeShowHtml(container, untrustedHtml) {
  // UNSAFE if value is unsanitized.
  container.innerHTML = untrustedHtml;
}
```

When application-controlled structured markup is needed, use DOM APIs to create elements and text:

```js
function showLabel(container, label) {
  const strong = document.createElement("strong");
  strong.textContent = label; // label always stays data.
  container.replaceChildren(strong);
}
```

This pattern requires no sanitizer because **HTML structure is decided by code**. Still, when setting attributes like `href`, `src`, or others, check the attribute's semantics: creating elements via DOM APIs does not make `javascript:` URLs safe.

**Avoid** `insertAdjacentHTML`, `outerHTML`, HTML parsers, or string concatenation to insert raw user content when business logic only needs text. HTML-inserting sinks all share the behavior of letting the browser **parse data as markup**, regardless of API name.

## 11. Sanitization must match HTML context, not a list of regexes

### 11.1. HTML parsers handle diverse input forms

HTML is more than simple open/close tags. A sanitizer must understand **entities, nested tags, unquoted attributes, malformed markup, namespaces, SVG/MathML, and how browsers repair DOM**. That is why approaches like:

```js
// DO NOT use this regex as a security HTML sanitizer.
const result = input.replace(/<script.*?>.*?<\/script>/gi, "");
```

cannot be considered a reliable defense. XSS does not require `<script>` tags, and alternate HTML representations break regex assumptions. Use a maintained sanitizer library with an appropriate DOM/HTML parser model.

### 11.2. Allowlisting tags, attributes, and schemes

A minimal policy for comments usually needs only presentational elements (`p`, `b`, `strong`, `em`, `ul`, `ol`, `li`, `br`). If links are allowed, control `href` and accept only contract-approved schemes/hosts. Disallow event-handler attributes (commonly starting with `on...`), iframes, or complex behavioral attributes when unneeded.

**Do not arbitrarily permit** `style`, `srcdoc`, `iframe`, `form`, `base`, SVG/MathML, or resources able to reach external origins without dedicated assessment. An HTML subset safe for **rich text** is not necessarily suitable for rendering arbitrary embedded documents.

### 11.3. Do not modify post-sanitization strings with raw input

```js
const sanitized = DOMPurify.sanitize(untrustedHtml);

// UNSAFE: concatenating HTML from an untrusted source after sanitization.
const unsafeCombined = sanitized + untrustedFooterHtml;
```

If adding a footer, render it as a **text node or data through a safe renderer**, or sanitize the final composite fragment. In rich-text editors, also evaluate plugins/postprocessors that mutate the DOM after sanitization; a plugin inserting raw HTML can break the boundary even when the initial sanitizer ran properly.

### 11.4. Sanitizer and DOM runtime must stay updated

Outdated sanitizer or DOM implementation versions may harbor parsing bugs; overly broad custom configurations can also disable safe defaults. Lock dependency versions in release pipelines, track patches, and retest whenever changing browsers, sanitizers, editors, or input formats.

No single immutable allowlist fits every application. Policies must stem from the **exact level of HTML genuinely needed** and specific display paths.

## 12. Trust provenance: proving why an HTML fragment may render

Instead of asking “is this variable named `safeHtml`?”, ask **“Who decided it is safe, under which policy, at what time, and for which sink?”**. This is *provenance* and *trust boundary* analysis.

An auditable path for rich text:

```mermaid
flowchart TD
    A["Untrusted rich HTML from user/DB/queue"] --> B["Parse exact format and enforce quota"]
    B --> C["Maintained sanitizer + HTML policy"]
    C --> D["Sanitized HTML fragment"]
    D --> E{"Is target an HTML fragment sink?"}
    E -->|"Yes"| F["Render raw fragment via framework API"]
    E -->|"No: JS/CSS/URL/DSL"| G["Do not reuse; handle separately per context"]
    A -.-> X["Mark raw value safe directly"]
    X --> Y["Bypasses output encoding; XSS risk"]
```

A strong provenance record identifies:

- **Source:** user, partner, CMS, database, file upload, or AI-generated content.
- **Data type:** plain text, rich HTML fragment, Markdown, URL, JSON, or template source.
- **Policy:** sanitizer/version/allowlist applied; whether links, images, or styles are permitted.
- **Final context:** HTML text, HTML fragment, attribute, URL, JavaScript, CSS, email, or PDF.
- **Permissions:** creation/editing/approval rights and per-tenant viewing rights.
- **Lifecycle:** where content is modified, concatenated, or re-rendered.

**Never apply one global “safe” label across all contexts.** An HTML fragment sanitized for an article body cannot safely be dropped into an unquoted attribute, a JavaScript string, a CSS declaration, or a template source structure.

### Using types to clarify intent, not replace runtime checks

In TypeScript, an application can define a *branded type* to reduce accidentally passing unsanitized strings to HTML sinks:

```ts
import DOMPurify from "dompurify";

declare const sanitizedHtmlBrand: unique symbol;
type SanitizedHtmlFragment = string & {
  readonly [sanitizedHtmlBrand]: true;
};

function sanitizeCommentHtml(raw: string): SanitizedHtmlFragment {
  const html = DOMPurify.sanitize(raw, {
    ALLOWED_TAGS: ["p", "strong", "em", "br", "a"],
    ALLOWED_ATTR: ["href", "title"],
  });
  return html as SanitizedHtmlFragment;
}

function buildRichComment(raw: string): SanitizedHtmlFragment {
  return sanitizeCommentHtml(raw);
}
```

This is an **API design aid**, not an independent security boundary. TypeScript types are erased at runtime; a developer can cast with `as` or JSON data can bypass types at runtime. Therefore **only trusted sanitizer functions should construct this type by convention**, while code review, lint rules, and integration tests catch reckless type casts. Never trust a client API field self-declaring `isSanitized: true`.

### Avoid “mark safe then pass across many layers”

A `Markup` or `SafeString` object carries special status within a framework; when serialized to JSON, caches, queues, or transferred across frameworks, that status can change or be interpreted differently. Recipients need **explicit data contracts and sink-side checks**, never assuming content is permanently safe because an upstream service tagged it.

If sanitizer policies change, legacy content saved under an older policy may need to be **re-sanitized before output**. Distinguish stored raw content (requiring strict access controls) from sanitized HTML fragments meant for a specific display field; caching clean outputs can aid performance yet demands policy-upgrade strategies and preventing accidental raw-field reads.

## 13. URLs, attributes, JavaScript, and CSS: each sink has its own rules

Enabling HTML escaping **does not determine URL semantics**. For example, a URL string can carry a disallowed scheme even if its quotes were HTML-escaped. Two issues must be addressed:

1. **HTML syntax safety:** data cannot break out of attribute/text context.
2. **Semantic safety:** are the URL, style, resource source, and browser action permitted by policy?

### Links: parse URLs and check policy, not just encode

```js
const APPROVED_HOSTS = new Set(["docs.example.org"]);

function approvedDocumentationUrl(rawUrl) {
  let url;
  try {
    url = new URL(rawUrl);
  } catch {
    throw new Error("INVALID_URL");
  }

  // Example policy: absolute https URLs and approved hosts only.
  if (url.protocol !== "https:" ||
      !APPROVED_HOSTS.has(url.hostname) ||
      url.username !== "" ||
      url.password !== "") {
    throw new Error("URL_NOT_ALLOWED");
  }
  return url.href;
}

function createDocsLink(rawUrl, label) {
  const a = document.createElement("a");
  a.href = approvedDocumentationUrl(rawUrl);
  a.textContent = label; // Never parse label as HTML.
  a.target = "_blank";
  a.rel = "noopener noreferrer";
  return a;
}
```

This example illustrates a **very narrow URL allowlist** for a product with one approved documentation host; it does not imply every app must use that exact host. Another policy might allow internal relative URLs or multiple hosts, defined explicitly. **Never allow `javascript:`, `data:`, or other schemes merely because HTML was escaped**. Also check redirects and access destinations when URLs are fetched by the backend — which additionally involves SSRF/network policies.

### HTML attributes: let frameworks create quoted attributes

A framework's element/binding APIs attach **values as data**, yet sensitive attribute values still need policies. Avoid string concatenation such as:

```js
// UNSAFE: value injected into markup syntax.
container.innerHTML = '<a href="' + untrustedUrl + '">View</a>';
```

Replace with DOM `createElement`, `textContent`, and URL validation as above. Similarly, event-handler attributes starting with `on...` are **browser-side code execution sites**; never accept free-form attribute names and values into the DOM merely because they were HTML-escaped.

### JavaScript and CSS are not HTML text

Never put untrusted strings directly into **JavaScript code** via string concatenation or `|safe` in templates:

```html
<!-- ANTI-PATTERN: interpolating text into script source as raw HTML. -->
<script>
  const message = "USER_CONTENT_INSERTED_HERE";
</script>
```

In real applications, pass data via **embedding-appropriate JSON serialization**, or through data bindings/DOM APIs supported by the framework, avoiding manually constructing script source. When embedding JSON in HTML, account for closing script tags, serializer/template helper escape rules, and CSP.

CSS has its own syntax, URLs, and display-altering power. If users may only select colors or sizes, accept **enums/ranges or bounded CSS values**, never raw `style` attributes or stylesheets. Being a sanitized HTML fragment **does not make CSS source safe**.

### `iframe srcdoc`, SVG, and MathML

`srcdoc` is a separate HTML document parsed by the browser; it cannot be treated like an ordinary text attribute. SVG/MathML have distinct namespaces, attributes, and HTML DOM interactions; sanitizers need matching configuration and testing. For basic comments/rich text, the lower-risk solution is **disallowing these constructs** unless genuinely required by the feature.

## 14. Stored, reflected, and DOM-based XSS: which data is being marked safe?

A string can reach an HTML sink via several paths:

| XSS type | Common data path | Defense point |
| --- | --- | --- |
| **Reflected XSS** | Query/body/header → server renders straight into response | Template escaping or sanitize when HTML is needed |
| **Stored XSS** | User posts comment → saved in DB → shown to others | Read data stays untrusted; escape/sanitize on output |
| **DOM-based XSS** | URL fragment/query/local data/API → browser JS → `innerHTML`/raw sink | Use `textContent`/safe DOM APIs or sanitized fragments |

**Stored XSS** is especially dangerous because payloads can render repeatedly to many different users, including admins. Receiving, storing, and reading data from a database **does not alter its trust provenance**.

### Second-order XSS example

```text
User A submits comment with markup
    ↓
Backend stores in DB via prepared SQL
    ↓
A report-export job reads comment from DB
    ↓
Template uses |safe or mark_safe directly
    ↓
User B opens HTML report
    ↓
Browser parses markup from User A
```

SQL parameterization protects the **write statement**, yet does not handle HTML context at **display time**. Likewise, CSVs, emails, Markdown files, CMS imports, or LLM outputs can carry untrusted content to future HTML rendering sinks.

### Rich text and Markdown

A WYSIWYG editor can store raw HTML; on display, sanitize per policy. A Markdown renderer may allow raw HTML, link, or image syntax depending on configuration. Thus **“converted from Markdown to HTML” does not mean safe HTML**. You may need to disable raw HTML or sanitize **HTML output from the Markdown renderer**, while also verifying URL schemes and markup-inserting plugins.

Never put `|safe` around all Markdown output just because Markdown is a text format: verify the exact Markdown engine, extensions, link handling, and HTML sanitization before trusting the final HTML.

## 15. Multi-tenant systems and privileged actions: “safe” HTML does not replace authorization

Suppose a CMS lets tenant A's editor write an article. The backend may sanitize the article before display, yet must still ensure:

- The editor can edit only articles belonging to tenant A.
- Viewers receive only content they are permitted to see.
- Components never place user tokens, internal objects, or tenant B's data into DOM/HTML source.
- Admin moderation UIs never open raw un-policied HTML from manipulable sources.
- “Approved” content has tracked versions and clear permissioned revision mechanisms.
- Export/email/PDF jobs apply their own display policies, avoiding reusing a safe label across different output contexts.

An admin **explicitly approving a post** does not turn every line of HTML inside it into trusted code: reviewers may miss subtle attributes/URLs or not grasp how browsers parse complex fragments. Content approval and **technical sanitization** are complementary steps.

### AI-generated content is also untrusted

An LLM used to draft descriptions or HTML emails can emit markup strings pulled from reference documents it read. Never call `Markup(ai_output)`, `mark_safe(ai_output)`, or `dangerouslySetInnerHTML` directly merely because an “internal assistant” generated the result. If the product needs HTML from AI, constrain schemas/formats, sanitize per policy, and render with trusted components; proposed URLs/actions must still be validated server-side per business permissions.

## 16. Content Security Policy and Trusted Types are supporting layers, not sanitizers

**Content Security Policy (CSP)** can restrict script/style sources and certain JavaScript execution mechanisms. **Trusted Types** (on supporting browsers and when enforcing proper policies) can restrict passing raw strings straight into certain DOM injection sinks. They help **reduce impact or narrow XSS creation paths**, yet do not prove an HTML fragment is safe.

| Measure | Where does it help? | What it does not do alone |
| --- | --- | --- |
| HTML escaping | Keeps text from becoming markup | Does not allow selective rich HTML |
| HTML sanitizer | Restricts HTML fragments via allowlist | Does not fix JS/CSS/URL source or tenant permissions |
| CSP | Restricts certain script execution paths and load origins | Does not strip malicious HTML; does not replace escaping |
| Trusted Types enforcement | Forces DOM sinks to use appropriate value types/policies | Miswritten policies can still accept dangerous HTML |
| Authorization | Prevents unauthorized resource viewing/editing | Does not turn comments into safe HTML |
| HttpOnly/SameSite cookies | Reduces certain credential theft and CSRF | Does not block all XSS side effects |

In practice, prefer **avoiding raw HTML sinks when unnecessary**, place sanitizers before HTML insertion, and add CSP and Trusted Types as defense in depth where supported by browsers/frameworks. Never relax CSP or write a Trusted Types policy returning the string unchanged just to “clear warnings” — that defeats sink controls.

## 17. Test matrix: evaluate both HTML output and paths to sinks

Testing solely by sending `<script>` and observing whether the browser runs it **is insufficient**. Browser parsing, CSP, and XSS variants have many conditions; a string may spawn no script yet still parse as unintended HTML or create malicious links/forms. Inspect **DOM structure**, sanitizer policies, access permissions, and data-flow paths.

| Test case | Data / condition | Expected result |
| --- | --- | --- |
| Normal plain-text comment | `"Hello"` | Renders exact text |
| HTML-like text | `"<strong>Hello</strong>"` | Renders literally as characters if contract is plain text |
| HTML entities | `"&lt;b&gt;"` or `"&"` | No double-decoding/reparsing into user-controlled HTML |
| Script tag | `"<script>demo</script>"` | Does not become an executing script in the DOM |
| Event-handler attribute | `'<img src=x onerror="alert(1)">'` | No executable attribute remains in sanitized HTML |
| Dangerous URL scheme link | Link with `javascript:` scheme | Rejected or attribute stripped by URL policy/sanitizer |
| HTML attribute with quotes | `'" onclick="..."'` in text field | Cannot escape code-generated attribute/text context |
| Rich-text `strong` | `"<strong>Bold</strong>"` | Preserved if policy permits `strong` |
| Rich-text `iframe` | HTML fragment containing iframe | Stripped if disallowed by policy |
| Rich-text `svg`/MathML | Special-namespace content | Stripped or handled per tested policy |
| Inline CSS/style | `style` or stylesheet in rich HTML | Rejected if feature disallows custom CSS |
| Oversized/complex data | Large, deeply nested fragment | Subject to input/size/time limits; does not hang service |
| Post-sanitization append | Sanitize then append raw footer | Tests detect unvetted HTML appearing in output |
| Markdown with raw HTML | Markdown post containing HTML tags | Renderer and final sanitizer enforce exact policy |
| Valid link | `https:` URL to approved host | Valid link, label stays text |
| Unauthorized link | Internal URL/object outside user scope | UI grants no permission despite valid URL format |
| Content from DB | Pre-existing stored comment | Escaping/sanitization still applied when read back |
| Content from queue/email/AI | HTML-bearing string not developer-authored | Never automatically marked safe |
| User A edits User B's post | Valid ID across tenants | Authorization denies prior to write or publish |
| Admin moderation page | Displays unapproved user posts | No raw HTML inserted into admin UI |
| Template literal and `|safe` | Unsanitized value forced safe | Tests/code review catch raw sources reaching safe sinks |
| Angular bypass | `bypassSecurityTrustHtml` given raw HTML | Never used with unvetted input |
| DOM `innerHTML` from query string | URL parameter straight to DOM sink | Replaced with `textContent` or policy-compliant sanitizer |
| CSP/Trusted Types | Browser with policies enabled | Behavior verified, never treated as sole proof |

### Tests must observe the **right sink**

A string containing `<img ...>` in a database does not cause XSS by itself. It becomes dangerous when **the browser is asked to parse it as HTML/DOM** in a context allowing scripts or unintended behavior. Check **all ways data enters HTML**:

- SSR: does the template engine autoescape? Are there `safe`, `Markup`, or raw-fragment helpers?
- SPA: do components use text interpolation or raw-HTML directives?
- DOM JavaScript: using `textContent`/`createElement` or `innerHTML`?
- Email/PDF: does a separate renderer receive HTML strings lacking the same policy?
- Async flows: is data handled properly when workers read from DB/queues hours later?

Testing one web endpoint does not guarantee PDF export jobs or email templates lack their own raw HTML sinks. Locate and test **every sink reachable by user input**.

## 18. Regression test examples in Python and JavaScript

### 18.1. Jinja2: testing plain text is not marked safe

```python
from jinja2 import Environment

def render_comment(comment: str) -> str:
    env = Environment(autoescape=True)
    template = env.from_string("<article>{{ comment }}</article>")
    return template.render(comment=comment)

def test_untrusted_html_remains_text() -> None:
    html = render_comment("<b>Hi</b>")
    assert "&lt;b&gt;Hi&lt;/b&gt;" in html
    assert "<b>Hi</b>" not in html

def test_event_handler_is_not_rendered_as_markup() -> None:
    marker = '<img src=x onerror="window.__xssProbe=1">'
    html = render_comment(marker)
    assert "&lt;img" in html
    assert "<img" not in html

def test_template_syntax_remains_data() -> None:
    html = render_comment("{{ 7 * 7 }}")
    assert "{{ 7 * 7 }}" in html
    assert "<article>49</article>" not in html
```

These tests prove **fixed template source + context value + autoescape** handles comments as text. The third test touches the SSTI boundary: expression syntax is not parsed a second time. They do not replace rich-text sanitizer tests if the product intentionally permits HTML fragments.

### 18.2. DOMPurify: testing formatting is allowed while behavior is blocked

This example assumes **DOMPurify runs inside a supported DOM environment**, such as a browser test with a prepared DOM. Never treat this as proof every DOMPurify/server-DOM installation is securely configured.

```js
import DOMPurify from "dompurify";

function sanitizeComment(raw) {
  return DOMPurify.sanitize(raw, {
    ALLOWED_TAGS: ["p", "strong", "em", "br", "a"],
    ALLOWED_ATTR: ["href", "title"],
  });
}

const rich = sanitizeComment("<strong>OK</strong>");
if (!rich.includes("<strong>OK</strong>")) {
  throw new Error("POLICY_REMOVED_ALLOWED_MARKUP");
}

const untrusted =
  '<img src=x onerror="window.__xssProbe=1">' +
  "<strong>OK</strong>";
const clean = sanitizeComment(untrusted);

if (clean.includes("onerror") || clean.includes("<img")) {
  throw new Error("UNTRUSTED_HTML_NOT_SANITIZED");
}
```

The payload contains only a non-destructive test marker; it does not need to actually execute to prove the policy must strip out-of-allowlist structures. Beyond string tests, browser integration tests should **actually parse the HTML** and confirm no event-handler attributes, out-of-policy tags, or disallowed URL schemes remain in the DOM.

### 18.3. DOM test: `textContent` creates no elements from input

```js
const container = document.createElement("div");
const userContent = "<strong>Not markup</strong>";

container.textContent = userContent;

if (container.textContent !== userContent) {
  throw new Error("TEXT_MISMATCH");
}
if (container.querySelector("strong") !== null) {
  throw new Error("UNEXPECTED_HTML_ELEMENT");
}
```

This test is direct: the browser preserves the string as a **text node**, creating no `strong` tag from input. This is the best option when users **must not author HTML**.

### 18.4. Integration tests and side effects

In a real system, tests can use Playwright or an equivalent tool on a **test app with synthetic data**:

1. Create a comment containing HTML-like text, event attributes, and out-of-policy URL schemes.
2. Save via the real API, then reload from the database through the display endpoint.
3. Verify text is preserved intact if the contract is plain text; or verify the DOM contains only tags/attributes in the rich-text allowlist.
4. Observe the DOM and test-only event hooks, ensuring **no unintended scripts/event handlers run**.
5. Check other users, admin panels, email previews, and export pages if the same content is reused there.
6. Verify CSP/Trusted Types if enabled, while confirming escaping/sanitization holds even without the supplementary mitigation layer.
7. Clean up test data and avoid logging untrusted content or real credentials.

A test observing only **HTML source** can miss behavior during browser parsing or later JavaScript DOM updates. For DOM-based XSS, inspect the **DOM after code executes**, not just initial server HTML.

## 19. Error handling, monitoring, and review checklist

### When HTML is rejected or the sanitizer fails

A sanitizer can throw errors, exceed budgets, or strip most markup. If an app needs rich-text HTML and the sanitizer step **fails**, never fall back to `raw(input)` just so “the user still sees the post.” Safer options per contract:

- Reject the operation with a stable validation/render error code.
- Display the content as **escaped plain text**.
- Defer publishing and prompt the editor to revise content.
- Log an audit event and correlation ID so operations can inspect policy.

Never return raw input containing secrets, full stack traces, DOM parser exceptions, or full HTML content in public errors. Logging can capture **policy ID, sanitizer version, template/component key, error type, input length, and correlation ID** without storing verbatim PII or payloads.

### Checklist for every mark-safe location

1. Where does the string originate: user, DB, queue, file, partner, AI, or developer-owned literal?
2. Is the field's purpose **plain text** or **rich HTML**?
3. If only text, can autoescaping, JSX interpolation, `textContent`, or DOM APIs replace the HTML sink?
4. If rich HTML is required, which sanitizer is used, what version, and what is the **tag/attribute/URL policy**?
5. Does any code call `|safe`, `mark_safe`, `Markup`, `html_safe`, `raw`, `dangerouslySetInnerHTML`, `v-html`, `{@html}`, `bypassSecurityTrustHtml`, or `innerHTML`?
6. At every call site, is there verifiable proof the **marked value's source** was sanitized for that exact context?
7. Are there concatenation, decoding, formatting, re-rendering, or DOM mutation steps **after** sanitization?
8. Does the HTML sanitizer block event-handler attributes, scripts/iframes, SVG/MathML, and unnecessary structures per policy?
9. Are URL schemes, hosts, targets/redirects, and resource URLs checked when features allow links/images?
10. Can the value be reused in JavaScript, CSS, attributes, or URL contexts other than HTML fragments?
11. Is autoescaping properly enabled by default in the engine/template? Are escapes bypassed in any helper/partial?
12. Is developer-authored HTML concatenated with user values **before** being marked safe?
13. When HTML is stored in the DB, is content handled properly when read back at SSR, SPA, email, PDF, and admin UI sinks?
14. Are ownership/tenant, edit permission, publish permission, and view permission checked before display?
15. Are CSP and Trusted Types used as defense in depth rather than replacing sanitizers, and do policies avoid “return input unchanged”?
16. Do tests cover HTML-like text, event attributes, out-of-policy URL schemes, DB content, and post-render DOM?
17. On sanitizer failure, does the system avoid falling back to raw HTML rendering?
18. Do logs, error responses, and metrics avoid recording raw HTML, PII, tokens, or high-cardinality label values?

### High-priority code review indicators

| Indicator | Question to answer |
| --- | --- |
| `mark_safe(user.description)` | Can users edit `description`? Where is the sanitizer? |
| `comment.body.html_safe` | Is this developer-built markup or stored user HTML? |
| `Markup(api_response["html"])` | Does that API have a clear HTML trust contract and policy? |
| `dangerouslySetInnerHTML={{__html: result}}` | Does `result` come from a sanitizer or merely a renamed response field? |
| `v-html="responseText"` | Why does text-like content need raw HTML rendering? |
| `innerHTML = location.hash` | Is URL data being converted into DOM markup? |
| `bypassSecurityTrustHtml(value)` | Why is the framework sanitizer bypassed? Which boundary guarantees safety? |
| `raw(markdownToHtml(markdown))` | Does the Markdown renderer allow raw HTML/dangerous links? Where is the final sanitizer? |

## 20. Case scenarios and how to analyze them

### Scenario A — Comments displaying “broken formatting”

A developer sees a user enter `<b>Hello</b>` yet the page displays angle brackets. The developer adds `|safe` to the template.

**Analysis:** If comments are text by contract, displaying angle brackets is right; do not “fix” it. If the product needs rich text, build an **allowed-HTML policy and sanitizer** rather than forcing all comments to be trusted HTML. `|safe` strips neither tags nor dangerous attributes.

### Scenario B — System already uses SQL prepared statements

Comments are saved via parameterized queries and read back. An admin dashboard calls `mark_safe(comment.body)` to display them.

**Analysis:** SQL parameters protect only the write/query statement; strings in the DB can still be user-created. This is **stored XSS** if the browser is allowed to interpret executable markup. Admin dashboards require extra protection because viewers often hold elevated privileges.

### Scenario C — Sanitized first yet appended a footer

Backend sanitizes the body per allowlist, then appends request-supplied `footerHtml` to the end and inserts the whole string via `dangerouslySetInnerHTML`.

**Analysis:** `footerHtml` **bypassed the sanitizer** because it was added after cleaning. Render the footer as text or sanitize the composite HTML per policy, avoiding postprocessing raw input that breaks security properties.

### Scenario D — Angular strips style from HTML

A component uses `[innerHTML]` and certain style attributes are stripped by Angular's sanitizer. The developer plans to call `bypassSecurityTrustHtml(input)` to preserve styles.

**Analysis:** This **disables a protection mechanism**, rather than fixing data handling. Revisit presentation requirements: use components/CSS classes from an allowlist or a rich-text sanitizer with a suitable policy rather than marking raw input trusted.

### Scenario E — AI-generated Markdown

An LLM generates Markdown content for emails. Backend converts Markdown to HTML then calls `raw(html)`.

**Analysis:** LLM output is untrusted data; Markdown engines may allow raw HTML or links depending on config. Restrict Markdown syntax, check URLs, and **sanitize output HTML before using raw HTML sinks**, or display as text if formatting is unnecessary.

### Scenario F — Relying on nonced CSP to skip sanitization?

An app deploys a strict CSP, then a component accepts partner HTML and assigns it straight to `innerHTML`.

**Analysis:** CSP reduces certain execution paths yet does not make raw HTML authorized. HTML injection can alter UI, spoof forms, or create other behaviors not solely dependent on JavaScript. Keep sanitizers and contextual encoding, using CSP as an added layer.

## 21. Summary

**“Safe HTML” is an assertion requiring proof, not a data-cleaning transformation.** When developers use `|safe`, `mark_safe`, `html_safe`, `dangerouslySetInnerHTML`, or similar HTML sinks on untrusted strings, they permit the browser to interpret data as markup, potentially opening paths to XSS.

Practical defensive strategy:

1. **Plain text:** always render as text using autoescaping, JSX/Vue/Svelte interpolation, `textContent`, or equivalent DOM APIs; **never mark safe**.
2. **Required rich HTML:** use a reliable sanitizer with an **allowlist of tags, attributes, URLs, and context**, then pass the processed HTML fragment into the exact sink without appending raw input.
3. **Never confuse contexts:** an HTML fragment is not automatically safe in JavaScript, CSS, URLs, HTML attributes, or template source.
4. **Maintain provenance:** know who created content, what sanitized it, under which policy, for which tenant permissions, and whether anything mutates it afterward.
5. **Defense in depth:** least privilege, authorization, appropriate CSP/Trusted Types, and testing across SSR, SPA, stored content, email/PDF/Markdown.
6. **Regression tests:** verify data does not become out-of-policy DOM markup, scripts/event-handlers cannot pass through, and rejected requests produce no side effects.

**Key takeaway:** *Never mark untrusted HTML safe just to bypass escaping.* Keep data as text whenever possible; when rendering rich HTML is mandatory, grant trusted status only to **fragments processed and tested for the exact context**. This is the core boundary for reducing XSS and HTML injection.
