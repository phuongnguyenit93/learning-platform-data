# Sanitizing Rich Text Before Rendering

Rich text allows users to create formatted content such as paragraphs, headings, lists, blockquotes, and links. Unlike plain text, rich text contains markup that the browser parses into a DOM tree. If an application inserts user-supplied HTML into a page without controls, the markup can introduce scripts, event handlers, dangerous URLs, embedded content, or structures that alter the page's appearance and behavior.

**Sanitizing rich text before rendering** is the process of parsing untrusted HTML with an HTML parser and retaining only the elements, attributes, URLs, and structures permitted by the product policy. The sanitized result is passed only into an appropriate HTML fragment sink. If content only needs to be displayed as text, using `textContent` or the framework's auto-escaping is simpler and safer.

Sanitization is a control at the HTML interpretation boundary. It does not replace input validation, authorization, output encoding for other contexts, or resource controls. This lesson explains how to design an allowlist, choose when to sanitize, validate URLs, store content, integrate renderers, and write tests so rich text meets formatting needs without expanding execution privileges in the browser.

## 1. Accurately Scope Rich Text Requirements

Before choosing a sanitizer, determine what capabilities users actually need. A comment box may only need paragraphs and line breaks; an article editor may need headings, lists, blockquotes, and links. Allowing general HTML or arbitrary CSS simply because the editor can emit them expands the attack surface and makes testing harder.

| Product Need | Appropriate Representation | Control |
|---|---|---|
| Plain text | String | `textContent` or template auto-escaping; no HTML sanitizer needed |
| Simple line breaks | String with newlines or paragraph structure | Convert newlines into application-created nodes/elements; do not replace newlines via HTML string concatenation |
| Basic rich text | Constrained HTML fragment | Parser-based sanitizer with a small allowlist |
| Links in articles | `a` element with `href` | Sanitizer validates URL, enforces scheme/host policy and navigation attributes |
| User-selected images | Asset ID or URL via upload service | Validate file, isolate storage/proxy, and generate application-controlled URLs |
| Arbitrary HTML/CSS/SVG | Content capable of complex behavior | Requires dedicated isolation architecture; do not expand the standard rich text allowlist |

A good policy permits only what the product needs. For example, article bodies might only need `p`, `br`, `strong`, `em`, `ul`, `ol`, `li`, `blockquote`, `code`, and `a`. If tables, headings, or images are needed, add each type only after defining the required attributes and behavior.

## 2. Distinguish Sanitization from Validation and Output Encoding

These three mechanisms are often mentioned together, but they answer different questions:

| Mechanism | Question | Example |
|---|---|---|
| Input validation | Does the data match the expected format, length, and business domain? | Title at most 160 characters; ID in UUID format |
| HTML sanitization | Within markup, which elements, attributes, and URLs are allowed to remain? | Keep `strong`, `em`, `a`; strip event handlers and embedded elements |
| Output encoding | How is data safely represented in the target output context? | Encode HTML text or attributes; serialize JSON with a library |

If content is plain text, output encoding or `textContent` is the right choice. If content needs to preserve part of the HTML, encoding the entire string causes markup to display as literal text; a sanitizer is what selectively keeps allowed structure. Conversely, an HTML sanitizer does not make a string safe for insertion into JavaScript, CSS, URLs, SQL, or shell commands.

Do not write custom regexes to strip `script` or suspicious-looking strings. HTML has complex tokenization, parsing, namespace, and error recovery rules. A regex can miss event handlers, URL schemes, malformed markup, or how browsers restructure nodes. Use a regularly updated sanitizer library built on an HTML parser.

## 3. HTML Components That Must Be Controlled

The sanitizer must evaluate structure and semantics, not just tag names.

### 3.1. Elements

A basic rich text allowlist might include:

- Structure: `p`, `br`, `blockquote`.
- Emphasis: `strong`, `em`, `code`.
- Lists: `ul`, `ol`, `li`.
- Headings: a limited set such as `h2`, `h3` if the UI requires them.
- Links: `a` with validated URLs.

By default, remove unnecessary elements such as `script`, `iframe`, `object`, `embed`, `form`, `input`, `button`, `base`, `meta`, `template`, and content-embedding elements. If the product does not need SVG or MathML, exclude them from the policy; these two namespaces have their own syntax and behavior surfaces.

### 3.2. Attributes

Allow only necessary attributes on the specific element types that need them. For links, `href` and possibly `title` are usually sufficient. Do not allow every attribute on every tag. Event handlers such as `onclick`, `onerror`, `onload`, and all `on...` attributes must be stripped.

Do not allow `style` or arbitrary CSS in regular rich text. CSS has extensive grammar and resource-referencing capabilities; a simple HTML allowlist is not a CSS sanitizer. If colors or alignment are needed, prefer application-managed classes or a dedicated schema-constrained set of options.

Attributes such as `srcdoc`, `formaction`, `src`, `srcset`, `xlink:href`, `id`, `name`, `target`, and `rel` require separate evaluation because they can create nested documents, load resources, control navigation, or affect how the application accesses the DOM. Allow them only with a clear need and specific policy.

### 3.3. URLs and Schemes

An `a` tag may be syntactically valid while its `href` still points to a disallowed scheme or host. The sanitizer must strip dangerous URLs, and the application may need stricter product-specific policies.

Define:

- Allowed schemes, for example `https` and possibly `http`; `mailto` only when the product requires it.
- Which base URL relative URLs are resolved against.
- Whether hostname/origin restrictions apply.
- Whether URLs with credentials, custom ports, or special fragments are allowed.
- Whether links are allowed to open in a new tab; if so, control `target` and `rel`.

Do not validate URLs with `startsWith('https')`, substring checks for `javascript`, or custom regexes. Use a URL parser and an allowlist. Remember that `https://trusted.example@attacker.example/` has an actual hostname of `attacker.example`; substring checks are insufficient.

### 3.4. DOM Clobbering and Identifier Attributes

User-controlled `id` and `name` attributes can collide with names the application uses to access the DOM or form elements. Some named property lookups can be affected by elements injected into the document. If IDs/names are not needed in rich text, strip them. If internal anchors are required, generate IDs according to application rules and avoid relying on global named properties.

## 4. Use a Parser-Based and Allowlist-Based Sanitizer

The sanitizer must parse the HTML fragment, apply the policy, and produce new output. Do not perform string replacements after sanitization in a way that could recreate dangerous markup or attributes.

### 4.1. Example with DOMPurify

The following JavaScript/TypeScript example illustrates simple rich text. DOMPurify is a DOM-based HTML sanitizer library; keep the library updated and test it in the browser/server environments the application uses.

```ts
import DOMPurify from 'dompurify';

const richTextPolicy = {
  ALLOWED_TAGS: [
    'p', 'br', 'strong', 'em', 'ul', 'ol', 'li', 'blockquote', 'code', 'a'
  ],
  ALLOWED_ATTR: ['href', 'title'],
  ALLOW_DATA_ATTR: false,
  FORBID_TAGS: ['style', 'iframe', 'object', 'embed', 'svg', 'math'],
  FORBID_ATTR: ['style']
};

export function sanitizeRichText(untrustedHtml: string): string {
  return DOMPurify.sanitize(untrustedHtml, richTextPolicy);
}

const cleanFragment = sanitizeRichText(rawHtmlFromEditor);
richTextContainer.innerHTML = cleanFragment;
```

This example is only a starter policy. Verify the DOMPurify version and configuration in use, especially URI handling. The library checks dangerous URIs by default; if the product requires a narrower scheme or host allowlist, add a URL policy via a dedicated, tested URL parser/hook. Do not loosen `ALLOWED_ATTR` or enable `style` just to preserve everything the editor generates.

`innerHTML` in the example only receives sanitizer output conforming to the HTML fragment policy. Do not pass `rawHtmlFromEditor` directly to the sink. If the content is only plain text, use `textContent` and remove the `innerHTML` path altogether.

### 4.2. Stricter URL Controls

If web links are only allowed to specific origins, URLs can be checked in a dedicated policy step. The idea is to parse using the URL API, normalize against a defined base URL, and compare `protocol`/`origin` rather than searching substrings in raw input.

```ts
function isAllowedRichTextHref(rawHref: string, baseUrl: string): boolean {
  try {
    const url = new URL(rawHref, baseUrl);
    const allowedOrigins = new Set([
      new URL(baseUrl).origin,
      'https://docs.example.test'
    ]);

    if (url.protocol !== 'https:' && url.protocol !== 'http:') {
      return false;
    }
    if (url.username !== '' || url.password !== '') {
      return false;
    }
    return allowedOrigins.has(url.origin);
  } catch {
    return false;
  }
}
```

This is an illustrative policy function and is not automatically wired into DOMPurify. In an application, connect equivalent logic to a sanitizer hook or a structural processing step before producing the final fragment; do not run regex replacements over HTML strings. Replace `example.test` and the base URL with actual configuration. If the product allows any HTTPS host, document that decision explicitly and consider warning users about external destination domains.

### 4.3. Avoid Context-Less Shared Sanitizer Configurations

A single sanitizer instance may be used by multiple features with different requirements. If one screen loosens the allowlist for images or styles, another screen might unintentionally inherit that broader policy. Create separate policies per content type and context, name them clearly, test each policy individually, and restrict where APIs returning sanitized HTML can be called.

Do not create a generic function such as `sanitize(value, mode)` where the client can choose the mode. Purpose-built APIs such as `sanitizeArticleBody()` or `sanitizeCommentRichText()`, each with a server-fixed allowlist, are preferable.

## 5. Choosing When to Sanitize and Managing Stored Content

There are two common approaches: sanitizing on input/storage or sanitizing on read/render. Each has trade-offs; the critical requirement is that raw HTML is never rendered directly and every HTML sink receives output produced under the current policy.

| Strategy | Advantages | What Must Be Controlled |
|---|---|---|
| Sanitize on write | Stores a constrained representation; multiple renderers reuse the result | Policy/version must be recorded; reprocessing needed when sanitizer patches or allowlist changes occur |
| Sanitize on render | Can apply new policies to legacy content; keeps raw input for audit if needed | Every sink must invoke the same sanitizer; avoid render endpoints forgetting the step |
| Store raw and sanitized separately | Supports auditing and re-sanitization | Raw content must be protected, access-controlled, and never rendered directly |

If storing sanitized output, store metadata for the sanitizer version and policy version so you know which rules processed the content. When a vulnerability is discovered in the library or the allowlist changes, you can re-run sanitization from raw content if retaining raw content is allowed. If raw content is not retained, assess the impact before changing policies because previously stripped parts cannot be reconstructed.

### 5.1. Do Not Trust Pre-Sanitized Data from Other Sources

HTML retrieved from a database, cache, CMS, message queue, or internal service may still originate from a user. Being stored in or transmitted through an internal system does not make data safe. If an upstream service asserts that content is already sanitized, the consumer must know the policy, version, context, and integrity of the representation before relying on that assertion.

Do not use a `trusted=true` flag in JSON/XML or a database column as sufficient proof. Trusted markers should be created within a controlled process after the appropriate sanitizer has run. If multiple services share HTML, define which service owns the policy and how consumers verify the result.

### 5.2. Do Not Mutate Content After Sanitization

The following steps can invalidate the sanitizer's guarantees:

- Concatenating unsanitized strings onto the fragment.
- Decoding entities or percent-encoding in a way that alters structure.
- Replacing `href`, `src`, `style`, or attributes using string operations.
- Passing the fragment through a different parser/serializer with different behavior.
- Injecting new data into the HTML string after sanitization.

If content must be modified, manipulate the structured DOM using safe APIs and then re-sanitize the entire final fragment before rendering. Never treat a previously sanitized string as permanently trusted across subsequent transformations.

## 6. Render Output in the Proper HTML Context

Sanitizer output is produced for an HTML fragment context. Place it into a dedicated container; do not put it inside a JavaScript string, CSS, URL, HTML attribute, or another context.

In React, the sink can be encapsulated in a dedicated component:

```tsx
type SanitizedRichTextProps = {
  html: string; // Value must only be passed from the internal sanitizer.
};

function SanitizedRichText({ html }: SanitizedRichTextProps) {
  return <div className="rich-text" dangerouslySetInnerHTML={{ __html: html }} />;
}
```

A TypeScript `string` in the example does not by itself prove the value is sanitized. In large codebases, use a branded type/wrapper such as `SanitizedHtmlFragment` that can only be constructed through the sanitizer module. Even so, branded types are compile-time aids; runtime controls and code review are still required.

With server-side templates, keep auto-escaping enabled for all regular variables. Only use raw/safe syntax at the exact location where a sanitized fragment is rendered. Do not disable auto-escaping across an entire template or application just to support one rich text field.

### 6.1. Do Not Reuse HTML Fragments in Other Contexts

Do not place a sanitized fragment into:

- JavaScript or inline event handlers.
- CSS declarations, selectors, or stylesheets.
- URLs, redirects, or HTTP headers.
- SQL, shell commands, or logs.
- HTML attributes such as `title`, `data-*`, or `srcdoc`.

If part of the content needs to be used as a label, extract the text via DOM APIs and display it through a text sink. If a URL is needed, extract the URL value separately and validate it with a URL parser. Each output context has its own policy.

### 6.2. Links Opening in a New Tab

If the policy permits `target="_blank"`, the application should control `rel` appropriately, typically including `noopener` and possibly `noreferrer` depending on privacy requirements. Do not let rich text dictate arbitrary navigation attributes. Another option is to exclude `target` from the allowlist and let the application control link-opening behavior.

## 7. Images, Media, and External Resources

Images and media complicate rich text because they can load resources from external domains, leak IPs/referrers, or introduce unwanted content into the page.

If images are needed in articles, consider a dedicated upload workflow:

1. Accept uploaded files through an endpoint with size and file-type limits.
2. Verify file contents using signature/content inspection rather than trusting only the client-sent extension or `Content-Type`.
3. Decode and re-encode the image with an appropriate library; strip unnecessary metadata.
4. Store images in object storage or a separate origin with controlled permissions and content types.
5. Generate server-managed asset IDs/URLs; the sanitizer retains only image references from permitted sources.

Do not allow `iframe`, `object`, `embed`, arbitrary SVG, or `srcdoc` just because the editor supports embeds. If the product truly needs video/iframe embeds, use a provider allowlist, separate origin, sandbox, CSP, and an application-constructed embed component. Do not let raw HTML dictate all iframe privileges.

## 8. Defense in Depth

Sanitizers must be combined with other layers of defense:

- **Autoescaping:** keep enabled by default for text data in templates.
- **CSP:** restrict sources for scripts, styles, images, frames, and other resources; avoid `unsafe-inline` whenever possible. CSP does not replace a sanitizer.
- **Trusted Types:** in supported browsers, require trusted types at sinks like `innerHTML`; the policy creating the type must invoke a trusted sanitizer.
- **Origin isolation:** serve uploaded content or complex embedded content from a separate origin if needed to reduce impact when bugs occur.
- **Authorization:** check who can create, edit, view, and publish content; editorial permissions do not replace a sanitizer.
- **Resource limits:** cap HTML size, node depth, element count, and processing time to prevent excessive resource consumption.
- **Dependency maintenance:** keep sanitizers and parsers updated, monitor advisories, and run regression tests before deployment.

Do not use CSP, Trusted Types, or admin privileges as an excuse to insert raw HTML into the DOM. Each layer mitigates a different portion of the risk.

## 9. Testing the Sanitizer and Renderer

Tests must verify the final DOM and browser behavior, not merely search for the string `script` in the output. A sanitizer might remove visible strings while leaving event handlers, URLs, or other dangerous structures intact.

### 9.1. Content Test Suite

| Category | Input/Condition | Expected Result |
|---|---|---|
| Valid markup | Paragraphs, emphasis, lists, blockquotes | Allowlisted structure is preserved and renders properly |
| Forbidden elements | Script, iframe, object, embed, form, style | Removed or handled per policy; produces no unintended behavior |
| Event handlers | `on...` attributes on elements | Attributes are stripped |
| URL schemes | Executable schemes, malformed URLs, URLs with credentials | Out-of-policy URLs are not retained |
| URL hosts | Disallowed hosts or unexpected redirects | Rejected or handled per navigation policy |
| Malformed HTML | Improperly nested tags, comments, entities, duplicate attributes | Resulting DOM still conforms to the allowlist |
| Namespaces | SVG/MathML when unsupported | No out-of-policy nodes/attributes created |
| DOM clobbering | ID/name matching application identifiers | Does not affect how the application accesses the DOM |
| Post-sanitization mutation | String concatenation or attribute replacement after sanitization | Tests detect the change and require re-sanitization |
| Stored content | HTML read from database/CMS/cache | Always passes through the current policy before rendering |
| Resource loading | Image/font/frame URLs outside the allowlist | No unexpected requests are issued |
| Resource exhaustion | Oversized or deeply nested HTML | Bounded or safely rejected |

### 9.2. Browser Integration Testing

For each fragment:

1. Sanitize using the exact production policy.
2. Render into the exact HTML fragment sink.
3. Read the DOM tree after browser parsing.
4. Verify the remaining tags and attributes belong to the allowlist.
5. Verify parsed URLs and ensure no out-of-policy schemes/hosts exist.
6. Monitor console messages, DOM mutations, and network requests.
7. Run across browser engines/versions in the support matrix.

Specifically test parser edge cases and mutation XSS: browsers may normalize or repair malformed markup differently than processing code expects. Use the sanitizer's own test suite and add regression cases from past bugs.

### 9.3. Policy Change Control

When modifying the allowlist or upgrading the sanitizer:

- Review configuration diffs as security changes.
- Re-run the entire legacy rich text corpus and XSS test suite.
- Compare before/after DOM output to catch lost allowed markup or retained dangerous content.
- Determine whether stored data needs re-sanitization.
- Monitor rendering errors and unexpected resource requests after deployment.

## 10. Common Implementation Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Rendering raw HTML from the editor | XSS via malicious elements, attributes, or URLs | Sanitize with a parser and allowlist before rendering |
| Using regex to strip tags | Misses parser edge cases and event handlers | Use a maintained HTML sanitizer |
| Overly broad allowlist | Expands XSS, resource loading, and DOM manipulation surface | Allow only markup the product needs |
| Allowing arbitrary `style`/SVG/iframe | Introduces complex grammar and behavior beyond the basic policy | Remove or design dedicated policies/isolation |
| Checking only for `script` tags | Misses event handlers and dangerous URLs | Check tags, attributes, URIs, and namespaces |
| Trusting HTML from database/CMS | Stored content can still originate from users | Sanitize at the render boundary or store policy-versioned copies |
| Concatenating strings after sanitization | Final output contains unchecked content | Construct fragments structurally or re-sanitize the whole fragment |
| Using an HTML sanitizer for JavaScript/URLs | Wrong context; fails to prevent injection in other parsers | Use context-appropriate serializers/encoders/validators |
| Failing to update the sanitizer | Known bugs continue affecting legacy content | Track advisories, update, and run regression tests |

## 11. Implementation Checklist

- [ ] Clearly identified which fields are text and which genuinely require rich HTML.
- [ ] Plain text uses `textContent` or template autoescaping.
- [ ] Rich HTML is parsed and sanitized using a maintained library.
- [ ] The allowlist contains only elements and attributes needed by the product.
- [ ] Event handlers, embedded elements, and arbitrary CSS are stripped unless a dedicated policy exists.
- [ ] URLs are validated with a parser and scheme/host allowlists as required.
- [ ] Regex is not used to sanitize HTML.
- [ ] Sanitizer output goes only into an appropriate HTML fragment sink.
- [ ] Content is not concatenated, decoded, or transformed after sanitization without reprocessing.
- [ ] Raw content from databases/CMS/caches is still treated as untrusted.
- [ ] Policy versioning and a re-sanitization plan exist for library or allowlist changes.
- [ ] Uploads/media use separate file-inspection pipelines and origin/resource policies.
- [ ] CSP, Trusted Types, and origin isolation are used as defense-in-depth layers where appropriate.
- [ ] Tests cover malformed HTML, event handlers, dangerous URLs, mutation XSS, and resource loading.
- [ ] Logs do not contain full rich text or unnecessary sensitive data.

Sanitizing rich text before rendering is mandatory whenever a product wants the browser to interpret an HTML subset supplied by untrusted sources. Use a parser-based sanitizer, keep a minimal need-driven allowlist, validate URLs and attributes, confine output to the proper HTML fragment sink, and manage the policy lifecycle. For plain text, continue using text sinks and autoescaping. This separation lets the application support formatted content while keeping XSS, resource loading, and unintended DOM changes under control.
