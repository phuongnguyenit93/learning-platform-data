# Cookie size limits: size constraints and impact on web applications

## 1. Why does cookie size matter?

Cookies are commonly used to store session IDs, UI preferences, tracking identifiers, or a small amount of state the server needs back on subsequent requests. Cookies look small and convenient, yet browsers, web servers, reverse proxies, and CDNs all enforce limits on HTTP headers.

If a cookie is too large, the browser may refuse to store it, evict older cookies under quota policies, or send a request with headers too large, causing the server/proxy to reject it. Even when accepted, large cookies increase bandwidth usage because they are sent repeatedly across many matching requests.

A **cookie size limit** constrains the size of an individual cookie and the total cookie data sent in headers. There is no single number guaranteed to apply identically across every browser, server, proxy, and CDN. RFC 6265 specifies recommended minimum support levels for user agents, while real-world implementations and infrastructure limits vary.

In the browser security model, cookie size must be understood alongside domain/path scope, `Secure`, `HttpOnly`, `SameSite`, session management, and HTTP header limits. After this lesson, you will be able to:

- Distinguish a per-cookie limit from a total request header limit.
- Explain why size must be measured in bytes rather than character counts.
- Identify cookie storage failures, eviction, and HTTP 431 errors.
- Design compact and secure session cookies.
- Inspect `Set-Cookie`/`Cookie` sizes in DevTools and infrastructure layers.

## 2. Per-cookie size limits

RFC 6265 recommends that user agents support at least **4096 bytes per cookie**, measured across the combined length of name, value, and cookie attributes. This is a recommended minimum support level in the standard, not a guarantee that every browser and every infrastructure layer shares the exact same hard limit.

In practice, roughly **4 KiB per cookie** is a common compatibility benchmark. Exact accounting and behavior when exceeding the limit differ across browsers. Some implementations limit the name/value portion; others consider the representation of the cookie and attributes. Therefore, applications should leave a generous safety margin and test across supported browsers.

Example:

```http
Set-Cookie: session=abc123; Path=/; Secure; HttpOnly; SameSite=Lax
```

This cookie has:

- Name: `session`.
- Value: `abc123`.
- Attributes: `Path`, `Secure`, `HttpOnly`, `SameSite`.

When budgeting size, do not look only at the value `abc123`. The name and attribute representations can also contribute to the stored cookie size depending on implementation or specification criteria.

**Practical rule:** keep cookies significantly smaller than the 4 KiB mark rather than designing close to the limit. For instance, set an internal budget of around 2–3 KiB for name and value to leave room for attributes, implementation differences, and future changes. This is a conservative engineering target, not a mandatory standard cap.

## 3. Bytes differ from characters

Size limits are measured in **bytes (octets)**, not visible character counts. For ASCII-only content, character count usually matches byte count. For Unicode or encoded data, the byte count can be larger.

Examples:

| Content | Character count | UTF-8 size |
| --- | ---: | ---: |
| `hello` | 5 | 5 bytes |
| `café` | 4 | 5 bytes |
| `Xin chào` | 8 | 9 bytes |
| One non-BMP emoji | 1 visible character | Typically 4 UTF-8 bytes |

JavaScript's `string.length` counts UTF-16 code units, not UTF-8 bytes:

```javascript
const value = "Xin chào 🌱";

console.log(value.length); // Number of UTF-16 code units
console.log(new TextEncoder().encode(value).length); // Number of UTF-8 bytes
```

Cookie values have an allowed character set under cookie syntax. Applications often encode non-ASCII data before placing it into a cookie. For example, `encodeURIComponent` turns many characters into percent-encoded sequences; the resulting string uses ASCII characters but can become considerably longer.

### 3.1 Base64 also increases data size

If binary data is converted to Base64, the size grows by roughly one-third over the raw data, before counting the cookie name and attributes:

```javascript
const bytes = new Uint8Array(1024);
const binary = String.fromCharCode(...bytes);
const base64 = btoa(binary);

console.log(bytes.byteLength); // 1024 bytes
console.log(base64.length);    // around 1368 characters
```

Do not stuff images, files, large JSON objects, or binary payloads into cookies just because they can be string-encoded. Encoding does not shrink data; Base64 actually expands it.

### 3.2 Measuring cookie string size in JavaScript

You can use a simple helper to estimate the UTF-8 byte length of a string:

```javascript
function utf8Bytes(value) {
  return new TextEncoder().encode(value).length;
}

const name = "session";
const value = "opaque-session-id";
const nameValue = name + "=" + value;

console.log("Name/value bytes:", utf8Bytes(nameValue));
```

This measures the name/value portion in UTF-8 to track application budgets. It **does not replace each browser's specific cookie-limit algorithm** and does not yet include all `Set-Cookie` attributes.

## 4. Per-cookie limits vs. total `Cookie` header limits

An application often sets multiple cookies: session, CSRF state, language, preferences, analytics, and component cookies. Each individual cookie may stay under its limit, yet the sum of matching cookies can still make the request header too large.

Example:

```http
GET /account HTTP/1.1
Host: app.example.com
Cookie: session=...; preferences=...; analytics=...; feature-state=...
```

The `Cookie` header contains the name/value pairs selected by the browser for that request. Attributes such as `Secure`, `HttpOnly`, `SameSite`, `Path`, and `Domain` are not sent repeatedly in the `Cookie` request header.

Distinguish the limits:

| Limit type | Measurement | Possible consequence |
| --- | --- | --- |
| Single cookie size | One individual cookie when stored/processed. | The browser rejects the cookie or handles it per implementation policy. |
| Total `Cookie` header | All cookies sent with a request. | Server, proxy, or CDN rejects the request due to oversized headers. |
| Total request headers | `Cookie` plus `Authorization`, `User-Agent`, tracing, and other headers. | Exceeds total header limits of an infrastructure layer. |
| Response `Set-Cookie` headers | `Set-Cookie` headers and other response headers. | Server/proxy may reject or truncate oversized response headers. |

Total header limits are typically enforced by web servers, reverse proxies, load balancers, WAFs, or CDNs. They can differ even within the same system. Thus, small cookies can still contribute to errors if there are too many cookies or other headers already consume most of the budget.

## 5. What happens when cookies or headers are too large?

### 5.1 The browser does not store the cookie

When a response sends a `Set-Cookie` exceeding browser-enforced limits, the browser may ignore that cookie. The application may observe:

- A user logs in, yet the next request lacks the session cookie.
- The new cookie does not appear in Application/Storage.
- An old cookie remains because the new cookie was not accepted or did not replace it.
- Behavior differs across browsers or versions.

Never assume that because one browser accepts a large cookie, other browsers will do the same.

### 5.2 Cookies are evicted due to quota

Browsers also manage cookie counts and total cookie storage per host/domain or related storage partitions. When quotas are exceeded, browsers can delete cookies under eviction policies. Eviction order is not always identical and may depend on cookie age, last access time, priority, or specific implementation.

This means a cookie well under the individual size limit can still vanish if the application creates too many cookies or uses excessive storage. Applications should never rely on cookies as durable storage.

### 5.3 Server returns 431 or 400 errors

If total request headers exceed limits, the server may return:

```http
HTTP/1.1 431 Request Header Fields Too Large
```

Some systems return `400 Bad Request` or a custom error code. The error can also occur at a reverse proxy before the request reaches the application. Consequently, backend logs may have no record of requests blocked at the proxy layer.

Oversized response headers can likewise be rejected by servers or proxies. Always check both request `Cookie` sizes and the combined `Set-Cookie` headers returned by the server.

## 6. Why do large cookies waste bandwidth?

Cookies are sent automatically on every request matching domain/host, path, secure transport, and other conditions. If a session cookie is 3 KiB and a page loads 40 same-host resources within matching path scope, repeated cookie data can reach around 120 KiB for that cookie alone, before counting other headers.

Example:

```text
One large cookie:        3 KiB
Matching requests:       40
Total repeated data:     120 KiB
```

This is an illustrative calculation, excluding header compression, connections, caching, or other protocol details. HTTP/2 and HTTP/3 compress headers, yet that does not eliminate header limits, parsing overhead, cookie store quotas, or the risk of sending data to numerous endpoints.

Large cookies can:

- Increase network bytes transferred and latency, especially on mobile connections.
- Increase header parsing cost at proxies and applications.
- Raise the likelihood of exceeding request header limits.
- Send unnecessary data to static endpoints within the same host/path scope.
- Broaden the exposure of sensitive data if logs or monitoring capture `Cookie` headers.

## 7. Do not use cookies as an application data store

Cookies are designed for small pieces of data that the browser sends with requests. Never use them to store full application state or large objects.

### 7.1 Avoid storing large JSON

Example of what not to do:

```javascript
// Anti-pattern: storing the entire profile state in a cookie.
const profile = {
  id: "user-123",
  displayName: "Lan",
  roles: ["admin", "billing", "support"],
  preferences: { /* many settings */ },
  recentOrders: [ /* large list */ ]
};

document.cookie =
  "profile=" + encodeURIComponent(JSON.stringify(profile)) +
  "; Path=/; Secure; SameSite=Lax";
```

Problems:

- JSON and percent-encoded size grow rapidly.
- The cookie is re-sent on many requests, even when endpoints do not need the profile.
- Clients can tamper with cookie data; the server must never trust content merely because it was stored in the browser.
- Signing or encrypting the payload keeps size large and complicates key management/rotation.
- Data schema changes can cause compatibility errors between frontend and backend versions.

### 7.2 Use a compact session ID

A generally better model stores a random session identifier in the cookie:

```http
Set-Cookie: __Host-session=Qm9...opaque-id; Path=/; Secure; HttpOnly; SameSite=Lax
```

The server uses the session ID to look up session state in server-side storage:

```text
Browser
  Cookie: __Host-session=<opaque-id>
        │
        ▼
Application server
        │
        ├─ Validate session ID
        ├─ Load session from server-side store
        ├─ Check user and permissions
        └─ Process request
```

The cookie carries only a small reference identifier; profile data, permissions, shopping carts, and business state live on the server or appropriate systems. The server can revoke sessions without waiting for an old cookie payload to expire.

### 7.3 JWTs in cookies also have size limits

JWTs can be placed in cookies, yet tokens contain encoded headers, claims, and signatures. Numerous claims or profile fields make JWTs large; if cookies send a JWT on every request, headers bloat.

Do not stuff long permission lists, personal data, or frequently changing business data into a JWT just to avoid session lookups. Prefer concise tokens, minimal claims, appropriate lifetimes, and revocation/rotation mechanisms. A JWT signature guarantees integrity under the algorithm; it does not encrypt the payload into a secret.

## 8. Is cookie chunking a solution?

Some libraries split large payloads across multiple small cookies, for example:

```http
Set-Cookie: session.0=part-one; Path=/; Secure; HttpOnly
Set-Cookie: session.1=part-two; Path=/; Secure; HttpOnly
Set-Cookie: session.2=part-three; Path=/; Secure; HttpOnly
```

This technique is called **cookie chunking**. It can help a library bypass a single-cookie limit in some implementations, yet it does not reduce total data:

- All chunks are still sent in the `Cookie` header when sharing the same scope.
- Total headers can still exceed server/proxy limits.
- Multiple cookies consume browser count and storage quotas.
- If one chunk is missing or stale chunks remain, the application may fail to reconstruct the payload.
- Updating/revoking requires deleting every chunk with matching `Domain`/`Path` attributes.

Cookie chunking is therefore not the default choice for large sessions or JWTs. First reduce the data; if the payload remains large, move data to a server-side store and keep only an opaque ID in the cookie.

## 9. Cookie size and security attributes

Security attributes do not make a cookie "smaller" in the same way, yet they add a few bytes to `Set-Cookie` and, more importantly, define how the cookie is protected.

| Attribute | Role | Size-related impact |
| --- | --- | --- |
| `Secure` | Sends only over secure channels such as HTTPS. | Adds one attribute token in `Set-Cookie`; not sent back in `Cookie` request headers. |
| `HttpOnly` | Prevents JavaScript from reading cookies via `document.cookie`. | Adds an attribute in `Set-Cookie`; not sent back in `Cookie` request headers. |
| `SameSite` | Controls sending cookies in same-site/cross-site contexts. | Adds the attribute value in `Set-Cookie`. |
| `Domain` | Expands the cookie to matching domains/subdomains. | Adds the domain in `Set-Cookie`; does not appear in `Cookie` request headers. |
| `Path` | Restricts matching paths. | Adds the path in `Set-Cookie`; does not appear in `Cookie` request headers. |
| `Max-Age` / `Expires` | Controls expiration. | Adds the attribute in `Set-Cookie`. |
| `__Host-` prefix | Enforces `Secure`, `Path=/`, and no `Domain`. | The prefix lengthens the cookie name in exchange for stronger scope constraints. |

Never remove `Secure`, `HttpOnly`, or `SameSite` merely to save a few bytes. Optimize payload and cookie count instead of sacrificing essential security attributes.

Cookies are not partitioned by port like origins. Therefore, multiple applications on the same hostname can share certain matching cookies even when running on different ports. `Path` is not a strong security boundary either; never use `Path` in place of separate hostnames when application isolation is needed.

## 10. Measuring size and diagnosing errors

### 10.1 DevTools Application/Storage

In Chrome/Chromium:

1. Open DevTools → **Application** → **Storage → Cookies**.
2. Select the host under inspection.
3. Observe name, domain, path, size, or value (UI varies by version).
4. Inspect stale cookies, same-named cookies with different `Path`/`Domain`, and unnecessary cookies.
5. Never copy or share session cookie values; redact sensitive data in screenshots.

### 10.2 DevTools Network

1. Open the **Network** tab and enable Preserve log if needed.
2. Load the page or trigger the failing endpoint.
3. Select the request → **Headers**.
4. Inspect the `Cookie` request header and `Set-Cookie` response headers.
5. Check the response status, especially `431 Request Header Fields Too Large` or `400 Bad Request`.
6. Check which requests are sending large cookies and whether the endpoint actually needs them.

Note: browsers may hide or restrict exposing certain `Set-Cookie` details to JavaScript; `Set-Cookie` is a forbidden response-header name and is not exposed to frontend code via the Fetch API.

### 10.3 Measuring size on the server

The backend or reverse proxy can log the **length** of the `Cookie` header without logging its value:

```javascript
function cookieHeaderBytes(req) {
  const value = req.headers.cookie ?? "";
  return Buffer.byteLength(value, "utf8");
}

// Log size only, never cookie content.
console.log({
  cookieHeaderBytes: cookieHeaderBytes(req)
});
```

Measure total headers at the exact layer receiving the request when possible. Application middleware will not see requests already rejected earlier by a load balancer or reverse proxy. Avoid writing raw `Cookie` headers to logs because that can expose session IDs.

### 10.4 Workflow for handling HTTP 431 errors

When encountering HTTP 431 or similar header errors:

1. Identify which layer returned the error: CDN, WAF, reverse proxy, web server, or application.
2. Measure total request headers and the `Cookie` header specifically.
3. Inventory cookies by domain/path; locate oversized cookies, duplicate names, stale chunks, or obsolete cookies.
4. Shrink payloads and clear redundant cookies using `Set-Cookie` with matching name, `Domain`, and `Path`.
5. Move business data into server-side storage; keep a small opaque session ID.
6. Re-test page loads, APIs, static assets, and login flows after changes.

Do not increase proxy header limits as the sole fix. That can mask the root issue and increase memory consumption and denial-of-service exposure. Only adjust limits once you understand the budget, have a clear rationale, and configure tiers consistently.

## 11. Checklist for compact and secure cookie design

- [ ] Cookies contain only data that must be sent automatically with requests.
- [ ] Session cookies use a random ID, containing no profile data or long permission lists.
- [ ] Sizes are measured in bytes with headroom below deployment limits.
- [ ] No large JSON, files, images, or binary payloads are stored in cookies.
- [ ] Avoid creating too many cookies and clean up old cookies/chunks on updates.
- [ ] Session cookies have `Secure` and `HttpOnly`.
- [ ] `SameSite` is chosen based on business flows and the CSRF threat model.
- [ ] Host-only cookies are preferred when subdomain sharing is unnecessary.
- [ ] Consider the `__Host-` prefix for session cookies.
- [ ] Never log `Cookie` or `Set-Cookie` values.
- [ ] Verify limits across browsers, CDNs, proxies, and web servers.
- [ ] Test page-load, API, and static resource requests to catch header bloat.

## 12. Self-check questions

1. At least how many bytes per cookie does RFC 6265 recommend user agents support, and why should you not treat that as an identical limit across every layer?
2. Why is `string.length` insufficient to measure the size of a cookie containing Unicode?
3. If every individual cookie is under 4 KiB, why can a request still fail with HTTP 431?
4. Why can repeatedly sending cookies across many requests increase bandwidth consumption?
5. Which limit does cookie chunking work around, and which limits does it fail to solve?
6. Why can a large JWT in a cookie bloat headers even though the JWT is signed?
7. When investigating HTTP 431, why should you inspect CDN/reverse proxy layers rather than only application logs?
8. Why should you never drop `Secure` or `HttpOnly` to save size?

## 13. Summary

Cookies have individual size limits and also contribute to total HTTP header limits. RFC 6265 recommends that user agents support at least 4096 bytes per cookie under the standard's measurement rules, though browsers and infrastructure may handle limits differently. Size must be tracked in bytes rather than character counts; multiple cookies combined can push a request past header limits and trigger 431 or 400 errors.

Good design keeps cookies small, holding only an opaque session ID or minimal state. Avoid large JSON/JWT payloads, unnecessary cookie chunking, and overly broad `Domain` values. Measure request/response headers in DevTools and infrastructure layers, avoid logging cookie values, and keep `Secure`, `HttpOnly`, `SameSite`, and required session/CSRF controls intact. Cookies are a transport for a small amount of state, not an application database.
