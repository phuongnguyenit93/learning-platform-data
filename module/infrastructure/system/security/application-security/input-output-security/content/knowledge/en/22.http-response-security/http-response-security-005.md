# Response Splitting and CRLF Injection

An HTTP response consists of a status line, a header section, a blank separator line, and a message body. If an application inserts untrusted data into response headers using string concatenation, newline characters can alter the boundaries between fields or between headers and the body. This vulnerability is commonly known as CRLF injection; when an attacker can inject additional response headers or split a single response into multiple parts in a way that downstream parsers misinterpret, it is called response splitting.

Within the `SECURITY_APPLICATION_SECURITY_INPUT_OUTPUT_SECURITY` scope, this lesson belongs to the **HTTP response security** chapter and explains how to prevent untrusted data from altering response structure. The focus is on validating header values, using framework/server APIs properly, validating URLs and cookies according to their own semantics, synchronizing proxies with origins, and testing actual responses on the wire. HTTP headers are not HTML, JavaScript, or URL components; there is no single generic encoder that replaces validation and safe header APIs.

## 1. What is CRLF and why can it alter responses?

CR (Carriage Return, U+000D) and LF (Line Feed, U+000A) are two control characters commonly used to terminate lines. In HTTP/1.1, each status/header line is delimited by CRLF; an empty CRLF line ends the header section and begins the body.

An HTTP/1.1 response has the general structure:

~~~http
HTTP/1.1 200 OK
Content-Type: text/plain
Cache-Control: no-store

Response body content
~~~

If a dynamic value is concatenated directly into a header and contains CR or LF, a parser may treat the following text as a new field line or terminate the header section prematurely. Consequently, data intended to be a single header value can alter the response structure.

Percent-encoding can represent CR and LF as %0D and %0A. If the application decodes data before inserting it into a header, these control bytes can emerge after the decode step. Therefore, checking only the raw string is insufficient when the pipeline includes URL or form decoding.

**Core rule: untrusted data must never be permitted to introduce CR or LF into header values.** Use the framework/server's response header API, keep header names fixed, validate values against the field's semantics, and let the HTTP stack serialize the response.

## 2. Response splitting and security impacts

Response splitting occurs when input alters response boundaries observed by clients or intermediaries. Depending on the protocol, server, proxy, and cache, consequences can include:

- **Header injection:** injecting unintended fields such as Location, Set-Cookie, or Cache-Control.
- **Response splitting:** causing a parser to interpret remaining data as part of another response or a new response.
- **Cache poisoning:** intermediary caches store content or metadata not corresponding to the intended request, later serving it to other users.
- **Open redirect or misrouting:** data injected into Location alters the redirect destination.
- **Cookie injection:** setting or modifying cookies stored by the browser, affecting sessions or user state.
- **Content-type confusion:** modifying Content-Type or related headers so the browser interprets the body differently than intended.
- **Log/monitoring confusion:** systems logging split response lines or headers, distorting investigations and alerts.

Exploitability depends on the stack. Many modern HTTP servers and frameworks reject CR/LF in header values, yet application code might still craft raw responses, use legacy libraries, forward headers through proxies, or write data to another protocol. Never deduce that because a current API blocks CRLF, every code path and intermediary is safe.

## 3. Data sources that commonly enter response headers

Response headers are frequently populated from request data, databases, or external services:

| Header or location | Potential data sources | Risk |
|---|---|---|
| Location | Query parameters, route state, user-chosen URLs | CRLF injection, open redirect, disallowed schemes. |
| Set-Cookie | Session metadata, cookie names/values, domain/path | Cookie injection or altered cookie attributes. |
| Content-Disposition | Uploaded filenames or user-supplied download names | Field injection, broken filenames, or altered browser file handling. |
| Custom X-* headers | Tenant, user label, tracing, or integration data | Creating new fields or overwriting metadata. |
| Content-Type | Content type declared by client or storage metadata | Browser interprets body under the wrong content type. |
| Link / Refresh | URLs provided by application or users | Out-of-policy navigation or preloading. |
| Server-Timing / tracing | Span names and descriptions from input | Field value injection, log/monitoring pollution. |

Even data persisted in a database may originate from users. Never treat persisted data as trusted when constructing headers.

## 4. Do not concatenate strings to build raw responses

A dangerous pattern is manually assembling the status line or header block:

~~~js
// Unsafe: manually concatenating data into HTTP response text.
const rawResponse =
  "HTTP/1.1 302 Found\r\n" +
  "Location: " + destination + "\r\n" +
  "Content-Length: 0\r\n\r\n";
~~~

When destination contains CR/LF after decoding or transformation, the response structure can be compromised. Never build HTTP responses by string concatenation unless implementing a dedicated, reviewed, fully protocol-compliant HTTP stack.

In normal applications, use framework/server APIs:

~~~js
res.status(302);
res.setHeader("Location", validatedLocation);
res.end();
~~~

This API helps the server manage serialization and reject certain invalid header values. However, it does not replace application policy: validatedLocation must still be parsed, checked for scheme/origin, and checked for CR/LF per the field contract. Never rely solely on framework exceptions as your only validation layer.

## 5. Properly checking CR/LF and control characters

For data used in header values, at minimum reject CR and LF. Stricter policies may reject other control characters depending on the field and library. HTTP field values have specific rules; some cases allow HTAB in whitespace, though applications should not allow control characters without clear justification.

Example simple validator for application-controlled header values:

~~~js
function requireSafeHeaderValue(value) {
  if (typeof value !== "string") {
    throw new TypeError("Header value must be a string");
  }

  if (/[\r\n]/.test(value)) {
    throw new TypeError("Header value must not contain CR or LF");
  }

  // Illustrative policy: reject C0 controls and DEL.
  if (/[\u0000-\u0008\u000B\u000C\u000E-\u001F\u007F]/.test(value)) {
    throw new TypeError("Header value contains disallowed control characters");
  }

  return value;
}
~~~

This is an example application policy, not a general HTTP parser. Some fields have grammars permitting HTAB in whitespace positions; the regex above preserves HTAB while rejecting other controls. Check the rules of the specific field and server API. Do not strip CR/LF and proceed if removal changes semantics; rejection is usually clearer.

### 5.1. Decode before checking when the contract requires decoding

If a value comes from query parameters, forms, or URL components, determine whether the framework has already decoded it. URLSearchParams generally returns query values decoded under form semantics; do not automatically decode a second time. If the application explicitly accepts an encoded component, decode exactly once with a strict decoder, handle malformed encoding errors, and then check for CR/LF.

~~~js
function decodeAndValidateHeaderInput(rawValue) {
  let decoded;
  try {
    decoded = decodeURIComponent(rawValue);
  } catch {
    throw new TypeError("Invalid encoded value");
  }
  return requireSafeHeaderValue(decoded);
}
~~~

This function is suitable only when rawValue is genuinely an undecoded URL component. Do not apply it to framework-parsed values or full URLs. Double decoding can turn remaining percent sequences into CR/LF at a later tier; the pipeline must have a single decode owner and never re-decode after policy enforcement.

### 5.2. Do not replace CRLF with an empty string as a generic fix

Some code attempts to strip CR and LF with replace and continue. This can produce a value different from what the user sent, altering filenames, URLs, or identifiers. It also fails to address encoding issues, parser discrepancies, or other control characters.

For header values, reject inputs containing CR/LF and return a stable validation error. If business logic genuinely requires multiline text, do not place that content in HTTP headers; put it in the response body with an appropriate content type and output encoding.

## 6. Handle each header type according to its own semantics

Not every header needs only CR/LF checking. Values must be validated against the field's purpose.

### 6.1. Location and redirects

Location holds a URI reference. If a URL originates from a user, parse it with a URL API, enforce a scheme/origin/host allowlist, and only then set the response header. CR/LF checks prevent header injection; URL policies prevent open redirects or disallowed schemes.

~~~js
function validateRedirectTarget(rawTarget, requestOrigin) {
  const target = new URL(rawTarget, requestOrigin);
  const allowedOrigins = new Set([requestOrigin]);

  if (target.protocol !== "https:") {
    throw new Error("Only HTTPS is allowed");
  }
  if (!allowedOrigins.has(target.origin)) {
    throw new Error("Redirect target is not allowed");
  }
  if (target.username !== "" || target.password !== "") {
    throw new Error("Userinfo is not allowed");
  }

  return target.href;
}

const locationValue = validateRedirectTarget(userProvidedTarget, req.protocol + "://" + req.get("host"));
res.setHeader("Location", requireSafeHeaderValue(locationValue));
~~~

This example illustrates a same-origin HTTPS policy. In production, do not build a trusted origin from an arbitrary Host header; take the origin from trusted configuration or a verified, properly configured proxy. If the application permits multiple destinations, use an exact allowlist. Never use startsWith or substring matching to validate hostnames.

### 6.2. Set-Cookie

Cookies have dedicated syntax and attributes. Do not manually concatenate Set-Cookie strings from input:

~~~js
// Avoid manual cookie header string concatenation.
res.setHeader(
  "Set-Cookie",
  "session=" + sessionValue + "; Path=/; HttpOnly; Secure"
);
~~~

Prefer the framework's cookie API or a dedicated library to encode cookie values and configure attributes:

~~~js
res.cookie("session", sessionValue, {
  httpOnly: true,
  secure: true,
  sameSite: "lax",
  path: "/"
});
~~~

Cookie names and values must still conform to cookie grammar; never let users control cookie names or attributes. Attributes like Domain, Path, SameSite, Secure, and HttpOnly should be decided by the application. When setting multiple cookies, keep each Set-Cookie as a separate header field; do not join them with commas.

### 6.3. Content-Disposition and filenames

Download filenames are commonly set in Content-Disposition. Never concatenate raw filenames into the header because filenames may contain quotes, CR/LF, separators, or Unicode characters. Use an RFC 6266/RFC 8187 Content-Disposition library or framework API that supports UTF-8 filename* and an appropriate fallback.

Filenames should be validated per business rules: enforce length limits, reject path separators, control characters, and reserved names; never use client-sent filenames as storage paths. A filename encoder is not the same as an HTML attribute encoder or URL query encoder.

### 6.4. Custom headers and tracing

Custom header names must be fixedly defined by the application. Never take header names from request parameters or tenant data. Values must enforce length limits, reject or strip control characters per policy, and exclude secrets when unnecessary.

For tracing metadata, use instrumentation libraries rather than manually concatenating trace IDs or span descriptions into raw headers. Validate ID formats and enforce size limits; avoid placing user content in baggage without bounds and security policies.

## 7. HTTP/1.1, HTTP/2, and HTTP/3

### 7.1. HTTP/1.1

HTTP/1.1 represents headers as text lines terminated by CRLF. This is where CRLF injection and response splitting are most directly manifested. If a raw response contains CR/LF in an unvalidated value, parsers can interpret it as a field or message boundary.

Modern HTTP servers usually validate header values before serializing. However, code using raw sockets, legacy libraries, reverse proxies, or gateways may behave differently. Tests must inspect actual wire responses and how intermediaries parse them.

### 7.2. HTTP/2 and HTTP/3

HTTP/2 and HTTP/3 transmit headers as binary field sections rather than CRLF-delimited text lines on the wire as in HTTP/1.1. This changes direct exploitation mechanics but does not eliminate the need to validate header values. APIs may translate requests/responses between HTTP/2/3 and HTTP/1.1; intermediaries may serialize fields to HTTP/1.1 on another hop.

Therefore:

- Continue rejecting CR/LF in header values via application policy and server APIs.
- Use standard header APIs; never manually construct protocol blocks.
- Test gateways/proxies when translating between HTTP versions.
- Verify translated responses do not introduce ambiguous fields or messages.
- Never treat running HTTP/2/3 at the edge as an excuse to skip validation if origins or downstreams speak HTTP/1.1.

## 8. Distinguishing response splitting from request smuggling

These issues are related because both can exploit parser discrepancies or message boundaries, but they are not identical:

| Issue | Data direction | Focus |
|---|---|---|
| Response splitting / CRLF injection | Data affects the response the server sends to clients/intermediaries | Injecting or altering response headers, or status/body boundaries. |
| Request smuggling | Requests are interpreted differently by proxy and origin | Disagreement over request body boundaries or message framing. |
| Log injection | Data alters log line structure | Corrupting logs, alerts, or investigations. |

A response splitting bug can affect caches or browsers; request smuggling typically involves how tiers parse requests. Never use the terms interchangeably in tickets or reports. Both require testing across the entire proxy chain.

## 9. Logging and response metadata

Header values can contain tokens, cookies, emails, URLs with sensitive queries, or personal data. When logging response headers:

- Redact Authorization, Set-Cookie, Cookie, and tokens.
- Do not log raw CR/LF or control characters as if they were new log lines; use a structured logger and escape data per log format.
- Limit log field lengths and total event sizes.
- Log the header type and validation status rather than the full value when unnecessary.
- Prevent exceptions containing raw input from being logged verbatim.

Log injection differs from response splitting, yet both can stem from a value containing CR/LF. Validating at boundaries and encoding on log output preserves log integrity, while header APIs protect responses.

## 10. Safe error handling

If a header value is invalid:

1. Reject the operation that constructs the response header.
2. Return an error per the application contract, without reflecting raw input into error headers or unencoded response bodies.
3. Never fall back to raw response concatenation.
4. Log redacted metadata, including route, field type, and validation failure reason.
5. Ensure no partial response headers have been sent before the error is detected if the framework allows checking prior to committing headers.

Once headers are flushed to the socket, the server cannot modify the committed response. Therefore, validate and prepare all dynamic headers before streaming the body. If an error is detected after headers commit, terminate the response/stream via the server API; never attempt to inject a second response onto the same connection.

## 11. Testing CRLF injection and response splitting

Testing must verify actual headers emitted by the server and how clients/proxies parse responses. Unit-testing that a validator returns false is insufficient; another call site might bypass the validator or use a raw API.

### 11.1. Test vectors

In an isolated test environment, craft values containing:

- Standalone CR, standalone LF, and CRLF.
- Percent-encoded CR/LF in URL or form sources when code paths decode data.
- Double-encoded sequences to verify no extra decoding tier exists.
- CR/LF at the beginning, middle, and end of strings.
- Quotes, tabs, and other control characters per field policy.
- Unicode and long filenames.
- Absolute URLs, relative URLs, unusual schemes, and lookalike hostnames.

Never send response splitting test payloads to production services or shared systems. Use synthetic data and isolated test browsers/clients containing no real sessions or sensitive information.

### 11.2. Test matrix

| Area | Test case | Expected outcome |
|---|---|---|
| Header validator | CR, LF, CRLF in values | Rejected before setting header. |
| Decode pipeline | %0D%0A and double-encoded variants | Decoded once per contract; policy runs on decoded value. |
| Raw response | Dynamic headers from query/database | No unexpected field lines appear. |
| Location | Unusual schemes, external origins, userinfo, and CRLF | Only allowlisted destinations are accepted. |
| Set-Cookie | Cookie name/value with delimiters or controls | Cookie API handles properly; no new attributes or fields created. |
| Content-Disposition | Filenames with quotes, Unicode, separators, and CRLF | Valid header; filename cannot inject fields or traverse paths. |
| Custom headers | Dynamic header names, oversized values, or controls | Fixed names; invalid values rejected. |
| HTTP/1.1 | Actual response on the wire | Correct header/body boundary; no unintended split responses. |
| HTTP/2/3 conversion | Response downgraded through gateway to HTTP/1.1 | No CRLF or field ambiguity after translation. |
| Proxy/cache | Response through CDN/reverse proxy and cache tests | No caching of wrong content or metadata across requests. |
| Streaming | Header errors before and after commit | No second response injected; stream closes via server API. |
| Logging | Input containing CR/LF and secrets | Logs retain structure, redact secrets, and bound size. |

### 11.3. Regression tests at every call site

Locate every place setting Location, Set-Cookie, Content-Disposition, and custom headers. For each site, verify:

- Header names are constants or allowlisted.
- Values are validated according to field semantics.
- CR/LF cannot pass through after decoding or normalization.
- Framework APIs are used instead of raw response serialization.
- Tests cover success, error, redirect, and streaming response paths.

Re-run regression tests after upgrading frameworks or servers because invalid header rejection behavior can shift across versions. Test in staging environments with production-like proxies.

## 12. Common implementation mistakes

| Mistake | Consequence | Remediation |
|---|---|---|
| Concatenating raw input into response lines | Can inject fields or alter response boundaries. | Use the HTTP framework/server header API. |
| Checking CR/LF only before decoding | Encoded CR/LF can appear after decoding. | Define decode boundaries, decode once, then validate. |
| Decoding multiple times | Can turn percent sequences into control characters downstream. | One decode owner; never re-decode after policy enforcement. |
| Stripping CR/LF and proceeding | Alters data and masks invalid input. | Reject according to header value policy. |
| Trusting frameworks to block every case | A raw API or intermediary may still be vulnerable. | Validate in the application and test end-to-end. |
| Using HTML encoding for headers | Wrong context encoder; does not address CRLF semantics. | Validate header grammar and use specialized APIs. |
| Building Set-Cookie via string concatenation | Delimiters or attributes can be altered. | Use cookie APIs/dedicated libraries. |
| Using raw filenames in Content-Disposition | Header injection or broken filename parsing. | Use RFC-compliant builders and validate filenames. |
| Validating Location with prefix checks | May accept unintended hostnames or schemes. | Parse URLs and enforce exact origin allowlists. |
| Testing only the origin directly | Misses proxy/cache behavior or protocol downgrades. | Test across the entire deployment path. |

## 13. Design and review checklist

1. Is untrusted data concatenated into raw HTTP responses anywhere?
2. Are header names fixed or restricted to an application-managed allowlist?
3. Are header values rejected if they contain CR, LF, or disallowed control characters?
4. If data is percent-decoded, does validation run after exactly one decode pass?
5. Can any downstream tier re-decode or re-normalize after policy enforcement?
6. Is Location parsed and checked for scheme/origin/host using URL policy?
7. Does Set-Cookie use a cookie API with application-controlled attributes?
8. Does Content-Disposition use a standards-compliant builder and safe filename handling?
9. Are dynamic headers prepared and validated before response headers commit?
10. Are HTTP/2/3 downgrades or proxies tested as part of the pipeline?
11. Do logs escape CR/LF, redact secrets, and bound sizes?
12. Do regression tests cover raw responses, browsers/clients, caches, and all call sites?

Response splitting is prevented when data cannot alter response structure. Keep header names under application control, reject CR/LF in values, decode at the right tier before applying policy, and use specialized APIs for redirects, cookies, and filenames. Test actual responses across proxies and protocol conversions to verify that no unintended fields or messages are produced.
