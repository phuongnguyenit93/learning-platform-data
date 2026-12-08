# CORS Misconfiguration

> **Chapter:** CORS  
> **Module:** Application Security — Browser Security (`SECURITY_APPLICATION_SECURITY_BROWSER_SECURITY`)

CORS allows a server to specify which origins are permitted to read cross-origin responses from JavaScript in a browser. When misconfigured, an untrusted website can be granted browser permission to read data from an application's API, including data tied to a victim's logged-in session under certain conditions. This is a **browser-mediated data exposure** risk that commonly arises when a server reflects `Origin` without validation, allows `null`, trusts all subdomains, or miscombines CORS with credentials.

Evaluating CORS requires separating **permission to read responses in the browser** from **permission to perform operations on the server**. CORS is not an authentication, authorization, or anti-CSRF mechanism. This lesson focuses on identifying misconfigurations, understanding exploitation preconditions, verifying safely in a lab, and designing secure allowlists.

## 1. Learning Objectives

After completing this lesson, you will be able to:

1. Identify common CORS flaws: arbitrary origin reflection, wildcard with credentials, allowing `null`, loose domain checks, and trusting all subdomains.
2. Explain the preconditions required for a misconfiguration to lead to reading sensitive data via cross-origin JavaScript.
3. Distinguish genuinely dangerous misconfigurations from configurations that are merely broad without exposing protected data.
4. Inspect `Access-Control-Allow-Origin`, `Access-Control-Allow-Credentials`, preflight, and `Vary: Origin`.
5. Build exact allowlists, control caching, and minimize the scope of trust.
6. Verify findings in a lab environment without accessing real users' data.

## 2. What Is a CORS Misconfiguration?

A **CORS misconfiguration** occurs when a server grants response-reading permissions to origins that should not be trusted, or when an inconsistently deployed policy exposes data or breaks integration. Broad headers do not automatically equal a severe vulnerability; you must determine **which response can be read, what data the response contains, whether the browser sends credentials, and who controls the allowed origin**.

For instance, an API is intended to allow only the official frontend:

```http
Access-Control-Allow-Origin: https://app.example.com
Access-Control-Allow-Credentials: true
```

However, middleware copies any `Origin` value sent by the client:

```http
Origin: https://attacker.example
```

and returns:

```http
Access-Control-Allow-Origin: https://attacker.example
Access-Control-Allow-Credentials: true
```

If the victim is logged in, the browser sends cookies to the API, the response contains private data, and the browser accepts the credentials/CORS conditions, then JavaScript on `attacker.example` can read the response. The server has granted read permission to an untrusted origin.

### 2.1 Conditions for a Misconfiguration to Lead to Data Exposure

Typically, the following factors must be evaluated together:

- **Attacker origin is permitted:** the configuration reflects or allowlists an origin controlled by an attacker.
- **Readable sensitive data exists:** the endpoint returns personal data, profiles, orders, tokens, or internal information accessible to the current user.
- **Credentials or suitable access mechanism exist:** e.g., the browser sends session cookies under `credentials: "include"` and the cookies are eligible to be sent. A public API needing no credentials can be read by any website if configured with `*`, though the impact depends on the actual data.
- **The response permits JavaScript to read it:** for credentialed responses, the origin must be specific and `Access-Control-Allow-Credentials: true` must be enabled; wildcard `*` does not satisfy this condition.
- **The browser actually sends credentials:** still depends on `SameSite`, `Secure`, domain/path, top-level/frame context, and browser cookie policies.

Not every CORS mistake allows stealing logged-in data. Conversely, if a public response is non-sensitive, `Access-Control-Allow-Origin: *` may be intentional design. Demonstrate impact per endpoint and data rather than merely counting headers.

## 3. Flaw 1 — Arbitrary Origin Reflection

This is a dangerous and common misconfiguration when code tries to "let any frontend call it."

**Unsafe pattern:**

```js
function cors(req, res, next) {
  const origin = req.headers.origin;
  if (origin) {
    res.setHeader("Access-Control-Allow-Origin", origin);
    res.setHeader("Access-Control-Allow-Credentials", "true");
  }
  next();
}
```

The server does not check whether `Origin` belongs to a trusted list. Consequently, any website can send cross-origin requests and receive permission to read responses via the header reflected by the server.

### 3.1 Why Does `credentials: include` Increase Risk?

On a page controlled by an attacker, JavaScript can request the browser to send credentials:

```js
fetch("https://api.example.test/account", {
  credentials: "include",
})
  .then((response) => response.json())
  .then((data) => console.log("Lab response:", data));
```

This snippet is strictly for lab verification: it logs the response to the Console without exfiltrating data anywhere. If the API reflects the current origin and returns `Access-Control-Allow-Credentials: true`, the browser can let the script read the response when cookies/sessions are also validly sent. For real users, this can become cross-origin data exposure.

**Note:** `credentials: "include"` does not force the browser to send every cookie. Cookies remain governed by `SameSite`, `Secure`, domain/path, expiration, and third-party cookie blocking/partitioning policies. However, a same-site but cross-origin subdomain can be the source of a same-site request; never rely on `SameSite` to trust every subdomain.

### 3.2 Remediation

- Use an **exact origin allowlist** configured for the deployment environment.
- Return `Access-Control-Allow-Credentials: true` only for endpoints that genuinely require credentials and for approved origins.
- Never copy the `Origin` value into the response merely because the request included that header.
- Test both success and error responses, as well as both preflights and actual requests.

## 4. Flaw 2 — Wildcard `*` and Credentials

The header:

```http
Access-Control-Allow-Origin: *
```

permits JavaScript at any origin to read **non-credentialed** responses. It can be appropriate for public data, such as public product catalogs or non-sensitive metadata.

However, the following configuration does not grant permission to read credentialed responses:

```http
Access-Control-Allow-Origin: *
Access-Control-Allow-Credentials: true
```

When a Fetch request uses credentials mode `include`, the browser requires `Access-Control-Allow-Origin` to be a matching specific origin; `*` is invalid. `Access-Control-Allow-Credentials` must have the exact value `true`.

| Configuration | Typical CORS Outcome |
| --- | --- |
| `ACAO: *`, no credentials | Can allow any origin to read public responses |
| `ACAO: https://app.example.com`, no credentials | Only that origin may read responses |
| `ACAO: https://app.example.com` + `ACAC: true`, `include` request | Can allow the specific origin to read credentialed responses |
| `ACAO: *` + `ACAC: true`, `include` request | Browser refuses to share the response with JavaScript |

**Never conclude an API is safe solely because wildcard-plus-credentials is rejected by browsers.** The API might still expose sensitive data without login, have another endpoint returning non-credentialed responses, or have a misconfiguration on a different endpoint. Audit each endpoint and its data.

### 4.1 Wildcards in Other Headers

Wildcards in `Access-Control-Allow-Methods`, `Access-Control-Allow-Headers`, and `Access-Control-Expose-Headers` have distinct semantics under Fetch. For requests using credentials mode `include`, `*` in these headers does not function as a general wildcard; in many cases it is treated as a literal name. Explicitly configuring required methods, request headers, and response headers avoids relying on these semantic differences.

## 5. Flaw 3 — Allowing `Origin: null`

Certain browser contexts have an **opaque origin** serialized in the `Origin` header as the string `null`. Examples can include sandboxed iframe documents without `allow-same-origin`, certain `data:` URLs, and `file:` contexts.

If a server returns:

```http
Access-Control-Allow-Origin: null
Access-Control-Allow-Credentials: true
```

for sensitive responses, documents with opaque origins may be granted read access under matching credential conditions. Never treat `null` as a trusted internal origin merely because it displays no domain name.

**Unsafe check pattern:**

```js
if (origin === "null" || allowedOrigins.has(origin)) {
  res.setHeader("Access-Control-Allow-Origin", origin);
}
```

**Remediation:** reject `Origin: null` by default. Consider allowing it only when there is a specific business requirement, the exact originating context has been identified, and the risk has been evaluated. For pages needing API access, use a stable, managed HTTP(S) origin.

## 6. Flaw 4 — Loose String or Regex Origin Validation

Some applications aim to allow all subdomains of `example.com` and write a check like:

```js
// Unsafe
if (origin.endsWith("example.com")) {
  allow(origin);
}
```

This condition can also accept `https://evil-example.com`, because its hostname string ends with `example.com`. Unanchored regexes or substring checks easily introduce similar flaws.

Another example:

```js
// Unsafe: merely checks if "example.com" appears anywhere
if (origin.includes("example.com")) {
  allow(origin);
}
```

This can accept `https://example.com.attacker.test`.

### 6.1 If Subdomains Must Genuinely Be Allowed

Listing exact origins remains the best option. If business requirements mandate dynamic subdomains, parse the URL with a standard parser and verify exact hostname boundaries while constraining scheme and port:

```js
function isAllowedCompanyOrigin(origin) {
  if (!origin || origin === "null") return false;

  let url;
  try {
    url = new URL(origin);
  } catch {
    return false;
  }

  // The Origin header must represent a pure origin without path/query.
  if (url.origin !== origin) return false;
  if (url.protocol !== "https:") return false;
  if (url.port !== "") return false; // Allow default HTTPS port only

  const host = url.hostname.toLowerCase();
  return host === "example.com" || host.endsWith(".example.com");
}
```

This is still a broad policy: it trusts **every subdomain** of `example.com`, including subdomains managed by other teams, legacy services, tenants, user-uploaded content, or hosts vulnerable to takeover. Use it only when the entire subdomain namespace is governed at the same trust level with established controls. Otherwise, use an exact origin allowlist.

Do not inspect only the hostname. An origin also includes scheme and port; `http://app.example.com`, `https://app.example.com:8443`, and `https://app.example.com` are three distinct origins. URL normalization, IDN/punycode, trailing dots in hostnames, and ports must align with deployment rules; avoid writing custom regex parsers.

## 7. Flaw 5 — Trusting All Subdomains

Allowing `https://*.example.com` can seem reasonable when frontends span multiple subdomains. However, a single subdomain suffering from XSS, takeover, DNS misconfiguration, or delegation to a third-party vendor can become a trusted attack origin.

Examples on the same site:

```text
https://accounts.example.com  → Account API
https://blog.example.com      → Content CMS
https://legacy.example.com    → Legacy application
https://tenant.example.com    → Customer-managed content
```

These hosts can be **same-site yet cross-origin**. SOP/CORS distinguish origins; `SameSite` cookies typically classify them as same-site. Thus, if `blog.example.com` is compromised, an API permitting all subdomains to read credentialed responses opens an avenue for data exposure. `SameSite` is not a trust boundary between subdomains.

**Recommendations:**

- Allowlist only the specific subdomains that genuinely need API access.
- Do not use wildcards for namespaces hosting user content, tenants, or third-party services.
- Inventory DNS, CNAMEs, hosting, and deprovisioning procedures for retired subdomains.
- Scope session cookies to host-only where possible; avoid sharing `Domain=example.com` unnecessarily.
- Combine CSRF tokens/Origin validation and server-side authorization; never rely on being same-site.

## 8. Flaw 6 — Using `Origin` as Authentication Proof

`Origin` is a signal sent by browsers on many cross-origin requests. The server uses it to enforce CORS policy, but it is **not user identity** and not a credential. Non-browser HTTP clients can forge the `Origin` header; therefore `curl` or custom scripts can send any value.

Broken pattern:

```text
If Origin belongs to app.example.com
    → allow reading account data
```

Correct pattern:

```text
Authenticate session / token
    → verify user permissions for the resource and action
    → execute business logic
    → add CORS headers if the origin is allowed to read the response
```

Never skip authentication or authorization just because a request carries an allowlisted `Origin`. For state-changing requests, `Origin`/`Referer` can serve as one signal in CSRF defense, but must be designed properly for the endpoint and missing-header cases; it does not replace CSRF tokens across all architectures.

## 9. Flaw 7 — Forgetting `Vary: Origin` and Shared Caching

When a server returns dynamic origins, responses can change depending on the `Origin` request header. For example:

```http
Origin: https://app.example.com
```

receives:

```http
Access-Control-Allow-Origin: https://app.example.com
```

A request from a different origin may receive a different `Access-Control-Allow-Origin` value. Whenever a response varies by `Origin`, include:

```http
Vary: Origin
```

Without `Vary: Origin`, a reverse proxy or CDN can reuse a cached response for a different origin. This can cause browsers to unexpectedly reject responses, or enable serving responses in the wrong context when combined with unsafe cache keys and sensitive data.

**`Vary: Origin` does not replace caching policy.** For session-personalized responses, set policies such as `Cache-Control: private` or `no-store` as required. Never let CDNs cache account data under a cache key that does not distinguish users. Inspect caching at gateways/CDNs as well, not only application headers.

## 10. Flaw 8 — Inconsistent Preflight and Actual Responses

A configuration might answer `OPTIONS` properly while actual `GET`/`POST` responses omit CORS headers. In that case, the browser may send the actual request yet JavaScript still cannot read the response. Conversely, a reverse proxy or router might block `OPTIONS`, preventing preflighted requests from ever being sent.

Common errors:

- Attaching CORS middleware only to `200` responses while skipping `401`, `403`, `404`, or `500`.
- A reverse proxy intercepting `OPTIONS` before the application and returning incomplete headers.
- The server returning a redirect for preflight, or an endpoint redirecting to another host without proper CORS policies.
- `Access-Control-Allow-Methods` missing the requested method.
- `Access-Control-Allow-Headers` missing a custom request header.
- Preflight allowing the origin/method/headers while the actual response lacks a corresponding `Access-Control-Allow-Origin`.

Preflight is a mechanism checking whether certain cross-origin requests can be sent; it is not where sessions are authenticated. Servers generally must handle `OPTIONS` preflight without demanding a session cookie. When the actual request arrives, the server still authenticates and authorizes as normal.

### 10.1 Preflight Cache Is Not Data Caching

`Access-Control-Max-Age` lets browsers store preflight results in the CORS-preflight cache. Browsers may impose their own maximum caps. When tightening a policy, stale preflight results may remain active until cached entries expire, allowing actual requests to still be dispatched during that window; actual responses must still pass CORS checks. Never use long TTLs in place of permission revocation or server-side authorization.

## 11. Other Misconfigurations to Identify

| Configuration or Practice | Issue | Remediation |
| --- | --- | --- |
| `Access-Control-Allow-Origin` reflects every request | Grants read permission to untrusted origins | Exact allowlist |
| Unconditionally allowing `Origin: null` | Trusts opaque origins of unknown provenance | Disallow by default; exceptions only with reviewed requirements |
| `endsWith("example.com")` | Accepts spoofed hostnames like `evil-example.com` | Parse origin and compare bounded hostnames; prefer exact allowlists |
| Allowing all `*.example.com` | Trusts taken-over or externally managed subdomains | Allow only required hosts |
| ACAO `*` on APIs returning sensitive data | Any website can read public data via browser | Require auth/authz and restrict origins when data needs protection |
| ACAO `*` alongside ACAC `true` | Invalid for credentialed responses; causes confusion | Return a specific origin for credentials |
| Trusting `Origin` to identify users | Header does not prove identity | Authenticate and authorize independently |
| Missing `Vary: Origin` with dynamic responses | Caches may reuse responses for the wrong origin | Add `Vary` and configure proper cache keys |
| Adding CORS only to success responses | Frontend struggles to read errors, misleading diagnostics | Configure consistently across shared responses |
| Opening all methods/headers | Increases integration surface and misleads on API rights | Open only what is needed; server still enforces methods and permissions |
| Enabling credentials on every API | Increases session-data exposure risk if origin policy fails | Enable only on endpoints requiring them and approved origins |

## 12. Designing a Secure Allowlist

For most applications, an **exact origin allowlist** is the easiest option to audit. Example:

```js
const allowedOrigins = new Set([
  "https://app.example.com",
  "https://admin.example.com",
]);

function isAllowedOrigin(value) {
  if (!value || value === "null") return false;

  try {
    const parsed = new URL(value);
    // Accept only normalized Origin values without path/query.
    if (parsed.origin !== value) return false;
    return allowedOrigins.has(parsed.origin);
  } catch {
    return false;
  }
}

function applyCors(req, res, next) {
  const origin = req.headers.origin;
  const allowed = isAllowedOrigin(origin);

  // Response varies by Origin.
  res.vary("Origin");

  if (allowed) {
    res.setHeader("Access-Control-Allow-Origin", origin);
    res.setHeader("Access-Control-Allow-Credentials", "true");
  }

  if (req.method === "OPTIONS" &&
      req.headers["access-control-request-method"]) {
    if (!allowed) return res.sendStatus(403);

    res.setHeader("Access-Control-Allow-Methods", "GET, POST, PATCH");
    res.setHeader(
      "Access-Control-Allow-Headers",
      "Content-Type, Authorization, X-CSRF-Token"
    );
    res.setHeader("Access-Control-Max-Age", "300");
    return res.sendStatus(204);
  }

  next();
}
```

This is an illustrative example that must be adapted to your real framework, router, gateway, and endpoints. Do not enable credentials by default if an API does not need cookies/HTTP credentials. If an endpoint is public and has no private data, consider `Access-Control-Allow-Origin: *` without credentials. If an API holds personal data, the allowlist only governs browser read access; the server must still authenticate and authorize.

### 12.1 Implementation Verification Checklist

- Configure origins per environment; keep localhost, staging, and preview deployments out of the production allowlist unless justified.
- Compare full scheme, host, and port; never compare only the root domain.
- Never accept `null` origins by default.
- Never use regexes/substrings instead of a URL parser and hostname boundaries.
- Never return multiple comma-separated origins in `Access-Control-Allow-Origin`; a response must contain one specific origin or `*` when appropriate.
- Avoid emitting multiple `Access-Control-Allow-Origin` headers from both the app and a proxy; duplicate headers can be rejected by browsers as invalid.
- Add `Vary: Origin` when responses depend on origin; verify whether CDNs honor `Vary`.
- Use appropriate `Cache-Control` for personal and session data.
- Permit only needed methods/headers; do not confuse CORS method allowlists with business permissions.
- Test error responses, preflights, redirects, and endpoints behind gateways.

## 13. Process for Evaluating a CORS Finding

When discovering wildcard ACAO or origin reflection, gather evidence to determine impact:

1. **Identify the endpoint:** what data does the response contain, does it require login, and does it hold personal data or secrets?
2. **Identify the source origin:** send a request with a test origin you control; observe whether the server reflects or accepts it.
3. **Check credentials:** does the request use `credentials: "include"`? Does the browser actually send cookies? Are cookies blocked by `SameSite`/third-party policies?
4. **Check the response:** is there exactly one `Access-Control-Allow-Origin` matching the test origin? Is `Access-Control-Allow-Credentials: true` present when required?
5. **Check readability:** can JavaScript on the test page actually read the status/body? The Network panel alone does not prove JavaScript was granted read access.
6. **Check authorization:** call the endpoint with an unprivileged session or another lab user; does the server return out-of-scope data?
7. **Check caching:** test different origins and confirm `Vary: Origin`, cache keys, and `Cache-Control`.
8. **Assess scope:** locate related endpoints sharing the same middleware, especially account, profile, billing, export, admin, and multi-tenant APIs.

A solid finding report must state **preconditions, readable data, user roles, cookie/browser requirements, affected endpoints, and lab reproduction evidence**. `Access-Control-Allow-Origin: *` alone is insufficient to claim session hijacking or account-data theft.

## 14. Lab Verification Practice

Perform only on applications and test accounts you manage. Use dummy data; never run proofs of concept on external websites or other people's login sessions.

### Test A — Origin Reflection

Create a lab API returning dummy data:

```json
{"user":"demo-user","plan":"test"}
```

Configure the API to reflect `Origin` and return `Access-Control-Allow-Credentials: true`. Open a lab frontend on a different origin and call:

```js
fetch("https://api.lab.example.test/profile", {
  credentials: "include",
})
  .then((response) => response.text())
  .then((body) => console.log("Readable response in lab:", body));
```

Test an allowed lab origin and a disallowed lab origin. Then replace the reflection middleware with an exact allowlist.

**Expected:** With unvalidated reflection, the browser can let the test page read credentialed responses when cookies are sent. After applying the allowlist, unlisted origins cannot read the response. Record request/response headers and cookie states to prove the preconditions.

### Test B — Wildcard and Credentials

Test sequentially:

```http
Access-Control-Allow-Origin: *
```

and:

```http
Access-Control-Allow-Origin: *
Access-Control-Allow-Credentials: true
```

Call the API with `credentials: "omit"`, then `credentials: "include"`.

**Expected:** Wildcard can allow reading non-credentialed responses. With credentials mode `include`, the browser refuses to share the response when ACAO is `*`. Replace with a specific origin to verify the credentialed response flow.

### Test C — Testing `null` and Suffix Matching

In middleware unit tests, supply values:

```text
https://app.example.com
https://evil-example.com
https://example.com.attacker.test
null
http://app.example.com
https://app.example.com:8443
```

Verify that only genuinely approved origins are returned in ACAO. Add test cases for hostnames with trailing dots or IDNs if your system supports internationalized domain names.

**Expected:** Loose string checks are caught; `null`, wrong schemes, and wrong ports are rejected unless an approved exception exists.

### Test D — Origin-Keyed Caching

Send two requests to the same endpoint with two different allowlisted origins in turn. Check:

- Does `Access-Control-Allow-Origin` change accurately per origin?
- Does the response include `Vary: Origin`?
- Does the CDN/proxy preserve `Vary` and appropriate cache keys?
- Is personal data being publicly cached?

**Expected:** Dynamic responses are keyed by `Origin`; personal data uses an appropriate private caching policy.

### Test E — Preflight and Error Responses

Call the API with `PATCH` and a custom header to trigger preflight. Inspect `OPTIONS`, then make the endpoint return `401`, `403`, and `500`.

**Expected:** Preflight is handled per policy; actual responses have consistent CORS headers so a valid frontend origin can read error statuses. The server still rejects unauthorized requests despite successful preflight.

## 15. Pre-Release CORS Review Checklist

- [ ] Every API defines the exact frontend origins permitted to read it.
- [ ] `Origin` is never arbitrarily reflected.
- [ ] `null` is disallowed unless backed by a specific requirement and risk assessment.
- [ ] Wildcards are not used with credentials; credentialed origins are strictly allowlisted.
- [ ] Subdomain rules do not trust third-party-managed or tenant-managed hosts.
- [ ] Hostnames are never validated with substrings or unbounded `endsWith`.
- [ ] Methods and request headers are opened only as needed.
- [ ] `Vary: Origin` and cache keys are correct when responses vary by origin.
- [ ] Error responses and preflights are tested through proxies/CDNs.
- [ ] Cookies and CSRF are evaluated independently of CORS.
- [ ] The API authenticates and authorizes every request/resource, even when arriving from an allowlisted origin.
- [ ] Test evidence confirms JavaScript can actually read the data, rather than relying only on headers or Console messages.

## 16. Self-Check Questions

1. Why can reflecting any `Origin` value alongside `Access-Control-Allow-Credentials: true` expose session data?
2. Why does `Access-Control-Allow-Origin: *` not allow JavaScript to read credentialed responses?
3. Which contexts can produce `Origin: null`, and why should it not be allowlisted casually?
4. Which unintended hostnames could `origin.endsWith("example.com")` accept?
5. Why can trusting all subdomains be dangerous even though they are same-site?
6. What problem does `Vary: Origin` solve? Why does it not replace `Cache-Control: private` or `no-store` for personal data?
7. Does a successful CORS preflight prove the user is authorized to access the API?
8. When evaluating a CORS vulnerability, what evidence is needed to prove sensitive responses are actually readable by JavaScript?

## 17. Key Takeaways

The most dangerous CORS misconfigurations occur when a server grants response-reading permissions to **untrusted origins**, particularly on responses containing private data and user credentials. Top issues to check are arbitrary origin reflection, loose string allowlists, allowing `null`, trusting all subdomains, invalid credential configurations, and caching that ignores `Origin`.

Use exact allowlists, enable credentials only when necessary, control caching, and test both preflights and actual responses. Even when CORS is properly configured, **the server must still authenticate, authorize, check CSRF, and protect data**. CORS decides which JavaScript may read responses in the browser; it does not decide who is allowed to call the API.
