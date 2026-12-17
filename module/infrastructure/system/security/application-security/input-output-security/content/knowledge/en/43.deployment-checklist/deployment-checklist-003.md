# HTML, JS, CSS, URL, JSON, and XML Checklist

Applications not only receive data but also emit it into multiple contexts: HTML pages, JavaScript state, CSS styles, URLs, JSON APIs, XML messages, logs, and templates. The exact same string can be harmless when displayed as text yet dangerous when interpreted as markup, script, CSS, or a URL. Therefore, output controls must begin by identifying the exact sink and grammar that the browser or consumer will parse.

A deployment checklist must verify three separate concerns. Validation checks whether data conforms to the contract and business rules. Canonicalization converts data into a standard representation before comparison or policy checks. Sanitization removes or transforms disallowed structures within a specific format. Output encoding represents data so that it remains data inside the target context. None of these operations completely replaces the others.

This lesson falls within the scope of controlling untrusted data entering and leaving an application. The content provides checklists for HTML, JavaScript, CSS, URL, JSON, and XML; guidance on choosing APIs and serializers; controls across responses, templates, browsers, and service consumers; and the evidence required before release.

## Expected Outcomes

After this lesson, developers and reviewers can:

- Identify the actual output context and sink for every piece of data.
- Distinguish validation, canonicalization, sanitization, and output encoding.
- Use HTML text/attribute encoding and sanitizers appropriately for each need.
- Avoid placing data into JavaScript source or dynamic code.
- Use CSS property/value allowlists instead of arbitrary CSS concatenation.
- Parse and validate URL schemes, hosts, ports, and redirects.
- Use standard JSON serializers and keep JSON separated from HTML/script contexts.
- Use XML serializers, fixed namespaces, and safe parsers.
- Verify response headers, logs, exports, messages, and browser rendering.
- Establish test evidence and go/no-go criteria for release.

## 1. Distinguish the Four Control Layers

| Layer | Question | Example |
|---|---|---|
| Validation | Does the value match the contract? | `quantity` is an integer in the range 1 to 100 |
| Canonicalization | Are there equivalent representations to normalize into one form? | Decode URL once, normalize identifiers per policy |
| Sanitization | Which structures are allowed to exist in this format? | Retain rich-text tags per an HTML allowlist |
| Output encoding | How to keep data as data in the sink? | Encode characters for HTML text or attribute context |

### 1.1 Validation Is Not Encoding

A string can be valid per business logic yet still require encoding when placed into HTML. For instance, a display name might contain quotes and less-than signs; that is legitimate data, but it must not be concatenated directly into HTML source.

Conversely, encoding does not prove a value is valid. A properly encoded URL can still use an unapproved scheme. A valid JSON string can still contain data that must not be shared.

### 1.2 Canonicalization Must Be Ordered

If a validator checks one representation while a sink or downstream layer uses another, data can bypass policy. Specify decoding and canonicalization at a defined boundary, reject malformed or ambiguous encodings, and then validate the canonical representation. Do not decode again in downstream layers.

### 1.3 Sanitization Is for Intentional Structure

Sanitizers are appropriate when the product intentionally permits a subset of structures, such as rich-text HTML. When only plain text needs to be displayed, use a text node or `textContent`. Never sanitize using hand-written regexes to handle HTML, CSS, or JavaScript grammars.

### 1.4 Output Encoding Depends on Context

There is no single encode function for all outputs. HTML text, HTML attributes, JavaScript strings, URL components, CSS values, JSON strings, and XML text have different rules. Do not reuse an encoder from one context for another.

## 2. Inventory Data Sources and Sinks

Before release, list the data crossing boundaries:

- Request bodies, queries, path parameters, and headers.
- Data stored in databases or caches.
- Message queues, webhooks, and event buses.
- File uploads, metadata, and filenames.
- Data from internal services or partners.
- CMS, rich-text editors, and template variables.
- Configurations modifiable by operators.
- Data from browser storage, URL fragments, or `postMessage`.

Document where data is used:

| Sink | Examples | Primary Control |
|---|---|---|
| HTML text | Article content, username | Text node or HTML text encoding |
| HTML attribute | `title`, `alt`, `data-*` | Attribute encoding or appropriate DOM API |
| HTML markup | Rich text, CMS content | Allowlist sanitizer, Trusted Types if supported |
| JavaScript | Script state, inline code | Avoid source concatenation; pass data via JSON-safe channels |
| CSS | Colors, sizes, classes | Property and value allowlists |
| URL | `href`, `src`, redirects, fetch targets | URL parser, scheme/host allowlist |
| JSON | API responses, message payloads | JSON serializer and response DTO |
| XML | Partner integrations, SOAP | XML serializer, namespace/schema |
| Log | Errors, audits, telemetry | Structured logging, redaction, control-character handling |

Each flow should record its source, decode step, validator, canonicalization, sanitizer/encoder, sink, owner, and tests. Data already stored in a database is not automatically trustworthy; it may originate from older app versions, imports, partners, or other users.

## 3. HTML Text and Attribute Checklist

### 3.1 HTML text

If the goal is displaying text, prefer APIs that create text nodes or `textContent`:

~~~js
const message = document.querySelector("#message");
message.textContent = untrustedText;
~~~

Checks:

- [ ] Text is rendered as a text node.
- [ ] Input containing less-than signs, greater-than signs, ampersands, and quotes does not create elements.
- [ ] No scripts, event handlers, or network requests are triggered.
- [ ] Do not use `innerHTML` solely to insert text.
- [ ] Template engine has auto-escaping enabled for HTML text.
- [ ] No helpers mark content as raw/safe without review.

### 3.2 HTML attribute

For attributes, use a template engine with context-aware escaping or appropriate DOM APIs:

~~~js
const link = document.createElement("a");
link.textContent = label;
link.setAttribute("title", title);
~~~

Checks:

- [ ] Value remains within the intended attribute.
- [ ] New attributes cannot be injected using quotes or whitespace.
- [ ] Data is not placed into event handler attributes such as `onclick`.
- [ ] `setAttribute` is not used to bypass URL validation for `href`/`src`.
- [ ] Sensitive attributes are restricted via an allowlist.
- [ ] Raw fragments are not inserted into HTML tags.

Some attributes have special semantics. `href`, `src`, `style`, `srcdoc`, and event handlers are not protected by attribute encoding alone. Validate URLs, CSS, or remove dangerous sinks accordingly.

### 3.3 HTML rich text

If the product requires rich text, define an allowlist of tags, attributes, and URL schemes. Use a actively maintained HTML sanitizer; never use regexes or manual string replacements.

- [ ] Only required tags are permitted.
- [ ] Only required attributes are permitted.
- [ ] Event handler attributes are stripped.
- [ ] URL schemes are controlled.
- [ ] SVG/MathML and namespaces are handled according to policy.
- [ ] Sanitizer version is kept updated and tested.
- [ ] Untrusted data is not modified or concatenated after sanitization.
- [ ] Trusted Types are enabled when supported by the browser and suitable for the application.
- [ ] No pass-through identity/default policies exist.

## 4. JavaScript Context Checklist

Data should never become JavaScript source code. Prefer external scripts, modules, and DOM APIs. Pass data through JSON APIs or framework state mechanisms instead of concatenating strings into inline scripts.

Safer example:

~~~js
const response = await fetch("/api/profile");
const profile = await response.json();
document.querySelector("#name").textContent = profile.displayName;
~~~

Checks:

- [ ] Do not use `eval` or `Function` with dynamic data.
- [ ] Do not pass strings to `setTimeout`/`setInterval`.
- [ ] Do not concatenate request data into inline scripts.
- [ ] Do not construct event handlers from strings.
- [ ] Do not place user data into script URLs.
- [ ] State is passed through the framework's official serializer/loader.
- [ ] If embedding JSON in HTML, use the framework's script-safe embedding mechanism.
- [ ] Test script-closing tags, quotes, backslashes, newlines, and Unicode separators.
- [ ] CSP `script-src` is tested in the browser.
- [ ] Nonces/hashes are generated and bound per response when used.

JSON serialization by itself does not protect a string when embedded inside a `<script>` element. JSON and JavaScript have related but non-identical grammar rules; a serializer or framework with a safe embedding mechanism is required.

## 5. CSS Context Checklist

Do not place raw input into CSS source, `style` attributes, or selectors. If the product allows users to choose colors, font sizes, or layouts, map choices to fixed values.

Example:

~~~ts
const colors = {
  blue: "#2457A7",
  green: "#237A45",
  gray: "#606770"
} as const;

function getThemeColor(value: string): string {
  if (!Object.hasOwn(colors, value)) {
    throw new Error("Unsupported color");
  }
  return colors[value as keyof typeof colors];
}
~~~

Checks:

- [ ] CSS property names are fixed by the application.
- [ ] CSS values come from an allowlist or a parser matching the required grammar.
- [ ] Raw input is never concatenated into style strings.
- [ ] Users cannot control selectors or stylesheet sources.
- [ ] URLs in CSS are governed by policy.
- [ ] Legacy dangerous syntax or `expression` constructs are disallowed.
- [ ] CSP `style-src` aligns with the architecture.
- [ ] Browser tests confirm expected computed styles and no unintended requests.

There is no generic CSS encoder that replaces property/value allowlists. An HTML sanitizer also does not automatically guarantee safe styles.

## 6. URL, `href`, `src`, and Redirect Checklist

URLs must be parsed using an appropriate URL parser, followed by validating scheme, host, port, and components according to the use case. Percent-encoding is a data representation, not a destination validation mechanism.

Example:

~~~js
function parseAllowedLink(raw) {
  const url = new URL(raw, window.location.origin);

  if (url.protocol !== "https:") {
    throw new TypeError("Unsupported URL scheme");
  }

  const allowedHosts = new Set([
    "docs.example.test",
    "support.example.test"
  ]);

  if (!allowedHosts.has(url.hostname)) {
    throw new TypeError("Unsupported destination");
  }

  return url;
}
~~~

Checks:

- [ ] URLs are parsed using standard APIs.
- [ ] Schemes are allowlisted; HTTPS is the default for external links.
- [ ] Hosts are matched exactly; avoid loose `contains`/`endsWith` checks.
- [ ] Ports are controlled where significant.
- [ ] Userinfo in URLs is rejected if unnecessary.
- [ ] Redirect targets are validated independently.
- [ ] `javascript:`, `data:`, and out-of-policy schemes are rejected.
- [ ] Protocol-relative URLs are handled per contract.
- [ ] IDN/punycode and trailing dots on hostnames are accounted for.
- [ ] URLs are component-encoded when constructing queries/paths.
- [ ] No double-decoding or validating prior to a different downstream decode.
- [ ] Links opening in a new tab use appropriate `rel` attributes such as `noopener` when needed.
- [ ] Download filenames do not contain paths or header control characters.

URL component encoding does not replace URL validation. A URL can be perfectly encoded and still point to an untrusted host or scheme.

## 7. JSON Checklist

Use the runtime's standard JSON serializer or an actively maintained library. Do not build JSON via string concatenation. Build allowlist-based DTOs to avoid directly serializing entities or internal objects.

Example:

~~~ts
const response = {
  id: user.publicId,
  displayName: user.displayName,
  avatarUrl: user.avatarUrl
};

const body = JSON.stringify(response);
~~~

Checks:

- [ ] JSON is produced via a serializer, never manual string concatenation.
- [ ] Response DTOs contain only required fields.
- [ ] Password hashes, tokens, internal notes, and internal metadata are excluded from DTOs.
- [ ] Unknown fields and nested objects are handled per schema.
- [ ] `undefined`, `null`, and missing fields have clear semantics.
- [ ] BigInts, large integers, decimals, and monetary values do not lose precision.
- [ ] Dates/times have consistent timezones and formats.
- [ ] `NaN`/`Infinity` and circular references have explicit handling.
- [ ] `Content-Type` is set appropriately to `application/json`.
- [ ] Charset/bytes are consistent, typically UTF-8.
- [ ] JSON is not concatenated into HTML/JavaScript sinks without subsequent context-appropriate handling.
- [ ] API errors do not return stack traces, paths, SQL, or dependency versions.
- [ ] Response size and nesting depth are bounded.

A JSON serializer only protects JSON grammar. It does not automatically sanitize HTML, validate URLs, authorize fields, or prevent consumers from using the data in the wrong context.

## 8. XML Checklist

Use a maintained XML builder/serializer. Do not concatenate data into XML strings. Element names, attribute names, and namespaces should be controlled by the application; input should only enter text/attribute values via the serializer's API.

Checks:

- [ ] XML is created with a builder/serializer, not string concatenation.
- [ ] Element names, attribute names, and namespaces are fixed or allowlisted.
- [ ] Text and attributes are escaped by the serializer.
- [ ] XML declaration matches actual byte encoding.
- [ ] `Content-Type` and `charset` match the contract.
- [ ] XSD or schema contracts are validated where required.
- [ ] Unchecked raw XML fragments are never inserted.
- [ ] Consumer parsers disable DTD/external entities if unnecessary.
- [ ] XXE and external resource loading are tested on the receiving side.
- [ ] Namespaces, duplicate elements, and malformed XML have explicit handling.
- [ ] Payload size, nesting, and entity expansion are bounded.
- [ ] Paths or exception details from XML parsers are not returned to callers.

An XML serializer handles output syntax but does not enforce schemas or business rules. Parser configuration on the consumer side is a separate security requirement.

## 9. Canonicalization and Validation at Input Boundaries

Before data is used or emitted as output, establish its canonical representation:

- Decode transport encoding exactly once.
- Reject invalid encodings and ambiguous inputs.
- Normalize Unicode only when required by field policy.
- Parse URLs/paths using appropriate APIs.
- Validate after canonicalization.
- Use the exact validated value across downstream layers.
- Do not re-decode or re-normalize using different rules.

Test cases to verify:

- Percent-encoded separators and double encoding.
- Unicode NFC/NFD and compatibility characters.
- Case variations and whitespace.
- Null bytes and control characters.
- Duplicate JSON keys or query parameters.
- Parser differentials across proxy, gateway, and application.
- Overly long strings before and after normalization.

Do not apply the same normalization across all fields. Passwords, tokens, display names, identifiers, and URLs have distinct semantics.

## 10. Sanitization and Output Encoding in Templates

Template engine auto-escaping reduces errors, but contexts and bypass points must still be verified.

- [ ] Auto-escaping is enabled in production.
- [ ] Know whether the template engine escapes HTML text or attribute contexts.
- [ ] Raw/safe/triple-brace helpers are reviewed.
- [ ] Untrusted data is not placed into `<script>` or `<style>` blocks.
- [ ] Rich text is sanitized against an allowlist.
- [ ] URL attributes are validated before rendering.
- [ ] Helpers do not accept raw strings and mark them trusted unconditionally.
- [ ] Template partials and nested components are verified.
- [ ] Framework upgrades do not unexpectedly alter escaping semantics.
- [ ] Browser tests verify the final DOM.

Do not assume auto-escaping covers every context. A template may support HTML text safely without making JavaScript, CSS, or URLs safe.

## 11. Response Headers and Non-Body Outputs

Outputs also appear in headers, cookies, filenames, logs, messages, and exports.

Checks:

- [ ] `Content-Type` accurately matches the response.
- [ ] `X-Content-Type-Options: nosniff` is configured appropriately.
- [ ] `Content-Security-Policy` is sent and tested.
- [ ] `Referrer-Policy` minimizes URL/referrer leakage as required.
- [ ] `Strict-Transport-Security` is scoped properly once HTTPS is ready.
- [ ] `Content-Disposition` filenames are constructed safely without CR/LF/paths.
- [ ] Redirect `Location` targets are validated.
- [ ] Cookies have appropriate `Secure`, `HttpOnly`, and `SameSite` flags.
- [ ] `Server`/`X-Powered-By` or dependency versions are not exposed outside policy.
- [ ] Error responses do not contain stack traces, filesystem paths, or SQL.
- [ ] Logs use structured fields, redaction, and control-character handling.
- [ ] Message/webhook payloads have dedicated schemas and DTOs.
- [ ] CSV exports are checked for formula injection if targeting spreadsheets.

## 12. JSON/XML Messages and Serializers

When sending data to other services, brokers, or partners:

- [ ] Event/message DTOs are separately defined.
- [ ] Serializers are actively maintained and patched for security.
- [ ] Domain entities are never serialized directly.
- [ ] JSON/XML/binary formats are agreed upon between producer and consumer.
- [ ] UTF-8 or binary encoding is explicitly declared.
- [ ] Schema versions and compatibility policies are managed.
- [ ] Unknown fields/enums have safe handling.
- [ ] Message size, array length, and nesting depth are bounded.
- [ ] Signing/encryption operates on bytes or canonical form per specification.
- [ ] Consumers do not deserialize arbitrary object types.
- [ ] Serialization failures do not publish partial payloads or retry infinitely.
- [ ] Logs do not contain raw sensitive payloads.

Do not use Base64 in place of encryption. Do not use JSON escaping in place of HTML encoding. Do not sign an object and then re-serialize it in a way that alters bytes if the signature is computed over a specific representation.

## 13. Per-Context Test Checklist

Tests must verify behavior at the actual sink, not merely invoke the encoder function.

| Context | Test Input | Assertion |
|---|---|---|
| HTML text | Markup-like text, quotes, ampersands | Only creates text nodes |
| HTML attribute | Quotes, whitespace, control chars | Does not create new attributes |
| Rich HTML | Event handlers, script-like tags, unusual URL schemes | Sanitizer strips per allowlist |
| JavaScript | Quotes, backslashes, closing script markers, Unicode separators | Does not produce code or execution |
| CSS | Delimiters, URL-like values, unexpected tokens | Only permitted properties/values |
| URL | `javascript:` scheme, spoofed hosts, unexpected ports, encoded separators | Rejects out-of-policy destinations |
| JSON | Unicode, null, BigInt, large numbers, unknown fields | Parses/serializes per contract |
| XML | Ampersands, angle brackets, namespaces, malformed input | Well-formed and schema-valid |
| Headers | CR/LF, paths, filenames, tokens | No header injection or disclosure |
| Logs | Newlines, control chars, secret sentinels | Structured, redacted, no log forging |

### 13.1 Unit Tests

- Test validators, canonicalizers, sanitizers, and encoders individually.
- Test min/max boundaries, byte lengths, and Unicode.
- Test unknown fields, null/missing values, and nested objects.
- Test URL scheme/host allowlists.
- Test JSON/XML serializer round-trips.
- Test exception and redaction policies.

### 13.2 Integration Tests

- Invoke endpoints through the real framework parser.
- Check status codes, headers, and response bodies.
- Verify databases/files/messages have no side effects on invalid input.
- Verify authorization and response DTOs.
- Verify template rendering after middleware/interceptors.
- Verify message producer/consumer flows and schema compatibility.

### 13.3 Browser Tests

- Run browser automation on supported engines.
- Observe the DOM, network requests, console, and CSP violations.
- Confirm markers do not execute.
- Verify text, attributes, URLs, and rich HTML.
- Verify CORS, cookies, CSP, and Trusted Types if used.
- Verify hydration, client-side routing, and lazy-loaded components.

### 13.4 Regression and Fuzzing

Save payloads reproducing fixed bugs as regression tests. Supplement with resource-bounded property-based testing or fuzzing for parsers, canonicalizers, sanitizers, and serializers. Fuzzing does not replace deterministic boundary tests.

## 14. Release Evidence to Retain

Every critical checklist item requires evidence:

- Test IDs and pass/fail results.
- Commit or artifact version tested.
- Browser/engine versions and environment.
- Actual response headers from ingress/CDN.
- DOM assertions or screenshots containing no real user data.
- Triaged CSP reports/violations.
- CORS tests from both allowed and untrusted origins.
- Serializer/schema versions and cross-language tests.
- Dependency versions and advisory statuses in the internal inventory.
- Exception/log redaction tests.
- Owner and timestamp of any exception approval.

Do not store payloads containing secrets or personal data in evidence. Use synthetic sentinels and redaction. Do not save only console screenshots; maintain reproducible assertions.

## 15. Go/No-Go Criteria

Release only when:

- No raw input reaches dangerous sinks without appropriate controls.
- Every output context has the right type of encoder, sanitizer, or safe API.
- URL and CSS values have dedicated policies.
- JSON/XML use standard serializers and explicit contracts.
- Responses do not leak internal fields or diagnostics.
- Security headers are verified on live deployed endpoints.
- Browser tests confirm rendering and CSP/CORS behavior.
- No marker execution or unintended network requests occur.
- Invalid inputs cause no side effects.
- Any remaining exceptions have an owner, scope, expiration, and compensating controls.

If a sink remains unverified, a response exposes sensitive fields, a serializer is unmaintained, or a browser test fails, hold the release until a formal risk decision is approved per process.

## 16. Common Implementation Mistakes

- **Using one encoder for all contexts:** HTML, JS, CSS, URL, JSON, and XML have distinct grammars.
- **Treating validation as output encoding:** valid values can still break sink syntax.
- **Decoding after validation:** representations change after policy checks.
- **Using regex to sanitize HTML/CSS/JS:** fails to handle full grammar and parser behavior.
- **Directly serializing entities:** new internal fields can accidentally appear.
- **Using a JSON serializer for script embedding:** JSON is not automatically safe in HTML script contexts.
- **Using attribute encoding for `href`:** dangerous schemes can still be syntactically valid.
- **Permitting raw HTML because templates auto-escape:** bypass helpers defeat protection.
- **Concatenating CSS from requests:** values can alter stylesheet structure.
- **Concatenating XML strings:** escaping, namespaces, and encoding easily break.
- **Ignoring response headers:** data can leak via headers or filenames.
- **Testing only encoder unit tests:** misses framework, browser, proxy, and cache layers.
- **Treating CSP as an XSS fix:** CSP is defense-in-depth, not a replacement for sink-safe coding.
- **Treating CORS as authorization:** non-browser clients can still call APIs.
- **Failing to retain evidence:** bugs can return during framework upgrades or serializer swaps.

## 17. Pre-Release Summary Checklist

### HTML

- [ ] Text uses `textContent`/text nodes or auto-escaped templates.
- [ ] Attributes use context-aware escaping/appropriate APIs.
- [ ] No data placed in event handler attributes.
- [ ] Rich HTML passes through a maintained allowlist sanitizer.
- [ ] Raw HTML helpers and Trusted Types policies are reviewed.

### JavaScript

- [ ] No data concatenated into script source.
- [ ] No `eval`, `Function`, or string-based timers with dynamic data.
- [ ] State passed via JSON-safe framework mechanisms.
- [ ] Script URLs originate from manifests/allowlists.
- [ ] CSP nonces/hashes and `script-src` are tested.

### CSS

- [ ] Property names are fixed.
- [ ] Values pass through allowlists/appropriate parsers.
- [ ] No input concatenated into CSS sources or style strings.
- [ ] URLs in CSS are controlled.
- [ ] Browser computed styles and network behavior are tested.

### URL

- [ ] Parsed using URL APIs.
- [ ] Schemes/hosts/ports are allowlisted.
- [ ] No loose suffix/substring matching.
- [ ] Redirects and protocol-relative URLs are validated.
- [ ] No double-decoding.
- [ ] Filenames/headers contain no paths or CR/LF.

### JSON

- [ ] Uses standard serializer.
- [ ] DTO allowlists and runtime schema validation.
- [ ] Null/missing/undefined and number precision are defined.
- [ ] `Content-Type`/UTF-8 are correct.
- [ ] JSON is not embedded in HTML/JS without context-safe mechanisms.

### XML

- [ ] Uses a maintained XML builder/serializer.
- [ ] Namespaces and element names are controlled.
- [ ] Encoding declaration matches bytes.
- [ ] Schema validation applied where needed.
- [ ] Consumer parsers do not enable DTD/external entities unnecessarily.

### Cross-cutting

- [ ] Canonicalization and validation follow a consistent order.
- [ ] Sanitization is used only for permitted structures.
- [ ] Responses, logs, exports, messages, and headers are all reviewed.
- [ ] CORS/CSP/security headers are tested on browsers and ingress.
- [ ] Unit, integration, browser, and regression tests pass.
- [ ] Evidence contains no secrets or personal data.
- [ ] Exceptions have an owner, scope, and expiry.

## Conclusion

The HTML, JS, CSS, URL, JSON, and XML checklist must begin by identifying actual sinks and grammars. Use text APIs for plain text, sanitizers for rich HTML, allowlists for CSS/URLs, avoid dynamic JavaScript, and use standard serializers for JSON/XML. Canonicalization must happen consistently before validation; output encoding must match the exact context; response DTOs, headers, logs, and messages must also be controlled. Test across servers, browsers, and deployed artifacts to verify that data remains data without creating unintended structures or behaviors. Release only when sinks have owners, clear policies, and reproducible regression evidence.
