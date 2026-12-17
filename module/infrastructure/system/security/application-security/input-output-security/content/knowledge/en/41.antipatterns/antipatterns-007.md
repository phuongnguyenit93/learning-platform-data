# Reflecting Input into Response Headers or Error Responses

Data in a request does not become trustworthy simply because the server is preparing to send a response. When an application takes a query parameter, path, header, filename, or error message from input and places it directly into a response header, a single value can alter the structure of the HTTP response. If data is placed into an error body without context-appropriate serialization, the application can introduce XSS, leak internal information, or allow an attacker to control displayed content.

Two common bug classes are **response header injection** and **unsafe error reflection**. Header injection happens when input controls a header name or value, especially when CR/LF or invalid characters are present. Error reflection happens when the server returns raw input, exceptions, SQL errors, filesystem paths, or stack traces to the client. Both stem from treating untrusted data as approved syntax or messages.

The safe design keeps header names fixed, derives values from policy and validated data, uses framework/library APIs to serialize headers, maps internal errors to a stable response contract, and never echoes raw input or exceptions. If user-supplied data must appear in a response body, encode it properly for the exact context such as JSON, HTML, or URL.

## Learning Outcomes

After this lesson, you can:

- Explain response header injection and HTTP response splitting.
- Identify input sources commonly reflected into headers or error responses.
- Keep header names fixed and validate values against specific grammars/policies.
- Handle `Location`, `Content-Disposition`, `Set-Cookie`, CORS, and request IDs safely.
- Design error responses with stable error codes without exposing stack traces or sensitive data.
- Distinguish JSON serialization from HTML output encoding.
- Handle validation errors without echoing raw values.
- Test CR/LF, control characters, header duplication, proxy behavior, and error disclosure.

## 1. Why Reflecting Input into Responses Is Dangerous

An HTTP response consists of a status line, header fields, and a body. Headers have a strict structure: each field has a name and value, separated by CRLF in HTTP/1.1. If an application concatenates input into header strings or uses unvalidated input as a value, control characters can break intended boundaries.

Anti-pattern example:

~~~javascript
// Unsafe: request query is reflected into a response header
response.setHeader("X-Search-Term", request.query.q);
~~~

If `q` contains invalid characters, the application may raise a header error or emit a response different from what was intended. Some frameworks reject CR/LF inside `setHeader`; older layers, custom adapters, or proxies may behave differently. Never rely on a current library throwing an exception as a substitute for an input policy.

Another anti-pattern:

~~~javascript
// Unsafe: raw input is concatenated into response text
response.end("Search failed for: " + request.query.q);
~~~

If the body is HTML or rendered as HTML, input can become markup. Even when the body is JSON, manual string concatenation can break JSON syntax or alter data. Error messages can also expose sensitive values, query contents, internal paths, or dependency details.

### Potential Risks

- Response header injection or response splitting.
- Cache poisoning or corrupting how proxies parse responses.
- Open redirect when input controls `Location`.
- XSS when raw errors/inputs render in HTML.
- Leakage of stack traces, SQL, table/column names, file paths, hostnames, or versions.
- Leakage of passwords, tokens, session IDs, or personal data via error bodies.
- Logs and alerts persisting the very data that was reflected.
- Parser differentials across application servers, reverse proxies, CDNs, and browsers.

## 2. Input Sources That Must Be Treated as Untrusted

Not only the request body can be attacker-controlled. Check every source that can flow into a response:

| Source | Example | Risk when reflected |
|---|---|---|
| Query parameter | `q`, `returnUrl`, `lang`, `filename` | Header injection, open redirect, XSS |
| Path parameter | Resource ID, slug, filename | Error disclosure, malformed header value |
| Request header | `User-Agent`, `Referer`, `Origin`, `X-Request-ID` | Header injection, CORS reflection, log/error pollution |
| Request body | Display name, filter, field value | Error body injection, HTML/JSON corruption |
| File metadata | Original filename, MIME type | `Content-Disposition` injection, MIME confusion |
| Dependency exception | Database/HTTP client message | Leakage of SQL, URLs, credentials, internal paths |
| Host/Forwarded metadata | `Host`, `X-Forwarded-Host`, `Forwarded` | Open redirect, wrong absolute URL, cookie/domain confusion |
| Queue or stored data | Messages, stored records | Second-order reflection into responses |

Data retrieved from a database, cache, or queue may still originate from an earlier request. Never treat stored data as safe to insert into headers or error responses.

## 3. Header Names Must Be Fixed

Header names are part of protocol structure. Never accept header names from clients:

~~~javascript
// Unsafe: client controls header name
response.setHeader(request.query.headerName, safeValue);
~~~

A dynamic header name can introduce or overwrite security, cache, CORS, or cookie headers. Define header names in code and permit only necessary values.

~~~javascript
response.setHeader("X-Request-ID", serverGeneratedRequestId);
response.setHeader("Cache-Control", "no-store");
~~~

If choosing among multiple header behaviors is necessary, use a server-defined enum or mapping. Never turn field names, event names, or header names into free-form input.

### Do Not Let Input Overwrite Security Headers

Review code paths that can write headers multiple times. Middleware might set a safe CSP or `Cache-Control`, only for a downstream handler to overwrite it from a query parameter. Audit `setHeader`, `append`, `writeHead`, redirect helpers, and framework response APIs.

Security headers should be managed by a centralized policy layer; routes only select from defined policies rather than constructing values from input.

## 4. Validate Header Values for Their Exact Purpose

HTTP header values have their own grammar. CR and LF must never appear as data inside a field value because they delimit lines/headers. Other control characters must also be rejected or handled according to the specific header's grammar. For custom application headers, use a much narrower character set than the general HTTP grammar allows.

There is no single header-sanitizing function for all value types. For example:

- Request ID: generated server-side or validated against a published ID grammar.
- `Location`: parse URL and validate destination.
- `Content-Disposition`: use a standards-compliant serializer library with a validated filename.
- `Cache-Control`: choose from fixed policies.
- `Access-Control-Allow-Origin`: select from an exact origin allowlist.
- `Set-Cookie`: use cookie APIs with server-determined attributes.
- `WWW-Authenticate`: construct challenges from fixed authentication configuration.

### Reject Instead of Silently Stripping Delimiters

Do not merely strip CR/LF and continue using the string. Stripping can mutate input into a value different from what the client sent, mask attack behavior, and leave behind encodings or other control characters. For invalid values, reject the request or substitute a server-generated value per contract.

Example narrow validator for a custom correlation ID:

~~~javascript
function validateCorrelationId(value) {
  if (
    typeof value !== "string" ||
    value.length < 8 ||
    value.length > 64 ||
    !/^[A-Za-z0-9_-]+$/.test(value)
  ) {
    throw new InvalidRequestError("invalid_correlation_id");
  }

  return value;
}
~~~

This validator fits only the illustrative ID grammar. Never apply it to URLs, filenames, cookies, or headers with different grammars. If the client does not need to choose the request ID, having the server generate a random ID is safer.

### Use Framework APIs While Enforcing Policy

`setHeader` APIs often check for invalid header characters and throw errors. That helps as a last line of defense, yet the application must still:

- Define which headers are permitted.
- Select values from an allowlist or purpose-specific validator.
- Catch and handle header-construction failures without reflecting input.
- Never manually concatenate raw header blocks or write directly to sockets.
- Verify behavior across adapters, proxies, and real protocols.

## 5. Location and Redirect Targets

`Location` is a header that can cause the browser to navigate. Taking a redirect URL straight from a query parameter or body can turn the endpoint into an open redirect:

~~~javascript
// Unsafe: caller-supplied URL is reflected
response.redirect(request.query.returnUrl);
~~~

Open redirects can facilitate phishing, token leakage through redirect chains, or tricking users into believing they are still on a trusted domain.

### Prefer Internal Routes or a Destination Allowlist

If you only need to return to an in-app page, accept a route key or path-relative target per policy:

~~~javascript
const returnRoutes = new Map([
  ["home", "/"],
  ["profile", "/account/profile"],
  ["orders", "/account/orders"]
]);

function getReturnPath(routeKey) {
  const path = returnRoutes.get(routeKey);
  if (!path) {
    throw new InvalidRequestError("invalid_return_target");
  }
  return path;
}

response.redirect(303, getReturnPath(request.query.returnTo));
~~~

The caller only picks a key from the predefined set. The server builds the path; no absolute URL is reflected.

If the product requires external redirects, parse the URL with a standard parser, allow only schemes and exact hostnames in an allowlist, reject userinfo and out-of-policy ports, and then serialize the validated URL. Never use loose `startsWith`, `includes`, or `endsWith` checks to compare hostnames.

### Validate Host and Forwarded Metadata

Do not build absolute redirects by concatenating arbitrary request `Host` or `X-Forwarded-Host` headers. Trust forwarded metadata only from configured proxies; the edge must strip or overwrite client-supplied values. Hostnames must be checked against an allowlist before building absolute URLs.

## 6. Content-Disposition and Filenames

Client-uploaded filenames can contain quotes, backslashes, CR/LF, path segments, or Unicode control characters. Never concatenate raw filenames into `Content-Disposition`:

~~~javascript
// Unsafe
response.setHeader(
  "Content-Disposition",
  'attachment; filename="' + request.query.filename + '"'
);
~~~

Use validated metadata and a header-builder library supporting `filename`/`filename*`:

~~~javascript
const displayName = validateDisplayName(fileRecord.displayName);
const disposition = contentDisposition(displayName, {
  type: "attachment",
  fallback: buildAsciiFallback(displayName)
});

response.setHeader("Content-Disposition", disposition);
~~~

Function names illustrate an appropriate library. Verify whether the real package/version handles quotes, backslashes, Unicode, and RFC 8187. A filename is only a browser hint, not a storage path; storage keys must be server-generated.

For untrusted files, `attachment` is typically the default. Use `inline` only under a strict MIME allowlist and proper isolation. Set a server-determined `Content-Type` and `X-Content-Type-Options: nosniff` where appropriate.

## 7. Set-Cookie and Authentication Headers

Never reflect `Cookie` or `Authorization` request headers into responses. Never copy `Set-Cookie` verbatim from input or dependency responses without a policy.

Session cookies should be created by the server with:

- Server-generated session IDs/tokens, never taken from query/body.
- `Secure` and `HttpOnly` as required.
- `SameSite` chosen per flow.
- Minimal necessary `Domain`/`Path`, preferring host-only when appropriate.
- `Max-Age`/`Expires` and rotation/revocation per policy.
- `__Host-` or `__Secure-` prefixes when their conditions are met.

Use cookie/framework APIs to serialize. Never concatenate cookie strings from raw input. If a response needs multiple cookies, keep separate `Set-Cookie` fields; never join them with commas like ordinary header lists.

`WWW-Authenticate` and other authentication headers must also be built from predefined schemes/challenges without injecting error messages or credentials.

## 8. CORS and Headers Dependent on Request Origin

Never reflect the request `Origin` unconditionally into `Access-Control-Allow-Origin`:

~~~javascript
// Unsafe
response.setHeader(
  "Access-Control-Allow-Origin",
  request.headers.origin
);
response.setHeader("Access-Control-Allow-Credentials", "true");
~~~

Parse `Origin` and compare against an exact allowlist covering scheme, host, and port. Return only the approved origin; credentialed CORS must not use wildcards. If responses vary by `Origin`, merge `Vary: Origin` rather than overwriting existing `Vary` values.

CORS is not authentication, authorization, or CSRF protection. A request can still be sent even if the browser blocks JavaScript from reading the response; the API must still verify the actor and resource permissions.

## 9. Error Responses Must Not Echo Raw Input

An error response should describe the error at the level the client needs to fix the request or handle the situation. It is not a mirror of the request or internal exceptions.

Do not do this:

~~~javascript
// Unsafe: raw value may contain markup, secrets, or private data
response.status(400).send(
  "Invalid value: " + request.body.value
);
~~~

Never return verbatim:

- Passwords, tokens, OTPs, or cookies.
- Request bodies or header maps.
- SQL queries, bound values, or database error details.
- Stack traces, source paths, internal hostnames, or connection strings.
- Unclassified exception messages from dependencies.
- Internal file paths or storage keys.
- Raw URLs containing signed queries or reset tokens.

### Use Stable Error Codes

Map internal errors to server-defined status codes and error codes:

~~~javascript
const publicErrors = new Map([
  ["INVALID_EMAIL", {
    status: 400,
    code: "invalid_request",
    detail: "Invalid email format."
  }],
  ["ORDER_NOT_FOUND", {
    status: 404,
    code: "not_found",
    detail: "Resource not found."
  }],
  ["DEPENDENCY_TIMEOUT", {
    status: 503,
    code: "service_unavailable",
    detail: "Service temporarily unavailable."
  }]
]);

function sendPublicError(response, internalCode, requestId) {
  const error = publicErrors.get(internalCode) || {
    status: 500,
    code: "internal_error",
    detail: "An error occurred. Please try again later."
  };

  response.status(error.status).type("application/problem+json").json({
    type: "about:blank",
    title: error.code,
    status: error.status,
    detail: error.detail,
    instance: requestId
  });
}
~~~

This example follows the Problem Details (RFC 9457) concept. APIs may use a different contract, but fields must come from a controlled mapping. `requestId` should be server-generated or grammar-validated; never use a raw client header as `instance`.

Never send `exception.message` as `detail` out of convenience. An exception can contain input, URLs, SQL, or credentials.

### Return Validation Errors Safely

Clients may need to know which field failed. Return the field path and defined error code without returning the raw value:

~~~json
{
  "error": "invalid_request",
  "details": [
    {
      "field": "quantity",
      "code": "out_of_range"
    }
  ],
  "requestId": "req_7f31a2c9"
}
~~~

Field names should come from a server-defined schema or enum. Never place arbitrary property names from the payload into the response if they could contain control characters or sensitive data. Never echo the rejected value.

## 10. Serialize Error Bodies by Context

Error bodies may be sent as JSON, HTML, or plain text. Each representation needs the right serializer:

| Response context | Construction |
|---|---|
| JSON | Use JSON serializer/framework; do not concatenate JSON strings manually |
| HTML error page | Template auto-escaping or text API; never render raw exceptions/input |
| Plain text | Limit length and strip control characters per contract |
| URL/redirect | Parse, validate destination, and serialize URL |
| HTTP header | Header builder/API; fixed name, grammar-compliant value |

If the response is JSON, quotes and newlines must be handled by the serializer. JSON serialization does not make a string safe if the client later assigns it to `innerHTML`. The final sink determines safe handling.

If the error page is HTML, encode each field for the HTML context. Never inject raw JSON or exceptions into a script block. Avoid returning stack traces in production; store internal details in redacted observability systems.

### Content-Type and Status

- Set `Content-Type` accurately for the representation.
- Use UTF-8 charset where appropriate.
- Status codes should reflect the error category without exposing implementation details.
- Never return 200 with an error body when the API contract expects an error status.
- Never send sensitive bodies in 4xx/5xx responses.
- Never let default framework error pages expose stack traces or environment variables in production.

## 11. Distinguish Client Errors, Business Errors, and System Errors

Not every exception should become a 400 response. Map errors intentionally:

| Category | Example | Public response |
|---|---|---|
| Syntax/schema | Malformed JSON, wrong field type | 400 or 422 per API contract |
| Authentication | Invalid session/token | 401 with appropriate challenge |
| Authorization | Actor lacks permission | 403 or 404 per policy |
| Resource | Does not exist or deleted | 404 |
| Conflict | State disallows operation | 409 |
| Rate/size limit | Too many requests or oversized body | 429 or 413 |
| Dependency/internal | Database timeout, unexpected exception | 503 or 500 with generic message |

Never expose internal error codes, `SQLSTATE`, or exception class names as public codes. Keep public error codes stable for client handling, and provide correlation IDs for operations teams to look up internal details.

## 12. Internal Logging Does Not Mean Logging Raw Errors

The server still needs to investigate incidents, yet internal logs must follow an allowlist:

~~~javascript
logger.error({
  event: "http.request.failed",
  requestId: serverGeneratedRequestId,
  route: request.routeTemplate,
  errorCode: classifiedError.code,
  errorClass: safeErrorClass(error),
  statusCode: publicStatus
});
~~~

Never log raw requests, `Authorization`, `Cookie`, passwords, tokens, full exceptions, or SQL parameters. If stack traces are needed, store them in access-restricted systems with redaction and retention controls. Never forward raw exceptions to broad-access alerts, chat channels, or emails.

Never use raw user input as log levels, event names, or correlation IDs. If request correlation is needed, generate a random ID server-side; never reflect secrets or long client-controlled strings.

## 13. Framework and Proxy Behavior

Frameworks usually provide APIs protecting headers and serializers, yet applications can bypass them by:

- Writing raw response bytes/sockets directly.
- Building header blocks via string concatenation.
- Calling redirect helpers with unvalidated URLs.
- Calling `setHeader` multiple times across different code branches.
- Overwriting headers set by security middleware.
- Passing raw exceptions to default error handlers.
- Letting proxies add headers from requests or responses based on configuration.

Review all response paths, not just the happy-path handler. Check 2xx, redirects, validation errors, authentication errors, and 5xx responses.

### Header Duplication and Multi-Valued Headers

Not every header can be merged arbitrarily:

- `Set-Cookie` typically requires separate header fields.
- `Vary` is a list whose tokens can be merged.
- `Content-Length`, `Content-Type`, and `Location` require a single consistent value per response.
- Duplicate CSP/CORS/security headers can cause divergent behavior across browsers and proxies.

Use the framework API appropriate for each header. Never join `Set-Cookie` with commas. Inspect the final response after reverse proxies/CDNs, not only response objects in unit tests.

### HTTP/1.1 and HTTP/2/3

HTTP/2 and HTTP/3 do not share HTTP/1.1 wire framing, yet applications must still block control characters and invalid header values. Gateways translate between protocols; bugs in the app or adapter layer can still cause issues during protocol translation. Test on the actual protocols and edge proxies supported by the product.

## 14. Testing Header Injection and Error Reflection

Tests must observe the final response, not merely assert that a helper was called.

### Input/Header Tests

- CR and LF in query parameters, paths, filenames, and request headers.
- NUL and other control characters.
- Quotes, backslashes, delimiters, and Unicode control characters.
- Empty, very long, and over-limit values.
- Duplicate headers or malformed header values.
- Origins outside the CORS allowlist.
- Spoofed `Host` and `X-Forwarded-Host`.
- Protocol-relative redirect targets, userinfo, or lookalike hosts.
- Filenames containing path separators or dot segments.

### Error Body Tests

- Validation failures do not echo raw values.
- Database/HTTP client exceptions do not leak messages, SQL, or URLs.
- 500 responses contain no stack traces, source paths, or environment variables.
- HTML error pages create no elements/scripts from input.
- JSON error bodies parse cleanly and contain no sensitive data.
- Error code/status mappings are stable.
- Request IDs are server-generated and contain no tokens.
- Internal logs do not record secrets or raw payloads.

### PASS Criteria

- Header names are always server-defined.
- No out-of-policy CR/LF/control characters appear in header values.
- Input cannot inject new headers or overwrite security headers.
- `Location` points strictly to permitted destinations.
- `Content-Disposition` uses validated filenames and a standards-compliant serializer.
- CORS returns only exact allowlist origins.
- Error bodies contain only defined public error codes/details.
- No stack traces, SQL, internal paths, credentials, or raw payloads appear in production responses.
- Proxies/CDNs/browsers receive the exact intended policy.
- Error logging applies redaction and safe correlation IDs.

### Inspecting Raw Responses

In tests, capture the status line, response headers, and body behind the proxy. Confirm no unexpected header fields, conflicting duplicates, or raw inputs appear in the response body. In browser E2E tests, verify DOM, navigation, and console/network behavior. `curl` helps inspect headers, but it does not replace browser tests for XSS or redirect behavior.

## 15. Comprehensive Error Handler Example

~~~javascript
function mapError(error) {
  if (error instanceof InvalidRequestError) {
    return {
      status: 400,
      code: "invalid_request",
      detail: "Invalid request."
    };
  }

  if (error instanceof AuthenticationError) {
    return {
      status: 401,
      code: "unauthorized",
      detail: "Authentication is required to perform this request."
    };
  }

  if (error instanceof AuthorizationError) {
    return {
      status: 403,
      code: "forbidden",
      detail: "You do not have permission to perform this action."
    };
  }

  return {
    status: 500,
    code: "internal_error",
    detail: "An error occurred. Please try again later."
  };
}

function errorHandler(error, request, response) {
  const requestId = createServerRequestId();
  const publicError = mapError(error);

  logger.error({
    event: "http.request.failed",
    requestId,
    route: request.routeTemplate,
    errorCode: publicError.code,
    errorClass: safeErrorClass(error)
  });

  response
    .status(publicError.status)
    .type("application/problem+json")
    .json({
      type: "about:blank",
      title: publicError.code,
      status: publicError.status,
      detail: publicError.detail,
      instance: requestId
    });
}
~~~

This is pseudocode. In a real framework, error-handler middleware must avoid sending a response twice, must not run after headers are committed, and must not leak exceptions if serialization fails. If a stream has already started, close the stream safely and log redacted error metadata; do not attempt to append an error response onto an already streaming body.

## 16. Common Mistakes and Fixes

| Mistake | Why it is dangerous | Remediation |
|---|---|---|
| Reflecting queries into custom headers | Input can break header grammar or leak data | Fixed headers; server-generated or allowlisted values |
| Using client-sent request IDs directly | May contain control characters or secrets | Generate IDs server-side or validate narrow grammar |
| Concatenating filenames into `Content-Disposition` | CR/LF/quotes can break the header | Validate display name and use an RFC-aware builder |
| Redirecting using raw `returnUrl` | Open redirect and phishing | Internal route keys/paths or exact URL allowlist |
| Echoing `exception.message` | Leaks SQL, URLs, paths, credentials, and implementation details | Map internal errors to public error codes |
| Returning stack traces in production | Exposes source paths, dependencies, and config | Generic error response; redacted internal logs |
| Concatenating raw input into HTML error pages | XSS or markup injection | Template auto-escaping or text APIs |
| Concatenating JSON strings manually | Quotes/newlines can break JSON | Use a JSON serializer |
| JSON-encoding and passing to `innerHTML` | JSON is not an HTML sanitizer | Encode for the final sink |
| Trusting frameworks to catch all header bugs | Adapters/proxies or raw socket paths can bypass checks | Policy validation and final-response testing |
| Overwriting CSP/CORS/Cache-Control in handlers | Breaks previously configured security policies | Centralized header policy and call-site review |
| Joining multiple `Set-Cookie` headers with commas | Breaks cookie semantics | Use APIs supporting multiple `Set-Cookie` fields |
| Logging raw exceptions for debugging | Creates another place storing secrets/payloads | Structured allowlist logs and restricted traces |

## 17. Design and Code Review Checklist

- [ ] Raw request input is never used as a header name.
- [ ] Header names and security policies are statically defined on the server.
- [ ] Header values are generated/validated against a specific grammar; CR/LF and control characters are rejected.
- [ ] Raw header blocks are never concatenated, nor written directly to sockets.
- [ ] Request IDs/correlation IDs are server-generated or validated against a narrow grammar.
- [ ] `Location` accepts only internal route keys/paths or URLs passing an exact allowlist.
- [ ] `Host` and forwarded metadata are trusted only from configured proxies.
- [ ] `Content-Disposition` uses validated filenames and a header builder supporting Unicode/RFC 8187.
- [ ] `Set-Cookie` uses cookie APIs; `Cookie`/`Authorization` are never reflected and multiple cookies are never improperly joined.
- [ ] `Access-Control-Allow-Origin` returns only exact allowlist matches; `Origin` is never echoed arbitrarily.
- [ ] Error handlers map exceptions to stable public status/error codes/details.
- [ ] Raw input, `exception.message`, stack traces, SQL, internal paths, or secrets are never returned.
- [ ] JSON errors use serializers; HTML errors use auto-escaping/text APIs.
- [ ] Field validation errors come from schemas/enums, never echoing raw rejected values.
- [ ] `Content-Type`, charset, and cache policies match the error representation.
- [ ] Internal logging uses allowlists, redaction, and safe request IDs.
- [ ] Tests cover CR/LF, control characters, long values, duplicate headers, redirects, filenames, and error disclosure.
- [ ] Responses are captured behind proxies/CDNs and browser tests verify DOM/navigation.
- [ ] Header policies cannot be overwritten by other routes or middleware.
- [ ] Regression tests exist for every header/error reflection bug discovered.

## Conclusion

Never reflect input into response headers or error bodies arbitrarily. Keep header names fixed, derive values from allowlists or grammar-specific validators, serialize with framework/header builders, and verify responses behind proxies. For errors, map internal exceptions to public status and error codes; never return raw input, stack traces, SQL, paths, or secrets. When data must be displayed, serialize for the final context: JSON via a JSON serializer, HTML via auto-escaping, URLs via parsers/policies, and headers via dedicated APIs. Combine regression tests for CR/LF, redirects, filenames, error bodies, and browser behavior to preserve data boundaries across every response.
