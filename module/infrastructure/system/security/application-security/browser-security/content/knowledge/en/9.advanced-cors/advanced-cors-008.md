# Designing a CORS Allowlist

> **Chapter:** Advanced CORS  
> **Module:** Application Security — Browser Security (`SECURITY_APPLICATION_SECURITY_BROWSER_SECURITY`)

A sound CORS allowlist must answer the question: **which origins genuinely need JavaScript to read responses from this API?** The answer must be precise down to scheme, host, and port; have a clear owner, environment, and purpose; and be enforced consistently across the application, gateway, and caches. A list of root domains or a convenient wildcard often conceals different trust boundaries.

Allowlist design is the problem of managing response read permissions in the browser. It does not authenticate users, grant resource access permissions, or replace CSRF protection. The server must still verify identity, per-resource permissions, and business rules on every request.

## 1. Learning Objectives

After this lesson, you can:

1. Define valid origins by the tuple `scheme + host + port`.
2. Design an exact-match allowlist separated by environment and endpoint category.
3. Handle dynamic tenant origin needs without arbitrarily reflecting the `Origin` header.
4. Select minimal credentials, method, request-header, and response-header policies.
5. Coordinate CORS with cookies, CSRF, subdomains, reverse proxies, and caching.
6. Write positive and negative tests for the allowlist, preflight, and error responses.
7. Establish processes to add, review, revoke, and monitor permitted origins.

## 2. Starting from the Origin Boundary

An origin is the tuple:

```text
scheme + host + port
```

For example, the following values are distinct origins:

| Origin | Reason |
| --- | --- |
| `https://app.example.com` | Primary application origin |
| `http://app.example.com` | Different scheme |
| `https://app.example.com:8443` | Different port |
| `https://admin.example.com` | Different host |
| `https://app.example.net` | Different host and registrable domain |

Paths are not part of an origin. `https://app.example.com/dashboard` and `https://app.example.com/settings` share the same origin. Therefore, a CORS allowlist cannot distinguish two applications solely by path if they share an origin. If two applications have different trust levels, consider deploying them on separate origins.

The `Origin` request header is sent by browsers as a serialized origin, for example:

```http
Origin: https://app.example.com
```

It contains no path, query, or fragment. Some opaque-origin contexts are represented as `Origin: null`; this value should not be permitted by default.

## 3. Allowlist Design Principles

A reviewable and maintainable allowlist should follow these principles:

1. **Exact match:** compare the full origin, not substrings or ambiguous domain suffixes.
2. **Least privilege:** add only origins needed by specific endpoints and user flows.
3. **Environment separation:** production, staging, preview, and local development have separate configurations.
4. **Trust by ownership:** permit only origins controlled by the organization with an accountable owner.
5. **Intentional credentials:** enable only when cookies or HTTP credentials are needed; never combine arbitrarily with wildcards.
6. **Never rely on CORS to protect APIs:** authentication, authorization, and CSRF defenses must be independent.
7. **Revocable:** origins need review dates, owners, and a removal process when no longer in use.
8. **Test on the real path:** verify responses through the app, proxy, CDN, and browser.

## 4. Building the List from Real Needs

Do not start with the question "which domains could we allow?" Map out the clients that actually need to read responses:

| Client | Production Origin | Needs Cookies? | APIs to Read | Owner |
| --- | --- | --- | --- | --- |
| Web app | `https://app.example.com` | Yes, session cookie | Profile, orders | Web Team |
| Admin portal | `https://admin.example.com` | Yes, separate session cookie | Admin API | Platform Team |
| Public docs | `https://docs.example.com` | No | Public docs API | Docs Team |
| Local development | `http://localhost:5173` | Only in dev environment | Dev API | Dev Team |

This table reveals that not all clients need the same permissions. Public docs may only need to read a public dataset with `Access-Control-Allow-Origin: *` and no credentials. Web app and admin portal may need exact origins with credentials. Local development should never be automatically included in the production allowlist.

Define allowlists per **API group or policy** instead of applying one broad list across every endpoint. For instance, public APIs, account APIs, and administrative APIs can have different CORS requirements.

## 5. Exact-Match and Origin Normalization

Do not use loose checks such as:

```js
// Wrong: can accept evil-example.com
origin.endsWith("example.com");

// Wrong: can accept example.com.attacker.test
origin.includes("example.com");
```

A safer approach is to configure normalized serialized origins and compare them strictly:

```js
const allowedOrigins = new Set([
  "https://app.example.com",
  "https://admin.example.com",
]);

function isAllowedOrigin(origin) {
  if (typeof origin !== "string" || origin === "null") {
    return false;
  }

  try {
    const parsed = new URL(origin);

    // Origin header must be a serialized origin, not a URL with a path.
    if (parsed.origin !== origin) return false;

    return allowedOrigins.has(parsed.origin);
  } catch {
    return false;
  }
}
```

In configuration, store origins in the canonical form browsers use: lowercase scheme and hostname, canonicalized IDN, and default ports omitted. Never hand-roll canonicalization with regexes. Exact-match also rejects malformed values, URLs containing paths, and values outside the allowlist.

If the system must accept varied admin inputs, normalize and validate **at configuration time**, then store the canonical serialized origin. At request time, compare against the normalized value; do not parse and infer permissions dynamically from arbitrary strings.

## 6. Do Not Allow All Subdomains by Default

A rule like "any host ending in `.example.com` is trusted" is safe only if the entire namespace is governed at the same trust level. In practice, subdomains may be managed by other teams, point to SaaS services, host user-uploaded content, or sit forgotten after decommissioning.

For example:

```text
https://app.example.com       → organization-controlled web app
https://support.example.com   → vendor support service
https://uploads.example.com   → user-uploaded content
https://old.example.com       → unmaintained legacy application
```

Hosts can be same-site yet different origins. Allowing all subdomains can grant response-reading permission to an origin with a lower trust level.

If wildcard subdomains are truly necessary, ensure at a minimum:

- Centralized provisioning and decommissioning processes for subdomains.
- No subdomains pointing to third-party services outside the organization's ownership control.
- Controls on tenants and user content preventing arbitrary script execution on trusted origins.
- Monitoring of DNS/CNAME records, certificates, and service status.
- Periodic reviews of active hosts and current owners.

Even with these controls in place, an exact allowlist is usually easier to audit.

## 7. Separating Environments and Preview Deployments

Do not share one allowlist across every environment:

```text
Production:
  https://app.example.com
  https://admin.example.com

Staging:
  https://staging-app.example.net
  https://staging-admin.example.net

Development:
  http://localhost:5173
```

These are illustrative examples only. Actual domain names and ports must come from your deployment systems. Key rules:

- Localhost must be enabled only in development environments where needed.
- Never include shared hosting preview origins in a production allowlist if external parties can spin up previews or take over projects.
- If preview testing is needed, provision dedicated origins per environment/team with expiration and revocation.
- Do not automatically accept every subdomain of a staging domain simply because the domain belongs to the company.
- Avoid HTTP in production; accept only HTTPS origins per application security requirements.

Origin validation checks full scheme, host, and port. `http://localhost:5173` and `https://localhost:5173` are two distinct origins; `http://localhost:5173` also differs from `http://localhost:3000`.

## 8. Credentials: Separating Public Policy from Session Policy

A public API that does not need cookies can use:

```http
Access-Control-Allow-Origin: *
```

without enabling `Access-Control-Allow-Credentials`. This is a reasonable choice if data is genuinely public and responses are not user-specific.

An API using session cookies normally needs a specific origin:

```http
Access-Control-Allow-Origin: https://app.example.com
Access-Control-Allow-Credentials: true
Vary: Origin
```

The frontend must instruct Fetch to send credentials:

```js
fetch("https://api.example.com/account", {
  credentials: "include",
});
```

For credentialed responses:

- `Access-Control-Allow-Origin` must be an accepted specific origin; never `*`.
- `Access-Control-Allow-Credentials` must be the exact value `true`.
- Cookies must still satisfy `Domain`/host-only scope, `Path`, `Secure`, `SameSite`, and browser policies.
- CORS does not replace CSRF tokens or request-origin checks.

Do not enable credentials across the entire API just because a few endpoints require sessions. If a framework/middleware only supports global policies, consider splitting routes or creating separate policies to narrow scope.

## 9. Designing Methods and Headers per Endpoint

Preflight checks non-safelisted methods and request headers. Expose only the values the client actually needs:

```http
Access-Control-Allow-Methods: GET, POST, PATCH
Access-Control-Allow-Headers: Content-Type, Authorization, X-CSRF-Token
```

There is no need to allow `DELETE`, `PUT`, or custom headers if the client does not use them. However, remember **`Allow-Methods` is not authorization**: clients can call APIs with other tools, and the server must enforce permissions on the actual method.

If the frontend needs to read non-safelisted response headers:

```http
Access-Control-Expose-Headers: X-Request-Id, Content-Disposition
```

Keep the distinction clear:

| Header | Applied Direction | Purpose |
| --- | --- | --- |
| `Access-Control-Allow-Headers` | Request | Allows the client to send non-safelisted headers after preflight |
| `Access-Control-Expose-Headers` | Response | Allows JavaScript to read additional response headers |

Do not expose response headers containing internal details or secrets if the frontend does not need to read them.

## 10. Handling Dynamic Origins and Multi-Tenant Setups

Some products let customers configure custom domains, such as:

```text
https://portal.customer-a.test
https://portal.customer-b.test
```

A small static allowlist cannot work if tenants change continuously. Yet the solution is not reflecting every origin. A **controlled origin registry** is needed.

A sound workflow:

1. The tenant registers a custom origin in an authenticated admin UI.
2. The system verifies domain control via DNS TXT, HTTP challenge, or an equivalent verification flow.
3. Store the normalized serialized origin, owning tenant, verification status, and verification timestamp.
4. Activate the origin only after verification completes and the domain is not in a revoked state.
5. On incoming requests, look up the **exact origin** in the registry and verify tenant status.
6. When the tenant stops using or loses control of the domain, revoke the origin and invalidate related caches.

Pseudocode example:

```js
async function findAllowedTenantOrigin(origin) {
  if (typeof origin !== "string" || origin === "null") return null;

  let parsed;
  try {
    parsed = new URL(origin);
  } catch {
    return null;
  }

  if (parsed.origin !== origin || parsed.protocol !== "https:") {
    return null;
  }

  return tenantOriginRegistry.findOne({
    serializedOrigin: parsed.origin,
    verified: true,
    active: true,
  });
}
```

This snippet illustrates looking up a verified record; real systems must handle tenant permissions, domain status, caching, race conditions, and registry failures. **One-time domain verification does not mean control can never change**: monitor expiration, DNS changes, and revocations.

Never use `Origin` to determine the data tenant in place of session/token authentication. `Origin` can help select browser response-reading permissions; the request's tenant and user must still be determined by server-side authentication.

## 11. `Vary: Origin` and Cache Design

When the server returns a request-specific origin, the response varies by `Origin`. Add:

```http
Vary: Origin
```

This helps HTTP caches distinguish responses based on the `Origin` request header. When using dynamic origins, caching proxies/CDNs must preserve `Vary` and matching cache keys.

For session-personalized responses, CORS does not determine whether a response may be publicly cached. Use a separate cache policy, for example:

```http
Cache-Control: private, no-store
Vary: Origin
```

Choose `private` or `no-store` based on data and UX requirements. `Vary: Origin` does not separate users; it does not replace safe session cache keys. Avoid caching account responses on shared CDNs keyed solely by URL.

Preflights also have a separate browser-managed cache controlled via `Access-Control-Max-Age`. When revoking an origin's permissions, do not assume updating the allowlist immediately stops every request: cached preflight results may remain valid for some duration. The actual response still needs matching CORS headers, and the server must continue enforcing authorization. Revoking operational permissions must happen on the server rather than waiting for preflight caches to expire.

If infrastructure also caches `OPTIONS` responses in an HTTP cache or CDN, verify cache keys for `Origin`, `Access-Control-Request-Method`, and `Access-Control-Request-Headers` (typically reflected via corresponding `Vary` headers), or disable shared caching for preflights. `Access-Control-Max-Age` governs the browser's CORS-preflight cache; it does not configure proxy/CDN caching.

## 12. Allowlist-Based CORS Middleware Example

The example below illustrates middleware for an API using credentials with two permitted production origins. It must be adapted to your framework, router, and endpoint requirements:

```js
const allowedOrigins = new Set([
  "https://app.example.com",
  "https://admin.example.com",
]);

const allowedMethods = "GET, POST, PATCH";
const allowedHeaders = "Content-Type, Authorization, X-CSRF-Token";

function isAllowedOrigin(origin) {
  if (typeof origin !== "string" || origin === "null") return false;

  try {
    const parsed = new URL(origin);
    return parsed.origin === origin && allowedOrigins.has(parsed.origin);
  } catch {
    return false;
  }
}

function corsMiddleware(req, res, next) {
  const origin = req.headers.origin;
  const allowed = isAllowedOrigin(origin);

  // Response policy varies by Origin.
  res.vary("Origin");

  if (allowed) {
    res.setHeader("Access-Control-Allow-Origin", origin);
    res.setHeader("Access-Control-Allow-Credentials", "true");
  }

  const isPreflight =
    req.method === "OPTIONS" &&
    Boolean(req.headers["access-control-request-method"]);

  if (isPreflight) {
    if (!allowed) return res.sendStatus(403);

    res.setHeader("Access-Control-Allow-Methods", allowedMethods);
    res.setHeader("Access-Control-Allow-Headers", allowedHeaders);
    res.setHeader("Access-Control-Max-Age", "300");
    return res.sendStatus(204);
  }

  next();
}
```

Additional considerations for production deployment:

- Middleware must run before branches returning early responses if the frontend needs to read `401`, `403`, `404`, or `500` errors.
- Do not require session cookies to answer preflight; `OPTIONS` requests must be forwarded properly by routers/proxies.
- Enable `Access-Control-Allow-Credentials` only for routes requiring credentials; this example intentionally depicts a policy for a login-session API group.
- If the origin is invalid, omit `Access-Control-Allow-Origin`. Whether the server returns an error or continues processing the request is a route/server decision; CORS is not authorization.
- If permitting dynamic origins, query a verified registry instead of a static `Set`, with timeouts, cache invalidation, and fail-closed behavior on registry errors.
- Avoid having both a reverse proxy and the application add ACAO, resulting in duplicate header values.

## 13. Distinguishing CORS Policy from API Protection

A secure API requires multiple independent decisions:

```mermaid
flowchart TD
    A["HTTP request to API"] --> B["Server authenticates session/token"]
    B --> C{"Valid identity?"}
    C -->|"No"| X["401 Unauthorized"]
    C -->|"Yes"| D["Check CSRF if using cookies"]
    D --> E{"Valid request?"}
    E -->|"No"| Y["403 / reject"]
    E -->|"Yes"| F["Check resource permissions"]
    F --> G{"Allowed?"}
    G -->|"No"| Z["403 / 404"]
    G -->|"Yes"| H["Execute business logic"]
    H --> I["Build response"]
    I --> J["Add CORS headers if origin is permitted to read"]
```

The server must never skip authentication or authorization because an origin is in the allowlist. Conversely, a request from an origin without CORS permission can still reach the server; if the request is authenticated and authorized, the server must handle it per API policy. CORS decides whether the browser shares the response with JavaScript, not whether the server executes business logic.

For cookie-authenticated APIs, evaluate CSRF separately. Controls can include CSRF tokens, `Origin`/`Referer` checks, Fetch Metadata, and `SameSite` cookies. An `Origin` in a CORS allowlist is not a user identity, and same-site requests from cross-origin subdomains may still require CSRF checks.

## 14. Testing the Allowlist: Positive and Negative Matrix

A test suite should prove both permitted origins and origins that must be rejected.

| `Origin` Value | Expected if Only `https://app.example.com` Is Allowlisted |
| --- | --- |
| `https://app.example.com` | Allowed |
| `http://app.example.com` | Rejected — wrong scheme |
| `https://app.example.com:8443` | Rejected — wrong port |
| `https://admin.example.com` | Rejected — undeclared host |
| `https://evil-example.com` | Rejected — spoofed hostname |
| `https://app.example.com.attacker.test` | Rejected — spoofed suffix |
| `null` | Rejected by default |
| Missing header | Omit ACAO; do not treat as authentication failure |

Simple unit test example:

```js
const cases = [
  ["https://app.example.com", true],
  ["http://app.example.com", false],
  ["https://app.example.com:8443", false],
  ["https://admin.example.com", false],
  ["https://evil-example.com", false],
  ["https://app.example.com.attacker.test", false],
  ["null", false],
  [undefined, false],
];

for (const [origin, expected] of cases) {
  if (isAllowedOrigin(origin) !== expected) {
    throw new Error(`Unexpected allowlist result for ${origin}`);
  }
}
```

Beyond unit tests, run integration tests inspecting actual response headers through servers and proxies. Unit tests verify allowlist logic; they do not prove CDNs, middleware, cookies, and browsers operate properly.

## 15. Hands-On Verification in a Lab Environment

Use only test domains and test accounts you control. Never use these tests to probe or read data on external systems.

### Test A — Verifying Exact Origin

1. Configure a lab API to allow only `https://app.lab.example.test`.
2. Send requests sequentially from the allowed origin, another subdomain, a different scheme, and a different port.
3. Observe `Access-Control-Allow-Origin` in responses and whether JavaScript can read the response.

**Expected:** Only the exact origin receives ACAO. Other origins may still send certain requests, yet the browser prevents JavaScript from reading responses without CORS permission.

### Test B — Testing Origin Revocation

1. Add a test origin to the allowlist and confirm requests can read responses.
2. Remove the origin from the allowlist.
3. Re-test after clearing the preflight cache and also while the cache is still valid.

**Expected:** New responses no longer grant read access to the revoked origin. Even if the browser retains a cached preflight result, the server still checks authorization and the actual response still needs a valid ACAO. Revoking business permissions must happen immediately on the server.

### Test C — Dynamic Tenant Origin

Create two lab tenants with verified custom domains and one unverified domain. Have the registry return active/verified status. Call the API from the three corresponding origins.

**Expected:** Only origins that are verified, active, and bound to the policy receive ACAO. Unverified or revoked domains are rejected. Do not use wildcards instead of a registry.

### Test D — Caching and Personalized Responses

Call the same endpoint from two valid origins, inspecting `Vary: Origin`, `Cache-Control`, and proxy/CDN caches. Use two test accounts to verify responses are not shared across sessions.

**Expected:** Caches distinguish origins when ACAO varies and do not leak personal responses between users. `Vary: Origin` does not replace session-aware cache policies.

### Test E — CORS Does Not Grant API Permissions

From a valid origin, call a lab endpoint as user A to read user B's resource. Then call the same API with a standalone HTTP client without `Origin`.

**Expected:** The server rejects unauthorized access based on resource permissions, regardless of whether the origin is allowlisted or the request carries CORS headers.

## 16. Operating the Allowlist Across the Product Lifecycle

Allowlists evolve alongside the product. Manage them as owned security configuration:

- **Request:** The requester specifies the full origin, endpoints, reason for reading responses, credential needs, and environment.
- **Verify:** Confirm the domain is under organizational control, TLS is active, the app has commensurate security controls, and external users cannot deploy arbitrary content there.
- **Approve:** API/security owners review data impact, CSRF, subdomains, cookies, and caching.
- **Deploy:** Apply config changes via version control/config management; avoid untracked manual edits.
- **Test:** Run positive/negative matrices, preflights, credentialed responses, and integration tests through the gateway.
- **Monitor:** Log disallowed origins, preflight failures, and config changes; never log tokens, cookies, or personal data.
- **Review:** Periodically confirm each origin remains active, owned, and necessary.
- **Revoke:** Remove the origin from the allowlist/registry, refresh config caches, check CDNs, and record the revocation time.

Avoid logging full sensitive header values if there is risk of capturing unnecessary data. Origins are typically not secrets, yet logs should remain bounded, structured, and free of private request/response details.

## 17. Pre-Release Review Checklist

- [ ] Every origin in the list has a clear business justification and owner.
- [ ] Compares exact serialized origins, including scheme, host, and port.
- [ ] Does not reflect arbitrary `Origin` values; rejects `null` by default.
- [ ] Does not use unbounded substring/suffix matching.
- [ ] Does not trust all subdomains unless the namespace has uniform governance.
- [ ] Production, staging, preview, and development have separate policies.
- [ ] Enables credentials only on endpoints that genuinely need them; never combines ACAO `*` with credentials.
- [ ] Methods, request headers, and exposed response headers are scoped tightly to actual needs.
- [ ] `Vary: Origin` is preserved through proxies/CDNs when responses depend on `Origin`.
- [ ] Personal responses have appropriate cache policies rather than relying solely on `Vary`.
- [ ] Preflights and error responses have been tested on the real path.
- [ ] Tenant origins are verified, tenant-bound, stateful, and revocable.
- [ ] Authentication, authorization, and CSRF protection operate independently of CORS.
- [ ] Negative tests and origin review/revocation procedures are in place.

## 18. Self-Check Questions

1. Why should an allowlist compare scheme, host, and port instead of just the root domain?
2. Which unintended origins could `endsWith("example.com")` accept?
3. When might wildcard subdomains be acceptable, and what risks must be managed?
4. Why should local development and preview deployments not appear automatically in the production allowlist?
5. How should a multi-tenant SaaS with custom domains verify and store origins?
6. Does `Vary: Origin` solve session-scoped response caching?
7. When an origin has been revoked but the preflight cache has not expired, which layer must still block unauthorized actions?
8. Why does an allowlisted origin not mean the user is authorized to read an API resource?

## 19. Takeaways

Designing a CORS allowlist starts with the clients that genuinely need to read responses and the trust boundaries of each origin. Prioritize **exact matching, least privilege, environment isolation, ownership management, credential control, proper caching, and revocation workflows**. Dynamic tenant origins must be verified and governed as a registry, never echoed arbitrarily from request headers.

CORS only controls whether the browser shares responses with JavaScript. **The server must still authenticate, authorize per resource, protect against CSRF, and validate business logic for every request.** A sound allowlist narrows integration surface; it does not turn an origin into user identity or API authorization.
