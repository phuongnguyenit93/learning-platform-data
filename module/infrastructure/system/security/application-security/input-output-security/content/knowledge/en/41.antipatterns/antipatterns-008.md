# Relying on Framework Auto-Escaping While Using Raw APIs Carelessly

In the SECURITY_APPLICATION_SECURITY_INPUT_OUTPUT_SECURITY module, framework auto-escaping is an important defense layer when placing data into HTML. However, this defense only works when data flows through the exact escaping mechanism and output context supported by the framework. A single raw API call, safe marker, or DOM sink can bypass that mechanism and turn untrusted data back into executable markup or code.

The anti-pattern emerges when a team assumes "the template engine already auto-escapes globally", and then calls raw APIs to fix display issues, render rich text, inject fragments, or reuse HTML strings. Examples include `th:utext`, the `safe` filter, `mark_safe`, `Html.Raw`, `dangerouslySetInnerHTML`, `v-html`, `bypassSecurityTrustHtml`, `innerHTML`, or homegrown wrappers named `SafeHtml`. The API names differ, yet the security question is identical: who verified that this data is safe, for which context, through what process, and does that guarantee still hold at the final sink?

The right design keeps untrusted data as text or structured data, applies context-appropriate output encoding at render time, and produces sanitized HTML only when the product genuinely needs to allow a restricted subset of markup. Raw APIs must be treated as controlled trust boundaries, not formatting conveniences.

## 1. What Does Auto-Escaping Protect?

Template engines typically escape data interpolated into HTML so the browser renders characters such as less-than, greater-than, ampersand, and quotes as text rather than interpreting them as markup. For instance, if a display name is a string containing an `img` tag and an event handler, properly escaped HTML body text displays that string literally as text without creating an image element.

Safe template example for HTML text:

```html
<p>Hello, {{ displayName }}</p>
```

If `displayName` is untrusted data and the template engine has auto-escaping enabled, special characters are encoded via the appropriate HTML mechanism. Data retains its text meaning for the user.

Auto-escaping is valuable because it spares developers from manually invoking encoding functions on every string. Yet it does not prove every string in the application is safe. Protection still depends on:

- The engine and version in use.
- Auto-escaping configuration for the template or file.
- The interpolation syntax chosen.
- The context into which data is placed.
- Filters or helpers that mark output as safe.
- Raw APIs or DOM sinks called after template rendering.
- How data is passed onward through components, JavaScript, URLs, or CSS.

Never infer from one auto-escaped template that all templates, fragments, email templates, admin previews, and client-side rendering are protected identically.

## 2. Auto-Escaping Is Not Encoding for Every Context

HTML contains multiple distinct contexts. A string escaped for display inside a text node is not automatically safe when placed into JavaScript, a URL, CSS, or an HTML attribute with special semantics.

| Context | Required control |
|---|---|
| HTML body text | HTML text encoding or text API |
| HTML attribute | Attribute encoding, quoted attributes, and attribute-type restrictions |
| URL in `href`/`src` | Parse URL, allowlist scheme/host as needed, encode each component |
| JavaScript | Avoid direct interpolation; use safe JSON serialization or DOM APIs |
| CSS | Do not concatenate input into CSS source; use fixed properties/values and allowlists |
| JSON response | Standard JSON serializer; client renders strings as text |
| Rich HTML | Allowlist-based sanitizer, followed by a narrow raw sink |
| HTTP header | Dedicated header API; reject CR/LF and control characters |

For example, HTML attribute escaping handles quotes inside an attribute value, yet it does not stop a dangerous URL such as a `javascript:` scheme if the application allows placing that URL into `href`. URLs must be parsed and checked against a scheme policy.

Likewise, HTML escaping is not JavaScript string escaping. Never place an HTML-escaped string into a script and consider it safe. Each context requires its own mechanism.

## 3. Raw APIs Break Auto-Escaping Guarantees

Raw APIs essentially tell the framework: "treat this value as already-safe markup" or "do not escape this value". If input originates from users, databases, upstream services, files, or a CMS without proper processing, an attacker can turn the string into HTML/JavaScript.

Common examples:

| Technology | Raw or bypass mechanism | Risk |
|---|---|---|
| Thymeleaf | `th:utext` | Renders content unescaped |
| Jinja | `safe` filter, `Markup` constructor | Marks string as safe |
| Django | `mark_safe`, `safe` filter | Disables auto-escaping |
| ASP.NET Razor | `Html.Raw` | Outputs raw HTML |
| React | `dangerouslySetInnerHTML` | Assigns HTML into the DOM |
| Vue | `v-html` | Renders HTML string |
| Angular | `bypassSecurityTrustHtml` | Bypasses framework sanitizer |
| Browser DOM | `innerHTML`, `insertAdjacentHTML` | Parses string as markup |

Not all of these APIs share identical semantics, and frameworks may add extra safeguards. Nevertheless, encountering "raw" or "bypass" in code review is a signal to trace the data source, sanitizer, and context. Never cite a framework's name as proof that a raw API is safe.

## 4. Example: Safe Auto-Escape vs. Dangerous Raw Interpolation

In Thymeleaf, `th:text` escapes content to display text; `th:utext` renders content unescaped.

Safe for text:

```html
<p th:text="*{displayName}">Display Name</p>
```

Risky if `comment.body` is user data:

```html
<p th:utext="*{comment.body}">Comment Body</p>
```

If the comment contains malicious markup, the browser can parse and execute unintended behavior. The fact that the comment was stored in a database does not make it trustworthy. An attacker can store a payload once and trigger stored XSS for every viewer.

In Jinja, regular display expressions are auto-escaped when autoescape is properly configured; adding the `safe` filter alters that contract. In Razor, standard display expressions and `Html.Raw` carry different semantics. In React, value interpolation creates text nodes, whereas `dangerouslySetInnerHTML` parses HTML. Reviewers must understand the exact path of each engine.

## 5. Data Sources Do Not Become Trusted When Stored

A common cognitive error is treating only request data as untrusted while marking database or CMS data as safe. Data may have been created by users, importers, admins, partners, crawlers, or legacy systems. A database stores values, not proof that values were properly encoded for every context.

Sources that must be treated as untrusted until covered by specific contracts and controls:

- Forms, query parameters, headers, cookies, and JSON requests.
- Comments, display names, product descriptions, profiles, and CMS content.
- Filenames, document metadata, OCR text, and extracted text.
- Webhooks, partner APIs, and upstream responses.
- Logs, error messages, and observability data.
- Content entered by admins or moderators if accounts could be compromised.
- Data imported from CSVs, spreadsheets, or legacy databases.

If data was once sanitized for an editor preview, that does not prove it is safe in an email template, JavaScript, a URL, or another page using a raw API. Trust decisions must be tied to a specific representation and context.

## 6. Do Not Store HTML-Encoded Strings for Reuse

Storing HTML-encoded data frequently causes double encoding or misleads teams into assuming data is safe. For example, the name `A&B` gets saved as `A&amp;B`; when displayed in JSON or plain text, users see literal entities. If another place later decodes it to fix display, the string can revert to a form requiring escaping.

Store data representations in domain form, not a sink-encoded representation:

- Store display names as Unicode text per contract.
- When rendering HTML, encode for the HTML context.
- When returning JSON, use a JSON serializer.
- When building URLs, parse and encode each component.
- When logging, use structured logging and redaction.
- When rendering rich HTML, sanitize per policy and use a raw sink only where permitted.

Canonicalization, validation, sanitization, and output encoding solve distinct problems. Never use one encoded string to substitute for all four.

## 7. Sanitization Is Only for Products That Truly Need HTML

Some products allow users to format content with rich text: headings, lists, links, or images. In such cases, displaying everything as text fails requirements. The solution is an allowlist-based HTML sanitizer, not arbitrary raw interpolation.

A rich-text policy might allow only:

- Formatting elements such as `p`, `br`, `strong`, `em`, `ul`, `ol`, `li`.
- Headings up to an approved level.
- `a` with a narrow set of attributes and safe URL schemes.
- Essential attributes such as `title` with length limits.
- Disallowing `script`, event handlers, `form`, `iframe`, `object`, `embed`, or arbitrary `style`.

The allowlist must reflect product features. If images or links are unnecessary, do not enable them merely because the sanitizer supports them. Inspect namespaces, SVG, MathML, URI schemes, CSS, and the sanitizer's parser behavior.

Never write a sanitizer using regex or by stripping `<script>` tags. HTML is a language with a parser, entities, comments, malformed tags, namespaces, and multiple interpretations. Simple regexes routinely miss structures or create bypasses.

## 8. Allowlist Sanitizer Example

Maintained sanitizer libraries like DOMPurify can be used for browser-side HTML or appropriate server-side pipelines. Configuration must match the library version, threat model, and actual feature set.

Illustrative example configuring DOMPurify with a small tag/attribute set:

```javascript
const cleanHtml = DOMPurify.sanitize(untrustedHtml, {
  ALLOWED_TAGS: [
    "p", "br", "strong", "em", "ul", "ol", "li", "a"
  ],
  ALLOWED_ATTR: ["href", "title"],
  FORBID_TAGS: [
    "style", "script", "iframe", "object", "embed", "form"
  ],
  FORBID_ATTR: ["style"]
});

richTextContainer.innerHTML = cleanHtml;
```

This example solely illustrates the allowlist principle; verify the exact API and configuration for your deployed DOMPurify version. Do not bypass the default URI policy or add hooks allowing dangerous schemes. If external links are allowed, require `https` (and `http` if needed by the product), handle `target`/`rel` explicitly, and disallow `javascript`, `data`, or unneeded schemes.

The sanitizer must run at the boundary right before passing content to the raw HTML sink. If data is modified after sanitizing, concatenated with fragments, or entity-decoded, prior sanitization guarantees may no longer hold. Never turn a one-time sanitization into a "safe forever everywhere" label.

## 9. Sanitizers Do Not Replace Output Encoding

Sanitizers and output encoding have distinct objectives:

- **Sanitizer** strips or transforms disallowed HTML structures to produce policy-compliant rich HTML.
- **Output encoding** represents data safely for a specific context, such as HTML text or attributes.
- **Validation** checks that data satisfies grammar, types, ranges, and business rules.
- **Canonicalization** brings representations to standard form before comparison or policy enforcement.

If content only needs to display as text, no HTML sanitizer is needed; use text interpolation or `textContent`. If content is allowed to hold restricted HTML, sanitize per policy and use a specific raw sink. If sanitizer output is placed into a JavaScript string or URL, it remains unsafe for that context.

Never call an HTML sanitizer and use the output as CSS, JavaScript, SQL, or shell input. A sanitizer does not create a universally "safe everywhere" value.

## 10. Raw HTML and Client-Side DOM Sinks

On the client side, `innerHTML` and `insertAdjacentHTML` cause the browser to parse strings into the DOM. Using them with untrusted data can cause DOM XSS even if the server already escaped once in a different response.

For text content, use:

```javascript
const message = document.createElement("p");
message.textContent = untrustedMessage;
container.replaceChildren(message);
```

`textContent` creates a text node; the browser does not parse content as HTML. For attributes, prefer DOM APIs and properties with safe semantics, while still validating values. For instance, `setAttribute` with `href` does not automatically guarantee a safe URL scheme.

If rich HTML must be inserted, sanitize beforehand with a maintained and tightly configured library. Avoid:

```javascript
container.innerHTML = untrustedMessage;
container.insertAdjacentHTML("beforeend", untrustedMessage);
document.write(untrustedMessage);
```

Do not check only whether a string contains `<script>`. XSS can stem from event handlers, URL schemes, SVG, malformed markup, namespaces, attribute contexts, or browser parsing behavior.

## 11. URLs in HTML Need Separate Validation

A raw API may place a URL into `href` or `src` where template auto-escaping cannot provide complete protection. HTML attribute encoding handles attribute syntax; it does not determine whether the scheme is safe or the host is permitted.

For example, a `javascript:` URL can remain dangerous even when characters are properly encoded to fit inside an attribute. Parse with a URL API, check scheme/host as required, and only then render.

```javascript
function safeExternalLink(rawValue) {
  const url = new URL(rawValue, window.location.origin);

  if (url.protocol !== "https:" && url.protocol !== "http:") {
    throw new Error("Unsupported URL scheme");
  }

  return url.href;
}
```

If only a set of domains is allowed, compare `url.hostname` against an exact allowlist; never use `endsWith` on a domain name without boundaries because lookalike domains can slip through. For internal URLs, prefer route names or server-generated relative paths.

Never place raw URLs in `href`, redirects, `iframe src`, or `form action` simply because the template escapes attributes. Each URL sink requires an explicit policy, and some sinks must completely forbid user-controlled data.

## 12. JavaScript and JSON Must Not Be Concatenated Manually

Never insert untrusted data directly into script source:

```html
<script>
  const userName = "DATA_FROM_TEMPLATE";
</script>
```

Even if the template has HTML auto-escaping, the JavaScript context has separate parsing rules. Use a safe JSON serializer to produce data payloads, or better yet, pass data via a JSON API and process it as data on the client.

For example, a JSON response:

```json
{
  "displayName": "<data string>"
}
```

The client parses JSON and renders `displayName` using `textContent`. A JSON serializer protects JSON grammar; it does not make strings HTML-safe. Never assign JSON fields into `innerHTML`.

Avoid inline scripts when unnecessary. If state bootstrapping is unavoidable, use framework-supported serialization for script context alongside CSP nonces/hashes per policy, and never concatenate strings manually. Never call `JSON.stringify` and embed the output arbitrarily into HTML/JavaScript without checking escaping and the exact context.

## 13. CSS and Style APIs Also Have Trust Boundaries

Never pass untrusted data into CSS source or raw style blocks. A value that appears to be just a color can introduce other syntax if concatenated into a broader CSS string.

Instead of:

```html
<div style="color: USER_VALUE">Content</div>
```

Parse the field into a value with a narrow grammar, such as an approved color enum, or use fixed CSS classes:

```javascript
const allowedThemes = new Set(["blue", "green", "gray"]);
const theme = allowedThemes.has(requestedTheme)
  ? requestedTheme
  : "gray";

element.classList.add("theme-" + theme);
```

Do not let clients submit arbitrary CSS declarations, selectors, `url(...)`, or style fragments. If the product includes a theming/custom styling feature, use a dedicated parser and allowlist along with browser tests; never rely on HTML auto-escaping.

## 14. Framework Safe Markers Are Not Security Proof

Several frameworks allow marking a string as safe or trusted. Such markers are usually just metadata telling the template engine to skip escaping. They do not sanitize content on their own and do not prove the data source is trustworthy.

Conceptual examples:

- Jinja `Markup(value)` or `safe` filter.
- Django `mark_safe(value)` or `safe` filter.
- Razor `IHtmlContent`/`Html.Raw`.
- Angular `SafeHtml` and `bypassSecurityTrustHtml`.
- Internal wrappers named `TrustedHtml`, `SafeMarkup`, or `SanitizedString`.

These wrappers can be useful if constructed inside a narrow module right after a sanitizer with a clear policy. However, if any controller can invoke the constructor or cast an arbitrary string into `SafeHtml`, the type creates only an illusion of safety.

When using trusted types:

1. Restrict who can invoke constructors/factories.
2. Factories accept untrusted input and run a configured sanitizer.
3. Sanitizer policy/version must be managed and tested.
4. Types represent only one specific context, such as `SanitizedHtmlFragment`.
5. Never convert that type into a JavaScript, URL, CSS, or SQL safe type.
6. Never allow direct deserialization of trusted types from requests or databases.
7. Review every site creating and consuming the type.

Type names should describe the exact guarantee, such as `SanitizedRichTextHtml`, rather than vague names like `SafeString`.

## 15. Angular and Bypass APIs

Angular provides context-aware sanitization for certain bindings. The `bypassSecurityTrustHtml` API declares to the framework that the application takes responsibility for ensuring the value is safe. Calling this API on user or CMS data without sanitizing is a bypass.

Never use `bypassSecurityTrustHtml` as a quick fix when Angular rejects a fragment. Determine whether the fragment genuinely needs HTML; if it is only text, bind text. If rich text is needed, sanitize under a reviewed policy and call the bypass API only inside a small adapter behind the sanitizer. Never bypass resource URL, script URL, or style contexts using one shared wrapper.

Different bypass APIs carry distinct trust semantics. Never convert `SafeHtml` to `SafeResourceUrl` or vice versa. Never store trusted wrappers in generic models and reuse them arbitrarily.

## 16. React, Vue, and Component Frameworks

UI frameworks normally escape text interpolation by default, whereas raw HTML directives take a separate path.

- React: expression interpolation renders text; `dangerouslySetInnerHTML` accepts HTML.
- Vue: interpolation renders text; `v-html` renders HTML.
- Angular: interpolation and property bindings apply context-aware sanitization; bypass APIs alter trust decisions.
- Server-side template engines: raw/unescaped output syntax varies by engine and configuration.

Never pass HTML from an API into a raw directive merely because the API belongs to the same system. If the backend returns `contentHtml`, the client still needs to know which source, sanitizer, and policy produced that field. Check framework versions, SSR/hydration behavior, and whether plugins/components invoke raw DOM sinks.

A rich-text component should accept a typed contract and be used only at the proper sink. Regular text components should not offer an optional `raw=true` prop for reuse convenience.

## 17. Markdown Renderers Can Also Produce Raw HTML

Markdown is often treated as text, yet many parsers support raw HTML blocks or inline HTML. If user-supplied Markdown is rendered to HTML, the pipeline requires explicit raw HTML configuration and sanitization.

Decisions needed:

- Is raw HTML allowed in Markdown?
- Are extensions such as embedded HTML, links/images, or custom directives enabled?
- Does the renderer sanitize output, or only parse Markdown?
- Does the sanitizer run after the final parse step or before?
- How are URL schemes, image sources, and `target` attributes constrained?
- Can plugins generate new HTML after the sanitizer runs?

A common pipeline parses Markdown with raw HTML disabled unless required by the product, then sanitizes the HTML output against an allowlist. If a renderer or plugin can inject markup after sanitization, reorder the pipeline so the sanitizer runs last right before the raw sink.

Never treat a Markdown parser as a sanitizer. Parsing Markdown syntax and cleaning HTML are separate responsibilities.

## 18. Content from CMS, Admins, and Third-Party Systems

Content authored by a CMS or admins can still contain XSS. A CMS often permits HTML input, plugins, or external imports; admin accounts can be compromised, or data may be synced from partners.

Define explicit trust levels:

| Source | Default trust level | Handling |
|---|---|---|
| User comments/profiles | Untrusted | Text output or rich-text sanitizer |
| Admin-authored HTML | Not automatically trusted | Editor workflow, sanitizer, and review |
| Partner HTML/content | Untrusted | Parse/validate contract and sanitize if needed |
| Server-owned template literals | Trusted code | Review changes like code |
| HTML from sanitizer factory | Trusted only within defined policy/context | Render only at permitted raw HTML sinks |

Never create an `isTrusted` flag in the database that any API can set. If a publishing workflow is needed, store moderation status separately; moderation does not replace sanitization.

## 19. Stored XSS, Reflected XSS, and DOM XSS

Raw APIs can introduce multiple forms of XSS:

- **Stored XSS:** an attacker saves a malicious comment/description; another page renders it with raw interpolation.
- **Reflected XSS:** a request parameter or error message is placed into a raw response/template.
- **DOM XSS:** the client reads data from a URL, API, storage, or `postMessage` and assigns it to `innerHTML`/raw components.
- **Mutation XSS:** content is transformed differently by the browser/parser between sanitization and DOM insertion; sanitizer/parser mismatches can create risk.

Do not search payloads solely for `<script>` tags. Tests must cover event handlers, malformed HTML, SVG/namespaces, URL schemes, quotes, entity encoding, and parser edge cases across supported browsers. Use a maintained, up-to-date sanitizer; never hand-roll filters based on a few known attack strings.

## 20. Content Security Policy and Trusted Types as Additional Layers

CSP can reduce out-of-policy script execution and restrict certain content sources. Trusted Types can help govern DOM XSS sinks like `innerHTML` by requiring values created from registered policies.

However, these layers do not replace output encoding or sanitizers:

- CSP does not make a raw HTML sink safe.
- CSP can be weakened by `unsafe-inline`, `unsafe-eval`, overly broad script sources, or nonce reuse bugs.
- Trusted Types protect only supported sinks/browsers and only when policies are configured properly.
- A Trusted Types policy that passes input through verbatim provides zero protection.
- Sanitizers still require allowlists and testing.

Deploy CSP in report-only mode first if impact assessment is needed, then enforce progressively. For Trusted Types, allow only policy factories backed by reviewed sanitizers; avoid default policies accepting arbitrary strings.

## 21. Governing Raw APIs in Architecture

Raw APIs should be concentrated in a few small, easily reviewed adapters/components. Business layers should not independently decide which strings are marked safe.

A clean design can consist of:

1. **Domain layer:** stores text and typed data; unaware of HTML rendering.
2. **Content policy layer:** when rich text exists, sanitizes under a specific policy/version.
3. **Presentation layer:** selects text interpolation or a raw rich-text component.
4. **Framework adapter:** the sole place invoking raw APIs, accepting `SanitizedRichTextHtml`.
5. **Browser:** renders under CSP/Trusted Types and appropriate security headers.

Do not leave `Html.Raw` calls in controllers or `innerHTML` calls scattered across components. Centralization simplifies source review, sanitizer upgrades, and call-site auditing.

Design-level factory example:

```typescript
type SanitizedRichTextHtml = {
  readonly value: string;
  readonly policyVersion: "rich-text-v3";
};

function sanitizeRichText(input: string): SanitizedRichTextHtml {
  const value = DOMPurify.sanitize(input, RICH_TEXT_POLICY);
  return {
    value,
    policyVersion: "rich-text-v3"
  };
}
```

This illustrates the contract; in a real application, never export constructors or type casts to unauthorized modules. Enforcing runtime types and API visibility depends on the language. Never treat TypeScript structural typing as a security boundary if code can construct arbitrary objects.

## 22. Review Process When Spotting a Raw API

When code review detects a raw API, do not merely ask "was it escaped?". Trace the entire flow:

1. Identify the exact sink: HTML body, attribute, URL, script, style, or DOM.
2. Identify the source: request, database, CMS, upstream, file, or server constant.
3. Check whether the source can be influenced by untrusted actors.
4. Identify which framework protection the raw API bypasses.
5. Locate the specific sanitizer/validator, version, and configuration if present.
6. Verify the sanitizer runs last right before the sink.
7. Verify output is not concatenated, decoded, or mutated after sanitizing.
8. Confirm URL schemes/hosts, attributes, and namespaces are restricted.
9. Treat CSP/Trusted Types as supplementary layers, not sole proof.
10. Require browser/integration tests demonstrating payloads render according to policy.

If you cannot prove a value is sanitized for that context, replace the raw API with text interpolation or `textContent`. If rich HTML is required, build a narrow sanitizer adapter with clear ownership.

## 23. Finding and Controlling Raw Sinks in the Codebase

Search for raw APIs to build a review inventory. Keywords vary by language and framework, for example:

| Group | Search keywords |
|---|---|
| Thymeleaf | `th:utext` |
| Jinja/Django | `safe`, `Markup(`, `mark_safe(` |
| Razor | `Html.Raw(`, `IHtmlContent` |
| React | `dangerouslySetInnerHTML` |
| Vue | `v-html` |
| Angular | `bypassSecurityTrust` |
| Browser DOM | `.innerHTML`, `insertAdjacentHTML`, `document.write` |
| Sanitizer/trusted wrappers | `DOMPurify.sanitize`, `SafeHtml`, `TrustedHTML` |

Search hits are not automatically vulnerabilities: they may be test fixtures, trusted static templates, or sanitized adapters. Conversely, searching these keywords alone will not find every DOM sink. Inspect data flows and wrapper helpers as well.

Assign an owner to each call site, documenting data sources and sanitizer policies. Use lint rules, code scanning, or custom static analysis to forbid raw APIs outside approved modules. Suppressions must include justification, reviewer sign-off, and matching tests.

## 24. Testing Auto-Escaping and Raw Bypasses

Tests should verify browser output rather than merely comparing HTML strings in unit tests. Browsers exhibit parser behaviors and actual DOM trees that differ from simple response string assertions.

### Testing Text Interpolation

- Payloads with less-than, greater-than, ampersands, quotes, and apostrophes display literally as text.
- No elements, event handlers, or script execution occur.
- Unicode, combining characters, and literal entities render accurately.
- Oversized values are bounded per policy.

### Testing Raw APIs and Sanitizers

- Raw sinks receive output exclusively from approved sanitizer factories.
- Tags, attributes, event handlers, and URI schemes outside the allowlist are stripped.
- SVG, MathML, malformed markup, and namespace edge cases are tested.
- Sanitizers cannot be disabled by other configs or `safe` helpers.
- No transformations/decoding/concatenation occur between sanitization and the sink.
- Sanitizer version updates rerun the full regression suite.

### Testing URLs, JavaScript, and CSS

- `javascript`, `data`, and disallowed schemes are rejected.
- Lookalike hosts and protocol-relative URLs are handled per policy.
- Data cannot break out of JavaScript strings or produce script source.
- CSS values accept only narrow enums/grammars; no arbitrary fragments.

### Testing Client-Side DOM

- API data renders via `textContent`/text interpolation.
- No `innerHTML` or raw directives receive unsanitized data.
- CSP and Trusted Types are enforced in supporting browsers.
- SSR/hydration does not turn safe text into raw HTML.

Use test payloads from maintained XSS test suites and run regression tests across supported browsers. Never test only a single `<script>` tag payload, as many XSS paths avoid `<script>` tags altogether.

## 25. Migrating Away from the Anti-pattern in Live Systems

When scattered raw APIs are discovered, remediate systematically to lower risk and avoid breaking features:

1. Inventory all raw sinks and document owner/context/source.
2. Classify each case: plain text, required rich text, server-owned markup, or dead code.
3. Replace plain-text cases with auto-escaped interpolation or DOM text APIs.
4. For rich text, define product allowlists and choose a maintained sanitizer.
5. Create narrow factories/types to produce sanitized HTML; confine raw sinks to adapters.
6. Remove `safe` markers and raw APIs from ordinary controllers/templates.
7. Add browser regression tests and static lint rules for raw APIs.
8. Roll out per route/component; monitor CSP reports and rendering errors.
9. Delete legacy helpers and update code review guidelines.
10. Document remaining exceptions with owner, justification, and review expiration.

Never replace every raw API with a broadly configured sanitizer before defining product requirements. An overly broad policy can still admit dangerous markup; an overly strict policy can break needed content. Pick the smallest allowlist satisfying requirements.

## 26. Common Design Mistakes

- Assuming auto-escaping enabled in one template means everywhere is auto-escaped.
- Calling a raw API to fix display bugs without tracing the data source.
- Marking database/CMS content as safe because it has been stored for a long time.
- Using an HTML-safe string in JavaScript, URLs, or CSS.
- Using an HTML sanitizer in place of URL validation or output encoding.
- Writing sanitizers with regex or stripping only `<script>` tags.
- Sanitizing then concatenating more HTML or decoding entities before rendering.
- Using `bypassSecurityTrustHtml`, `Html.Raw`, or `dangerouslySetInnerHTML` directly inside ordinary controllers/components.
- Letting callers construct `SafeHtml` via casts or public constructors.
- Allowing rich text with `style`, SVG, `iframe`, or unnecessary URL schemes.
- Rendering Markdown with raw HTML without a final-stage pipeline sanitizer.
- Assuming CSP or Trusted Types fixes every raw sink.
- Testing only response strings without inspecting DOM/browser behavior.
- Failing to re-review raw APIs when upgrading framework or sanitizer versions.

## 27. Implementation Checklist

- [ ] All untrusted data is treated as text/data until passing through an appropriate policy.
- [ ] Auto-escaping is enabled and verified for the actual engine, template, and version.
- [ ] Raw APIs are inventoried, assigned owners, and confined to reviewed adapters/components.
- [ ] Ordinary text uses escaped interpolation or DOM `textContent`.
- [ ] Rich HTML is permitted only when explicitly required by the product.
- [ ] Sanitizers use minimal, maintained allowlists with version tracking and regression tests.
- [ ] Sanitizers run last before raw HTML sinks; no subsequent decoding or appending.
- [ ] Safe/trusted wrappers are constructed only via controlled factories with context-specific names.
- [ ] URL schemes/hosts are validated separately; HTML attribute encoding does not replace URL policy.
- [ ] JavaScript data passes through proper JSON serialization or APIs, never direct interpolation.
- [ ] CSS accepts only narrow grammar values/enums; no input concatenation into CSS source.
- [ ] Markdown/CMS/upstream content has clear parsing and sanitization pipelines.
- [ ] CSP and Trusted Types are configured as defense-in-depth layers.
- [ ] Metrics/logs/errors/dashboards do not use raw HTML or unencoded messages.
- [ ] Static search/linting and code review detect new raw sinks.
- [ ] Browser/integration tests cover XSS, URL schemes, parser edge cases, and sanitizer upgrades.
- [ ] Remaining raw exceptions have owners, justifications, and review schedules.

Auto-escaping only protects data when it flows through the intended template mechanism and the right context. Raw APIs like `th:utext`, `safe` filters, `Html.Raw`, `dangerouslySetInnerHTML`, `v-html`, `bypassSecurityTrustHtml`, or `innerHTML` can bypass that protection. Use text output for ordinary content; permit rich HTML only through maintained allowlist sanitizers and narrow factories right before raw sinks. URLs, JavaScript, and CSS still require dedicated policies. Inventory raw sinks, verify data flows, and test actual DOM behavior so framework safeguards are never defeated by a convenient bypass call.
