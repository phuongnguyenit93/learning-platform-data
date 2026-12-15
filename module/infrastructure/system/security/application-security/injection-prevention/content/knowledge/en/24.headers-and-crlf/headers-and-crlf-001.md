# HTTP Header Injection: When Untrusted Data Crosses the HTTP Header Boundary

## 1. What is HTTP header injection?

**HTTP header injection** is a class of vulnerabilities that occurs when untrusted data is used to **construct or modify HTTP header structures** without preserving the boundary between **data values** and **protocol syntax**. In HTTP/1.1, the line terminator used to end a header line is represented by the **CRLF** character pair: carriage return (`\r`, byte `0D`) and line feed (`\n`, byte `0A`). If an application or intermediary component concatenates data containing separator characters into a raw HTTP message, the data may be interpreted as a **new header**, alter an existing header, or terminate the headers section unintentionally.

This is a case of **injection**: input that is supposed to be a value within a field becomes **control syntax for the HTTP parser**. The flaw is often described using the following terms:

- **Response header injection:** data alters headers in the response sent by the server to the client.
- **HTTP response splitting:** certain implementation paths can allow input to break message boundaries, causing the remainder to be interpreted as another response or response body content, depending on the parser/proxy and exploitation conditions.
- **Request header injection:** the application constructs an outbound HTTP request from an untrusted value, allowing input to control new headers, request metadata, or request framing.
- **CRLF injection:** a name emphasizing the line-delimiter characters, which can also appear outside HTTP (log injection, other text protocols). **CRLF injection and header injection are not completely synonymous**.

**Merely seeing the string `\r\n` in a request does not mean the server is vulnerable to header injection.** You must verify whether the data reaches **HTTP header serialization/parsing** in a way that allows changing the protocol structure. Many modern HTTP frameworks/servers reject CR/LF characters in header values, yet an application can still be vulnerable when manually building raw HTTP, misusing a proxy/gateway, or bypassing validation through another library layer.

Within the *Injection Prevention* module, this lesson connects directly to SQL, LDAP, shell, template, and XSS: **control the data–syntax boundary at the specific parser in use**. HTML escaping, SQL parameter binding, or frontend validation does not automatically protect HTTP header structure.

### Learning Objectives

After this lesson, learners can:

1. Describe HTTP/1.1 structure and the meaning of CRLF, the blank line, and the headers section.
2. Distinguish header injection, response splitting, request smuggling, open redirect, and log injection by **where the boundary fails**.
3. Identify input sources and sensitive header sinks: `Location`, `Set-Cookie`, `Content-Disposition`, `Access-Control-Allow-Origin`, custom headers, and headers in outbound requests.
4. Use HTTP framework APIs properly, choose fixed header names, constrain values, and validate the semantics of each header type.
5. Understand HTTP/1.1, HTTP/2, proxy/gateway layers, and where protocol translation can invalidate assumptions.
6. Design negative tests, logging, and defensive checklists for both server responses and internal HTTP clients.

## 2. HTTP/1.1 Structure: Header Value vs. Header Line

A simple HTTP/1.1 response conceptually looks like:

```http
HTTP/1.1 302 Found
Location: /account/home
Cache-Control: no-store
Content-Length: 0

```

When transmitted over the wire in HTTP/1.1, each line is typically separated by **CRLF**; the terminator for the header section is **CRLF CRLF** (a blank line). In the display example above, an editor may show line breaks as `\n`, so **do not treat Markdown text formatting as evidence of actual bytes on the wire**.

Byte-level illustrative example:

```text
HTTP/1.1 302 Found\r\n
Location: /account/home\r\n
Cache-Control: no-store\r\n
Content-Length: 0\r\n
\r\n
```

The `\r\n` sequences in the code block represent **CR and LF characters**, not the 4 literal characters backslash-r-backslash-n during actual HTTP/1.1 serialization.

If an application layer writes raw bytes such as:

```text
"Location: " + untrusted_destination + "\r\n"
```

and allows `untrusted_destination` to contain line-delimiter characters accepted by the parser, part of the input can be treated as **another header line**. This is a broken data–protocol boundary.

**Important prerequisite:** the snippet above is an **anti-pattern model** of manually concatenating an HTTP message. It does not mean `res.setHeader("Location", input)` in Node.js, Java Servlet, or a modern HTTP library will automatically let CRLF pass through. Those high-level APIs may block invalid header values; you must check the behavior of the exact runtime, version, and proxy chain.

### Header Name, Header Value, and Framing Are Not the Same Data Type

| Component | Example | Principle |
| --- | --- | --- |
| Header name | `Location`, `Cache-Control` | Defined by the application/protocol; avoid accepting dynamic names from clients |
| Header value | `/account/home` | Validate CR/LF/control characters and **header-specific semantics** |
| HTTP/1.1 header delimiter | CRLF | Do not allow user data to create separators |
| Header/body delimiter | CRLF CRLF | Do not allow user data to decide boundaries |
| Framing metadata | `Content-Length`, `Transfer-Encoding` | Let a trusted HTTP stack manage these; do not concatenate from user input |
| HTTP/2 pseudo-headers | `:method`, `:path`, `:status` | Managed by the protocol stack, not arbitrary fields from requests |

A library may validate **field value syntax** without checking **semantics**: for example, `Location: https://attacker.example` is a syntactically valid header but may violate the application's redirect policy.

## 3. Threat Model: Data Sources and Where Headers Originate

Untrusted sources often come from more than just the query string:

- HTTP query/path/body, client headers (such as `X-Forwarded-*` if the proxy is untrusted), and cookies.
- Filename, report name, display name, or metadata from an uploaded file.
- User-entered URLs, links from partners/webhooks, or AI-generated content.
- A database record originally created from an earlier HTTP request.
- Message queues, notification workers, upstream API responses, or imported files.
- CMS configuration modified by an editor with limited privileges.

**Sinks** to inspect:

```mermaid
flowchart TD
    U["HTTP input / DB / queue / upstream / upload"] --> V["Parse, type, canonicalization"]
    V --> P{"Where is it used?"}
    P -->|"Response header"| R["Location / Set-Cookie / Content-Disposition / custom headers"]
    P -->|"Outbound request header"| Q["Authorization / X-* / Host / HTTP client"]
    P -->|"Raw HTTP message"| W["Write raw bytes over socket/proxy"]
    R --> H["HTTP server/gateway serializes"]
    Q --> C["HTTP client/gateway serializes"]
    W --> X["Risk of boundary loss if CRLF/parser mismatch exists"]
    H --> Y["Browser / cache / proxy interprets"]
    C --> Z["Upstream service interprets"]
```

### Identifying Trust Boundaries at Each Layer

1. **Business input:** Is the user allowed to choose a filename, or are they actually allowed to set an HTTP header?
2. **Application API:** By what method does the code convert input into a header? Does it use raw strings or custom serialization?
3. **Framework/library:** How does the running version validate CR/LF, header names, and encoding?
4. **HTTP server and reverse proxy:** Do they normalize, merge, or handle duplicate headers differently?
5. **Client and cache:** How is the final header interpreted? Can it be cached, redirected, or set cookies outside policy?

Each layer can transform data. **Input that passed validation at one layer is not automatically semantically valid at the next layer.** Do not conclude "we have a framework, so we don't need redirect/filename/CORS controls."

## 4. Distinguishing HTTP Header Injection from Related Vulnerabilities

| Flaw | Broken Boundary | Requires CRLF? | Example Impact |
| --- | --- | --- | --- |
| **Header injection** | Data becomes an unintended header field/line | Often linked to CR/LF in HTTP/1.x, but also faulty API/header mappings | Alters response/request metadata |
| **HTTP response splitting** | One response is improperly split into multiple messages/parts by a parser | Usually relies on CRLF on an HTTP/1.x path | Cache poisoning or content injection depending on conditions |
| **Open redirect** | `Location` target is decided by the user outside policy | **No** | Redirects to an unapproved host |
| **HTTP request smuggling/desync** | Frontend/backend disagree on request/framing boundaries | Not necessarily from a CRLF in a header value; depends on framing/parser | Request desynchronization |
| **Host header poisoning** | App trusts `Host` or forwarded host without authority | Not necessarily | Generates absolute URLs/reset links with wrong domain |
| **Log injection** | Data becomes fake log lines/events | Can use CR/LF but unrelated to HTTP wire | Corrupts audit trail or log parser |
| **XSS** | Data becomes HTML/JS executed by the browser | No | Script runs in browser |
| **Cookie fixation/overwriting** | Cookie identity/attributes are set outside policy | Not necessarily | Session/cookie operates improperly |

A single request can contain **multiple flaws at once**. For example, a redirect endpoint using `Location` without validating the URL can suffer from **open redirect** even if the HTTP stack rejects CRLF; if the code also writes raw HTTP responses manually, there is an additional risk of header injection.

**Accurate classification helps fix the right layer.** Blocking CRLF does not replace a destination allowlist; adding a URL allowlist does not fix raw header concatenation.

## 5. Conceptual Example: A Location Value Becomes Another Header Line

Suppose an application manually constructs an HTTP/1.1 response using string concatenation:

```text
HTTP/1.1 302 Found\r\n
Location: <value from request>\r\n
Cache-Control: no-store\r\n
\r\n
```

If an unhandled value contains a newline character and text resembling another header, in an **unsafely self-serialized system** it can alter the layout seen by the HTTP parser. This is a **structural simulation**, not instructions for exploiting a real endpoint.

Test-only example:

```text
Structured data value: "/home\r\nX-Demo-Injected: yes"

Secure expectation:
- The API rejects values containing CR/LF before setting Location; or
- The HTTP library raises an error when serializing the header.

A separate header must not appear:
X-Demo-Injected: yes
```

**Point to note:** A modern framework may throw an exception when it sees this character. That is a **good outcome of syntactic defense**; the application still needs to handle the exception as an input error and return a controlled response, rather than falling back to a raw socket or performing custom encoding/decoding that defeats the library's protection.

### Why Is Data Encoding Not Sufficient Proof?

A string containing the literal characters `%0d%0a` may differ from two actual CR/LF bytes. Depending on where input is decoded:

1. The HTTP server parses the URL/query and may percent-decode it.
2. The framework/controller may normalize/decode further.
3. Another helper may treat the raw string as a URL and encode or decode it again.
4. The HTTP serializer processes the value after those transformations.

Do not "block the string `%0d%0a`" and assume safety if another layer still decodes into CR/LF; conversely, do not decode repeatedly until escapes disappear, because that can **create new data after validation**. Explicitly define the **data representation after parsing/canonicalization**, validate on the **actual value used at the sink**, and let the HTTP stack serialize it.

## 6. Security Impact: Not Every CRLF Leads to the Same Consequence

Impact depends on whether the parser actually creates a new header, whether the response is split improperly, and the authority of the headers involved:

| Possible Impact | Conditions to Examine |
| --- | --- |
| Altered header metadata | One or more components accept an unintended header line |
| Out-of-policy redirect | Application uses a `Location` value without a destination policy, even without CRLF |
| Altered cookie | Header/cookie is added or overwritten in a way the client accepts |
| Cache poisoning | A shared cache processes headers/framing and cache keys under enabling conditions |
| Content-type confusion | `Content-Type`/body is interpreted differently than expected; browsers have additional configuration-dependent effects |
| Response splitting | HTTP/1.x serializer/parser/proxy is tricked regarding message boundaries |
| Security header bypass | Protective headers are replaced/merged according to component-specific semantics |
| Log/observability confusion | Raw header/input is written with newlines into logs or audit events |

**Do not automatically jump to "RCE" or account takeover just because a marker header appears.** To assess severity, you must know which header is controlled, how the browser/cache/proxy handles duplicate headers, whether target users share the same origin/cookies, and what side effects actually occur.

### Response Splitting Requires Additional Conditions

Being able to create **a second header line** does not by itself prove you can create **another HTTP response**. Wire-level response splitting depends on HTTP version, message framing, keep-alive, proxy buffering, server serializer, client parser, and the relationship between requests/responses. Evaluate this phenomenon using an **authorized test harness**, rather than inferring it from a string appearing in an HTML response.

## 7. Location: CRLF Prevention Must Be Paired with a Redirect Policy

`Location` frequently appears in redirect responses (`301`, `302`, `303`, `307`, `308`) and certain other responses. A "return to previous page" feature might read `next` from the query string and place it into the header:

```js
// UNSAFE regarding destination policy:
app.get("/return-unsafe", (req, res) => {
  res.redirect(req.query.next);
});
```

The example above illustrates an **open redirect** when using a client-supplied URL without a policy. One should not interpret this to mean Express allows CRLF into response headers by default: the HTTP stack may strip/reject invalid header characters. However, even when CRLF is blocked, the server can still redirect to an unintended destination.

### Preferred Approach: Server-Owned Return Routes

An endpoint that only needs to return to one of a few screens can accept a route key and map it to a literal path:

```ts
const RETURN_ROUTES = {
  home: "/account/home",
  profile: "/account/profile",
  billing: "/account/billing",
} as const;

type ReturnKey = keyof typeof RETURN_ROUTES;

function returnPathFromKey(key: unknown): string {
  if (typeof key !== "string" ||
      !Object.prototype.hasOwnProperty.call(RETURN_ROUTES, key)) {
    return RETURN_ROUTES.home; // Fixed internal fallback.
  }
  return RETURN_ROUTES[key as ReturnKey];
}

// Express example: request must have session/auth and appropriate route policy.
app.get("/return", requireAuth, (req, res) => {
  const path = returnPathFromKey(req.query.next);
  return res.redirect(303, path);
});
```

This mapping prevents the user from choosing a raw URL or header-control string for `Location`. **It does not replace authorization on the target screen**: the user still needs permission checks to view billing/profile data at the corresponding route. If a flow requires an external URL, you must use a URL parser and a policy-specific allowlist, not just a character pattern.

### Should All `%` and Space Characters Be Forbidden?

No. These characters can be valid in a URL once properly encoded. Instead of blacklisting individual strings, define the **accepted data type**: route key, normalized relative path, or allowlisted absolute HTTPS URL. Pass the data into the framework's redirect API rather than writing a full `Location: ...\r\n` header via string concatenation.

## 8. Set-Cookie: Name, Value, and Attributes Are a Security Structure

`Set-Cookie` has its **own grammar** consisting of cookie name/value and attributes such as `Secure`, `HttpOnly`, `SameSite`, `Path`, `Domain`, and `Max-Age`. A typical example:

```http
Set-Cookie: session=opaque-value; Path=/; Secure; HttpOnly; SameSite=Lax
```

If an application builds the header by concatenating strings from the request, it can allow untrusted data to affect the **cookie structure**, even if a new header cannot be created:

```js
// UNSAFE: manually concatenating name/value/attributes from the client.
const header =
  "session=" + req.query.session +
  "; Path=" + req.query.path;
res.setHeader("Set-Cookie", header);
```

The code above is an anti-pattern regarding **trust/cookie semantics**: even if the HTTP framework blocks CRLF, the `session`/`path` values are still controlled by the client and can create unintended cookies. Never use a client-suggested value as an authoritative session ID.

### Designing Cookies via a Structured API

```ts
import { randomBytes } from "node:crypto";

function issueSessionCookie(res: any): void {
  // Illustrates server-side token generation only; production must
  // store/verify sessions, rotate, expire, and revoke properly.
  const token = randomBytes(32).toString("base64url");

  res.cookie("session", token, {
    httpOnly: true,
    secure: true,
    sameSite: "lax",
    path: "/",
    maxAge: 15 * 60 * 1000,
  });
}
```

Express's `res.cookie` API prepares/structures `Set-Cookie` for common attributes; token/session management still needs dedicated design, and **do not use the illustrative function above as a complete auth system**. Cookie names and attributes should be configured by code. Attributes like `Domain` should only be enabled when truly needed and belonging to a managed domain.

**Limitations:** `HttpOnly` helps reduce JavaScript's ability to read cookies via certain APIs, but it does not fix XSS, header injection, or CSRF. `SameSite` helps mitigate certain CSRF cases, but does not replace tokens/Origin policy when the architecture requires them. `Secure` restricts cookie transmission to HTTPS contexts; it does not authenticate the cookie owner.

### Duplicate Set-Cookie and Header Merging

`Set-Cookie` is special: a single response can have **multiple `Set-Cookie` lines**, and they must not be folded into a comma-separated list under a generic header-handling model. A proxy or helper that rewrites multiple headers without understanding their semantics can alter cookie behavior. Let a dedicated framework/server manage them, and test the reverse proxy path if the system relies on setting multiple cookies.

## 9. Content-Disposition: Untrusted Filenames Can Affect Download Headers

An invoice export endpoint typically returns:

```http
Content-Disposition: attachment; filename="invoice.pdf"
Content-Type: application/pdf
```

The display filename might come from a report title, customer name, or uploaded filename. If code concatenates a raw `filename` into the `Content-Disposition` value, the application can introduce **unexpected parameter syntax**, such as quotes or semicolons breaking structure when the serializer does not handle them properly; CR/LF characters also create risks at the HTTP header layer if allowed through.

**Anti-pattern:**

```js
// UNSAFE: name from request enters header syntax.
res.setHeader(
  "Content-Disposition",
  'attachment; filename="' + req.query.name + '"'
);
```

**Preferred solution:** generate download filenames from a **controlled ID or metadata**, and use the framework's header/cookie/download API or a library that implements compliant `Content-Disposition` syntax. For example, when only a server-generated name is needed:

```ts
function downloadInvoice(res: any, invoiceId: string): void {
  if (!/^[0-9a-f]{32}$/.test(invoiceId)) {
    throw new Error("INVALID_INVOICE_ID");
  }

  const filename = "invoice-" + invoiceId + ".pdf";
  // Express response helper builds Content-Disposition for filename.
  // When using this helper, only pass names with a clear policy.
  res.attachment(filename);
  res.type("pdf");
  // Then stream the authorized PDF content over the response.
}
```

This illustrates how to constrain the **filename domain** and let the helper handle serialization. It does not perform authorization on the invoice; a real service must verify that the invoice belongs to the principal/tenant, protect against directory traversal, and set appropriate headers before streaming.

### Internationalized Filenames

If business requirements need Unicode filenames, use **`filename*` with RFC 5987 encoding** and an appropriate `filename` fallback. **Do not concatenate raw Unicode, quotes, CRLF, or delimiters directly into the header**; choose a library supporting `Content-Disposition` with proper encoding/quoting. Header-safe encoding for a filename **does not automatically verify the path/ownership** of the downloaded file.

### Do Not Merely Forbid CRLF

A filename without CRLF can still cause bugs if used as a **filesystem path** or if it produces an inappropriate download filename. The server should separate:

1. **Storage key/file ID** owned by the backend.
2. **Display filename** governed by policy and `Content-Disposition` encoding.
3. **Download authorization** verified on the actual object.

Do not let input control all three just because it passed a frontend regex.

## 10. CORS and Custom Headers: Valid Values Are Not Necessarily Policy-Compliant

An endpoint might read `Origin` from the request and reflect it directly into `Access-Control-Allow-Origin`:

```js
// UNSAFE regarding CORS policy if reflecting arbitrary origins:
res.setHeader("Access-Control-Allow-Origin", req.headers.origin);
res.setHeader("Access-Control-Allow-Credentials", "true");
```

This is not necessarily CRLF injection: the HTTP stack may have already validated header syntax, yet the **CORS policy is overly permissive** if the application trusts any Origin alongside credentials. CORS controls a browser's ability to read cross-origin responses according to its rules; it does not replace server authentication or object authorization.

### Exact Origin Allowlist

```ts
const ALLOWED_ORIGINS = new Set([
  "https://app.example.org",
  "https://admin.example.org",
]);

function applyCorsForApprovedOrigin(req: any, res: any): void {
  const origin = req.headers.origin;
  if (typeof origin !== "string" ||
      !ALLOWED_ORIGINS.has(origin)) {
    return; // Do not grant CORS access for out-of-policy origins.
  }

  res.setHeader("Access-Control-Allow-Origin", origin);
  res.setHeader("Access-Control-Allow-Credentials", "true");
  res.vary("Origin");
}
```

This pattern enforces an **exact-origin allowlist** and uses `Vary: Origin` so caches know the response depends on the Origin header. Production must also configure preflight (`OPTIONS`) handling, methods, allowed headers, `Access-Control-Max-Age`, and credential semantics per contract. Only reflect the origin **after an exact check**; never accept origins based on flawed suffix checks or `includes` substring matches.

### Header Names Are Part of Control Authority

A generic API such as:

```json
{
  "headers": {
    "X-Feature-Mode": "preview",
    "Set-Cookie": "arbitrary-value"
  }
}
```

should not be forwarded directly into response headers. **Header names are also control structures**, not just values. Ordinary clients must not be allowed to decide `Set-Cookie`, `Location`, `Content-Length`, `Transfer-Encoding`, `Content-Security-Policy`, or `Access-Control-Allow-Origin`. If the product offers custom header configuration, establish an **allowlist of permitted header names**, a per-header value schema, and block security/framing headers for each use case.

### Protective Headers Should Be Managed by the Application/Proxy

Headers such as `Content-Security-Policy`, `X-Content-Type-Options`, `Strict-Transport-Security`, and `Referrer-Policy` must be configured based on deployment/route policy. Never allow a user-controlled "customHeader" field to override or disable these protective headers.

## 11. Request-Side Header Injection: Outbound HTTP Is Also a Sink

Not only HTTP **responses** have headers. Backends routinely call identity providers, payment gateways, webhook endpoints, search services, or partner APIs. A feature might take `tenantKey`, `traceId`, or metadata from a request and place it into **outbound request headers**.

Anti-pattern for building raw HTTP requests:

```text
GET /api/status HTTP/1.1\r\n
Host: services.example.org\r\n
X-Client-Note: <untrusted input>\r\n
\r\n
```

If the application concatenates raw bytes and accepts CR/LF in `X-Client-Note`, outbound request boundaries can be broken, creating unintended request headers. When using a standard HTTP client library, many header values containing CR/LF are rejected; however, **do not rely on that as sufficient for policy**: input can still alter the value of a legitimate header or point the request to an unauthorized destination.

### Use Structured Header APIs and Fixed Names

```js
async function getPartnerStatus(rawJobId, rawTraceId) {
  const jobId = String(rawJobId);
  if (!/^[A-Za-z0-9_-]{1,64}$/.test(jobId)) {
    throw new Error("INVALID_JOB_ID");
  }

  const traceId = String(rawTraceId);
  if (!/^[A-Za-z0-9_-]{1,64}$/.test(traceId)) {
    throw new Error("INVALID_TRACE_ID");
  }

  const headers = new Headers();
  headers.set("Accept", "application/json");
  headers.set("X-Trace-ID", traceId);

  const url = new URL(
    "/api/status/" + encodeURIComponent(jobId),
    "https://services.example.org"
  );

  const response = await fetch(url, {
    method: "GET",
    headers,
    redirect: "error",
  });

  if (!response.ok) throw new Error("PARTNER_REQUEST_FAILED");
  return response.json();
}
```

This is a structured **HTTP client** example, not a complete design covering timeouts, data schemas, or SSRF. In runtimes supporting the standard Web `Headers` API, `Headers.set` checks header name/value formatting; the application still **actively validates the value domain** of `X-Trace-ID` and does not let the user choose header names. Real production clients require deadlines, body-size limits, content-type/schema checks, network policies, and appropriate auth.

**Note:** Calling `String(rawJobId)` can coerce objects or `null` into strings; if the contract requires a string, production code should check the type before normalizing rather than relying on implicit coercion. The short pattern here rejects invalid input types for the illustrative ID, and is not a general-purpose HTTP filter.

### Outbound Request Headers That Must Not Be Arbitrarily Forwarded

| Header | Risk When Forwarding Uncontrolled Client Values |
| --- | --- |
| `Authorization` | Sends or spoofs credentials to the wrong upstream |
| `Cookie` | Leaks sessions or causes identity confusion |
| `Host` / `:authority` | Alters authority/routing, affecting virtual hosts and policies |
| `X-Forwarded-Host` / `X-Forwarded-Proto` | Spoofs information that must be determined by a trusted proxy |
| `Content-Length` / `Transfer-Encoding` | Framing conflicts, risk of parser mismatch |
| `Connection` and hop-by-hop fields | Must not be forwarded as arbitrary end-to-end metadata |
| `Origin` / `Referer` | Alters source information that may affect upstream logic |
| `X-Internal-Role` / `X-Tenant` | Alters identity/privileges if upstream trusts unauthenticated headers |

An HTTP proxy or service-to-service gateway needs a **header forwarding policy**: strip or regenerate sensitive headers from authoritative sources rather than copying all of `req.headers` to another request. In particular, user/tenant identity must only be accepted via an **authenticated identity mechanism**, not based on an external client-sent `X-User-Id`.

### SSRF Differs from Request-Header Injection

An HTTP client can validate headers perfectly and still call an out-of-policy URL supplied by the user. That is the **Server-Side Request Forgery (SSRF)** or egress-abuse surface. If the server fetches a client-chosen URL, appropriate scheme, host, port, DNS/IP, redirect, and network routing policies are required. Forbidding CRLF in headers **does not fix SSRF**.

## 12. HTTP/2 and HTTP/3: Do Not Apply the "CRLF Line" Model Mechanically

HTTP/2 does not serialize requests/responses as HTTP/1.1 text lines delimited by CRLF. It uses **binary frames**, header fields encoded in **header blocks**, and **pseudo-headers** such as `:method`, `:path`, `:scheme`, `:authority`, or `:status` depending on message role. HTTP/3 uses framing over QUIC and QPACK; it likewise does not use HTTP/1.1 CRLF text lines on the wire.

This leads to two conclusions:

1. A CRLF payload demonstrating **HTTP/1.1 response splitting** does not automatically trigger the same mechanism over a direct HTTP/2/3 connection.
2. **HTTP header injection has not disappeared**: systems may translate H2/H3 ↔ H1 at a proxy/gateway, mishandle invalid header values, or apply header name/value policies inconsistently.

### Why Does Protocol Translation Need Testing?

```mermaid
flowchart LR
    B["Browser HTTP/2/3"] --> G["CDN / reverse proxy"]
    G -->|"HTTP/1.1"| A["Application server"]
    A -->|"Header API"| G
    G --> B
    G -.-> C["Normalization, duplicates, forwarding"]
```

Proxies may handle header names, duplicate fields, `Content-Length`, transfer encoding, or invalid bytes differently from the backend. In misconfigured or buggy implementations, a value considered valid at one layer can be interpreted differently when downgraded to HTTP/1.1. Therefore, **end-to-end testing across the exact topology** is necessary, not just unit tests directly against handlers.

### Rules to Remember

- HTTP/2 defines its own validity rules for header fields and does not use HTTP/1.1's `Transfer-Encoding: chunked` mechanism; connection/hop-by-hop headers also have different constraints.
- `:authority` and `Host` must be handled by the HTTP stack/proxy according to protocol version rules; applications should not manually construct pseudo-headers from input.
- Never convert HTTP/2 headers into text lines using string concatenation.
- Do not label every header/frame mismatch as **HTTP request smuggling**; that phenomenon requires evidence that components genuinely disagree on framing and can corrupt request boundaries.
- During investigations, document the **HTTP version at the client, gateway, and backend**, along with all rewrite steps.

**The security boundary remains the same:** a trusted HTTP framework produces the protocol representation; the application provides only **fixed header names and valid values**, never letting data become framing syntax.

## 13. Proxies and Trusted Forwarding: Host/X-Forwarded-* Are Not Inherently Authoritative

Many applications construct absolute URLs (password reset links, canonical links, redirects) based on the request's hostname/protocol. If code trusts `Host` or `X-Forwarded-Host`/`X-Forwarded-Proto` improperly, an attacker can influence generated URLs even without CRLF.

Anti-pattern example:

```js
// UNSAFE if req.headers.host is not verified at the edge:
const passwordResetUrl =
  "https://" + req.headers.host + "/reset?token=" + resetToken;
```

Consequences can include reset links with the wrong hostname or token leakage through dependent flows. **The preferred solution is configuring the public origin from a trusted source**, rather than building it from raw request headers:

```js
const PUBLIC_ORIGIN = "https://app.example.org";

function buildPasswordResetUrl(token) {
  const url = new URL("/reset", PUBLIC_ORIGIN);
  url.searchParams.set("token", token);
  return url.toString();
}
```

This example does not implement all reset-token protection requirements (short lifetime, single use where appropriate, storing hashes, anti-enumeration, protecting logs/referrers). It solely illustrates **separating URL authority from client-controllable headers**.

### If Reading Information Provided by a Reverse Proxy Is Required

- Identify **which proxies are trusted**, their addresses/connection paths, and configure stripping/rewriting of incoming forwarded headers at the edge.
- Do not enable overly broad `trust proxy` settings if requests can reach the app server directly without passing through the controlled proxy.
- Use framework APIs configured with trusted proxies rather than arbitrarily parsing `X-Forwarded-For`/`Forwarded` strings yourself.
- Define host allowlists/public origins and tenant routing from authoritative configuration sources.
- Test both the **proxied path** and any proxy-bypass path (if the network permits), duplicate headers, and out-of-policy hosts.

An `X-Internal-User` header is merely text if there is no authentication/anti-spoofing mechanism protecting it. When making authorization decisions, use verified identity rather than trusting a header name that looks "internal."

## 14. Node.js/Express: High-Level APIs, Errors, and Value Policies

In modern Node.js, HTTP APIs enforce checks against **invalid header names/values**. For example:

```js
import { validateHeaderName, validateHeaderValue } from "node:http";

function setSafeOpaqueRequestId(res, input) {
  if (typeof input !== "string" ||
      !/^[A-Za-z0-9_-]{1,64}$/.test(input)) {
    throw new Error("INVALID_REQUEST_ID");
  }

  validateHeaderName("X-Request-ID");
  validateHeaderValue("X-Request-ID", input);
  res.setHeader("X-Request-ID", input);
}
```

The `validateHeaderValue` function checks whether a value is suitable for use as an HTTP header according to the Node API; the **opaque ID regex check** here adds the business contract. A header value accepted by Node can still violate policy if it is `Location`, `Set-Cookie`, CORS origin, or a filename.

### Do Not Catch Errors and Write Raw Responses

A dangerous anti-pattern is when `setHeader` rejects input and the developer falls back to a manually constructed response via `socket.write(...)` to "preserve compatibility." That can **nullify the exact security check** the framework provides. When receiving an invalid header value, reject the input or apply a defined normalization rule for that **specific data type**, then use the structured API again.

### Avoid Granting Control Over Reserved Headers

Do not allow a request to send a `headers` object and iterate over every key to call `res.setHeader(key, value)`. Even though Node blocks CRLF and invalid names, clients could still alter `Content-Security-Policy`, CORS, cookies, caching, or redirects. **A header name allowlist and authorization** are still required.

## 15. Python/Starlette/FastAPI: Structured Responses and Redirect Policy

With FastAPI/Starlette, developers can attach headers to a `Response` or use `RedirectResponse`. For example, a callback that only allows returning to one of two routes:

```python
from fastapi import FastAPI, Query
from fastapi.responses import RedirectResponse

app = FastAPI()

RETURN_PATHS = {
    "home": "/account/home",
    "settings": "/account/settings",
}

@app.get("/return")
def return_page(next_page: str = Query("home", max_length=32)):
    path = RETURN_PATHS.get(next_page, "/account/home")
    # RedirectResponse uses the framework's structured API.
    return RedirectResponse(url=path, status_code=303)
```

These routes still require authentication and authorization in a real app. `RedirectResponse` does not decide which screens the caller is allowed to view; it only assists in constructing the response. Depending on the actual framework/version and HTTP server, invalid header bytes may be rejected at different layers, so **do not treat exception-free execution as proof that all header values are valid**.

### Custom Header Derived from Input

```python
import re
from fastapi import HTTPException, Response

REQUEST_ID = re.compile(r"[A-Za-z0-9_-]{1,64}\Z")

def attach_request_id(response: Response, value: str) -> None:
    if not REQUEST_ID.fullmatch(value):
        raise HTTPException(status_code=400, detail="INVALID_REQUEST_ID")
    response.headers["X-Request-ID"] = value
```

The tight regex here is appropriate because **request ID is an opaque token in the illustrative system**; do not turn this regex into a universal rule for filenames, locations, cookies, or Unicode titles. In practice, request/correlation IDs should generally be **generated by the server/gateway**, rather than trusting raw client values as audit IDs.

### Response Headers Should Not Be a Mechanism for Passing Long/Arbitrary User Data

If you need to return descriptions, comments, or large structured JSON, place it in the **response body** with the proper `Content-Type` and schema, instead of stuffing it into custom headers. Headers have size and format restrictions; moving arbitrary user content into headers both widens the injection surface and invites proxy/browser compatibility issues.

## 16. Java/Spring: Typed Headers, RedirectView, and Input Normalization

In Spring MVC, response headers can be constructed using `HttpHeaders` and `ResponseEntity`. Using structured APIs prevents code from manually writing `Header-Name: value\r\n`, yet developers must still control header names, values, and business policy.

### Safer Example for a Tracking Code

```java
import java.util.regex.Pattern;
import org.springframework.http.HttpHeaders;
import org.springframework.http.ResponseEntity;

final class TrackingHeaders {
    private static final Pattern SAFE_ID =
        Pattern.compile("[A-Za-z0-9_-]{1,64}");

    static ResponseEntity<String> statusResponse(String trackingId) {
        if (trackingId == null ||
            !SAFE_ID.matcher(trackingId).matches()) {
            return ResponseEntity.badRequest().body("INVALID_TRACKING_ID");
        }

        HttpHeaders headers = new HttpHeaders();
        headers.set("X-Tracking-ID", trackingId);
        headers.setCacheControl("no-store");
        return ResponseEntity.ok().headers(headers).body("OK");
    }
}
```

Here the header name is **fixed**, the value is only an opaque ID, and the code uses the framework API. The regex illustrates an ID rule, not a general sanitization rule for all headers. A real request ID should be generated and origin-verified on the server/gateway side if used for audit correlation.

### Structured Redirect

```java
import java.net.URI;
import java.util.Map;
import org.springframework.http.ResponseEntity;

final class RedirectPolicy {
    private static final Map<String, URI> ROUTES = Map.of(
        "home", URI.create("/account/home"),
        "profile", URI.create("/account/profile")
    );

    static ResponseEntity<Void> redirect(String untrustedKey) {
        URI target = ROUTES.getOrDefault(
            untrustedKey, URI.create("/account/home")
        );
        return ResponseEntity.status(303)
            .location(target)
            .build();
    }
}
```

`URI`/`ResponseEntity.location` expresses the response structure, while **mapping from a business key to a URI literal** prevents raw requests from being used as `Location`. Whether the route is allowed to be displayed and principal permissions must still be checked in the real controller/service.

**Do not skip review on the assumption that a particular framework version "handles strings automatically."** Testing should run through the exact HTTP server and reverse proxy of the deployment environment; those layers can change error messages, normalization, and duplicate header handling.

## 17. Go `net/http`: ResponseWriter and Request/Header Validation

In Go, `net/http` provides `http.ResponseWriter` and `http.Header` to build response headers. Structured APIs are preferred over writing raw HTTP responses to a socket.

```go
package main

import (
    "net/http"
    "regexp"
)

var safeTrackingID = regexp.MustCompile(`^[A-Za-z0-9_-]{1,64}$`)

func handler(w http.ResponseWriter, r *http.Request) {
    id := r.URL.Query().Get("trackingId")
    if !safeTrackingID.MatchString(id) {
        http.Error(w, "INVALID_TRACKING_ID", http.StatusBadRequest)
        return
    }

    w.Header().Set("X-Tracking-ID", id)
    w.Header().Set("Cache-Control", "no-store")
    w.WriteHeader(http.StatusOK)
    _, _ = w.Write([]byte("OK"))
}
```

**Technical note:** This snippet is only an illustrative HTTP handler for an opaque ID and must be placed inside a Go program with an appropriate server/router. `net/http` includes header validation/serialization logic and many standard constraints; applications must not attempt to bypass them with raw connections to accept control characters. If Unicode titles or filenames must be transmitted, choose an encoding mechanism appropriate to the header type rather than relaxing the opaque ID regex.

### Redirect Using Approved Paths

```go
var allowedPaths = map[string]string{
    "home": "/account/home",
    "help": "/help",
}

func returnHandler(w http.ResponseWriter, r *http.Request) {
    path, ok := allowedPaths[r.URL.Query().Get("next")]
    if !ok {
        path = "/account/home"
    }
    http.Redirect(w, r, path, http.StatusSeeOther)
}
```

`http.Redirect` does not replace business policy; it is the fixed mapping that prevents input from arbitrarily forming `Location`. Resource authorization must still be verified at the destination route. With any framework, if the server sits behind a reverse proxy, test the response after it passes through the entire stack.

## 18. Validation, Canonicalization, and Header Semantics

**A generic measure like "strip CR and LF" may reduce the risk of header line injection, but does not by itself prove the data is valid for a specific header.** For example:

- A `Location` URL without CRLF can still lead to a phishing host.
- A filename without CRLF can still break the `filename="..."` structure if raw quotes are concatenated.
- An origin without CRLF can still make the CORS credentials policy overly broad.
- An alphanumeric-only cookie value can still be an attacker-chosen session ID.
- A custom header `X-Role: admin` can still violate authorization even when completely valid byte-wise.

### Normalization Workflow by Data Type

| Data | Trusted Representation at Sink | Additional Controls |
| --- | --- | --- |
| Request/correlation ID | ASCII opaque token with narrow schema or server-generated | Do not use as spoofable audit ID |
| Redirect destination | Route key/map or URL parser + destination allowlist | Permission checks, open redirect |
| Download filename | Server-generated identifier or `Content-Disposition` library | Filename encoding; do not use as storage path |
| Cookie | Cookie API, code-defined name and options, server-issued token | Session lifecycle, CSRF policy |
| CORS origin | Exact-origin allowlist from policy | Credentials semantics, `Vary: Origin` |
| User-Agent or client header | Unprivileged telemetry data | Length limits; do not log raw into logs |
| Forwarded identity | Metadata generated by trusted proxy/mTLS/token | Do not trust raw `X-User` from the Internet |
| JSON response body | JSON serializer / appropriate content-type | HTML/JS output encoding when rendered into the DOM |

### Percent-Encoding and Unicode Are Not Universal Header Sanitization

Header fields are governed by character/encoding rules specific to HTTP version and field semantics. Percent-encoding is a mechanism commonly used **in URL components**, not a way to "escape CRLF in every header" by turning it into `%0D%0A`. A downstream decoder or another parser can turn the data back into control bytes after validation.

Similarly, HTML entities `&#13;` and `&#10;` are **HTML** representations, not a default mechanism to protect HTTP headers. **Do not use HTML escaping, SQL escaping, or URL encoding as a generic "header escape" layer.** Pass data through field-specific APIs and validate values **after authoritative parsing/normalization steps**.

### Reject or Transform CR/LF?

For opaque IDs, hosts, path keys, or tightly designed API header values, **rejecting** input containing CR/LF/control characters is usually clearer. For display filenames, apply a naming policy and use a `Content-Disposition` encoding library. For long comments or multiline text, **do not put them in headers**; put them in the body/JSON. Avoid silently stripping newlines from an identifier token and accepting the transformed token as a value with a different meaning.

## 19. Cache, Duplicate Headers, and Security Metadata

A system may pass through CDNs, shared caches, service meshes, or gateways. These components have **their own rules** regarding cache keys, `Vary`, duplicate header fields, response framing, and cache directives. If input can influence HTTP headers or cause a parser mismatch, the impact can extend beyond a single request.

### Cache Poisoning Requires Specific Conditions

A response is only cached if **cache policy and request/response state** allow it. The mere appearance of `X-Demo-Injected` does not automatically imply cache poisoning; you must verify:

1. Is the response cacheable?
2. What is the cache key—does it properly account for cookies/authorization/`Vary`?
3. Do the proxy and backend agree on headers and message framing?
4. Is the altered response served to another user?
5. At which layer are headers properly normalized/rejected?

Do not attempt to trigger cache poisoning on shared production systems outside authorized scope. For internal QA, use **dedicated cache instances, synthetic URLs, and test accounts** to observe behavior.

### Duplicate Headers Require Field-Specific Handling

There is no universal "take the last header" rule for every field. `Set-Cookie` can appear multiple times with its own semantics; `Content-Length`/`Transfer-Encoding` have strict framing rules; list-type fields may be combined according to protocol rules; certain security headers may be handled differently across browsers/proxies.

Therefore, **do not merge headers with generic string manipulation**, and do not assume two systems will pick the same `Location`, `Content-Security-Policy`, or `Access-Control-Allow-Origin` when duplicates exist. Designate a single owner for security-sensitive headers, overwrite/strip them according to policy at the gateway, and test end-to-end.

### Do Not Let Clients Toggle Cache Directives

`Cache-Control`, `Vary`, and `Pragma` affect caching. They should be generated based on resource sensitivity, auth state, and privacy policy—not reflected from a user-supplied "header override." Pages containing sensitive personal data typically require a different cache policy than public assets; decide explicitly per response type.

## 20. Error Handling and Logging: Rejecting Invalid Data Without Causing Further Injection

When an HTTP library rejects a header value due to CR/LF or malformed syntax, the application must classify the error at the **right layer**:

| Scenario | Appropriate Response |
| --- | --- |
| Client supplies ID/header value outside contract | `400`/`422` per API; do not set header |
| CORS origin not in allowlist | Do not grant CORS permission; return response per API |
| Redirect target outside policy | Reject or fall back to fixed internal route |
| Invalid header name from config | Treat as deployment/config error; do not fix via raw write |
| HTTP server/proxy reports invalid framing | Do not retry via manual HTTP; fix proxy/library/config |
| Cookie helper rejects value | Do not relax `Secure`/`HttpOnly` attributes just to "make it work" |
| Outbound API rejects header | Classify as integration error; do not forward all raw incoming headers |
| Cache does not process header as expected | Inspect topology; do not rely on attempting to create duplicate headers |

Do not return internal responses containing stack traces, URLs with tokens, raw headers, or proxy traces to the client. **Header validation errors are a useful signal** but not automatic proof that the caller is attacking: upstream data, encoding bugs, or legacy clients can also trigger them.

### CRLF Can Also Cause Log Injection

If the server writes raw header values or queries into text logs, newline characters can make **one event look like multiple lines**. This is **log injection**, distinct from headers being misparsed on the HTTP wire.

For example, structured logging should record:

```json
{
  "event": "http.header_value.rejected",
  "correlationId": "req-a71e",
  "headerName": "X-Request-ID",
  "reason": "INVALID_CONTROL_CHARACTER",
  "source": "request",
  "policyVersion": "headers-v2"
}
```

Prefer structured logs with normalized fields, size limits, and avoid putting raw tokens, cookies, `Authorization`, or full URLs containing private information into general telemetry. If storing raw input is required for investigation, protect access controls, retention, and encode newlines for the log format.

### Limiting Header Count and Size

HTTP servers/proxies typically enforce header count/byte limits. Systems should configure appropriate request header size limits, total request size, response header budgets, and deadlines to mitigate DoS/resource exhaustion. **A syntactically valid header value that is megabytes long is still inappropriate**; place large content in the response body via a schema and content-type.

## 21. HTTP Header Injection Test Matrix

Tests must prove that **untrusted input does not alter header structure** outside the contract, while also verifying the specific policies for `Location`, cookies, filenames, CORS, and outbound requests. Avoid merely checking HTTP status codes or scanning for marker strings without identifying the source and sink locations.

| Category | Test Input / Scenario | Expected Result |
| --- | --- | --- |
| Opaque ID | `requestId = "req_123"` | Fixed header receives the valid value accurately |
| Literal CRLF bytes/chars | String containing `\r\n` inside ID | Rejected before setting header or rejected by library |
| Lone CR | Value containing `\r` | Rejected |
| Lone LF | Value containing `\n` | Rejected |
| Other control chars | NUL or invalid control characters | Rejected per field contract |
| Percent-encoded | Literal `%0d%0a` | Not decoded into CRLF **after** validation and written to header |
| Double-encoded data | Value passing through multiple decode layers | No parser mismatch; validated on the final value used at sink |
| Oversized value | Header value exceeds quota | Rejected without causing header buffer overflow or DoS |
| Header name from request | Proposed `Set-Cookie`/`Location`/`Content-Length` | Names outside allowlist not accepted |
| Valid Location | Route key `home` | Produces designated internal redirect |
| Out-of-policy Location | HTTPS URL pointing to another domain | Rejected/fixed fallback, even without CRLF |
| Location with CRLF | Route string containing newline and marker header | Does not emit new marker header |
| Cookie | Client proposes `session` or cookie attributes | Does not control session token/attributes |
| Duplicate cookie | Response requires multiple Set-Cookie headers | Preserves valid semantics through proxy/browser |
| Filename with quotes | `report"draft.pdf` | Header helper encodes/quotes properly or rejects per contract |
| Unicode filename | Filename with Vietnamese diacritics | `Content-Disposition` encoded per library and policy |
| Filename with CRLF | Malicious upload metadata | Does not create a second header |
| Out-of-allowlist CORS | Unapproved origin | Does not grant ACAO/credentials |
| Valid CORS | Origin matches allowlist | Exact ACAO and appropriate `Vary: Origin` |
| Spoofed forwarded host | Client sends arbitrary `X-Forwarded-Host` | Public URLs do not switch to out-of-policy host |
| Outbound header | Trace ID containing control character | HTTP client rejects before sending request |
| Request smuggling boundary | H1/H2 proxy/backend framing differences | Rejects conflicting framing; test protocol stack separately |
| Cache | Shared cache with sensitive response | Cache key/`Vary`/privacy directives match policy |
| Log | Header containing newline | Single structured log event, no forged lines |
| Unauthorized | User not permitted to download document | File not sent even if filename/headers are valid |
| Framework/proxy upgrade | Update Node/Python/Java/Go or gateway | Regression tests maintain security contract |

### Observing What Is Actually Being Tested

A negative test for HTTP response header injection can use a **harmless marker header** such as `X-Test-Injection` and verify:

1. Requests containing actual newline characters are rejected or handled as data per contract.
2. The final response **does not contain** an unintended `X-Test-Injection` header.
3. No cookie, redirect, cache directive, or security header is altered.
4. The proxy/CDN does not turn one value into multiple header fields.
5. No side effects occur affecting sessions, resources, or downstream jobs.

If a response rejects with a different status code than expected without creating new header structures, that may be a **difference in error handling**, not necessarily an exploit. Separate functional bugs from vulnerabilities.

## 22. Unit Tests with Non-Destructive CRLF Data

### 22.1. Node.js: Testing a Header Value Schema

```js
import assert from "node:assert/strict";
import test from "node:test";
import { validateHeaderValue } from "node:http";

function parseOpaqueRequestId(value) {
  if (typeof value !== "string" ||
      !/^[A-Za-z0-9_-]{1,64}$/.test(value)) {
    throw new Error("INVALID_REQUEST_ID");
  }
  validateHeaderValue("X-Request-ID", value);
  return value;
}

test("accepts a request ID matching the contract", () => {
  assert.equal(parseOpaqueRequestId("req_2026-A"), "req_2026-A");
});

test("rejects CRLF and lone line breaks", () => {
  for (const value of [
    "req\r\nX-Test-Injection: yes",
    "req\r",
    "req\n",
    "req\u0000",
  ]) {
    assert.throws(() => parseOpaqueRequestId(value));
  }
});

test("rejects strings outside the ID domain", () => {
  assert.throws(() => parseOpaqueRequestId("req with spaces"));
  assert.throws(() => parseOpaqueRequestId("x".repeat(1000)));
  assert.throws(() => parseOpaqueRequestId({ value: "req" }));
});
```

In the second test, the string expression `"req\r\nX-Test-Injection: yes"` is interpreted by JavaScript as **containing actual CR/LF in the runtime string**, not the four characters `\` + `r` + `\` + `n`. This unit test verifies the **input contract**, and does not yet prove the entire HTTP server/proxy prevents response splitting; testing through the real HTTP stack is required.

### 22.2. Testing HTTP Responses Through the Framework

In an Express application with a test client like Supertest, you can test:

```ts
// Pseudocode test: app and auth/test fixtures configured in the project.
const response = await request(app)
  .get("/track")
  .query({ requestId: "req\r\nX-Test-Injection: yes" });

assert.equal(response.status, 400);
assert.equal(response.headers["x-test-injection"], undefined);
assert.equal(response.headers["x-request-id"], undefined);
```

In practice, `.query()` URL-encodes the query string via the client library, and the web server parses/decodes it according to its own mechanism. This is **worth testing**: the endpoint receives a logical value containing CRLF, validation rejects it, and the response has no fake header. There is no need to manually send raw HTTP requests over a production network to prove this.

For error cases, verify that the response `Content-Type` and body do not leak raw stack traces or sensitive request headers. In a redirect flow, also test that `Location` remains a **fixed route** when `next` is invalid.

### 22.3. Testing Content-Disposition and Filenames

```text
Given: an uploaded filename containing quotes and newline characters
When: the server creates a download response
Then:
  - The filename must go through policy or an appropriate header serializer
  - The response must not contain any new header line derived from the filename
  - The download only uses an authorized file ID
  - If the filename is rejected, an error response is produced before streaming the body
```

For Unicode filenames, verify that **browsers receive the correct name or an acceptable fallback** per `Content-Disposition`. Do not assert only by raw string matching `filename="..."`, because `filename*`/encoding may be valid yet represented differently.

## 23. Integration Tests: Checking CDNs, Proxies, and HTTP Versions

An application running locally with unit tests might not encounter bugs that appear when passing through a **gateway converting HTTP/2 to HTTP/1.1** or a proxy injecting headers. Therefore, at least one test path **matching the production topology** is needed in an isolated environment:

```mermaid
flowchart TD
    T["Test client and synthetic data"] --> E["Staging Edge/CDN/Gateway"]
    E --> P["Reverse proxy / protocol conversion"]
    P --> A["Application HTTP stack"]
    A --> P
    P --> E
    E --> O["Inspect status, header list, cache, and browser"]
    O --> R["Regression evidence and trace"]
```

### Conclusions to Establish

- Header values containing CR/LF are rejected or cannot alter field structure.
- HTTP/1.1, HTTP/2, and HTTP/3 (if actually used) are handled consistently with the HTTP spec and policy.
- Header forwarding/duplication does not allow clients to select security-sensitive header names.
- Proxies do not reflect spoofed `Host`/`X-Forwarded-*` into reset links or redirects.
- CORS responses include appropriate `Vary` when output depends on Origin, and credentials are not granted to unapproved origins.
- Cookies, `Content-Disposition`, cache directives, and security headers preserve their semantics across intermediary layers.
- Logs can correlate requests without storing raw authorizations/cookies/tokens or forging audit lines.

### Document the Test Environment Explicitly

A good report includes the **HTTP version at each hop**, runtime/framework version, proxy/gateway name, route selection, test input in terms of **logical characters**, and final outcome at the **header fields** level. Do not merely write "sent CRLF payload and saw status 400," as that does not establish which layer rejected it or whether another path exists.

### Destructive Exploitation Is Not Needed for Evidence

The primary testing objective is verifying **invariants**: no new header created, no cookie/Location/CORS/cache altered, and no raw input changing protocol structure. Use harmless markers, isolated test servers/caches, and synthetic identities; never attempt to poison shared caches or alter real users' cookies.

## 24. Common Misconceptions

| Misconception | Accurate Understanding |
| --- | --- |
| "HTTP/2 doesn't use CRLF, so header injection is impossible." | H2 does not use CRLF line wire-format, but proxy conversion and policy/header mapping can still fail |
| "Using `res.setHeader` makes all header values safe." | The API may block invalid bytes, but does not check URL/cookie/CORS/business semantics |
| "Just strip `%0d%0a`." | You must distinguish literal percent text, decoded CRLF, and multi-step parsers; block at the sink |
| "HTML-escaping input before putting it in a header is safe." | HTML encoding is not HTTP field serialization and does not replace field policy |
| "The URL is HTTPS, so `Location` is safe." | An HTTPS URL can still point to an out-of-allowlist host or be an open redirect |
| "Getting a new marker header means response splitting/RCE." | Header line injection does not automatically prove response splitting or code execution |
| "Allowing clients to choose `X-*` headers is harmless." | A custom header can still be used for identity/routing or affect upstream applications |
| "Cookies have HttpOnly, so they cannot be abused." | HttpOnly does not replace session integrity, header policy, or authorization |
| "Syntactically valid CORS is secure." | Valid syntax that reflects any Origin with credentials can violate policy |
| "Data already stored in the DB makes filename/header metadata trustworthy." | Data may still have been created by another user; validate at the output sink |
| "If a header errors, fall back to `socket.write`." | Bypassing the HTTP library can reintroduce the exact CRLF vulnerability |
| "A framework patch covers the entire system." | Proxies, dynamic headers, custom serialization, and business policies must still be tested |
| "Having `Content-Length` causes response splitting." | Framing has multiple conditions; analyze the full pipeline rather than guessing from one field |
| "If CRLF is sanitized, authorization isn't needed." | CRLF validation does not verify the principal, tenant, or resource |

## 25. Self-Assessment Scenarios

### Scenario A — Redirecting to a User-Provided URL

An endpoint accepts `next` and calls `res.redirect(next)`. The framework rejects input containing CRLF but accepts an HTTPS URL pointing to an external host.

**Analysis:** Header serialization may already prevent CRLF, but an **open redirect** remains. Route mapping or a contract-based URL allowlist is required. Do not conflate the two flaws or skip URL validation because CRLF was blocked.

### Scenario B — Filename in Content-Disposition

A filename is retrieved from a DB record uploaded by a user. The backend concatenates the raw name into `attachment; filename="..."`.

**Analysis:** The database does not change the trustworthiness of the filename. Separate file ID/authorization and a `Content-Disposition` encoder helper are needed; do not concatenate quotes or control characters directly into the header. Test Unicode names, CRLF, and duplicate attributes.

### Scenario C — Internal Header Sent by a Mobile Client

A mobile app sends `X-Tenant-Role: admin`; the gateway forwards the header verbatim and the backend uses it to grant permissions.

**Analysis:** The primary vulnerability is **header-based trust spoofing/authorization failure** even without CRLF. Clients have no authority to self-declare roles; the gateway must strip privileged headers from the Internet and the backend must verify identity.

### Scenario D — HTTP/2 at the CDN, HTTP/1.1 to the App

QA tests only a local HTTP/2 handler and concludes there is no response header injection because there is no CRLF on the wire.

**Analysis:** You must understand the **production path**: the CDN/gateway may translate protocols and normalize headers. Do not infer that H2 means no flaws exist at the H1 backend layer. Test with full scope and record versions and header lists across the entire topology.

### Scenario E — CORS Origin Reflected Without CRLF

The application sets `Access-Control-Allow-Origin` to the request's `Origin` header and enables credentials, while rejecting CRLF.

**Analysis:** There is not necessarily syntactic header injection; however, the **CORS policy is wrong** if it allows any origin. An exact allowlist, `Vary: Origin`, and independent authentication/authorization are needed.

### Scenario F — A Header Error Causes the Server to Write a Raw Response

A developer encounters an "invalid header value" exception and adds a fallback writing `HTTP/1.1 302...\r\n` directly to the TCP connection.

**Analysis:** The fallback can bypass the HTTP stack's validation and create unsafe parsing boundaries. Do not patch over it with raw HTTP; reject the data or choose a safe value per business policy, then use the structured response API.

### Scenario G — CRLF in Request Logs

No new header appears on the response, but text logs show an extra forged line when a field contains a newline.

**Analysis:** This is **log injection** at the log sink, not direct evidence of header injection. Use structured logs, encode/limit raw fields, and avoid logging sensitive data.

### Scenario H — User-Chosen Set-Cookie

An endpoint allows the request to send cookie name/value/attributes, and the backend concatenates them into `Set-Cookie`, though the HTTP stack rejects CRLF.

**Analysis:** Beyond CRLF syntactic protection, cookie identity/attributes are a **server security decision**. Use the cookie API, server-issued tokens, and fixed attributes; do not allow users to issue valid session cookies themselves.

## 26. Code Review Checklist for HTTP Header Injection

1. Do any HTTP query/path/body inputs, upload metadata, DB records, queues, upstream APIs, or AI outputs flow into **response/request headers**?
2. Does any code use **raw socket/string concatenation** to manually build HTTP/1.x status lines, header lines, CRLF, or CRLF CRLF?
3. Do header names come from a **fixed set owned by the application**, or can clients submit arbitrary header names?
4. Are `Content-Length`, `Transfer-Encoding`, `Host`, `Set-Cookie`, `Location`, CORS/security headers, and privileged fields excluded from generic override APIs?
5. For opaque ID values, is there a type/length/character schema rejecting CR, LF, NUL, and improper control characters?
6. Is **double decoding/canonicalization mismatch** avoided so CRLF cannot appear only after validation?
7. Does the application use **HTTP framework/client structured APIs**, avoiding validation bypasses when exceptions occur?
8. For `Location`, is there a route ID/URL parser + exact destination allowlist and open-redirect check?
9. For `Set-Cookie`, does it use the cookie API, server-issued tokens, and appropriate `Secure`/`HttpOnly`/`SameSite` attributes?
10. For `Content-Disposition`, are filenames validated/encoded using a compliant library instead of raw string concatenation?
11. For `Access-Control-Allow-Origin`, is there an exact-origin allowlist, credentials policy, and `Vary: Origin` where needed?
12. For custom headers, are **names**, **values**, and who is authorized to set them restricted?
13. Do HTTP clients prevent forwarding `Authorization`, `Cookie`, `Host`, hop-by-hop headers, forwarded identity, or internal roles from untrusted clients?
14. Are `Host`/`X-Forwarded-*` only trusted via an authenticated/configured proxy, rather than taken raw from the Internet to build reset URLs?
15. Have the production **HTTP versions and proxy chain** been tested, especially H2/H3 ↔ H1 conversion?
16. Are duplicate headers and `Set-Cookie` handled with field-specific semantics rather than generic comma-joining?
17. Do caches/CDNs have appropriate `Cache-Control`, `Vary`, cache key, and sensitive-data policies?
18. Are header limits (count/bytes), request deadlines, and response header budgets configured?
19. When an invalid header is rejected, does the system **fail closed** without writing raw responses or escalating privileges?
20. Do public errors/logs avoid raw headers, `Authorization`, cookies, URLs with tokens, stack traces, and CRLF log forging?
21. Do tests cover literal CRLF, lone CR/LF, percent-encoded input, quoted filenames, out-of-policy origins, and raw custom header names?
22. Do unit tests verify business contracts, and do integration tests verify the **actual header list** contains no unexpected markers or fields?
23. Is authorization checked before streaming files, redirecting to resources, and accessing other tenants' data?
24. When frameworks/servers/proxies are updated, do regression tests re-verify header structures, redirects, cookies, CORS, and caching?

## 27. Conclusion

**HTTP header injection is a vulnerability where untrusted data crosses the boundary between a header value and HTTP message structure.** With HTTP/1.1, CRLF is a critical part of this boundary; with HTTP/2/3, framing differs, yet risks can still persist via header mapping, protocol forwarding, and application logic.

A solid defense has these characteristics:

- **Do not manually concatenate raw responses/requests**; use maintained HTTP framework APIs and client libraries.
- **Fixed or allowlisted header names**, never granting clients write access to `Location`, cookies, CORS, framing, or security headers.
- **Per-header value validation**: route/URL for `Location`, cookie API for `Set-Cookie`, proper formatter for `Content-Disposition`, Origin allowlist for CORS, opaque schema for correlation IDs.
- **Reject control characters and control normalization**, while never treating "CRLF removed" as a solution for open redirects, resource authorization, caching, or SSRF.
- **Test end-to-end** across the application, reverse proxy, CDN, and HTTP versions in use; verify actual headers, side effects, caches, and errors.
- **Contain impact** via authorization, least privilege, quotas, structured logging, and controlled failure behavior.

**Key takeaway:** *Protecting HTTP headers is not about replacing a few characters in a string.* Data must be kept out of protocol syntax **and** each header must carry only the **privileges, destinations, and metadata** permitted by business logic. An HTTP stack that rejects CRLF is a valuable defense layer, but it does not replace security policies in the application and intermediary components.
