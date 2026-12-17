# Sanitize Using Maintained Libraries and Allowlist Configurations

## Objectives

When a product allows users to submit rich-formatted content such as comments with links, articles, or product descriptions, simply output-encoding the entire content causes formatting tags to render as literal text. If the application passes raw HTML to the browser to preserve formatting, that content may contain scripts, event handlers, dangerous URLs, or HTML structures interpreted by the browser in unintended ways.

HTML sanitization solves the scenario where a subset of HTML must be accepted: it parses the content using an HTML parser and removes or transforms elements outside the policy. A maintained, up-to-date sanitizer library with an explicit allowlist configuration must be used. A custom filter built with regex or a short blocklist often misses complex HTML syntax and alternative representations.

After this lesson, you will be able to:

- Determine when HTML sanitization is needed versus when encoded plain text display is sufficient.
- Choose a sanitizer library appropriate for your runtime and keep its version updated.
- Design allowlists for permitted tags, attributes, URL schemes, and features.
- Safely handle links, images, SVG, CSS, and embedded content.
- Place the sanitizer at the right position in the data flow and avoid modifying HTML after sanitization.
- Test configurations with XSS cases and update policies in a controlled manner.

## 1. How Does Sanitization Differ from Output Encoding?

The two techniques have different goals:

- **Output encoding** keeps all content as text. Characters with HTML syntactic meaning are represented in display form so the browser does not create tags from them.
- **HTML sanitization** permits a structured subset of HTML while stripping tags, attributes, or URLs not accepted by the policy.

For example, if a user enters `Hello <strong>friend</strong>` and the product only needs to display text, use template auto-escaping or `textContent`. If the product needs to preserve bold text, use a sanitizer allowing the `strong` tag and pass the sanitized result into a controlled HTML sink.

| Need | Appropriate Handling |
| --- | --- |
| Display names, titles, notifications, or plain text | Output encoding / `textContent` |
| Allow some formatting like paragraphs, lists, bold, and links | HTML sanitizer with an allowlist |
| Allow users to submit arbitrary JavaScript or HTML | Disallow in regular content; require a separate isolated execution environment if specially required |
| Use data in SQL, JavaScript, CSS, or shell | Use controls dedicated to that sink; an HTML sanitizer does not apply |

Do not use a sanitizer to replace validation, authorization, or output encoding in other contexts. Sanitized HTML still requires proper handling if later placed into an HTML attribute, JavaScript, CSS, URL, or SQL.

## 2. Why Must a Maintained Sanitizer Library Be Used?

HTML is not a simple text format. Browsers have parsing and auto-repair rules when encountering missing, misnested, or non-standard markup. There are multiple ways to represent the same structure, attributes can be case-insensitive, entities can encode characters, and parsers can transform malformed markup into a DOM tree different from what a string filter expects.

A regex filter such as "delete anything starting with `<script>`" can miss:

- Tags or event attributes written with different casing.
- Event handlers on elements other than `script`.
- URLs with dangerous schemes or encoded representations.
- Malformed markup that causes the browser to restructure the HTML tree.
- SVG, MathML, namespaces, and embedded elements with their own rules.
- Combinations of attributes and syntax unanticipated by the filter.

A dedicated sanitizer library uses an HTML parser to understand the structure, then enforces the policy on the parsed tree. A maintained library can also be updated to address new security flaws and changes in browser parser behavior.

When selecting a library, evaluate:

1. Is it actively maintained with a clear release history and vulnerability handling process?
2. Does it support the application's runtime and framework version?
3. Does it use an appropriate HTML parser and handle malformed markup safely?
4. Does it provide allowlists for tags, attributes, URL schemes, and needed constructs?
5. Is there documentation covering SVG, MathML, CSS, custom elements, and embedded content?
6. Are there security tests, security advisories, and an upgrade process?

Commonly used examples across ecosystems include DOMPurify for JavaScript/DOM and OWASP Java HTML Sanitizer for Java. These are examples to guide selection, not a guarantee that every version or configuration is safe. Verify maintenance status, advisories, runtime version, and official documentation at implementation time.

Do not write a custom sanitizer to replace a library just to handle a few known payloads. If the platform lacks a suitable library, use a security-capable HTML parser and build a policy with dedicated tests; this must be treated as a long-term maintained security component.

## 3. Designing an Allowlist Around Product Needs

An allowlist defines exactly what is permitted. Start with the smallest functionality the product needs, then expand only when there is a specific requirement. Do not allow all HTML and try to strip a few dangerous tags.

### 3.1. Tag Allowlist

A policy for basic formatted comments might allow:

- Paragraphs: `p`, `br`.
- Emphasis: `strong`, `em`.
- Lists: `ul`, `ol`, `li`.
- Blockquotes: `blockquote`.
- Code content: `code`, `pre`.
- Links: `a`.

Tags such as `script`, `style`, `iframe`, `object`, `embed`, `form`, `base`, `meta`, and tags that can load or embed active content should be stripped unless required by the feature. For `svg` and `math`, a separate policy is required because they have complex syntax, attributes, and resource-referencing capabilities. The safe approach for ordinary rich text is to disallow them.

Do not allow a tag merely because its name looks harmless. Consider its attributes, child content, and how browsers handle the element in actual context.

### 3.2. Attribute Allowlist

Allow only necessary attributes on each tag. For example:

| Tag | Potentially Permitted Attributes | Attributes to Strip in Ordinary Rich Text |
| --- | --- | --- |
| `a` | `href`, `title` | `onclick`, `onfocus`, `style`, `target` if not needed |
| `img` | `src`, `alt`, `width`, `height` if a dedicated image policy exists | Event handlers, unvalidated `srcset`, arbitrary `style` |
| `p`, `strong`, `em`, `li` | Usually no attributes needed | Event attributes and attributes without a use case |

Attributes starting with `on` are typically event handlers and should not be allowed. Disallow arbitrary `style` in a basic rich-text policy; CSS has its own language and risks. Disable data attributes if the product does not need them, because client-side application code or libraries may interpret `data-*` into behavior.

Attribute allowlists should be scoped per tag rather than using only a global list. For example, `href` is only meaningful on links; allowing it on every element is unnecessary.

### 3.3. URL Scheme and Destination Allowlist

A link may not contain HTML injection yet still direct users to a dangerous scheme or an off-policy destination. The sanitizer needs appropriate URL rules, typically allowing only `https:` and possibly `http:`, `mailto:`, or `tel:` when required by the product.

Do not arbitrarily allow `javascript:`, `data:`, `file:`, or custom schemes in regular rich-text links. For images, if `data:` must be supported, there must be a dedicated policy covering MIME types, size, and decoders; do not share the same allowlist for `href` and `img src`.

If outbound links are restricted to specific domains, check the hostname with a URL parser and an exact allowlist. Do not use substring matching like `contains("trusted.example")`. Consider relative URLs, protocol-relative URLs, IDNs, userinfo, and redirects according to product policy.

### 3.4. Structural and Resource Limits

Sanitization is also a data processing step. Limit input size, node count, depth, attribute count, and parse time within the library's capabilities. A very large or deeply nested document can exhaust CPU/memory before being cleaned.

If content includes images, limit count, dimensions, format, and download size. Do not let the HTML sanitizer become an arbitrary file-fetching or decoding mechanism.

## 4. Example DOMPurify Configuration with an Allowlist

The following example illustrates a basic rich-text policy in a JavaScript application. The tag and attribute sets are restricted by function; URLs are handled by the library's safe URI rules, and the product policy should be tested further if stricter host/scheme requirements apply.

```javascript
import DOMPurify from "dompurify";

const richTextPolicy = {
  ALLOWED_TAGS: [
    "p", "br", "strong", "em",
    "ul", "ol", "li", "blockquote",
    "code", "pre", "a"
  ],
  ALLOWED_ATTR: ["href", "title"],
  FORBID_TAGS: [
    "script", "style", "iframe", "object", "embed",
    "form", "base", "svg", "math"
  ],
  FORBID_ATTR: ["style"],
  ALLOW_DATA_ATTR: false,
  ALLOW_ARIA_ATTR: false
};

const cleanHtml = DOMPurify.sanitize(untrustedHtml, richTextPolicy);
```

This is an illustrative configuration, not a universal configuration for every application. Verify the DOMPurify version in use, the browser/server environment, default URL schemes, and additional hooks or options per official documentation. If the policy requires only `https:` and `mailto:`, configure and test the library's corresponding URL rules; do not add a custom regex after sanitization to replace the URL policy.

Do not use `USE_PROFILES` together with `ALLOWED_TAGS` if the library specifies that a profile option overrides the custom tag list. Read the documentation for the exact version to understand configuration precedence.

After sanitization, pass `cleanHtml` only into an HTML sink designed for rich-text content. Do not use this result in JavaScript, CSS, HTML attributes, or SQL. If only plain text needs to be displayed, no sanitizer is needed; use `textContent` or auto-escaping.

## 5. Java Policy Example

In Java applications, OWASP Java HTML Sanitizer provides an API for building allowlist-based policies. Conceptual example:

```java
PolicyFactory policy = new HtmlPolicyBuilder()
    .allowElements(
        "p", "br", "strong", "em",
        "ul", "ol", "li", "blockquote", "code", "pre", "a"
    )
    .allowAttributes("href", "title").onElements("a")
    .allowUrlProtocols("https", "mailto")
    .requireRelNofollowOnLinks()
    .toFactory();

String cleanHtml = policy.sanitize(untrustedHtml);
```

The example demonstrates how to restrict tags, attributes, and URL schemes using the library's API. Verify method names and behavior for your specific dependency version, and add input limits and tests appropriate for your application. If the product requires `http`, `tel`, or a custom domain allowlist, adjust the policy intentionally.

Do not automatically add `target="_blank"` to every link unless needed. If links open in a new tab, ensure appropriate `rel` relationships such as `noopener noreferrer`; either the sanitizer or link-creation step must enforce that policy consistently.

## 6. Placing the Sanitizer Correctly in the Data Lifecycle

Rich-text content can be entered, stored, edited, displayed across multiple pages, and exported in multiple formats. Clearly define the original data format, applied policy, and where sanitization takes place.

### 6.1. Write-Time Sanitization

The application can sanitize immediately upon receiving content before storing it. This ensures the database holds HTML conforming to the policy at write time and reduces the risk of a display path forgetting the sanitizer. However, when the policy changes or the library is updated, legacy content may need reprocessing.

If storing the sanitized result, record the applied policy version or sanitizer version so it can be evaluated and reprocessed. Do not assume data sanitized years ago remains safe across all browsers or sinks.

### 6.2. Read/Render-Time Sanitization

The application can store the original content and sanitize according to the display location's policy. This is flexible when the same data is exported to multiple contexts, but every render path must invoke the sanitizer before inserting HTML. Avoid letting an endpoint or admin page accidentally display the original content as raw HTML.

### 6.3. Combining Both Phases

For critical content, you can validate/bound input at write time and re-sanitize before passing to the HTML sink. Avoid running multiple different sanitizers with inconsistent policies. Choose a single versioned policy, use a maintained library, and establish a process to reprocess legacy data.

Do not overwrite original data if the product needs recovery or policy changes. You may store the original alongside the sanitized version, but access to the original must be protected and it must never be passed directly into an HTML sink.

## 7. Do Not Modify HTML After Sanitization

A major mistake is sanitizing and then continuing to concatenate strings, add attributes, or mutate the DOM with untrusted data. Post-sanitizer operations can reintroduce dangerous content that the policy just removed.

Unsafe example:

```javascript
const clean = DOMPurify.sanitize(untrustedHtml, richTextPolicy);
container.innerHTML = clean + "<a href='" + request.nextUrl + "'>Continue</a>";
```

The `nextUrl` portion is concatenated after sanitization and sits outside the policy. A safer approach separates the nodes:

```javascript
const clean = DOMPurify.sanitize(untrustedHtml, richTextPolicy);
container.innerHTML = clean;

const link = document.createElement("a");
link.href = validateAllowedUrl(request.nextUrl);
link.textContent = "Continue";
container.append(link);
```

In this example, the rich-text HTML is sanitized per policy; the new link is created via DOM APIs after the URL is validated. The visible text is assigned via `textContent`. Do not modify sanitized results with regex or concatenate untrusted data into the HTML string afterward.

If the application uses sanitizer hooks to alter nodes or attributes, those hooks must be part of the reviewed and tested policy. Avoid generic hooks that add attributes or allow schemes based on unparsed strings.

## 8. Content Requiring Separate Policies

### 8.1. Links

Links typically require `href` and sometimes `title`. Permit schemes based on functionality; reject `javascript:`, `data:`, and unnecessary schemes. If external links are allowed, consider displaying the hostname, setting appropriate `rel`, and warning on external navigation. URLs must be parsed using a standard library; HTML attribute encoding is still required at the sink.

### 8.2. Images

If `img` is allowed, allow only needed attributes such as `src`, `alt`, `width`, and `height`; restrict schemes and hosts. Consider allowing images only from the same origin or via a vetted image proxy service. Verify MIME type and actual file contents in the upload pipeline. Do not rely solely on file extensions or client-sent `Content-Type`.

Do not allow arbitrary SVG in a basic image policy. SVG is an XML document capable of containing complex structures and resource references. If SVG support is required, use a dedicated pipeline with an appropriate sanitizer, strip unnecessary features, and consider rasterization.

### 8.3. CSS and the `style` Attribute

Do not allow the `style` attribute or `style` tag in a normal rich-text policy. CSS injection can alter the UI, obscure content, or load resources. If the feature requires color/size formatting, use fixed classes or typed, validated values. If custom CSS is genuinely required, use a dedicated CSS parser/sanitizer and isolate the content.

### 8.4. SVG, MathML, Iframes, and Embedded Content

SVG, MathML, iframe, object, and embed have a broader processing surface than basic rich text. Do not add them to the allowlist just because users ask for an icon or video. Use controlled application components, media services, or sandboxed iframes with an origin allowlist when appropriate.

### 8.5. Custom Elements and Data Attributes

Custom elements and `data-*` attributes can be interpreted into behavior by client-side JavaScript. If a UI library reads data attributes to trigger plugins or actions, allowing those attributes in user HTML can expose unintended functionality. Disable them unless the use case has been explicitly analyzed and constrained.

## 9. Sanitization Does Not Replace Other Defenses

| Control | Role | Example |
| --- | --- | --- |
| Input validation | Check types, lengths, and business rules | Limit rich-text content to 20 KB |
| Canonicalization | Normalize representations before checking | Normalize Unicode per policy |
| HTML sanitization | Retain allowed structured HTML subset | Allow `p`, `strong`, `a`, and safe `href` |
| Output encoding | Display data as text in target context | Use `textContent` for usernames |
| URL validation | Check scheme, host, and destination | Allow only HTTPS to approved domains |
| CSP | Restrict sources and how active content loads/executes | `script-src` with nonce or hash |
| Authorization | Control who can create, edit, and view content | Check permissions on articles and tenants |

A sanitizer only processes HTML according to policy. It does not verify user permission to post content, prevent SQL injection in search queries, protect URL redirects, or replace CSP. If sanitized content is later placed into JavaScript or CSS, dedicated controls for that sink remain necessary.

## 10. Testing Allowlists and Sanitizer Libraries

Tests must verify both retained content and stripped content. Do not only check that a specific payload disappeared; inspect the DOM structure after sanitization and browser behavior.

| Test Group | Test Input | Expected Outcome |
| --- | --- | --- |
| Allowed tags | `p`, `strong`, `em`, `ul`, `li`, `a` | Required formatting is retained |
| Forbidden tags | `script`, `iframe`, `object`, `embed`, `form`, `style` | Stripped or handled per policy |
| Event handlers | `onclick`, `onerror`, `onload` | Attributes are not retained |
| URL schemes | `https:`, `mailto:`, `javascript:`, `data:`, `file:` | Only schemes allowed by policy remain |
| Malformed markup | Misnested tags, missing closing tags, entities, and comments | Parse/sanitize result still complies with policy |
| SVG/MathML | Specific elements and attributes | Rejected if unsupported by policy |
| CSS | `style`, `url()`, `@import` | Absent if CSS is not in the allowlist |
| Data attributes | `data-*` that could trigger plugins | Stripped when there is no use case |
| Post-sanitize mutation | String concatenation or node insertion after sanitization | Tests catch paths reintroducing untrusted data |
| Regression | Known XSS payloads and patched library bugs | Do not reappear on upgrades |

Test on both server and browser if the sanitizer can run in multiple environments. Server-side DOM implementations may differ from browsers; use a configuration officially supported by the library and verify output in real browsers. When the sanitizer is updated, rerun the regression suite before release.

## 11. Version and Configuration Management

The sanitizer is a security component and should be managed as a critical dependency:

- Pin the version in the project's lockfile or dependency management.
- Monitor advisories and patches for the library and underlying DOM/HTML parsers.
- Upgrade promptly when security fixes are released; do not stay on an old version just because the current policy works.
- Store policies in one controlled location and review allowlist changes as security changes.
- Write tests for allowed tags, attributes, URL schemes, and features.
- Record the sanitizer/policy version if sanitized content is stored long-term.
- Maintain a plan to re-sanitize legacy data when policies change or vulnerabilities are found.

Do not copy an allowlist configuration from another application without evaluating requirements. Every added tag and attribute enlarges the processing surface; small changes such as allowing `style`, `target`, `srcset`, or SVG can significantly change risk.

## 12. Example of a Safe Rich-Text Flow

Suppose a system lets users write product descriptions with paragraphs, bold text, lists, and links. A processing flow can be:

```text
1. Receive content and verify user permission to edit the product.
2. Enforce input size and data type limits.
3. Sanitize using a maintained HTML library with the product description allowlist.
4. Validate URL policies for links and resources if present.
5. Store original content and/or sanitized version per the chosen storage policy.
6. When rendering, use the sanitized version for rich-text HTML.
7. For other fields like product name or seller name, use template auto-escaping.
8. Do not modify HTML after sanitization by concatenating untrusted strings.
```

Separating rich-text fields from plain-text fields makes it easier during code review to spot where sanitized HTML may enter a sink. Do not mark an entire product object as "safe HTML"; only the specific field and policy-compliant version may be used in that position.

## 13. Implementation Review Checklist

- Does the product truly need rich-text HTML, or is plain text sufficient?
- Is the sanitizer library maintained, supported on the runtime, and receiving security updates?
- Are tag, attribute, URL scheme, and structural allowlists minimal for the use case?
- Are event handlers, `style`, SVG, MathML, iframe, object, and embed stripped when unnecessary?
- Are URLs checked under dedicated policies for links and images?
- Are size, depth, and processing resource limits enforced?
- Does sanitized output go only to a designated HTML sink?
- Is modifying or concatenating untrusted data after sanitization avoided?
- Is sanitized HTML clearly distinguished from plain text and JSON data?
- Are there regression tests for XSS payloads, malformed markup, and version changes?
- Is there a plan for library upgrades, policy reviews, and re-sanitizing legacy data?

Sanitizing with a maintained library and an allowlist configuration enables the application to accept precisely the HTML the product needs. When policies are tightly scoped by tags, attributes, URLs, and sinks—and kept tested and updated alongside the library—rich-text content can retain formatting without arbitrarily expanding the XSS surface.
