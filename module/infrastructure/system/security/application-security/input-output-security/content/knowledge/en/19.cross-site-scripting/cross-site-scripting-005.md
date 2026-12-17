# Safe sinks, framework escaping, and sanitizers

Cross-site scripting (XSS) occurs when untrusted data is placed into a web page and the browser interprets it as markup or executable code. A user-submitted string may appear harmless in a database, API response, or log, yet become dangerous when passed into `innerHTML`, an HTML attribute, JavaScript, a URL, or an unescaped template.

Three layers of controls commonly used to prevent this flaw are **safe sinks**, **framework escaping**, and **sanitizers**. They address different situations:

- Safe sinks insert data into the DOM as text or through APIs with explicit semantics, avoiding asking the browser to parse an arbitrary HTML string.
- Framework escaping encodes data automatically for the contexts supported by the template engine, ensuring data is rendered as data.
- Sanitizers parse structured content such as HTML and retain only permitted elements, attributes, and URLs when the product genuinely needs rich text.

There is no universal escape function or sanitizer that fits every context. The right choice depends on where the data is placed, which parser will process it, and whether the product needs to preserve markup.

## 1. Identify source, transformation, and sink

To evaluate XSS, trace data from its source to where the browser consumes it:

| Component | Examples | Security question |
|---|---|---|
| Source | Form, query string, URL fragment, API, file upload, CMS, database, message queue | Can the data be controlled by a user or an external system? |
| Transformation | Decode, parse, normalize, template rendering, sanitizer, string concatenation | Does any step change interpretation or invalidate prior verification? |
| Sink | DOM API, template output, HTML attribute, JavaScript, URL, CSS | Which parser receives the data, and is it interpreted as text or syntax? |

A data source does not become trusted automatically simply because it passed through a database, cache, or internal service. If the data originated from a user, it still must be protected when rendered. Conversely, a value validated for one purpose is not automatically safe at another sink.

For example, `displayName` may match the schema and be saved successfully. When displayed in an HTML text node, framework auto-escaping can handle it appropriately. If the same value is concatenated into JavaScript, CSS, or a URL, a mechanism specific to that context is required.

## 2. Safe sinks: prefer APIs that accept structured data

A safe sink is an API whose usage contract preserves the boundary between data and syntax. For text, create text nodes or assign `textContent`. For attributes, use DOM APIs with fixed attribute names and validated values. For URLs, parse and verify scheme/host before assigning. Avoid passing untrusted strings to any API that causes the browser to parse HTML or JavaScript.

### 2.1. Use `textContent` for text

```ts
const message = document.createElement('p');
message.textContent = untrustedMessage;
container.append(message);
```

`textContent` creates text content. If `untrustedMessage` contains a string like `<img ...>`, the browser renders those characters rather than creating an image element. This is the right choice for comments, names, labels, and plain notices.

Similar APIs include `document.createTextNode()` and framework components that render text by default. Avoid switching to `innerHTML` simply because data contains `<` or `>` characters.

### 2.2. Set attributes via structured APIs

Attribute names should be constants controlled by the application. Do not build attribute names from input and do not use executable attributes such as `onclick`, `onerror`, or `onload` to turn data into code.

```ts
const input = document.createElement('input');
input.setAttribute('aria-label', untrustedLabel);
input.value = untrustedValue;
```

DOM APIs avoid manual HTML string concatenation, but that does not mean every attribute and every value is safe. `href`, `src`, `srcdoc`, `style`, `formaction`, and special attributes require separate policies. Calling `setAttribute('onclick', userValue)` remains dangerous because the value is treated as event-handler code. Use fixed attribute names, select the proper property API, and validate values per attribute semantics.

### 2.3. Validate URLs before assignment

A syntactically valid URL may still use a disallowed scheme or point to an unexpected host. If the interface only needs web links, parse the URL and allowlist schemes; if business rules restrict hosts, verify the hostname as well.

```ts
function setSafeLink(anchor: HTMLAnchorElement, rawUrl: string): void {
  const url = new URL(rawUrl, window.location.origin);
  if (url.protocol !== 'https:' && url.protocol !== 'http:') {
    throw new Error('unsupported URL scheme');
  }

  const allowedOrigins = new Set([
    window.location.origin,
    'https://docs.example.test',
    'https://www.example.test'
  ]);
  if (!allowedOrigins.has(url.origin)) {
    throw new Error('URL origin is not allowed');
  }

  anchor.href = url.href;
}
```

This snippet illustrates an exact origin allowlist—covering scheme, hostname, and port—while permitting relative URLs against the current origin. Replace `example.test` with actual origins approved by the product. For URLs used as navigation targets, consider redirect controls and displaying the destination domain. If the server fetches the URL on the user's behalf, additional server-side SSRF controls are needed; browser-side URL checks do not protect backend outbound requests.

### 2.4. Safe sink is not a blanket label for every DOM API

Several APIs look similar in name yet differ in semantics:

| API/sink | How it is interpreted | Handling guidance |
|---|---|---|
| `textContent`, `createTextNode` | Text node | Preferred for text |
| `innerHTML`, `outerHTML`, `insertAdjacentHTML` | Parses string as HTML | Avoid with raw input; use only sanitized fragments matching policy |
| `document.write` | Parses string in the HTML document stream | Avoid with dynamic data |
| `setAttribute` | Sets value for a named attribute | Name must be fixed; validate value per attribute; forbid dynamic event handlers |
| `element.href`, `element.src` | Sets URL property | Parse URL, allowlist scheme/host, and control resource origins |
| `style.setProperty` | Parses CSS value for a property | Fixed property; allowlist value per property |
| `eval`, `Function`, inline event handlers | Interprets string as JavaScript | Never pass untrusted data into these |

Choosing a safe sink means selecting the API appropriate for the data type. A DOM API does not clean every value automatically; semantics and permissions of the assigned data must still be validated.

## 3. Framework escaping: keep default mechanisms enabled

Template engines and UI frameworks typically escape dynamic data in certain contexts. HTML escaping converts syntactically meaningful characters into text forms, such as `<` to `&lt;` and `&` to `&amp;` in an HTML text context. When the browser parses the result, the data renders as text instead of creating tags.

Keep auto-escaping enabled by default and avoid constructing HTML manually with string concatenation. However, know which contexts the framework escapes. HTML text escaping does not automatically protect JavaScript, CSS, URLs, or every kind of HTML attribute.

### 3.1. Examples by framework

| Framework/template | Default text rendering | Raw HTML insertion to audit |
|---|---|---|
| React JSX | `{value}` is rendered as text and escaped | `dangerouslySetInnerHTML` |
| Vue | `{{ value }}` is escaped | `v-html` |
| Angular | Interpolation is escaped per binding context | `bypassSecurityTrustHtml` and `bypassSecurityTrust...` APIs |
| Jinja | Autoescape when configured for HTML templates | `Markup`, `safe` filter |
| Django Templates | Autoescape enabled by default | `mark_safe()`, `safe` filter |
| Handlebars | `{{value}}` is HTML-escaped | `{{{value}}}`, `SafeString` |
| Thymeleaf | `th:text` escapes content | `th:utext` |
| ASP.NET Razor | `@value` is HTML-encoded | `Html.Raw()` |

API names can vary across framework versions and configurations. Verify behavior in the exact version used by your project, especially for server-rendered templates, HTML/XML templates, and attribute bindings. Do not treat auto-escaping as a substitute for validation or authorization.

### 3.2. React: safe text, controlled raw HTML

```tsx
function Comment({ text }: { text: string }) {
  return <p>{text}</p>;
}
```

JSX treats `text` as content, so React escapes it. If `dangerouslySetInnerHTML` is used, the application instructs React to attach an HTML fragment directly into the DOM without passing through text rendering:

```tsx
function RichComment({ cleanHtml }: { cleanHtml: SanitizedHtmlFragment }) {
  return <div dangerouslySetInnerHTML={{ __html: cleanHtml }} />;
}
```

The second component should only accept values produced by a sanitizer and never arbitrary strings. Isolating raw HTML sinks into a small component makes auditing and code search easier.

### 3.3. Angular: distinguish bindings from bypass APIs

Angular provides sanitization by security context for certain bindings. Interpolation and property bindings are normally handled according to the context known to the framework. APIs such as `bypassSecurityTrustHtml`, `bypassSecurityTrustUrl`, `bypassSecurityTrustResourceUrl`, `bypassSecurityTrustScript`, and `bypassSecurityTrustStyle` tell the application to bypass parts of default checking.

Never call `bypassSecurityTrust...` directly on user input. Having "Trust" in the method name does not prove data is safe. Use them only after the application has checked and processed the value for the exact security context, and restrict call sites to a reviewable module.

### 3.4. Server-side templates

With Jinja, Django, Handlebars, Thymeleaf, or Razor, keep auto-escaping enabled for regular data. Never use `safe`, `mark_safe`, triple braces, `th:utext`, or `Html.Raw` as a quick fix when `<` appears in the UI. If the product needs rich HTML, establish a separate sanitizer pipeline and feed its output only into an HTML fragment sink.

## 4. Sanitizers: only when HTML structure must be preserved

A sanitizer differs from output encoding. Encoding ensures data is interpreted as text in a context. A sanitizer parses HTML structure and removes or transforms disallowed elements, attributes, and URLs while retaining an approved subset of markup.

Use a sanitizer when the product intentionally permits rich text such as paragraphs, headings, lists, or links. If only plain-text comments are displayed, `textContent` or framework auto-escaping is simpler and less risky.

### 4.1. Use a parser and an allowlist

An HTML sanitizer should use an HTML parser, not custom regexes. The allowlist must specify:

- Permitted elements, e.g., `p`, `br`, `strong`, `em`, `ul`, `ol`, `li`, and `a`.
- Permitted attributes per element, e.g., `href` and `title` on `a`.
- Permitted URL schemes and handling of relative URLs.
- Forbidden elements/attributes such as `script`, `on...` event handlers, `srcdoc`, and unnecessary embedded content.
- Limits on fragment size, depth, and complexity.

Do not allowlist `style`, SVG, MathML, iframes, or arbitrary media unless the product has explicit requirements and a dedicated control model. A link still needs URL validation; syntactically valid HTML does not imply a safe URL.

### 4.2. Example with DOMPurify

```ts
import DOMPurify from 'dompurify';

const richTextPolicy = {
  ALLOWED_TAGS: ['p', 'br', 'strong', 'em', 'ul', 'ol', 'li', 'a'],
  ALLOWED_ATTR: ['href', 'title'],
  ALLOW_DATA_ATTR: false,
  FORBID_TAGS: ['style', 'iframe', 'object', 'embed', 'svg', 'math'],
  FORBID_ATTR: ['style']
};

function sanitizeRichText(rawHtml: string): string {
  return DOMPurify.sanitize(rawHtml, richTextPolicy);
}

const cleanHtml = sanitizeRichText(untrustedHtml);
richTextContainer.innerHTML = cleanHtml;
```

This example illustrates a configuration for simple rich text. Use an up-to-date DOMPurify version, verify the URL policy in that version, bound input size, and test against actual browsers/parsers. When HTML is unnecessary, avoid `innerHTML` and sanitizers; use `textContent`.

### 4.3. Sanitization does not produce values safe for every sink

Sanitizer output must only be used in the HTML fragment context supported by the policy. Never pass `cleanHtml` into JavaScript strings, CSS, URLs, SQL, shell commands, or logs. Never append unsanitized strings, decode entities, or alter attributes after sanitization in ways that modify structure.

If content must be modified after sanitization, use structured DOM APIs and re-sanitize the final fragment before attaching it to an HTML sink. When storing content long-term, consider storing raw input separately from the sanitized version, tracking the policy version, and having a process to re-sanitize when the library or allowlist changes.

## 5. Protection per output context

XSS often occurs when an application applies a protection mechanism unsuitable for the actual context. The following table summarizes key choices:

| Context | Preferred choice | Avoid |
|---|---|---|
| HTML text | `textContent`, template auto-escaping | `innerHTML` with raw strings |
| HTML attribute | Template auto-escaping; fixed attribute names; validated values | String-concatenated attributes, dynamic event handlers |
| URL in `href`/`src` | URL parser, scheme/host allowlist, DOM property | Checking only with `startsWith` or simple regex |
| JavaScript | Avoid interpolating into source; use JSON serialization/data binding | `eval`, `Function`, inline event handlers, script string concatenation |
| CSS | Fixed classes, CSSOM with property/value allowlists | Concatenating input into stylesheets or `style` attributes |
| Rich HTML | Parser-based HTML sanitizer with allowlist | Regex tag filtering or marking raw input as trusted |
| JSON/API | Standard serializer, response schema allowlist | String-concatenated JSON or returning full internal objects |
| Log | Structured logging, bounding and redacting sensitive fields | Writing uncontrolled payloads or raw HTML |

### 5.1. JavaScript and JSON

Do not interpolate data into JavaScript source:

```html
<!-- Avoid: data can break out of the string or script context. -->
<script>
  const displayName = 'USER_VALUE_HERE';
</script>
```

Prefer passing data through a JSON endpoint and calling `response.json()` or using the framework's data-binding mechanism. JSON serialization protects JSON syntax, but embedding JSON directly inside an HTML `<script>` also requires handling HTML raw-text boundaries, especially the closing sequence `</script>`. Avoid manually embedding JSON into scripts; use framework/bootstrap mechanisms designed for that purpose or place data in a separate JSON response.

### 5.2. URLs and navigation

URL encoding protects component representation; it does not determine which schemes are allowed. Parse the URL and allowlist schemes and hosts according to the target. If the application permits only internal paths, verify after parsing that the URL remains same-origin and handle redirects per policy. Do not allow `javascript:`, `data:`, or other schemes in navigation positions unless the product has an explicit justification.

### 5.3. CSS

CSS escaping applies only to specific tokens/contexts. `CSS.escape()` is for identifiers in selectors, not a sanitizer for CSS values or stylesheets. Prefer fixed classes and mapping business selections to classes. If using `style.setProperty`, the property must be fixed and the value validated against an allowlist for that property.

## 6. Common mistakes

| Mistake | Why it is dangerous | Fix |
|---|---|---|
| Using `innerHTML` for text | Browser parses data as HTML | Use `textContent` or template auto-escaping |
| Disabling auto-escaping globally | Every template must handle every data source manually | Keep auto-escaping enabled, create controlled exceptions |
| Calling bypass/safe APIs on raw input | Skips framework escaping | Construct trusted values only after sanitization or from internal constants |
| Using a sanitizer for all contexts | HTML sanitizers do not protect JS, CSS, URL, or SQL | Choose encoder/API per sink |
| Using regex to filter HTML | Misses parser edge cases, event handlers, and dangerous URLs | Use an HTML-parser-based sanitizer |
| Trusting data from database/CMS | Data may still originate from users | Maintain provenance and protect at the output sink |
| Sanitizing then concatenating new strings | Appended parts have not passed through the sanitizer | Build structured DOM or re-sanitize the final fragment |
| Relying solely on CSP | CSP is a supplementary layer and can be misconfigured | Combine safe sinks, escaping, sanitizers, and CSP |

## 7. Testing and auditing

XSS testing must cover both positive and negative cases. Do not merely search for `<script>` strings in output; verify what nodes the browser created, which attributes exist, and which sinks were invoked.

Required test categories:

1. **Text rendering:** strings with `<`, `>`, `&`, quotes, Unicode, and fake markup must render as text.
2. **Attributes:** values do not break HTML structure; attribute names are fixed; no unintended event handlers appear.
3. **URLs:** schemes and hosts outside the allowlist are rejected; relative URLs resolve against the intended origin.
4. **JavaScript:** input cannot become code; no `eval` or inline handlers receive dynamic data.
5. **CSS:** input cannot inject out-of-allowlist declarations, selectors, or resource requests.
6. **Rich HTML:** sanitizer preserves valid markup and removes dangerous elements, attributes, and URLs.
7. **Malformed markup:** test comments, entities, duplicate attributes, misnested tags, and parser mutations.
8. **Stored XSS:** content from databases, CMSs, caches, and queues is still handled at render time.
9. **DOM sink inventory:** search for `innerHTML`, `outerHTML`, `insertAdjacentHTML`, `document.write`, `dangerouslySetInnerHTML`, `v-html`, `th:utext`, `Html.Raw`, `mark_safe`, `Markup`, `SafeString`, and similar bypass APIs.
10. **Defense in depth:** verify CSP, Trusted Types if used, browser console, and unexpected network requests.

Static analysis and code search can uncover many sensitive sinks. For each sink, document its source, transformation, context, and justification for acceptance. If a data path cannot be proven safe, treat it as something to fix or investigate.

## 8. Implementation checklist

- [ ] Identify sources and sinks for all dynamically rendered data.
- [ ] Prefer safe sinks such as `textContent`, text bindings, and structured DOM APIs.
- [ ] Keep framework auto-escaping enabled by default.
- [ ] Audit all escape-bypass APIs and restrict their call sites.
- [ ] Use URL parsers and scheme/host allowlists for `href`, `src`, and navigation.
- [ ] Never concatenate input into JavaScript source, event handlers, or CSS strings.
- [ ] Use parser-based sanitizers with allowlists when rich HTML is genuinely required.
- [ ] Never substitute HTML sanitizers for encoding/validation in JavaScript, CSS, URL, JSON, or SQL contexts.
- [ ] Never modify or concatenate untrusted data after sanitization without reprocessing.
- [ ] Treat data in databases, CMSs, caches, and queues as untrusted if its original source is untrusted.
- [ ] Use CSP and Trusted Types as defense-in-depth layers, not replacements for primary controls.
- [ ] Include tests for reflected/stored/DOM XSS, malformed HTML, dangerous URLs, and bypass APIs.
- [ ] Log for audit without recording full payloads or sensitive data.

Safe sinks, framework escaping, and sanitizers form complementary choices. Use text sinks or auto-escaping for ordinary text; use URL/CSS/JavaScript APIs and context-appropriate validation for specialized values; use a sanitizer only when rich HTML must be preserved. Keeping escape-bypass points minimal, traceable, and tested reduces XSS while preserving needed UI behavior.
