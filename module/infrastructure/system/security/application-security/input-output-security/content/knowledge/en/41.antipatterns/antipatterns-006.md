# Rendering User HTML Without Sanitization

Rendering user-supplied HTML directly into a page is a serious anti-pattern. HTML is not merely text with angle brackets; the browser interprets it into a DOM tree that can contain scripts, event handlers, navigation URLs, externally loaded resources, forms, frames, and interactive structures. If an application passes raw HTML into an HTML sink, that content can trigger actions under the application's origin and lead to Cross-Site Scripting (XSS), UI spoofing, session data theft, or unauthorized actions performed on behalf of the user.

The risk still exists when content comes from signed-in users, administrators, a CMS, webhooks, databases, or file uploads. Storing data in a database does not make it trustworthy. MIME type checks, antivirus scanning, input validation, or Content Security Policy do not replace HTML sanitization either.

The right handling depends on the rendering goal. If only plain text is needed, render via a text API or template auto-escaping. If the product requires rich text, use a parser-based HTML sanitizer with an allowlist of elements, attributes, and URL schemes. Pass the sanitized result only to the designated HTML sink. Never disable template auto-escaping globally and never use regex to filter HTML yourself.

## 1. Why Is Raw User HTML Dangerous?

Browsers do not display HTML as a character string. They parse markup, recover malformed syntax, decode character references, normalize tags/attributes, and build a DOM. A DOM node can trigger behavior when parsed, loaded, focused, clicked, submitted, or when an event fires.

For example, a rich text post might contain:

~~~html
<p>User announcement</p>
<script>marker</script>
<img src="invalid-resource" onerror="marker">
<a href="javascript:marker">Open content</a>
~~~

The `marker` values here are purely inert identifiers illustrating structures that must be removed; never execute them in a real environment. If an application renders the content above directly, the browser can create a script element, an event-handler attribute, or a URL with a dangerous scheme.

Potential consequences include:

- Reading data accessible to same-origin JavaScript.
- Sending requests under the user's active session.
- Modifying page content to trick users into entering information.
- Creating links or forms leading to unintended destinations.
- Loading resources from external hosts and leaking request metadata.
- Interfering with application operations using the viewer's privileges.
- Affecting multiple users when content is stored and displayed again.

With stored XSS, content saved once can affect every user who views that page. With reflected XSS, request data is placed into the response immediately during the current request. With DOM-based XSS, client-side JavaScript passes data into a dangerous sink. All three cases can involve an application trusting raw HTML.

## 2. Identifying Sources and Trust Boundaries

All HTML not directly controlled by the application must be treated as untrusted until processed under the appropriate policy.

Common sources:

| Source | Example | How to treat it |
|---|---|---|
| Rich text forms | Posts, comments, descriptions | User controls markup |
| File uploads | HTML exports, email archives, documents | Files may contain active content |
| CMS | Editorial or imported content | Requires access control and policy sanitization |
| Webhooks/external APIs | Partner-sent content | May change or be compromised |
| Database | HTML saved in a prior session | Storage is not a trust boundary |
| Cache/search index | Copies of stored content | May contain stale output or old policies |
| Admin-entered content | Email templates, notices, banners | Admin privileges do not turn HTML into safe code |

Authenticating the sender only establishes identity or permission to submit data. It does not prove the content is safe. A valid account can be compromised; an admin can accidentally paste unsafe markup; a third-party integration can change how it serializes content.

Clearly classify content types:

- Plain text: only characters need to be displayed.
- Rich text: only a small, defined subset of markup is allowed.
- HTML document: complete document that may contain broad browser behavior.
- Trusted application template: code reviewed and version-controlled by the development team.

Do not share one data field or one `trusted` flag across all of these content types.

## 3. Identifying Dangerous HTML Sinks

An HTML sink is an API or mechanism where the browser/framework interprets a string as markup. Common places requiring review:

| Sink or feature | Risk |
|---|---|
| `innerHTML` | Parses string into DOM |
| `outerHTML` | Replaces node with parsed markup |
| `insertAdjacentHTML` | Parses string and inserts into DOM |
| `document.write` | Writes markup into document |
| React `dangerouslySetInnerHTML` | Bypasses normal text rendering |
| Vue `v-html` | Inserts content as HTML |
| Angular `bypassSecurityTrustHtml` | Marks value as trusted, bypassing a protection layer |
| Template engine raw/unescaped output | Prints string without auto-escaping |
| Markdown renderer with raw HTML | Converts Markdown to HTML and may retain original markup |

API names vary across frameworks and versions, but the principle is identical: if a string is interpreted as HTML, you must know its source and sanitization state.

### Rendering Text Safely

If users only need to enter descriptions or notes, use a text sink:

~~~javascript
const paragraph = document.createElement("p");
paragraph.textContent = userText;
container.append(paragraph);
~~~

`textContent` creates a text node. Characters such as angle brackets render as text rather than being parsed as elements. In React, passing a string as a regular child is also escaped by default rendering:

~~~jsx
function Comment({ text }) {
  return <p>{text}</p>;
}
~~~

No HTML sanitizer is needed for plain text if the application keeps data as text and renders it properly through a text sink.

## 4. Anti-pattern: Disabling Escaping to Preserve Formatting

Modern template engines often auto-escape data when rendering. Developers sometimes disable escaping to preserve user-entered HTML tags—for instance, using raw output syntax or helpers that mark strings as safe.

This is a design flaw if the value has not passed through an appropriate sanitizer.

Do not do this:

~~~text
{{{ userHtml }}}
~~~

or:

~~~javascript
container.innerHTML = userHtml;
~~~

Exact syntax and APIs vary by framework. What they share is instructing the engine/browser to interpret the string as markup. If the data comes from users, sanitize it first with an appropriate library or render it as text.

Never disable auto-escaping globally to fix one rich text page. Keep default escaping for all plain text fields and create a dedicated rendering path for processed rich text content.

## 5. When Is a Sanitizer Needed?

Only use an HTML sanitizer when the product genuinely needs users to format content using a limited set of HTML. If the product only needs text, `textContent` or template auto-escaping is simpler and has a smaller bug surface.

A rich-text policy might permit:

- Paragraphs and line breaks.
- Bold emphasis and italics.
- Ordered and unordered lists.
- Specific headings.
- Links with validated URLs.
- Images through an application-controlled media pipeline, if required by the product.

Disallow by default:

- `script`, `iframe`, `object`, `embed`.
- Event-handler attributes.
- `form`, `input`, `button`, or unnecessary interactive elements.
- `base` and `meta` elements with document-level behavior.
- `style`, `link`, or arbitrary CSS.
- SVG/MathML without a dedicated policy.
- URL schemes outside the allowlist.
- Attributes without a business need.

The policy must mirror actual feature requirements. Every added element or attribute increases what must be reviewed and tested.

## 6. Use a Parser-Based Sanitizer, Not Regex

HTML has a complex grammar, and browsers have recovery rules for malformed markup. A regex searching for `script`, `onerror`, or `javascript:` cannot fully understand HTML structure, namespaces, character references, duplicate attributes, or how parsers repair the DOM.

Common mistakes when filtering manually with regex:

- Matching only lowercase while tags/attributes can be uppercase or mixed case.
- Removing only `<script>` tags while leaving event handlers on other elements.
- Failing to handle URLs in `href`, `src`, `srcset`, `action`, or `poster`.
- Failing to handle character references and encodings.
- Misinterpreting nested content or malformed markup.
- Stripping legitimate text while still missing dangerous structures.
- Producing output that differs from the DOM the browser actually parses.

Use a maintained, HTML-parser-based sanitizer with an allowlist policy. A proper sanitizer parses the input, walks the node tree, enforces policies on tags/attributes/URLs/namespaces, and serializes the output cleanly.

Never write a sanitizer using string replacements. Never treat a few denylist regexes as XSS protection.

## 7. Designing an Allowlist for Rich Text

An allowlist specifies the exact elements and attributes the product needs, denying everything else by default.

Example restricted policy:

| Element | Potentially allowed attributes | Additional controls |
|---|---|---|
| `p`, `br` | No attributes needed | Preserves basic paragraph structure |
| `strong`, `em`, `b`, `i` | No attributes needed | Formatting only |
| `ul`, `ol`, `li` | Possibly no attributes needed | Limit nesting depth if required |
| `h2`, `h3` | No attributes needed | Allow only supported headings |
| `blockquote` | No attributes needed | Do not keep arbitrary styles |
| `a` | `href`, `title` | Parse URL, allowlist scheme/host, control `target` |
| `img` | `src`, `alt`, `width`, `height` if needed | Controlled media URL, size limits |

This is an illustrative starting point, not a universal default policy. If images are not needed, drop `img`. If only internal links are permitted, verify origin after parsing the URL. If links are not needed, drop `a` or `href`.

Never allow all attributes on an element just because the element is allowlisted. Attributes must be allowlisted individually per tag and purpose.

## 8. Blocking Scripts and Active Content

For typical rich text, strip elements that can execute code or embed documents:

- `script`.
- `iframe`.
- `object` and `embed`.
- `form`, `input`, `button` when interactivity is unneeded.
- `base`.
- `meta` with refresh or document-altering behavior.
- `template` if hidden markup is not needed.
- `style` and `link` without a dedicated CSS policy.
- SVG and MathML unless explicitly supported.

When removing an element, the policy must decide whether to unwrap its child text or discard the entire subtree. An unsupported formatting tag might be unwrapped to keep text; for embedded or active content, dropping the entire subtree is usually more appropriate.

Do not merely inspect the output string for the word `script`. Parse the output with a browser parser and verify the final DOM contains no non-allowlisted elements or unsupported namespaces.

## 9. Stripping All Event-Handler Attributes

Event handlers are attributes starting with `on`, such as `onclick`, `onerror`, `onload`, and many others. Event lists vary across elements and browsers; a denylist enumerating specific names easily misses cases.

A rich-text policy should disallow event-handler attributes on every element:

- Inspect attributes after the parser normalizes names.
- Match case-insensitively.
- Apply to all retained elements.
- Disallow event handlers in other namespaces if namespaces are supported.
- Never append event handlers to HTML after sanitization.

Example structures that must be removed:

~~~html
<p onclick="marker">Content</p>
<img src="/media/image.png" onerror="marker" alt="Image">
~~~

Tests do not need to execute handlers. After sanitizing and parsing in a browser, iterate over every element's attributes and confirm no attribute name starts with `on`.

Do not confuse event attributes with every attribute containing the substring `on`. The easiest way to keep control is allowlisting attributes per element rather than trying to maintain a denylist of attribute names.

## 10. Validating URLs with a Parser and Scheme Allowlist

URLs are a frequent vector for XSS and malicious navigation. Do not merely check if a string starts with `https`. Browsers parse URLs under specific rules handling whitespace, character references, percent-encoding, Unicode, and base URLs.

Safe workflow:

1. HTML parser extracts the attribute value after decoding character references.
2. URL parser parses the value against an application-controlled base URL if relative URLs are permitted.
3. Application checks the normalized scheme.
4. If policy requires, verify host, port, origin, and credential components.
5. Sanitizer retains the attribute only if the URL satisfies policy.
6. Browser tests verify the final URL after parsing.

For normal rich text, permit only genuinely needed schemes, such as `https` and possibly `http` or `mailto` depending on the product. Reject `javascript`, `vbscript`, `data`, `file`, and custom schemes by default. Do not allow general `data:` URLs just for inline images; if images are needed, use an upload pipeline and application-issued media URLs.

If only same-origin links are allowed, verify the origin after parsing. An `https` URL can still point to an external host or a redirect endpoint. If external links are allowed, clearly indicate they are external and control how new tabs open.

Do not percent-decode multiple times or strip whitespace manually and check with regex. Use a URL parser and a single consistent policy.

## 11. Controlling URLs Across All Attributes

URLs do not appear only in `href`. Every attribute capable of loading or navigating to a resource must be reviewed.

| Element/attribute | Behavior | Safe default |
|---|---|---|
| `a[href]` | Navigation | URL parser and scheme/host allowlist |
| `img[src]` | Loads image | Application-issued media URLs or allowed hosts only |
| `source[src]` | Loads media | Remove if product does not need audio/video |
| `video[poster]` | Loads poster | Validate URL and resource type |
| `form[action]` | Submits form | Remove forms from rich text |
| `button[formaction]` | Submits form to custom target | Remove button/form |
| `iframe[src]` | Embeds document | Remove unless a dedicated sandbox design exists |
| `object[data]` | Loads embedded content | Remove object |
| SVG `href`/`xlink:href` | Resource or navigation in SVG | Remove SVG without a dedicated policy |
| `srcset` | Multiple URL candidates | Remove without a dedicated parser and policy |

`srcset` has its own grammar, not a single URL. Do not apply `href` validation to the entire `srcset` string. If responsive images are needed, use a sanitizer that understands `srcset` grammar and checks every candidate.

## 12. CSS and Style Attributes

Arbitrary styling expands the attack surface and can load resources or alter UI appearance. CSS has its own grammar, `url()` functions, `@import`, and browser-dependent features.

For basic rich text, the easiest option to control is stripping `style` attributes and `<style>` elements. Use application-defined classes if specific preset styles are needed, and allowlist only permitted class names.

If the product truly requires user-supplied CSS, use a dedicated CSS sanitizer, a strict property/value/function policy, and browser tests. Do not assume an HTML sanitizer handles CSS completely. Never concatenate CSS strings with untrusted data.

## 13. SVG, MathML, and Namespaces

SVG and MathML differ from standard HTML. They have their own elements, attributes, namespaces, and resource-reference mechanisms. A policy designed only for basic HTML can be unsafe if these namespaces are enabled.

Without an explicit requirement:

- Strip SVG and MathML.
- Do not retain namespaced attributes.
- Disallow `xlink` references outside policy.
- Do not convert foreign-namespace nodes into trusted HTML without re-checking.
- Verify `namespaceURI` on the parsed DOM, not only `localName`.

If the product needs SVG, use a sanitizer with explicit SVG support and a dedicated policy. Permit only the required subset of elements/attributes and test on target browsers. Never enable full SVG just to preserve uploaded illustrations verbatim.

## 14. Using a Sanitizer in the Application

Popular sanitizer libraries provide APIs to allowlist tags, attributes, URI schemes, and namespaces. The example below illustrates configuring a library such as DOMPurify for restricted rich text:

~~~javascript
const cleanHtml = DOMPurify.sanitize(untrustedHtml, {
  ALLOWED_TAGS: [
    "p", "br", "strong", "em", "ul", "ol", "li", "h2", "h3", "a"
  ],
  ALLOWED_ATTR: ["href", "title"],
  ALLOW_DATA_ATTR: false,
  FORBID_TAGS: [
    "script", "style", "iframe",
    "object", "embed", "form", "base"
  ],
  FORBID_ATTR: ["style"]
});
~~~

This is a starting example; check configuration against your deployed library version, default URI policy, and application needs. If adding `img`, add policies for `src`, `alt`, and required attributes, and verify media hosts. Do not widen the allowlist just to preserve every tag from an imported document.

A maintained sanitizer already blocks many dangerous constructs, but your application policy still has to specify which elements and attributes are allowed. Read the documentation and changelog, apply security patches, and keep regression tests.

### Sanitize Once or on Every Render?

There is no single storage rule for every system. You can sanitize on receipt and store the filtered representation, or store untrusted source in a restricted area and generate the sanitized representation at render time. Either way:

- Never serve raw source as trusted HTML.
- Tag cached sanitized output with a policy/sanitizer version.
- Have a way to regenerate filtered output when the sanitizer or policy changes.
- Never append untrusted data after sanitization.
- Never reuse sanitized HTML in JavaScript, CSS, URL, or SQL contexts.
- Restrict read access to raw source and never use it in previews.

If sanitizing at save time, stored sanitized content can become outdated when policies tighten. If sanitizing at render time, manage CPU cost and caching. Design a clear output path so no code path can accidentally emit raw HTML.

## 15. Frameworks: Keep Default Auto-Escaping

Modern frameworks normally escape strings when rendering text, while offering escape-bypass APIs to support rich HTML. Treat these APIs as security boundaries.

### React

Render strings as normal children:

~~~jsx
function Description({ text }) {
  return <div>{text}</div>;
}
~~~

For rich HTML, React provides `dangerouslySetInnerHTML`. Pass only policy-approved sanitizer output:

~~~jsx
function RichDescription({ sanitizedHtml }) {
  return (
    <div dangerouslySetInnerHTML={{ __html: sanitizedHtml }} />
  );
}
~~~

The API name highlights that this is a dangerous sink. Never pass raw API responses or user input directly into `__html`. Wrap it in a single dedicated component for easier auditing and data-source enforcement.

### Vue

`v-text` or interpolation suits text. `v-html` instructs the browser to interpret a string as HTML; use it only with policy-sanitized output. Never bind `v-html` to arbitrary API fields.

### Angular

Template interpolation normally escapes content. Security bypass APIs such as `bypassSecurityTrustHtml` disable framework protections. Never use them for user content. If rich HTML is required, sanitize under a clear policy and understand how Angular handles `SafeHtml` in your version.

### Server-Side Templates

Keep default auto-escaping enabled. Avoid raw output helpers or triple-brace syntax for untrusted data. If rich text is needed, use a separate variable produced by the sanitizer and restrict where that variable is rendered.

Never rely on a generic `isTrusted=true` flag supplied by a client or database. Trust must be established by application-controlled code paths and policies.

## 16. Markdown Can Also Produce Dangerous HTML

Markdown renderers convert content into HTML. Some implementations allow raw HTML embedded directly in Markdown; plugins may add links, images, or HTML nodes.

If the application accepts Markdown from users:

1. Configure the renderer to disable raw HTML if the product does not need it.
2. Enable only reviewed extensions/plugins.
3. Render Markdown to HTML.
4. Sanitize the resulting HTML with a rich-text policy.
5. Pass sanitized output only to the designated HTML sink.
6. Validate link and image URLs against a separate policy.

Sanitizing before Markdown conversion may be insufficient if the renderer generates new HTML or URLs. In a Markdown pipeline, you typically need both renderer controls and final HTML output sanitization.

Never assume Markdown is plain text. Links, images, HTML blocks, and plugins can produce content interpreted by the browser.

## 17. URL, Attribute, and JavaScript Contexts Still Need Separate Handling

Sanitized HTML is not a universal representation. Use it strictly in the defined HTML sink. If a field must go into JavaScript, a URL, CSS, or JSON, use the serializer/encoder for that context.

| Context | Handling |
|---|---|
| HTML text | Template auto-escaping or `textContent` |
| Rich HTML | Parser-based sanitizer with allowlist |
| HTML attribute | Attribute encoding and value validation; avoid dangerous attributes |
| URL | URL parser, scheme/host policy, and assignment via appropriate API |
| JavaScript | Avoid concatenating data into source; pass data via JSON or DOM APIs |
| CSS | No string concatenation; use classes/allowlists or a dedicated CSS sanitizer |
| JSON | JSON serializer; client renders fields according to sink |

Do not HTML-encode and treat it as sanitized. Do not sanitize HTML and embed the string into JavaScript. Do not put sanitized HTML into attribute values or URLs. Each context requires its own handling.

## 18. CSP Is an Additional Layer, Not a Sanitizer

Content Security Policy can block certain scripts, event handlers, or resource origins. A strict policy using nonces/hashes, restricting script sources, and blocking inline handlers can reduce the impact of some XSS bugs.

However, CSP does not fix dangerous markup. Raw content can still create phishing links, forms, or spoofed UI; overly broad policies can still allow unintended scripts; older browsers/clients may not enforce all directives.

Use CSP as defense-in-depth:

- Block inline scripts and event handlers wherever possible.
- Use nonces/hashes for legitimate scripts.
- Restrict `script-src` and `connect-src`.
- Set `object-src 'none'` and a narrow `base-uri`.
- Roll out with Report-Only before enforcement.
- Keep sanitizers, output encoding, and URL validation independent.

Never use CSP to justify rendering raw user HTML.

## 19. Trusted Types and DOM Injection Sinks

Trusted Types can require code to pass through managed policies before passing strings to DOM injection sinks like `innerHTML`. This is helpful for applications with many code paths producing HTML.

Conceptual policy example:

~~~javascript
const richHtmlPolicy = trustedTypes.createPolicy("rich-html", {
  createHTML(input) {
    return DOMPurify.sanitize(input);
  }
});

container.innerHTML = richHtmlPolicy.createHTML(untrustedHtml);
~~~

This is an illustrative example. The policy must invoke a reviewed sanitizer with an appropriate allowlist. Never create a default policy returning the input verbatim, and never convert arbitrary strings into `TrustedHTML`.

Trusted Types do not replace sanitizers or output encoding. They govern code paths reaching sinks, while actual protection depends on the policy creating the trusted values. Check browser support and roll out per application.

## 20. Serving Uploaded HTML Files

A complete HTML file can contain far more capabilities than rich text. If a browser opens that file from the same origin as the application, it may share the application's cookies, storage, and origin permissions under browser security rules.

Options:

- Serve as an attachment if users only need to download it.
- Preview as plain text via a text sink.
- Convert to restricted rich text and sanitize if the product only needs content.
- If original HTML must be viewed, serve it from a separate isolated origin sharing no cookies/sessions with the main application, with sandboxing and proper response policies.

Example response for downloads:

~~~http
Content-Disposition: attachment; filename="document.html"
X-Content-Type-Options: nosniff
Content-Type: application/octet-stream
~~~

Headers must align with serving behavior and target browsers. `nosniff` does not make inline HTML safe; it only helps prevent certain MIME-sniffing cases.

If using an `iframe` for preview, grant minimal sandbox permissions. Never enable `allow-scripts` and `allow-same-origin` together for untrusted content unless an isolation architecture has been thoroughly evaluated. Never send main-application cookies or tokens to the preview origin.

## 21. Caching, Policy Versions, and Stored Data

Sanitized HTML can be cached to reduce rendering cost, but cached entries must be tied to the sanitizer and policy version.

Recommendations:

- Store the policy version alongside the sanitized representation.
- Invalidate or regenerate caches when policies change.
- Never treat old sanitized output as permanently safe.
- Do not let cache keys ignore tenant, locale, or differing policies when those affect output.
- Never fall back to raw source on cache miss or sanitizer error.
- Monitor sanitizer failure rates and fallbacks; fallbacks must fail closed.

If raw HTML is saved for re-editing, restrict access and always run it through the sanitizer before preview or render. Do not use the same field for both editor source and trusted output.

## 22. Testing the Sanitizer and Final DOM

Tests must not only scan output strings for `script`. Parse sanitized output using a browser engine or appropriate DOM parser and inspect nodes, attributes, namespaces, URLs, and behavior.

Test categories:

| Category | Input marker | Assertion |
|---|---|---|
| Script element | `script` with inert marker | No `script` element present |
| Active content | `iframe`, `object`, `embed`, `form` | Non-allowlisted elements do not appear |
| Event handlers | `onclick`, `onerror`, `onload` | No attributes starting with `on` |
| Case variations | Uppercase or mixed-case tags/attributes | Policy still applies |
| URL schemes | `javascript`, `vbscript`, `data`, custom schemes | URLs are stripped or rejected |
| Character references | Scheme represented via entities | URL after parsing still complies with policy |
| Relative URLs | Relative paths and base URL | Resolves to expected origin |
| CSS | `style` attribute, `style` element, `url()` | Stripped or processed by dedicated CSS policy |
| Namespaces | SVG/MathML | No out-of-policy namespaces |
| Malformed HTML | Improperly nested or unclosed tags | Post-parse DOM still satisfies invariants |
| Duplicate attributes | Multiple attributes with the same name | Deterministic and safe result |
| Mutation/hydration | Serialize then re-parse or framework hydrate | No out-of-policy nodes emerge |
| Markdown | Raw HTML and links/images | Renderer and sanitizer jointly enforce policy |
| File upload | Standalone HTML document | Does not execute in an origin holding sessions |

Example DOM check after sanitizing:

~~~javascript
const clean = DOMPurify.sanitize(untrustedHtml, policy);
const parsed = new DOMParser().parseFromString(clean, "text/html");

const forbidden = parsed.querySelector(
  "script, iframe, object, embed, form, base"
);

if (forbidden) {
  throw new Error("sanitizer_policy_violation");
}

for (const element of parsed.body.querySelectorAll("*")) {
  if (!allowedTags.has(element.localName)) {
    throw new Error("unexpected_element");
  }

  if (element.namespaceURI !== "http://www.w3.org/1999/xhtml") {
    throw new Error("unexpected_namespace");
  }

  for (const attribute of element.attributes) {
    if (/^on/i.test(attribute.name)) {
      throw new Error("event_handler_attribute");
    }

    if (!allowedAttributesFor(element.localName).has(attribute.name)) {
      throw new Error("unexpected_attribute");
    }
  }
}
~~~

This pseudocode must match the application's real allowlist. If `a[href]` or `img[src]` is permitted, add URL assertions for each attribute using a URL parser and scheme/host policy. Do not check only event handlers while neglecting URLs or namespaces.

Never click links, submit forms, or execute live payloads to test a sanitizer. Use inert markers, isolated browser contexts, and network blocking. Inspect the final DOM along with CSP violation reports when enabled.

## 23. Regression, Fuzzing, and Library Updates

A sanitizer is a security dependency. Update it when patches release and run regression suites whenever upgrading parsers, sanitizers, or browsers.

Workflow:

1. Maintain a classified input corpus.
2. Record policy version and sanitizer version.
3. Test valid inputs that must be preserved.
4. Test dangerous inputs that must be stripped.
5. Parse output in a browser and verify DOM invariants.
6. Diff output changes when upgrading libraries.
7. Keep fixtures for every bypass or bug discovered.
8. Review policy changes before deploying to production.

Fuzzing can generate variations in tag case, attribute ordering, entities, malformed nesting, namespaces, URL encoding, and Unicode. Bound fuzzing size, CPU, and time. When a bug appears, minimize the input and save it as a regression fixture. Never automatically accept new snapshots if they introduce out-of-allowlist elements or URLs.

## 24. Logging and Sanitizer Error Handling

When a sanitizer fails or cannot process input, never fall back to raw HTML. Depending on product contract, reject saving, display plain text, or report unsupported content.

Logs should record:

- Policy version and sanitizer version.
- Categories of nodes/attributes stripped.
- Request ID and endpoint template.
- Input size and processing duration.
- Error code or failure category.

Do not log entire HTML uploads, cookies, tokens, or personal content by default. Escape CR/LF and control characters per log sink to avoid log injection. Limit event volume and log size to prevent flooding.

If the original content must be retained for investigation, store it in an isolated location with proper access controls and retention. The original remains untrusted data and must never be used directly for previews.

## 25. Checklist to Eliminate the Anti-pattern

- [ ] Raw user HTML is never passed directly to `innerHTML`, `outerHTML`, `insertAdjacentHTML`, or `document.write`.
- [ ] Raw user content is never passed to `dangerouslySetInnerHTML`, `v-html`, or raw template outputs.
- [ ] `bypassSecurityTrustHtml` is never used for untrusted data.
- [ ] Plain text is rendered using `textContent` or default auto-escaping.
- [ ] Rich HTML uses a parser-based sanitizer with an explicit allowlist.
- [ ] `script`, `iframe`, `object`, `embed`, and active content are stripped unless specifically required.
- [ ] All event-handler attributes are stripped.
- [ ] URLs are parsed and scheme/host validated per policy.
- [ ] `style`, SVG, MathML, or `srcset` are disallowed without dedicated policies.
- [ ] Regex or string replace is never used as an HTML sanitizer.
- [ ] Sanitized HTML is used strictly at the designated HTML sink.
- [ ] Markdown renderers have explicit raw HTML configuration and output sanitization.
- [ ] HTML uploads are served as attachments, plain text, sanitized previews, or from isolated origins.
- [ ] CSP and Trusted Types are applied as defense-in-depth, not replacing sanitizers.
- [ ] Sanitized caches include policy versions and invalidate on policy changes.
- [ ] Sanitizer failures never fall back to rendering raw HTML.
- [ ] Browser tests verify DOM, attributes, namespaces, URLs, and malformed markup.
- [ ] Regression/fuzzing runs are resource-bounded and preserve fixtures.
- [ ] Logs are redacted, bounded, and do not contain unnecessary raw HTML.

Rendering user HTML without sanitization grants untrusted data the power to create structure and behavior inside the browser. Use text sinks when only text is needed; when rich text is needed, parse and sanitize with an allowlist prior to rendering. Keep default auto-escaping enabled, control URLs and event handlers, isolate HTML uploads, and verify the final DOM in a browser. CSP and Trusted Types can further reduce risk, but they never replace proper context-specific sanitization and output encoding.
