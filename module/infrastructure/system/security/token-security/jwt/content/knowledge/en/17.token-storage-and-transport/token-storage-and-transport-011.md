# Header Size Limits, Cookie Limits, and Intermediary Infrastructure Behavior

## 1. Why Can JWT Size Cause Requests to Fail?

JWTs are typically sent in HTTP requests in one of two ways:

- The `Authorization` header, usually in the form `Bearer <token>`.
- A cookie, if the application stores credentials in cookies and sends them per browser rules.

A JWT may have a valid signature, issuer, audience, and expiration yet still be rejected before reaching token verification logic. Causes include oversized headers, cookies exceeding browser storage limits, or an intermediary component rejecting request header sizes.

A request traverses multiple layers: browser or client, CDN, Web Application Firewall (WAF), load balancer, reverse proxy, API gateway, HTTP server, and application. Each layer can enforce independent limits on:

- Total request header size.
- Size of a single header field, such as `Authorization` or `Cookie`.
- Number of header fields.
- Response header size, including `Set-Cookie`.
- Request target/URL and body, which have separate limits.

**The effective limit of a request is the strictest limit along the entire path.** Raising limits in the application does not help if the CDN or reverse proxy already rejected the request earlier.

This lesson focuses on HTTP header and cookie sizes when transmitting JWTs. Distinguish them from the **JOSE Protected Header** inside a JWT: the Protected Header is JSON Base64url-encoded into one segment of the token; `Authorization`, `Cookie`, and `Set-Cookie` are HTTP header fields carrying tokens or cookies over the network.

## 2. How Large Is a JWT Placed in an HTTP Header?

With JWS Compact, a token has three segments:

~~~text
base64url(protected-header).base64url(payload).base64url(signature)
~~~

With JWE Compact, a token has five segments:

~~~text
base64url(protected-header).
base64url(encrypted-key).
base64url(iv).
base64url(ciphertext).
base64url(authentication-tag)
~~~

Base64url segments use ASCII characters. Base64url expands data relative to the original bytes. For an `N`-byte input, unpadded Base64url length is approximately:

~~~text
encodedLength = ceil(4 * N / 3)
~~~

Consequently, payloads with many claims, long permission arrays, group lists, or embedded profile data can grow tokens rapidly. JWE also adds key management segments, IVs, and authentication tags; nested JWTs can increase size substantially.

When placed in a header:

~~~http
Authorization: Bearer <jwt>
~~~

the actual size also includes the field name, delimiters, the `Bearer ` prefix, and other headers. When placed in a cookie, it also includes the cookie name, equals sign, other cookies, and cookie attributes in responses.

### Rough Calculation Example

Suppose a Compact JWT is 3,200 ASCII characters long. The `Authorization` header value is:

~~~text
Bearer <3200-character-token>
~~~

The header value length is 7 + 3,200 = 3,207 bytes because the `Bearer ` prefix is 7 ASCII characters. This excludes the header name, other fields, HTTP/1.1 framing, or overhead used in HTTP/2 and HTTP/3 header-list accounting.

This calculation covers only the `Authorization` field. A request also carries `Cookie`, `User-Agent`, `Accept`, tracing headers, and other fields. Never equate JWT length with total request header size.

## 3. Does HTTP Have One Universal Header Limit Across All Systems?

**There is no single maximum number applying to every HTTP server, proxy, and browser.** Implementations can configure different limits and enforce multiple limits simultaneously.

For example, infrastructure may check separately:

| Limit Type | Scope |
| --- | --- |
| Total header section | Combined size of all header fields in the request |
| Single header field | Individual size of `Authorization`, `Cookie`, or another field |
| Field count | Total number of permitted header fields |
| Request target | Length of path and query string |
| Response headers | Size of returned headers, including `Set-Cookie` |
| Body | Size of request payload; distinct from header limits |

Limits may be configured in bytes rather than visible character counts. For ASCII, byte count usually equals character count; for Unicode or encoded/escaped data, byte count can exceed the visible character count.

### Common Status Codes

| HTTP Code | Meaning | Relation to JWT/Headers |
| --- | --- | --- |
| **400 Bad Request** | Invalid request | Some servers/proxies return this when headers exceed limits or are malformed |
| **431 Request Header Fields Too Large** | Server rejects because header fields are too large | Status code specifically defined for oversized headers |
| **414 URI Too Long** | Request target/URI is too long | Usually relates to URL or query string, not directly `Authorization` size |
| **413 Content Too Large** | Request payload is too large | Relates to body size; do not confuse with oversized headers |
| **502 Bad Gateway** | Gateway received an invalid response from upstream | May appear in some proxy/upstream failures, though not specific to oversized JWTs |

RFC 6585 defines `431 Request Header Fields Too Large`. However, not every component returns 431. Some implementations return 400, close the connection, or record proprietary log errors. Therefore, inspect logs at each hop rather than concluding solely from the client-visible status code.

### Request Target and Headers Are Distinct Limits

Do not move JWTs into query strings to bypass header limits. URLs have separate limits and commonly appear in browser history, access logs, analytics, and `Referer` headers. Bearer tokens in URLs also heighten credential leakage risk.

If the error is 414, inspect the request target. If the error is 431 or a proxy header-size error, inspect total header fields and large fields such as `Cookie`/`Authorization`.

## 4. Browser Cookie Limits

Cookies have their own storage limits on the user agent. RFC 6265, Section 6.1, specifies recommended minimum support levels for user agents, including:

- At least **4,096 bytes per cookie**, measured across the combined length of cookie name, value, and attributes.
- At least **50 cookies per domain**.
- At least **3,000 cookies total**.

These are minimum support baselines noted in the RFC, **not a guarantee that every browser, version, platform, or context enforces the exact same limit**. Browsers may apply different limits, eviction policies, and total per-domain/site caps.

### 4 KB Is Not a Dedicated Budget for the JWT Alone

If a cookie holds a JWT near 4 KB, the cookie name and attributes such as `Path`, `Domain`, `Secure`, `HttpOnly`, `SameSite`, `Expires`, or `Max-Age` can also count toward user-agent cookie storage limits.

Example response:

~~~http
Set-Cookie: access_token=<jwt>; Path=/; Secure; HttpOnly; SameSite=Lax
~~~

The JWT value may be under 4,096 bytes, yet the total cookie including name and attributes can still exceed a browser's limit.

Never design JWT cookies right up against the 4 KB threshold. Leave headroom for cookie names, attributes, token growth, other cookies, and cross-browser differences.

### Set-Cookie Attributes Are Not Sent Back in Cookie Requests

When the server sends:

~~~http
Set-Cookie: access_token=<jwt>; Path=/; Secure; HttpOnly; SameSite=Lax
~~~

The browser stores the cookie with its attributes and later sends the request header:

~~~http
Cookie: access_token=<jwt>
~~~

The attributes `Path`, `Secure`, `HttpOnly`, `SameSite`, `Expires`, and `Max-Age` are not sent back as part of the request `Cookie`. They are metadata controlling how the browser stores and sends the cookie. Nevertheless, they can count toward the cookie size evaluated by the browser upon receiving `Set-Cookie`.

## 5. A Request Cookie Header Can Exceed Any Individual Cookie

A request often sends multiple cookies matching the domain, path, and browser policy:

~~~http
Cookie: session=<value>; access_token=<jwt>; preferences=<value>; csrf_token=<value>
~~~

Even if each individual cookie fits browser limits, the combined `Cookie` value can still grow large. Other cookies set by the app, analytics, or services on the same domain also contribute to the request header.

Consequences include:

- One small JWT cookie combined with legacy cookies can push total headers over limits.
- Cookies are automatically attached across requests matching domain/path scope, wasting bandwidth even on unauthenticated endpoints if scope is overly broad.
- Cookies sharing a name across different paths or domains can yield multiple same-named pairs in a single request.
- Browsers may refuse to store new cookies or evict older cookies under cap/eviction rules.

### Deleting Old Cookies Requires Matching Scope

If cookie name, path, or domain changed during deployment, old cookies may linger. To delete one, the server typically resends the cookie with the matching name and domain/path scope using a past expiration date or `Max-Age=0`.

Do not simply issue a new cookie with the same name and assume the old one vanished. Cookies sharing a name with different paths/domains can coexist and both be sent in one request.

## 6. Intermediary Infrastructure Can Cap Headers at Every Hop

A request can traverse multiple components before reaching the application:

~~~mermaid
flowchart LR
    A["Browser / Client"] --> B["CDN / WAF"]
    B --> C["Load Balancer"]
    C --> D["Reverse Proxy / Gateway"]
    D --> E["HTTP Server"]
    E --> F["Application"]
~~~

Each component can:

- Cap total header size.
- Cap the size of a single field.
- Cap field count or cookie count.
- Reject syntactically invalid or duplicate headers per its own rules.
- Normalize, merge, or forward headers per protocol.
- Enforce separate limits for request headers versus response headers.

For instance, a browser may successfully send a request to the CDN, only for the CDN to reject it before reaching the load balancer. Or the CDN accepts it, and the downstream reverse proxy rejects it. In such cases, the application has no access log entry because the request never arrived.

**You cannot deduce system-wide limits from a single server's configuration.** Test the actual request and response path.

### Response Limits Matter Too

JWT cookies are typically issued via `Set-Cookie` response headers. If response headers are too large, a proxy may reject the upstream response or the browser may drop the cookie. Subsequent requests then lack the expected cookie, potentially trapping the application in a login loop.

Measure all of:

- Request header size when the client sends the JWT.
- Response header size when the server sets or refreshes cookies.
- Combined response header size when multiple `Set-Cookie` fields exist.

## 7. HTTP/2 and HTTP/3 Compress Headers Without Removing Limits

HTTP/2 uses HPACK and HTTP/3 uses QPACK to compress header fields. Compression reduces bytes on the wire, yet **does not allow applications to send unbounded headers**.

Receivers still enforce limits on the decompressed header list/field section size. These limits are calculated per protocol rules and endpoint configuration; compressed wire size is not the only metric that matters.

In HTTP/2, `SETTINGS_MAX_HEADER_LIST_SIZE` lets an endpoint advertise the maximum header list size it is willing to accept. Header list size under RFC 9113 sums field name lengths, field value lengths, plus 32 bytes overhead per field.

HTTP/3 provides `SETTINGS_MAX_FIELD_SECTION_SIZE` with an analogous calculation per RFC 9114. These are advertised endpoint limits; implementations may also enforce stricter internal limits.

Practical consequences:

- A header that compresses well can still exceed logical limits after decompression.
- Dynamic headers or long cookies still consume memory and processing resources.
- Switching from HTTP/1.1 to HTTP/2 or HTTP/3 does not automatically solve oversized-header failures.
- Inspect configuration and behavior at every hop, since CDNs, proxies, and upstreams may speak different protocol versions.

## 8. How to Calculate and Measure Sizes Properly

When diagnosing issues, measure at least three levels:

1. **JWT Compact string:** byte length of the token itself.
2. **Header field carrying the token:** e.g., `Authorization` or `Cookie`, including field name and value.
3. **Total header section:** all fields transmitted in the request.

### Formula for Authorization

If a token is `T` ASCII bytes, a Bearer `Authorization` value has length:

~~~text
authorizationValueBytes = 7 + T
~~~

Under HTTP/2 and HTTP/3 header-list accounting, this field's contribution is approximately:

~~~text
fieldContribution = nameBytes + valueBytes + 32
                  = 13 + (7 + T) + 32
                  = T + 52
~~~

where `authorization` is 13 ASCII bytes. This formula illustrates HTTP/2/3 header-list accounting rules; it does not replace measuring HTTP/1.1 wire bytes or proprietary proxy limits.

### Formula for Cookie

A `Cookie` value can hold multiple `name=value` pairs separated by `; `:

~~~text
cookieValue =
    name1=value1; name2=value2; name3=value3
~~~

Measured size must include all names, values, and actual separators. In HTTP/2/3, if `Cookie` is split across multiple field lines per protocol rules, measure the header list as the endpoint accounts for it after processing those fields.

### Do Not Measure Solely by Displayed Character Count in DevTools

DevTools is helpful for inspecting header names and values, yet accurate measurements must reflect encoded bytes and how protocols/infrastructure compute sizes. A Unicode string can have a byte length different from its character count. Compact JWTs are ASCII, whereas cookies or other headers may be encoded or percent-encoded.

## 9. Why Large JWTs Have Impacts Beyond 431 Errors

Token size affects resources and operations:

- **Bandwidth:** tokens are re-sent on every request, especially in broadly scoped cookies.
- **Latency:** larger headers require transmitting and parsing more bytes.
- **Memory:** proxies and servers must buffer or parse headers.
- **CPU:** large tokens increase Base64url decoding, JSON parsing, and cryptographic verification overhead.
- **Compatibility:** some clients, CDNs, WAFs, or gateways enforce lower limits than development environments.
- **Observability:** logs may truncate or refuse to record long headers.
- **DoS surface:** attackers can send bursts of requests with oversized headers to exhaust resources.

Never raise limits unconditionally. Size caps are a resource-protection layer and should align with the designed maximum token size.

## 10. Reducing JWT Size Properly

The most sustainable approach is reducing how much data the token carries.

### Include Only Essential Claims

- Retain only claims the Resource Server genuinely needs for authentication or authorization decisions.
- Avoid embedding user profiles, addresses, order lists, or large business payloads.
- Avoid listing all groups, roles, or permissions if lists can grow unboundedly.
- Do not duplicate information derivable from issuer, subject, or server-side configuration.

### Use Reference Tokens or Server-Side Sessions When Appropriate

If an application must carry large amounts of state, consider opaque/reference tokens or session identifiers. The server looks up state in a data store and sends only a compact identifier over the network.

Trade-offs to weigh:

| Approach | Advantages | Trade-offs |
| --- | --- | --- |
| Self-contained JWT | Resource Server can check claims without querying central state on every request | Tokens can grow large; harder to revoke immediately without extra mechanisms |
| Opaque/reference token | Wire credential stays short; state can be centrally managed | Requires introspection or session lookup, introducing dependency on state service |
| Session cookie | Cookie can contain only a small session ID | Requires storing and managing sessions server-side |

Do not split large claim sets across multiple small cookies to dodge limits. That still inflates total `Cookie` header size, multiplies cookie counts, and complicates updates/deletion.

### Avoid Compression as a Default Fix

Compression can shrink payloads in some cases, yet is not a default solution for JWT headers/cookies:

- JWS defines no general payload compression mechanism across all JWT profiles.
- JWE offers a `zip` parameter in some profiles, but it should only be used when both parties agree and libraries handle it safely.
- Compressing before encryption can create side-channel risks when secrets and attacker-controlled data share a compression stream.
- Compressed size does not eliminate header/cookie limits across components.
- Account for CPU cost, decompression, decompressed size limits, and decompression bomb risks.

Prioritize compact token design rather than relying on compression to bypass infrastructure limits.

## 11. Cookie Protections for JWTs and Related Effects

If storing JWTs in cookies, balance size against protective attributes:

~~~http
Set-Cookie: access_token=<jwt>; Path=/; Secure; HttpOnly; SameSite=Lax
~~~

- `Secure`: sends cookie only over HTTPS.
- `HttpOnly`: blocks browser JavaScript from reading the cookie via standard cookie APIs.
- `SameSite`: partially governs cookie sending in cross-site contexts; the right value depends on login flows and architecture.
- `Path` and `Domain`: limit cookie scope; avoid unnecessarily broad scopes.
- `Max-Age` or `Expires`: define cookie storage lifetime.

Because browsers automatically attach cookies according to domain/path/SameSite rules, cookie-authenticated apps must assess CSRF and implement fitting defenses. `HttpOnly` reduces script reading of tokens, yet does not stop forged requests sent automatically by the browser with cookies attached.

Security attributes do not noticeably shrink JWTs, and some contribute slightly to stored cookie size. Never strip `Secure`, `HttpOnly`, or `SameSite` just to save a few bytes.

### Keep Cookies Scoped Only Where Needed

A `Path=/` cookie is sent to many endpoints on the host. If a token is only required in a narrow scope, consider an appropriate path and host-only cookies whenever possible. Broad domain cookies are sent to many matching subdomains; avoid broad `Domain` attributes unless necessary.

Do not treat `Path` as a strong security boundary between apps on the same host. Cookie scoping cuts down redundant transmission, yet application isolation and credential protection still require proper architecture.

## 12. Diagnosing Oversized Header/Cookie Failures

When clients fail after login or API calls, pinpoint where the failure occurs.

~~~mermaid
flowchart TD
    A["Request with JWT fails"] --> B{"Did client send the token?"}
    B -- "No" --> C["Check rejected, expired, or mismatched domain/path cookie"]
    B -- "Yes" --> D{"431/400 or header-size error at any hop?"}
    D -- "Yes" --> E["Measure Authorization, Cookie, and total headers"]
    D -- "No" --> F["Check JWT verification and application errors"]
    E --> G["Identify CDN/WAF/LB/proxy/server from logs"]
    G --> H["Compare limits per hop"]
    H --> I["Shrink token/cookies or adjust limits with controls"]
    C --> J["Clear old cookies matching domain/path and retry"]
    I --> K["Re-test entire path"]
    J --> K
~~~

### Common Symptoms

| Symptom | Likely Cause | How to Verify |
| --- | --- | --- |
| Login succeeds yet next request lacks cookie | Browser dropped `Set-Cookie` due to size or policy rejection | Inspect response headers and browser cookie storage |
| Request returns 431 | Total header fields or a single field exceeded limits | Inspect CDN/proxy/server logs and measure bytes |
| Request returns 400 in one environment only | Infrastructure limits differ across environments | Compare configurations and request paths |
| Only some users see errors | Users carry many legacy cookies or tokens with larger claims | Measure total `Cookie` header; check duplicate names/paths |
| Fails only via CDN/WAF | Intermediary enforces tighter limits | Compare CDN/WAF logs against upstream logs |
| Repeated login redirect loop | Cookie not stored or not sent back | Inspect `Set-Cookie`, domain/path, `SameSite`, and sizes |
| 414 | URL/request target too long | Inspect query string and path; do not confuse with headers |

Never log raw JWTs or `Cookie` headers just to measure sizes. Log byte counts, field names, hop, error codes, routes, token profile version, and `kid` when appropriate. Token values are bearer credentials and must be masked from logs, tracing, and analytics.

## 13. End-to-End Limit Testing Plan

Testing must traverse the exact browsers/clients, CDN, WAF, load balancers, proxies, and servers used in production.

| Test Case | What to Observe |
| --- | --- |
| Small token, single cookie | Baseline request succeeds |
| Token near planned limit | Determine real boundary and safety headroom |
| Token exceeding planned limit | Which component rejects and with what status code |
| Multiple valid cookies combined | Whether combined `Cookie` header breaches limits |
| Old cookie with same name, different path | Which pairs the browser sends |
| Response with multiple `Set-Cookie` headers | Whether server/proxy/browser accepts all of them |
| HTTP/1.1 vs. HTTP/2 or HTTP/3 | Configuration differences and header-list limits |
| Direct upstream call vs. via CDN | Identify which hop causes failure |
| High concurrency with large headers | CPU, memory, and DoS resilience |
| Token after rotation or claim additions | Whether size grows past budget |

Test both normal and boundary cases. Enforce consistent maximum JWT size budgets across client, gateway, and verifier per profile; leave headroom for other headers and cookies added later.

## 14. Common Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Measuring only JWT size | Ignores prefixes, field names, and other headers | Measure the token field and total header section |
| Assuming HTTP has one universal header limit | Misaligned expectations across environments | Identify limits per component and protocol |
| Assuming HTTP/2/3 compression removes limits | Headers can still breach limits post-decompression | Check header-list/field-section size |
| Putting entire user profiles and permissions in JWTs | Bloated tokens, wasted request bandwidth | Keep claims minimal or use reference tokens |
| Sizing JWTs right at the 4 KB cookie cap | Browsers may refuse to store cookies | Leave headroom and test real browsers |
| Checking individual cookies while ignoring combined `Cookie` header | Multiple small cookies still overload requests | Measure total `Cookie` header |
| Raising limits in the app while forgetting proxies | Requests still rejected before reaching app | Audit every hop |
| Moving tokens to query strings to dodge header limits | Token leaks in URLs, logs, and `Referer` | Use headers/cookies per secure profile |
| Splitting a JWT across multiple cookies | Inflates total headers and complicates cookie lifecycle | Trim claims or use session/reference tokens |
| Dropping security cookie flags to save bytes | Increases theft or CSRF risk | Keep proper flags and optimize token design |
| Logging raw `Authorization`/`Cookie` | Exposes bearer credentials | Redact values; log only sizes and safe metadata |

## 15. Design and Operations Checklist

- Determine whether JWTs travel via `Authorization` headers or cookies.
- Set a maximum token size budget per profile.
- Measure byte lengths of the token, the carrying field, and total request headers.
- Check target browser cookie limits; never treat 4 KB as an exclusive budget for the JWT.
- Account for other cookies, cookie names, and attributes when checking storage limits.
- Verify request/response header limits at CDN, WAF, load balancers, proxies, gateways, and HTTP servers.
- Test HTTP/1.1, HTTP/2, and HTTP/3 if supported.
- Keep safety headroom; never operate near thresholds.
- Keep JWTs lean, avoiding profile data and huge permission lists.
- Consider opaque/reference tokens or server-side sessions when state is large.
- Never move bearer tokens into URLs/query strings.
- Retain appropriate cookie security flags; assess CSRF whenever browsers auto-send auth cookies.
- Cap server header sizes to protect resources and defend against DoS.
- Redact `Authorization`, `Cookie`, `Set-Cookie`, and assertions from logs/tracing.
- Monitor 431, 400, cookie storage failures, and header sizes per environment.
- Re-test end-to-end after changing claims, token profiles, cookies, or infrastructure config.

**Key takeaway:** Valid JWTs can still be blocked by oversized HTTP headers or cookies. Browsers enforce cookie caps; HTTP infrastructure caps individual fields and total header sections. HTTP/2 and HTTP/3 compress headers yet still enforce post-decompression limits. Measure sizes at every layer, test the full path, and keep tokens compact by carrying only required claims. When large state is needed, consider reference tokens or server-side sessions instead of endlessly expanding cookie/header limits.

### Reference Standards

- **RFC 6265 — HTTP State Management Mechanism:** cookies, `Set-Cookie`, `Cookie`, and minimum user-agent storage limits.
- **RFC 6585 — Additional HTTP Status Codes:** `431 Request Header Fields Too Large`.
- **RFC 9110 — HTTP Semantics:** HTTP fields, request targets, and related status codes.
- **RFC 9113 — HTTP/2:** header compression and `SETTINGS_MAX_HEADER_LIST_SIZE`.
- **RFC 9114 — HTTP/3:** field section size and `SETTINGS_MAX_FIELD_SECTION_SIZE`.
- **RFC 7519 — JSON Web Token (JWT):** JWT Compact Serialization and claims.
- **RFC 8725 — JSON Web Token Best Current Practices:** secure practices for issuing and handling JWTs.
