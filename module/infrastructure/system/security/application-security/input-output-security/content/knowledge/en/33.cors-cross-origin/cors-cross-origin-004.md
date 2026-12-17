# Never Return Sensitive Data to Untrusted Origins

Web applications often span multiple origins: main web apps, admin portals, partner portals, mobile apps running in WebViews, and integrated services. A page on another origin can send requests to an application's API. The browser's same-origin policy restricts how JavaScript reads cross-origin data; CORS lets the server declare which origins are permitted to read responses. If CORS is configured too broadly—especially when allowing credentials or arbitrarily reflecting origins—private data can be read by untrusted websites.

CORS is not an authentication or authorization mechanism. It does not prevent all requests from reaching the server, does not protect APIs from non-browser HTTP clients, and does not replace per-resource permission checks. Therefore, protecting cross-origin data requires combining exact origin allowlists, minimal response DTOs, authentication, authorization, cookie/CSRF controls, and appropriate caching policies.

This lesson sits within the scope of CORS and cross-origin output. Its focus is deciding which origins may read data, avoiding returning sensitive information to untrusted origins, and testing both success and error responses across credentialed and non-credentialed flows.

## Learning Outcomes

After this lesson, developers will be able to:

- Explain that an origin consists of scheme, host, and port.
- Distinguish same-origin policy, CORS, authentication, authorization, and CSRF protection.
- Design origin allowlists by environment and purpose.
- Avoid wildcards or arbitrary origin reflection in responses containing sensitive data.
- Understand the impact of `Access-Control-Allow-Credentials` and cookies.
- Handle `OPTIONS` preflight requests and CORS headers accurately.
- Apply response DTOs and field-level authorization before returning data.
- Control `null` origins, subdomains, redirects, and cache variations.
- Test browser behavior, API authorization, and CORS headers in production-like environments.

## 1. Origins and the Same-Origin Policy

A URL's origin is defined by three components:

- Scheme: e.g., `http` or `https`.
- Host: hostname or IP address.
- Port: effective port of the connection.

These three URLs have different origins:

~~~text
https://app.example.test
https://api.example.test
http://app.example.test
~~~

The first and second URLs differ in host. The first and third differ in scheme. Two URLs with the same scheme and host but different ports are also two different origins.

The same-origin policy is a set of browser rules limiting how a document or script from one origin interacts with resources at another origin. CORS is the mechanism allowing a server to indicate that certain cross-origin responses may be read by JavaScript from an authorized origin.

### 1.1 What Does CORS Control?

CORS primarily decides whether the browser allows JavaScript at the request-initiating origin to read the cross-origin response. It is not a firewall and does not guarantee requests will not reach the server.

For example:

1. An untrusted page sends a request to the API.
2. The server may receive and process the request.
3. The server returns a response with or without CORS headers.
4. The browser decides whether JavaScript on that page is allowed to read the response.

If CORS does not allow the origin, the browser generally prevents JavaScript from reading the response. However, a simple request may already have been sent and may have caused side effects. Therefore, never rely on CORS to block write or state-changing operations.

### 1.2 CORS Does Not Replace Authentication and Authorization

An API must independently authenticate callers and check permissions on every resource, regardless of whether requests arrive from browsers, mobile apps, server-to-server calls, or command-line tools.

Do not use `Origin` checks as proof of identity. The `Origin` header may be absent in certain requests and is not a credential. Non-browser clients can set this header arbitrarily.

Rules:

- Authentication identifies who the caller is.
- Authorization determines what the caller may do and which resources it may read.
- CORS controls whether a browser allows scripts from another origin to read responses.
- CSRF protection reduces the risk of browsers automatically sending unintended credentialed requests.
- Response filtering determines which fields are emitted.

These layers complement each other and cannot substitute for one another.

## 2. Never Return Sensitive Data to Untrusted Origins

A sensitive response may contain:

- Personal details, email addresses, phone numbers, or street addresses.
- Records, invoices, orders, or financial data.
- Session state, account status, or security metadata.
- Internal notes, risk scores, moderation states, or administrative metadata.
- Tenant identifiers and data belonging to other organizations.
- Access tokens, refresh tokens, API keys, or secrets.
- Business data that the caller is not authorized to view.

If an origin is not on the allowlist for that use case, the server must not grant CORS permission to that origin. Even an allowed origin should only receive the fields the caller is authorized to read.

### 2.1 Two Questions Must Be Answered Separately

**Is this origin allowed to read the response from a browser?**

Determined by the endpoint's CORS policy and the request type.

**Is this caller allowed to view this object and each individual field?**

Determined by authentication, authorization, tenant scope, and response DTOs.

For example, a partner portal may be permitted to read the delivery status of a shared order, but not the customer's email, cost price, or internal notes. The portal's CORS allowlist does not automatically grant permission to view every field of an order.

### 2.2 Minimize Data Before Serialization

Build response DTOs using an allowlist:

~~~ts
type SharedOrderResponse = {
  orderId: string;
  status: string;
  estimatedDelivery: string | null;
};

function toSharedOrderResponse(order: Order, viewer: Viewer): SharedOrderResponse {
  assertCanReadSharedOrder(viewer, order);

  return {
    orderId: order.publicId,
    status: order.publicStatus,
    estimatedDelivery: order.estimatedDelivery
  };
}
~~~

Do not serialize an entire entity and expect CORS to protect sensitive fields. CORS only affects whether browser scripts can read the response; the data is still transmitted by the server and can be captured in proxies, logs, or other clients.

## 3. Designing the Origin Allowlist

An allowlist should contain exact origins approved for a specific purpose. Do not use loose string checks such as `contains` or `endsWith` without parsing the hostname.

Example list:

~~~ts
const allowedOrigins = new Set([
  "https://app.example.test",
  "https://partner.example.test"
]);
~~~

Read `Origin` from the request, parse it, and compare the normalized origin against the list:

~~~ts
function isAllowedOrigin(rawOrigin: string | undefined): boolean {
  if (!rawOrigin || rawOrigin === "null") {
    return false;
  }

  try {
    const parsed = new URL(rawOrigin);

    if (parsed.origin !== rawOrigin) {
      return false;
    }

    return allowedOrigins.has(parsed.origin);
  } catch {
    return false;
  }
}
~~~

This snippet illustrates an exact-origin policy. Verify parser behavior and normalization for the framework in use; never manually concatenate scheme, host, and port from unparsed strings.

### 3.1 Avoid Flawed Suffix Matching

Checks like the following are unsafe:

~~~ts
if (origin.endsWith("example.test")) {
  allow();
}
~~~

It can accept spoofed hostnames sharing a suffix with a valid domain, such as `attacker-example.test`. Even when checking dot boundaries, allowing all subdomains via wildcard can still expose access to untrusted environments or tenants.

If subdomains are genuinely needed, parse the URL and check the hostname against DNS boundaries and explicit policy. Consider permitting only a specific set of subdomains. Do not accept user-registered or tenant-configured hostnames without an ownership verification process.

### 3.2 Origin Is a Tuple, Not an Arbitrary URL

An origin does not include path, query, or fragment. Compare parsed origins, not full URLs against an origin list.

For example, these two URLs share the same origin:

~~~text
https://app.example.test/home
https://app.example.test/settings?tab=security
~~~

Do not put paths into a CORS allowlist. If different parts of an API need different policies, enforce policies per route/resource on the server.

### 3.3 Separate Environments

Do not indiscriminately share development and production allowlists.

- Development may use specific `localhost` origins.
- Staging should have its own origins and test data.
- Production must contain only approved origins.
- Preview deployments need clear expiration and scope.
- Test origins must not be allowed to read production data.

Do not add wildcards merely for preview convenience. Manage origins through controlled configuration, change reviews, and audits.

## 4. Wildcards and Origin Reflection

The following header allows any origin to read non-credentialed responses under applicable CORS conditions:

~~~http
Access-Control-Allow-Origin: *
~~~

Do not use wildcards for responses containing sensitive data or endpoints relying on credentials. Browsers do not allow combining a wildcard origin with `Access-Control-Allow-Credentials: true` under CORS rules; such a configuration does not grant credentialed read access.

Another dangerous mistake is reflecting any `Origin`:

~~~ts
res.setHeader("Access-Control-Allow-Origin", req.headers.origin);
res.setHeader("Access-Control-Allow-Credentials", "true");
~~~

Without checking an allowlist, the server can let an attacker-controlled website read responses using the user's session cookie.

### 4.1 Reflect Only After Allowlist Validation

If a specific origin must be echoed back, set `Access-Control-Allow-Origin` only after confirming the exact origin is in the allowlist:

~~~ts
const origin = req.headers.origin;

if (origin && isAllowedOrigin(origin)) {
  res.setHeader("Access-Control-Allow-Origin", origin);
  res.setHeader("Vary", "Origin");
}
~~~

Do not reflect an origin merely because the request carries an `Origin` header. Do not use loose regexes or suffix lists lacking hostname boundaries.

### 4.2 Never Combine Wildcards with Credentials

For credentialed requests, the response must specify the exact allowed origin rather than a wildcard:

~~~http
Access-Control-Allow-Origin: https://app.example.test
Access-Control-Allow-Credentials: true
Vary: Origin
~~~

Enable credentials only if the use case requires cookies or HTTP authentication and the origin is approved. Do not enable credentials globally across all routes.

## 5. Credentialed Requests and Cookies

Browser `fetch`/XHR can send credentials cross-origin depending on client settings and cookie policy. With the Fetch API, the credentials mode is typically set explicitly to `include` when cross-origin cookies must be sent.

Example:

~~~js
const response = await fetch("https://api.example.test/account", {
  credentials: "include"
});
~~~

For JavaScript to read a credentialed response, the server must allow the specific origin and declare `Access-Control-Allow-Credentials: true`. The client must also use the matching credentials configuration.

### 5.1 `SameSite` Cookies

Cookies have a `SameSite` attribute governing whether the browser sends them in cross-site contexts:

- `Strict` restricts sending cookies in most cross-site contexts.
- `Lax` allows certain safe top-level navigations per browser rules.
- `None` allows sending in cross-site contexts when browser conditions are met, typically requiring `Secure`.

`SameSite` is a CSRF mitigation layer, not a replacement for CSRF tokens or authorization. The concept of site differs from origin: two subdomains may be cross-origin yet same-site as determined by the browser. Therefore, `SameSite` is not a substitute for CORS.

### 5.2 CORS Does Not Prevent CSRF

A cross-site form or simple request can still be sent to the server even if scripts cannot read the response. If an endpoint relies on automatically attached cookies and performs side effects, an attacker may attempt to trigger actions.

For state-changing operations:

- Use CSRF tokens or an appropriate anti-CSRF mechanism.
- Validate `Origin`/`Referer` as an additional signal per threat model.
- Use appropriate `SameSite` cookies.
- Do not use `GET` for write operations.
- Enforce authentication and authorization.
- Do not make CORS preflight the sole gate preventing side effects.

## 6. Preflight and CORS Headers

Before certain cross-origin requests, the browser sends an `OPTIONS` preflight to ask whether the server allows the method and request headers. Preflight usually occurs when a request uses non-simple methods or headers, or a content type not considered safelisted.

Example preflight request:

~~~http
OPTIONS /api/account HTTP/1.1
Origin: https://app.example.test
Access-Control-Request-Method: PATCH
Access-Control-Request-Headers: authorization, content-type
~~~

Illustrative response:

~~~http
HTTP/1.1 204 No Content
Access-Control-Allow-Origin: https://app.example.test
Access-Control-Allow-Methods: GET, PATCH
Access-Control-Allow-Headers: Authorization, Content-Type
Access-Control-Allow-Credentials: true
Access-Control-Max-Age: 600
Vary: Origin
~~~

Preflight does not mean the server authenticated the user or verified the user has access to the object. It is merely a check of whether the browser may transmit the cross-origin request under policy.

### 6.1 Commonly Used Headers

| Header | Meaning |
|---|---|
| `Access-Control-Allow-Origin` | Origin allowed to read the response |
| `Access-Control-Allow-Credentials` | Allows browser to expose responses of credentialed requests per policy |
| `Access-Control-Allow-Methods` | Methods permitted for cross-origin requests |
| `Access-Control-Allow-Headers` | Non-safelisted request headers permitted |
| `Access-Control-Expose-Headers` | Response headers JavaScript is allowed to read |
| `Access-Control-Max-Age` | Duration the browser may cache preflight results |
| `Access-Control-Request-Method` | Method the browser intends to use in the actual request |
| `Access-Control-Request-Headers` | Request headers the browser intends to send |

Do not confuse request headers with response headers. The server returns `Allow-Methods` and `Allow-Headers` in preflight responses; the browser sends `Request-Method` and `Request-Headers` in preflight requests.

### 6.2 Do Not Allow Every Method/Header Out of Habit

Only permit methods and request headers that clients need. If an endpoint only supports `GET`, there is no reason to advertise `DELETE` or `PATCH`.

Do not place internal or administrative headers into a global allowlist. The `Authorization` header often must be allowed when clients send bearer tokens, but that does not mean every origin is permitted to use that token or read returned data.

### 6.3 `OPTIONS` Must Not Bypass Protection Layers

Preflight generally does not carry credentials the same way the actual request does. The server may handle `OPTIONS` prior to authentication to return CORS policy, yet must never treat preflight as authorization for the subsequent request.

The actual request must still validate tokens/cookies, check permissions, validate inputs, and apply rate limits. Do not create a catch-all `OPTIONS` route that leaks internal configuration or advertises unsupported methods.

## 7. Do Not Expose Sensitive Response Headers

Even when the response body has been filtered, response headers can still contain sensitive metadata.

Watch out for:

- `X-Internal-User` or custom debug headers.
- Headers containing tenant, account, or environment identifiers.
- `Location` URLs containing tokens or access codes.
- `Content-Disposition` containing personal filenames or internal paths.
- `ETag` values derived from sensitive data.
- `Server` or `X-Powered-By` headers disclosing versions.
- Custom response headers containing internal IDs.

CORS allows JavaScript to read only a default set of safelisted response headers. Other headers must be declared via `Access-Control-Expose-Headers`. Never expose all headers indiscriminately.

Example:

~~~http
Access-Control-Expose-Headers: Content-Disposition, X-Request-Id
~~~

Expose only headers the client needs. Before exposing a header, confirm its value contains no tokens, internal paths, or unnecessary personal information.

## 8. `Origin: null` and Special Contexts

Certain contexts can send `Origin: null`, such as sandboxed documents or certain opaque-origin URL schemes. Never treat `null` as a trusted origin.

Do not add the string `null` to an allowlist to "fix" an integration error without understanding the request source. If the product has a local/sandboxed file use case, design a dedicated data exchange mechanism with short-lived tokens and least privilege.

Be cautious with:

- `file://` URLs.
- Sandboxed iframes.
- `data:` URLs and opaque origins.
- Browser extension origins.
- WebViews and embedded browsers.
- Local development origins.
- Cross-origin redirects.

Never use `Access-Control-Allow-Origin: null` for APIs returning sensitive data.

## 9. CORS and Subdomains

Two different subdomains are two different origins, even when same-site. A configuration allowing all subdomains can accidentally trust:

- Legacy staging subdomains.
- User-generated preview subdomains.
- `CNAME` records pointing to third-party services.
- Unused subdomains with lingering DNS records.
- Unverified tenant vanity domains.
- Marketing sites or blogs running a CMS vulnerable to content compromise.

Do not assume every subdomain within an organization carries the same level of trust.

If a subdomain wildcard is needed, establish ownership verification, DNS/CNAME controls, lifecycle management, and takeover risk assessment. For sensitive data, an exact origin allowlist is usually easier to govern.

## 10. Redirects and CORS

Redirects can route requests across different origins. Browsers apply CORS rules along the request/redirect chain and may block certain cases when headers or credential policies do not match.

Never use redirects as a mechanism to grant data-reading permissions. Endpoints returning sensitive data must enforce authorization before redirecting or returning a body. Do not put tokens in redirect URLs without a secure design.

Test:

- Same-origin redirects.
- Cross-origin redirects.
- Redirects to domains outside the allowlist.
- Redirects with queries containing tokens or personal information.
- Error responses after redirects.
- CORS headers on final responses and intermediate redirect steps per browser behavior.

Do not rely on the browser blocking a specific redirect as a substitute for authorization or preventing server side effects.

## 11. CORS and Caching: `Vary: Origin`

If a server returns different `Access-Control-Allow-Origin` headers depending on the request `Origin`, the response must be cached properly. `Vary: Origin` tells caches that the representation can vary by `Origin`.

Example:

~~~http
Access-Control-Allow-Origin: https://app.example.test
Vary: Origin
~~~

Without an appropriate `Vary`, a CDN or proxy could cache a response generated for one origin and serve it to another origin. As a result, a disallowed origin might receive headers permitting it to read the response.

### 11.1 Caching Sensitive Responses

`Vary: Origin` does not replace caching policy for personal data. For responses depending on user/session state:

- Use `Cache-Control: private` or `no-store` as required.
- Do not place personal responses into shared caches unless the cache key partitions safely.
- Never rely on `Origin` to distinguish users.
- Account for cookies, authorization, and tenant context.
- Verify `ETag`/`304` cannot expose stale data after permissions change.
- Test CDNs and reverse proxies across multiple origins and user contexts.

Do not assume CORS headers protect data inside a cache. A cache can serve response bytes even when browser scripts are blocked from reading a new request.

## 12. Per-Endpoint CORS Policy

Not every API needs to share the same CORS policy. Public endpoints, account endpoints, admin endpoints, and integration endpoints may require distinct policies.

Example classification:

| Endpoint | Origin Policy | Credentials | Data |
|---|---|---|---|
| Public catalog | May be broadly public if data is truly public | Not needed | Public data |
| User profile | Approved application origins | May need cookies/tokens | DTO scoped by owner and permissions |
| Admin API | Specific admin portal origin | Per auth design | Admin fields per permissions |
| Partner API | Approved partner origins | Usually uses separate auth | DTO restricted per contract |
| Export/download | May not need browser CORS if same-origin or via signed URL | Per download mechanism | Permission-checked file |

If an API does not need to be called from another browser origin, do not grant it CORS permissions. CORS is not a feature that must be enabled on every endpoint.

## 13. Secure Middleware Configuration

CORS configuration should be centralized, easy to review, and tested. Avoid writing multiple disparate middleware layers with out-of-sync allowlists.

Express-style example:

~~~ts
const allowedOrigins = new Set([
  "https://app.example.test",
  "https://partner.example.test"
]);

function corsForApi(req, res, next) {
  const origin = req.headers.origin;

  if (origin && allowedOrigins.has(origin)) {
    res.setHeader("Access-Control-Allow-Origin", origin);
    res.setHeader("Vary", "Origin");
    res.setHeader("Access-Control-Allow-Credentials", "true");
    res.setHeader(
      "Access-Control-Allow-Methods",
      "GET, POST, PATCH"
    );
    res.setHeader(
      "Access-Control-Allow-Headers",
      "Authorization, Content-Type, X-Request-Id"
    );
    res.setHeader(
      "Access-Control-Expose-Headers",
      "X-Request-Id"
    );
  }

  if (req.method === "OPTIONS") {
    return res.status(204).end();
  }

  next();
}
~~~

This example only illustrates structure. In production:

- Validate `Origin` using a parser and exact allowlist.
- Handle `OPTIONS` according to the routes/methods actually supported.
- Do not return overly broad `Allow-Methods`/`Allow-Headers`.
- Do not enable credentials if the endpoint does not need them.
- Do not let an `OPTIONS` handler inadvertently permit actual requests.
- Ensure responses for disallowed origins contain no CORS permissions.
- Consider adding `Vary: Origin` even on non-matching requests if cache behavior depends on request origin.
- Verify middleware ordering and error handlers.

Use a maintained CORS library if the framework provides a suitable option, while still reviewing the configuration. A library cannot determine on its own which origins are trusted or which fields are sensitive.

## 14. Authentication, Tokens, and CORS

Some SPAs use bearer tokens in the `Authorization` header; some applications use cookie sessions. The two models differ:

- Bearer tokens must be stored and explicitly sent by the client; if stolen, an attacker can use them outside the browser.
- Cookies are automatically sent by the browser per cookie policy, making CSRF a concern.
- CORS does not protect tokens stored in `localStorage` against XSS.
- CORS does not stop a non-browser client from sending a valid token.
- `Allow-Headers: Authorization` only lets the browser send that header; it does not verify the token.
- `Allow-Credentials` pertains to browser credentials mode and does not authenticate users itself.

Never pass tokens or secrets in query strings just to avoid preflight. URLs can appear in browser history, logs, analytics, and `Referer` headers.

## 15. Do Not Trust `Origin` in Place of Client Identity

`Origin` is information sent by browsers in certain request contexts. Server-to-server clients may omit `Origin` or forge it. Desktop/mobile applications are not necessarily bound by the same-origin policy like browsers.

Therefore:

- Never use `Origin` to identify a user.
- Never use `Referer` as a credential.
- Never authorize resource access based on the domain calling the API.
- Never skip authentication because the origin is on the allowlist.
- Never skip authorization because preflight succeeded.
- Never treat a CORS failure as proof that a request was not processed.

An origin allowlist is a browser read-access policy, not client identity.

## 16. Testing CORS and Sensitive Data

Testing must verify both headers and response payloads. Watching browser console errors alone is insufficient.

### 16.1 Origin Matrix

| Request Origin | With Credentials | Expected Result |
|---|---|---|
| Approved application origin | No | CORS allowed if endpoint supports it |
| Approved application origin | Yes | Allowed only if endpoint requires credentials and matches explicit policy |
| Approved partner origin | Yes/no per contract | Reads only granted DTO |
| Origin outside allowlist | No | No ACAO granting read access |
| Origin outside allowlist | Yes | No ACAO/credentials permission |
| `null` origin | Any | Rejected unless separately evaluated use case exists |
| Spoofed origin with domain-like suffix | Any | Rejected |
| Unapproved preview subdomain | Any | Rejected |

### 16.2 Preflight Checks

- `OPTIONS` with an allowed method.
- `OPTIONS` with a disallowed method.
- Request headers within allowlist.
- Request headers outside allowlist.
- Valid and invalid origins.
- Preflight cache expiration.
- Appropriate credentials mode.
- Server returns accurate status and CORS headers.

Do not test preflight alone. Send the actual request and confirm the server still enforces authentication/authorization.

### 16.3 Inspecting Response Body and Headers

Use a sentinel secret in test fixtures, such as `INTERNAL_SENTINEL_7F3A`, and confirm:

- Untrusted origins receive no CORS response permitting reads.
- Approved origins receive only fields defined in the DTO.
- No password hashes, reset tokens, or internal notes are present.
- Response headers do not expose internal paths or internal IDs.
- `Access-Control-Expose-Headers` lists only necessary headers.
- Error responses also obey policy.
- Redirects and downloads do not leak tokens.
- Caches do not serve responses belonging to other users/origins.

### 16.4 Non-Browser and Browser Testing

HTTP clients like `curl` can inspect response headers and bodies but do not enforce the browser's same-origin policy. Therefore, two kinds of tests are needed:

- API integration tests to verify server authentication, authorization, response DTOs, and headers.
- Browser automation tests to verify JavaScript on allowed or disallowed origins can or cannot read responses according to policy.

Do not conclude an API is secure merely because `curl` receives a response or the browser console logs a CORS error. Verify side effects, payloads, and permissions on the server.

## 17. Common Implementation Mistakes

- **Reflecting all `Origin` values:** attacker websites can be granted permission to read responses.
- **Using wildcards for sensitive data:** opens broad read access and is invalid for credentialed CORS.
- **Enabling credentials globally:** cookie-authenticated responses may be exposed to unintended origins.
- **Using CORS instead of authentication:** non-browser clients can still call the API.
- **Using CORS instead of CSRF protection:** requests with side effects can still be sent.
- **Assuming preflight success grants permission:** actual requests still need authorization.
- **Allowing all subdomains:** staging or tenant subdomains may be untrusted.
- **Using `endsWith` or `contains`:** can accept spoofed hostnames.
- **Allowing `Origin: null`:** grants access to unevaluated opaque origins.
- **Exposing all response headers:** can leak internal metadata.
- **Forgetting `Vary: Origin`:** caches can serve CORS headers for the wrong origin.
- **Testing only with `curl`:** fails to verify browser enforcement.
- **Checking only CORS console errors:** fails to confirm the server did not execute side effects.
- **Using a shared response DTO across all origins:** valid origins may still receive excessive data.
- **Allowing test origins to read production data:** opens data leak paths from preview/staging.

## 18. Pre-Release Checklist

- [ ] Origins are parsed and compared strictly by scheme, host, and port.
- [ ] Allowlist contains only origins approved for specific use cases.
- [ ] No arbitrary `Origin` reflection.
- [ ] No suffix matching or loose hostname regexes.
- [ ] No wildcards for sensitive responses.
- [ ] Credentials are enabled only on endpoints that need them and with specific origins.
- [ ] `Origin: null` is rejected unless part of an evaluated dedicated use case.
- [ ] `Allow-Methods` and `Allow-Headers` contain only required values.
- [ ] Preflight is never treated as authentication or authorization.
- [ ] Actual requests always verify identity, permissions, and tenant scope.
- [ ] CSRF protection is enforced for operations using cookie credentials.
- [ ] Response DTOs use allowlists and field-level authorization.
- [ ] Entities or secrets are never serialized into responses expecting CORS to protect them.
- [ ] Sensitive response headers are never exposed arbitrarily.
- [ ] `Vary: Origin` and `Cache-Control` match caching behavior.
- [ ] CDNs/proxies are tested across multiple origins, users, and credential contexts.
- [ ] Redirects, errors, GraphQL, downloads, and auxiliary responses follow policy.
- [ ] Development/staging/preview origins lack unauthorized access to production.
- [ ] Both API integration tests and browser automation tests exist.
- [ ] Sentinel tests confirm sensitive fields never appear.
- [ ] CORS configuration is reviewed and audited whenever the allowlist changes.

## Conclusion

Avoid returning sensitive data to untrusted origins by combining exact CORS allowlists with authentication, authorization, and response filtering. CORS only governs which browser scripts can read responses; it does not block all requests, authenticate callers, or replace CSRF protection. Never reflect `Origin` arbitrarily, never use wildcards for sensitive data, and enable credentials only for specific origins with a genuine need. Filter fields prior to serialization, restrict exposed response headers, configure `Vary`/caching properly, and test both browsers and APIs. Even an origin permitted to read responses should only ever receive data the caller is authorized to view.
