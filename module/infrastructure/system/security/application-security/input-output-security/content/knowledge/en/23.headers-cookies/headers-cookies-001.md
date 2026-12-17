# Validate Header Values Before Creating Responses

HTTP response headers are metadata that control how clients, proxies, caches, and browsers process a response. If an application inserts untrusted data into a header without validation, newline characters can split one header into multiple lines or inject a new header. This vulnerability is commonly known as HTTP response splitting or header injection. Even when modern frameworks reject certain dangerous characters, an application still needs to define which headers are allowed to be created and which values are valid for each header.

In untrusted data control, header value validation must take place before calling the response-creation API. Keep header names fixed, select values from an allowlist whenever possible, check the grammar specific to each header, and use dedicated APIs for cookies, URLs, or Content-Disposition. A string that contains no CR/LF can still be semantically dangerous if it sets a redirect to an unfamiliar host, reflects an arbitrary Origin, or alters the caching policy.

## 1. Header Injection and Response Splitting

HTTP headers are transmitted as lines of metadata before the body. Each header line ends with CRLF (`\r\n`); an empty line separates the header section from the body. If user-controlled data is concatenated directly into a header value and contains line-delimiter characters, that data can alter the structure of the response.

Example of an insecure design:

~~~js
app.get('/download', (req, res) => {
  const filename = req.query.name;
  res.setHeader('Content-Disposition', `attachment; filename="${filename}"`);
  res.send(fileBytes);
});
~~~

If `filename` contains CR/LF, or if quotes and parameter syntax are not handled properly, the value can break the header structure. Depending on the server, framework, proxy, and client, consequences may include:

- Adding unexpected headers, such as cache-control headers or cookies.
- Causing response splitting, making data after the CRLF be interpreted as another header or response.
- Poisoning shared caches if the response is split or the cache key/metadata is altered.
- Injecting or modifying cookies, affecting login sessions or user state.
- Creating redirects to unintended destinations if the `Location` value is not validated.
- Distorting logs, monitoring, or how a proxy interprets the response.

Not every header injection produces a second response in every protocol or server. However, merely having a value corrupt metadata or alter client behavior is already a security and response-integrity flaw.

## 2. What Data Can Enter a Response Header?

Untrusted data sources often do not originate directly inside the handler that creates the response. They can come from:

- Query parameters or path parameters, such as filenames, report names, or return URLs.
- Fields in forms, profiles, tenant settings, or user-stored content.
- Filenames and metadata of uploaded files.
- Values from a database, cache, message queue, or search index.
- Request headers such as `Origin`, `Referer`, `User-Agent`, or `X-Forwarded-*`.
- Data from upstream services, webhooks, or partner systems.
- Display names, languages, locales, or tenant-managed configurations.

Data does not become trustworthy merely because it has been stored in a database or received from an internal service. Treat any value originating outside the trust boundary as untrusted until it is validated for its intended use.

## 3. Distinguishing Header Names and Header Values

Header names and header values have different rules. A header name must follow HTTP token syntax; do not let users choose arbitrary header names. A header name should be a constant in code or a defined enum choice.

Do not do the following:

~~~js
res.setHeader(req.query.headerName, req.query.headerValue);
~~~

Instead, select fixed header names:

~~~js
const responseHeaders = {
  'X-Report-Format': 'csv',
  'Cache-Control': 'private, no-store'
};

for (const [name, value] of Object.entries(responseHeaders)) {
  res.setHeader(name, value);
}
~~~

The example above uses names and values controlled by the application. If a value comes from a dynamic source, separate validation is needed before placing it into the object. Do not use an object containing user-supplied keys to call `setHeader`.

HTTP field values also have a grammar. CR (`\r`) and LF (`\n`) must not appear inside a field value. Other control characters should also be rejected for normal application data; if a header has special rules, use a dedicated parser/serializer instead of manually inserting control characters.

## 4. Rejecting CR/LF and Control Characters Before Setting Headers

For plain text values, check for CR, LF, NUL, and control characters before passing them to the framework. Violating input should be rejected rather than stripping CR/LF and continuing, because silent modification can produce a value different from what the user sent and mask bugs at the calling layer.

Node.js example:

~~~js
function validatePlainHeaderValue(value, maxBytes = 1024) {
  if (typeof value !== 'string') {
    throw new TypeError('Header value must be a string');
  }

  // Reject all C0 controls and DEL, including CR, LF, and TAB.
  if (/[\x00-\x1F\x7F]/.test(value)) {
    throw new Error('Header value contains control characters');
  }

  if (Buffer.byteLength(value, 'utf8') > maxBytes) {
    throw new Error('Header value is too long');
  }

  return value;
}

const label = validatePlainHeaderValue(userProvidedLabel, 120);
res.setHeader('X-Display-Label', label);
~~~

This is a validator for custom plain-text headers with a conservative policy. It is not a universal validator for every header: `Location`, `Content-Disposition`, `Set-Cookie`, `Cache-Control`, and CORS require separate semantic checks. For Unicode data, determine the representation supported by the header; do not insert raw Unicode directly into a header that requires ASCII format.

Node.js and many modern frameworks automatically reject certain invalid characters in headers. That is a last line of defense, not a replacement for application-level validation. Relying on runtime exceptions can cause 500 errors, noisy logs, or inconsistent behavior when changing frameworks or proxies.

## 5. Validating by Header Type

There is no single escape function that turns every string into a safe value for every header. You must determine the purpose of the header and apply the corresponding grammar:

| Header | Primary Risk | Appropriate Control |
|---|---|---|
| `Location` | Redirect to a disallowed scheme/host/port | Parse URL, allowlist origins, or allow only same-origin local paths |
| `Content-Disposition` | Filename breaks parameter syntax or causes path confusion | Use a header-building library; control filename and use RFC 8187 for Unicode |
| `Set-Cookie` | Injecting delimiters/attributes or altering cookie scope | Use a cookie API; control name/value and fixed attributes |
| `Content-Type` | Unwanted media type/parameters or response sniffing | Select from server configuration; do not reflect input |
| `Cache-Control` | Altering caching policy | Use fixed directives or a configuration enum |
| CORS headers | Allowing untrusted origins to read responses | Match Origin against an exact allowlist |
| Security headers | Weakening CSP, HSTS, or protection policies | Values configured by the application; do not accept from client |
| Custom headers | CR/LF, control chars, or invalid format | Fixed name, narrow grammar, byte limit |

## 6. Location: Preventing Header Injection and Open Redirects

The `Location` header is commonly used for redirect responses. Stripping CR/LF alone is not enough: a completely valid URL can still point to a phishing website or a disallowed scheme.

If redirecting internally only, prefer a route key or a same-origin local path. Parse using a URL API with a fixed base origin configured by the application, reject protocol-relative URLs, and verify that the final origin remains the application origin.

Example:

~~~js
const APP_ORIGIN = 'https://app.example.com';

function validateLocalRedirect(raw) {
  if (typeof raw !== 'string' || !raw.startsWith('/') || raw.startsWith('//')) {
    throw new Error('Only local root-relative paths are allowed');
  }

  if (/[\x00-\x1F\x7F]/.test(raw) || raw.includes(String.fromCharCode(92))) {
    throw new Error('Invalid redirect characters');
  }

  const base = new URL(APP_ORIGIN);
  const target = new URL(raw, base);
  if (target.origin !== base.origin || target.username || target.password) {
    throw new Error('Redirect must remain on the application origin');
  }

  return target.pathname + target.search + target.hash;
}

app.get('/continue', (req, res) => {
  try {
    return res.redirect(303, validateLocalRedirect(req.query.next));
  } catch {
    return res.redirect(303, '/');
  }
});
~~~

The example uses a fixed base origin rather than taking it from an unvalidated `Host` or `X-Forwarded-Host`. If redirecting to a partner website is required, parse the URL and strictly allowlist the scheme, hostname, and port; do not use prefix or substring matching.

## 7. Content-Disposition and Filenames

`Content-Disposition` is commonly used to instruct the browser to display or download a resource. The filename may come from an upload, a report name, or user data. Do not concatenate the filename directly into the header string because the filename may contain quotes, semicolons, control characters, or Unicode characters.

Key considerations:

- Use a dedicated library to build `Content-Disposition`, such as the `content-disposition` package in Node.js.
- Do not use a client-submitted filename as a filesystem path; generate a separate server-created storage name.
- Strip path components according to platform rules and limit the length of the display filename.
- Use the `filename*` parameter per RFC 8187 when Unicode representation is needed; do not manually percent-encode the entire header.
- If legacy client support is needed, the library can generate an ASCII fallback `filename`; verify library behavior and target clients.
- Do not treat the filename as the source for determining the file's actual Content-Type.

Example using the `content-disposition` library:

~~~js
import contentDisposition from 'content-disposition';

const downloadName = validateDownloadName(userRequestedName);
res.setHeader(
  'Content-Disposition',
  contentDisposition(downloadName, { type: 'attachment' })
);
~~~

`validateDownloadName` must check the type, length, control characters, and the product's filename rules. The library handles serialization of the header parameters; you still need to restrict the name, check file access permissions, and use a server-managed storage path.

## 8. Set-Cookie: Using the Cookie API Instead of String Concatenation

`Set-Cookie` has its own syntax and each cookie is a separate header. Do not concatenate cookies into an arbitrary string or join multiple cookies with commas like ordinary list headers.

Use the cookie API of the framework or a vetted library:

~~~js
res.cookie('session', sessionToken, {
  httpOnly: true,
  secure: true,
  sameSite: 'lax',
  path: '/',
  maxAge: 30 * 60 * 1000
});
~~~

The cookie name, value, and attributes must be created according to server policy. Do not let users determine `Domain`, `Path`, `SameSite`, `Secure`, or `HttpOnly` via free-form input. If a per-tenant domain is needed, select it from a configured domain list and verify domain boundaries; do not reflect the Host header.

Cookie values must follow the cookie-octet grammar or be encoded by the cookie API. Avoid storing arbitrary sensitive data in cookies without appropriate protection. For session identifiers, use a sufficiently strong random token containing no personal information and with a controlled lifecycle.

If multiple cookies need to be sent, call the cookie API multiple times or use an API that supports an array of `Set-Cookie` headers. Do not join multiple `Set-Cookie` values with a comma; commas can appear in expiration date attributes and are not a safe way to combine them.

## 9. CORS and Headers Derived from Requests

A dangerous pattern is reflecting the raw request `Origin` directly into `Access-Control-Allow-Origin`:

~~~js
// Do not use this arbitrary reflection pattern.
res.setHeader('Access-Control-Allow-Origin', req.get('Origin'));
res.setHeader('Access-Control-Allow-Credentials', 'true');
~~~

The proper approach is to match the origin against a configured allowlist:

~~~js
const allowedOrigins = new Set([
  'https://app.example.com',
  'https://admin.example.com'
]);

const requestOrigin = req.get('Origin');
if (requestOrigin && allowedOrigins.has(requestOrigin)) {
  res.setHeader('Access-Control-Allow-Origin', requestOrigin);
  res.setHeader('Access-Control-Allow-Credentials', 'true');
  res.setHeader('Vary', 'Origin');
}
~~~

In practice, use CORS middleware configured with an allowlist, standard-compliant origin parsing, and consistent preflight handling. Do not reflect unapproved origins; do not use `*` together with credentials. `Origin` is request data, not trustworthy proof of the client.

Headers such as `X-Forwarded-Host`, `X-Forwarded-Proto`, and `Forwarded` should also only be trusted when the request comes from an explicitly configured proxy. If using them to build absolute URLs or redirects, configure trusted proxies accurately and check hosts against an allowlist.

## 10. Content-Type, Cache-Control, and Security Headers

For `Content-Type`, prefer a value determined by the route or serializer. Do not reflect an arbitrary `Content-Type` from the request or filename. When returning JSON, use a JSON serializer and a defined media type; when returning a file, determine the content type using an appropriate server-side process.

For `Cache-Control`, use directives chosen by the application based on the response type, such as `private, no-store` for sensitive data. Do not allow input to control directives like `public`, `max-age`, or `no-store` without a policy. An incorrect cache policy can cause personal data to be stored in a shared cache.

Security headers such as `Content-Security-Policy`, `Strict-Transport-Security`, `X-Content-Type-Options`, `Referrer-Policy`, and `Permissions-Policy` should be generated from application configuration. Do not let request parameters or database content overwrite them. For dynamic CSP with a nonce, generate a random nonce server-side and use the same nonce consistently for the response; do not accept a nonce from the client.

Do not manually generate hop-by-hop headers such as `Connection`, `Keep-Alive`, `Transfer-Encoding`, or `Upgrade` in normal application code. Proxies and HTTP servers are responsible for managing framing/connections; HTTP/2 and HTTP/3 also have specific restrictions on connection-specific headers.

## 11. Header Values with Unicode and Custom Encodings

Not every header accepts raw Unicode. Some runtime APIs restrict header values to Latin-1 bytes or reject out-of-range characters; the protocol also defines how non-ASCII parameters are represented.

For filenames or parameters requiring Unicode, use an appropriate standard such as RFC 8187 `filename*` via a header-building library. Do not insert raw UTF-8 bytes into a header string and do not percent-encode the entire value if the grammar only allows encoding a single parameter.

If an application header only needs an identifier, status code, or token, choose a narrow ASCII allowlist such as `[A-Za-z0-9._-]`. If Unicode text is needed, identify the standard supported by the header/parameter and use the corresponding serializer. Enforce size limits by bytes after encoding, not solely by character count.

## 12. Where to Validate and How to Respond to Errors

Validation should occur right before creating the header, close to the sink, so every code path is protected. Early validation at the API boundary can be used, but do not rely on a single check at a form or database layer.

A good workflow:

1. Define fixed header names in code or an enum.
2. Identify the source and purpose of the value.
3. Select the grammar/serializer specific to that header.
4. Reject CR/LF, control characters, and values exceeding limits.
5. Perform semantic checks: URL origin, cookie attributes, cache directives, or CORS origin.
6. Build the response using framework APIs; do not manually concatenate raw HTTP responses.
7. Handle validation errors by returning an appropriate 4xx response or using a defined safe default value.
8. Log the error code and request ID; do not log tokens or full sensitive values.

If a value is invalid, it is usually best to reject the request or ignore an optional feature using a clear default. Do not strip CR/LF and use the altered value if doing so could change a redirect target, filename, or security policy.

Do not return raw parser/runtime errors to the client. Frameworks may throw a `TypeError` when setting an invalid header; catch errors in an appropriate middleware, classify them as client or internal errors based on the data source, and do not expose stack traces.

## 13. Common Implementation Mistakes

| Insecure Practice | Risk | Proper Handling |
|---|---|---|
| Concatenating input into a header string | CR/LF can cause header injection | Reject control characters and use header APIs |
| Relying solely on the framework to reject CR/LF | Runtime errors, inconsistent behavior, or semantically invalid headers still slip through | Validate at the application layer and per header |
| Stripping CR/LF and continuing | Hides invalid input and can produce unintended values | Reject violating input |
| Letting clients choose the header name | Can overwrite security headers or inject unexpected headers | Use fixed/allowlisted header names |
| Checking only CR/LF for Location | A valid URL can still be an open redirect | Parse the URL and allowlist scheme/origin/port |
| Concatenating Content-Disposition filenames manually | Quotes, semicolons, and Unicode break the grammar | Use an RFC-compliant header-building library |
| Joining multiple Set-Cookie values with commas | Incorrect semantics and can corrupt cookies | Use cookie APIs/multiple Set-Cookie fields |
| Reflecting Origin into CORS responses | Allows unauthorized origins to read responses | Match origin exactly against an allowlist |
| Using the Host header to build absolute links | Host header injection creates malicious links | Use a public origin from trusted configuration |
| Letting input alter CSP/Cache-Control | Weakens protection or caches sensitive data | Use fixed policies or configuration enums |

## 14. Testing Response Headers

Testing must verify both the rejection of invalid values and the correct header generation for valid values. Do not check only the response status; inspect the final headers after passing through the framework and proxy in the test environment.

Useful test cases:

- Values containing CR, LF, CRLF, NUL, TAB, and DEL.
- Very long strings, Unicode, non-Latin-1 characters, and invalid byte encodings.
- Filenames with quotes, semicolons, slashes, backslashes, trailing dots, and Unicode characters.
- `Location` with valid local paths, protocol-relative URLs, absolute URLs outside the allowlist, userinfo, and different ports.
- CORS Origin matching the allowlist, unfamiliar origins, `null`, origins with different ports, and duplicate headers.
- Cookie values with delimiters, multiple cookies, SameSite/Secure/HttpOnly attributes, and out-of-policy domains.
- Cache-Control and security headers not being overwritten by request parameters or stored data.
- Verifying that proxies do not merge, normalize, or interpret headers differently from the application.

For CR/LF tests, verify that the application rejects the input and does not create any unexpected extra response headers. Do not just assert a framework exception; check the actual response and ensure logs do not contain line-control data.

## 15. Implementation Checklist

- [ ] Header names are constants or enums managed by the application; arbitrary header names are not accepted from clients.
- [ ] Values are validated before calling `setHeader`, `append`, `cookie`, or equivalent APIs.
- [ ] CR, LF, NUL, and control characters are rejected per policy; never silently stripped to continue.
- [ ] Byte-length limits are enforced for each header.
- [ ] Dedicated grammars/serializers are used for `Location`, `Content-Disposition`, `Set-Cookie`, CORS, and custom headers.
- [ ] For `Location`, URLs are parsed and origins checked; route keys or same-origin local paths are preferred.
- [ ] For filenames, a Content-Disposition library is used and storage filenames are separated from display filenames.
- [ ] For cookies, the cookie API is used; Secure, HttpOnly, SameSite, Path, and Domain are set by configuration.
- [ ] For CORS, origins are strictly allowlisted; arbitrary Origins are not reflected and wildcards are not used with credentials.
- [ ] CSP, HSTS, Cache-Control, and security headers are kept in server-controlled configuration.
- [ ] Hop-by-hop headers or HTTP framing are not manually managed in application code.
- [ ] Tests cover CR/LF, control chars, Unicode, long headers, unfamiliar URLs, special filenames, cookies, and proxy behavior.
- [ ] Validation errors and request IDs are logged with redaction; tokens, cookies, or credentials are never logged.

Validating header values before creating a response is a control at the data output boundary. Keep header names fixed, reject CR/LF and control characters, and then validate the grammar and semantics specific to each header. Use a URL parser for redirects, a library for Content-Disposition, a cookie API for Set-Cookie, and an allowlist for CORS. This approach prevents untrusted data from altering the structure or policy of an HTTP response.
