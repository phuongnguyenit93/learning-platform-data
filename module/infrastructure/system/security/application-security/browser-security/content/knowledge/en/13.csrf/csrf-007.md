# Origin Check: Verifying Request Sources to Prevent CSRF

## Learning Objectives

After this lesson, learners will be able to:

1. Explain why servers inspect the **Origin** request header to reduce Cross-Site Request Forgery (CSRF) risk.
2. Determine valid origins by **scheme + host + port**, distinguishing origin from site, full URL, and bare hostname strings.
3. Design an exact origin allowlist and handle missing `Origin`, `null` `Origin`, malformed values, and `Referer` fallbacks.
4. Apply checks to state-changing requests while ensuring `GET`/`HEAD`/`OPTIONS` perform no side effects.
5. Distinguish `Origin` checks from CORS, `SameSite` cookies, CSRF tokens, Fetch Metadata, and authentication/authorization.
6. Verify behavior using browser DevTools and evaluate limitations when requests come from non-browser clients or traverse reverse proxies.

> **Context:** The Browser Security module examines security boundaries across browsers, origins, cookies, and web applications to understand SOP, CORS, and isolation controls. `Origin` checking is a **server-side** CSRF defense layer: the server verifies a request's source before accepting operations using automatic credentials like cookies. It should work alongside sessions, CSRF tokens, `SameSite`, and business-level authorization.

## 1. Why Are Origin Checks Needed?

Browsers typically attach matching cookies automatically when sending requests to a website. This behavior is essential for maintaining login sessions, yet also enables CSRF:

1. A user logs into `https://bank.example.test`; the browser saves the session cookie.
2. The user opens an attacker-controlled website, such as `https://evil.test`.
3. The malicious page triggers the browser to send a request to the bank via a form, navigation, or another request vector.
4. If the cookie is eligible to be sent and the server trusts the session cookie alone, the request can perform actions under the victim's session.

The attacker typically does not need to read the response. CSRF aims to **make the server execute an unintended action**; SOP/CORS may block scripts from reading responses without guaranteeing the request never reached the server.

In browser-initiated requests, the **Origin** header identifies the origin of the initiating context in cases where browsers send the header. The server can compare that value against an allowlist of permitted origins before processing sensitive actions.

`Origin` is a forbidden request header in Fetch: normal JavaScript cannot set or modify it; the browser populates it based on the request context. That restriction does not apply to non-browser clients, which can send arbitrary headers of the same name.

Example:

```http
POST /api/profile/email HTTP/1.1
Host: bank.example.test
Origin: https://app.bank.example.test
Cookie: __Host-session=[REDACTED]
Content-Type: application/json
```

If the endpoint permits operations only from the `https://app.bank.example.test` frontend, the server validates `Origin` and rejects requests from sources outside the allowlist.

**Important limitation:** `Origin` checks primarily protect against the threat model of requests initiated from a user's browser. Clients such as `curl`, Postman, or another server can forge the `Origin` header; the server must never treat this header as user identity or proof of authentication. Authentication and authorization must still be enforced independently.

## 2. What Does a Request Origin Consist Of?

For standard HTTP(S) URLs, an origin is defined by the tuple:

```text
origin = scheme + host + effective port

https://app.example.test:8443/account
        └────── host ──────┘ └port┘
└scheme┘
```

The origin of `https://app.example.test/account?tab=security` is:

```http
Origin: https://app.example.test
```

Path, query, and fragment are excluded from the serialized origin. Default ports are normalized: `https://app.example.test:443` shares the same origin as `https://app.example.test`; HTTP's default port is `80`.

| Request Origin | Matches https://app.example.test? | Reason |
| --- | :---: | --- |
| `https://app.example.test` | Yes | Exact scheme, host, and default port |
| `https://app.example.test:443` | Yes after normalization | Default HTTPS port |
| `https://app.example.test:8443` | No | Different port |
| `http://app.example.test` | No | Different scheme |
| `https://admin.example.test` | No | Different host |
| `https://app.example.test.attacker.test` | No | Spoofed host with matching prefix |
| `https://evil.test` | No | Different origin |

**Same-site does not mean same-origin.** `https://app.example.test` and `https://admin.example.test` may belong to the same schemeful site while being two distinct origins. Substring checks against `example.test` or trusting all subdomains can allow a weakly secured subdomain to become an unintended trusted request source.

### How the Origin Header Differs from Referer

- **Origin:** represents only the origin; contains no path, query, or fragment.
- **Referer:** typically contains the referring page's URL, potentially including path and query depending on `Referrer-Policy`.
- Both may be absent in certain requests or contexts.
- `Origin: null` is the serialized representation of an opaque origin, not a domain or a trusted origin.

Never compare `Referer` using prefixes or substrings. When used as a fallback, parse the URL and compare the normalized origin against the allowlist.

## 3. Origin Check Algorithm for State-Changing Requests

A practical policy for cookie-session endpoints can follow this order:

1. **Identify state-changing requests:** `POST`, `PUT`, `PATCH`, `DELETE`, and other mutating methods. Resolve method overrides before evaluating policy.
2. **Read Origin:** if present, compare the exact serialized origin against the configured allowlist. If `null`, malformed, or mismatched, reject; never fall back to `Referer` to rescue an invalid `Origin`.
3. **Controlled fallback:** only when `Origin` is truly absent, inspect `Referer`, parse the URL, and compare `URL.origin` against the allowlist.
4. **Both missing:** for cookie-authenticated browser endpoints, a strict policy typically rejects or requires an explicitly designed independent CSRF token mechanism. Never permit automatically.
5. **Verify CSRF token and session:** for sensitive endpoints, validate tokens if required by architecture, authenticate the user, and check resource/action permissions.
6. **Only after all checks pass**, execute business logic and mutate state.

```mermaid
flowchart TD
    A["Request arrives at endpoint"] --> B{"Can method change state?"}
    B -->|"No"| C["Perform no side effects<br/>Handle under read policy"]
    B -->|"Yes"| D{"Is Origin header present?"}
    D -->|"Yes"| E{"Does Origin match allowlist?"}
    E -->|"No, including null"| X["Reject 403"]
    E -->|"Yes"| G["Check CSRF token/session"]
    D -->|"No"| F{"Is Referer present and parseable?"}
    F -->|"No"| X
    F -->|"Yes"| H{"Does Referer origin match allowlist?"}
    H -->|"No"| X
    H -->|"Yes"| G
    G --> I{"Are token, authentication,<br/>and authorization valid?"}
    I -->|"No"| X
    I -->|"Yes"| J["Execute business logic"]
```

### Never Allow GET to Change State

HTTP safe methods such as `GET` and `HEAD` must cause no business state modifications. Never design endpoints such as:

```http
GET /account/delete
GET /transfer?to=attacker&amount=100
```

A `GET` request can be triggered by links, images, prefetching, crawlers, or navigation; do not rely on `Origin` checks to legitimize a state-mutating `GET` endpoint. Move the operation to `POST`/`PUT`/`PATCH`/`DELETE` and enforce CSRF protection.

`OPTIONS` is normally used for CORS preflight and should produce no side effects. If the application supports custom methods or method overrides, normalize the effective method before applying checks.

`TRACE` is a safe method in HTTP semantics yet is typically disabled on production servers; if unsupported, reject it at the HTTP layer.

## 4. Building an Exact Origin Allowlist

The allowlist must be server-managed configuration, for example:

```text
https://app.example.test
https://admin.example.test
```

Include only origins with clear ownership, environment alignment, and business need. In production, prefer HTTPS; never automatically include `localhost`, staging, preview deployments, wildcard subdomains, or third-party-controlled domains.

### Exact Matching, Never Substrings

The following checks are insecure:

```js
// WRONG: allows spoofed hosts sharing the suffix
origin.endsWith("example.test");

// WRONG: trusted substring can appear anywhere
origin.includes("app.example.test");

// WRONG: allows any host starting with this string
origin.startsWith("https://app.example.test");
```

For example, `https://app.example.test.attacker.test` does not belong to `https://app.example.test`. Compare the full origin string against a normalized allowlist:

```js
const trustedOrigins = new Set([
  "https://app.example.test",
  "https://admin.example.test"
]);

function isTrustedOriginHeader(value) {
  return typeof value === "string" && trustedOrigins.has(value);
}
```

Browsers send `Origin` in serialized origin format. Allowlist entries should follow the exact same canonical format: normalized scheme, host, and port, with no path or trailing slash.

**Never derive the allowlist from the request's `Host` or `X-Forwarded-Host` header.** These headers can be influenced by proxy misconfigurations or host-header injection. Allowed origins must come from trusted server configuration, not client-supplied suggestions echoed back as trusted.

### Subdomains and Ports

If only `https://app.example.test` is allowed, reject:

- `https://old-app.example.test`;
- `https://user-content.example.test`;
- `https://app.example.test:8443`;
- `http://app.example.test`.

A same-site subdomain is still cross-origin. Permit only specific origins genuinely needing to submit cookie-authenticated actions; never apply a blanket rule that "every subdomain under the root domain is trusted."

## 5. Handling Missing Origin, Null Origin, and Referer Fallback

### When Origin Is Present

If the header is present, it serves as the primary signal for validation:

| Value | Recommended Handling |
| --- | --- |
| `Origin` in allowlist | Proceed to CSRF token, authentication, and authorization checks |
| `Origin` not in allowlist | Reject the state-changing request |
| `Origin: null` | Reject by default |
| Malformed value or anomalous multiple values | Reject and log the event with sensitive data redacted |

Never fall back to `Referer` when `Origin` is present yet invalid. Doing so could let a request from an untrusted `Origin` be "rescued" by another header, yielding unpredictable security policy behavior.

### When Origin Is Absent

Some requests omit `Origin`. For cookie-authenticated browser endpoints, `Referer` can serve as a fallback signal when sent:

```http
Referer: https://app.example.test/settings/profile
```

The server parses the URL and compares the origin:

```js
function isTrustedReferer(value, trustedOrigins) {
  if (typeof value !== "string") return false;

  try {
    const refererUrl = new URL(value);
    return trustedOrigins.has(refererUrl.origin);
  } catch {
    return false;
  }
}
```

Never perform prefix checks on the raw `Referer` string. `Referrer-Policy`, proxies, and privacy controls can truncate or strip the header.

### When Both Origin and Referer Are Missing

This is a policy decision, not an automatic allow case. For sensitive cookie-authenticated endpoints:

- You can **fail closed** and return `403` if the application only accepts browser requests with a verifiable source.
- If legitimate clients that omit these headers must be supported, design a separate authentication flow—such as bearer tokens not automatically attached by browsers, or a server-verified CSRF token.
- Never carve out a broad API-wide exception saying "allow if `Origin` is missing."

### Why Reject Origin Null?

Opaque origins from contexts such as sandboxed iframes can serialize as `null`. Many distinct opaque origins all serialize to `null`; the string does not identify a specific website. Broadly permitting `null` can expose the endpoint to untrusted content.

If an integration genuinely requires an opaque origin, design a dedicated protocol, assess the threat model, and enforce additional verification; never add `null` to an allowlist as if it were a domain.

## 6. Node.js Middleware Example

The example below applies `Origin` checking to unsafe methods. It checks `Origin` against an allowlist, falls back to `Referer` only when `Origin` is absent, and rejects requests whose source cannot be verified:

```js
const trustedOrigins = new Set([
  "https://app.example.test",
  "https://admin.example.test"
]);

const safeMethods = new Set(["GET", "HEAD", "OPTIONS", "TRACE"]);

function isTrustedReferer(value) {
  if (typeof value !== "string") return false;
  try {
    const refererUrl = new URL(value);
    return trustedOrigins.has(refererUrl.origin);
  } catch {
    return false;
  }
}

function hasTrustedRequestOrigin(request) {
  const origin = request.headers.origin;

  // If Origin is present, it must be valid and match exactly.
  // Origin "null" does not match the allowlist and is rejected.
  if (origin !== undefined) {
    return typeof origin === "string" && trustedOrigins.has(origin);
  }

  // Fall back only when Origin is genuinely absent.
  return isTrustedReferer(request.headers.referer);
}

function originCheck(request, response, next) {
  const method = String(request.method || "").toUpperCase();

  // Safe methods must cause no business side effects.
  if (safeMethods.has(method)) return next();

  if (!hasTrustedRequestOrigin(request)) {
    return response.status(403).json({
      error: "Untrusted request origin"
    });
  }

  return next();
}
```

This is illustrative middleware. For production integration:

- Place the check before controllers that perform side effects and after any step resolving the effective HTTP method.
- Keep CSRF token middleware enabled as appropriate for cookie-session architectures.
- Continue authenticating sessions and checking user permissions per resource.
- Consider APIs serving native/mobile/server-to-server clients: do not assume they send browser-style `Origin`/`Referer` headers. Use dedicated authentication mechanisms instead of weakening browser cookie policies.
- Never log real cookies or tokens; log method, route, check outcome, and normalized origin when helpful.

## 7. Integrating with Spring Security

In Spring applications, `Origin` checking should be deployed as a **request-validation layer** before controllers execute sensitive actions. Do not disable default CSRF protection merely because `Origin` checks were added.

Processing model:

```text
HTTP request
   |
   v
Reverse proxy / HTTPS termination
   |
   v
Spring Security filter chain
   |
   +--> Authentication
   |
   +--> CSRF token validation
   |
   +--> Origin / Referer policy for unsafe methods
   |
   v
Authorization
   |
   v
Controller and business logic
```

With a custom `OncePerRequestFilter` or `RequestMatcher`, follow these rules:

1. Require `Origin`/`Referer` only on state-changing requests or sensitive cookie-authenticated endpoints.
2. If `Origin` is present, enforce an exact match against configured origins; reject `null`.
3. Fall back to `Referer` only when `Origin` is missing; parse the URI and compare normalized scheme, host, and port.
4. When both are missing, reject per policy or require a clearly supported CSRF token mechanism.
5. Ensure the filter runs in the proper chain order and does not skip endpoints via overly broad matcher exclusions.

Spring Security includes built-in CSRF support; `Origin` checking serves as **defense in depth**, not a replacement for keeping `CsrfFilter` and tokens enabled. When supporting multiple frontend origins, manage allowlists centrally per environment so filter, CORS, and reverse proxy configs stay aligned.

## 8. How Does Origin Check Differ from CORS?

Both mechanisms can examine the `Origin` request header, yet serve distinct goals:

| Mechanism | Decision Point | Question Answered |
| --- | --- | --- |
| **Anti-CSRF Origin check** | Application backend | Did the state-changing request originate from an allowed browser origin? |
| **CORS / ACAO** | Browser based on server response headers | Which origins' JavaScript may read cross-origin responses? |
| **SOP** | Browser | May a script read or manipulate cross-origin data? |

For example, a cross-site form can send a simple `POST` request to the server. The browser may block scripts from reading the response, yet the server still receives the request. Therefore:

- Do not rely on **omitting `ACAO`** to stop CSRF.
- Do not treat CORS preflight as a CSRF token; simple requests may skip preflight.
- The server must validate `Origin`/CSRF tokens before executing side effects.
- CORS allowlists and CSRF trusted-origin allowlists should be managed consistently yet serve separate purposes; an origin permitted to read responses is not automatically authorized to trigger every business action.

## 9. Combining SameSite, CSRF Tokens, and Fetch Metadata

`Origin` checks are valuable when browsers send the header, but should be combined with multiple layers:

### SameSite Cookies

`SameSite=Lax` or `Strict` reduces certain cross-site requests carrying cookies. However, `SameSite` operates on **site**, not origin. Different subdomains can be same-site yet cross-origin; if an untrusted subdomain is compromised, `SameSite` alone may be insufficient.

Session cookies should generally carry `Secure`, `HttpOnly`, and `SameSite` matching product flows. Use `SameSite=None; Secure` only when cookies are genuinely needed in cross-site contexts and third-party cookie policies have been evaluated.

### CSRF Tokens

For cookie-authenticated applications, CSRF tokens remain an essential control. The server issues a session-bound token or uses a properly designed double-submit mechanism, then verifies the token on state-changing requests.

Never accept a client-supplied value as a valid token unless the server verifies its binding to a trusted session/source. Same-origin XSS can undermine many CSRF defenses because scripts can read pages and issue requests under the user's authority.

### Fetch Metadata

Browsers supporting Fetch Metadata can send:

```http
Sec-Fetch-Site: cross-site
Sec-Fetch-Mode: cors
Sec-Fetch-Dest: empty
```

Common `Sec-Fetch-Site` values:

| Value | General Meaning |
| --- | --- |
| `same-origin` | Same origin |
| `same-site` | Same site, possibly different origin |
| `cross-site` | Different site |
| `none` | Request without a typical site initiator, such as certain direct address-bar actions |

The server can reject `cross-site` requests to sensitive endpoints when product flows do not require them. However, legacy browsers, clients omitting headers, and valid navigation flows must be handled. Fetch Metadata is an additional signal, not a substitute for authentication, authorization, or CSRF tokens.

## 10. Reverse Proxies, HTTPS, and Multi-Environment Deployments

`Origin` checks usually execute on the backend, though requests often traverse CDNs, load balancers, or reverse proxies. Audits should verify:

- Where TLS terminates and where the backend learns the request scheme.
- Whether proxies strip, add, or overwrite `Origin`/`Referer`.
- `X-Forwarded-Proto`, `Forwarded`, and other proxy headers are trusted only from explicitly configured trusted proxies.
- Production allowlists never accidentally include `localhost`, preview deployments, staging, or test domains.
- HTTP-to-HTTPS redirects do not alter origin-check policies; applications should enforce HTTPS and apply HSTS appropriately.

**Never construct trusted origins from `Host`, `X-Forwarded-Host`, or request-supplied URLs.** Attackers can influence those values if proxies or servers are misconfigured. Origin allowlists must come from static configuration or a trusted configuration source.

If an application has multiple frontends, list each environment's origins explicitly including port numbers. Never use wildcard subdomains unless every subdomain is proven to share the exact same trust boundary.

## 11. Hands-On Verification with Chrome DevTools

Test using a lab application and origins under your control.

### Step 1 — Observe Origin on Legitimate Requests

1. Open an allowed frontend, such as `https://app.example.test`.
2. Open DevTools → Network and enable Preserve log.
3. Perform a profile update action in the test environment.
4. Select the `POST`/`PATCH` request and inspect **Request Headers → Origin**.
5. Compare the value against the backend allowlist; note scheme, host, and port.

### Step 2 — Test an Untrusted Source

1. Open a cross-origin test page you control, such as `https://evil.test`.
2. Submit a form `POST` to the test endpoint or trigger a suitable browser request.
3. In Network, check whether cookies were sent and examine the `Origin` value sent by the browser.
4. Confirm the backend rejects the request before modifying data.
5. Check server logs to confirm only necessary metadata is logged without session cookies or tokens.

### Step 3 — Test Referer Fallback

In the test environment, simulate a request omitting `Origin` while carrying a valid `Referer` (using an HTTP client or server integration test). Verify the server parses the URL and compares the origin rather than matching a path prefix. Test a `Referer` from a spoofed origin and confirm rejection.

### Step 4 — Test Edge Cases

- `Origin: null`: must be rejected under default policy.
- `Origin` with different scheme: reject.
- `Origin` with different port: reject.
- Spoofed host such as `app.example.test.attacker.test`: reject.
- Both `Origin` and `Referer` missing: enforce fail-closed policy or designed CSRF-token flow.
- `GET`/`HEAD`: must never alter business data.

### Test Matrix

| Test Case | Origin / Referer | Expected Result |
| --- | --- | --- |
| Trusted frontend sends POST | Exact `Origin` in allowlist | Passes `Origin` check; still requires CSRF token/authz if policy mandates |
| External site sends POST | `Origin` not in allowlist | `403`; no side effects |
| Same-site unauthorized subdomain | Different exact `Origin` | `403` |
| Opaque origin | `Origin: null` | `403` by default |
| Missing `Origin`, valid `Referer` | `Referer` origin in allowlist | Passes fallback; proceeds to CSRF token/authz |
| Missing `Origin`, spoofed `Referer` | `Referer` origin outside allowlist | `403` |
| Both `Origin` and `Referer` missing | No source signal | Fail closed or designated token flow |
| `GET` calls read endpoint | Any/missing `Origin` | No state modification |
| `curl` client spoofs valid `Origin` | `Origin` can be forged | `Origin` check does not replace auth; verify authz independently |

**Key Takeaway:** DevTools reveals real browser behavior; `curl`/Postman tests verify server logic, yet clients can spoof `Origin`. Test both perspectives and never treat forged-header tests as proof that browser JavaScript can send arbitrary `Origin` headers.

## 12. Common Mistakes

| Mistake | Risk | Fix |
| --- | --- | --- |
| Using `origin.includes("example.test")` | Accepts spoofed hosts or attacker domains | Compare exact serialized origin against allowlist |
| Allowing all subdomains | A weak subdomain can send cookie-authenticated requests | List only necessary origins explicitly |
| Trusting `Origin: null` | Accepts numerous unidentified opaque contexts | Reject by default |
| Falling back to `Referer` on invalid `Origin` | Weakens rejection rules | Fall back only when `Origin` is absent |
| Allowing requests missing both `Origin` and `Referer` | Loses request-source verification | Fail closed or require CSRF token per policy |
| Building allowlists from `Host`/`X-Forwarded-Host` | Host-header injection or proxy misconfiguration | Use trusted server configuration |
| Using CORS alone for CSRF defense | Simple requests can still reach the server | Combine `Origin` checks, CSRF tokens, and business validation |
| Mutating data on `GET` | Links, images, or navigations can trigger side effects | Use safe methods strictly for reads |
| Treating `Origin` check as authorization | Requests from a valid frontend can still violate business permissions | Enforce roles and per-resource authorization |
| Assuming `curl` cannot send `Origin` | Overlooks header spoofing by non-browser clients | Treat `Origin` as an anti-CSRF signal in the browser threat model, not auth |
| Trusting proxy headers from any source | Attackers can spoof scheme/host | Trust proxies only when explicitly configured and strip untrusted headers |

## 13. Reinforcement Questions

**Question 1.** Why should the server compare `Origin` across scheme, host, and port?

**Answer:** Those three components form the origin tuple. Two URLs with the same hostname yet different schemes or ports are cross-origin; comparing hostname alone can accept unintended sources.

**Question 2.** If a request carries `Origin: null` alongside a seemingly valid `Referer`, should the server use `Referer` to allow it?

**Answer:** No under default policy. When `Origin` is present and invalid, reject; `Referer` fallback applies only when `Origin` is genuinely absent.

**Question 3.** Why should `Access-Control-Allow-Origin` not replace `Origin` checks?

**Answer:** `ACAO` controls whether JavaScript can read cross-origin responses. It does not ensure state-changing requests fail to reach or execute on the server.

**Question 4.** Why does `SameSite=Lax` not replace `Origin` checks in applications with multiple subdomains?

**Answer:** `SameSite` operates on site; two subdomains can be same-site yet cross-origin. An untrusted subdomain can still issue same-site requests in certain flows.

**Question 5.** Should a `curl` request sending `Origin: https://app.example.test` be trusted by the server as a legitimate browser request?

**Answer:** Never based on `Origin` alone. Non-browser clients can set the header arbitrarily; the server must still authenticate and authorize. `Origin` checks defend against forged requests in the browser threat model.

## 14. Summary

**Origin checking** is a server-side request-source verification layer, particularly valuable for state-changing endpoints using session cookies. Match exact origins across **scheme + host + port**, fall back to `Referer` only when `Origin` is truly absent, and reject `null` and unknown sources by default. Never build trusted lists from substrings, wildcard subdomains, or `Host` headers.

`Origin` checks do not replace CORS, CSRF tokens, `SameSite`, Fetch Metadata, authentication, or authorization. Ensure `GET`/`HEAD` cause no side effects, properly manage and revoke sessions, test browsers and backends separately, and document exceptions for non-browser clients. The goal is for the server to execute actions only when **request source, session, and business permissions** all satisfy policy.

## References

1. [Fetch Standard — Origin header](https://fetch.spec.whatwg.org/#origin-header): how browsers generate and process the `Origin` request header.
2. [WHATWG — URL Standard, Origin](https://url.spec.whatwg.org/#origin): tuple origins and opaque origins.
3. [MDN — Origin header](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Origin): semantics and format of the `Origin` request header.
4. [MDN — Referer header](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Referer): source, scope, and `Referrer-Policy`.
5. [OWASP — Cross-Site Request Forgery Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Cross-Site_Request_Forgery_Prevention_Cheat_Sheet.html): Origin/Referer validation, `SameSite`, and CSRF tokens.
6. [OWASP — Fetch Metadata Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Fetch_Metadata_Cheat_Sheet.html): using `Sec-Fetch-Site` and request metadata.
7. [MDN — SameSite cookies](https://developer.mozilla.org/en-US/docs/Web/HTTP/Guides/Cookies#controlling_third-party_cookies_with_samesite): distinguishing site context and cookie behavior.
