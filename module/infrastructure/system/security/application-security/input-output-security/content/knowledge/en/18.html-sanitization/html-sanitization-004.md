# Sanitizing URLs, Styles, Attributes, and Embedded Content

An HTML sanitizer does not merely decide which tags are kept. A tag with a harmless name can still be dangerous through URLs, CSS, attributes, or embedded content. For example, an anchor tag can carry a disallowed scheme; a `style` attribute can load external resources; an `iframe` can open a different origin; and `srcdoc` holds an entire nested HTML document inside an attribute.

Therefore, when a product allows users to input rich HTML, the sanitizer policy must simultaneously control HTML structure and attribute values with specialized semantics. Each context needs an appropriate allowlist, a proper format-specific parser, and additional checks tailored to the intended use. If a feature only needs plain text, use `textContent` or template auto-escaping instead of accepting HTML.

This lesson falls within the scope of controlling untrusted data entering and leaving the application. The goal is to understand how to handle URLs, styles, attributes, and embedded content within HTML fragments to reduce XSS, malicious redirects, unintended resource loading, and data leaks.

## 1. Why Must a Sanitizer Control Attribute Values as Well?

An HTML parser processes tag structure, attributes, and content. Afterward, the browser or other components may interpret certain values using their own grammars:

| Location | How It Is Interpreted | Typical Risks |
|---|---|---|
| `a[href]`, `area[href]` | Navigation URL | Dangerous schemes, spoofed hosts, open redirects |
| `img[src]`, `video[src]`, `source[src]` | Resource-loading URL | Loading external content, user tracking, active content |
| `srcset` | List of URLs with descriptors | An unsafe URL candidate slipping past checks |
| `style` and `<style>` | CSS parser | CSS injection, resource loading via `url()`, `@import` |
| `iframe[src]` | Embedded document URL | Embedding untrusted origins, phishing, overly broad permissions |
| `iframe[srcdoc]` | Nested HTML document | A new HTML context inside the page |
| `form[action]`, `button[formaction]` | Form submission target URL | Sending data to an unintended endpoint |
| `object[data]`, `embed[src]` | Format-specific embedded resource | Loading active content or complex parsers |
| `on*` event attributes | JavaScript handler | Code execution when the event fires |

Allowlisting tag names alone is not enough. If a sanitizer allows `a` without inspecting `href`, or allows `div` while keeping `style`, data can still alter page behavior.

A practical rule is to keep only elements and attributes that the feature genuinely requires. Then validate values according to the semantics of each attribute. Attributes with no clear need should be stripped by default.

## 2. Sanitizing URLs in HTML Attributes

### Distinguishing HTML Attribute Encoding from URL Validation

HTML attribute encoding keeps data inside attribute boundaries. It does not determine whether a URL is permitted. For example, an `href` value may be properly HTML-encoded yet still use a scheme unsuitable for the feature.

When handling URLs:

1. Parse using a standard URL parser, not manual regex splitting.
2. Resolve relative URLs using a trusted base origin configured by the application.
3. Allowlist schemes by feature; web links typically only need `https:`.
4. Allowlist origin/hostname and port if only a specific set of destinations is permitted.
5. Reject userinfo unless embedded credentials are explicitly required.
6. Canonicalize and validate the URL after parsing; do not decode repeatedly.
7. Encode/serialize properly for HTML attributes at output time.

Do not use checks like `startsWith('https://trusted.example')` or `includes('trusted.example')`. Those approaches can accept spoofed hostnames or URLs with userinfo that mislead hostname interpretation.

### Per-Attribute URL Policies

Not all URL attributes serve the same purpose:

- `href` is usually for navigation. HTTPS can be permitted and, if needed by the feature, `mailto:` or `tel:` under a separate validation branch.
- `src` loads resources. Restrict origins by resource type, such as images only from an approved CDN.
- `action` and `formaction` determine where form data is sent; these should typically be stripped from user-supplied HTML.
- `poster`, `cite`, `data`, and `xlink:href` carry distinct semantics; retain only with an explicit requirement and specific policy.
- `srcset` contains multiple URLs and descriptors; it requires a parser that understands `srcset` syntax rather than checking the whole string as a single URL.

Reject `javascript:` and unnecessary schemes. Do not allow `data:` broadly. If the product requires data URLs for images, allow only specific MIME types, cap sizes, and consider decoding and re-encoding images server-side; avoid SVG or content that could contain active markup.

### Example Link URL Validation

~~~js
const APP_BASE = new URL('https://app.example.com/');
const allowedOrigins = new Set([
  'https://app.example.com',
  'https://docs.example.com'
]);

function sanitizeLinkHref(rawValue) {
  let target;
  try {
    target = new URL(rawValue, APP_BASE);
  } catch {
    return null;
  }

  if (target.protocol !== 'https:') return null;
  if (target.username !== '' || target.password !== '') return null;
  if (!allowedOrigins.has(target.origin)) return null;

  return target.href;
}
~~~

This example fits HTTPS links pointing to two configured origins. If `mailto:` or `tel:` is needed, validate them under a separate policy; do not loosen the whole allowlist just to support one case. For images or media, use a separate origin list for `src` and control resource types.

If links open in a new tab, set `target` and `rel` using application-controlled code. Do not let users specify these attributes themselves in rich HTML.

## 3. Sanitizing Styles and CSS

CSS is a separate language with its own parser, syntax, and ability to reference resources. Do not treat `style` as ordinary HTML text. CSS values can contain functions, URLs, custom properties, at-rules, or nested structures.

### Preferred Option: Do Not Accept Arbitrary CSS

If users only need to choose colors, font sizes, or display styles, provide finite options and map them to application-defined CSS classes:

~~~js
const styleClasses = new Map([
  ['info', 'notice--info'],
  ['warning', 'notice--warning'],
  ['success', 'notice--success']
]);

const className = styleClasses.get(input.variant);
if (!className) throw new Error('Unsupported display variant');

notice.classList.add(className);
~~~

This keeps user-written CSS out of the page. If custom colors are needed, prefer palette tokens or an allowlist of defined color values:

~~~js
const colors = new Map([
  ['blue', '#1d4ed8'],
  ['green', '#15803d'],
  ['amber', '#b45309']
]);

const color = colors.get(input.colorName);
if (!color) throw new Error('Unsupported color');
notice.style.color = color;
~~~

Assign only to fixed properties using validated values. Do not concatenate user strings into `style` attributes, do not put raw CSS into `style.cssText`, and do not generate `<style>` tags from input.

### When Rich CSS Is Genuinely Required

If the product allows users to style content with CSS, use a maintained CSS parser/sanitizer and an explicit allowlist policy. The policy should:

- Allow only the properties actually needed, such as specific color or alignment properties.
- Validate values against each property's grammar, not just check strings for dangerous keywords.
- Reject `@import`, unnecessary at-rules, and external resource-loading mechanisms.
- Reject `url()` unless explicitly required and the URL is validated under a separate policy.
- Disallow `expression()`, `behavior`, `-moz-binding`, or legacy/browser-specific syntax.
- Control custom properties (`--name`) and `var()` so they do not bypass unvalidated values.
- Limit stylesheet length, declaration count, and complexity.

Do not use regex to filter CSS. The parser must understand comments, escapes, functions, strings, and delimiters per CSS grammar. CSS can be interpreted differently across browsers and versions; test across actual supported environments.

`CSS.escape()` only escapes a string used in an identifier position, such as a selector. It is not a CSS sanitizer and does not make an arbitrary declaration or stylesheet safe.

### The `style` Attribute and `<style>` Element

For rich HTML, the safe default policy typically strips both the `style` attribute and the `<style>` element. If only a few inline styles are permitted, parse and validate each declaration against a property/value allowlist before retaining it. Never copy raw style strings from users directly into the DOM.

CSP `style-src` can restrict stylesheet sources, but it does not replace CSS validation. CSP also has differences regarding inline styles and browsers; design according to deployment policy rather than treating it as a sanitizer.

## 4. Sanitizing HTML Attributes per Element

A sanitizer should enforce an attribute allowlist per element or an equivalent policy. An overly broad global allowlist may keep attributes unsuitable for a tag or accidentally open a new context.

Policy examples:

| Element | Attributes to Consider | Value Controls |
|---|---|---|
| `a` | `href`, `title` | URL allowlist; title is bounded text |
| `img` | `src`, `alt`, `width`, `height` | Approved image origins; alt is text; dimensions are bounded integers |
| `td`, `th` | `colspan`, `rowspan` | Positive integers with small upper bounds |
| `ol` | `start` | Integer within a valid range |
| `blockquote` | May need no attributes | Sanitized text/HTML fragment content |

Attributes that should generally be stripped from user content:

- All event handlers starting with `on`, such as `onclick`, `onload`, `onerror`.
- `srcdoc`, because it contains a nested HTML document.
- `style` and URL attributes without a dedicated policy such as `formaction`, `action`, `xlink:href`.
- `target`, `ping`, `download`, or attributes with navigation/download behavior if unneeded by the feature.
- `id` and `name` if unneeded, as they can cause DOM clobbering or collide with global names in the page.
- `data-*` if unneeded by the application; such data may be read by client-side JavaScript and passed to another sink.

Not every attribute outside the list above is always dangerous. Decisions must rely on the element, browser behavior, and product requirements. However, an allowlist is easier to review and less error-prone than maintaining an attribute blocklist.

Attribute values also require validation. `width` and `height` should be bounded integers; `class` should be an application-defined class list; `href` and `src` must pass URL policy; `alt` and `title` should be rendered as text.

## 5. Embedded Content: iframe, object, embed, and Nested Content

Embedded content opens another document or format handler inside the page. An `iframe` can load another website; `object` and `embed` can load complex formats; SVG can contain links and active structures; `srcdoc` creates an HTML document right inside an attribute.

If rich text does not need embedded content, strip `iframe`, `object`, `embed`, `applet`, `portal`, SVG, and MathML per policy. Do not allow them merely because they are valid HTML tags.

### When Iframes from Approved Providers Are Required

If the product requires embedded videos or maps, permit only specific providers and URL formats. Verify HTTPS scheme, exact hostname, port, path, and required query parameters. Do not allow arbitrary URLs or broad wildcard domains.

Configure iframes controlled by the application:

- Use `sandbox` with the minimum necessary permissions.
- Add tokens like `allow-scripts`, `allow-forms`, `allow-popups`, or `allow-same-origin` only with justification and impact assessment.
- Avoid combining `allow-scripts` and `allow-same-origin` for content on the same origin as the parent page, as that defeats much of the sandbox protection.
- Use `allow` to restrict camera, microphone, geolocation, and device permissions.
- Set an appropriate `referrerpolicy`, typically `strict-origin-when-cross-origin` or stricter as required.
- Do not let users set `srcdoc`, `name`, `allow`, or arbitrary sandbox tokens themselves.

Example creating an iframe from an approved provider configuration:

~~~js
const providerOrigins = new Set([
  'https://video.example.com'
]);

function createApprovedEmbed(rawUrl) {
  const target = new URL(rawUrl);
  if (target.protocol !== 'https:' || !providerOrigins.has(target.origin)) {
    throw new Error('Embed provider is not allowed');
  }

  const frame = document.createElement('iframe');
  frame.src = target.href;
  frame.title = 'Embedded video';
  frame.loading = 'lazy';
  frame.referrerPolicy = 'strict-origin-when-cross-origin';
  frame.sandbox = 'allow-scripts allow-presentation';
  frame.allow = 'fullscreen';
  return frame;
}
~~~

This example illustrates structure only; sandbox tokens and `allow` permissions must be tuned to the provider's functionality. Some services require additional origins or permissions; evaluate each separately rather than loosening the sandbox for all iframes.

### `srcdoc` Is Nested HTML

`iframe[srcdoc]` contains HTML parsed as a new document. If this attribute is allowed, the sanitizer must process the inner content under an independent HTML policy and the iframe still requires sandboxing. A simpler, safer approach is to strip `srcdoc` from rich HTML and let the application build iframes from approved provider URLs.

### Media and Embedded Resources

For `video`, `audio`, `source`, `track`, or `img`, check source URLs under a dedicated policy per type. `srcset` must be parsed into individual candidate URLs and descriptors; never apply a single URL parser to the entire string. If loading user-supplied external resources is unnecessary, allow only images uploaded, scanned/decoded, and served from the application's origin or CDN.

Do not allow `object` or `embed` by default. If the application must display PDFs or documents, prefer an isolated viewer or safe conversion service, limiting resource consumption and access rights. Avoid serving active files from the same origin carrying application cookies/privileges whenever possible.

## 6. SVG, MathML, and Data URLs Require Separate Policies

SVG is an XML-based vector format, but when embedded inline in HTML, browsers interpret elements, attributes, links, and related capabilities. MathML also has its own grammar and integration with the HTML parser. If the product does not need these formats, exclude them from the rich HTML allowlist.

If SVG must be supported, use a proven SVG-capable sanitizer, minimize the element/attribute allowlist, strip event handlers and external references, and consider server-side rasterization into an image. Do not treat SVG as a harmless raster image.

Data URLs can contain many types of content. Do not allow `data:` broadly in `href` or `src`. If only inline images are needed, restrict to specific MIME types, byte sizes, pixel dimensions, and a decode/re-encode pipeline. Reject SVG data URLs unless governed by a dedicated policy.

Blob URLs are typically tied to the context and lifecycle of the creating page. Do not treat user-submitted `blob:` URLs as trusted; use only blob URLs created by the application from verified content.

## 7. Example HTML Sanitizer with a Narrow Policy

The following example uses DOMPurify to retain only a basic formatting HTML subset and HTTPS links to approved origins. The policy strips styles, embedded content, and unnecessary attributes:

~~~js
import DOMPurify from 'dompurify';

const baseUrl = new URL('https://app.example.com/');
const allowedLinkOrigins = new Set([
  'https://app.example.com',
  'https://docs.example.com'
]);

DOMPurify.addHook('uponSanitizeAttribute', (node, data) => {
  if (data.attrName.toLowerCase() !== 'href') return;
  if (node.nodeName.toLowerCase() !== 'a') {
    data.keepAttr = false;
    return;
  }

  try {
    const target = new URL(data.attrValue, baseUrl);
    if (target.protocol !== 'https:' ||
        !allowedLinkOrigins.has(target.origin) ||
        target.username !== '' || target.password !== '') {
      data.keepAttr = false;
      return;
    }
    data.attrValue = target.href;
  } catch {
    data.keepAttr = false;
  }
});

const cleanHtml = DOMPurify.sanitize(untrustedHtml, {
  ALLOWED_TAGS: [
    'p', 'br', 'strong', 'em', 'ul', 'ol', 'li',
    'blockquote', 'code', 'pre', 'a'
  ],
  ALLOWED_ATTR: ['href', 'title'],
  FORBID_TAGS: ['style', 'iframe', 'object', 'embed', 'svg', 'math'],
  FORBID_ATTR: [
    'style', 'srcdoc', 'srcset', 'formaction', 'action',
    'target', 'id', 'name'
  ],
  ALLOW_DATA_ATTR: false
});

richTextContainer.innerHTML = cleanHtml;
~~~

This is an example narrow policy, not a configuration suitable for every product. The hook is registered on the DOMPurify instance used by the application; in environments with multiple policies, isolate instances and hooks so one feature's policy does not affect another. Allow only necessary origins and keep allowlists in application-managed configuration.

The example disallows user-supplied `target`. If external links should open in a new tab, validate the URL first and set `target` and `rel="noopener noreferrer"` in application code. If `mailto:` or image URLs must be supported, extend the policy per attribute and test separately rather than loosening a generic URI regex.

The `cleanHtml` output may only be used as an HTML fragment inside `richTextContainer`. Do not use this string in JavaScript, CSS, URLs, SQL, or shell commands. If the same data must be displayed as text elsewhere, use `textContent` or appropriate output encoding.

## 8. Do Not Confuse a Sanitizer with Output Encoding

A sanitizer strips or transforms disallowed HTML structures per policy. Output encoding keeps a value in the role of data within an output context. The two techniques have different goals:

| Need | Appropriate Control |
|---|---|
| Display names or comments as text | `textContent` or HTML text auto-escaping |
| Allow a rich-text HTML subset | HTML parser-based sanitizer with an allowlist |
| Place URL into `href` | URL parsing/allowlist, then HTML attribute handling |
| Place value into CSS | Avoid arbitrary CSS; use fixed classes/tokens or a CSS parser/sanitizer |
| Embed iframe | Provider origin allowlist, sandbox, permissions policy, and CSP |
| Pass data into JavaScript/JSON | Context-appropriate serializer; prefer a separate JSON endpoint |

Sanitized HTML is not automatically safe inside HTML attributes, scripts, CSS, or URLs. Likewise, HTML attribute encoding does not validate URL schemes; CSS escaping does not validate allowed CSS properties; URL encoding does not make an HTML fragment safe.

Do not sanitize once and reuse the output across every sink. Preserve source data semantically, apply the appropriate policy at the point of use, and avoid decoding steps that alter values after validation.

## 9. Defense in Depth

A sanitizer is one layer in the security architecture. Additional controls include:

- **CSP:** use `object-src 'none'`, and restrict `frame-src`, `img-src`, `media-src`, and `style-src` to necessary sources. CSP reduces resource-loading scope but does not replace the sanitizer.
- **Trusted Types:** on supported browsers, require certain DOM HTML sinks to receive data through defined policies, helping catch arbitrary string assignments.
- **Iframe sandbox:** restrict scripts, forms, popups, and privileges of embedded documents.
- **Permissions Policy:** restrict camera, microphone, geolocation, and other capabilities for frames.
- **Origin isolation:** serve potentially active user content from a separate origin that shares no cookies/privileges with the primary application.
- **Dependency updates:** update sanitizers, CSS parsers, frameworks, and browser support; monitor library security advisories.

`frame-src` controls which sources the page is allowed to load inside frames; `frame-ancestors` controls which pages are allowed to embed the application's own pages. The two directives serve different purposes. Do not rely on a CSP directive to replace the URL allowlist inside the sanitizer.

## 10. Testing Sanitizer Policies

Tests must verify both retained elements/attributes and stripped content. Do not only check whether the output string contains a keyword; parse the output and inspect the DOM tree along with attribute values.

Required test categories:

- URLs: disallowed schemes, userinfo, spoofed hostnames, different ports, protocol-relative URLs, relative URLs, and percent-encoded characters.
- Attributes: all `on*`, `srcdoc`, `style`, `formaction`, `action`, `xlink:href`, `target`, `id`, `name`, and disallowed `data-*`.
- CSS: `url()`, `@import`, at-rules, custom properties, `var()`, escapes, comments, and overly long declarations.
- Embedded content: off-allowlist iframes, unsandboxed iframes, `srcdoc`, object/embed, SVG, MathML, and off-allowlist media sources.
- `srcset`: multiple candidates, URLs with commas/descriptors, and an unsafe candidate mixed among valid candidates.
- Parser edge cases: entities, malformed markup, namespaces, nested tags, and Unicode characters.
- Regression: stored data, caches, dashboards, and admin pages using the same policy.

After sanitization, inspect the resulting DOM: no event handlers remain, URLs match allowed origins/schemes, no off-policy styles or embedded content remain, and only approved tags/attributes exist. When upgrading the sanitizer or browser engine, rerun this test suite.

## 11. Common Implementation Mistakes

| Incorrect Approach | Risk | Proper Handling |
|---|---|---|
| Allowlisting tag names only | URL/style attributes can still alter behavior | Allowlist both attributes and values per element |
| HTML-escaping and assuming `href` is safe | Scheme/host may still be disallowed | Parse URL and verify policy before output |
| Keeping all `style` because HTML was sanitized | CSS has its own grammar and can load resources | Strip style or use a CSS parser with property/value allowlists |
| Using regex to remove `url()` or `javascript:` | Misses escapes, comments, and parser syntax | Use dedicated parsers and context-specific policies |
| Allowing `srcdoc` without processing its content | Creates an uncontrolled nested HTML document | Strip or separately sanitize and sandbox |
| Allowing any iframe | Unexpected embedded origins and privileges | Provider allowlist, sandbox, and Permissions Policy |
| Allowing `data:` broadly | Can embed unintended formats | Reject by default; permit only specific image types if needed |
| Allowing all `data-*`, `id`, `name` | Triggers client-side behavior or DOM clobbering | Retain only necessary attributes and normalize namespaces/IDs |
| Using sanitizer output in every context | HTML fragments are unsafe for JS/CSS/URLs | Use only at the defined HTML fragment sink |

## 12. Implementation Checklist

- [ ] Verify rich HTML is genuinely required; prefer text APIs if markup is unnecessary.
- [ ] Allowlist tags and attributes per element; strip `on*`, `style`, `srcdoc`, and unnecessary attributes by default.
- [ ] Parse URLs with a standard library; allowlist schemes, origins/hosts, and ports per attribute.
- [ ] Handle `href`, `src`, `srcset`, `action`, `formaction`, `poster`, `data`, and `xlink:href` separately.
- [ ] Reject `data:` and other schemes by default; grant exceptions only for specific resource types.
- [ ] Do not accept arbitrary CSS; use application-controlled classes/tokens or a CSS parser/sanitizer with an allowlist.
- [ ] Control properties/values, `url()`, `@import`, custom properties, and CSS complexity limits.
- [ ] Strip embedded content if unnecessary; if iframes are needed, allowlist providers and configure minimal sandbox/permissions.
- [ ] Strip `srcdoc` or sanitize nested content under a dedicated policy.
- [ ] Consider stripping SVG/MathML; if needed, use a specialized sanitizer and test separately.
- [ ] Pass sanitizer output only into HTML fragment sinks; do not reuse for JS, CSS, URLs, or SQL.
- [ ] Supplement with CSP, Trusted Types, Permissions Policy, and origin isolation per architecture.
- [ ] Test URLs, styles, attributes, srcset, iframes, SVG, malformed markup, and regressions after library upgrades.
- [ ] Log policy decisions without recording full sensitive user content.

Sanitizing URLs, styles, attributes, and embedded content requires dedicated controls for every grammar the browser will interpret. Keep allowlists small, parse and validate values by purpose, remove unnecessary embedded content, and use DOM APIs to construct special elements. Sanitizer output is suitable only for the defined HTML fragment context; every transition to URLs, CSS, JavaScript, or other formats requires corresponding controls.
