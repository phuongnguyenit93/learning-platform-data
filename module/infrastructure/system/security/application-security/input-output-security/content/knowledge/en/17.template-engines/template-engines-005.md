# Safe helpers for URLs, attributes, and JSON

Template engines often provide auto-escaping so data is displayed as text rather than interpreted as HTML syntax. However, an application does not render only HTML text. Data is also placed into HTML attributes, URLs, JavaScript, JSON, CSS, and other components. Each context has its own syntax rules, so a single generic escape function cannot protect everywhere.

A safe helper is a function with an explicit contract that performs a single task at a specific boundary: checking whether a URL is permitted, constructing a query string properly, serializing JSON, or preparing a value for a known attribute. A good helper keeps data as data and lets the template engine perform output encoding at the sink. A helper should not mark arbitrary strings as safe HTML or assemble raw markup directly from input.

This lesson falls within the scope of protecting untrusted data in template engines. The focus is designing and using helpers for URLs, HTML attributes, and JSON so they match the exact context, are easy to review, and do not introduce auto-escaping bypasses.

## Learning outcomes

After this lesson, developers will be able to:

- Distinguish URL validation, URL construction, HTML attribute encoding, and JSON serialization.
- Design helpers with clear names, data types, and contracts per context.
- Validate scheme, hostname, port, and path before putting a URL into href or src.
- Use fixed-attribute bindings so the framework automatically encodes HTML attributes.
- Serialize JSON using standard libraries and avoid concatenating data strings into scripts.
- Identify risks when using helpers that return raw HTML, safe strings, or values escaped for the wrong context.
- Organize helpers to prevent double-encoding, skipping validation, or turning data into markup.
- Test helpers across templates, the browser DOM, and API responses.

## 1. Why context-specific safe helpers are needed

A piece of data may pass through several steps before appearing on a page:

1. A user enters a URL or display name.
2. The API receives the data and checks the schema.
3. The service stores the data in a database.
4. A template retrieves the data to render an attribute or a JSON block.
5. The browser parses HTML, URLs, or JSON according to the final context.

Passing API validation does not mean data is safe at every sink. A URL may be syntactically valid yet use a disallowed scheme. An HTML-escaped string is still not valid JSON. A properly serialized JSON object can still cause issues if embedded into a script in a way that lets the HTML parser close the script tag early.

A safe helper creates an inspectable, reusable boundary. Yet a helper is only safe when its contract is narrow, callers use it in the right context, and no subsequent operation turns its output into syntax elsewhere.

### 1.1 Three distinct tasks often conflated

| Task | Question | Appropriate mechanism |
|---|---|---|
| URL validation | Is the destination allowed? | URL parser, scheme/host/port/path allowlist |
| HTML attribute encoding | How is a value safely represented inside an HTML attribute? | Framework auto-escaping or attribute binding |
| JSON serialization | How is a value represented as valid JSON? | Standard JSON serializer |
| URL construction | How are path and query built with valid structure? | URL API, URLSearchParams, or router helper |
| HTML sanitization | Which HTML content may be kept? | Allowlist-based HTML sanitizer, only when rich text is needed |

Never replace these steps with a generically named helper like escape(), safe(), or sanitize() without specifying the context.

## 2. Designing helpers with narrow contracts

A good helper should answer four questions:

- What input data type does it accept?
- What does it validate or transform?
- At which sinks may its result be used?
- What does it NOT guarantee?

Examples of meaningful helper names:

| Helper | Appropriate contract | Must NOT be misunderstood as |
|---|---|---|
| parseAllowedImageUrl | Parses and confirms an image URL against an allowlist | A string safe for all HTML/CSS/JavaScript |
| buildInternalPath | Builds an internal path from known routes and parameters | An approved external URL |
| buildQueryString | Encodes query parameters according to URL rules | Encoding a full URL or HTML |
| jsonSerialize | Produces valid JSON from data | HTML-safe script content under every embedding method |
| renderAttributeBinding | Assigns a value to a known attribute via the framework | Permitting dynamic attribute names or event handlers |
| sanitizeRichText | Preserves a permitted subset of HTML per policy | Escaping for URLs, SQL, or JavaScript |

Avoid vague helper names like makeSafe, cleanInput, or universalEscape. Generic names encourage callers to reuse results in unsuitable contexts.

### 2.1 Helpers should not build HTML unless necessary

For URLs, a helper should return a validated URL, not an HTML string such as an anchor tag containing href. For attributes, components/templates should use bindings with fixed attribute names. For JSON, a helper should return a JSON serialization or a typed structure that the response layer serializes.

The fewer helpers returning raw markup, the easier it is to see where auto-escaping applies.

## 3. Safe helpers for URLs

URLs require two independent sets of controls:

1. **Destination check:** Are scheme, host, port, credentials, and path within policy?
2. **Structure construction:** Are path segments and query parameters encoded properly?

A URL parser separates components. It does not itself decide whether a URL is trustworthy.

### 3.1 Allow only required schemes

For external links, applications typically need only https. For internal URLs, accepting only relative paths belonging to the application's router may suffice.

Do not allow arbitrary schemes merely because a parser accepts them. Reject unnecessary schemes such as javascript:, data:, file:, or custom schemes unless the product has a controlled use case.

Do not treat string prefix checks like startsWith("https://") as complete validation. Parse the URL and inspect protocol, hostname, port, username, and password.

### 3.2 Example helper for validating external URLs

~~~ts
const allowedImageHosts = new Set([
  "images.example.test",
  "cdn.example.test"
]);

function parseApprovedImageUrl(raw: unknown): URL {
  if (typeof raw !== "string" || raw.length > 2048) {
    throw new Error("Invalid image URL");
  }

  const url = new URL(raw);

  if (
    url.protocol !== "https:" ||
    !allowedImageHosts.has(url.hostname) ||
    url.port !== "" ||
    url.username !== "" ||
    url.password !== ""
  ) {
    throw new Error("Image URL is not allowed");
  }

  if (!url.pathname.startsWith("/public/")) {
    throw new Error("Image path is not allowed");
  }

  return url;
}
~~~

This example allowlists by hostname and path prefix. In production, explicitly define rules for ports, queries, fragments, redirects, IDNs, and how the CDN handles paths. If the server fetches the URL on behalf of a user, add SSRF protections, DNS validation, and checks on every redirect. A URL allowed in the browser is not automatically safe for a server-side fetcher.

### 3.3 Internal URLs and relative paths

For internal links, it is best to use a router helper or route name rather than accepting an arbitrary URL. If a path must be accepted, restrict it to relative paths and confirm that after resolution it remains same-origin.

Example:

~~~ts
function parseInternalPath(raw: unknown, base: URL): URL {
  if (
    typeof raw !== "string" ||
    raw.length > 1024 ||
    raw.startsWith("//")
  ) {
    throw new Error("Invalid internal path");
  }

  const url = new URL(raw, base);

  if (url.origin !== base.origin) {
    throw new Error("External destination is not allowed");
  }

  if (url.username !== "" || url.password !== "") {
    throw new Error("Credentials are not allowed");
  }

  return url;
}
~~~

This contract suits applications that permit only same-origin navigation. Consider fragments, queries, and sensitive routes. Never allow arbitrary paths to target side-effecting endpoints solely because the URL is same-origin.

### 3.4 Building query strings with APIs

Do not concatenate query strings manually:

~~~ts
// Avoid: forces manual handling of &, =, spaces, and Unicode.
const url = "/search?q=" + query + "&page=" + page;
~~~

Use URLSearchParams:

~~~ts
function buildSearchUrl(query: string, page: number): string {
  if (!Number.isSafeInteger(page) || page < 1 || page > 100) {
    throw new Error("Invalid page");
  }

  const params = new URLSearchParams({
    q: query,
    page: String(page)
  });

  return "/search?" + params.toString();
}
~~~

URLSearchParams encodes each query parameter according to URL rules. It does not validate the scheme or host of a complete URL. If query values contain sensitive data, consider keeping such data out of URLs because URLs can appear in browser history, referrers, analytics, and access logs.

### 3.5 Do not apply encodeURIComponent to an entire URL

encodeURIComponent is suited for a single component such as a path segment or query value. Applied to an entire URL, delimiters like colons, slashes, question marks, and ampersands are also encoded, altering the URL structure.

Similarly, avoid repeatedly percent-decoding. Validate and use the exact same parsed/canonicalized URL representation so validator and browser do not interpret it differently.

## 4. Safe helpers for HTML attributes

HTML attributes are a distinct context. Template engines typically auto-escape values when rendering into attributes, yet that protects only HTML syntax. It does not verify the semantics of the attribute.

### 4.1 Use fixed attribute names and framework bindings

Safe example in JSX:

~~~tsx
function ProfileLink({ href, label }: {
  href: string;
  label: string;
}) {
  return <a href={href}>{label}</a>;
}
~~~

The framework handles encoding for text and attributes via its own mechanism. However, href still requires URL validation before being passed to the component. Attribute encoding does not stop a disallowed scheme.

Similarly, in server-side template engines, use standard binding syntax and keep attribute names static. Never build a full HTML string by concatenating attribute names and values.

### 4.2 Never let data control attribute names

A dangerous pattern is taking an attribute name from a request and passing it to a template or the DOM:

~~~ts
element.setAttribute(userProvidedName, userProvidedValue);
~~~

If the attribute name becomes onclick or another event handler, the value may be interpreted as code. Dynamic attributes can also alter resource loading, navigation, or access controls.

Use an attribute-name allowlist per component. For example, an avatar component accepts only src, alt, width, and height under its own schema. Do not expose a generic API letting clients pass arbitrary attributes.

### 4.3 Attribute encoding does not replace validation

Examples:

- href requires URL validation.
- src requires resource origin and content type checks.
- target may permit only a few fixed values.
- rel should be set by the application, especially when opening links in a new tab.
- class should be built from tokens or an allowlist.
- style requires checking individual properties/values, never accepting arbitrary CSS.
- event handlers must never come from data.

For links opening in a new tab, consider rel="noopener noreferrer" per product policy to mitigate tabnabbing and limit referrers.

### 4.4 Do not pre-escape and then mark safe

If the framework already auto-escapes attributes, do not call HTML escaping beforehand and then render through the template. That causes double-encoding.

Conversely, never mark a string as safe just to avoid double-encoding. SafeString, raw, mark_safe, or equivalent APIs typically bypass default escaping. Use them only for application-generated markup or controlled sanitizer results—never for arbitrary URLs or attribute values.

## 5. Safe helpers for JSON

JSON has its own syntax. Use a standard JSON serializer to produce responses or data passed between client and server.

Do not build JSON via string concatenation:

~~~ts
// Unsafe: quotes, backslashes, and control characters can break structure.
const body = '{"displayName":"' + displayName + '"}';
~~~

Use JSON.stringify or the framework's serializer:

~~~ts
const body = JSON.stringify({
  displayName,
  locale
});
~~~

JSON serialization handles the escaping required for JSON syntax. Yet valid JSON does not automatically become HTML-safe or JavaScript-safe.

### 5.1 JSON responses over HTTP

For API responses:

- Use a standard JSON serializer.
- Return Content-Type: application/json.
- Do not concatenate raw data into responses.
- Enforce authorization and filter fields before serializing.
- Never return secrets, stack traces, or internal data.
- Apply cache policies appropriate for personal or per-user data.

Clients must parse JSON using JSON.parse or response.json(), and then render data using text bindings. Never pass strings from JSON directly into innerHTML.

### 5.2 Embedding JSON into HTML script blocks

A special scenario is serializing state into an HTML page for the client to read on startup. Calling JSON.stringify alone and inserting the raw result into a script block may be unsafe, because the HTML parser detects closing script tags even when that sequence appears inside JSON content.

For instance, data could contain a string resembling a closing script tag. When embedding JSON in HTML, use a helper/framework designed for script-safe JSON embedding. The mechanism usually escapes less-than characters so strings cannot form a closing script tag, and handles other special characters per the serializer/framework.

An illustrative pattern:

~~~ts
function serializeForHtmlDataBlock(value: unknown): string {
  const json = JSON.stringify(value);

  return json
    .replace(/</g, "\\u003C")
    .replace(/>/g, "\\u003E")
    .replace(/&/g, "\\u0026")
    .replace(/\u2028/g, "\\u2028")
    .replace(/\u2029/g, "\\u2029");
}
~~~

This example illustrates the principle of script-safe serialization; in production, prefer your framework's official helper and test against target browsers. Do not treat a custom function as a universal serializer for every context.

When using a data block:

~~~html
<script id="page-data" type="application/json">
  ...script-safe JSON...
</script>
~~~

The client reads textContent and parses the JSON:

~~~ts
const node = document.getElementById("page-data");
if (!node) throw new Error("Missing page data");

const pageData: unknown = JSON.parse(node.textContent ?? "");
~~~

Do not use innerHTML to extract the data. Never interpolate this JSON string into executable JavaScript via concatenation.

### 5.3 JSON is not a JavaScript object literal

JSON supports only a restricted data syntax. Never use eval to parse JSON or configuration. JSON.parse rejects many JavaScript constructs such as functions, comments, and expressions. Even after parsing, runtime schema validation is still required because JSON can contain out-of-contract types or fields.

## 6. Helper composition: processing order matters

A safe pipeline typically follows this order:

1. Parse input according to the input format.
2. Validate schema and business rules.
3. Canonicalize URLs or identifiers if required by policy.
4. Check permissions and destination allowlists.
5. Construct URLs or JSON via dedicated APIs.
6. Pass values into templates via auto-escaping bindings.
7. Let the framework encode at the final sink.

Avoid:

- HTML-escaping before validating a URL.
- Percent-encoding an entire URL before checking its scheme.
- Manually serializing JSON and marking it safe.
- Sanitizing HTML and then reusing the result as a URL or JavaScript.
- Escaping a value for an attribute and then placing it into a script.
- Validating one string and then using a differently decoded or transformed string.

The validated value must be the exact value used. If a URL is modified after validation, re-parse and re-validate it before use.

## 7. A strongly typed helper design

TypeScript can use branded types to distinguish validated URLs from plain strings. Branded types aid code review and prevent accidental misuse at compile time, though they do not validate data at runtime by themselves.

~~~ts
type ApprovedImageUrl = string & {
  readonly __brand: "ApprovedImageUrl";
};

function toApprovedImageUrl(raw: unknown): ApprovedImageUrl {
  if (typeof raw !== "string" || raw.length > 2048) {
    throw new Error("Invalid image URL");
  }

  const url = new URL(raw);

  if (
    url.protocol !== "https:" ||
    url.hostname !== "images.example.test" ||
    url.username !== "" ||
    url.password !== "" ||
    url.port !== ""
  ) {
    throw new Error("Image URL is not allowed");
  }

  if (!url.pathname.startsWith("/public/")) {
    throw new Error("Image path is not allowed");
  }

  return url.toString() as ApprovedImageUrl;
}

function renderAvatar(url: ApprovedImageUrl, alt: string) {
  // Template/framework encodes the value inside the HTML attribute.
  return <img src={url} alt={alt} />;
}
~~~

This design separates two responsibilities:

- toApprovedImageUrl verifies the URL against policy and returns a validated type.
- Component renderAvatar uses standard attribute binding so the framework encodes HTML.

Do not create an htmlSafeUrl function that returns raw HTML. A validated URL still needs to be placed into the proper context by the framework.

## 8. Helper examples by template engine

Syntax and defaults differ across engines and configurations. Consult the documentation for the version in use; the following examples illustrate the principles.

### 8.1 Jinja and Django

In HTML templates, normal interpolation should autoescape under the right configuration. For URLs, the application must validate before passing into href or src. For JSON embedded into HTML, use the framework's dedicated helper rather than a generic safe filter.

Do not use the safe filter or mark_safe for arbitrary URLs, attribute values, or JSON. Those mechanisms can turn off template escaping.

### 8.2 Twig

Twig provides context-aware escaping and specialized filters. Choose the HTML attribute, JavaScript, or URL context matching the exact insertion point; do not assume a single general escape filter works everywhere.

An href value still requires URL validation before rendering. Escape filters only handle representation inside the template context—they do not decide permitted schemes or hosts.

### 8.3 Razor

Razor encodes standard expressions when rendering HTML. Html.Raw bypasses that mechanism and must be treated as a bypass point. Never use Html.Raw for URLs, attributes, or JSON merely because data was validated in an earlier step.

### 8.4 Client-side frameworks

In React, standard JSX bindings handle text and attributes; dangerouslySetInnerHTML is a raw HTML sink. In Vue, normal interpolation differs from v-html. In Angular, context-aware bindings differ from trust-bypass APIs.

Across all frameworks, use default bindings for text and fixed-name attributes, validate URLs separately, and use raw HTML only after an allowlist sanitizer.

## 9. No helper replaces access control

A URL helper can verify that a URL belongs to an allowed CDN, but it cannot verify whether the user is authorized to view a specific resource. An attribute helper can encode a value, but it cannot verify whether the data may be shown to the current user. A JSON serializer can produce valid JSON, but it does not filter sensitive fields.

Before rendering or serializing:

- Check read permissions on the resource by user and tenant.
- Select response fields via a DTO allowlist.
- Never place tokens, session secrets, or internal data into JSON state.
- Never use a client-supplied URL to bypass access control.
- Never treat a valid ID or same-origin URL as proof of authorization.

Output encoding protects syntax at the sink. Authorization decides who may view or perform an action. Both are required.

## 10. Common mistakes when writing safe helpers

- **One escape function for every context:** HTML, URLs, attributes, and JSON have different rules.
- **Helper returning SafeString for all inputs:** bypasses auto-escaping and introduces XSS.
- **Encoding a URL without checking the scheme:** the URL can still point to a disallowed target.
- **HTML-escaping before building a URL:** mixes two contexts and can corrupt the URL.
- **Manually concatenating query strings:** mishandles delimiters, Unicode, and special characters.
- **Calling JSON.stringify and inserting straight into script:** the HTML parser may end the script block early.
- **Using a JSON serializer as an HTML encoder:** valid JSON is not synonymous with HTML-safe.
- **Using dynamic attribute names:** can create event handlers or alter DOM behavior.
- **Marking safe to fix double-encoding:** masks encoding at the wrong layer.
- **Sanitizing HTML and reusing it as a URL:** output is meaningful only at the sink the sanitizer targets.
- **Validating one string then using another:** decoding, redirects, or transformations after checking can change the destination.
- **Assuming a URL-checking helper is enough:** authorization and CSP may still be required by the use case.

## 11. Testing safe helpers

Security helpers must be tested for valid inputs, rejected inputs, and how the framework renders results.

### 11.1 URL helper

Test:

- HTTPS hosts on the allowlist.
- HTTPS hosts outside the allowlist.
- javascript:, data:, file:, blob:, and unusual schemes.
- URLs with username/password, unexpected ports, or spoofed hostnames.
- Relative URLs, scheme-relative URLs, and path traversal.
- IDN, percent-encoding, trailing dots on hostnames, and control characters.
- Redirects to external hosts if the server performs fetching.
- Query parameters containing Unicode, quotes, ampersands, and equals signs.

Verify the URL helper rejects invalid cases accurately, does not mutate the value after validation, and triggers no unintended requests.

### 11.2 HTML attributes

Test:

- Single quotes, double quotes, ampersands, and less-than signs.
- Values containing event-handler-like strings.
- Dynamic attribute names and names beginning with on.
- Dangerous URLs in href/src.
- Disallowed class/style values.
- Double-encoding caused by escaping twice.

Inspect the final DOM in a browser: data must remain inside the intended attribute without creating event handlers or unexpected nodes.

### 11.3 JSON

Test:

- Quotes, backslashes, newlines, and control characters.
- Strings containing less-than signs, slashes, and closing script tag names.
- U+2028 and U+2029 when using script embedding.
- Objects with nested fields, null, arrays, and large numbers.
- Unknown fields and sensitive fields.
- JSON parse round-trips.
- API response Content-Type and cache policies.

Verify JSON is valid, script blocks are not closed prematurely, data is never fed into innerHTML, and sensitive fields do not appear.

### 11.4 Template integration testing

Render templates with test payloads and inspect the parsed HTML/DOM. Do not merely compare raw HTML strings because browser parsers may normalize or repair markup.

Audit bypass points such as raw, safe, mark_safe, Html.Raw, dangerouslySetInnerHTML, v-html, and trust APIs. Every exception requires justification, a specific sanitizer/policy, and tests.

## 12. Pre-release checklist

- [ ] Helpers have context-specific names and contracts; no universal escape exists.
- [ ] URLs are parsed and validated for scheme, host, port, credentials, and path.
- [ ] Internal URLs are restricted to same-origin or created via router helpers.
- [ ] Query strings are built with URLSearchParams or equivalent APIs.
- [ ] Path segments and query values are encoded individually; entire URLs are not encoded.
- [ ] URL helpers return validated URLs, never raw HTML.
- [ ] HTML attributes use fixed names and framework binding/auto-escaping.
- [ ] Data is never allowed to control attribute names or event handlers.
- [ ] href/src undergo separate URL validation; attribute encoding does not replace validation.
- [ ] JSON uses a standard serializer and proper Content-Type.
- [ ] JSON embedded in scripts uses an official script-safe helper or tested equivalent mechanism.
- [ ] JSON is never concatenated into executable JavaScript or parsed with eval.
- [ ] raw/safe/mark_safe/Html.Raw are never used for arbitrary data.
- [ ] Values are neither double-encoded nor marked trusted to evade encoding.
- [ ] Authorization and DTO allowlists are enforced before rendering/serializing.
- [ ] Tests cover URL schemes, attribute breakouts, script termination, and the final DOM.
- [ ] Helpers are reviewed alongside the actual template engine, version, and configuration.

## Conclusion

Safe helpers are useful only when their contracts strictly bound context. URL helpers must parse and validate destinations; HTML attributes should use fixed-name bindings so the framework encodes them; JSON must be serialized with standard libraries and handled specially when embedded into HTML script blocks. Never use a single generic escape function, never mark arbitrary data as safe, and never concatenate strings to construct markup or JSON. Combining validation, serialization, auto-escaping, and authorization at the right boundaries keeps data acting strictly as data throughout the entire rendering pipeline.
