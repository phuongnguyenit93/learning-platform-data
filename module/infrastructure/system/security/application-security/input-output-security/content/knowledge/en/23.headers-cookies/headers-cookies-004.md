# Limiting Cookie Size and Count

Cookies allow browsers to send state or session identifiers back to the server with each matching request. However, cookies are not an arbitrary storage mechanism: browsers enforce limits on the size of each cookie, the number of cookies stored per domain, and the total number of cookies in the cookie jar. At the same time, proxies, load balancers, web servers, and application servers impose their own limits on individual header sizes or total request/response header size.

When an application creates too many cookies or oversized cookies, the browser may reject saving them, evict older cookies, or send a `Cookie` header exceeding infrastructure limits. The result can be users getting logged out, requests being rejected, inconsistent sessions across nodes, or bugs appearing only on certain browsers and network paths.

**Limiting cookie size and count** means designing a clear cookie budget for the application, measuring serialized data in bytes, keeping request/response headers below the smallest limit across the entire infrastructure, and avoiding storing large state inside cookies. This lesson focuses on browser and server limits, managing cookie scope, minimal session cookies, and testing when multiple cookies are sent together.

## 1. There Are Multiple Different Types of Limits

There is no single number that applies to all browsers, servers, or proxies. At least four types of limits must be distinguished:

| Limit Type | Where Measured | Consequence When Exceeded |
|---|---|---|
| Single cookie size | Stored cookie, including name, value, and attributes as counted by the user agent | Browser may reject the cookie or fail to store it completely |
| Number of cookies in a scope | Browser cookie jar per domain/site and total cookies | Browser may reject new cookies or evict existing stored cookies |
| `Cookie` field size | Cookie-pairs sent in the `Cookie` field | An oversized field can exceed individual server or proxy limits |
| Total request-header section | `Cookie` together with `Host`, `Authorization`, tracing, and other request fields | Proxy/origin may return errors like `400` or `431 Request Header Fields Too Large` |
| Total response-header section | `Set-Cookie` fields together with `Content-Type`, cache, and other response fields | Proxy/server may reject the response or the browser may ignore the cookie |

Browser cookie limits and infrastructure HTTP header limits are two independent groups. A cookie might be stored successfully by the browser, yet when multiple cookies match a single request, the combined `Cookie` header is still too large. Conversely, a response can exceed proxy header limits before the browser even gets a chance to store the cookie.

### 1.1. RFC Reference Benchmarks Are Not Guarantees for Every Environment

RFC 6265 describes minimum capabilities that user agents are recommended to support, including at least 4096 octets per cookie, 50 cookies per domain, and 3000 cookies total. The cookie size benchmark counts the name, value, and cookie attributes according to RFC rules.

This is a specification reference benchmark, not a universal configuration guaranteed across all current browser versions. Browsers may impose their own limits, eviction mechanisms, partitioned storage, or change policies across versions and platforms. Applications should not be designed close to the RFC maximums. Set a lower internal budget with headroom and test across the browsers supported by the product.

### 1.2. Count Bytes, Not Characters

HTTP headers are transmitted as bytes. A Unicode string can take multiple UTF-8 bytes per character. Base64 also increases size by roughly one-third compared to the original binary data; percent-encoding can turn a single byte into three ASCII characters `%HH`.

Therefore, do not use `string.length` or visible character count to decide whether a cookie fits within limits. Measure bytes after encoding and serializing into the actual cookie value. For `Set-Cookie`, count the name, value, and emitted attributes. For requests, measure the cookie-pairs actually present in the `Cookie` header.

## 2. How Are Cookies Sent and Stored?

The server sends cookies via one or more `Set-Cookie` response headers. The browser checks syntax, domain, path, expiry, secure context, and relevant policies before storing them. On subsequent requests, the browser sends matching `name=value` pairs in the `Cookie` header.

```http
HTTP/1.1 200 OK
Set-Cookie: __Host-session=opaque-id; Path=/; Secure; HttpOnly; SameSite=Lax
Set-Cookie: ui-theme=dark; Path=/; Secure; SameSite=Lax; Max-Age=2592000
Content-Type: text/html; charset=utf-8
```

A subsequent request might contain:

```http
GET /account HTTP/1.1
Host: app.example.test
Cookie: __Host-session=opaque-id; ui-theme=dark
```

Attributes such as `Path`, `Domain`, `Secure`, `HttpOnly`, `SameSite`, `Expires`, and `Max-Age` live in `Set-Cookie`; they are not sent back in the `Cookie` request header. Therefore, response header size and request header size must be measured against two different representations.

### 2.1. Multiple `Set-Cookie` Headers Are Multiple Header Fields

Each cookie should be sent in a separate `Set-Cookie` field. Do not join multiple cookies into a comma-separated string as done for certain other headers. The `Expires` attribute can contain commas in the date; arbitrary merging can cause parsers to misinterpret cookie boundaries.

Frameworks and proxies must preserve `Set-Cookie` semantics when forwarding responses. Check how the server API adds multiple cookies to avoid overwriting previous cookies or improperly merging headers.

### 2.2. Request `Cookie` Headers Carry No Attributes

The request `Cookie` header contains cookie-pairs, typically separated by semicolons. The server cannot determine `HttpOnly`, `Secure`, `SameSite`, `Path`, or `Expires` from this header alone. Those attributes are enforced by the browser when storing and sending cookies.

Do not manually parse `Cookie` by arbitrarily splitting on commas or assuming cookie-pair order is a business contract. The same cookie name can exist across different paths or domains; a request can contain multiple pairs with the same name. The server should not rely on ordering to select the authoritative value.

## 3. Single Cookie Size and Total Header Size

### 3.1. Size of a Cookie Stored in the Browser

A stored cookie includes the name, value, and attributes that the user agent uses to manage the cookie. Long attributes such as `Domain`, `Path`, `Expires`, `SameSite`, `Priority`, or `Partitioned` also make the `Set-Cookie` response larger. Long cookie names and encoded values also consume budget.

Do not try to stuff large JSON objects, permission lists, profiles, shopping cart data, or full JWTs with many claims into cookies. These values both increase size and get sent repeatedly on matching requests.

### 3.2. Size of the `Cookie` Request Header

Browsers only send cookies matching the domain, path, secure context, and relevant SameSite/partitioning rules. A request to `/` may carry more cookies than a request to a narrow path, depending on cookie configuration. Cookies with a broad `Domain` can be sent to many subdomains; host-only cookies apply only to the host that set them.

Request header size also includes `Host` or its corresponding pseudo-header, `Accept`, `User-Agent`, `Authorization`, tracing headers, and other headers. Thus, the cookie budget must leave room for operational headers. Do not set the cookie budget equal to the proxy's entire header limit.

### 3.3. HTTP/2 Limits and Header Compression

HTTP/2 uses HPACK to compress headers on the wire, but header-list limits at servers/proxies are usually calculated on the decompressed representation or according to an equivalent internal rule. Do not assume that well-compressed headers can exceed size limits.

An HTTP/2 gateway may enforce different header-list limits than an HTTP/1.1 backend's request header limits. When downgrading or forwarding, check limits at ingress, proxies, and origins. A request might pass the first hop and fail at a later hop.

## 4. Cookie Count and Eviction

Browsers limit the number of cookies per domain/site scope and in the total cookie jar. When an application or multiple applications on the same domain create too many cookies, the browser may reject new cookies or evict older cookies according to its own eviction policy. Do not rely on a fixed eviction order or assume the session cookie will always be kept.

### 4.1. Same Name with Different Path/Domain Can Coexist

Cookies are distinguished by name and storage scope, where domain and path play key roles. Two cookies with the same name but different `Path` or `Domain` can both be sent on a single request. For example, an application might accidentally retain both `session` at `/` and `session` at `/admin` after a configuration change.

This creates ambiguity if frameworks or middleware select the first cookie, the last cookie, or merge them in their own way. Use clear cookie names, avoid reusing old names across different paths/domains, and delete legacy cookies using the exact scope in which they were created.

### 4.2. Broad Domains Increase the Number of Cookie Recipients

If `Domain=example.test` is set, the cookie can be sent to matching subdomains. This causes the cookie to be sent in more requests, may conflict with other applications, and widens the data-exposure scope. If subdomain sharing is not needed, omit the `Domain` attribute to create a host-only cookie.

`Path` helps restrict which requests receive a cookie according to transmission rules, but it is not a security boundary for isolating applications or replacing authorization. Applications on the same host can still have unintended interactions. Prefer separate hosts and separate cookie names for applications with different trust boundaries.

### 4.3. Cleaning Up Old Cookies with the Right Scope

To delete a cookie, the server sends a `Set-Cookie` with the same name and the same `Path`/`Domain` scope as the old cookie, setting `Max-Age=0` or `Expires` in the past. If the cookie was originally set at `/admin` but deletion only sends `Path=/`, the old cookie may persist.

When renaming or changing a cookie's scope, have a migration plan: read the old cookie for a limited time if necessary, issue the new cookie, expire the old cookie with its exact scope, and remove the compatibility path after the defined deadline. Avoid leaving multiple generations of session cookies active indefinitely.

## 5. Designing a Cookie Budget for the Application

The budget should be derived from the smallest limit among target browsers and the entire infrastructure. Do not use the RFC reference maximums as targets. Leave headroom for cookies from SSO, gateways, monitoring, or other applications on the same domain.

An internal policy may specify:

- Maximum number of application-owned cookies per host.
- Maximum size for each serialized `Set-Cookie`.
- Maximum total bytes for `Set-Cookie` headers emitted by one response.
- Maximum total bytes for cookie-pairs in a request.
- Maximum total request-header and response-header budgets for the application.
- Number of legacy cookies permitted during a migration window.

Specific numbers must be based on the actual configuration of CDN/WAF/proxy/server components and the browser support matrix. Do not copy default numbers from another product without verifying the entire chain.

### 5.1. Measuring Size After Serialization

The TypeScript/Node example below checks the application budget before emitting a response. The values `maxSetCookieFieldsPerResponse`, `maxSingleSetCookieBytes`, and `maxAggregateSetCookieBytes` are internal configuration that must be set lower than infrastructure limits; they are not standard browser limits.

```ts
type CookieBudget = {
  maxSetCookieFieldsPerResponse: number;
  maxSingleSetCookieBytes: number;
  maxAggregateSetCookieBytes: number;
};

function utf8Bytes(value: string): number {
  return Buffer.byteLength(value, 'utf8');
}

function assertSetCookieBudget(
  serializedSetCookieFields: string[],
  budget: CookieBudget
): void {
  const totalBytes = serializedSetCookieFields.reduce(
    (total, field) => total + utf8Bytes(field),
    0
  );

  if (serializedSetCookieFields.length > budget.maxSetCookieFieldsPerResponse) {
    throw new Error('Set-Cookie field count budget exceeded');
  }
  if (serializedSetCookieFields.some(
    field => utf8Bytes(field) > budget.maxSingleSetCookieBytes
  )) {
    throw new Error('individual Set-Cookie budget exceeded');
  }
  if (totalBytes > budget.maxAggregateSetCookieBytes) {
    throw new Error('aggregate Set-Cookie budget exceeded');
  }
}
```

`maxSetCookieFieldsPerResponse` limits the number of fields emitted by a single response; it is not a limit on the total cookies existing in the browser cookie jar. Limiting the total cookies owned by the application must be managed separately in cookie lifecycle design and testing. Measure the exact serialized header string, including name, value, and attributes. This application budget does not replace measuring the entire response-header section at proxies/servers, where field names and other headers also exist. If the framework serializes cookies automatically, inspect the final output or use an API that provides the serialized representation.

### 5.2. Checking the Request Cookie Header

At ingress, measure received `Cookie` fields in bytes and check the total request-header size. Frameworks may merge field lines, so understand how the server exposes raw headers and avoid double-counting or omitting any. When the budget is exceeded, reject the request before processing sessions or business logic.

Example logic checking a header value provided by the parser:

```ts
function assertCookieHeaderBudget(
  cookieHeaderValue: string,
  maxCookieHeaderBytes: number
): void {
  const bytes = Buffer.byteLength(cookieHeaderValue, 'utf8');
  if (bytes > maxCookieHeaderBytes) {
    throw new RequestHeaderTooLargeError();
  }
}
```

This checks only the cookie-pair budget. Servers and proxies must still enforce limits on the entire header section, the number of header fields, and corresponding HTTP rules. Do not use application middleware as a substitute for early limits at the reverse proxy because oversized requests can consume resources before reaching the application.

### 5.3. Returning Clear Errors Without Leaking Cookies

If request headers exceed limits, the server can return `431 Request Header Fields Too Large` if the stack supports it and the request is valid enough to respond. Some proxies may return `400` or close the connection per policy. What matters is rejecting consistently rather than partially parsing and continuing session processing in an ambiguous state.

Do not log full `Cookie` or `Set-Cookie` values when reporting errors. Session cookies are bearer credentials; anyone obtaining the value can use it to hijack the session if other conditions allow. Logs should contain only byte count, cookie count, request ID, and error code.

## 6. Keep Cookies Small and Few

### 6.1. Use Opaque Session Identifiers

For typical web sessions, a cookie should contain a random, unpredictable session identifier with sufficient entropy. Session state such as profiles, permission lists, shopping carts, large preferences, and metadata should be stored server-side or in a dedicated storage system.

Example:

```http
Set-Cookie: __Host-session=RANDOM_OPAQUE_SESSION_ID; Path=/; Secure; HttpOnly; SameSite=Lax
```

The server uses the ID to look up the session in the store and still checks status, expiry, revocation, and principal permissions. Do not treat cookie existence as the sole proof that the user is still authorized to access every resource.

### 6.2. Avoid Storing Large Objects or Many Tokens

Do not store entire user objects, permission lists, profiles, history, or API payloads in cookies. Cookies are sent repeatedly on matching requests, so every byte creates repeated overhead. A large JWT can also exceed budgets when it contains many claims or signatures/metadata.

If the architecture requires tokens in cookies, keep claims minimal, avoid unnecessary personal data, and design refresh/rotation mechanisms. Do not add a new cookie per feature if small preferences can be stored in one server-side object. Do not turn cookies into a client-side database just because browsers can retain them.

### 6.3. Cookie Security and Size

Session cookies should have appropriate attributes:

- `Secure`: send only over secure connections.
- `HttpOnly`: prevent JavaScript from reading cookies via standard browser APIs.
- `SameSite`: mitigate certain cross-site requests depending on `Strict`, `Lax`, or `None` policy; `None` requires `Secure` per modern browser requirements.
- Host-only scope: omit `Domain` if subdomain sharing is not needed.
- `Path=/` when using the `__Host-` prefix; this prefix requires `Secure`, `Path=/`, and no `Domain` in supporting browsers.
- `Max-Age`/`Expires`: lifetime matching session lifecycle.

These attributes do not noticeably increase the `Cookie` request header because browsers do not send them in requests. They protect how cookies are stored and sent, while size budgets must still be managed separately.

## 7. Cookie Count and Limits When Multiple Applications Share a Domain

In systems with multiple subdomains or applications, cookies can be shared unintentionally via a broad `Domain` attribute. For example, `app.example.test`, `admin.example.test`, and `legacy.example.test` could all receive a cookie set for `example.test`. This increases the number of cookies per request and creates collision risks or mismatched expectations between applications.

Measures to apply:

- Use host-only cookies when sharing is not needed.
- Use application-specific namespaced names, e.g., `__Host-app-session`.
- Avoid multiple cookies with the same name at different paths/domains.
- Periodically audit and delete legacy cookies using their exact scope.
- Do not use broad-domain cookies to share sessions between applications with different trust boundaries; prefer controlled protocol-based SSO and token exchange.
- Monitor total cookie headers on critical paths, not only the home page.

`Path` is not a security isolation mechanism between applications on the same host. If two applications have different trust levels, use separate hosts/origins and control cookie scope appropriately.

## 8. Testing Cookie Size and Count

Testing must cover both the browser cookie jar and HTTP header limits at proxies/origins.

| Category | Test Case | Expected Result |
|---|---|---|
| Per-cookie size | Gradually increasing name/value/attributes, including UTF-8 and percent-encoding | Cookie stays within internal budget; oversized cookies are caught before response |
| Cookie count | Creating up to and beyond the application's max cookie count | Application rejects creating more or uses an alternative design; does not rely on browser eviction |
| Aggregate response | Multiple `Set-Cookie` headers in one response | Total headers stay below the response-header budget of every hop |
| Aggregate request | Multiple cookies matching the same path | `Cookie` header stays below the request-header budget; oversized requests are rejected early |
| Scope | Host-only, broad Domain, multiple Paths and subdomains | Only intended cookies are sent; no unexpected name collisions |
| Duplicate name | Same name at different paths/domains | Server does not rely on order; migration deletes old cookies properly |
| Expiry/cleanup | Old cookie expires or is deleted | Exact name/domain/path is removed; legacy cookies are no longer sent |
| Browser matrix | Supported desktop/mobile browsers and versions | Storage, transmission, and eviction behavior do not break sessions unexpectedly |
| Proxy chain | CDN/WAF/load balancer/proxy/origin | Every hop enforces compatible header limits and responds consistently |
| HTTP/2 | Header compression and header-list size | Do not assume compression permits exceeding decompressed limits |
| Logging | Requests with large cookies or header errors | Logs record metadata only; no cookie/session values leaked |

### 8.1. Real Browser Testing

Use browser automation to create multiple cookies with different scopes, visit paths/subdomains, and observe request headers. Supplement with tests on real browsers/devices in the support matrix because limits and eviction can differ across engines, platforms, and versions.

Do not rely only on the `document.cookie` API: `HttpOnly` cookies do not appear in this API, and browser automation may provide an isolated cookie jar whose behavior differs from certain OS policies. Inspect requests/responses at the browser network layer and at the proxy/origin in the test environment.

### 8.2. Testing Errors at Proxies and Origins

Send requests with gradually increasing headers in staging to identify the actual limits of each hop. Check where requests are rejected, what status code is returned, and whether the backend receives the request. Perform this in a controlled test environment; do not generate huge headers in production as it may affect resources or other users.

Document limit configurations and parser versions in operations documentation. Whenever changing CDN, WAF, ingress controller, HTTP server, or enabling HTTP/2, rerun header budget tests.

## 9. Common Implementation Mistakes

| Mistake | Consequence | Remediation |
|---|---|---|
| Storing full JWT/profile in cookies | Large cookies, bloated request headers, sensitive data sent repeatedly | Use opaque session IDs or minimal claims |
| Counting characters instead of bytes | Misses UTF-8/base64/percent-encoding overhead | Measure bytes of the serialized representation |
| Relying on browser maximums | Cookies get rejected/evicted or exceed proxy limits | Set a lower budget with headroom |
| Creating a cookie per feature | Increases cookie count and request headers | Consolidate non-sensitive state in a server-side store |
| Using a broad Domain unnecessarily | Cookies sent to many subdomains, collisions and bloated headers | Host-only cookies and distinct names |
| Failing to delete old cookies with matching Path/Domain | Duplicate-named cookies persist | Delete using the exact original scope |
| Merging multiple `Set-Cookie` headers with commas | Parsers may misread boundaries, especially `Expires` | Emit each `Set-Cookie` field separately |
| Limiting only at the application server | Proxies may reject before requests reach the app | Synchronize header limits across all hops |
| Logging raw Cookie headers | Session credential leakage | Log size, count, and request ID, never values |

## 10. Implementation Checklist

- [ ] Cookie limits of target browsers and request/response header limits of all proxies/origins are identified.
- [ ] Internal budget is lower than the smallest limit and leaves headroom for SSO/infra headers.
- [ ] Bytes are measured after serialization, not character count.
- [ ] Application-owned cookie count and total `Set-Cookie` response bytes are limited.
- [ ] Request `Cookie` bytes and total request-header size are limited at ingress.
- [ ] Each cookie is emitted as a separate `Set-Cookie` field.
- [ ] Large objects, profiles, permission lists, or redundant JWTs are not stored in cookies.
- [ ] Opaque session identifiers are used and session state is stored server-side where appropriate.
- [ ] `Secure`, `HttpOnly`, `SameSite`, host-only scope, and `__Host-` prefix are used where appropriate.
- [ ] Duplicate cookie names across different paths/domains are avoided; old cookies are deleted with matching scope.
- [ ] Cookie ordering or browser eviction policies are not relied upon.
- [ ] Oversized request headers are handled consistently, e.g., `431` where supported by the stack.
- [ ] Cookie/session values are never written to logs.
- [ ] Browser matrix, proxy chain, HTTP/2, and cookie migration are tested.

Cookies should be treated as part of the HTTP header budget, not an unlimited state store. Keeping cookies small, few, narrowly scoped, and accurately measured in bytes after serialization helps prevent browser rejection or eviction, reduces request overhead, and prevents request headers from exceeding proxy/origin limits. For sessions, an opaque identifier paired with server-side state is generally easier to manage, revoke, and size-control than multiple cookies holding business data.
