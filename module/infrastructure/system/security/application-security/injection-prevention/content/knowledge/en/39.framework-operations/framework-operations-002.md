# Framework escaping mode: escaping modes in frameworks and injection boundaries

## Learning Objectives

After this lesson, learners will be able to:

1. Explain that **framework escaping mode** is how a framework/template engine decides to automatically convert data into a safe representation for **a specific output context**, usually HTML text, and when this mechanism is disabled or bypassed.
2. Distinguish **autoescaping**, **context-aware output encoding**, **sanitization**, **input validation**, **parameter binding**, and **authorization**; never substitute one measure for all others.
3. Identify **escaped-by-default** and **raw/unsafe output** rendering paths in popular frameworks: Django/Jinja2, Twig, Laravel Blade, Spring Thymeleaf, Handlebars/Mustache/EJS, React, Vue, Angular, and Svelte.
4. Understand why **HTML text**, quoted/unquoted attributes, URL destinations, CSS declarations, JavaScript source, JSON inside HTML `<script>`, and HTML fragments have different grammars.
5. Read an actual code path to determine who authors the template, where the mode is configured, which fields are marked trusted, which sink receives the output, and whether any re-decoding/re-parsing occurs afterward.
6. Explain the risks of mechanisms such as `safe`, `raw`, triple mustache, `dangerouslySetInnerHTML`, `v-html`, `{@html ...}`, `th:utext`, `bypassSecurityTrustHtml`, or disabling autoescape broadly.
7. Design a **trusted rich HTML pipeline** with an explicit policy-driven sanitizer, while keeping plain text intact in the database and using text bindings at sinks.
8. Test escaping with **unit, render, DOM, and end-to-end tests**, including data with angle brackets/quotes/Unicode, URL schemes, double encoding, SSR hydration, template extensions, and post-migration regressions.
9. Establish operational workflows: view engine inventory, baseline configuration, linter/review gates, regression corpus, telemetry, change control, and access control over sanitizers/trusted wrappers.
10. Analyze multi-output scenarios (web, email, PDF/CSV, admin UI) and select the right escaping mechanism at the **consumer**, rather than “escaping once at input”.

The lesson **Framework escaping mode** is part of the **Framework operations** chapter of the **SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION** module. The module studies injection vulnerabilities when untrusted data is interpreted as commands, queries, or executable syntax, covering SQL/NoSQL, OS command, LDAP, XPath, template, XSS, and prompt injection alongside parameterization, output encoding, testing, and context-aware defense. This lesson focuses on **framework escaping mechanisms at the render boundary** and scenarios where a seemingly safe default mode no longer protects the application.

## 1. What is framework escaping mode?

When a template renders a string such as `<b>Xin chào</b>`, the system has at least two choices:

- **Render as text:** the browser displays the literal characters `<b>...`; no `b` element is created.
- **Render as an HTML fragment:** the browser interprets `<b>` as an HTML tag.

**Escaping mode** determines how data is transformed into output and/or whether the HTML parser is allowed to interpret it as markup. For template engines generating **HTML source**, autoescaping typically converts certain special characters into HTML character references:

~~~text
Input data:       <b>Xin chào & cảm ơn</b>
HTML text source: &lt;b&gt;Xin chào &amp; cảm ơn&lt;/b&gt;
Browser text:     <b>Xin chào & cảm ơn</b>
~~~

The three lines are not the same representation; the HTML source output contains entities, yet the displayed text after browser parsing retains the original meaning. Conversely, a DOM API like `textContent` accepts the **original string** and creates a text node directly without requiring the developer to HTML-escape first.

### Non-uniform mode names across frameworks

`autoescape`, `escape`, `raw`, `safe`, and `sanitize` **do not have uniform semantics across all template engines**. A helper named `safe` may simply **skip escaping** without **inspecting HTML at all**. A framework may have automatic HTML escaping yet **not enforce URL destination policy automatically**. Always check exact behavior for the **version, engine, and output context in use**.

## 2. Why is autoescaping an important defense?

Untrusted input is ubiquitous: HTTP forms, query parameters, file metadata, webhooks, partner JSON, database records, queues, comments, Markdown, log fields, and AI outputs can all contain markup-like text.

If the application concatenates raw data into HTML source:

~~~javascript
// WRONG: userName is parsed by the browser as HTML source.
const html = "<h2>" + userName + "</h2>";
container.innerHTML = html;
~~~

then the data string can alter the **DOM structure**. With template autoescaping:

~~~html
<h2>{{ userName }}</h2>
~~~

in an engine with **HTML autoescaping enabled**, the value of `userName` is treated as text at that position. However, `{{ }}` is only illustrative syntax; do not assume every template engine uses `{{ }}` or has identical escaping.

### Practical benefits

- Reduces forgotten-escape mistakes in individual views.
- Establishes a **safe default** for plain-text rendering.
- Places encoding at **output** rather than mutating data upon storage.
- Combined with typed components, makes data paths reviewable.

**Limitations:** autoescape does not replace SQL parameterization, NoSQL schemas, command argv, LDAP escaping, URL allowlists, rich HTML sanitizers, or authorization.

## 3. Data flow: from source to parser

~~~mermaid
flowchart TD
    A["Input: HTTP/DB/queue/AI"] --> B["Type/domain validation"]
    B --> C["Canonical data in storage"]
    C --> D{"Output consumer"}
    D --> E["HTML template: autoescaping"]
    D --> F["DOM: textContent/text binding"]
    D --> G["URL: builder + scheme/host policy"]
    D --> H["Rich HTML: sanitizer + trusted sink"]
    D --> I["SQL/CLI/etc.: parameterized APIs"]
    E --> J["Browser HTML parser"]
    F --> K["Text node"]
    G --> L["Navigation/resource"]
    H --> J
~~~

A common mistake is marking data `isSafe=true` upon database entry and then **reusing that flag across every sink**. A string that is HTML-text-escaped for `<p>...` is not automatically safe when placed into `href`, CSS, JavaScript source, or an SQL query.

## 4. Commonly confused concepts

| Concept | What does it protect? | What does it NOT protect? |
|---|---|---|
| **Autoescaping** | Automatically encodes at output position per engine/mode | Does not check URL schemes, permissions, or SQL commands |
| **Contextual output encoding** | Encodes data for the grammar at the sink | Does not decide whether the user may view the data |
| **HTML sanitization** | Parses and restricts markup/attributes/URLs per policy | Does not turn a string into an SQL parameter |
| **Input validation** | Checks type/format/length/business rules | Does not replace encoding at the browser |
| **Canonicalization** | Converts a representation into a uniform contract form | Does not make text “safe for HTML” |
| **Parameter binding** | Keeps data separate from SQL/LDAP/XPath statement syntax | Does not protect DOM rendering after the query |
| **Authorization** | Checks principal/tenant/resource/operation | Does not neutralize parser injection |
| **CSP/Trusted Types** | Restricts certain browser execution/DOM sinks | Not a universal sanitizer/encoder |

Good design typically needs **multiple layers**, with each layer owning a specific responsibility.

## 5. What does the “default mode” depend on?

A framework can determine escaping via:

1. **Template engine and version:** Jinja2 differs from Django Templates; EJS differs from Handlebars.
2. **Template filename/extension:** `.html` may be auto-escaped while unrecognized template names or string templates have different configs.
3. **Global environment config:** toggling autoescape or selecting a callback by template name.
4. **Block-level override:** a template block locally disabling autoescape.
5. **Expression modifier:** `safe`, `raw`, or helpers returning a trusted wrapper.
6. **Component API:** text interpolation differs from APIs accepting raw HTML.
7. **Output mode:** HTML templates, plain-text emails, XML, JSON, Markdown, and JavaScript all differ.
8. **Compiler/runtime boundary:** SSR, hydration, browser DOM, and post-render transformations.
9. **Third-party plugins:** helpers/filters may return objects that bypass escaping.
10. **Security policy:** sanitizers, URL policies, CSP, Trusted Types, feature flags.

**It is not enough to say “Framework X is safe by default”.** You must ask: which template, which render environment, which mode is active on this expression, and which parser receives the output?

## 6. Context determines safety

~~~html
<p>TEXT_HERE</p>
<a href="URL_HERE" title="ATTR_TEXT_HERE">Link</a>
<div style="color: CSS_VALUE_HERE">...</div>
<script>const initial = JS_OR_JSON_HERE;</script>
~~~

| Position | Parser/syntax | Primary control |
|---|---|---|
| `<p>TEXT_HERE</p>` | HTML text | Autoescaping/text node |
| Quoted attribute text | HTML attribute | Template attribute escaping/appropriate DOM property |
| `href` destination | URL + HTML attribute | URL parsing + scheme/host policy + safe binding |
| CSS property value | CSS grammar | Property-specific allowlist/typed style binding |
| Inline script source | HTML raw-text + JavaScript | Avoid raw insertion; use JSON-safe embedding/data transport |
| Rich HTML fragment | HTML parser | HTML-aware sanitizer + narrow trusted sink |
| HTTP header | HTTP header grammar | Header serializer, reject controls |
| SQL statement | SQL grammar | Prepared statements/parameters |

**HTML text escaping can be insufficient in nested contexts.** For example, in `href`, dangerous characters need not include `<` or quotes; an unwanted URL can use a scheme forbidden by policy.

## 7. Quoted and unquoted HTML attributes

Building HTML via string concatenation:

~~~javascript
// WRONG: value sits in an unquoted attribute.
const html = "<div title=" + label + ">...</div>";
~~~

Whitespace, `=`, `>`, quotes, and other characters can affect the parser state of an **unquoted attribute**. Even with quotes, failing to escape accordingly is dangerous:

~~~javascript
// WRONG: raw label can break out of the quoted attribute.
const html = '<div title="' + label + '">...</div>';
~~~

Prefer DOM APIs:

~~~javascript
const div = document.createElement("div");
div.title = label;  // label is assigned as text attribute data.
div.textContent = "Nội dung";
~~~

**Do not assume `setAttribute`/DOM properties are always safe for every attribute name.** `onclick`, URL-related properties, dynamic `style`, or `srcdoc` have special semantics; you need an **attribute name** allowlist and a value policy. Likewise, a template engine that escapes quoted attributes well does not make raw event-handler JavaScript safe.

## 8. Do not escape when storing in the database

An anti-pattern:

~~~text
POST comment "<i>Ghi chú</i>"
 -> HTML-escape into "&lt;i&gt;Ghi chú&lt;/i&gt;"
 -> store in DB
 -> React text binding / template autoescape again
 -> UI displays "&lt;i&gt;..." (double encoding)
~~~

The right way:

~~~text
POST plain text
 -> type/length validation
 -> store canonical plain text
 -> web HTML template autoescapes
 -> React/Vue DOM text binding
 -> email HTML template escapes per position
 -> separate CSV serializer and spreadsheet-safe policy
~~~

Only normalize/transform input when **business logic requires it and the data contract is explicit**. Never store an HTML-escaped string and label it `safeForEverything`.

## 9. Escaping differs from rich HTML sanitization

A plain-text note feature and a rich-text editor are **two distinct data types**:

- **Plain text**: preserves `<`, `>`, `&` literally; rendered as text.
- **Rich HTML**: an intentional subset of markup (`p`, `strong`, `em`, links...) requiring **parsing, an allowlist sanitizer, and policy** before entering an HTML fragment sink.

You cannot HTML-escape all rich HTML if formatting must be preserved; nor can you disable escaping everywhere simply because users need bold text.

~~~text
Untrusted rich source
 -> HTML-aware sanitizer / approved render policy
 -> approved HTML fragment (context-bound)
 -> reviewed fragment sink
~~~

A string that passed through a sanitizer **is not automatically safe in JavaScript, CSS, SQL, or HTTP headers**. Whenever sanitizer policy, library, or browser behavior changes, run regressions on a rich-content corpus and re-evaluate cached/legacy data where appropriate.

## 10. Ask questions by sink, not by helper name

When reviewing a rendering line, use this table:

| Question | Example |
|---|---|
| Where does the data come from? | Query, DB, webhook, file, or AI output |
| What is the semantic type? | PlainText, ApprovedRichHtml, URL, CSS token |
| Which template engine runs? | Django/Jinja2, Twig, Blade, Thymeleaf, React... |
| Is autoescape enabled at this location? | Global/template/block/expression |
| Is there a mode bypass? | `safe`, `raw`, `v-html`, `innerHTML` |
| What is the actual output context? | Text, attribute, URL, JS, CSS, HTML fragment |
| Are there post-escaping transformations? | Decode entities, stringify, innerHTML, DOM mutation |
| Who is authorized to send data to the sink? | Principal/role/tenant/resource authorization |
| Which tests prove the behavior? | Snapshot + DOM/integration/property tests |

**A satisfactory review must answer the full chain: source → transform → mode → sink → parser → observed behavior.**

## 11. Django Templates: default autoescape and `safe`

In **Django Template Language (DTL)**, HTML autoescaping is typically enabled by default:

~~~django
<h1>{{ profile.display_name }}</h1>
<p>{{ profile.biography }}</p>
~~~

If `profile.display_name` is `<b>Lan</b>`, HTML text output is escaped so the browser renders the angle brackets as text.

Mechanisms to audit:

~~~django
{# DISABLES autoescape locally: only when the context has been reviewed #}
{% autoescape off %}
  <div>{{ profile.biography }}</div>
{% endautoescape %}

{# safe marks data as trusted HTML, does NOT sanitize #}
<div>{{ profile.biography|safe }}</div>
~~~

**`safe` is not an HTML sanitizer filter.** It marks a value as allowed to bypass HTML escaping in that context. If `biography` is plain text or unsanitized rich HTML, this is a bypass that must be fixed.

### Django `format_html` and `mark_safe`

~~~python
from django.utils.html import format_html
from django.utils.safestring import mark_safe

def render_label(display_name):
    # format_html escapes format arguments in HTML text context.
    return format_html("<strong>{}</strong>", display_name)

def unsafe_label(display_name):
    # WRONG: mark_safe does not inspect user content.
    return mark_safe("<strong>" + display_name + "</strong>")
~~~

`format_html` is suitable when **the format string/markup is fixed and owned by code**, while arguments are data needing escaping; it does not make arbitrary dynamic HTML/URL/JS safe. `mark_safe` should appear only in tightly contracted helpers where markup is **constructed and controlled by the application**, or has already passed through a policy-compliant rich HTML sanitizer.

### Minimum test cases

1. Normal views render names containing `<` and `&` as text.
2. No `safe`/`autoescape off` appears where plain text is received.
3. Helpers generating HTML have DOM output tests, not just entity snapshots.
4. Data from the database is treated as untrusted upon subsequent renders.

## 12. Jinja2: `select_autoescape` and template environment

Jinja2 allows configuring autoescape on `Environment`. For file templates, configure it explicitly by name:

~~~python
from jinja2 import Environment, FileSystemLoader, select_autoescape

env = Environment(
    loader=FileSystemLoader("templates"),
    autoescape=select_autoescape(
        enabled_extensions=("html", "htm", "xml"),
        default_for_string=True,
        default=True,
    ),
)

template = env.get_template("profile.html")
html = template.render(display_name="<b>Lan</b>")
~~~

This is an illustrative Jinja2 configuration, not a guarantee that **every Jinja2 usage enables autoescaping by default**. An unconfigured `Environment` or an application using `Template(...)`/`from_string(...)` may have a different mode. In Flask, view/template selection managed by Flask can differ from a manually constructed Jinja2 environment.

### Bypass modes

~~~jinja2
<h2>{{ display_name }}</h2>

{# Use only for approved HTML #}
<div>{{ rich_html | safe }}</div>

{% autoescape false %}
  <p>{{ display_name }}</p>
{% endautoescape %}
~~~

`|safe` and `autoescape false` **do not validate on their own**. Toggling mode at the block level can affect multiple variables and includes; inspect scope rather than searching only expression lines.

### Templates from strings are a separate boundary

~~~python
# WRONG if raw_user_text is allowed to determine template source.
template = env.from_string(raw_user_text)
rendered = template.render(private_data=context)
~~~

This can become **server-side template injection** if the application compiles untrusted text as Jinja2 syntax. Autoescaping only affects **output representation**, not what template expressions can access during evaluation.

The right approach for plain text is compiling a **fixed application-owned template**, then passing `raw_user_text` as a data value:

~~~python
template = env.from_string("<p>{{ message }}</p>")
rendered = template.render(message=raw_user_text)
~~~

For products that genuinely let users author templates, a separate sandbox/grammar/capabilities model, resource limits, and authorization are required; do not treat autoescape as a sandbox.

## 13. MarkupSafe and “already trusted” types

Jinja2 commonly works with **Markup-safe strings** via the MarkupSafe library:

~~~python
from markupsafe import Markup, escape

raw = "<b>A&B</b>"
escaped = escape(raw)       # Safe HTML representation for text.
trusted = Markup(raw)       # Trusts data as markup; DOES NOT sanitize.
~~~

### Common mistake

~~~python
from markupsafe import Markup

def unsafe_card(user_note):
    return Markup("<div>" + user_note + "</div>")
~~~

Creating `Markup` from raw input concatenation bypasses autoescaping. For fixed markup, **escape dynamic arguments** before concatenating or use template autoescaping; for rich HTML, use an approved sanitizer.

### A trusted type is a provenance contract

A wrapper only has value when **who may construct the wrapper** and **what transformations are permitted afterward** are controlled. If any caller can write `Markup(user_input)`, the compiler/runtime no longer knows where the data originated. Type hints in Python or TypeScript cannot on their own prove runtime HTTP input is trusted.

## 14. Flask/Jinja2: verifying the real engine and template path

Flask normally provides Jinja2 autoescaping for HTML templates per framework configuration. Yet a codebase might:

- Create a second `jinja2.Environment` with a different config.
- Render a template from a string or an uncommon extension.
- Disable escaping in a block/filter.
- Return raw HTML built via string concatenation outside the template engine.
- Send data to the frontend and then use `innerHTML` after JSON parsing.

Handler example preferring templates:

~~~python
from flask import render_template, request

@app.get("/profile")
def profile_page():
    display_name = request.args.get("name", "")
    return render_template(
        "profile.html",
        display_name=display_name,
    )
~~~

~~~jinja2
<!-- templates/profile.html -->
<h2>{{ display_name }}</h2>
~~~

**Enforce type/length limits and authorization per business rules**, rather than relying solely on template escaping. When switching from file-based templates to `render_template_string` or changing file extensions, write a regression test for the mode **actually running**, rather than inferring from function names.

## 15. Twig (PHP): `autoescape`, `raw`, and template provenance

With Twig in HTML escaping mode:

~~~twig
<h2>{{ customer.name }}</h2>
<p>{{ customer.comment }}</p>
~~~

Points to review:

~~~twig
{# Raw output: use only for approved HTML #}
<div>{{ customer.richHtml|raw }}</div>

{% autoescape false %}
  <div>{{ customer.comment }}</div>
{% endautoescape %}
~~~

`|raw` **does not sanitize**. Twig configures autoescape by environment/strategy; check whether `html`, `js`, `css`, `url`, or another strategy is used in the right place instead of assuming every expression shares the same security behavior. If templates use dynamic includes or custom filters returning safe markup, review the **source/return type** of those helpers too.

### An issue with escaping strategies

A value escaped for **HTML text** is not automatically suitable for a JavaScript literal or URL destination. Twig's escaping strategy is a tool; you still need a design that **does not concatenate data into executable source** and enforces proper URL/attribute policies.

## 16. Laravel Blade: `{{ }}` vs `{!! !!}`

Blade normally HTML-escapes the output of escaped echo:

~~~blade
<h2>{{ $customer->name }}</h2>
<p>{{ $customer->comment }}</p>
~~~

Conversely:

~~~blade
{{-- WRONG for untrusted plain text: raw echo bypasses escaping --}}
<div>{!! $customer->comment !!}</div>
~~~

`{!! !!}` means raw/unescaped output, not a sanitizer. Blade also provides methods for outputting JSON/JavaScript in a page; use the official helper for the running version instead of substituting a generic `htmlspecialchars` or `json_encode` across every script context.

### Dedicated review checklist

- Are there Blade files with raw echo for plain text?
- Do custom components/helpers render HTML fragments?
- Is DB data pre-escaped and then escaped again by Blade?
- Do email templates, notification previews, and web templates follow the same text/rich HTML policy?
- Does JSON embedded in scripts use **framework-supported safe serialization** and include tests for script tag closing?

## 17. Spring Thymeleaf: `th:text` vs `th:utext`

In an HTML template:

~~~html
<h2 th:text="${customer.name}">Tên mặc định</h2>
<p th:text="${customer.note}">Ghi chú</p>
~~~

`th:text` renders text using the template mode's escaping. Whereas:

~~~html
<!-- Raw/unescaped text: use only for approved markup. -->
<div th:utext="${customer.richHtml}"></div>
~~~

`th:utext` does not sanitize HTML. An expression `${...}` is a *model value expression*; that **does not mean** every place using an expression auto-escapes, because `th:utext` or inlining modes can alter how results are emitted.

### Specific points

- Template modes such as HTML, XML, TEXT, and JAVASCRIPT have different semantics; do not use one HTML snapshot for all modes.
- Attributes like `th:href` need a URL destination policy if any part of the URL is user-influenced.
- JavaScript inlining/serialization has dedicated behavior, yet still requires testing the **HTML parser boundary** when script sits inside an HTML response.
- If a Spring application uses `ModelAndView` across multiple template engines, audit the configuration of **each engine** rather than inferring from Thymeleaf's presence.

## 18. Handlebars, Mustache, and EJS: “double braces” vs “raw output”

Handlebars example:

~~~handlebars
<p>{{comment}}</p>
<div>{{{approvedRichHtml}}}</div>
~~~

`{{comment}}` normally HTML-escapes the value; `{{{approvedRichHtml}}}` emits an unescaped string. Handlebars helpers can return `SafeString`; this is a **trust bypass** if constructed from raw user content.

Mustache likewise distinguishes escaped interpolation `{{name}}` from unescaped interpolation `{{{name}}}` or equivalent unescaped forms depending on implementation.

EJS uses different syntax:

~~~ejs
<p><%= comment %></p>
<div><%- approvedRichHtml %></div>
~~~

In EJS, `<%= ... %>` typically produces escaped output and `<%- ... %>` produces unescaped output. However, rendering code/types can be affected by custom engine behavior; verify the version/config in use.

### Same rule

Do not wrap raw data in a `safeHtml` helper just to bypass escaping and keep bold text. If rich HTML is required, place a reviewed sanitizer policy **before** the raw sink and verify DOM output; if only text is needed, keep escaped interpolation. In Handlebars, a user can enter a string containing `{{...}}` as **data** without it becoming template source; a different trust boundary arises only if the application **compiles raw user strings as templates**.

## 19. React: JSX text binding and `dangerouslySetInnerHTML`

React supports rendering text via JSX:

~~~jsx
function Comment({ comment }) {
  return <p>{comment}</p>;
}
~~~

With `comment = "<img src=x>"`, React does not interpret that string as an `img` element at the text binding position. This is the appropriate approach for plain text.

The bypass path:

~~~jsx
function UnsafeComment({ comment }) {
  return <div dangerouslySetInnerHTML={{ __html: comment }} />;
}
~~~

`dangerouslySetInnerHTML` passes an HTML fragment to the parser and **does not sanitize it**. If you only need to display angle brackets, do not use this API. If rich HTML is required, apply a dedicated sanitizer policy before the sink, review the output, and test in a browser.

### URLs are not ordinary text

~~~jsx
function ProfileLink({ label, userUrl }) {
  return <a href={approvedExternalUrl(userUrl)}>{label}</a>;
}
~~~

`approvedExternalUrl` is an **application-implemented policy function**: parse the URL, restrict scheme/host, credentials, and relative/absolute rules per business requirements. React text escaping does not determine whether a URL destination is allowed; React versions may have default handling for dangerous URLs, but never use that behavior in place of product security policy.

### `style` and dynamic props

React `style={{ color: value }}` is an API taking structured values, yet values must still be validated against a **CSS property policy**. Never pass an object from user JSON to arbitrarily control event handlers, component types, or privileged actions. JSX component selection/prop spreading must be reviewed whenever data can influence **the sink kind or prop names**.

## 20. Vue: interpolation, `v-text`, and `v-html`

Vue template:

~~~vue
<template>
  <h2>{{ displayName }}</h2>
  <p v-text="comment"></p>
</template>
~~~

These interpolation/text directives render strings as text without requiring the caller to HTML-escape beforehand.

The bypass path:

~~~vue
<template>
  <!-- Only for HTML content trusted under policy -->
  <article v-html="approvedRichHtml"></article>
</template>
~~~

`v-html` passes values into raw HTML rendering; **it does not sanitize**. This requires reviewing the complete provenance of `approvedRichHtml`.

### Dynamic URLs/attributes

~~~vue
<template>
  <a :href="validatedWebsiteUrl">{{ label }}</a>
</template>
~~~

Escaping `label` does not prove `validatedWebsiteUrl` has a valid scheme/host. Similarly, dynamic directive/attribute names or style bindings need allowlists; never feed user data into **template source compiled** at runtime.

## 21. Angular: interpolation and HTML sanitization by security context

Angular templates have text interpolation:

~~~html
<h2>{{ displayName }}</h2>
<p [textContent]="comment"></p>
~~~

Angular also has **security-context sanitization** for certain property bindings, such as HTML passed to `[innerHTML]`:

~~~html
<div [innerHTML]="richHtmlCandidate"></div>
~~~

In cases supported by Angular, the framework sanitizes HTML content instead of merely HTML-escaping like text interpolation. **Do not mistake “sanitize” for a guarantee that all URLs/CSS/JS/DOM are safe**; behavior depends on version, policy, and binding kind.

### Sanitization bypasses carry high privilege

~~~typescript
import { DomSanitizer } from "@angular/platform-browser";

// ONLY TO IDENTIFY AN ANTI-PATTERN:
const trusted = sanitizer.bypassSecurityTrustHtml(userHtml);
~~~

`bypassSecurityTrustHtml` is a decision to **trust** content for the HTML security context; it is not a sanitizer. Corresponding trust-bypass APIs for URL/resource URL/script carry their own risks. Never wrap raw user HTML in a bypass helper to “silence a warning”; fix the data contract or run it through a real sanitizer/policy.

**Do not concatenate Angular templates from untrusted strings.** AOT/template compilation and framework boundaries must not be turned into a dynamic template interpreter for user-controlled content.

## 22. Svelte: text interpolation and `{@html}`

Svelte renders values via ordinary text interpolation:

~~~svelte
<h2>{displayName}</h2>
<p>{comment}</p>
~~~

When using:

~~~svelte
<article>{@html approvedRichHtml}</article>
~~~

`{@html}` renders raw HTML and does not sanitize untrusted content. Plain text and rich HTML must be separated at the data type level rather than forcing every note into HTML just to keep line breaks.

### Handling line breaks without raw HTML

For plain text with newlines, use CSS such as `white-space: pre-wrap` on a text element or split into text nodes, rather than calling `innerHTML` with `replace("\n", "<br>")` on raw data.

## 23. Summary matrix of safe paths and bypass paths

| Engine/framework | Common text/HTML-escaped path | Raw/bypass path requiring review |
|---|---|---|
| Django Templates | `{{ value }}` with autoescape on | `|safe`, `mark_safe`, `autoescape off` |
| Jinja2 | `{{ value }}` when HTML autoescape enabled | `|safe`, `Markup`, `autoescape false` |
| Flask/Jinja2 | HTML template autoescaping when properly configured | Raw strings, custom environment, `safe` |
| Twig | `{{ value }}` with appropriate escaping strategy | `|raw`, `autoescape false` |
| Blade | `{{ $value }}` | `{!! $value !!}` |
| Thymeleaf HTML | `th:text` | `th:utext` |
| Handlebars | `{{value}}` | `{{{value}}}`, `SafeString` |
| Mustache | `{{value}}` | `{{{value}}}` / unescaped interpolation |
| EJS | `<%= value %>` | `<%- value %>` |
| React | `{value}` as text content | `dangerouslySetInnerHTML` |
| Vue | `{{ value }}`, `v-text` | `v-html` |
| Angular | Interpolation / text binding; contextual sanitization | `bypassSecurityTrust*` and unsafe direct DOM |
| Svelte | `{value}` | `{@html value}` |

**This table does not replace checking config/version.** For example, Jinja2 autoescape may be off in an environment; Angular `[innerHTML]` sanitizes whereas Vue `v-html` does not; many helpers returning a “safe string” depend on runtime setup. When switching frameworks, verify behavior **on the template/sink actually deployed**.

## 24. Why is HTML text escaping insufficient for URLs?

A template:

~~~html
<a href="{{ userProvidedUrl }}">Tài liệu</a>
~~~

Suppose the engine HTML-escapes `"` and `<`; that helps preserve quoted attribute syntax, yet it does not determine **allowed destinations**. Even if output does not break HTML, a URL with an out-of-policy scheme or spoofed host still introduces other risks.

### Narrow URL policy

~~~javascript
function approvedExternalUrl(raw) {
  if (typeof raw !== "string" || raw.length < 1 ||
      raw.length > 2048) {
    throw new TypeError("Invalid URL");
  }
  const url = new URL(raw); // Require absolute URL.
  if (url.protocol !== "https:" ||
      url.username !== "" || url.password !== "") {
    throw new TypeError("Disallowed URL");
  }
  return url.href;
}
~~~

This is an **example policy for external HTTPS links**, not full SSRF protection. An application needing trusted hosts can check the parsed URL hostname with **explicit allowlist/subdomain rules**; server-side fetches additionally need DNS/IP/redirect/egress controls. HTML escaping must still be correct when serializing the attribute if using an HTML source template.

## 25. DOM APIs: text nodes vs HTML parser

Try in a browser test:

~~~javascript
const raw = '<b title="x">Chào</b>';

const textHost = document.createElement("div");
textHost.textContent = raw;
console.assert(textHost.querySelector("b") === null);
console.assert(textHost.textContent === raw);

// Observe parser difference only in an isolated fixture.
const htmlHost = document.createElement("div");
htmlHost.innerHTML = raw;
console.assert(htmlHost.querySelector("b") !== null);
~~~

`textContent` is a text sink for ordinary elements; `innerHTML` is an HTML fragment parser. Do not assume `textContent` is always safe for placing arbitrary data inside **`script` or `style`**: the text inside those elements carries JavaScript/CSS semantics when processed by the browser.

### Use text builders instead of HTML strings

~~~javascript
function renderCard(host, customer) {
  const title = document.createElement("h3");
  title.textContent = customer.displayName;

  const note = document.createElement("p");
  note.textContent = customer.note;

  host.replaceChildren(title, note);
}
~~~

There is no need to pre-escape `customer.note`. If data was already HTML entity-encoded in the DB, users may see literal `&lt;` and subsequent layers tend to decode haphazardly to fix the UI — creating new bypasses.

## 26. JavaScript source is a separate parser, not HTML text

Dangerous example:

~~~html
<script>
  // WRONG if NAME is concatenated raw into JavaScript source.
  const displayName = "NAME_FROM_USER";
</script>
~~~

HTML escaping is not sufficient to turn a string into a proper **JavaScript literal**. Moreover, the HTML parser processes `</script>` while reading the HTML response before the JavaScript parser sees the content.

### Preferred approaches

- Place data in a **JSON HTTP response** with the right MIME type and load via Fetch.
- Use framework-supported **HTML-safe JSON serialization** to embed initial state in HTML.
- Do not use inline event handlers, `eval`, `new Function`, or template source compilation from user input.
- With SSR, test HTML parsing, JSON round-trip, and client hydration.

**`JSON.stringify` alone is insufficient** if JSON is inserted into a `<script>` inside HTML source; the HTML raw-text boundary must be protected.

## 27. JSON in `<script>`: two parsing layers

Illustrative serializer example:

~~~javascript
function serializeForHtmlScript(value) {
  const json = JSON.stringify(value);
  if (typeof json !== "string") {
    throw new TypeError("Top-level value is not JSON serializable");
  }
  return json
    .replace(/</g, "\\u003c")
    .replace(/\u2028/g, "\\u2028")
    .replace(/\u2029/g, "\\u2029");
}
~~~

In the example, literal `<` is represented as `\u003c` in the JSON source so that literal `</script>` cannot appear at the HTML tokenizer boundary; `JSON.parse` restores the value. Use production library/template helpers matching your framework/version and test on real data rather than assuming a hand-rolled serializer fits every script context.

### Round-trip test

~~~javascript
const fixture = {
  name: "</script><b>text</b>",
  other: "A&B",
  unicode: "\u2028\u2029"
};
const encoded = serializeForHtmlScript(fixture);
console.assert(encoded.includes("<") === false);
console.assert(JSON.parse(encoded).name === fixture.name);
~~~

`<script type="application/json">` holds JSON text, yet the HTML parser **still** recognizes a closing script tag if raw input injects one. Use browser integration tests to verify markup is not broken, not just escaping unit tests.

## 28. CSS and dynamic styling: property values are a grammar

Allowing the client to choose a color:

~~~javascript
const COLOR_RE = /^#[0-9A-Fa-f]{6}$/;

function approvedColor(raw) {
  if (typeof raw !== "string" || !COLOR_RE.test(raw)) {
    throw new TypeError("Invalid color");
  }
  return raw;
}

function renderLabel(label, color) {
  label.style.color = approvedColor(color);
}
~~~

Do not put raw user data into `style.cssText` or CSS source via string concatenation. If only themes are needed, use an **enum → server-owned class name**. `CSS.escape` is designed for **CSS identifiers**, and does not replace a CSS property-value validator or URL policy.

### Negative tests

- Exactly 6 hex chars and `#` → accept.
- 5/7 digits, non-hex chars, declaration separator, URL-like string → reject.
- Null, object, array, overlong string → reject.
- No CSS property changes outside `color`; no out-of-policy network requests.

## 29. Mode must be defined by output type

An application may have templates:

~~~text
profile.html
invoice-email.html
receipt.txt
report.xml
initial-state.js
receipt.csv
~~~

The mode for HTML text **is not** a universal mode for all the files above. For example:

| Output | Data type to pass | Appropriate mechanism |
|---|---|---|
| HTML page | Plain text + template-owned structure | Contextual HTML escaping |
| HTML email | Plain text + approved links | HTML escaping + URL policy |
| Plain text email | Plain text | Text formatter, separate header handling |
| XML | Typed values | XML-aware serializer |
| JSON API | JSON-compatible values | JSON serializer + response MIME |
| Inline JSON state | JSON-compatible values | HTML-safe JSON script embedding |
| CSV | Cell values | CSV serializer + formula-safe policy if needed |
| HTTP header | Bounded field values | Header builder/serializer |

If a utility named `escapeHtml` is called from a CSV/email-header/SQL path, verify it because it may be **encoding for the wrong context**. Never choose an escaping strategy by inspecting whether a string “has angle brackets”; choose based on **which parser will receive the data**.

## 30. Template source compilation is a different trust boundary from output escaping

In Jinja2, Twig, or engines with an expression language, **compiling untrusted template source** differs from **rendering data under an approved template**.

~~~text
Safe path for plain text:
  server-owned template source
    + untrusted data value
    -> escaped output

SSTI risk path:
  untrusted data
    -> template source compiler
    -> evaluator / object access / helpers
    -> output
~~~

Even with autoescape enabled, the engine may **evaluate expressions first and escape the result afterward**. Therefore autoescaping does not block **server-side template injection** if users can place text into the template source position.

### Test oracle

- User notes containing `{{ ... }}` or `${...}` remain literal text when business rules specify plain text.
- No `compile`/`from_string` calls from untrusted data paths.
- If the product genuinely supports user-defined templates, provide a corresponding **sandbox/capability model, scoped data, restricted functions, quotas, and human approval**; do not equate that with ordinary comments.
- Helpers with side effects (file/network/process/database) cannot be invoked solely via template text outside policy.

## 31. Framework helpers can silently switch modes

A custom filter/helper is often where bypasses happen:

~~~python
def dangerous_rich_text_filter(value):
    # WRONG: the filter declares raw text as trusted HTML.
    return Markup("<section>" + value + "</section>")
~~~

In Handlebars:

~~~javascript
// WRONG when value has not been HTML-escaped/sanitized.
Handlebars.registerHelper("highlight", function (value) {
  return new Handlebars.SafeString("<mark>" + value + "</mark>");
});
~~~

`SafeString` or `Markup` does not magically sanitize input. A helper taking plaintext can build HTML **with fixed markup** and escape dynamic arguments in context, but every data path must be checked, especially **concatenation/formatting/replacement after escaping**.

### Review approach

1. Does the helper receive **plain text, already-approved HTML, or a URL**?
2. Does any path call `SafeString`/`Markup`/`mark_safe` constructors?
3. Does anything build raw HTML via string interpolation?
4. Can filter configuration be replaced by a plugin/user-controlled helper?
5. Are there unit tests with `<`, `&`, quotes, existing entities, and Unicode?
6. Is the output passed into **another parser after the helper**?

## 32. Rich HTML sanitizer is a markup authorization point

Narrow API design:

~~~text
renderPlainText(value: PlainText)
  -> DOM text / escaped template expression

renderRichContent(value: RichHtmlSource)
  -> HTML-aware sanitizer with approved policy
  -> reviewed HTML fragment sink
~~~

An HTML-aware sanitizer typically needs policy for:

- Allowed elements: e.g., `p`, `strong`, `em`, `ul`, `li`.
- Allowed attributes, stripping event handlers.
- URL schemes/destinations for `href` and `src`; consider `srcset`, which has its own grammar.
- SVG/MathML, embedded media, iframes, and custom elements if supported by the product.
- Styles and CSS property values.
- Parse/serialize mode and browser compatibility.
- Maximum input size/depth/node count.

This is a **proposed policy for review**, not a universal list guaranteeing safety. Use a maintained sanitizer and test with the product's browser/HTML parser rather than stripping `<script>` with regex.

### Do not treat `<script>` as the only case

XSS can occur in many HTML/CSS/URL/event contexts; a regex removing `<script>` is insufficient and can corrupt valid data. A sanitizer must parse HTML, check element/attribute/URI policies, and serialize output according to the library's semantics.

## 33. Trusted Types: limiting accidental privilege at DOM sinks

In browsers supporting **Trusted Types**, CSP can require certain DOM sinks to accept only trusted values:

~~~http
Content-Security-Policy: require-trusted-types-for 'script'; trusted-types approved-html
~~~

This is an **example policy directive**; verify browser support and framework integration, and never use a single header as proof that all DOM sinks are controlled.

A policy for HTML content may invoke a reviewed sanitizer:

~~~javascript
// Pseudocode: sanitizeHtml must be a real HTML-aware sanitizer.
const policy = window.trustedTypes?.createPolicy("approved-html", {
  createHTML(source) {
    return sanitizeHtml(source);
  },
});
~~~

`sanitizeHtml` is a **placeholder for a reviewed sanitizer API**, not a default browser API. If the policy simply returns `source`, Trusted Types has been turned into a **trust-all wrapper** and improves nothing about the data.

### Do not confuse Trusted Types with non-browser protections

Trusted Types does not bind SQL/LDAP, protect OS commands, check tenant authorization, or fix an invalid URL destination. It also depends on how the framework interacts with DOM sinks and reviewed adapters.

## 34. CSP is defense-in-depth, not a replacement for template mode

Example CSP restricting script sources:

~~~http
Content-Security-Policy: default-src 'self'; script-src 'self' 'nonce-REQUEST_NONCE'; object-src 'none'; base-uri 'self'
~~~

`REQUEST_NONCE` is only a placeholder; a real system needs a fresh, sufficiently random nonce tied to the exact response and allowed scripts. Never copy a static nonce into production configuration.

CSP can restrict certain behaviors when injection occurs, yet:

- A user link to an out-of-policy domain can still enable phishing.
- Raw-rendered plain-text content can still alter DOM/UX.
- CSS/HTML injection does not always require JavaScript execution to cause harm.
- A CSP report does not by itself prove an exploit succeeded.
- Different browsers vary in support.

**Never disable template autoescaping because CSP is enabled.**

## 35. SSR + hydration: two interpretations of the same data

In server-side rendering:

~~~text
Database text
 -> server template/component renderer
 -> HTML source
 -> browser HTML parser
 -> client hydration
 -> component update / third-party widget
~~~

Even when initial SSR output is properly escaped, the client might:

1. Read the value from JSON initial state.
2. Decode HTML entities.
3. Concatenate the value into a raw HTML string.
4. Call `innerHTML` or a third-party widget with an HTML parsing sink.

At that point the data **crosses a new trust boundary**; “already autoescaped on the server” does not keep client rendering safe forever.

### Critical tests

- Inspect HTML source **before hydration**.
- Inspect DOM structure **after hydration**.
- Update a component with stored text containing HTML-looking characters.
- Check SSR initial JSON and closing script tags.
- Check third-party tooltips, chart labels, editor previews, and error banners.
- Check paths that run only during client-side navigation or hot reload.

An SSR/hydration mismatch is not a security bug by default; determine parser state, sink, and dataflow to see whether unintended markup/side effects actually occur.

## 36. Template inheritance, partials, includes, and macros

Escaping mode can change when a template:

- `include`s/`extends` a file with a different extension or configuration.
- Uses block-level `autoescape off` or macros returning trusted markup.
- Imports helpers returning `SafeString`/`Markup`/`safe`.
- Concatenates two fragments where the caller does not know if a fragment is text or HTML.
- Uses an email template generated from a shared component.

### Scenario

~~~text
Page template: autoescape ON
  -> include "legacy-card.txt"
     -> helper returns raw HTML
        -> parent inserts fragment into attribute/JS context
~~~

You cannot look solely at `page.html` to claim the entire render graph is safe. Inspect the **render tree** and **return contracts** of macros/partials. A helper returning an approved HTML fragment must not be used as a quoted attribute, URL value, or JavaScript literal.

## 37. Translation/i18n: translations are not automatically trusted templates

A multilingual application may use translation strings:

~~~text
Xin chào, {name}!
Welcome, {name}!
~~~

If translators can submit HTML markup or place placeholders in **code/attribute** positions, i18n becomes a new boundary:

- Translations may be edited by non-engineering staff via a SaaS tool.
- A placeholder may be in text in language A yet inside an attribute/URL in language B.
- A “translate-html” helper may disable escaping to preserve formatting.
- Translation bundles may be updated outside the app build/review process.

### Better design

1. Use **typed placeholders** and text binding for user values.
2. When bold/link formatting is needed, prefer **component interpolation** or framework-controlled markup fragments over raw HTML strings from translators.
3. Define permissions for editing translation strings and a review/publish workflow.
4. Check all locales, not only the default locale.
5. Test values containing `<`, quotes, emoji, and HTML entity-looking text across locales.

Never treat “a string from a translation file” as unconditionally trusted HTML; provenance and output context determine parsing authority.

## 38. Markdown, BBCode, WYSIWYG, and rich HTML

An application may accept Markdown:

~~~markdown
**Chào** [tài liệu](https://example.test/)
~~~

A Markdown renderer converts source into HTML. This is a **text-to-HTML transformation**, unlike plain-text autoescaping:

~~~text
Untrusted Markdown
 -> Markdown parser
 -> HTML fragment
 -> HTML sanitization + URL policy
 -> approved HTML sink
~~~

Some engines allow raw HTML inside Markdown, arbitrary link protocols, or custom plugins. Before enabling rich text:

- Specify whether **raw HTML** is allowed.
- Check URL schemes/hosts and image/media embedding.
- Limit document size/depth, node count, and output size.
- Use a sanitizer after Markdown→HTML when policy requires it, rather than trusting Markdown syntax to be safe by itself.
- Check renderer/plugin versions and output in a real browser.

**HTML-escaping Markdown before parsing** is not a general solution: it can break semantics and encourage downstream decode/bypass code. Choose an explicit pipeline per product contract.

## 39. Third-party widgets: escaping buried inside dependencies

A chart/table/tooltip component may have APIs:

~~~javascript
chart.setTooltipContent(userDescription);
table.setCellLabel(userName);
editor.loadPreview(userMarkdown);
~~~

The method name does not reveal whether the implementation uses `textContent` or `innerHTML`. Before passing untrusted text:

1. Read the library's documentation/API contract for the version in use.
2. Check for callbacks allowing a DOM node/text return instead of raw HTML.
3. Identify any helper named `html`/`unsafe`/`raw`.
4. Check whether plugins disable a sanitizer or alter its allowlist.
5. If only an HTML string API exists, use an approved sanitizer/narrow wrapper and E2E DOM tests.
6. Run regression tests after every dependency upgrade.

### Alternative approach

~~~javascript
function makeTooltipTextNode(description) {
  const node = document.createElement("span");
  node.textContent = description;
  return node;
}
~~~

This is an example **DOM node builder**; usable only if the widget actually supports accepting a node. Never convert text into HTML simply because a library method is named “content”.

## 40. Email, logs, and admin dashboards: data passes through multiple renderers

A record entered today may appear tomorrow in:

~~~text
Feedback form
 -> database (plain text)
 -> HTML email template
 -> support agent inbox preview
 -> admin dashboard
 -> CSV export
 -> data warehouse dashboard
~~~

Each consumer needs its own serialization:

- **HTML email:** HTML text escaping, safe links, email-specific templating.
- **Plain text email:** keep raw text, while email headers need their own serializer.
- **Admin dashboard:** JSX/text binding or escaped server template; never trust data simply because it came from the DB.
- **CSV:** CSV serialization and spreadsheet-client formula-safe policy.
- **Logs/SIEM:** structured logging; do not render raw HTML/Markdown from input.
- **PDF/doc generation:** use the tool's text/layout APIs; do not treat HTML-escaped text as a universal format.

If the application stores `&lt;b&gt;...` in the database to be “safe”, downstream exports will display entities or developers will add an ad-hoc decoder, causing **second-order injection** when the data is re-parsed.

## 41. Double encoding and escape/decode ordering

An HTML text encoder is not idempotent:

~~~javascript
function escapeHtmlText(value) {
  if (typeof value !== "string") {
    throw new TypeError("Expected text");
  }
  return value
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;")
    .replace(/'/g, "&#39;");
}

const raw = "<b>Lan</b>";
const once = escapeHtmlText(raw);
const twice = escapeHtmlText(once);
console.assert(once === "&lt;b&gt;Lan&lt;/b&gt;");
console.assert(twice !== once);
~~~

Do not use this snippet to replace browser text APIs; it merely illustrates HTML **source** representation when building in a text context.

### Typical bug sequence

1. Controller escapes comment before saving.
2. Template autoescapes the already-escaped comment a second time.
3. UI displays literal `&lt;`.
4. Dev writes `decodeEntities(comment)` and assigns `innerHTML`.
5. Stored text gains an opportunity to become markup on the next render.

**Fix the dataflow; do not patch with a “smart decode”.** Keep canonical text in storage; render at the sink in the proper mode; migrate pre-escaped data with a process that distinguishes encoded data from literal entities.

## 42. Migrations and changing engines/template extensions

Operational changes can silently alter escaping behavior:

- Renaming `.html` to `.txt` or a template extension not matched by the autoescape callback.
- Moving a Jinja2 file template to `from_string`.
- Migrating EJS to Handlebars while retaining a raw output helper.
- Replacing a React text node with a widget expecting HTML strings.
- Changing Blade escaped echo to raw echo to preserve formatting.
- Adding a translation helper or Markdown preview plugin.
- Changing sanitizer versions or allowed tags/links policies.
- Moving an SSR renderer to client hydration code with DOM mutations.

### Change checklist

1. Document current escaping modes per engine and template type.
2. Create negative fixtures with data containing `<`, `&`, quotes, Unicode, and URLs.
3. Capture HTML source and DOM structure before migration.
4. Review all raw/bypass helpers and shared component paths.
5. Run regression tests for web/email/admin/export.
6. If changing sanitizer policy, check backward compatibility for stored rich content.
7. Enable canary/monitoring for browser errors and reported security events per policy.
8. Have a rollback plan; avoid toggling global autoescape to fix a single view.

## 43. Operationalizing config: “autoescape on by default” is not enough

An operational policy may require:

| Component | Policy | Verification |
|---|---|---|
| HTML templates | Autoescape on / explicit mode | Startup/test config assertion |
| String templates | Disabled for untrusted template source; fixed source must explicitly set autoescape | Source review + unit test |
| Raw HTML bypass | Only inside approved wrapper/module | Static search + codeowner review |
| Rich HTML sanitizer | Owned version/policy | Unit corpus + browser E2E |
| URLs | Scheme/destination policy | Invalid schemes/hosts tests |
| JSON embedding | Framework-supported HTML-safe serializer | Browser parse + JSON round-trip |
| DOM sinks | Prefer text APIs, limit raw HTML | Linter/static analysis + integration |
| CSP/Trusted Types | Browser-appropriate defense-in-depth | Policy tests/report-only rollout |
| Email templates | Separate HTML/text outputs | Snapshot + sanitization test |
| Logger/admin viewer | Structured, redacted, safe text | Privacy/security tests |

### Do not edit config based on assumptions

A framework upgrade can change modes or plugin behavior. **Read release notes/API docs in actual deployment work** and run tests; this lesson does not treat an overview table as a permanent guarantee across all versions.

## 44. Code ownership, exception registry, and auditing raw output

To prevent safe modes from being bypassed for a minor UI request, teams can organize:

1. **View engine configuration owner** (backend platform).
2. **Sanitizer and trusted HTML wrapper owners** (AppSec + frontend).
3. **Review gate** for `safe/raw/innerHTML/v-html/th:utext`.
4. **Exception registry**: purpose, owner, input provenance, sanitizer version, test ID, and review date.
5. **Linter/static rules** detecting unsafe sink constructs, while reviewing context to avoid false positives.
6. **Regression corpus** with negative valid text and malicious-looking syntax fixtures under test authority.
7. **CI tests** proving escaping mode on the actual engines.
8. **Upgrade playbook** re-running tests when framework/template engine versions change.
9. **Incident feedback** turning findings into tests and fixing directly where trust boundaries were crossed.

Never create a global helper `renderAsSafeHtml(raw, true)` usable by any caller; that reduces policy to a boolean and destroys provenance.

## 45. Testing the real template engine: do not test only an encoder helper

A unit test `escapeHtmlText("<") === "&lt;"` proves only the standalone encoder. It does not ensure **the view has that mode enabled** or that data is not decoded/reparsed after rendering.

### Jinja2 render test

~~~python
import unittest
from jinja2 import Environment, DictLoader, select_autoescape


class JinjaEscapingModeTests(unittest.TestCase):
    def setUp(self):
        self.env = Environment(
            loader=DictLoader({
                "profile.html": "<p>{{ name }}</p>",
            }),
            autoescape=select_autoescape(
                enabled_extensions=("html",),
                default_for_string=True,
                default=True,
            ),
        )

    def test_html_template_escapes_plain_text(self):
        template = self.env.get_template("profile.html")
        raw = '<img src="invalid">'
        rendered = template.render(name=raw)

        self.assertIn("&lt;img", rendered)
        self.assertNotIn("<img", rendered)
        self.assertIn("<p>", rendered)  # Template-owned markup.

    def test_html_template_preserves_display_value(self):
        raw = "Công ty <QA> & phát triển"
        html = self.env.get_template("profile.html").render(name=raw)
        self.assertIn("&lt;QA&gt;", html)
        self.assertIn("&amp;", html)


if __name__ == "__main__":
    unittest.main()
~~~

This test can run with Jinja2 declared in project dependencies. It verifies **HTML source**, not browser parsing/hydration; E2E tests are needed if content passes to client scripts or third-party widgets.

### Django template engine test

~~~python
from django.template import Context, Engine

engine = Engine(autoescape=True)
template = engine.from_string("<p>{{ note }}</p>")
html = template.render(
    Context({"note": "<b>đây là text</b>"})
)

assert "<b>đây là text</b>" not in html
assert "&lt;b&gt;" in html
~~~

This example is for **Django Templates** and requires an appropriate Django environment/dependencies. A production test must exercise the **real application render path**, because a view might use a different template backend or settings.

## 46. Static checks: spotting easily missed bypass paths

Look (via linter/static analysis or code review, not necessarily naive grep) for constructs such as:

~~~text
safe | raw | mark_safe | Markup | SafeString
autoescape off | autoescape false
dangerouslySetInnerHTML | v-html | {@html}
th:utext | bypassSecurityTrustHtml
innerHTML | outerHTML | insertAdjacentHTML
document.write | eval | new Function
compile(templateFromUser) | from_string(untrusted)
raw HTML echo in Blade/EJS/Handlebars
~~~

### Do not label every occurrence an exploit

A `dangerouslySetInnerHTML` may receive policy-sanitized content; `mark_safe` may wrap static code-authored markup. Static signals require **reviewing provenance and output sink**, not declaring a vulnerability solely from an API name.

### Easier rules to automate

1. Force all calls to raw HTML sinks through an **approved module**.
2. Flag trust wrapper constructors outside allowlisted paths.
3. Flag template source creation from request/DB fields lacking a restricted-template policy.
4. Flag disabling global autoescaping in HTML render environments.
5. Flag unescaped output in view templates carrying user content per test fixtures.
6. Require owner review on dependency version/sanitizer policy changes.

## 47. Playwright: verifying the DOM creates no unintended markup

Standalone fixture example running with `@playwright/test`:

~~~javascript
import { test, expect } from "@playwright/test";

test("plain text remains text and not a DOM image", async ({ page }) => {
  await page.setContent('<div id="comment"></div>');
  const raw = '<img src="invalid" onerror="alert(1)">';

  await page.locator("#comment").evaluate((element, text) => {
    element.textContent = text;
  }, raw);

  await expect(page.locator("#comment")).toHaveText(raw);
  await expect(page.locator("#comment img")).toHaveCount(0);
  await expect(page.locator("#comment script")).toHaveCount(0);
});

test("text with ampersand is not pre-escaped", async ({ page }) => {
  await page.setContent('<p id="note"></p>');
  const raw = "A&B <QA>";

  await page.locator("#note").evaluate((element, text) => {
    element.textContent = text;
  }, raw);

  await expect(page.locator("#note")).toHaveText(raw);
  await expect(page.locator("#note")).not.toHaveText("&amp;");
});
~~~

These tests prove the difference between **DOM text vs HTML parser** in a fixture; they do not prove the real product route/backend uses `textContent`. You need **E2E tests running from API/stored records to deployed components**, checking all render modes and client hydration.

## 48. React server render test: proper escaped output in JSX text

Example runnable in a Node environment with React and `react-dom` installed:

~~~javascript
import assert from "node:assert/strict";
import React from "react";
import { renderToStaticMarkup } from "react-dom/server";

const raw = '<img src="invalid" onerror="alert(1)">';
const element = React.createElement("p", null, raw);
const html = renderToStaticMarkup(element);

assert.equal(html.includes("<img"), false);
assert.equal(html.includes("&lt;img"), true);
~~~

The goal is verifying **the framework's JSX text binding**. Never infer how a custom component renders content from testing React's built-in `p`: a custom component could still call `dangerouslySetInnerHTML` or use a third-party chart tooltip.

### Test raw sink policy separately

If the application has a `RichHtmlViewer`, tests must verify:

1. Input passes through the **approved sanitizer**.
2. Elements/attributes outside the allowlist are stripped.
3. URLs are filtered per policy.
4. Post-render DOM matches allowed markup.
5. `RichHtmlViewer` does not accept raw plain text just because a caller passed `isTrusted=true`.

## 49. Testing URL policy and HTML-safe script serialization

Using the helpers from sections 24 and 27:

~~~javascript
import assert from "node:assert/strict";

const accepted = approvedExternalUrl(
  "https://example.test/docs?q=a%26b"
);
assert.equal(new URL(accepted).protocol, "https:");

for (const input of [
  "javascript:alert(1)",
  "data:text/html,fixture",
  "http://example.test/",
  "file:///etc/hosts",
  "/relative/path",
  "https://user:pass@example.test/",
]) {
  assert.throws(() => approvedExternalUrl(input));
}

const inputState = {
  text: "</script><b>example</b>",
  ampersand: "A&B",
};
const serialized = serializeForHtmlScript(inputState);
assert.equal(serialized.includes("<"), false);
assert.deepEqual(JSON.parse(serialized), inputState);
~~~

**Limitation:** this URL policy test only requires an HTTPS absolute URL and forbids credentials; **it does not check hostname trust** or SSRF protections. For link navigation, the app must decide whether arbitrary external hosts are permitted. For server fetches, egress/DNS/IP/redirect checks are mandatory.

## 50. Testing SSR and hydration against a real record

An important integration test:

~~~text
User creates note with markup-looking text
 -> DB stores canonical plain text
 -> SSR renders HTML source
 -> Browser parses DOM
 -> Client hydrates
 -> User opens modal/edit/tooltip
 -> Browser updates DOM
~~~

Assertions:

1. DB keeps the exact text without storing HTML entities instead of original data.
2. SSR HTML source is properly encoded in text/attribute contexts.
3. Browser DOM displays the exact text with no extra elements/handlers.
4. Initial JSON state is embedded/parsed safely.
5. Client component updates do not switch to a raw HTML sink.
6. Modals/tooltips/tables/exports follow the proper policy even if they are separate render paths.
7. Another tenant cannot read the record from the API even though the UI renders safely.
8. Switching locale/theme does not drop or double-escape characters.

Never inspect only an HTML snapshot and conclude the whole frontend is safe; **browser DOM and event behavior** confirm what the parser actually did.

## 51. Framework escaping mode test matrix

The cases below use **synthetic fixtures**. Every row must be applied to a specific framework/version/template/output. `PASS` does not necessarily mean data is accepted: if a field violates schema, **rejecting before the sink** is also a valid outcome. If data is valid plain text, the system must **display it accurately as text and prevent the parser from interpreting it as unintended code/markup**.

| ID | Context/condition | Expected |
|---|---|---|
| FM-001 | Django template text interpolation | Escaped HTML text by default when mode is on |
| FM-002 | Django `|safe` with raw user text | Code review/test flags unsafe bypass |
| FM-003 | Django `{% autoescape off %}` on user text | Must not appear in plain-text path |
| FM-004 | Django `format_html` with static markup + dynamic arg | Arg escaped in context |
| FM-005 | Django `mark_safe` on string concatenation | Fails review gate |
| FM-006 | Jinja2 `.html` with `select_autoescape` | Plain text escaped |
| FM-007 | Jinja2 template extension outside config | Mode must have explicit contract/test, no guessing |
| FM-008 | Jinja2 `from_string` in custom environment | Escaping mode verified |
| FM-009 | Jinja2 `|safe` on raw input | Forbidden or gated by prior sanitizer policy |
| FM-010 | Jinja2 block-level `autoescape false` | Exists only in approved cases, with tests |
| FM-011 | Jinja2 `Markup(userInput)` | Do not grant trust to raw input |
| FM-012 | Jinja2 template source from user note | Not compiled in plain-text flow |
| FM-013 | Flask file-based HTML render | Autoescape checked per route/config |
| FM-014 | Flask custom Jinja environment | Does not implicitly inherit Flask's policy |
| FM-015 | Twig escaped expression in HTML text | Rendered as text |
| FM-016 | Twig `|raw` with unsanitized comment | Never emitted raw into HTML |
| FM-017 | Twig non-HTML autoescape strategy | Tested against real output context |
| FM-018 | Blade `{{ $value }}` | HTML escaping for plain text |
| FM-019 | Blade `{!! $value !!}` from user input | Blocked or approved rich HTML only |
| FM-020 | Blade JSON embedded in HTML script | Uses framework/version safe helper |
| FM-021 | Thymeleaf `th:text` | Escaped text in HTML mode |
| FM-022 | Thymeleaf `th:utext` from plain text | Not used |
| FM-023 | Thymeleaf text vs HTML template mode | Tests match actual parser output |
| FM-024 | Handlebars `{{value}}` | Plain text escaped |
| FM-025 | Handlebars `{{{value}}}` | Raw bypass reviewed separately |
| FM-026 | Handlebars `SafeString` helper from raw input | Fails security review |
| FM-027 | Mustache escaped interpolation | Does not become HTML markup |
| FM-028 | Mustache unescaped interpolation | Approved HTML only |
| FM-029 | EJS `<%= value %>` | Escaped output |
| FM-030 | EJS `<%- value %>` with user comment | Not rendered raw |
| FM-031 | React JSX string child | Text creates no new DOM node |
| FM-032 | React `dangerouslySetInnerHTML` on plain text | Not used |
| FM-033 | React sanitized HTML fragment | Browser DOM stays within allowlist |
| FM-034 | React dynamic `href` | URL policy enforced |
| FM-035 | React dynamic props/style from user JSON | Raw privileged prop names disallowed |
| FM-036 | Vue `{{value}}` text interpolation | Text retains original meaning |
| FM-037 | Vue `v-text` | Creates no markup |
| FM-038 | Vue `v-html` raw content | Requires approved sanitizer/trust |
| FM-039 | Vue dynamic `:href` | Scheme/destination policy |
| FM-040 | Angular interpolation | Plain text not HTML-evaluated |
| FM-041 | Angular `[innerHTML]` | Sanitization checked per context/version |
| FM-042 | Angular `bypassSecurityTrustHtml` from raw input | Forbidden |
| FM-043 | Angular bypass resource URL/script trust | Capability context reviewed separately |
| FM-044 | Svelte `{value}` | Text escaped |
| FM-045 | Svelte `{@html value}` | Raw HTML bypass inspected |
| FM-046 | Source text with `<b>` | Displayed literally in plain text |
| FM-047 | Text containing `&` | Does not corrupt displayed value |
| FM-048 | Text containing single/double quotes | Does not break out of HTML attribute |
| FM-049 | Text with existing `&lt;` | Not decoded into HTML |
| FM-050 | Text containing emoji/Unicode | Proper round-trip, no encoding corruption |
| FM-051 | Empty/null/missing field | Follows schema; no coercion into raw HTML |
| FM-052 | DB record already storing HTML entities | Test detects double encoding/data migration need |
| FM-053 | Template output decoded and assigned to `innerHTML` | No secondary parsing of plain text |
| FM-054 | HTML quoted attribute text | Does not inject extra attributes |
| FM-055 | HTML unquoted attribute from raw input | Not used |
| FM-056 | User-selected dynamic attribute name | Server/component allowlist |
| FM-057 | Event-handler attribute from raw input | Does not create script execution sink |
| FM-058 | URL `javascript:` in `href` | Rejected by URL policy |
| FM-059 | Out-of-policy `data:` URL | Rejected |
| FM-060 | Allowed HTTPS URL | Links to right destination |
| FM-061 | Lookalike URL host when allowlist required | Exact host policy rejects |
| FM-062 | URL with credentials | Rejected if prohibited by policy |
| FM-063 | 6-digit hex CSS color | Accepted per policy |
| FM-064 | CSS color with extra raw declaration | Rejected |
| FM-065 | `style.cssText` from raw input | Not used |
| FM-066 | CSS selector identifier | `CSS.escape`/proper DOM API, not confused with value |
| FM-067 | HTML page embedding JSON with `</script>` | Does not close script tag early |
| FM-068 | HTML-safe JSON serialization | Proper `JSON.parse` round-trip |
| FM-069 | Raw `JSON.stringify` concatenated in HTML script | Regression test detects risk |
| FM-070 | Plain JSON HTTP response | Proper JSON serializer/MIME, safe client render |
| FM-071 | Markdown containing raw HTML | Renderer policy + sanitizer |
| FM-072 | Markdown link violating URL policy | Destination rejected/neutralized |
| FM-073 | Rich HTML with valid `strong` | Allowed markup rendered |
| FM-074 | Rich HTML with event handler | Removed by sanitizer |
| FM-075 | Sanitized HTML subsequently concatenated with raw HTML | No post-sanitizer bypass |
| FM-076 | Trusted wrapper created from raw input | Does not bypass trust policy |
| FM-077 | Trusted Types policy returning raw source | Fails review, no trust-all |
| FM-078 | CSP blocked inline script report | Investigate context, do not auto-conclude exploit |
| FM-079 | SSR text before hydration | Proper HTML source escaping |
| FM-080 | SSR data after hydration | DOM text remains accurate, no added markup |
| FM-081 | Third-party tooltip receiving text | Verify real API uses text vs HTML |
| FM-082 | New translation locale containing markup | Component text/format policy not bypassed |
| FM-083 | HTML email using stored text | HTML template escapes at sink |
| FM-084 | Plain-text email using stored text | No entities shown from pre-escaping |
| FM-085 | CSV export using stored text | CSV + formula safety, no HTML encoding |
| FM-086 | Log viewer receiving markup-looking text | Structured logging, safe text rendering |
| FM-087 | Template filename changed `.html` → `.txt` | Mode regression detected |
| FM-088 | Framework version/sanitizer upgrade | Re-run escape/sanitization corpus |
| FM-089 | Cross-tenant user with valid ID | Authz denies despite proper output escaping |
| FM-090 | Sanitizer error/timeout | Fail closed, no fallback to raw HTML |

### Critical assertions

- **Text fidelity:** browser displays plain text accurately without losing `<`/`&` or showing literal entities from double encoding.
- **DOM structure:** no new tags/attributes/handlers created from plain text.
- **URL/CSS policy:** values validated by destination/grammar, not merely HTML-escaped.
- **Rich HTML:** only markup within the sanitizer allowlist.
- **Mode integrity:** every render path uses the approved engine/template mode.
- **Authority:** escaping does not replace principal/tenant read/write permissions.
- **No unsafe fallback:** validator/sanitizer errors never fall back to raw output.

## 52. Common misconceptions

| Misconception | Reality | How to handle |
|---|---|---|
| “Framework auto-escapes so XSS is impossible” | Bypass/raw sinks and other contexts still exist | Inventory paths/modes |
| “All `{{value}}` escape” | Each template engine/config has its own semantics | Test the real renderer |
| “Autoescape is always on by default” | Depends on environment/template name/type | Explicit config + CI assertion |
| “`|safe` means already sanitized” | Usually a marker that skips escaping | Approved sanitizer beforehand |
| “`Markup` cleans HTML automatically” | Constructor may simply grant trust | Restrict wrapper creation rights |
| “`format_html` makes every URL safe” | HTML-escaping arguments is insufficient for URL policy | Parse/allowlist destination |
| “Twig `|raw` only makes text bold” | Opens HTML parser to raw data | Policy-driven rich HTML renderer |
| “Blade `{!! !!}` is how to fix escaped text” | Bypassing escaping can cause XSS | Fix dataflow/canonical storage |
| “Thymeleaf `th:utext` escapes better” | It is unescaped text output | Use `th:text` for plain text |
| “Handlebars SafeString protects against injection” | Wrapper can skip escaping | Check source and construction |
| “React `dangerouslySetInnerHTML` is safe because React” | It is a raw HTML sink | Approved rich HTML only |
| “Vue `v-html` sanitizes automatically” | Raw HTML rendering is not a sanitizer | Sanitizer + URL policy |
| “Angular `bypassSecurityTrustHtml` sanitizes” | API bypasses contextual sanitization | Do not use for raw user HTML |
| “Svelte `{@html}` is like `{value}`” | One parses HTML, the other renders text | Separate modes |
| “Escaped HTML text is safe in `href`” | Scheme/host carry independent risk | URL policy |
| “Quoted attributes only need `<` escaped” | Quotes and parser state also matter | Framework/DOM attribute API |
| “`setAttribute` is safe for all attributes” | Event handlers/URL/style have special semantics | Allowlist attribute names |
| “`textContent` is always text-only on every tag” | `script`/`style` have code/CSS semantics | Ordinary text elements only |
| “`JSON.stringify` suffices for embedding JSON in HTML script” | HTML parser acts on closing script delimiter | HTML-safe JSON serialization |
| “Already escaped on server so client doesn't need care” | Hydration/widgets can re-parse data | Browser DOM tests |
| “Data from DB is trusted HTML” | Storage does not change controlling source | Encode at consumer |
| “Just replace `<script>` with empty string” | HTML parser has many representations/contexts | HTML-aware sanitizer |
| “`CSS.escape` sanitizes `style.cssText`” | `CSS.escape` is for identifiers | Property allowlist/typed API |
| “CSP replaces template escaping” | CSP is defense-in-depth | Keep safe sinks |
| “Trusted Types cleans data automatically” | It restricts/enforces types at certain sinks | Policy invokes a real sanitizer |
| “Templates with autoescape cannot have SSTI” | Template compiler can evaluate user-supplied source | Forbid compiling untrusted template source |
| “An HTML sanitizer is also safe for SQL/OS” | Grammars are completely different | Parameterized/structured APIs |
| “One sanitizer works forever” | Policies/libraries/browsers evolve | Versioned regression |
| “Once rendered safely, data stays safe forever” | Switching sinks or decoding breaks provenance | Revalidate for new sinks |
| “Snapshot testing is enough” | Browser DOM/hydration may differ from source | E2E DOM assertions |
| “Escape as early as possible” | Causes double encoding and loses context | Store canonical, escape at sink |
| “Enabling raw in just one component is low risk” | Shared components are used across many flows | Render tree/dataflow review |
| “No CSP reports means no XSS” | Telemetry depends on browser/policy/coverage | Prevention tests and monitoring |
| “Escaped text means the user is authorized to view it” | Escaping does not solve authz | Resource/tenant permissions |

## 53. Escaping mode code review and operations checklist

### A. Inventory, config, and versions

1. Are all template engines/frameworks rendering HTML listed?
2. Are the deployed version and code path of each engine identified?
3. Is each environment's autoescape configuration documented?
4. Do file-based templates, from-string templates, macros, and includes have clear modes?
5. Do `.html`, `.txt`, `.xml`, and `.js` extensions have appropriate strategies?
6. Are HTML/XML/TEXT/JavaScript template modes distinguished?
7. Are there tests catching unintended disabling of global autoescape?
8. Is there an owner for escaping/sanitizer configuration?
9. Is there change control when altering template extensions/versions?
10. Do regression fixtures include markup-like characters and Unicode?

### B. Data model and provenance

11. Is plain text stored canonically without HTML-encoding on DB write?
12. Are PlainText, RichHtmlSource, ApprovedRichHtml, URL, and CSS token distinguished?
13. Are data sources from HTTP/DB/queue/partner/AI output tracked?
14. Is stored/legacy content treated as untrusted at new consumers?
15. Is it clear who is allowed to construct trusted wrappers?
16. Are there helpers arbitrarily granting trust to raw strings?
17. Are there post-guard decode/normalize steps that alter semantics?
18. Is a generic `isSafe` flag shared across all contexts?
19. Is unknown third-party data checked before rendering?
20. Is authorization independent of escaping?

### C. Output sinks and modes

21. Does plain text on HTML pages use text binding/HTML autoescape?
22. Are HTML attributes quoted/serialized according to context?
23. Do dynamic tag/attribute names have exact allowlists?
24. Do dynamic URL values have a scheme/destination policy?
25. Do `srcset`, `srcdoc`, iframes, and embedded content have dedicated policies?
26. Does dynamic CSS use a property/enum allowlist rather than raw `cssText`?
27. Does inline JavaScript avoid concatenating raw data as source?
28. Does JSON initial state use an HTML-safe script serializer?
29. Does rich HTML have an approved sanitizer and allowlisted markup?
30. Do CSV, email, XML, and HTTP headers have their own serializers?
31. Is user data after `JSON.parse` rendered with safe DOM APIs?
32. Is `textContent` used only on ordinary text elements?
33. Are there internal third-party widgets calling `innerHTML` unbeknownst to callers?
34. Is the DOM tested after hydration/client updates?

### D. Framework bypass controls

35. Are Django `|safe`, `mark_safe`, `autoescape off` reviewed?
36. Do Jinja2 `|safe`, `Markup`, `autoescape false` have approved provenance?
37. Does Jinja2 from-string compilation take template source only from trusted code?
38. Are Twig `|raw` and escaping strategies tested in the right context?
39. Is Blade `{!! !!}` used only for approved HTML?
40. Is Thymeleaf `th:utext` restricted to rich HTML flows?
41. Do Handlebars triple mustache/`SafeString` have a review guard?
42. Is EJS unescaped output blocked from plain-text fields?
43. Does React `dangerouslySetInnerHTML` have a sanitizer policy?
44. Does Vue `v-html` have an approved rich HTML contract?
45. Are Angular bypass-trust APIs reviewed for privilege and context?
46. Does Svelte `{@html}` have approved provenance?
47. Can framework helpers/macros returning safe HTML be called in the wrong context?
48. Do linters/static analysis detect the unsafe constructs above?
49. Do raw bypass exceptions have an owner, rationale, tests, and review date?

### E. Verification and operations

50. Do unit tests verify HTML text vs raw output?
51. Do tests use real engine/template configs instead of overly simplified mocks?
52. Do browser DOM tests verify no tags/handlers are created from text?
53. Are quotes/ampersand/Unicode/double encoding tested?
54. Do URL tests cover unsafe schemes, credentials, and host policies?
55. Do HTML-safe JSON tests cover closing script delimiters/round-trips?
56. Do rich HTML sanitizer tests cover both allowed and disallowed cases?
57. Are SSR + hydration + third-party component tests executed?
58. Do email/admin/CSV share canonical data while using distinct output policies?
59. Are cross-tenant/field-level authorization tests present?
60. Are template extension/mode migration tests present?
61. Do sanitizer errors fail closed rather than falling back to raw output?
62. Are CSP/Trusted Types tested on supported browsers without replacing prevention?
63. Does CI require owner/reviewer sign-off on bypass code changes?
64. Does the regression corpus include unusual valid data to avoid overblocking?
65. Do logs/SIEM/notifications avoid raw secrets and secondary content XSS?
66. Can findings be reproduced via test ID/build/version/corpus?
67. Do dependency upgrades re-run tests against the real renderer?
68. Is there a rollback plan if a mode migration causes data fidelity loss or opens XSS?
69. Does code review follow source → transform → mode → sink → parser?
70. Are test evidence limitations and uncovered sinks explicitly recorded?

**Checklists should not be ticked by gut feel.** For every “yes”, point to the config/code path, test case, and actual observed behavior. Never use output escaping to mask an authorization or template-source compilation bug.

## 54. Integrated scenario: SaaS support portal across multiple frameworks/render modes

A customer support portal has the following capabilities:

- Backend API receives tickets with `title`, `noteText`, `websiteUrl`, and optional `richDescriptionSource`.
- Backend uses **Django Templates** to send HTML emails.
- Frontend uses **React** to display tickets and edit notes.
- Admin dashboard is being migrated from server-rendered HTML to React client-side navigation.
- A Markdown preview plugin renders knowledge-base articles.
- A worker exports CSV/reports; each tenant may view only its own tickets.

### Test data

~~~json
{
  "title": "Lỗi <thanh toán> & phụ phí",
  "noteText": "Nhờ kiểm tra <b>trước 16:00</b>",
  "websiteUrl": "https://docs.example.test/help?q=fees%26tax",
  "richDescriptionSource": "**Ghi chú quan trọng**"
}
~~~

The `<b>` characters in `noteText` have **textual meaning**, not HTML tags. If the product wants rich content, use a separate field and policy instead of guessing from whether a string contains `<`.

### Problematic legacy design

~~~python
def unsafe_create_ticket(payload, repo):
    # WRONG: HTML escaping at the data layer.
    note = payload["noteText"].replace("<", "&lt;")
    return repo.insert({
        "title": payload["title"],
        "noteText": note,
        "websiteUrl": payload["websiteUrl"],
        "richDescriptionSource": payload["richDescriptionSource"],
    })
~~~

~~~jsx
// WRONG: plain-text note passed into a raw HTML parser.
function LegacyTicket({ ticket }) {
  return (
    <div>
      <h2>{ticket.title}</h2>
      <section dangerouslySetInnerHTML={{
        __html: ticket.noteText
      }} />
      <a href={ticket.websiteUrl}>Hướng dẫn</a>
    </div>
  );
}
~~~

Issues:

1. Replacing only `<` is incomplete HTML escaping and corrupts the data model.
2. `noteText` after storage no longer matches the source value; React text binding would double-encode it.
3. `dangerouslySetInnerHTML` **bypasses escaping** in one consumer; if data comes from elsewhere or is decoded after storage, the boundary is breached.
4. `websiteUrl` is assigned without a product URL destination policy.
5. `richDescriptionSource` lacks a policy for Markdown/raw HTML/link schemes.
6. The repository shows no evidence of tenant/resource authorization before releasing data.
7. Email/CSV/admin may reuse the same HTML-escaped fields in the wrong context.

### Replacement contract

~~~text
Ticket.title: PlainText, required, <= 120 Unicode code points
Ticket.noteText: PlainText, required, <= 4000 code points
Ticket.websiteUrl: ApprovedExternalHttpsUrl
Ticket.richDescriptionSource: RichTextSource (optional)
Ticket.tenantId: server-owned from authenticated principal
Ticket.id: opaque, generated server-side
~~~

The **120/4000** limits are illustrative and must come from product requirements. Never promote `tenantId` from the request body into authority simply because its type matches.

### Backend creates ticket with canonical data

~~~python
def parse_ticket_input(body):
    if not isinstance(body, dict):
        raise TypeError("Expected object")
    allowed = {
        "title", "noteText",
        "websiteUrl", "richDescriptionSource",
    }
    if not set(body).issubset(allowed):
        raise ValueError("Unsupported field")

    title = body.get("title")
    note = body.get("noteText")
    if not isinstance(title, str) or not 1 <= len(title) <= 120:
        raise ValueError("Invalid title")
    if not isinstance(note, str) or not 1 <= len(note) <= 4000:
        raise ValueError("Invalid note")

    rich = body.get("richDescriptionSource")
    if rich is not None and (
        not isinstance(rich, str) or len(rich) > 8000
    ):
        raise ValueError("Invalid rich source")

    return {
        "title": title,
        "noteText": note,
        "websiteUrl": body.get("websiteUrl"),
        "richDescriptionSource": rich,
    }
~~~

This function is an **illustrative DTO parser**, not production-ready: it still needs `websiteUrl` validation via a real URL parser/policy, HTTP body size limits, Unicode rules, business unknown/missing field handling, and resource authorization. The core point is **not HTML-escaping title/note upon storage**.

### React card with clear boundaries

~~~jsx
function TicketCard({ ticket }) {
  return (
    <article>
      <h2>{ticket.title}</h2>
      <p className="ticket-note">{ticket.noteText}</p>
      <a
        href={approvedExternalUrl(ticket.websiteUrl)}
        rel="noopener noreferrer"
      >
        Tài liệu
      </a>
    </article>
  );
}
~~~

`approvedExternalUrl` is the policy helper illustrated in section 24; production may need a trusted host allowlist. To preserve plain-text line breaks, use CSS `white-space: pre-wrap` on `ticket-note` instead of converting `\n` into concatenated HTML source.

### HTML email via Django Templates

~~~django
<!-- ticket_email.html -->
<h1>{{ ticket.title }}</h1>
<p>{{ ticket.noteText }}</p>
<a href="{{ ticket.websiteUrl }}">Hướng dẫn</a>
~~~

This is an HTML template with **text/attribute escaping**, yet `ticket.websiteUrl` must still be validated as an approved URL at the service before rendering. If the same fields go into a plain-text email, use a text formatter rather than sending HTML-escaped content.

### Rich description has a dedicated path

~~~text
richDescriptionSource
 -> Markdown parser with explicit raw HTML policy
 -> HTML-aware sanitizer (allowed tags/attrs/URLs)
 -> ApprovedRichHtml value
 -> reviewed RichContent component/sink
~~~

Do not sneak `dangerouslySetInnerHTML` onto `noteText`. For `RichContent`, only a module with clear ownership may create trusted HTML and invoke the raw sink. Tests must cover browser DOM, trusted links, sanitizer failures, and policy version. If the sanitizer fails, **never fall back to raw rich source**.

### Worker, CSV, and tenant

~~~text
Ticket event -> queue ticket ID
 -> worker re-checks principal/tenant authorization
 -> DB query with bound parameters
 -> HTML email text template / CSV serializer
 -> authorized recipient/download
~~~

The worker must not treat ticket content as “trusted” because `status=approved` or because it was previously rendered on the web. `approved` is a **business state**, not a certificate that HTML/URL/SQL grammars are safe.

### Integration/E2E test suite for the scenario

1. Backend stores `title`/`noteText` **verbatim** in the fixture DB.
2. Django HTML email escapes text properly, creating no tags from plain text.
3. React ticket card displays `<b>` as text and creates no `b` element.
4. Names with `&`/Unicode render accurately without double encoding.
5. `javascript:`/`data:` URLs are rejected by policy.
6. Valid HTTPS URLs parse/serialize properly; host rules match product policy.
7. Markdown with allowed formatting renders according to sanitizer policy.
8. Markdown/raw HTML containing disallowed attributes is stripped.
9. When the sanitizer fails, rich preview shows a controlled error or safe text fallback, **not raw HTML**.
10. SSR initial ticket JSON does not prematurely close the HTML script element.
11. Client hydration/tooltips/modals do not turn plain text into raw HTML.
12. CSV exporter does not use HTML entities as cell data and applies spreadsheet-safe policy.
13. A ticket ID belonging to tenant B is rejected at the API for tenant A's principal.
14. Delayed workers still recheck permissions/state per policy.
15. Migrating from Django SSR to React leaves no unescaped gaps in the admin UI.
16. Extension/engine/template helper changes are covered by CI mode tests.
17. New raw/trusted HTML sinks require owner review.
18. No raw PII/user HTML appears in SIEM notifications.

### Expected outcome

An implementation is satisfactory when **each consumer has an appropriate output policy**, canonical data retains its meaning in storage, URLs validate destinations, rich content uses a sanitizer, and permissions do not depend on escaping. A screenshot without an `alert` dialog does not prove XSS is impossible; inspect **parser state, DOM structure, event handlers, and side effects** across real rendering flows.

## 55. Self-check questions

1. How does framework escaping mode differ from HTML sanitization?
2. Why can we not say all template engines auto-escape identically?
3. Which contexts does autoescaping normally protect, and which contexts does it not protect?
4. Why must we know the actual output parser/sink rather than just the framework name?
5. Does input validation replace output encoding? Why or why not?
6. Does SQL/LDAP parameter binding replace HTML escaping in the UI?
7. Why should plain text be stored canonically instead of as HTML entities?
8. How does double encoding occur when both controller and template escape?
9. Why can “decode entities then assign `innerHTML`” be dangerous?
10. Where do Django `{{ note }}` and `{{ note|safe }}` differ?
11. Does Django `mark_safe` inspect HTML input?
12. When does `format_html` make building a fragment with dynamic text safer than string concatenation?
13. How does Jinja2 `select_autoescape` help manage template file extensions?
14. Why can a custom Jinja2 `Environment` behave differently from Flask templates?
15. How do Jinja2 `autoescape false` and `|safe` differ in escaping scope?
16. Does `Markup(user_input)` ensure user input was sanitized?
17. Why is compiling untrusted text as Jinja2 template source a different bug from output escaping?
18. Is Twig `|raw` sanitization?
19. Is Twig's HTML escaping strategy suitable for JavaScript source/URLs?
20. How do Blade `{{ $value }}` and `{!! $value !!}` differ in contract?
21. At what stage do Thymeleaf `th:text` and `th:utext` differ?
22. Should Thymeleaf HTML and TEXT template modes be tested the same way or differently?
23. How do Handlebars `{{value}}` and `{{{value}}}` differ?
24. How can Handlebars `SafeString` become a bypass?
25. How does Mustache unescaped interpolation differ from escaped interpolation?
26. How do EJS `<%= value %>` and `<%- value %>` differ?
27. Does React JSX text interpolation render raw HTML elements from a string?
28. Why must `dangerouslySetInnerHTML` have a reviewed rich HTML policy?
29. Does React `href` still need a dedicated destination policy even when the label is escaped?
30. Where do Vue `v-text` and `v-html` differ?
31. What contextual sanitization does Angular `[innerHTML]` have, and what are its limits?
32. Why is Angular `bypassSecurityTrustHtml` not a sanitizer?
33. How do Svelte `{@html value}` and `{value}` differ?
34. Why does text binding not replace policies for dynamic CSS/URL attributes?
35. Why is HTML quoted-attribute escaping insufficient to validate URL schemes?
36. What risk does a dynamic attribute name `onclick` carry even when its value is HTML-escaped?
37. Is `textContent` always a safe plain-text sink inside `script`/`style`?
38. Why is `JSON.stringify` insufficient for JSON embedded in HTML `<script>`?
39. At what stage can the HTML tokenizer recognize `</script>` inside JSON text?
40. What invariants must HTML-safe JSON serialization preserve besides having no raw `<`?
41. Does `CSS.escape` replace checking CSS property values?
42. Which element/attribute/URL groups must a rich HTML sanitizer check?
43. Why is stripping `<script>` via regex not reliable sanitization?
44. Which boundaries does Trusted Types protect, and what does it not do by itself?
45. Why does a Trusted Types policy returning raw source only create a trust-all wrapper?
46. What can CSP assist with, and why must autoescaping never be disabled when CSP is present?
47. Does properly escaped SSR output automatically protect client hydration and widget updates?
48. In which contexts could a template macro returning a safe HTML fragment be misused?
49. How can multilingual translations or i18n helpers affect escaping mode?
50. What trust boundary does a Markdown renderer create when converting untrusted source to HTML?
51. Why must the implementation of a third-party tooltip API taking `content` be reviewed?
52. Do HTML email and plain-text email using the same data need the same escaping?
53. Is CSV formula protection the same as HTML escaping?
54. Does data from a database automatically become safe HTML?
55. How can renaming a template from `.html` to `.txt` cause a mode regression?
56. Does a unit test of an `escapeHtmlText` helper replace browser DOM E2E tests?
57. Is static analysis spotting `v-html`/`safe` enough to confirm an exploit?
58. What must browser DOM tests verify beyond checking `&lt;` in the source string?
59. Why must authorized tenant scope be checked even when rendering is properly escaped?
60. What evidence establishes that the application's running escaping mode fits **each sink**, and what are the limits of that conclusion?

## Conclusion

**Framework escaping mode** is a crucial defense helping keep **data** in the data role when a framework/template engine generates HTML or updates the DOM. However, protection is not determined by the **framework name** in the abstract: it depends on **template environment, file extension, output type, block scope, modifiers, helpers, component APIs, and the final parser**. Django, Jinja2, Twig, Blade, Thymeleaf, Handlebars, React, Vue, Angular, and Svelte each handle data binding and raw/trusted HTML differently; a modifier such as `safe`, `raw`, `v-html`, or `dangerouslySetInnerHTML` does not verify input safety on its own.

The proper design is to **store canonical plain text, validate against business schemas, check permissions independently, and escape/render at the exact sink**. HTML text/attributes, URL destinations, CSS values, JavaScript/JSON inside HTML scripts, rich HTML, emails, CSVs, logs, and SQL/LDAP/OS all have **different grammars**. When rich HTML is needed, use an HTML-aware sanitizer with a clear policy/version/owner; when only text is needed, use framework text interpolation or DOM `textContent` on ordinary elements. Never use text escaping to replace sanitizers, URL policies, parameterization, or tool authorization; never compile raw user input as template source just because autoescaping is enabled.

Safe operations require **inventorying rendering modes**, governing constructors that create trusted HTML, restricting bypasses, reviewing libraries/plugins, and checking SSR/hydration, translations, Markdown, and secondary consumers. Evidence must come from **real renderers, browser DOM tests, URL/JSON/script tests, a negative valid-data corpus, versioned regressions, and resource permission checks**; a source snapshot or a single encoder unit test is not enough. When changing frameworks/versions/template extensions or sanitizer policies, re-run tests per context and maintain rollback capability.

A well-protected system does not merely “have autoescape”: it proves that **data never becomes unintended syntax in any consumer**, still displays accurately, reaches only authorized users, and every raw/trusted output path has a clear rationale, owner, sanitizer/policy, and test coverage.
