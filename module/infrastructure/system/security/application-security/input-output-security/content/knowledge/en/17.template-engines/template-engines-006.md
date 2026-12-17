# Trusted content markers must be strictly controlled

Template engines normally auto-escape dynamic data before placing it into HTML. This mechanism ensures a string such as a username or comment is rendered as text rather than becoming markup or executable code. However, many template engines also provide ways to mark a value as "trusted" or "safe" to bypass escaping. That capability is necessary when an application intentionally renders a vetted HTML fragment, yet it creates a critical security boundary.

A trusted marker does not prove that data is actually safe. It merely instructs the template engine to trust that the producer of the value has handled the data properly. If an application directly marks user input or data retrieved from a database, CMS, or external service, auto-escaping is bypassed and XSS can occur.

**Trusted content markers must be strictly controlled** means that only designated functions or modules may produce trusted values, and only after content has passed through a protection workflow suited to the exact output context. For user-supplied HTML, that workflow is typically parser-based HTML sanitization with an allowlist. For plain text, keep auto-escaping enabled. A value trusted for HTML must also never be reused as trusted JavaScript, CSS, URL, or SQL.

## 1. What does a trusted marker actually mean?

Template engines need to distinguish ordinary data from fragments that the application wants the browser to interpret as markup. Some frameworks represent this distinction via special types or APIs; others use template syntax to disable escaping.

| Technology | Default rendering | Common ways to bypass HTML escaping |
|---|---|---|
| Jinja/MarkupSafe | Autoescape per template configuration | `Markup` values or the `safe` filter |
| Django Templates | Autoescape enabled by default | `mark_safe()` or the `safe` filter |
| Handlebars | `{{value}}` is HTML-escaped | `{{{value}}}` or `SafeString` |
| React JSX | Text nodes are escaped | `dangerouslySetInnerHTML` |
| Thymeleaf | `th:text` renders escaped content | `th:utext` inserts unescaped content |
| ASP.NET Razor | `@value` expressions are encoded | `Html.Raw()` |

The names vary, but the security meaning is identical: the application tells the engine not to apply its default escaping to that value. If the value contains malicious markup or syntax, the browser can interpret it.

### 1.1. A trusted marker is an assertion by the application

For example, `Markup(rawInput)`, `mark_safe(rawInput)`, `new SafeString(rawInput)`, or `Html.Raw(rawInput)` does not alter the input content. It simply attaches a state instructing the framework to skip default protection. Consequently, the following code is unsafe:

```python
from markupsafe import Markup

def render_comment(user_input: str):
    # Unsafe: unvalidated data is marked trusted.
    return Markup(user_input)
```

The output still contains the raw user data. If the string contains HTML tags, event handlers, or dangerous URLs, the browser may interpret them. Whether the value came from a database or an internal service does not change this conclusion if its original source was untrusted input.

### 1.2. Trusted does not mean safe in every context

A fragment sanitized for HTML is considered safe only within the scope of the HTML policy and HTML fragment sink supported by the sanitizer. It is not automatically safe when placed inside:

- JavaScript strings, inline scripts, or event handlers.
- CSS declarations, selectors, or stylesheets.
- URLs, redirects, query parameters, or navigation attributes.
- SQL queries or shell commands.
- Logs, CSVs, or protocols with distinct delimiters.

Each context has its own parser and rules. Never create a single generic `SafeString` type and use it across all sinks. Name types to reflect format and intent, such as `SanitizedHtmlFragment`, and keep those values strictly inside the HTML rendering path.

## 2. Keep auto-escaping as the default

Template engines should enable auto-escaping for HTML templates. Normal dynamic data must pass through this mechanism, including names, titles, plain-text comments, metadata content, and values fetched from databases.

```html
<!-- Illustrative template: text data remains auto-escaped. -->
<h1>{{ page_title }}</h1>
<p>{{ user_comment }}</p>
```

If `user_comment` contains a string resembling a `<script>` tag, the engine must encode the special characters so the browser displays them as text. Never disable auto-escaping globally to solve a single rich-text case. Explicitly specify which fragments genuinely need HTML and restrict permission to produce trusted values for those fragments.

### 2.1. Never disable escaping at the template or application level

Configurations such as disabling autoescape, enabling full-page raw HTML mode, or wrapping the entire context in a safe type force every template to protect every value manually. A new template or minor edit can inadvertently push untrusted data into an HTML sink.

Keep autoescape enabled by default, use explicitly typed template contexts, and use unescaped syntax only where backed by a clear business rationale. Code reviews should treat `safe`, `mark_safe`, `Markup`, `SafeString`, `Html.Raw`, `th:utext`, triple braces, and `dangerouslySetInnerHTML` as sensitive points requiring source tracing.

## 3. Produce trusted HTML through a single gate

If the product supports rich text, design a narrow API to produce sanitized HTML. This function must:

1. Accept raw HTML data as untrusted input.
2. Use a maintained HTML sanitizer with a real parser and explicit allowlist.
3. Restrict elements, attributes, URL schemes, size, and complexity.
4. Return a type or wrapper usable only for HTML fragments.
5. Prevent arbitrary business logic from creating trusted markers out of arbitrary strings.

TypeScript example using DOMPurify:

```ts
import DOMPurify from 'dompurify';

declare const sanitizedHtmlBrand: unique symbol;
export type SanitizedHtmlFragment = string & {
  readonly [sanitizedHtmlBrand]: true;
};

const richTextPolicy = {
  ALLOWED_TAGS: ['p', 'br', 'strong', 'em', 'ul', 'ol', 'li', 'a'],
  ALLOWED_ATTR: ['href', 'title'],
  ALLOW_DATA_ATTR: false
};

// Export only the factory function; do not export arbitrary casts or constructors.
export function sanitizeRichText(rawHtml: string): SanitizedHtmlFragment {
  const clean = DOMPurify.sanitize(rawHtml, richTextPolicy);
  return clean as SanitizedHtmlFragment;
}
```

The `SanitizedHtmlFragment` type helps TypeScript distinguish fragments that passed through the sanitization gate from plain strings. This is a guardrail for programming and review, not a runtime control: type assertions can be forged from any string, and plain JavaScript does not enforce brands. Therefore, keep the constructor inside a small module, restrict import access, check during code review, and never expose a generic helper such as `trust(value)`.

The allowlist in the example is a starting point for text with links. A real policy must define allowed URL schemes, relative URL handling, size limits, and sanitizer updates. If rich HTML is unnecessary, do not invoke a sanitizer; use text nodes or auto-escaping.

### 3.1. Consume trusted values directly at the HTML sink

A dedicated rendering component can accept `SanitizedHtmlFragment` and serve as the sole location using the raw HTML insertion API:

```tsx
type RichTextProps = {
  html: SanitizedHtmlFragment;
};

export function RichText({ html }: RichTextProps) {
  return <div dangerouslySetInnerHTML={{ __html: html }} />;
}

// When rendering the component:
const fragment = sanitizeRichText(rawHtmlFromUser);
const view = <RichText html={fragment} />;
```

React escapes text in normal JSX. `dangerouslySetInnerHTML` bypasses that path, so keep this component narrow and accept only sanitizer-produced fragments. Never let callers pass an arbitrary string or a hand-built `__html` object.

If using Trusted Types in the browser, sensitive DOM sinks can require `TrustedHTML`. Policies creating `TrustedHTML` must invoke a reliable sanitizer and enforce the exact policy. Trusted Types does not clean data by itself and does not replace controlling who may create trusted values.

## 4. Examples with common template engines

### 4.1. Jinja and MarkupSafe

Jinja can use autoescape and MarkupSafe to represent trusted markup. Keep autoescape enabled, render raw strings normally, and convert only sanitizer output into `Markup`:

```python
from markupsafe import Markup

def trusted_rich_text(raw_html: str) -> Markup:
    # sanitize_html is an adapter to a configured HTML sanitizer.
    clean_html = sanitize_html(
        raw_html,
        allowed_tags={"p", "br", "strong", "em", "ul", "ol", "li", "a"},
        allowed_attributes={"a": {"href", "title"}},
        allowed_protocols={"https", "http", "mailto"},
    )
    return Markup(clean_html)
```

In the template:

```jinja2
<p>{{ user_comment }}</p>
<section>{{ sanitized_comment }}</section>
```

`user_comment` remains autoescaped. `sanitized_comment` is `Markup` solely because it passed through the server-side trusted factory. Never call `Markup()` directly on raw data and never use the `safe` filter as a quick fix for a rendering bug.

### 4.2. Django Templates

In Django, autoescape is enabled by default in standard templates. `mark_safe()` and the `safe` filter mark content as safe to render without escaping. Use them only after a sanitizer or for static HTML constants controlled by the application.

```python
from django.utils.safestring import mark_safe

def make_rich_text(raw_html):
    clean_html = sanitize_html_with_allowlist(raw_html)
    return mark_safe(clean_html)
```

Never write `mark_safe(request.POST["content"])`. If data is appended after sanitization, the appended part must also be handled properly; it is better to construct fragments using DOM/template APIs or re-sanitize the entire final result.

### 4.3. Handlebars

In Handlebars, `{{value}}` escapes HTML, whereas `{{{value}}}` inserts unescaped content. `SafeString` likewise denotes a result that skips escaping. Custom helpers producing `SafeString` must escape untrusted arguments or use a rich HTML sanitizer before constructing the result.

Do not use triple braces merely because content comes from a CMS or database. Content management systems still accept data from multiple authors, imports, or integrations; editorial permissions do not equate to permission to inject scripts onto every page.

### 4.4. Razor, Thymeleaf, and React

- In Razor, `@value` expressions are encoded by default; `Html.Raw()` skips encoding. Pass only sanitized results and restrict usage to HTML fragment sinks.
- In Thymeleaf, `th:text` displays escaped text; `th:utext` inserts unescaped text. Never bind user content directly to `th:utext`.
- In React, JSX text is escaped; `dangerouslySetInnerHTML` is a raw HTML sink. Isolate the sink inside a dedicated component and accept only sanitized fragments.

API names vary, but the review rule is identical: trace the data source, locate where content is marked trusted, verify the sanitizer/policy, and confirm the value reaches only the intended sink.

## 5. Trusted content can lose safety after transformation

A sanitized value does not remain safe across arbitrary subsequent transformations. Appending strings, decoding entities, replacing characters, injecting attributes, or combining another fragment can introduce new syntax that the sanitizer never inspected.

For example, suppose `cleanHtml` was processed by a sanitizer:

```ts
const cleanHtml = sanitizeRichText(rawHtml);

// Unsafe: concatenating untrusted string after sanitization.
const finalHtml = `${cleanHtml}${rawSuffix}`;
```

`rawSuffix` was not checked by the sanitizer. Passing `finalHtml` into an HTML sink invalidates the earlier trusted guarantee for the full string. Construct content via structured APIs, escape text nodes separately, or re-sanitize the complete final fragment.

Operations requiring close scrutiny:

- Decoding HTML entities after sanitization.
- Concatenating strings or new template fragments onto sanitized output.
- Replacing URLs or attributes via string replacement.
- Converting through another parser/serializer that may alter structure.
- Persisting a value marked trusted and reading it back into a different context.
- Placing trusted HTML into attributes, scripts, styles, or URLs.

If content must be stored long-term, store raw input separately from the sanitized version (when auditing is required) and record the policy/sanitizer version. When policies change or sanitizer vulnerabilities are discovered, run a workflow to re-sanitize legacy data. Never render raw content simply because it was sanitized under a previous version.

## 6. Controlling permission to create trusted markers

A secure design must restrict both where trusted markers can be created and where they can be consumed.

### 6.1. A single gate for creating trusted markers

Place sanitization and wrapper construction inside a dedicated module. Business modules call this function instead of calling `safe`, `mark_safe`, `Markup`, `SafeString`, or `Html.Raw` directly. If the framework lacks custom types, use an internal wrapper or API convention enforced by static analysis.

The factory should accept a raw string, apply a fixed policy, and return a specific type. Never accept an `alreadySafe=true` parameter from a client, never allow users to submit serialized objects carrying a `trusted` property, and never treat JSON/XML fields like `isTrusted` as proof.

### 6.2. Authorization by source and purpose

Even if only a small group of editors can enter rich HTML, a sanitizer is still required. Editorial authorization determines who may author content; the sanitizer limits the structures the browser is permitted to interpret. These two controls address different risks.

Never mark HTML trusted based on:

- Content retrieved from a database or cache.
- Content supplied by a CMS or internal service.
- A user holding an administrator or staff role.
- Content originating from uploaded files or emails.
- A `trusted` flag inside a request or record.

Source and permissions may inform the content acceptance policy, but they do not replace HTML and URL structural checks.

### 6.3. Keep trusted types context-specific

Name types and APIs by context, such as `SanitizedHtmlFragment`, `ValidatedCssColor`, or `AllowedNavigationUrl`. Never create a single `SafeString` shared across HTML, CSS, JavaScript, and URLs. If a framework provides a generic safe type, wrap it with an application API of clear intent and prevent that raw type from escaping the corresponding rendering layer.

## 7. Sanitization, output encoding, and Trusted Types

These three mechanisms are related but do not replace one another:

| Mechanism | Role | Limitations |
|---|---|---|
| Output encoding/autoescaping | Renders data as text in a specific context | Does not preserve intentional markup; must choose the right HTML/attribute/JS/URL context |
| HTML sanitization | Parses HTML and preserves only allowlisted structures, attributes, and URLs | Protects only the policy and fragment types supported by the sanitizer; does not make HTML safe in JS/CSS/URLs |
| Trusted Types | Forces sensitive DOM sinks to accept policy-created trusted types | Does not sanitize on its own; the policy producing trusted values must still be safe |

For plain text, prefer autoescaping or `textContent`. For rich HTML, use a sanitizer before creating a trusted HTML marker. For JavaScript, CSS, URLs, or JSON, use serializers/encoders or APIs tailored to that context. Never use an HTML sanitizer to protect a JavaScript string, and never treat Trusted Types as proof that all data has been validated.

## 8. Testing and monitoring trusted points

Autoescape bypass points must be treated as security-sensitive APIs. Tests must verify the input data, sanitizer policy, marker creation site, and final sink.

### 8.1. Content testing

Create test cases covering:

1. Plain text containing `<`, `>`, `&`, quotes, and tag-like strings: must render as text when autoescaped.
2. Valid markup in the allowlist: paragraphs, emphasis, lists, and valid links still function.
3. Dangerous tags: `script`, `iframe`, `object`, `embed`, `style`, or SVG/MathML when disallowed.
4. Event handlers: `on...` attributes must be stripped.
5. Dangerous URLs: executable schemes, malformed URLs, control characters, and out-of-policy relative URLs.
6. Malformed HTML, entities, comments, duplicate attributes, and parser edge cases.
7. Data concatenated after sanitization: tests must prove raw suffixes are not treated as trusted.
8. Content read from databases, CMS, caches, or queues still passes through the proper trusted creation gate.
9. Content sanitized under old policies is reprocessed when policies or sanitizers change.
10. Trusted HTML goes only into the proper HTML fragment sink; never reused in JavaScript, CSS, URLs, or logs.

### 8.2. Testing marker creation permissions

Locate and review APIs capable of skipping escaping. Use code search or static analysis to detect:

- `safe`, `mark_safe`, `Markup`, `SafeString`.
- `Html.Raw`, `th:utext`, `dangerouslySetInnerHTML`.
- Triple braces or unescaped template engine syntax.
- Wrapper functions named `trust`, `raw`, `html`, `unsafe`, or similar.

For each occurrence, document the data source, trusted factory function, policy applied, and final sink. Any path whose source cannot be traced or that lacks a sanitizer/allowlist must be treated as a risk.

### 8.3. Operational visibility

Do not log full raw HTML or personal content merely to inspect the sanitizer. Log policy ID, sanitizer version, source type, error codes, and correlation IDs. Track sanitizer rejection counts, parser errors, and allowlist changes. When updating libraries or policies, run regression tests against stored content prior to deployment.

## 9. Common implementation mistakes

| Mistake | Risk | Remediation |
|---|---|---|
| Marking raw input as trusted | Bypasses autoescaping and causes XSS | Create markers only after sanitization or for application-controlled constants |
| Trusting data from databases/CMS | Long-lived untrusted content can still contain malicious HTML | Identify origin and sanitize at the rendering boundary |
| Disabling autoescape globally | Every template must protect data manually | Keep autoescape enabled; allow exceptions only at specific components |
| Using one `SafeString` for all contexts | HTML fragments get misused in JS, CSS, or URLs | Use context-specific types and APIs |
| Concatenating data after sanitization | Final output may contain uninspected syntax | Build fragments structurally or re-sanitize the full result |
| Allowing clients to send `trusted=true` | Clients promote their own data past escaping | Trusted markers must be generated server-side from internal policy |
| Failing to update stored content | Outdated policies or vulnerable sanitizers persist in data | Store policy version and maintain a re-sanitization workflow |
| Relying solely on CSP/Trusted Types | Vulnerabilities can persist in policies or other sinks | Combine autoescape, sanitizers, context typing, and testing |

## 10. Adoption checklist

- [ ] Autoescaping is enabled by default for HTML templates.
- [ ] Plain text always flows through text sinks or autoescaping.
- [ ] All escape-bypass APIs are identified and audited.
- [ ] Trusted markers are created only through a single controlled internal gate.
- [ ] User-supplied HTML is sanitized with a parser and allowlist before being marked trusted.
- [ ] The allowlist defines elements, attributes, URL schemes, and size limits.
- [ ] Data is never marked trusted based on database, CMS, user role, or payload flags.
- [ ] Trusted types represent exact contexts such as HTML fragments; never reused for JS/CSS/URL/SQL.
- [ ] Untrusted data is never concatenated or transformed after sanitization without reprocessing.
- [ ] Stored content tracks policy versions and has a re-sanitization workflow when needed.
- [ ] Trusted Types/CSP are used as defense-in-depth with safe value-creation policies.
- [ ] Tests cover XSS, malformed HTML, dangerous URLs, marker bypasses, wrong sinks, and trusted creation rights.
- [ ] Logs record policy/version and error codes without logging full sensitive content.

A trusted marker is a privilege to bypass a template engine's default escaping mechanism. That privilege must reside behind a narrow, auditable creation gate and apply only after data is processed for the exact context. Keeping autoescaping for ordinary data, sanitizing rich HTML with allowlists, restricting sinks, and testing every trusted-marker path enable applications to support formatted content while keeping XSS under control.
