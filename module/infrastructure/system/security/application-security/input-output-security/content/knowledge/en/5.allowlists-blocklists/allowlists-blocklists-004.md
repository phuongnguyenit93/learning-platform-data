# Do Not Use Regex Blocklists to Prevent All XSS

This lesson belongs to the `SECURITY_APPLICATION_SECURITY_INPUT_OUTPUT_SECURITY` scope, in the **Allowlists and Blocklists** chapter. This scope covers designing controls for untrusted data entering and leaving an application, distinguishing input validation, canonicalization, sanitization, and output encoding across HTML, JavaScript, URL, or JSON contexts. Those controls help prevent injection and XSS, handle dangerous files, and limit data leakage through logs, APIs, and shells.

**XSS safety cannot be guaranteed by searching for and stripping a list of suspicious strings using regex.** XSS occurs when untrusted data is interpreted by a browser as markup, attributes, URLs, or executable code. Browsers parse HTML with complex grammars and error-recovery rules; data may also pass through multiple decoding, normalization, and string-concatenation steps before reaching the browser. A regex blocklist typically has no knowledge of the context where data resides, how downstream parsers will interpret it, or whether another layer transforms the content after the filter runs.

A blocklist can still be useful for detecting suspicious patterns, generating alerts, or enforcing narrow product policies. It is not a sufficiently trustworthy security boundary to replace output encoding, safe DOM APIs, or parser-based HTML sanitization.

## 1. XSS occurs when data becomes syntax

Cross-site scripting (XSS) is a class of vulnerabilities in which attacker-controlled content is processed by a browser as active content within the application's origin. The impact depends on the page's privileges and the user's session; code running inside the page can read or manipulate data accessible to the page, perform actions on the user's behalf, or render spoofed interfaces.

Three forms are commonly distinguished by where data flows:

- **Reflected XSS:** data in a request is immediately echoed in the response page, such as a search query inserted into HTML without context-appropriate handling.
- **Stored XSS:** data is persisted and later displayed to other users, such as profile content, comments, or filenames rendered subsequently.
- **DOM-based XSS:** client-side JavaScript reads data from a source such as a URL fragment, query string, storage, or message and passes it into a dangerous DOM sink.

The common thread is an untrusted data source reaching a sink capable of interpreting data as structure or code. A blocklist checking input only at one endpoint can miss stored data displayed on another screen, data arriving from third-party APIs, or data processed client-side after the response loads.

## 2. Why regex blocklists cannot cover every interpretation

Regex operates on character strings according to a preprogrammed pattern. HTML, URLs, and JavaScript, by contrast, have their own grammars, escaping rules, parsing logic, and recovery behaviors. When an application uses regex to strip keywords such as script element names, event attributes, or suspicious URL schemes, it is attempting to infer the behavior of multiple parsers using string matching.

Key limitations include:

### Context unawareness

The same character can be ordinary text in an HTML text node, a syntax delimiter inside an attribute, or part of a JavaScript string. A string banned in all locations might be legitimate content when users discuss HTML. Conversely, a string containing no banned keywords can still be dangerous if placed into an inappropriate execution context.

For example, data placed into HTML text content requires HTML text encoding. Data placed into a URL requires parsing and checking the scheme and host against policy. Data interpolated into JavaScript requires a completely different handling strategy. Regex does not inherently know where the application will place the value.

### Parsers accept multiple representations and spellings

Browsers can recognize syntax after entity decoding, case folding, attribute parsing, URL normalization, or malformed markup recovery. Data can also be represented using Unicode or various encodings. A filter running before decoding can see a different string than the parser running afterward.

Processing order also matters. If a gateway, middleware, and application decode or normalize multiple times, each layer can observe a different representation. A regex placed before canonicalization may inspect a value that is not the final value the browser receives. You must clearly define the authoritative parsing and decoding layer, then apply checks on the canonicalized representation.

### HTML has nested structure and parser error recovery

HTML is not a format that can be thoroughly checked by searching for a few substrings. Browsers build the DOM from tokens and parser states, handling nested elements, attributes, comments, namespaces, and malformed markup. When a custom sanitizer or filter parses differently from a browser, the final outcome may differ from the structure the filter predicted.

Some mutation XSS flaws emerge when sanitized HTML is modified, reparsed, or inserted into a different DOM location, causing the structure to change. This demonstrates that controls must rely on parsers and usage context, not merely on pre-render text.

### Data can arrive from multiple sources and at different times

A blocklist on an input form does not control data already in the database, imported data, webhooks, third-party APIs, filenames, or data saved from older application versions. A string safe at storage time can become dangerous when a new screen renders it into an attribute or script. Therefore, output encoding must be applied at the point of output, even when data was validated upon entry.

### Blocklists suffer from both false positives and false negatives

If the blocklist is too broad, users cannot submit valid content such as HTML code examples, product names, or technical prose. If the blocklist is too narrow, it misses alternative interpretations, other parsers, or unanticipated contexts. Adding more keywords only makes the list longer; it does not turn regex into an HTML, URL, or JavaScript parser.

### An example of flawed design

The following snippet merely illustrates a common naive blocklist:

```js
function rejectSuspiciousText(value) {
  const blocked = /<script|on\w+\s*=|javascript\s*:/i;
  if (blocked.test(value)) {
    throw new Error("Content not accepted");
  }
  return value;
}

// Still a dangerous design if the value is interpolated into HTML:
resultElement.innerHTML = `<p>${rejectSuspiciousText(userInput)}</p>`;
```

The issue is not just that the expression above might miss a particular spelling. The design flaw lies in the application still passing untrusted data into `innerHTML` after checking only a few substrings. Regex does not prove the resulting string is safe HTML and cannot guarantee how the browser's parser will interpret it.

If the goal is to display plain text, use `textContent`. If the goal is to support formatted HTML, use a dedicated HTML sanitizer with an allowlist. Those two choices solve two distinct needs.

## 3. Choosing the right control: validation, canonicalization, sanitization, and encoding

| Control | Purpose | Role in XSS prevention |
|---|---|---|
| Input validation | Check type, value range, length, and business rules | Rejects non-contract data; does not prove a string is safe to render |
| Canonicalization | Convert data to a canonical form before comparison or checking | Reduces ambiguity from encoding and multiple representations; does not remove dangerous syntax on its own |
| Sanitization | Parse structured content and keep only policy-permitted parts | Appropriate when the product needs to permit a subset of HTML |
| Output encoding | Convert characters into data according to the target parser context | Prevents data from being interpreted as syntax when rendered into HTML or corresponding contexts |

These measures complement one another. Validation does not replace encoding; canonicalization does not replace sanitization; an HTML sanitizer does not make data safe for JavaScript or shell contexts. Identify the final sink and choose the corresponding control.

## 4. Handling by browser context

### HTML text: use textContent or auto-escaping templates

When you only need to display user-entered text, let the browser create a text node rather than parsing the string as markup:

```js
const message = document.querySelector("#message");
message.textContent = userSuppliedMessage;
```

With server-side templates, keep default auto-escaping enabled and avoid “raw HTML” syntax for untrusted data. HTML text encoding must occur at render time. There is no need to strip quotes, angle brackets, or special characters from valid text merely so it can be displayed.

### HTML attributes: use fixed attributes and position-appropriate encoding

When placing data into an HTML attribute, use a template engine with contextual auto-escaping or appropriate DOM APIs. Attribute names must be controlled by the application; never construct attribute names from input. Avoid placing data into event-handler attributes such as `onclick`, `onerror`, or other executable locations.

For example, when labeling an element, use fixed DOM properties/attributes:

```js
const item = document.createElement("span");
item.setAttribute("title", userSuppliedTitle);
item.textContent = userSuppliedTitle;
container.append(item);
```

Do not concatenate data into markup strings and assign them to `innerHTML`. When using attributes that accept URLs such as `href` or `src`, HTML attribute encoding alone is insufficient: parse the URL and verify its scheme and destination against policy before assignment.

### URLs: parse structure and allowlist schemes

A URL is structured data consisting of scheme, authority, path, query, and fragment. Do not merely search for a string such as `javascript:` with regex and treat the rest as safe. Parse the URL using standard APIs, determine whether it is relative or absolute, and verify the scheme and origin/host per product requirements.

```js
function setSafeLink(anchor, candidate) {
  if (typeof candidate !== "string" || candidate.length > 2048) {
    throw new Error("Invalid URL");
  }

  const base = new URL(window.location.origin);
  const target = new URL(candidate, base);
  const allowedProtocols = new Set(["https:", "http:"]);

  if (!allowedProtocols.has(target.protocol)) {
    throw new Error("URL scheme not allowed");
  }

  // If the product only permits internal navigation, verify the origin.
  if (target.origin !== base.origin) {
    throw new Error("Only same-origin URLs are allowed");
  }

  anchor.href = target.toString();
}
```

The scheme allowlist in the example must be tuned to business rules; some features should allow only `https:`. If the product allows external links, still validate the scheme, optionally check the hostname, and enforce a clear navigation policy. Never use regex to write a custom URL parser. For URLs embedded into HTML strings, attribute-context encoding is still required after URL policy checks.

### JavaScript: avoid interpolating data into source code

Do not concatenate user data into script blocks, expressions, variable names, or inline event attributes. A simpler and safer pattern is to fetch data via a JSON API and handle it as values:

```js
const response = await fetch("/api/profile");
if (!response.ok) {
  throw new Error("Failed to load profile");
}

const profile = await response.json();
document.querySelector("#display-name").textContent = profile.displayName;
```

`JSON.stringify()` produces valid JSON, but it is not a universal solution for embedding data inside `<script>` tags. The HTML parser processes script content according to its own rules; a string can affect HTML element boundaries before the JavaScript parser ever processes the JSON. Avoid embedding untrusted data in inline scripts. If architecture mandates embedding, use a serializer specifically designed and tested for the HTML-script context.

### CSS and special contexts

Do not interpolate untrusted data into CSS, CSS property names, expressions, or inline styles. Use fixed classes defined by the application and assign values through typed APIs. If values such as colors must be accepted, validate against a format allowlist or product-supported value set before use.

SVG, MathML, templates, scripts, styles, and URL attributes each have distinct rules. Do not assume a string safe in HTML text is also safe when placed in these contexts. Avoid supporting active markup types when the feature does not require them.

### JSON: serialize properly, then handle safely on the client

APIs should use the framework's JSON serializer and set `Content-Type: application/json; charset=utf-8`. Never construct JSON via string concatenation. JSON serialization preserves data structure, yet does not make every string field safe in the DOM. Clients must still use `textContent`, DOM APIs, or auto-escaping templates when rendering those fields.

Never return full internal records automatically. Define response schemas/DTOs with an explicit allowlist of fields, check field-level read permissions, and strip tokens, passwords, internal keys, or unnecessary personal data.

## 5. When rich text is needed: use a parser-based HTML sanitizer

Some products need to allow users to format content using headings, paragraphs, lists, links, or bold text. In those cases, rendering everything via `textContent` may not meet requirements. The right approach is to use a maintained HTML sanitizer library that parses content into a structural tree and applies an allowlist of tags, attributes, and URL protocols.

A sanitizer policy should specify:

- Allowed tag set, such as only necessary text-formatting tags like `p`, `strong`, `em`, `ul`, `ol`, and `li`.
- Allowed attribute set per tag; strip event attributes and unnecessary attributes.
- Allowed URL schemes in `href` and `src`; reject executable or out-of-policy schemes.
- Handling of SVG, MathML, styles, namespaces, malformed content, and nested elements.
- Library version, update schedule, and a regression test suite for previously discovered cases.

Example using DOMPurify:

```js
const cleanHtml = DOMPurify.sanitize(untrustedRichText, {
  ALLOWED_TAGS: ["p", "strong", "em", "ul", "ol", "li", "a"],
  ALLOWED_ATTR: ["href", "title"]
});

contentElement.innerHTML = cleanHtml;
```

This is a minimal policy example for a specific rich-text requirement. Production configurations must be reviewed against the library version and product requirements; ensure URL policies are enforced on links. Use the output only in the HTML context supported by the sanitizer.

Do not arbitrarily modify or concatenate strings onto sanitized output. Altering markup after sanitization can introduce structures the sanitizer never checked. If content must be transformed, do so via safe DOM APIs or re-sanitize the entire final result with the appropriate library.

Sanitization is not universal output encoding. Do not use sanitized HTML strings as JavaScript, CSS, URLs, SQL, or shell commands. For content that only needs display, prefer plain text and `textContent` because it exposes a smaller processing surface.

## 6. Defense in depth for XSS

### Controlling data sources

Identify whether data comes from forms, query strings, fragments, cookies, storage, webhooks, databases, third-party APIs, or uploaded files. Never mark data as trusted merely because it was stored in the database or passed through the frontend. Validate type, length, value domain, and business rules on the server. Canonicalize under one authoritative rule and avoid repeated decoding.

Validation ensures data conforms to the contract and reduces processing surface. For example, a status field accepts only an allowlisted value; a color field accepts only a product-supported format; a URL field is parsed and scheme-checked. However, business-valid values still require output encoding at the sink.

### Controlling sinks and DOM flows

Inventory sinks capable of interpreting data: `innerHTML`, `outerHTML`, `insertAdjacentHTML`, `document.write`, `eval`, `Function`, `setTimeout` with strings, inline event attributes, and similar APIs. Audit every data flow reaching these sinks. Prefer replacing them with `textContent`, `createElement`, `setAttribute` for fixed attributes, or appropriately typed APIs.

In frontend frameworks, retain default auto-escaping. Audit APIs that bypass escaping or render raw HTML; permit them to receive only content processed by a context-appropriate sanitizer under a clear policy.

### Content Security Policy (CSP)

CSP helps limit impact when an injection flaw still exists by restricting script sources and how scripts load/execute. A modern policy typically favors nonces or hashes for allowed scripts, restricts `object-src`, controls `base-uri`, and avoids permitting unnecessary inline scripts. CSP is a supplementary defense layer; it does not replace encoding, sanitization, or fixing dangerous sinks.

Example policy skeleton to be tailored and tested per application:

```http
Content-Security-Policy: default-src 'self'; script-src 'self' 'nonce-{per-response-value}'; object-src 'none'; base-uri 'self'; frame-ancestors 'none'
```

Nonces must be randomly generated per response, attached properly to legitimate scripts, and never reused as static values. Do not copy this example verbatim into production without reviewing actual resources, scripts, styles, frames, and integration requirements.

### Trusted Types

In supporting browsers, Trusted Types can enforce that sensitive DOM sinks accept only typed objects created through controlled policies rather than arbitrary strings. This helps detect or block many unsafe string assignments into HTML/Script sinks. Policies must use reliable sanitizers; do not create a pass-through policy solely to wrap every string into a trusted type without validation.

### Logs, APIs, and file uploads

Do not log full user data, tokens, or sensitive content. Use structured logs, length limits, and control-character handling to avoid log injection. For APIs, return only permitted fields and serialize with a JSON serializer. For file uploads, check extensions against an allowlist, verify MIME and content signatures as supplementary signals; analyze with an appropriate parser, enforce resource limits, rename for server-side storage, and never serve uploaded HTML/SVG directly from the application origin as trusted content.

## 7. Testing for XSS without relying on keyword lists

Tests should trace sources, sinks, and target contexts rather than just sending a bundle of strings containing forbidden keywords. For each flow, verify that data renders as text or permitted structure and does not alter the DOM outside policy.

Essential test categories include:

- **HTML text:** content with special characters renders literally; the DOM spawns no unexpected elements.
- **HTML attribute:** data cannot break out of quoted attributes, create new attributes, or be assigned into event attributes.
- **URL:** malformed URLs, disallowed schemes, non-allowlisted hosts, and relative URLs are handled per policy.
- **JavaScript/JSON:** data is loaded as JSON values; never interpolated into source code or able to alter script structure.
- **Rich text:** only allowlisted tags, attributes, and schemes survive sanitization; results are verified in a real browser.
- **DOM-based:** trace data from query, fragment, storage, and messages to DOM sinks; confirm dangerous string sinks are eliminated or guarded.
- **Stored/reflected:** test both write paths and all screens, APIs, or emails/templates that may later display the data.
- **Regression:** retain previously failing cases and retest after updating browsers, frameworks, template engines, or sanitizers.

A useful review checklist:

1. What are the untrusted data sources? Is there legacy data or data from third-party systems?
2. Where is data parsed and canonicalized? Is there repeated decoding or disagreement across parsers?
3. Is the final sink HTML text, attribute, URL, JavaScript, CSS, or JSON?
4. Can the sink be replaced with `textContent`, DOM APIs, or auto-escaping templates?
5. If rich HTML is required, does the sanitizer have an explicit allowlist and stay up to date?
6. Does any operation modify HTML after sanitization?
7. Are URLs parsed and verified for scheme/origin per policy?
8. Are CSP and Trusted Types applied appropriately as supplementary layers?
9. Do APIs, logs, and uploads avoid leaking data or introducing additional XSS sinks?
10. Do tests run along integrated paths and across supported browsers?

## 8. Common mistakes and remediations

| Mistake | Why it is unsafe | Proper remediation |
|---|---|---|
| Blocking keywords with regex then assigning `innerHTML` | Regex does not model the HTML parser or target context | Use `textContent`; for rich text, use an HTML sanitizer |
| Stripping all `<`, `>`, and quotes | Corrupts valid data and does not protect every sink | Keep valid data intact and encode per context on output |
| Validating only on input forms | Data can arrive from APIs, databases, imports, or other clients | Server-side validation and output encoding at every sink |
| Using HTML escaping for URLs or JavaScript | Escaping rules differ across parsers | Parse URLs, avoid inline JS, use context-appropriate serializers/encoders |
| Trusting `JSON.stringify()` when embedding directly into scripts | The HTML parser still enforces its own rules for script elements | Load JSON via API or use an HTML-script-safe serializer |
| Sanitizing then concatenating more HTML | Post-sanitization edits can reintroduce dangerous structures | Never edit sanitized strings; use DOM APIs or sanitize the final result |
| Allowing all URLs in `href` | URLs may use out-of-policy schemes or destinations | Parse URLs and allowlist scheme/origin/host |
| Treating CSP as a fix for XSS | CSP can reduce impact but does not fix dangerous data flows | Fix source-to-sink flows, encoding, and sanitization first; add CSP as reinforcement |

## Conclusion

Regex blocklists cannot replace understanding the parsers and contexts that data passes through. They do not prove a string is safe HTML, do not protect every data path, and can simultaneously block valid content while missing dangerous interpretations. Validate against the contract, canonicalize consistently, use `textContent` or auto-escaping templates for text, parse and check URLs against allowlists, avoid interpolating data into JavaScript, and use parser-based HTML sanitizers when rich text is genuinely needed. CSP and Trusted Types add protective layers; tests must trace complete flows from source to sink. The goal is to ensure data is always treated as data in the right context, rather than hoping a list of forbidden strings can anticipate every way a browser interprets input.
