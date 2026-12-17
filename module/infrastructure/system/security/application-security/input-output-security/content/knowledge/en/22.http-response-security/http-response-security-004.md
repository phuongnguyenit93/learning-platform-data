# Do Not Reflect Input into Headers Without Validation

HTTP response headers are metadata sent by the server before the body to control how browsers, proxies, caches, and clients interpret the response. Headers can govern redirects, content types, security policies, cookies, caching, or cross-origin access. When an application reflects user-supplied data into headers without validation, that data can alter the structure of the response or the behavior of components receiving it.

A typical risk is **HTTP response header injection**: input containing control characters such as CR or LF introduces a new header boundary, overwriting or adding unintended fields. In unsafe systems or processing paths, this can lead to response splitting, cache poisoning, open redirects, unintended cookie setting, incorrect Content-Type, or partial disabling of security controls.

The rule is to keep header names and response structure fixed in application code. Only pass values validated specifically for the target field into the framework/server header API. For fields with dedicated formats—such as Location, Content-Disposition, Access-Control-Allow-Origin, or Set-Cookie—use dedicated parsers, serializers, or APIs; never concatenate strings arbitrarily.

## Learning outcomes

After this lesson, you will be able to:

- Explain how CR/LF and control characters cause HTTP response header injection.
- Distinguish between header names, header values, and the response body.
- Identify sensitive headers when reflecting user data.
- Use framework APIs to set headers with fixed names and validated values.
- Safely handle Location, Content-Disposition, CORS, and cookies.
- Understand risks of duplicate headers, proxies, caches, and parser discrepancies across tiers.
- Design tests for CR/LF, control characters, Unicode, oversized values, and percent-decoded inputs.

## 1. Headers form the structure of a response

An HTTP response has the general structure:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store
X-Request-Id: 7f2a...

{"status":"ok"}
~~~

Before the blank line are the status line and header fields. After the blank line is the body. CRLF separates header lines according to HTTP/1.1 syntax. A client-controlled header value must never be allowed to create additional lines or alter the boundary between headers and body.

A header field consists of a name and a value:

~~~text
Field-Name: field-value
~~~

The field name defines semantics. The value follows rules specific to each field. For example:

| Header | Role | Risk if reflecting input |
|---|---|---|
| Location | Redirects the client | Open redirect or URL outside policy |
| Set-Cookie | Creates/updates cookies | Sets unintended cookies or alters cookie attributes |
| Content-Type | Declares body type | MIME confusion or incorrect browser handling |
| Content-Disposition | Inline/download and filename | Header injection or misleading filename |
| Access-Control-Allow-Origin | Allows origin to read response | Opens CORS access to untrusted origins |
| Cache-Control | Controls caching | Caches store sensitive responses unintentionally |
| Content-Security-Policy | Restricts loadable/executable content | Weakens or overrides protection policies |
| X-Frame-Options / frame-ancestors | Controls framing | Reduces clickjacking protection |
| Vary | Selects response variants in cache | Wrong cache key or cross-user leakage |

Header names must be decided by the application. Never accept header names from query parameters, forms, JSON, or untrusted metadata and pass them directly into the response.

## 2. CR/LF and response header injection

CR is carriage return (U+000D); LF is line feed (U+000A). In HTTP/1.1, CRLF marks the end of a line. If input can inject CR or LF into a header value, some legacy servers, proxies, or libraries may interpret the remainder as a new header field or data past the header boundary.

Illustrative example of malicious data:

~~~text
download-name = report.txt
                 + CRLF
                 + Set-Cookie: injected=value
~~~

If the application concatenates this string directly into Content-Disposition, the output may be parsed as two separate fields instead of one filename. Modern servers typically reject CR/LF in header values, yet you should never rely on a specific library or proxy's rejection behavior as your sole defense.

### Response splitting

Response splitting is a condition where input introduces extra line or header boundaries and, under certain circumstances, creates additional response content parsed separately by a client or intermediary. Exploitability depends on the server, protocol, proxy, connection reuse, and response framing.

Impacts can include:

- Adding or corrupting headers.
- Altering Location to redirect users.
- Setting unintended cookies.
- Falsifying Content-Type or cache directives.
- Injecting forged responses into shared caches.
- Desynchronizing how proxies and backends interpret responses.

Not every modern system permits response splitting in the same way; many libraries already reject CR/LF. Nevertheless, reflecting input into headers must still be controlled because field values can violate field grammar, be parsed inconsistently, or cause out-of-policy behavior even without creating new headers.

### Why stripping CR/LF alone is insufficient

Do not silently strip CR and LF and proceed with the remaining string for every field. Stripping can collapse two distinct values into one, corrupt filenames, or alter user-intended content. For sensitive headers, reject invalid values and record the error safely.

Also avoid checking only the raw string before decoding. Data may contain percent-encoding or escapes that a parser converts into CR/LF later. Validation must run on the actual value after the protocol parser handles the appropriate decoding layer.

## 3. Do not let input decide header names

Header names are part of the response structure. Avoid patterns like:

~~~javascript
// Unsafe: client decides the response field name
response.setHeader(request.query.headerName, request.query.headerValue);
~~~

A sender could choose a powerful field unrelated to the original feature, such as Location, Set-Cookie, Content-Security-Policy, or Access-Control-Allow-Origin.

If the product needs to configure certain metadata, accept a business choice and map it through an allowlist:

~~~javascript
const headerPolicies = new Map([
  ["download", setDownloadHeaders],
  ["privateNoCache", setPrivateNoCacheHeaders]
]);

const applyPolicy = headerPolicies.get(requestedMode);

if (!applyPolicy) {
  throw new Error("Unsupported response mode");
}

applyPolicy(response, validatedData);
~~~

In this example, the client only picks an application-defined policy. The policy functions set the header names and corresponding values themselves. Never loop over keys of an arbitrary client object to call setHeader.

Even if header names come from database configuration or a CMS, verify whether that configuration source is controlled and reviewed. Stored data does not automatically become trusted configuration.

## 4. Validate values per header field

No single validator suits every header. Each field has its own grammar, semantics, and impact.

A safe workflow typically includes:

1. Parse and decode input according to its source format.
2. Identify the exact field the application needs to set.
3. Validate data type, length, character set, and grammar for that field.
4. Canonicalize if the field defines normalization rules.
5. Use the framework/server API to set the field.
6. Let the framework serialize the response; never construct raw header blocks manually.
7. Test the final response across both proxies/gateways and clients.

### Control characters

For user-controlled data, policies should generally reject CR, LF, NUL, DEL, and control characters not allowed by the field. HTTP field values have specific rules; some cases permit HTAB in whitespace, though applications should not allow control characters without clear need.

Example narrow validator for a custom header accepting only letters, digits, hyphens, and underscores:

~~~javascript
function validateCorrelationLabel(value) {
  if (
    typeof value !== "string" ||
    value.length < 1 ||
    value.length > 64 ||
    !/^[A-Za-z0-9_-]+$/.test(value)
  ) {
    throw new Error("Invalid correlation label");
  }

  return value;
}

response.setHeader(
  "X-Correlation-Label",
  validateCorrelationLabel(input.label)
);
~~~

This is an example grammar for a custom label, not a universal validator for all headers. If Unicode or spaces are needed, precisely define the allowed character set and serialization method.

### Do not trust a header value just because it is a string

A string may contain invalid characters, out-of-policy URLs, filenames with separators, or excessive lengths. Type-checking for string is only the first step. Content must be validated per field.

Do not use HTML escaping, JavaScript escaping, or URL encoding as a way to sanitize header values. Those transformations belong to other contexts and do not ensure compliance with HTTP field grammar.

## 5. Location: controlling redirect destinations

Location is typically used in 3xx responses or certain other responses to specify a target URL. Reflecting a user-supplied URL without validation can turn an endpoint into an open redirect. Users can be sent to phishing sites after trusting the application's domain.

Avoid string checks like:

~~~text
if returnUrl contains "trusted.example":
    set Location to returnUrl
~~~

The trusted domain can appear in userinfo, path, or query while the actual host is a different domain.

### Parse and validate URLs

If only same-origin redirects are allowed:

~~~javascript
function validateReturnUrl(inputUrl, applicationOrigin) {
  const base = new URL(applicationOrigin);
  const target = new URL(inputUrl, base);

  if (
    target.origin !== base.origin ||
    target.username !== "" ||
    target.password !== ""
  ) {
    throw new Error("Redirect target is not allowed");
  }

  return target.href;
}

response.setHeader(
  "Location",
  validateReturnUrl(input.returnUrl, configuredApplicationOrigin)
);
~~~

This example uses a base URL from server configuration rather than an untrusted request base. If the feature must redirect to partners, compare the parsed origin against a canonical allowlist of scheme, host, and port. Reject userinfo and disallowed schemes.

If only internal redirects are needed, a simpler approach is accepting a route key like account or order-history and mapping it to a fixed path. No arbitrary URL input is needed.

### Location headers still require the proper API

Once the URL is validated, set it via the framework's header API. Do not concatenate CR/LF or build raw responses. Check the final response to ensure no other middleware adds or overwrites Location.

## 6. Content-Disposition and filenames

Content-Disposition typically controls whether browsers display content inline or download it, and can supply a filename. Filenames can come from uploads, databases, or user data. Never concatenate raw filenames into headers:

~~~text
Content-Disposition: attachment; filename="USER_FILENAME"
~~~

A filename may contain quotes, semicolons, backslashes, slashes, CR/LF, control characters, or Unicode. Mere HTML-escaping or wrapping in quotes does not guarantee a valid header.

### Use a dedicated helper

Prefer framework APIs or libraries compliant with Content-Disposition formatting and filename/filename* rules. Helpers should handle:

- Quoting and escaping per parameter grammar.
- Unicode filenames using standard mechanisms, typically filename* with proper encoding.
- ASCII fallback if older clients require it.
- Stripping or rejecting CR/LF and control characters.
- Length limits.
- Preventing filenames from dictating storage paths.

Pseudocode example:

~~~text
safeDownloadName = validateDisplayFilename(upload.originalName)

response.setContentDisposition(
    type = "attachment",
    filename = safeDownloadName
)
~~~

Helper names depend on the framework. Verify that it performs standards-compliant Content-Disposition encoding rather than plain string concatenation. If the framework lacks a helper, use a battle-tested dedicated library; do not invent a custom header serializer.

### Separate display names from storage keys

User-supplied filenames should only serve as display metadata. Files should be saved under server-generated storage keys outside the web root or in access-controlled object storage. Never use filename as a filesystem path.

Validate extensions and content types under a separate upload policy; a filename in a header does not prove file content is safe. Avoid confusing characters such as bidi controls or path separators in display names; when keeping valid Unicode, render and encode it with a suitable helper.

## 7. Set-Cookie: do not reflect user data

Set-Cookie has a dedicated structure comprising cookie name, value, and attributes such as Path, Domain, Secure, HttpOnly, SameSite, Max-Age, or Expires. Do not construct Set-Cookie by concatenating user input:

~~~text
Set-Cookie: session=USER_VALUE; Path=/; Secure; HttpOnly
~~~

If input contains delimiters or control characters, it can corrupt cookie structure or be rejected by the server. More importantly, never let clients dictate the cookie name, Domain, Path, SameSite, Secure, or HttpOnly of security-sensitive session cookies.

Use the framework's cookie API with fixed configuration:

~~~javascript
response.cookie("__Host-session", serverGeneratedSessionId, {
  path: "/",
  secure: true,
  httpOnly: true,
  sameSite: "lax"
});
~~~

serverGeneratedSessionId must be generated server-side from a cryptographic random source and tracked/validated server-side. Never take a session ID from the request body to set a cookie. If a custom preference cookie is needed, separate it from authentication cookies and restrict values/attributes to a narrow schema.

## 8. CORS and Access-Control-Allow-Origin

A common mistake is reflecting the request Origin verbatim into Access-Control-Allow-Origin:

~~~javascript
// Unsafe without validating Origin
response.setHeader(
  "Access-Control-Allow-Origin",
  request.headers.origin
);
~~~

Origin is request input. If the server reflects any origin while also setting Access-Control-Allow-Credentials, an untrusted website may be allowed to read authenticated responses under CORS rules.

### Exact origin allowlist

Parse or normalize Origin according to origin format, then compare against a server-managed allowlist:

~~~javascript
const allowedOrigins = new Set([
  "https://portal.example.com",
  "https://admin.example.com"
]);

function parseSerializedOrigin(value) {
  if (typeof value !== "string" || value === "null") {
    return null;
  }

  let parsed;
  try {
    parsed = new URL(value);
  } catch {
    return null;
  }

  if (
    parsed.origin !== value ||
    parsed.username !== "" ||
    parsed.password !== "" ||
    parsed.pathname !== "/" ||
    parsed.search !== "" ||
    parsed.hash !== ""
  ) {
    return null;
  }

  return parsed.origin;
}

const origin = parseSerializedOrigin(request.headers.origin);
response.setHeader("Vary", "Origin");

if (origin && allowedOrigins.has(origin)) {
  response.setHeader("Access-Control-Allow-Origin", origin);
  response.setHeader("Access-Control-Allow-Credentials", "true");
}
~~~

This example accepts only a single serialized origin, rejecting opaque null and values with paths, queries, fragments, or userinfo; the allowlist is canonicalized under the same rules. Vary is set even when the origin is disallowed because CORS responses depend on Origin. In real implementations, if middleware already sets Vary, merge the Origin token instead of overwriting other Vary values. Avoid arbitrary wildcards or suffix matching. An origin comprises scheme, host, and port; subdomains are not automatically trusted just for sharing a base domain.

If responses vary by Origin, Vary: Origin helps caches distinguish variants by origin. Cache configuration must also ensure credentialed responses are never shared improperly across users. CORS is not authorization; APIs must still authenticate and check permissions.

## 9. Custom headers and request metadata

Some systems reflect request IDs, trace labels, or correlation metadata into responses. This can be a valid requirement, but needs clear boundaries:

- Response header names must be fixed.
- Values must follow a narrow schema, length limit, and character set.
- If a request ID is client-sent, treat it as untrusted correlation input; consider generating a new request ID at the gateway/server.
- Never reflect Authorization, Cookie, X-Forwarded-For, or internal headers.
- Never copy all request headers into the response.
- Never reflect headers that affect caching, CORS, CSP, or cookies.
- Log correlation IDs as structured fields; never use headers to store secrets.

Example:

~~~javascript
const requestId = generateServerRequestId();

response.setHeader("X-Request-Id", requestId);
logger.info({
  event: "response_sent",
  requestId,
  route: routeName
});
~~~

If preserving a client correlation ID is necessary, validate its format and length, while still keeping a separate server request ID for investigations. Never let clients choose field names or treat correlation values as access credentials.

## 10. Duplicate headers, proxies, and cross-tier differences

HTTP permits certain fields to appear multiple times or be folded under specific rules. Some fields have semantics that cannot be arbitrarily combined. Proxies, gateways, web servers, and frameworks may normalize or handle duplicate headers differently.

Errors can arise when:

- The backend and proxy pick different first/last values.
- A layer joins headers with commas when the field does not support list semantics.
- Middleware adds a header after a handler already set a value.
- A proxy rewrites Location or Host based on untrusted forwarded headers.
- A cache uses one set of headers to compute keys while the backend uses another to process requests.
- Hop-by-hop headers are forwarded improperly across proxies.

Never reflect raw request headers into responses. Do not handle duplicates manually by picking first/last values for sensitive fields. Use framework APIs and consistent proxy configurations; for single-valued headers, reject requests with multiple values or enforce clear ingress rules.

### Forwarded and X-Forwarded-*

Headers like Forwarded, X-Forwarded-Host, X-Forwarded-Proto, and X-Forwarded-For may be added by trusted proxies, yet clients can spoof them if ingress fails to strip or overwrite them. Trust these headers only when requests arrive from explicitly configured proxies with a verified proxy chain.

Do not use client-supplied forwarded hosts to build Location, absolute URLs, cookie Domains, or CORS policies. Obtain external origins from configuration or verified trusted proxy metadata.

## 11. Cache and security headers must not be input-controlled

Certain headers broadly impact users or multiple requests:

- Cache-Control governs whether responses can be stored and reused.
- Vary affects how caches differentiate response variants.
- Content-Security-Policy governs allowed sources for scripts, styles, images, and other resources.
- Strict-Transport-Security affects browser HTTPS enforcement for a domain.
- X-Content-Type-Options affects MIME sniffing.
- Referrer-Policy affects what referrer data is sent.
- Permissions-Policy restricts specific browser features.

Do not allow arbitrary query parameters or profile settings to override these headers. If the product offers privacy/cache choices, map business enums to fixed header sets. Security policies should be configured centrally, reviewed, and tested—never built from user strings.

For responses containing personal or account data, consider Cache-Control: no-store or an appropriate policy. Never let input decide whether a response is publicly cached.

## 12. Encoding and canonicalization for headers

Headers are not HTML, JavaScript, or URL bodies. Never use HTML entity encoding, JavaScript string escaping, or encodeURIComponent as a substitute for header field validation.

Several header values have dedicated grammars:

- Location is a URI-reference/URL in a redirect context.
- Content-Disposition has its own token and parameter encoding.
- Set-Cookie has specific cookie-name, cookie-value, and attribute rules.
- Access-Control-Allow-Origin is an origin or wildcard per CORS semantics.
- Cache-Control is a directive list with grammar rules.
- Content-Type is a media type with parameters.

Parse data into typed structures, check policy, and use a field-appropriate serializer/API. Canonicalization should be applied only where the field standard defines normalization; do not blindly lowercase or strip characters across all values.

When Unicode must be transmitted in headers, use standard mechanisms supported by the field and library. For filenames, use a Content-Disposition helper supporting filename*. For custom headers, define encoding and character sets explicitly; never assume all clients handle UTF-8 identically.

## 13. Example safe file download endpoint

Pseudocode:

~~~text
actor = authenticate(request)
fileRecord = loadFileWithinActorScope(request.route.fileId, actor)
authorize(actor, "download", fileRecord)

downloadName = validateDisplayFilename(fileRecord.originalName)
mediaType = determineMediaTypeFromTrustedMetadata(fileRecord)

response.setHeader("Content-Type", mediaType)
response.setHeader("X-Content-Type-Options", "nosniff")
response.setContentDisposition(
    type = "attachment",
    filename = downloadName
)
response.setHeader("Cache-Control", "private, no-store")

streamFileFromServerStorage(fileRecord.storageKey, response)
~~~

Key points:

- Download permission is checked against the actor and record.
- Display name is validated under filename policy.
- Content-Type comes from trusted metadata or content inspection, not solely client-sent extensions.
- Content-Disposition is constructed via a dedicated helper.
- Cache policy is decided by the server.
- Storage keys are server-managed; filename is never used as a path.
- Body is streamed from a controlled storage area.

## 14. Testing response header injection

Tests should verify both application-generated responses and final responses after proxies/gateways. Do not merely check whether code calls a validator.

### Test input suite

- Standalone CR, standalone LF, and CRLF sequences.
- Percent-encoded CR/LF after parser decoding.
- NUL, TAB, DEL, and other control characters per field policy.
- Quotes, backslashes, semicolons, and commas in filenames.
- Unicode, combining characters, bidi controls, and very long strings.
- URLs with userinfo, disallowed schemes, unusual ports, spoofed hosts, and relative URLs.
- Origins outside the allowlist and malformed Origin headers.
- Duplicate headers or multi-line values from requests.
- Null, missing, array, or object values where the schema expects a string.

### Test expectations

- Requests containing CR/LF in sensitive fields are rejected; not silently stripped to proceed.
- Responses contain no unexpected headers.
- Header names cannot be altered by clients.
- Location points only to policy-permitted origins/paths.
- Content-Disposition parses cleanly in browsers and filenames cannot alter header structure.
- Session cookies carry policy-compliant Secure, HttpOnly, SameSite, Path, and prefixes.
- CORS replies only with allowlisted origins; credentials are not enabled for arbitrary origins.
- Cache/security headers cannot be overridden by input.
- Proxies and backends yield consistent results for duplicate headers and forwarded metadata.
- Logs do not record tokens, cookies, or raw payloads containing control characters.

### Regression testing

After updating frameworks, reverse proxies, web servers, or HTTP libraries, re-run header tests. Behavior around rejecting invalid characters and handling duplicates can change across versions. Verify actual responses on production-like paths using synthetic data and test environments.

## 15. Common mistakes and fixes

| Mistake | Why it is unsafe | Remediation |
|---|---|---|
| Concatenating input into header values | CR/LF can break structure or be parsed differently | Reject control characters and use header APIs |
| Accepting header names from clients | Can overwrite Location, cookies, CORS, or CSP | Fixed field names or allowlist mapping |
| Filtering CR/LF only on raw strings | Encoding can yield control chars after decoding | Check values after parsing/decoding |
| Stripping CR/LF and continuing | Mutates data and hides malformed input | Reject invalid values |
| Concatenating Content-Disposition manually | Filenames have dedicated grammar and encoding | Use standard helpers supporting filename/filename* |
| Reflecting arbitrary Origin | Can open CORS to untrusted origins | Exact origin allowlist and Vary: Origin |
| Using input to build Set-Cookie | Can alter cookie name/value/attributes | Cookie API and server-configured attributes |
| Trusting X-Forwarded-Host on all requests | Clients can spoof proxy metadata | Trust only configured and verified proxies |
| Copying request headers to responses | Can leak credentials or create dangerous headers | Echo only explicitly chosen fields |
| Letting input control CSP/Cache-Control | Can weaken security or leak data via caches | Centralized policy and enum allowlist |
| Testing only handlers without proxies | Intermediaries may transform headers | Test final responses across the full stack |

## 16. Design and code review checklist

- [ ] Response header names are hardcoded or mapped via an allowlist.
- [ ] Raw request headers or full client metadata are never reflected into responses.
- [ ] Values are parsed/decoded before checking for control characters.
- [ ] CR/LF, NUL, and disallowed control characters are rejected.
- [ ] CR/LF are not silently stripped to reuse mutated values.
- [ ] Each header value is validated against the specific field's grammar and semantics.
- [ ] Location is parsed and checked for scheme, origin, host, port, and userinfo.
- [ ] Content-Disposition uses a standard helper; filenames are separated from storage paths.
- [ ] Set-Cookie uses a cookie API; session cookies have policy-required flags.
- [ ] CORS uses an exact origin allowlist; responses varying by Origin set Vary properly.
- [ ] CSP, Cache-Control, HSTS, and security headers are server-managed.
- [ ] Forwarded/X-Forwarded-* are trusted only from configured proxies.
- [ ] Duplicate headers and proxy/backend parser differences have clear policies.
- [ ] Headers/bodies are serialized by the framework; raw responses are never manually assembled.
- [ ] Logs exclude session IDs, access tokens, cookies, and raw control characters.
- [ ] Tests cover CR/LF, encoded input, filenames, redirects, CORS, cookies, caching, and proxies.

## Conclusion

Do not reflect input into HTTP response headers without validation because headers form structures governing browser, proxy, and cache behavior. Keep field names fixed, parse/decode input before validation, reject CR/LF and disallowed control characters, and use specialized APIs for headers like Location, Content-Disposition, Set-Cookie, and CORS. Never let user data override CSP, cache, or security policies; never trust forwarded metadata from unverified proxies. Verify final responses across the full stack and keep authorization, output encoding, and session management independent of header serialization.
