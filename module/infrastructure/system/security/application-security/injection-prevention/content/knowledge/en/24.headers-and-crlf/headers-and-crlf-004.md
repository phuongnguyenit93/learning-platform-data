# Header Value Validation — Controlling HTTP Header Values Against CRLF and Header Injection

> **Chapter:** Headers and CRLF  
> **Lesson:** Header value validation  
> **Scope:** Application Security — Injection Prevention

## Learning Objectives

After this lesson, you can:

1. Distinguish **header names**, **header values**, **HTTP message framing**, and the data–syntax boundary leading to **CRLF injection / HTTP response splitting**.
2. Understand why **CR** (`\r`, U+000D) and **LF** (`\n`, U+000A) in a header value pose a syntactic risk, yet blocking CR/LF alone **is not enough** to protect every header type.
3. Design **per-header validation**: checking type, control characters, length, standard structure, enums, URL/origin, cookies, and filename data.
4. Use **structured header APIs** provided by frameworks instead of concatenating HTTP response strings or writing one-size-fits-all escaping.
5. Identify untrusted data sources from requests, databases, queues, upstream services, proxies, and logs; understand why stored data still needs validation at the sink.
6. Implement examples in **Node.js/Express, Python/Starlette, Java Servlet, Go net/http, and ASP.NET Core**.
7. Distinguish header value validation from **HTTP request smuggling, HTTP/2 header rules, open redirect, cache poisoning, CORS, CSP, and email header injection**.
8. Write unit and integration tests confirming out-of-contract values are rejected, headers are not split/altered, responses have correct semantics, and sensitive information does not leak.

## 1. What Is a Header Value?

An HTTP message contains **header fields** describing metadata of a request or response.

Illustrative HTTP/1.1 response:

```http
HTTP/1.1 200 OK
Content-Type: text/plain; charset=utf-8
Cache-Control: no-store
X-Request-Id: req-481

Report is ready.
```

A field consists of:

- **Field name:** `Content-Type`, `Cache-Control`, `X-Request-Id`.
- **Delimiter:** the colon `:` in HTTP/1.1 syntax.
- **Field value:** `text/plain; charset=utf-8`, `no-store`, `req-481`.
- **Message framing:** termination of each header line and the headers–body boundary as defined by the HTTP protocol.

Each header value is interpreted with **its own semantics**: `Location` holds a URI reference; `Set-Cookie` carries cookie attributes; `Content-Disposition` contains parameters; `Access-Control-Allow-Origin` holds an origin; `Content-Security-Policy` specifies resource-source policy.

Therefore, **a string valid at the character level is not necessarily valid regarding header semantics**.

## 2. CRLF in HTTP/1.1: Data Can Become Protocol Syntax

In the HTTP/1.1 model, the `CRLF` byte sequence ends a line. A subsequent blank line separates the header section from the message body.

```text
Header-Name: header-value\r\n
Other-Header: another-value\r\n
\r\n
body
```

If an application/stack **creates raw HTTP bytes by concatenating input** without checking, control characters can cause the receiving parser to treat **part of the value** as a **new header** or content after the body boundary.

Anti-pattern example:

```javascript
// UNSAFE PSEUDOCODE: never manually build HTTP responses
// by concatenating untrusted strings into header lines.
const responseBytes =
  "HTTP/1.1 200 OK\r\n" +
  "X-Display-Name: " + userDisplayName + "\r\n" +
  "Content-Type: text/plain\r\n\r\n" +
  "OK";
```

If `userDisplayName` contains CR/LF, the wire message structure may no longer match what the developer intended. In modern frameworks, server APIs generally **reject newlines in header values**, but you cannot assume every proxy/legacy component or manual protocol builder provides the same protection.

### Terminology to Distinguish

| Term | Meaning |
| --- | --- |
| **CRLF injection** | Untrusted newline characters used to alter protocol/text-format structure |
| **HTTP response splitting** | Response can be interpreted as multiple unintended parts/headers/bodies |
| **HTTP header injection** | Writing or altering headers without authorization, via CRLF or other handling flaws |
| **Log injection/forging** | CR/LF forging log lines/events |
| **Email header injection** | CR/LF in MIME/mail headers; a different sink from HTTP |
| **HTTP request smuggling** | Disagreement across hops on how requests are delimited; distinct from CRLF in app headers |

**This is a syntactic-boundary risk**—not every occurrence of a newline in text is a vulnerability. Newlines can be valid data in a **body** or text area, yet they **do not belong in the contract of a single-line header value**.

## 3. Source → Transformation → Header Sink

```mermaid
flowchart TD
    A[URL / form / JSON / DB / proxy / job] --> B[Untrusted value]
    B --> C[Decode / normalize / format / map]
    C --> D{How is the header value built?}
    D -->|Concatenate raw HTTP lines| E[CRLF can alter message framing]
    D -->|Header API + schema| F[Validated value]
    F --> G[Header-specific policy]
    G --> H[Framework serialization]
    H --> I[Proxy / browser / client receives response]
    E --> J[Injection / cache / response confusion]
```

Often-underestimated sources:

- Download `filename` taken from a stored filename.
- `next`, `returnTo`, or `redirectUrl` from URL/query.
- Display name, title, locale, and custom label fetched from a database.
- `Origin`, `Host`, `Referer`, `X-Forwarded-*` from requests/proxies.
- Metadata received from partners, webhooks, queues, or message brokers.
- Client-supplied `X-Correlation-Id`.
- Administrative configuration entered in a CMS or dashboard.
- Values suggested by AI tools or automation.

**Being stored in a database does not grant permission to write headers.** Input can be harmless in JSON/body yet dangerous when a worker reuses it as a header value.

## 4. Header Names and Header Values Are Two Separate Problems

Some APIs let an application set both the **name** and **value** of a header:

```javascript
res.setHeader(headerName, headerValue);
```

For names, HTTP field names use **token** syntax, not arbitrary Unicode/strings. For values, field-specific grammar must also be checked.

**Recommendations:**

- **Header names** should be constants or keys in a server-managed registry.
- **Values** should be validated against the semantics of that specific name.
- Do not let clients pick a raw `headerName` to arbitrarily write privileged headers such as `Set-Cookie`, `Location`, `Content-Security-Policy`, or `Content-Length`.
- Do not prepend `X-` and assume the name is safe: it can cause conflicts, dirty metadata, or proxy-specific behavior surfaces.
- Do not let clients write hop-by-hop headers or headers controlling message framing.

### Fixed Names Are Better Than Names from Input

```javascript
// Right: name chosen by app; value governed by policy.
res.setHeader("X-Report-Label", validatedLabel);

// Avoid: client dictates both name and value.
res.setHeader(req.body.headerName, req.body.headerValue);
```

A generic "set any header" API should be treated as a privileged capability with per-field allowlists and policies, not a harmless utility.

## 5. Syntax Validity Differs from Semantic Validity

Consider three header values:

```text
X-Request-Id: req-481
Location: https://external.example.test/
Access-Control-Allow-Origin: *
```

All three can be single-line values containing no CR/LF. Yet:

- Does `req-481` match the expected request ID format and size?
- Is the redirect URL permitted to send users off-origin?
- Is `*` suitable for that response's CORS policy, especially when credentials are used?

**Header value validation has two layers:**

1. **Protocol syntax:** type, length, absence of CR/LF/forbidden controls, proper serialization.
2. **Per-field semantics:** structural type (URI, token list, parameter, date, cookie, origin), allowed scope, and business impact.

Do not stop at "the framework didn't throw an exception when setting the header." A framework can accept a URL completely outside business policy or an overly broad CORS origin.

## 6. Which Characters Need Checking?

HTTP field values have syntax governed by the HTTP RFCs. At the HTTP/1.1 level, categories include **visible ASCII**, spaces, tabs in certain contexts, and extended octets; however, **raw CR/LF must not arbitrarily appear as field delimiters**. HTTP/2 and HTTP/3 have different encoding/framing while also imposing field validity restrictions.

For a **custom one-line application label**, you can choose a policy **stricter than the protocol**:

- Printable ASCII characters only, in `0x20–0x7E`.
- No CR, LF, NUL, DEL, or control characters.
- A length limit, e.g., maximum 120 characters.
- No line separators or ambiguous Unicode forms.
- A business-specific grammar, e.g., `[A-Za-z0-9._-]` if it is truly an ID.
- No arbitrary conversion of Unicode to Latin-1 or repeated encoding.

### Regex Example for Request ID Only

```text
^req-[A-Za-z0-9_-]{1,64}$
```

This is a **format allowlist for one specific field**, not a general regex usable for `Content-Disposition` or `Location`.

### Why Is Being Stricter Than the Standard Reasonable?

HTTP may permit certain bytes/characters in a field value that business logic **does not need**. An ID should just be a stable token; allowing tabs, emojis, or unencoded strings only increases parser/log/encoding discrepancies. However, do not accidentally enforce ASCII-only on a field needing international encoding standards: in that case, use a **standard-compliant field serializer**.

## 7. CR, LF, and Other Control Characters

| Value in Application String | Meaning | For One-Line Header Value |
| --- | --- | --- |
| `\r` (U+000D) | Carriage return | Reject |
| `\n` (U+000A) | Line feed | Reject |
| `\r\n` | HTTP/1.1 line-ending pair | Reject |
| `\0` (U+0000) | NUL | Reject |
| `\t` (U+0009) | Horizontal tab | Usually reject under strict app profile |
| Other C0 controls | Other control characters | Reject for labels/tokens |
| U+007F | DEL | Reject |
| U+2028/U+2029 | Unicode line/paragraph separators | Not raw CRLF, but consider blocking in narrow text fields |
| Visible ASCII | Printable characters | Acceptable per field grammar |

**Do not equate Unicode U+2028 with HTTP CRLF bytes.** These characters have distinct effects when passing through JavaScript, JSON, logs, or Unicode layers. An application profile may block them to prevent ambiguity, though the technical reason differs from HTTP/1.1 line termination.

**Some frameworks reject newlines when setting headers;** some components may sanitize or drop invalid headers. Never rely on silent correction because bad input can still reach other components.

## 8. Reject, Do Not "Strip CRLF and Keep Using"

Anti-pattern:

```javascript
// Avoid: modifying user content and continuing
// as though the original data were valid.
const cleaned = untrusted.replace(/[\r\n]/g, "");
res.setHeader("X-Report-Label", cleaned);
```

Problems with the stripping strategy:

1. Turns invalid input into a **different** value not approved by business logic.
2. Can cause identifier, signature, cache key, or audit confusion.
3. Fails to address the specific semantics of `Location`, `Set-Cookie`, or `Content-Disposition`.
4. Easily hides an injection attempt in telemetry.
5. Creates discrepancies between a service seeing raw input and a service seeing the sanitized string.

**Prefer failing closed:** If a header value violates the contract, return an input error or use an explicitly designed **server-owned default value**. Do not use a stripped string for sensitive functionality when the user needs to know their input was invalid.

### Valid Exception: Specified Normalization

There may be an intentional business rule like trimming leading/trailing whitespace on a display label. If normalizing, you must:

- Define clearly before/after validation.
- Never silently strip dangerous control characters.
- Avoid creating situations where a verifier and consumer interpret **differently**.
- Re-validate the canonical value before the sink.

**Rejecting control characters** is usually easier to review than "strip and send" for HTTP headers.

## 9. There Is No Single `escapeHeader()` Function for All Fields

Some developers write:

```javascript
function escapeHeader(value) {
  return encodeURIComponent(value);
}
```

However, URL percent-encoding is not general **header field serialization**. It can turn a `Content-Disposition` filename into another string, corrupt `Location`, produce an invalid `Set-Cookie`, or mask CORS flaws.

Conversely:

```javascript
function escapeHeader(value) {
  return value.replaceAll("\n", "%0A");
}
```

also fails to guarantee safety: it replaces only one character, leaving CR, double encoding, and other semantic flaws intact.

**The right approach is field-specific:**

| Field | Approach |
| --- | --- |
| `X-Request-Id` | Strict token grammar or server-generated ID |
| `Location` | Route key, validated URL parser, and origin policy |
| `Content-Disposition` | Standard builder for disposition + filename parameters |
| `Set-Cookie` | Structured cookie API; flags and policy |
| `Content-Type` | Enum/constant for media type and charset |
| `Access-Control-Allow-Origin` | Origin parser + allowlist and credentials policy |
| `Content-Security-Policy` | Server-owned policy, securely generated dynamic nonce |
| `Cache-Control` | Choose policy constant by data category |
| `WWW-Authenticate` | Auth framework/builder, no raw client strings |

**Do not use URL encoding in place of CRLF validation, and do not use HTML encoding for raw HTTP headers.** Encode for the right context, and generally **do not accept raw header values from clients**.

## 10. Header Values from URLs, Databases, and Proxies Are Still Untrusted

A client might send:

```json
{
  "reportLabel": "Báo cáo tháng 11"
}
```

In a JSON response body, this string is normal data. Yet if used as `X-Report-Label`, you must determine **whether a Unicode field should be sent via a custom header at all**, what encoding structure is acceptable, and whether frameworks/clients handle it consistently.

A filename saved in the database could also be placed into `Content-Disposition` months later. Validation cannot be skipped simply because the immediate source is the DB.

A proxy may inject `X-Forwarded-Host` or `Forwarded` into a request. Those values **are not trustworthy by default** when requests can arrive directly from the Internet or proxy configuration fails to block spoofed headers.

**Trusted sources for identity/origin** are typically context established by middleware or a trusted proxy, not a free-form string header sent by a client.

## 11. Designing Header Values by Data Type

Before coding, determine for each field:

1. **Who creates the value?** Server, user, partner, or proxy?
2. **Does business logic truly need it in a header?** Can a JSON body or ID be used instead?
3. **What is the right type?** Token, URL, media type, cookie, filename, origin, date?
4. **What are valid characters/values?** Enum, ASCII token, percent-encoded parameter, URL parser?
5. **What is the size limit?** How many characters/bytes and why?
6. **Are there side effects?** Redirect, cache policy, cookie mutation, CORS, file download?
7. **Is there sensitive data?** Tokens, user IDs, private filenames, or signed URLs?
8. **Which component serializes it?** Framework, reverse proxy, CDN, or raw protocol code?
9. **Are there intermediary hops?** HTTP/1.1 ↔ HTTP/2, CDN, load balancer?
10. **Which tests verify actual output?** Unit + integration at edge/proxy.

A brief API/contract specification for each published header helps reviewers avoid guessing policies from regexes scattered across code.

## 12. Node.js: Core HTTP API and Value Validation

In Node.js, `http.ServerResponse.setHeader` provides the header-setting API. The runtime checks for invalid names/values, including CR/LF in modern versions.

Still, applications should validate **before** calling it for consistent error handling, business limits, and tests.

```javascript
import http from "node:http";

const REQUEST_ID = /^req-[A-Za-z0-9_-]{1,64}$/;

function validateRequestId(value) {
  if (typeof value !== "string" || !REQUEST_ID.test(value)) {
    throw new TypeError("Invalid Request ID");
  }
  return value;
}

const server = http.createServer((req, res) => {
  // In a real app, IDs should usually be generated reliably in middleware.
  const requestId = "req-481";

  res.setHeader("X-Request-Id", validateRequestId(requestId));
  res.setHeader("Content-Type", "text/plain; charset=utf-8");
  res.setHeader("Cache-Control", "no-store");
  res.statusCode = 200;
  res.end("OK");
});
```

**Why is regex useful here?** Because `X-Request-Id` has a token-shaped contract. It is **not** a validator for all headers or a way to encode filenames.

### What If a Header Value Is Rejected?

```javascript
try {
  const safeId = validateRequestId(untrustedRequestId);
  res.setHeader("X-Request-Id", safeId);
} catch {
  // Either generate a server-owned ID, or return an explicit error.
  // Do not strip CRLF and continue using the raw value.
  res.statusCode = 400;
  res.end("Invalid request metadata");
}
```

This is illustrative. In production code, decide whether the ID source is caller-controlled or server-generated, avoid sending responses twice, and never expose raw exceptions to clients.

**A syntactically valid header field can still violate policy**: for instance, `Cache-Control: public` on private data or `Location` pointing to an unauthorized host.

## 13. Express: Set Headers via APIs, Never Concatenate Raw HTTP

Express provides `res.set`/`res.header` and higher-level APIs.

```javascript
import express from "express";
import crypto from "node:crypto";

const app = express();

app.get("/health", (req, res) => {
  const requestId = "req-" + crypto.randomUUID();

  res.set("X-Request-Id", requestId);
  res.set("Cache-Control", "no-store");
  res.type("text").send("OK");
});
```

Here `requestId` is server-generated; we do not need to let the client write an arbitrary header.

### Warning About Helper Wrappers

A custom wrapper like:

```javascript
// UNSAFE regarding policy, even if the framework blocks newlines.
function echoHeader(req, res) {
  res.set(req.query.name, req.query.value);
}
```

gives the client control over header **names** and **contents**. Even if Node blocks control characters, the client can request syntactically valid headers that break business rules.

**Better policy:** the endpoint explicitly defines which headers are returned, where values come from, and which enum/typed builder applies. The framework is the final syntactic enforcer, not a substitute for authorization and semantics.

## 14. Python/Starlette: Validate Before Assigning Headers

With Starlette or ASGI frameworks providing response header APIs:

```python
import re
from starlette.responses import PlainTextResponse

REQUEST_ID_PATTERN = re.compile(r"req-[A-Za-z0-9_-]{1,64}\Z")

def validate_request_id(value: object) -> str:
    if not isinstance(value, str):
        raise ValueError("Request ID has wrong type")
    if REQUEST_ID_PATTERN.fullmatch(value) is None:
        raise ValueError("Invalid Request ID")
    return value

def build_response(request_id: str):
    safe_id = validate_request_id(request_id)

    response = PlainTextResponse("OK", status_code=200)
    response.headers["X-Request-Id"] = safe_id
    response.headers["Cache-Control"] = "no-store"
    return response
```

When returning filenames or URLs, do not use this ID validator. Starlette and ASGI servers have differing encoding/validation rules; **do not rely on final server exceptions** as your primary policy.

### An ASCII-Only Header Is an Intentional Contract

`X-Request-Id` in the example contains only an ASCII token. If the application needs to display a **Unicode username**, it is better to place the name in an **appropriately sink-encoded JSON/HTML body**, rather than forcing raw Unicode into a custom HTTP header.

If passing international filename parameters or HTTP metadata with specific syntax is genuinely needed, use the appropriate RFC/framework formatter; never convert Unicode into bytes arbitrarily.

## 15. Java Servlet: Fixed Field Names, Schema-Bound Values

Example with Jakarta Servlet:

```java
import jakarta.servlet.http.HttpServletResponse;
import java.util.regex.Pattern;

public final class ResponseMetadata {
    private static final Pattern REQUEST_ID =
        Pattern.compile("req-[A-Za-z0-9_-]{1,64}");

    public static void addRequestId(
            HttpServletResponse response,
            String requestId) {
        if (requestId == null ||
                !REQUEST_ID.matcher(requestId).matches()) {
            throw new IllegalArgumentException("Invalid Request ID");
        }

        response.setHeader("X-Request-Id", requestId);
        response.setHeader("Cache-Control", "no-store");
    }
}
```

A modern servlet container typically checks/sanitizes invalid header values at the wire-writing layer, though exact reactions vary by container and version. Do not skip application-level validation or test on one container and generalize to all.

**If the server supports HTTP/2**, the container may lowercase field names per protocol requirements. Code must not rely on header name casing to determine field identity.

For `Content-Disposition`, `Set-Cookie`, or security headers, prefer **framework builders** and constants instead of assigning raw input values.

## 16. Go `net/http`: `Header.Set` and Typed Values

Go provides `http.Header` with `Set`, `Add`, and high-level APIs like `http.SetCookie`.

```go
package api

import (
    "net/http"
    "regexp"
)

var requestIdPattern =
    regexp.MustCompile("^req-[A-Za-z0-9_-]{1,64}$")

func writeStatus(w http.ResponseWriter, requestID string) {
    if !requestIdPattern.MatchString(requestID) {
        http.Error(w, "Invalid request metadata", http.StatusBadRequest)
        return
    }

    w.Header().Set("X-Request-Id", requestID)
    w.Header().Set("Cache-Control", "no-store")
    w.Header().Set("Content-Type", "text/plain; charset=utf-8")
    w.WriteHeader(http.StatusOK)
    _, _ = w.Write([]byte("OK"))
}
```

**Do not** assume `Header.Set` replaces checking semantics for you. Even though `net/http` governs header serialization, values such as redirect URLs, CORS origins, or cookie attributes still require separate policies.

### Avoid `Header.Add` on Headers with Special Semantics

`Add` can create multiple values for the same field. Some headers accept list-style combining, yet **not every header may be joined with commas**. In particular, `Set-Cookie` has its own multi-field-line rules. Choose a field-structured API and do not merge header values whose semantics are unclear.

## 17. ASP.NET Core: Structure and Authorization

A C# minimal API example setting a custom header token:

```csharp
using System.Text.RegularExpressions;

var app = WebApplication.Create(args);

app.MapGet("/status", (HttpContext context) =>
{
    string requestId = "req-481";

    if (!Regex.IsMatch(
            requestId,
            @"\Areq-[A-Za-z0-9_-]{1,64}\z",
            RegexOptions.CultureInvariant))
    {
        return Results.BadRequest("Invalid request metadata");
    }

    context.Response.Headers["X-Request-Id"] = requestId;
    context.Response.Headers["Cache-Control"] = "no-store";

    return Results.Text("OK");
});

app.Run();
```

This illustrates validation before assignment. In a real application, use middleware to securely generate/propagate request IDs, ensuring clients cannot spoof them when used for log correlation, tracing, or incident investigation.

Typed APIs for cookies, redirects, file responses, and CSP middleware are generally better than manual string assignment. **ASP.NET/the HTTP server may reject newlines at serialization**, yet semantics should not rely on implicit framework behavior.

## 18. Content-Disposition: Filenames Are Not Free-Form Header Strings

`Content-Disposition` is commonly used to indicate inline or attachment content, carrying a `filename` parameter.

```http
Content-Disposition: attachment; filename="report-2026.csv"
```

An anti-pattern:

```javascript
// UNSAFE: filename is concatenated into header syntax.
res.setHeader(
  "Content-Disposition",
  'attachment; filename="' + untrustedFilename + '"'
);
```

Besides CR/LF, `filename` may contain quotes, backslashes, semicolons, Unicode characters, path separators, or inappropriate filenames. Blocking `\n` and concatenating strings does not solve this.

### Proper Direction

1. Download filenames must be server-built or validated against a **filename policy**.
2. Never use a raw client-supplied path as both filename and filesystem path.
3. Use the framework's **`Content-Disposition` formatter API**, supporting quoting/escaping and `filename*` when needed.
4. Limit length, control characters, and disallowed filenames/extensions.
5. Display filename is not file access permission: the server must still check authorization.
6. Send `Content-Type` and `X-Content-Type-Options: nosniff` per data type/policy.

Express example using the framework API:

```javascript
function sendCsvReport(res, csvBuffer) {
  // Server-owned name, not taken from raw input.
  res.attachment("report-2026.csv");
  res.set("Cache-Control", "private, no-store");
  res.send(csvBuffer);
}
```

`res.attachment` uses the framework's disposition logic rather than manually building the header string. If a filename comes from a user, run a **filename** sanitization/validation flow first, and never use it as a filesystem path.

## 19. Internationalized Content-Disposition: `filename` and `filename*`

A Unicode filename may need a parameter encoding mechanism appropriate for HTTP, such as `filename*` per relevant RFCs.

Conceptual pattern:

```http
Content-Disposition: attachment; filename="report.csv"; filename*=UTF-8''b%C3%A1o-c%C3%A1o.csv
```

This is a formatting example of a header, **not a recommendation to concatenate the `filename*` portion manually in application code**. Use a tested formatter suited to your framework.

Other filename pitfalls:

- Quotes and backslashes inside quoted-strings.
- CR/LF/control characters.
- Unicode normalization, byte length differing from character length.
- Slashes/backslashes, path segments, and OS-specific special device names.
- Extension spoofing, trailing dots, display-control characters.
- Differences in how browsers choose between `filename` and `filename*`.

**Do not encode the entire `Content-Disposition` value with `encodeURIComponent`**. If UTF-8 is needed in the filename, use the proper parameter encoding mechanism rather than turning the whole header into URL-encoded text.

## 20. Location: Open Redirect Can Happen Without CRLF

The `Location` header typically appears when the server redirects:

```http
HTTP/1.1 302 Found
Location: /account
```

If the client controls raw `next`:

```javascript
// AVOID: a valid single-line URL can still lead to an unapproved site.
app.get("/go", (req, res) => {
  res.redirect(req.query.next);
});
```

An HTTPS URL to another website can be **syntactically valid** and **contain no CRLF**, yet still cause open redirect/phishing.

### Route Keys Are Safer Than Free-Form URLs

```javascript
const REDIRECTS = new Map([
  ["home", "/"],
  ["dashboard", "/dashboard"],
  ["reports", "/reports"]
]);

function redirectByKey(res, key) {
  if (typeof key !== "string" || !REDIRECTS.has(key)) {
    throw new TypeError("Unsupported redirect");
  }
  res.redirect(303, REDIRECTS.get(key));
}
```

In production code, use only application-defined route keys. Users must still be authorized for the specific route/resource; a valid redirect does not grant access.

### If Dynamic URLs Are Allowed

You must use a URL parser and check **scheme, origin/hostname, port, credentials, destination path, and business policy** as required. Never use `startsWith("https://trusted.example")`, because spoofed hostnames or userinfo can bypass prefix matching.

## 21. Redirect URL Validation Must Match Sink and Origin

Internal redirect example in Node.js:

```javascript
function parseInternalRedirect(raw, appOrigin) {
  if (typeof raw !== "string" ||
      raw.length < 1 ||
      raw.length > 2048 ||
      raw !== raw.trim() ||
      /[\u0000-\u001F\u007F]/.test(raw)) {
    throw new TypeError("Invalid URL");
  }

  const base = new URL(appOrigin);
  if (base.protocol !== "https:") {
    throw new TypeError("Misconfigured base origin");
  }

  const dest = new URL(raw, base.origin);
  if (
    dest.protocol !== "https:" ||
    dest.origin !== base.origin ||
    dest.username ||
    dest.password
  ) {
    throw new TypeError("Redirect outside policy");
  }
  return dest.pathname + dest.search + dest.hash;
}
```

Benefits:

- CR/LF/controls are rejected before parsing.
- No unexpected schemes like `javascript:`.
- `//evil.example` resolves to an off-origin URL and is rejected.
- Uses origin comparison rather than prefix matching.
- Returns a relative reference from the parser.

**Limitations:** A same-origin path can still point to an unauthorized resource. For post-login redirects, mapping keys to fixed routes is usually better; if dynamic paths are kept, avoid differing proxy/backend normalization paths that could cause path traversal or chained redirects.

A `Location` safe from CRLF **is not automatically safe from open redirect**.

## 22. Set-Cookie: Do Not Concatenate Cookie Attributes with Raw Input

`Set-Cookie` has its own syntax and security semantics. Name/value, expiry, path, domain, `Secure`, `HttpOnly`, `SameSite`, and cookie prefixes all require consideration.

Anti-pattern:

```javascript
// AVOID: concatenating user input into Set-Cookie header.
res.setHeader(
  "Set-Cookie",
  "session=" + untrustedValue + "; Path=/"
);
```

The problem is not just CRLF. An out-of-grammar value can confuse parsers/cookie APIs; out-of-policy `Domain` or `Path` can widen cookie scope; missing `Secure`/`HttpOnly` or improper `SameSite` can weaken session protection.

### Use Structured Cookie APIs

```javascript
// Illustrative Express API. sessionToken must be server-generated
// and managed via a secure session mechanism; do not use raw input.
res.cookie("__Host-session", sessionToken, {
  httpOnly: true,
  secure: true,
  sameSite: "lax",
  path: "/",
  // Do not set domain with __Host- cookies.
  maxAge: 15 * 60 * 1000
});
```

This is a **policy example**, not a recommendation to use those exact TTL/SameSite values for every product. `__Host-` cookies must satisfy `Secure`, `Path=/`, and no `Domain`; test when deploying.

Do not let clients decide `Domain`, `Secure`, `HttpOnly`, `SameSite`, or session cookie names. When business preferences need cookie customization, permitted fields must be **enums/policies**, not raw `Set-Cookie` strings.

## 23. CORS: Permitted Origins, Not Arbitrary Header Text

`Access-Control-Allow-Origin` is an HTTP response header influencing whether browsers allow JavaScript on another origin to read the response.

A semantic bug:

```javascript
// AVOID reflecting every Origin.
res.set("Access-Control-Allow-Origin", req.get("Origin") ?? "*");
res.set("Access-Control-Allow-Credentials", "true");
```

Even if an `Origin` contains only valid characters and no CR/LF, arbitrary reflection makes the **CORS policy overly broad**. Combining wildcard `*` with credentials is also invalid for credentialed requests under browser policy.

### Exact Origin Allowlist

```javascript
const ALLOWED_ORIGINS = new Set([
  "https://app.example.test",
  "https://admin.example.test"
]);

function applyCorsPolicy(req, res) {
  const origin = req.get("Origin");
  res.vary("Origin");

  if (typeof origin !== "string" || !ALLOWED_ORIGINS.has(origin)) {
    // Do not emit Access-Control-Allow-Origin for out-of-policy sources.
    return;
  }

  res.set("Access-Control-Allow-Origin", origin);
  res.set("Access-Control-Allow-Credentials", "true");
}
```

**Key points:**

- A valid `Origin` is typically **scheme + host + optional port**, without path/query/fragment.
- Comparing **exact approved origin strings** is a safe option for a small server-managed set; never use `endsWith("example.test")` or substring matches.
- `null` origin has specific edge cases and must not be automatically permitted just for being a string.
- `Access-Control-Allow-Credentials` should only be used when credentialed cross-origin requests are truly required.
- For preflight, also enforce policy on `Access-Control-Allow-Methods` and `Access-Control-Allow-Headers` as needed, rather than reflecting every method/header from the client.
- Configure `Vary: Origin` appropriately for shared caches when responses have origin-dependent policies.

**CORS is not authentication/authorization**. APIs must still verify principals, object permissions, CSRF, and state-changing actions. Non-browser clients can send requests unrestricted by browser CORS enforcement.

## 24. Content-Security-Policy: Do Not Accept Raw Policies from Users

`Content-Security-Policy` (CSP) allows an application to declare policies for script, style, frame, and connection sources and other restrictions.

Illustrative policy:

```http
Content-Security-Policy: default-src 'self'; object-src 'none'; base-uri 'none'; frame-ancestors 'none'
```

A design flaw is letting users write raw CSP headers or concatenating unchecked input into directives like `script-src`.

```javascript
// AVOID: client dictates raw CSP directives.
res.set("Content-Security-Policy", req.query.csp);
```

Even when the string contains no CR/LF, a user can intentionally relax the policy. That is **policy injection**, not necessarily response splitting.

### Server-Owned CSP and Structured Nonces

```javascript
import crypto from "node:crypto";

function applyCsp(res) {
  const nonce = crypto.randomBytes(16).toString("base64");

  const directives = [
    "default-src 'self'",
    "script-src 'self' 'nonce-" + nonce + "'",
    "object-src 'none'",
    "base-uri 'none'",
    "frame-ancestors 'none'"
  ];

  res.set("Content-Security-Policy", directives.join("; "));
  return nonce;
}
```

Illustrative code must be integrated so the nonce is **freshly generated per response** and used properly on permitted scripts. How `script-src` behaves also depends on how the application builds HTML and other directives; never copy a sample policy directly into production without review.

**CSP header value validation** must protect **both syntax and policy-setting authority**. Use application constants/directive builders; do not consider newline blocking sufficient.

## 25. Cache-Control and Vary: Header Syntax Does Not Replace Cache Policy

Responses containing private data or sensitive information usually need appropriate cache configuration:

```http
Cache-Control: private, no-store
```

Whereas public static assets can use longer caching policies. If clients are allowed to choose:

```javascript
// AVOID: client dictates response cacheability.
res.set("Cache-Control", req.query.cachePolicy);
```

they can cause private data to be cached improperly, even if the header contains no control characters.

### Map Response Types to Constant Policies

```javascript
const CACHE_POLICIES = Object.freeze({
  privateData: "private, no-store",
  publicAsset: "public, max-age=300"
});

function applyCachePolicy(res, kind) {
  if (!Object.prototype.hasOwnProperty.call(CACHE_POLICIES, kind)) {
    throw new TypeError("Unsupported cache policy");
  }

  res.set("Cache-Control", CACHE_POLICIES[kind]);
}
```

**Distinction:** This is an allowlist of approved values. However, `kind` must not come from the client if a caller could declare a private resource as `publicAsset`. The server determines data classification and cacheability.

### `Vary`

If responses change based on `Origin`, `Accept-Encoding`, language, or other request headers, shared caches need to understand the corresponding variation dimensions. Setting `Vary` improperly can cause cache confusion or leak another principal's response.

**Do not let clients dictate raw `Vary`**. Let server middleware/frameworks and cache policy build headers consistently; test at the CDN/reverse proxy if present.

## 26. Content-Type, Charset, and X-Content-Type-Options

A `Content-Type` field can affect how browsers or clients interpret the body:

```http
Content-Type: application/json; charset=utf-8
X-Content-Type-Options: nosniff
```

Do not let clients choose arbitrary media types:

```javascript
// AVOID: caller chooses how the browser interprets the response.
res.set("Content-Type", req.query.contentType);
res.send(body);
```

Instead:

```javascript
const CONTENT_TYPES = new Map([
  ["json", "application/json; charset=utf-8"],
  ["text", "text/plain; charset=utf-8"],
  ["csv", "text/csv; charset=utf-8"]
]);

function applyContentType(res, format) {
  const mediaType = CONTENT_TYPES.get(format);
  if (!mediaType) {
    throw new TypeError("Unsupported response format");
  }

  res.set("Content-Type", mediaType);
  res.set("X-Content-Type-Options", "nosniff");
}
```

**Note:** Content type must match the **actual body**. If converting untrusted data into HTML, apply HTML encoding/sanitization for that sink; setting the right `Content-Type` does not make HTML data safe by itself.

`nosniff` is a useful protective layer in supporting browser contexts, but does not replace parser/data validation or avoiding script/markup injection in the body.

## 27. Header Values in Outbound HTTP Requests

Header injection can also occur in **backend HTTP clients**, not just server responses.

Example:

```javascript
// AVOID accepting raw headers objects from users.
await fetch(partnerUrl, {
  headers: req.body.headers
});
```

Even if the Fetch library rejects CR/LF, a user can request sending `Authorization`, `Host`, or out-of-scope headers, or try to alter request meaning.

### Send Only Declared Fields

```javascript
function parseClientTag(value) {
  if (typeof value !== "string" ||
      !/^[A-Za-z0-9_-]{1,40}$/.test(value)) {
    throw new TypeError("Invalid client tag");
  }
  return value;
}

async function requestApprovedPartner(url, rawTag) {
  const clientTag = parseClientTag(rawTag);

  const response = await fetch(url, {
    method: "GET",
    headers: {
      "Accept": "application/json",
      "X-Client-Tag": clientTag
    },
    redirect: "error"
  });

  return response;
}
```

**Limitations:** This code illustrates only the header schema. The `url` parameter must be constructed/checked separately under an **SSRF policy** (scheme, host, DNS/IP, egress, redirect, timeout). Do not treat this example as a complete HTTP client.

Credential values should be server-managed via a credential store, never accepted freely from requests and never accidentally forwarded to external hosts on redirect.

## 28. Host, Forwarded, and X-Forwarded-* Are Not Default-Trusted Metadata

An application behind a reverse proxy may read:

```text
Host
Forwarded
X-Forwarded-Host
X-Forwarded-Proto
X-Forwarded-For
```

These headers affect absolute URL construction, scheme/host detection, client IP, or redirect destinations. If trusting raw input from the Internet, the application may generate links with the wrong host, redirect unintentionally, or assign inaccurate identity/network zones.

### Correct Model

1. Define **trusted proxy hops** in infrastructure and framework configuration.
2. Outer proxies must **strip/rewrite** forwarding headers that clients could spoof.
3. The application trusts forwarded information only when requests arrive via an authenticated proxy path.
4. Use configured `PUBLIC_BASE_URL` or a server-managed host allowlist to build sensitive links.
5. Never use raw `Host`/`X-Forwarded-Host` as `Location` or password-reset URLs without verification.
6. Do not infer from `X-Forwarded-Proto: https` that the connection actually used TLS or is trustworthy.
7. Separate **source identity** policy from header value syntax.

**Host header injection** often needs no CRLF: the application merely accepts a valid hostname **outside the owned host set**, then uses it to build email links or redirects.

## 29. Connection, Transfer-Encoding, Content-Length: Not User-Configurable Headers

Certain headers directly control message framing or hop-by-hop behavior:

```text
Content-Length
Transfer-Encoding
Connection
TE
Upgrade
Trailer
Host / :authority
```

Do not expose an API letting clients arbitrarily write these fields. HTTP server frameworks normally manage them automatically based on message body and protocol version.

**HTTP request smuggling** typically arises when hops (proxies and backends) disagree on request boundaries, such as differing `Content-Length`/`Transfer-Encoding` handling. This is a header-parsing risk, yet **not identical** to an application letting newlines into a custom response header.

System-level controls:

- Use up-to-date HTTP stacks and proxies.
- Reject conflicting/non-compliant message framing per applicable standards.
- Do not let application code or callers arbitrarily write transport-level headers.
- Test request paths across HTTP/1.1–HTTP/2 hops or reverse proxies.
- Keep parsing/normalization policies consistent between edge and backend.
- Track protocol advisories/fixes relevant to the deployment.

**Blocking CRLF in a value is not a complete solution for HTTP request smuggling.** It must be addressed at the HTTP parser, proxy, and end-to-end protocol layers.

## 30. HTTP/1.1, HTTP/2, and HTTP/3 Represent Headers Differently

In HTTP/1.1, header field lines are interpreted from **textual message syntax**, with `CRLF` as a key part of framing. Hence raw CRLF injection is dangerous when code writes byte-level HTTP responses.

In HTTP/2 and HTTP/3, headers are represented as **field blocks** in protocols with their own framing/encoding, rather than individual HTTP/1.1 CRLF lines. However:

- HTTP/2 has rules for valid field names and values, including requiring field names to be lowercase and forbidding certain control characters in values.
- Certain hop-by-hop fields from HTTP/1.1 must not appear in the same way in HTTP/2.
- `:method`, `:scheme`, `:authority`, `:path` are HTTP/2-specific **pseudo-header fields**; application code should not allow input to construct them arbitrarily.
- HTTP/3 has corresponding field rules in its own framing environment.
- When proxies translate HTTP/2/3 to HTTP/1.1, **translation/normalization** remains a critical security boundary.

**Do not conclude "with HTTP/2, header injection no longer exists."** A value can violate semantics, contain forbidden characters, cause hop-handling differences, or relax policies like CORS/CSP/cookies even without literal CRLF line splitting.

Practice: always use HTTP framework APIs, per-field validators, and integration tests across the deployment's **exact protocol chain**.

## 31. Obs-Fold, Whitespace, and Parser Disagreement

Older HTTP versions had **obsolete line folding (obs-fold)**: a subsequent line starting with whitespace could be treated as a continuation of the field value. Modern standards discourage generating obs-fold and specify how recipients handle it.

Why does this matter?

- An older component may accept folded lines differently from a newer component.
- Proxies may normalize whitespace before forwarding.
- Manually stripping or replacing newlines with spaces can create differences between verifier and consumer.
- Merging headers with commas may be valid for list fields yet wrong for others.

**For application-generated header values**, do not accept CR/LF expecting HTTP recipients to "fold" or normalize them. Use compliant **one-line field serialization** and reject out-of-contract input.

Do not use a regex checking only `\r\n` if policy requires rejecting lone `\r` and `\n`; strings may traverse parsers/proxies behaving differently.

## 32. Unicode, Normalization, and Header Field Encoding

Example user-entered name:

```text
Báo cáo tháng Mười Một
```

This value fits well in a JSON body or HTML UI. Putting raw Unicode into a header value, however, depends on encoding, protocol, framework, and **field-specific grammar**.

Pitfalls:

- Assuming UTF-8 strings are always transmitted intact in every HTTP/1.1 header field.
- Coercing Unicode to Latin-1 and dropping invalid characters.
- Percent-encoding the **entire** header value instead of a single parameter needing encoding.
- Counting characters instead of bytes for size limits while ignoring encoding format.
- Treating Unicode normalization as a substitute for CRLF validation.
- Putting a Unicode filename into raw `filename="..."` without using a compliant builder.

### Correct Approach by Value Type

| Data | Better Channel |
| --- | --- |
| Unicode display text | JSON body / encoded HTML |
| Request/trace ID | Server-generated ASCII token |
| Download filename | RFC-compliant `Content-Disposition` formatter |
| Redirect URL | URL parser + policy; canonical URL serialization |
| Session cookie | Typed cookie API and server-generated token |
| CORS origin | Exact canonical-origin allowlist |
| Diagnostic metadata | Structured logs/traces instead of free-form custom headers |

**Byte-level acceptance cannot be treated as semantic or security validity.** A syntactically valid header must still obey business policy.

## 33. Percent Decoding: `%0d%0a` Is Not Raw CRLF at Every Step

URL query strings can contain percent-encoded characters. For example, `%0D` and `%0A` represent CR and LF once percent-decoded via appropriate URI/form parsing.

A processing path:

```text
Raw query bytes
   ↓
URL / form decoder
   ↓
Application string potentially containing CR/LF
   ↓
Header value sink
```

**Principle:** Validate the **value the sink actually receives**, after contract-defined decoding/normalization steps. Do not just run a regex on the raw URL and assume percent-encoded forms cannot become newlines later.

Conversely, do not "decode until no `%` remains" uncontrollably, as parsers/layers may interpret representations differently.

### Example Checking After `URLSearchParams`

```javascript
const params = new URLSearchParams("?label=good%0D%0Abad");
const value = params.get("label");

// Value has been decoded into a string containing control characters.
if (typeof value !== "string" || /[\r\n]/.test(value)) {
  throw new TypeError("Invalid header label");
}
```

For identifiers, using a **format allowlist** upfront is even better. Validation at the sink should still exist even when validated on request receipt, because data can be loaded via other paths.

## 34. Length Limits and Header Size DoS

Even header values without control characters can be oversized.

Potential consequences:

- HTTP servers/proxies/CDNs reject requests/responses because the header section exceeds limits.
- High memory or CPU consumption when serializing/parsing headers.
- Logs or traces recording huge values.
- Oversized cache keys/metadata or too many header values.
- Client/library incompatibility.
- Header values repeated many times in HTTP/2/3 field blocks.

**Limits must be per field:**

| Field | Illustrative Design Limit |
| --- | --- |
| Request/correlation ID | 1–64 token characters after prefix |
| X-Report-Label | Up to 120 printable ASCII chars, if genuinely needed |
| Redirect URL | Up to 2 KiB, plus scheme/origin/path policy |
| Filename | Character/byte limits per environment and formatter |
| CSP | Constant configuration; fixed-length dynamic nonce |
| CORS origin | Fixed allowlist set, not a free-form string |
| Cookie | Token with specific length/format, plus browser constraints |

Limits in the table are **illustrative design examples**, not mandatory HTTP RFC numbers. Choose based on real needs, proxy/provider limits, and client compatibility.

## 35. Email Header Injection Is a Different Sink from HTTP Header Injection

An email-sending application may generate `To`, `Cc`, `Bcc`, `Subject`, and MIME headers. Untrusted newlines in these fields can lead to **email header injection** if code builds raw messages manually.

```python
# AVOID: manually concatenating raw email headers with a user-supplied subject.
raw_email = "Subject: " + user_subject + "\r\n\r\n" + body
```

Although sharing the CR/LF line-altering mechanism, MIME email has **its own grammar, encoding, and libraries**. A generic HTTP header validator cannot handle all email fields.

Right direction:

- Use a MIME/email message builder library.
- Validate email addresses with an appropriate parser/schema.
- Do not let subject/recipient input create raw header lines.
- Do not let clients set fields like `Bcc` or `Reply-To` unless the feature permits it.
- Encode Unicode subjects via a standard library.
- Test newlines and multiple recipients in a test email environment, without sending real mail.

**General lesson:** Each protocol has its own parser and serialization boundary; CRLF injection must be stopped at the specific sink, not via a single universal escape function.

## 36. Logging and Observability: Newlines Can Forge Events

An application might decide to log raw header values for debugging:

```javascript
// Avoid writing user data directly into uncontrolled text logs.
logger.info("Client-Tag: " + req.get("X-Client-Tag"));
```

If the log format is line-based text without escaping control characters, input can forge log lines or cause log analysis tools to misread events.

**A value kept out of HTTP response headers can still be dangerous at the log sink.**

Recommendations:

- Use **structured logging** with a properly typed serializer.
- Never log cookies, bearer tokens, signed URLs, or unnecessary PII.
- If logging a custom identifier is needed, validate its format first.
- Encode/control-escape line breaks and control characters at the **log sink**, without treating that as a replacement for header validation.
- Record server-owned request IDs/trace IDs.
- Never put raw parser exceptions or header sections into public error responses.
- Design retention/access controls for logs and tracing.

Distinguish two tasks: **rejecting out-of-contract values at HTTP headers** and **escaping data when writing logs**. Both require separate policies.

## 37. Fail Closed and Handle Errors Without Creating Second-Order Header Injection

Some code catches an error and reflects the invalid input back into a response header:

```javascript
// AVOID:
try {
  res.setHeader("X-Client-Label", untrustedLabel);
} catch (error) {
  res.setHeader("X-Error-Value", untrustedLabel);
}
```

Thus, a validation error gets routed into **another header sink**.

Correct error path:

1. Parse input and validate per field **before writing headers**.
2. If the value is invalid, return an error with a **constant message** and appropriate status.
3. Do not place raw values into error headers, `Location`, cookies, or HTML responses.
4. Record a safe structured event containing only necessary metadata.
5. If the API must return a default, use a **server-owned safe constant**.
6. Do not call `res.writeHead`/`send` before validation completes if the response might already start sending.

Example:

```javascript
function safeLabelOrError(raw) {
  if (typeof raw !== "string" ||
      !/^[A-Za-z0-9 _.-]{1,120}$/.test(raw)) {
    return { ok: false, error: "INVALID_LABEL" };
  }
  return { ok: true, value: raw };
}
```

These lines illustrate an ASCII contract for a custom header. When Unicode text is needed, use the body or a field-specific serializer rather than arbitrarily loosening the regex.

## 38. Vitest: Testing CR/LF, Control Chars, and Token Format

For `validateRequestId` in Section 12:

```javascript
import { describe, it, expect } from "vitest";

describe("validateRequestId", () => {
  it("accepts properly formatted IDs", () => {
    expect(validateRequestId("req-481")).toBe("req-481");
    expect(validateRequestId("req-A_b-9")).toBe("req-A_b-9");
  });

  it.each([
    "req-ok\r\nX-Injected: marker",
    "req-ok\nnext",
    "req-ok\rnext",
    "req-\0id",
    "req-a\tb",
    "req-\u007f",
    "req-",
    "req-a".repeat(100),
    { id: "req-481" },
    null
  ])("rejects out-of-contract value: %s", (value) => {
    expect(() => validateRequestId(value)).toThrow();
  });

  it("does not silently strip newlines to form a different ID", () => {
    expect(() => validateRequestId("req-ab\ncd")).toThrow();
  });
});
```

**Data-type testing matters:** Do not call `String(value)` on an object/array and use the result as a header, because the contract requires a string token.

### Testing Node's Built-In Header API as Another Layer

```javascript
import { validateHeaderValue } from "node:http";
import { strict as assert } from "node:assert";

assert.throws(() => {
  validateHeaderValue("X-Report-Label", "valid\r\ninvalid");
});
```

Node provides syntax checking per the HTTP stack; this unit test **does not replace** semantic tests for `Location`, `Set-Cookie`, or CORS.

**Note:** If tests run on a different Node/`http` version than production, results do not guarantee identical behavior across all deployments. Also test through the reverse proxy when multiple hops exist.

## 39. Pytest: Testing Tokens on Starlette Responses

For `validate_request_id` in Section 14:

```python
import pytest

@pytest.mark.parametrize("request_id", [
    "req-ok\r\nX-Fake: value",
    "req-ok\nnext",
    "req-ok\rnext",
    "req-\x00",
    "req-a\tb",
    "req-",
    "req-" + "x" * 100,
    None,
    481,
    {"id": "req-481"},
])
def test_request_id_rejected(request_id):
    with pytest.raises(ValueError):
        validate_request_id(request_id)

def test_request_id_accepted():
    assert validate_request_id("req-481") == "req-481"

def test_response_has_exact_safe_header():
    response = build_response("req-481")
    assert response.headers["X-Request-Id"] == "req-481"
    assert response.headers["Cache-Control"] == "no-store"
```

This is a unit test for the validator/response object, **not a wire-format test**. It does not prove the frontend/proxy/CDN won't alter headers or mishandle duplicated fields.

### Do Not Test Only CRLF

A `Location` with an out-of-policy host URL won't be caught by `validate_request_id` tests, because that concerns **redirect semantics**. Each header must have its own test suite.

## 40. Go `httptest`: Single Exact Header Value, Invalid Input Blocked

For `writeStatus` in Section 16:

```go
package api

import (
    "net/http"
    "net/http/httptest"
    "testing"
)

func TestWriteStatusAccepted(t *testing.T) {
    rec := httptest.NewRecorder()
    writeStatus(rec, "req-481")

    resp := rec.Result()
    defer resp.Body.Close()

    if resp.StatusCode != http.StatusOK {
        t.Fatalf("status = %d", resp.StatusCode)
    }
    if got := resp.Header.Get("X-Request-Id"); got != "req-481" {
        t.Fatalf("unexpected request ID: %q", got)
    }
}

func TestWriteStatusRejectsNewline(t *testing.T) {
    rec := httptest.NewRecorder()
    writeStatus(rec, "req-ok\r\nX-Fake: marker")

    resp := rec.Result()
    defer resp.Body.Close()

    if resp.StatusCode != http.StatusBadRequest {
        t.Fatalf("status = %d", resp.StatusCode)
    }
    if resp.Header.Get("X-Request-Id") != "" {
        t.Fatal("rejected value must not appear in response header")
    }
    if resp.Header.Get("X-Fake") != "" {
        t.Fatal("unexpected header appeared")
    }
}
```

**Limitation:** `httptest.ResponseRecorder` is great for handler logic, but does not replace **testing over a TCP/HTTP protocol chain**, especially with reverse proxies or HTTP/2 downgrades.

## 41. Java/.NET: Testing Policy and Real Containers

### Java JUnit (Sketch)

```java
import static org.junit.jupiter.api.Assertions.*;
import org.junit.jupiter.api.Test;
import org.springframework.mock.web.MockHttpServletResponse;

class ResponseMetadataTest {
    @Test
    void rejectsControlCharacters() {
        MockHttpServletResponse response = new MockHttpServletResponse();

        assertThrows(
            IllegalArgumentException.class,
            () -> ResponseMetadata.addRequestId(
                response, "req-ok\r\nX-Fake: marker"
            )
        );

        assertNull(response.getHeader("X-Request-Id"));
    }

    @Test
    void allowsValidRequestId() {
        MockHttpServletResponse response = new MockHttpServletResponse();
        ResponseMetadata.addRequestId(response, "req-481");

        assertEquals("req-481", response.getHeader("X-Request-Id"));
    }
}
```

This example requires the Spring Test dependency for `MockHttpServletResponse` and the class from Section 15. It tests **helper policy**, not Tomcat/Jetty/Undertow and HTTP wire behavior.

### .NET xUnit (Sketch)

```csharp
using System.Text.RegularExpressions;
using Xunit;

public class HeaderPolicyTests
{
    private static bool IsValidRequestId(string? id) =>
        id is not null &&
        Regex.IsMatch(
            id,
            @"\Areq-[A-Za-z0-9_-]{1,64}\z",
            RegexOptions.CultureInvariant);

    [Theory]
    [InlineData("req-ok\r\nX-Fake: marker")]
    [InlineData("req-ok\nnext")]
    [InlineData("req-ok\rnext")]
    [InlineData("req-")]
    public void RejectsInvalidIds(string input)
    {
        Assert.False(IsValidRequestId(input));
    }

    [Fact]
    public void AllowsValidId()
    {
        Assert.True(IsValidRequestId("req-481"));
    }
}
```

Both test suites need complementary integration tests through real frameworks/servers to verify response status/headers, duplicated values, and errors on out-of-contract characters.

## 42. Integration Tests: Verifying Behavior Across the Entire Protocol Chain

A real deployment may follow the path:

```text
Browser / client
     ↓
CDN / WAF / API gateway
     ↓
HTTP/2 or HTTP/3 edge
     ↓
Reverse proxy → HTTP/1.1 backend
     ↓
Application framework
     ↓
Middleware/response headers
```

These hops may differ in:

- How header names/values are validated/normalized.
- Maximum header sizes.
- How duplicate fields and obs-fold are handled.
- How HTTP/2 pseudo-headers are converted to HTTP/1.1 fields.
- CORS/redirect/cache header rewriting.
- Cookie aggregation or caching behavior.
- Error responses and logging.

### Minimum Integration Test Suite

1. Send a valid field value and verify the header is returned accurately.
2. Send input containing CR/LF via the **official API path** (URL-encoded if the API reads query params) and confirm rejection before reaching the header sink.
3. Verify no fake marker header appears and status/body are not altered unexpectedly.
4. Verify invalid header values are not moved into a new error header.
5. Test `Location`: valid routes permitted, external URLs rejected.
6. Test `Content-Disposition`: filenames with quotes/Unicode are formatted properly by the builder; no new field can be created.
7. Test `Set-Cookie`: name/value/flags/Domain/Path comply with policy.
8. Test CORS: allowed/disallowed origins, credentialed requests, and `Vary`.
9. Test CSP: server-generated policy, nonces not reused outside design.
10. Test private data: caching behavior does not leak across shared caches.
11. Test HTTP/1.1, HTTP/2, and any active downgrade path.
12. Test middleware/error handlers, not just success endpoints.

**No destructive attacks are needed** to verify behavior. Use synthetic marker data in an authorized test environment, verifying protocol responses and side effects against isolated fixtures.

## 43. Header Value Validation Test Matrix

| Input / Scenario | Field / Sink | Expectation |
| --- | --- | --- |
| `req-481` | `X-Request-Id` | Accepted |
| `req-ok\r\nX-Fake: marker` | Custom header | Rejected |
| `req-ok\nnext` | Custom header | Rejected |
| `req-ok\rnext` | Custom header | Rejected |
| NUL/tab/control | Custom token | Rejected per strict profile |
| ID exceeding limit | Custom token | Rejected |
| Array/object instead of string | Custom token | Type rejected |
| Unicode display name | Custom ASCII header | Rejected or moved into body |
| Filename with quotes/Unicode | `Content-Disposition` | Formatter processes per standard |
| Filename with CR/LF | `Content-Disposition` | Rejected or raw value not used |
| Valid same-origin URL | `Location` | Accepted per policy |
| HTTP(S) URL with foreign host | `Location` | Rejected even without CRLF |
| Unknown URL scheme | `Location` | Rejected |
| `Origin` in allowlist | CORS | Only that origin permitted |
| `Origin` outside allowlist | CORS | Not reflected |
| CORS credentials with wildcard | CORS | Not misconfigured |
| Dynamic CSP from client | CSP | Raw policy disallowed |
| Public caching for private response | Cache-Control | Rejected per server classification |
| Cookie flag/Domain from client | Set-Cookie | Client not allowed to decide |
| `Content-Type` outside enum | Response type | Rejected |
| Raw `X-Forwarded-Host` from Internet | Proxy context | Untrusted unless via trusted proxy |
| Multiple `Set-Cookie` headers | Cookie serializer | Not improperly merged |
| Conflicting CL/TE in request | HTTP framing | Edge/backend handle consistently |
| Rule-violating HTTP/2 field | Protocol | Rejected per HTTP stack |
| Error response header | Error handler | Does not reflect raw invalid value |
| Oversized or repeated headers | Resource limit | Bounded |
| DB-stored label containing newline | Worker response | Re-validated at sink |
| CDN/proxy rewrite | End-to-end test | No unintended semantics created |
| Log containing newline value | Logging | Structured/escaped; no event forging |

**Each row needs its own test at the appropriate level.** A regex blocking CR/LF cannot prove CORS, redirect, cache, or proxy policies are secure.

## 44. Common Misconceptions

| Misconception | Correct Understanding |
| --- | --- |
| "Blocking `\r\n` alone is enough." | Must block lone CR or LF and validate per-field grammar. |
| "If the framework blocks newlines, every header is safe." | Syntax differs from CORS, redirect, cookie, and cache semantics. |
| "Header values are strings so injection is impossible." | Raw protocols/parsers may interpret control chars or field-specific grammar. |
| "Stripping newlines and continuing is safe handling." | Can alter values, hide errors, and create parser discrepancies. |
| "Use `encodeURIComponent` for every header." | URL encoding is not general HTTP field serialization. |
| "HTML escaping handles CRLF header injection." | HTML and HTTP headers have different grammars. |
| "`Content-Disposition` just needs filename concatenation." | Requires quoting/encoding and filename policy. |
| "`Location` without CRLF has no open redirect." | URL host/scheme/route still need checking. |
| "A syntactically valid `Origin` header is fine for CORS." | Origin must match an allowlist, not be reflected arbitrarily. |
| "User-supplied CSP is fine as long as it has no newlines." | Users can still weaken CSP while remaining syntactically valid. |
| "`Cache-Control` from clients is harmless." | Can break private data policies. |
| "`Set-Cookie` is just `key=value`." | Also involves flags, domain/path, expiry, and browser policy. |
| "`Host` and `X-Forwarded-*` are trustworthy because of a proxy." | Trust only when the proxy path is managed and spoofed headers are stripped. |
| "HTTP/2 has no CRLF so header injection is gone." | Field validity, proxy downgrades, and semantics still apply. |
| "Blocking CRLF in the app solves request smuggling." | Smuggling involves parser/framing across HTTP hops. |
| "DB data is more trustworthy than requests." | It can cause second-order header injection when reused. |
| "Logging entire headers for debugging carries no risk." | Can leak tokens or cause log forging. |
| "One unit test proves behavior through CDN/proxy." | Requires integration testing against the real stack. |

## 45. Synthesis Scenario: Multi-Tenant Report Export Service

An application provides CSV/PDF report downloads, uses post-processing redirects, sets correlation IDs, cookies, and CORS for a dashboard.

### Input Data

```json
{
  "reportId": "report-481",
  "format": "csv",
  "returnTo": "dashboard",
  "displayName": "Báo cáo tháng 11"
}
```

### Defensive Design

1. **Authentication:** identify principal, tenant, and report export permissions.
2. **Input schema:** `reportId` has its own grammar, `format` is an enum `csv/pdf`, `returnTo` is a key in the redirect allowlist.
3. **Server request ID:** middleware generates a `req-...` token, never trusting raw client IDs for security decisions.
4. **File generation:** server fetches the right tenant's data; enforces size limits, row limits, and a separate CSV formula-injection policy when needed.
5. **Content-Type:** chosen from a server-owned mapping.
6. **Content-Disposition:** uses a framework formatter with a policy-checked filename; never concatenates raw `displayName` into the header.
7. **Cache-Control:** responses containing private data use `private, no-store` per policy.
8. **Redirect:** server maps `returnTo` to an approved path rather than accepting a raw `next` URL.
9. **Cookies:** uses a typed API with `Secure`, `HttpOnly`, `SameSite`, and appropriate scope.
10. **CORS:** only approved dashboard origins; appropriate `Vary: Origin`.
11. **CSP:** static directives and server-generated dynamic nonces.
12. **Proxy:** trusted proxy configuration; never uses raw Host/Forwarded to build links.
13. **Audit:** logs operation, request ID, tenant, outcome; does not log signed download URLs or raw data.
14. **Tests:** CRLF/control values, Unicode filenames, external URLs, unknown CORS origins, cache leaks, HTTP/2→HTTP/1.1 proxy paths.

```mermaid
flowchart LR
    A[Request / DB / background job] --> B[Schema + tenant AuthZ]
    B --> C[Server-owned values / field-specific builders]
    C --> D{Header type}
    D -->|File| E[Content-Disposition formatter]
    D -->|Redirect| F[Route key → Location]
    D -->|Cookie| G[Typed cookie API]
    D -->|CORS/CSP/cache| H[Policy constants]
    E --> I[Framework HTTP serializer]
    F --> I
    G --> I
    H --> I
    I --> J[Reverse proxy / browser + tests]
```

**Desired outcome:** User input only selects permitted business parameters. It cannot dictate header names, delimiters, redirect destinations, cookie flags, or security policies emitted by the service.

## 46. Header Value Validation Review Checklist

- [ ] Inventoried all header sinks in HTTP responses, outbound HTTP clients, proxies/middleware, and background jobs?
- [ ] Distinguished **header name** and **header value**? Are names fixed or allowlisted?
- [ ] Identified which inputs from query, form, JSON, DB, queue, or upstream are used as header values?
- [ ] Defined a specific **type/grammar/length/semantics contract** per header?
- [ ] Do one-line custom values block CR, LF, NUL, and controls per profile?
- [ ] Avoided checking only `\r\n` while missing standalone CR/LF?
- [ ] Avoided silently stripping newlines and continuing with a different value?
- [ ] Validated values **after required decoding/normalization steps** before the sink?
- [ ] Used HTTP framework APIs instead of concatenating raw response lines?
- [ ] When frameworks do not support a value/security config, does the code fail closed?
- [ ] Avoided using URL/HTML encoding as a generic way to escape all headers?
- [ ] Do `X-Request-Id`/correlation IDs have a server-owned format and avoid being used for auth decisions just because clients sent them?
- [ ] Does `Content-Disposition` have a formatter and filename policy (quotes, Unicode, extensions, length)?
- [ ] Does `Location` use route keys/same-origin/trusted host validation to prevent open redirects?
- [ ] Does `Set-Cookie` use a typed API with server-controlled flags/Domain/Path/expiry?
- [ ] Does CORS origin use an exact allowlist, credentials policy, and `Vary`?
- [ ] Does CSP have a server-managed policy, proper nonce lifecycle, and no raw user directives?
- [ ] Are `Cache-Control`/`Content-Type` selected based on server data classification?
- [ ] Are `X-Content-Type-Options` and sink-appropriate output encoding applied where needed?
- [ ] Do outbound HTTP headers have allowlists so clients cannot send arbitrary Authorization/Host/Forwarded?
- [ ] Do trusted proxies handle `Host`/`Forwarded`/`X-Forwarded-*` according to an authenticated topology?
- [ ] Are transport-level headers like CL/TE/Connection owned by the HTTP stack?
- [ ] Are there regression tests for HTTP/1.1, HTTP/2, HTTP/3, and active proxy downgrade/normalization?
- [ ] Are header size/count limits configured at the framework/gateway?
- [ ] Do error handlers avoid reflecting invalid header values into new headers/bodies?
- [ ] Do logs/APMs mask credentials, cookies, signed URLs, and escape controls?
- [ ] Do tests cover invalid values with lone CR/LF, Unicode, NULL, tabs, lengths, and wrong types?
- [ ] Do tests verify the semantics of `Location`, CORS, CSP, Cookie, `Cache-Control`, and `Content-Disposition`?
- [ ] Are differences between unit mocks and real server/proxy wire behavior tested?
- [ ] If input contains private data or affects another tenant's resources, does the backend verify authorization before outputting information?

## 47. Key Takeaways

**Header value validation** means ensuring every value sent in an HTTP header **matches protocol syntax, cannot break field/message boundaries, and obeys the semantics of that header itself**. For custom single-line values, validate type and length, block CR/LF/control characters, and enforce a strict grammar allowlist whenever possible.

Yet **blocking CR/LF is not enough**: `Location` must prevent open redirects; `Content-Disposition` needs a structured formatter and filename policy; `Set-Cookie` needs a typed API and proper flags; CORS must enforce an origin allowlist; and CSP/Cache-Control/Content-Type must be decided by the server. Header names, framing/hop-by-hop headers, and trusted proxy metadata must never be exposed for arbitrary client configuration.

**Priority workflow:** **untrusted source → validate the right field → pick a structured builder/constant → use the HTTP framework serializer → test wire behavior through real proxies and versions**. Avoid raw HTTP string concatenation, silent CRLF stripping, wrong-context encoding, and assuming DB or proxy values are automatically trustworthy.

**Core invariant:** Users may supply **data values within contract bounds**, but must never decide **HTTP message framing syntax, privileged headers, access rights, or security policies** enforced by the server and browser.
