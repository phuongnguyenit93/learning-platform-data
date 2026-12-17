# Encoding Does Not Replace Sanitization When HTML Is Required

When displaying user-supplied data, an application must ensure the browser treats that data as content rather than executable code. Output encoding solves this by representing characters according to the exact HTML, attribute, JavaScript, or URL context. However, some products allow users to author richly formatted content such as paragraphs, headings, lists, or links. In those cases, the application wants the browser to interpret part of the markup as HTML structure.

If all HTML is encoded, tags render as plain text and formatting fails to work. If raw HTML is placed into the page, scripts, event handlers, dangerous URLs, or malicious structures can execute. **When an allowed subset of markup must be preserved, an HTML sanitizer with an allowlist policy must be used; output encoding alone cannot perform selective HTML structure filtering.**

The two mechanisms have different purposes:

- **Output encoding** ensures data is interpreted as data within a specific output context.
- **HTML sanitization** parses HTML structure and removes or neutralizes elements, attributes, URLs, or constructs not permitted by policy, while retaining a useful subset of markup.

Sanitizers should not be used for every string. If users only need to display text, use a text sink or template auto-escaping. A sanitizer is needed only when the product intentionally permits a subset of HTML.

## 1. When is encoding enough, and when is sanitization needed?

Before choosing a control, determine what kind of content users are allowed to submit and how the application intends the browser to interpret it.

| Requirement | Example | Appropriate handling |
|---|---|---|
| Displaying plain text | Names, comments without markup support, reference codes | Assign via `textContent` or use a template with HTML auto-escaping |
| Displaying values in HTML attributes | `title`, `value`, `aria-label` | Use a template engine/framework that auto-encodes attributes; avoid manual HTML string concatenation |
| Displaying data in JavaScript | Initial UI data | Avoid interpolating into source code; pass via safe JSON or data binding |
| Building URLs from data | Search keywords, path parameters | Parse the URL and encode individual components; validate scheme/host when URL is a navigation target |
| Allowing restricted HTML formatting | Article content with paragraphs, lists, and links | Use a maintained HTML sanitizer with an allowlist of elements, attributes, and URLs |
| Allowing arbitrary HTML/CSS | Editors allowing complex styles or embedded content | Requires a dedicated isolation model, strong controls, and risk assessment; do not loosen allowlists arbitrarily |

For example, when displaying the comment `Hello <script>...</script>`, if the comment is plain text then the browser must display `<` and `>` literally. HTML text encoding or `textContent` achieves this. If an editor allows writers to use `<strong>` and `<a>`, encoding everything destroys formatting; a sanitizer is required to keep only approved tags and attributes.

## 2. Output encoding and sanitization cannot replace each other

### 2.1. Output encoding protects a single context

Encoding transforms special characters into a form that the target context's parser treats as data. For example, in an HTML text context, `<` is typically represented as `&lt;`, `>` as `&gt;`, and `&` as `&amp;`. As a result, a string resembling an HTML tag is displayed as text.

Encoding must match the exact position:

- HTML text nodes require HTML text encoding.
- HTML attributes require attribute encoding, and values must be enclosed in quotes per valid syntax.
- JavaScript requires avoiding string interpolation; use JSON serialization or safe data binding.
- URLs require component-by-component encoding per URL structure, along with scheme and destination validation when the application allows navigation or network calls.
- CSS has its own rules; do not place arbitrary input into selectors, properties, or stylesheets.

An HTML-encoded string is not automatically safe when placed into JavaScript, URLs, or CSS. Likewise, URL encoding does not turn `javascript:` into an allowed scheme. Encoding does not decide which HTML elements or attributes are permitted to exist.

### 2.2. Sanitization preserves an allowed subset of HTML

An HTML sanitizer must understand HTML structure via a parser, then produce a new fragment conforming to policy. The policy typically specifies:

- Permitted elements, such as `p`, `br`, `strong`, `em`, `ul`, `ol`, `li`, and `a`.
- Permitted attributes on each element, such as `href` and `title` on links.
- Permitted URL schemes and handling of relative URLs.
- Forbidden elements, attributes, and namespaces, including event handlers like `onclick`.
- Handling of comments, malformed markup, nested content, and invalid structures.

A good sanitizer does more than strip `<script>` strings. It must handle complex HTML representations, event attributes, dangerous URLs, parser edge cases, and differences in how browsers interpret markup. Do not use hand-rolled regexes to "filter HTML"; regexes cannot replace an HTML parser and easily miss equivalent syntactic forms.

## 3. Why can permitted HTML still cause XSS?

HTML is a language capable of creating interactive structures. Even without `script` tags, certain attributes and elements can still trigger dangerous behavior.

### 3.1. Event handlers and dangerous elements

Attributes such as `onclick`, `onerror`, `onload`, or other event handlers can contain JavaScript. If a sanitizer permits arbitrary attributes, content can execute code when a user interacts or when an element loads.

Elements such as `script`, `iframe`, `object`, `embed`, `form`, `base`, `meta`, and other content-embedding elements can create unwanted behaviors or security boundaries. `style` elements and `style` attributes can also lead to issues involving URLs, external resources, UI spoofing, or parser behavior. SVG and MathML have complex syntactic surfaces; if the product does not need them, exclude them from the allowlist.

A basic rich-text allowlist should keep the smallest set of elements and attributes that satisfy product requirements. Do not permit an element merely because it commonly appears in valid HTML.

### 3.2. Dangerous URLs in attributes

A link may have valid HTML structure while its URL remains dangerous. For example, `href` may use an executable scheme such as `javascript:`. Variants with whitespace, control characters, entities, or alternative encodings can defeat naive string checks.

Therefore, the sanitizer must validate URLs with a parser and a safe scheme policy. If the product only needs web links, the allowlist may restrict to `https` and possibly `http` depending on requirements. If email is needed, add `mailto` only after policy review. For relative URLs, define a clear base URL and navigation rules. Do not rely on checks like `startsWith('https')` or searching for `javascript` with regex.

When the application constructs links from sanitized data, still parse and validate the destination. When opening links in a new tab, set an appropriate safe relationship such as `rel="noopener noreferrer"` alongside `target="_blank"`; do not let user-supplied HTML dictate privileged navigation attributes.

### 3.3. Malformed markup and parser differences

HTML parsers have mechanisms to repair malformed markup and handle complex nesting. A string can be parsed as one structure by the sanitizer and then re-parsed as a different structure by the browser. Such parser discrepancies can cause mutation XSS or make malicious markup appear after checking.

Use a sanitizer designed for HTML fragments in the target environment, kept regularly updated and tested against real browsers/parsers. Avoid sanitizing with one parser and then transforming, decoding entities, concatenating markup, or altering the string in ways that change structure before inserting into the DOM.

## 4. Designing an HTML allowlist

Allowlists should be built from concrete content requirements. For a simple rich-text editor, a policy may only need paragraphs, line breaks, emphasis, lists, and links.

| Category | Worth considering allowing | Should be excluded by default without clear need |
|---|---|---|
| Text structure | `p`, `br`, `blockquote` | `script`, `style`, `template` |
| Emphasis | `strong`, `em`, `code` | Event handlers on any element |
| Lists | `ul`, `ol`, `li` | `form`, `input`, `button` |
| Links | `a` with validated `href`, `title` | Executable schemes, invalid URLs, disallowed navigation attributes |
| Media/embeds | Enable only with a proxy model and clear source controls | `iframe`, `object`, `embed`, arbitrary SVG/MathML |

Attributes must be allowlisted per element, rather than permitting every attribute on every tag. For instance, `href` is meaningful only on certain elements; `style` should not be allowed merely because the UI wants to preserve colors. If styling is needed, prefer application-managed classes or a separate schema-defined style set rather than accepting arbitrary CSS.

### 4.1. Example using a maintained sanitizer

The following example illustrates a minimal allowlist using DOMPurify in a JavaScript application. Use an updated library version and configure it appropriately for supported DOM/browser versions.

```ts
import DOMPurify from 'dompurify';

const richTextPolicy = {
  ALLOWED_TAGS: [
    'p', 'br', 'strong', 'em', 'ul', 'ol', 'li', 'blockquote', 'code', 'a'
  ],
  ALLOWED_ATTR: ['href', 'title'],
  ALLOW_DATA_ATTR: false,
  FORBID_TAGS: ['style', 'svg', 'math', 'iframe', 'object', 'embed'],
  FORBID_ATTR: ['style']
};

function sanitizeRichText(untrustedHtml: string): string {
  return DOMPurify.sanitize(untrustedHtml, richTextPolicy);
}

const cleanHtml = sanitizeRichText(untrustedHtml);
richTextContainer.innerHTML = cleanHtml;
```

This example is a starting point, not a universal configuration for every product. Verify how the sanitizer handles URLs and schemes in the version in use, limit input length/size, test malformed markup cases, and pass the output only to an HTML fragment sink. If HTML is not needed, do not call a sanitizer; use `textContent`.

Do not add `onclick`, `onerror`, `style`, `srcdoc`, `formaction`, or other attributes to the allowlist just to make content look nicer. If images, video, or embedded content are needed, design a separate pipeline: validate URLs and origins, proxy resources if needed, restrict content types, enforce CSP, and consider isolation via a dedicated origin.

### 4.2. Sanitizer output is only for its exact context

Sanitizer output is produced to be used as an HTML fragment under the selected policy. Do not pass that string into:

- JavaScript strings or inline scripts.
- CSS or `style` attributes.
- URLs, query parameters, or HTTP headers.
- SQL or shell commands.
- Log text or another template without appropriate encoding.

If you ever need to display sanitizer output inside an HTML attribute, handle it according to attribute context and reconsider the design. Normally, rich HTML should be mounted into a dedicated container element in the DOM. For dangerous sinks, maintain a clear data flow so reviewers can verify which values passed through the sanitizer and are used strictly at an HTML fragment sink.

## 5. Where and when to sanitize

Sanitize as close as possible to where the application decides to permit HTML, and always before the content reaches an HTML sink. Some systems sanitize on ingestion and store the sanitized version; others store raw content and sanitize on render. The choice depends on audit requirements, multiple output types, policy changes, and handling of historical content.

| Approach | Advantage | What must be controlled |
|---|---|---|
| Sanitize on write | Stores already-restricted content; lowers risk of forgetting to sanitize on some render paths | Must track policy versions, consider storing raw separately for audits, re-process data if the sanitizer has a vulnerability or policy changes |
| Sanitize on read/render | Can apply new policies to legacy content while keeping original | Every HTML sink must pass through the same sanitizer; avoid a render endpoint skipping the step |
| Store both raw and sanitized | Supports auditing and re-processing under new policies | Raw content must be protected and never rendered directly; manage access permissions and retention limits |

There is no single right choice for every system. Regardless of choice, raw data must be treated as untrusted. Sanitized copies are also only safe within the policy scope and context supported by the sanitizer.

### 5.1. Sanitize last before entering the sink

Do not modify the HTML string after sanitization by concatenating markup, decoding entities, performing string replacements, or running a transformation that does not understand HTML structure. Those operations can recreate dangerous attributes or elements. If content needs modification, mutate it via safe DOM APIs and re-sanitize the final result.

Similarly, do not sanitize once and then allow another client or service to modify the content before rendering. Sanitization is bound to a specific value; any subsequent modification must be treated as untrusted data until re-processed.

### 5.2. Server-side and client-side

If the server renders HTML, sanitize on the server using a library suited to the environment and keep the output safe for HTML fragments. If the client renders rich text, use a maintained client-side sanitizer before inserting into the DOM. In applications with multiple consumers, you can sanitize in a centralized service or expose an explicitly marked representation; however, never treat the fact that one client sanitized data as proof that every consumer is safe.

Do not trust that HTML coming from a database, cache, CMS, or internal service is safe. The storage location does not erase the untrusted origin of content. If content was created by users or external systems, enforce policy at every boundary where it is interpreted as HTML.

## 6. Examples: plain text and rich text

### 6.1. Plain text

For comments that do not allow HTML, use safe DOM APIs:

```ts
const commentNode = document.createElement('p');
commentNode.textContent = untrustedComment;
commentsContainer.append(commentNode);
```

`textContent` creates a text node, so markup-like strings are not parsed into elements. In server-side templates, keep auto-escaping enabled and do not use "raw HTML" syntax for untrusted data.

### 6.2. Restricted rich text

For content permitting specific tags, use an allowlist-based sanitizer before passing to an HTML fragment sink:

```ts
const cleanFragment = DOMPurify.sanitize(untrustedRichText, {
  ALLOWED_TAGS: ['p', 'br', 'strong', 'em', 'ul', 'ol', 'li', 'a'],
  ALLOWED_ATTR: ['href', 'title'],
  ALLOW_DATA_ATTR: false
});

articleBody.innerHTML = cleanFragment;
```

A production policy must also validate URL schemes, enforce size limits, keep the sanitizer updated, and run parser tests. This snippet does not permit embedded HTML, event handlers, CSS, or SVG/MathML content.

### 6.3. Links constructed from data

If the UI only needs to create a link from a URL, there is no need to accept HTML. Parse the URL, validate scheme/host per requirements, and assign via DOM APIs:

```ts
function createSafeLink(rawUrl: string, label: string): HTMLAnchorElement {
  const url = new URL(rawUrl, window.location.origin);
  if (url.protocol !== 'https:' && url.protocol !== 'http:') {
    throw new Error('unsupported URL scheme');
  }

  const link = document.createElement('a');
  link.href = url.href;
  link.textContent = label;
  return link;
}
```

This example permits absolute and relative URLs resolved against the current base origin, accepts only HTTP/HTTPS, and uses text for the label. If business rules allow only a set of hosts, validate `url.hostname` against an allowlist. For server applications fetching URLs on behalf of users, add SSRF controls such as DNS/IP policies, redirect checks, and egress filtering; browser scheme checks do not solve server-side SSRF.

## 7. Defense-in-depth layers

HTML sanitization is a critical control when permitting rich HTML, yet it must be combined with secure application design:

- **Template auto-escaping:** encode text data by default; use raw HTML only for sanitizer output at designated sinks.
- **Content Security Policy (CSP):** restrict script, object, frame, and resource sources; avoid `unsafe-inline` where possible. CSP is a supplemental defense layer; it does not fix stored malicious HTML or replace a sanitizer.
- **Trusted Types:** in supporting browsers, require `TrustedHTML` values for sinks such as `innerHTML`, reducing arbitrary string assignments. Trusted Types does not clean data on its own; policies creating `TrustedHTML` must invoke a trustworthy sanitizer.
- **Content isolation:** if embedded content or complex HTML is allowed, consider serving it from a separate origin with isolated permissions and cookies.
- **Library updates:** track sanitizer and parser security patches; run regression tests upon upgrades.
- **Resource limits:** limit HTML size, nesting depth, and processing time to reduce risks from large inputs or resource-intensive structures.

Do not use CSP, Trusted Types, or database storage as reasons to omit a sanitizer. Each layer addresses a different slice of risk.

## 8. Common implementation mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Encoding all rich HTML and expecting tags to still work | Markup displays as text; formatting requirements are unmet | Use an allowlist sanitizer when markup must be preserved |
| Passing raw HTML into `innerHTML` | Can execute scripts or event handlers and cause XSS | Use `textContent` or sanitize with an appropriate library |
| Removing only `script` tags with regex | Misses event handlers, dangerous URLs, malformed markup, and parser edge cases | Use a maintained HTML parser and sanitizer |
| Allowlisting all attributes | Allows `on*`, `style`, or other dangerous attributes | Allowlist minimal attributes per element |
| Checking URLs only via substrings | Misses schemes written using encoding or alternative syntax | Use a URL parser and scheme/host allowlist |
| Concatenating HTML after sanitizing | Reintroduces unchecked structure | Modify via safe DOM APIs and sanitize the final result |
| Trusting content read from database/CMS | User-generated content may still contain malicious markup | Enforce policy at the HTML rendering boundary |
| Using sanitizer output in JavaScript or attributes | Context mismatch, potentially causing injection | Use output strictly for HTML fragment sinks; encode per other contexts |

## 9. Testing sanitizers and HTML sinks

Tests must verify the resulting structure, not merely search for the string `script` in output. A test suite should cover:

1. Permitted tags and attributes: paragraphs, emphasis, lists, and valid links still render properly.
2. Forbidden tags: `script`, `iframe`, `object`, `embed`, `form`, `style`, and elements outside the allowlist are removed or handled per policy.
3. Event handlers: all `on...` attributes are stripped.
4. Dangerous URLs: executable schemes, malformed URLs, URLs with control characters, or unusual encodings are not retained.
5. Malformed HTML: improperly nested tags, comments, entities, duplicate attributes, and parser structural repair cases.
6. Namespaces and embedded content: SVG, MathML, `template`, or disallowed components cannot produce active markup.
7. Mutation XSS: sanitized output re-parsed in a browser does not introduce elements or attributes outside policy.
8. Resource limits: oversized, deeply nested, or high-node-count inputs are rejected or processed within bounds.
9. Regression: when upgrading the sanitizer, re-run payload tests and verify allowlist behavior has not unintentionally loosened.
10. Per-sink coverage: verify plain text via `textContent`, rich HTML via the sanitizer, and JavaScript/URL/JSON values via context-appropriate mechanisms.

Evaluate the sanitizer using the project's official test suites and libraries; do not build a small custom payload list and treat it as complete proof. Monitor security advisories and update libraries when patches are released.

## 10. Adoption checklist

- [ ] Clearly identify which fields are plain text and which are permitted to contain HTML.
- [ ] For plain text, use `textContent` or template auto-escaping.
- [ ] For rich HTML, use a parser-based sanitizer with explicit element, attribute, and URL allowlists.
- [ ] Do not use regexes or simple tag-stripping operations to sanitize HTML.
- [ ] Exclude event handlers, unnecessary embedded elements, arbitrary CSS, and dangerous namespaces unless explicitly needed.
- [ ] Validate URLs using a parser and purpose-specific scheme/host allowlists.
- [ ] Pass sanitizer output only into HTML fragment sinks; do not reuse it in JavaScript, CSS, URLs, SQL, or logs.
- [ ] Do not decode, concatenate, or string-modify output after sanitization in ways that could recreate markup.
- [ ] Use CSP and Trusted Types as supplemental defense layers; Trusted Types policies must rely on a trustworthy sanitizer.
- [ ] Enforce HTML size and complexity limits; keep sanitizer libraries updated.
- [ ] Test malformed HTML, dangerous URLs, event handlers, mutation XSS, and every output sink.
- [ ] Treat raw content from databases, CMSs, or other services as untrusted when rendering.

Output encoding protects data in a specific context by preventing the parser from interpreting it as active syntax. When the product needs to preserve part of the markup, the task is filtering permitted HTML structure; therefore, sanitize with an appropriate parser and allowlist before passing the output to an HTML fragment sink. Using the right mechanism for the right goal allows the application to support rich text while controlling XSS and unintended HTML behaviors.
