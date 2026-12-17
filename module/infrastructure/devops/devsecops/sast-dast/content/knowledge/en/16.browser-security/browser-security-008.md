# CORS and Improper Allowance of Origins or Credentials

When a web application serves its frontend at **`https://app.staging.example.test`** and its API at **`https://api.staging.example.test`**, browsers normally treat these two addresses as **different origins**, even though they belong to the same product. To allow frontend JavaScript to read API responses under browser policy, the API can enable **Cross-Origin Resource Sharing (CORS)**. Overly broad CORS configs, arbitrary `Origin` reflection, improper credential allowance, or misunderstanding preflight's role can expose user data or lead to flawed security decisions.

Yet CORS is also frequently misreported: **`Access-Control-Allow-Origin: *`** on public resources can be completely valid; pairing that wildcard with **`Access-Control-Allow-Credentials: true`** does not automatically let browsers read credentialed responses, because browsers reject that wildcard combination. A far more serious flaw is **allowing an untrusted origin to read sensitive responses in contexts where the browser attaches user credentials**. Verification must always examine **`Origin`, credentials mode, cookie policy, CORS response headers, and actual browser behavior**.

This lesson belongs to the **Browser Security** chapter of the **DEVSECOPS_SAST_DAST** module, where practitioners distinguish **SAST** (source code analysis) from **DAST** (testing running apps), select techniques by vulnerability class, triage findings, handle false positives, and integrate **Semgrep, CodeQL, and OWASP ZAP** into CI/CD. The focus here is **CORS and improper allowance of origins or credentials**, covering identification, safe verification, and remediation configuration.

**Learning objectives:**

- Explain **same-origin policy**, **origin**, **site**, **CORS**, **preflight**, **credentials mode**, and how they differ from CSRF and authorization.
- Read **`Origin`**, **`Access-Control-Allow-Origin` (ACAO)**, **`Access-Control-Allow-Credentials` (ACAC)**, **`Access-Control-Allow-Methods`**, **`Access-Control-Allow-Headers`**, **`Access-Control-Expose-Headers`**, **`Access-Control-Max-Age`**, and **`Vary`**.
- Distinguish **valid CORS for public resources** from risky configs: **Origin reflection**, overly broad origin allowlists, **`null`**, broken regex/suffix matching, compromised subdomains, and improper caching.
- Understand how **Cookie `SameSite`**, **`Secure`**, third-party cookie blocking, **`fetch` credentials**, and **preflight** affect tests.
- Configure exact origin allowlists in **Java/Spring Security** and proxy/gateway layers; avoid duplicate headers or protecting the wrong tier.
- Design a browser + API test matrix and use ZAP to inspect HTTP without confusing ZAP/`curl` with browser enforcement.
- Evaluate SAST/DAST results, false positives/false negatives, coverage, and CI/CD quality gates.

> **Safety principles:** Use only authorized origins, APIs, cookies, and test accounts on isolated staging. **`.test`** hostnames are illustrative placeholders. Never host malicious pages on the public Internet, never touch production sessions, never harvest real user responses, and never execute side-effecting transactions outside approved scenarios.

## 1. Same-Origin Policy and the Origin of CORS

**Same-Origin Policy (SOP)** is a browser security boundary restricting JavaScript on one origin from reading data from another origin. An **origin** is normally the triple:

~~~text
origin = (scheme, hostname, effective port)
~~~

Comparison:

| Source Page | Target | Same Origin? | Notes |
|---|---|---|---|
| `https://app.example.test` | `https://app.example.test/api` | Yes | Same scheme/host/default port |
| `https://app.example.test` | `https://api.example.test` | No | Different subdomain |
| `https://app.example.test` | `http://app.example.test` | No | Different scheme |
| `https://app.example.test` | `https://app.example.test:8443` | No | Different port |
| `https://app.example.test:443` | `https://app.example.test` | Usually yes | Default HTTPS port normalized |
| `http://localhost:3000` | `http://localhost:8080` | No | Different port, even on same machine |

**CORS** is an HTTP mechanism allowing servers to declare **which origins browsers may permit JavaScript to read specific cross-origin resources from**, under defined conditions. CORS does not abolish SOP; it creates **controlled exceptions** chosen by the server and enforced by the browser.

### 1.1. CORS Is Not Authentication or Authorization

CORS **does not replace**:

- Caller authentication via sessions, cookies, OAuth/OIDC, or tokens.
- Permission checks per user, tenant, object, field, and action.
- CSRF defenses on state-changing requests.
- Network policies, firewalls, DNS verification, or egress controls.
- Rate limiting, input validation, output encoding, or Content Security Policy (CSP).

An API whose **ACAO allows only an internal frontend** can still return Tenant B's data to User A if the backend lacks authorization. Browsers stop **cross-origin scripts from reading responses**, while non-browser clients can send HTTP requests directly to the API; the API must authenticate and authorize requests itself.

### 1.2. Cross-Origin Differs from Cross-Site

**Origin** comprises scheme, host, and port. **Site**, under modern cookie definitions, evaluates **scheme** and **registrable domain** (eTLD+1).

Examples:

- **`https://app.example.test` → `https://api.example.test`**: cross-origin, yet potentially **same-site** if both share scheme and registrable domain.
- **`https://app.example.test` → `https://other-lab.test`**: cross-origin and cross-site.
- **`https://app.example.test` → `http://app.example.test`**: cross-origin and, under schemeful same-site, cross-site.

This distinction matters because **CORS checks origin**, whereas **cookie `SameSite` checks site**. Two same-site subdomains do not imply cross-origin read permission; conversely, `SameSite=Lax` cookies can still attach to cross-origin yet same-site requests if other cookie conditions match.

### 1.3. What Happens When CORS Is Off?

Suppose JavaScript at **`https://untrusted-origin.test`** calls **`https://api.staging.example.test/account`**. The server may still receive the request and return HTTP 200, yet if CORS headers do not grant read access to that origin, the browser **withholds the response body from the calling script**.

**This does not mean “the server never received the request.”** For requests without preflight, the server can process the request and mutate state before the browser blocks script access to the response. That is why CORS never replaces CSRF defenses.

~~~mermaid
sequenceDiagram
    participant J as JavaScript at origin X
    participant B as Browser
    participant S as API origin Y
    J->>B: fetch(API Y)
    B->>S: HTTP request with Origin: X
    S-->>B: HTTP response + CORS headers
    B->>B: Evaluate ACAO, ACAC, credentials mode
    alt Origin permitted
        B-->>J: Expose response per policy
    else Origin denied
        B-->>J: Block JavaScript from reading response
    end
~~~

## 2. Threat Model: Protecting Read Access from External Websites

Cookie-authenticated sessions create **ambient authority**: browsers automatically attach matching cookies according to host/path and `SameSite` policy. If another website is granted overly broad CORS permissions, scripts on that site can read data returned for the user's session **provided cookies actually attach, responses carry valid ACAO/ACAC, and browsers apply no other block**.

Resources requiring protection:

- **`GET /api/me`** returning email, account, roles.
- **`GET /api/invoices`** returning user invoices.
- **`GET /api/tenants/{id}/reports`** returning tenant revenue data.
- **`GET /api/profile/settings`** returning private config info.
- **`GET /api/export/download`** returning authorized export payloads.

**The actual risk to verify is not merely a bad header**, but whether JavaScript on an untrusted origin can **read data not meant for that origin** during an authenticated session.

### 2.1. Three Conditions for a Cookie-Based Cross-Origin Leak

1. **Server returns sensitive data** for an authenticated request without other controls invalidating the scenario.
2. **Browser attaches credentials** subject to cookies, `SameSite`, `Secure`, third-party cookie policies, and `fetch` credentials mode.
3. **Server CORS permits the untrusted origin to read the response**, e.g., echoing that exact origin in ACAO alongside `ACAC=true`.

If any condition fails, the test may not reproduce a leak; yet the configuration and long-term defenses still warrant review.

### 2.2. Does Bad CORS Automatically Leak Bearer Tokens?

**Not automatically.** If an API requires **`Authorization: Bearer ...`** held strictly in trusted-frontend memory, scripts on another site **do not automatically possess the token** to send the header. With explicitly attached tokens, `Authorization` requests typically trigger preflight, and the server still validates the token.

Still, overly broad CORS remains weak policy when:

- Endpoints also support **cookie/session authentication**.
- Some endpoints return sensitive content without requiring tokens when only a trusted frontend should read them.
- An allowlisted origin can be compromised or host untrusted scripts.
- Other browser-managed credentials are in play.

**Never claim “`ACAC=true` leaks Bearer tokens” without proving a credential path.**

## 3. CORS Headers to Inspect and Their Practical Meaning

| Header | Sender | Purpose | Common Mistake |
|---|---|---|---|
| **Origin** | Browser → server | Origin of cross-origin request | Treating as user identity; treating `curl Origin` as browser proof |
| **Access-Control-Allow-Origin** | Server → browser | Origin permitted to read response | Arbitrary `Origin` reflection |
| **Access-Control-Allow-Credentials** | Server → browser | Allows JS to read credentialed responses if other rules pass | Treating `ACAC=true` as forcing browsers to send cookies |
| **Access-Control-Allow-Methods** | Server → browser | Methods allowed by preflight | Treating as server authorization |
| **Access-Control-Allow-Headers** | Server → browser | Request headers allowed by preflight | Confusing with response headers |
| **Access-Control-Expose-Headers** | Server → browser | Additional response headers readable by JS | Confusing with body access or `Set-Cookie` |
| **Access-Control-Max-Age** | Server → browser | Preflight cache duration | Treating as API data cache |
| **Access-Control-Request-Method** | Browser → server | Intended actual-request method in preflight | Assuming actual method already ran |
| **Access-Control-Request-Headers** | Browser → server | Intended actual-request headers | Blindly echoing unvalidated headers |
| **Vary: Origin** | Server → cache/browser | Response/CORS headers vary by `Origin` | Omitting `Vary` when returning dynamic allowlisted ACAO |

### 3.1. `Access-Control-Allow-Origin` (ACAO)

Three common forms:

~~~http
Access-Control-Allow-Origin: https://app.staging.example.test
~~~

~~~http
Access-Control-Allow-Origin: *
~~~

~~~http
Access-Control-Allow-Origin: null
~~~

ACAO must follow browser syntax: **a single specific origin or `*`** for non-credentialed wildcard resources. **Never send a comma-separated list of origins** expecting browsers to parse it; with multiple trusted origins, the server must **emit the single matching origin** from an allowlist per request.

For sensitive credentialed data, enforce a **finite origin allowlist**, matching exact scheme/hostname/port, and emit ACAO solely for approved origins.

### 3.2. `Access-Control-Allow-Credentials` (ACAC)

~~~http
Access-Control-Allow-Credentials: true
~~~

The only standard meaningful value is **`true`**. When cross-origin credentials are unneeded, **omit this header** rather than emitting **`false`** expecting every client to treat it as policy. ACAC is a **server-side declaration** for credentialed CORS responses; clients must still request credentials and browser cookie policies still govern transmission.

### 3.3. `Access-Control-Allow-Methods` and `-Headers`

In preflight, the server announces cross-origin allowed methods and request headers matching functionality:

~~~http
Access-Control-Allow-Methods: GET, POST, PATCH
Access-Control-Allow-Headers: Content-Type, X-CSRF-Token
~~~

**These do not grant API permissions.** Even if **`Access-Control-Allow-Methods: DELETE`** is returned, the server must reject `DELETE` when the user lacks authorization. For credentialed CORS, avoid wildcards where browsers require explicit matching; Spring expands wildcards from preflight headers in some configs, yet an explicit allowlist remains easier to audit.

### 3.4. `Access-Control-Expose-Headers`

Not all response headers are visible via **`Response.headers`** in cross-origin JavaScript. For legitimate custom headers like **`X-Request-ID`** or **`X-RateLimit-Remaining`**:

~~~http
Access-Control-Expose-Headers: X-Request-ID, X-RateLimit-Remaining
~~~

Do not expose headers unless frontend logic genuinely requires them. **`Set-Cookie` is a forbidden response-header name**; JavaScript cannot read it even if listed in `Expose-Headers`.

### 3.5. `Vary: Origin`

If the server dynamically selects ACAO from an allowlist based on request `Origin`, responses require appropriate cache headers, typically:

~~~http
Vary: Origin
~~~

For preflight responses varying by method/request headers, also include:

~~~http
Vary: Origin, Access-Control-Request-Method, Access-Control-Request-Headers
~~~

**`Vary` does not block untrusted origins.** It instructs caches to key variants accurately. For user-specific responses, enforce **`Cache-Control: private/no-store`** and proper CDN cache keys rather than relying solely on `Vary: Origin`.

## 4. Simple Requests: Server May Process Before Browser Blocks Reads

Requests qualifying as **CORS-safelisted** normally skip preflight. Basic conditions include `GET`, `HEAD`, or `POST`; safelisted request headers; and `Content-Type` limited to values like **`application/x-www-form-urlencoded`**, **`multipart/form-data`**, or **`text/plain`** under Fetch Standard constraints.

Typical `GET` example:

~~~http
GET /api/v1/me HTTP/1.1
Host: api.staging.example.test
Origin: https://app.staging.example.test
Accept: application/json
Cookie: SESSION=[TEST_SESSION]
~~~

Server responds:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Access-Control-Allow-Origin: https://app.staging.example.test
Access-Control-Allow-Credentials: true
Vary: Origin
Cache-Control: no-store

{"userId":"test-user-A","role":"viewer"}
~~~

Assuming browser `fetch` sets **`credentials: include`**, cookies attach properly, and origin matches ACAO, the frontend can read the response. This **can be completely valid** if **`app.staging.example.test`** is an organization-trusted frontend and the endpoint enforces full authorization.

### 4.1. When ACAO Denies the Origin

If a request comes from **`https://untrusted-origin.test`**, the server may process the HTTP request yet **omit ACAO** for that origin. The browser denies the calling script access to the body. DevTools shows the network HTTP exchange while JavaScript receives a CORS error.

**Never assume the server ignored the request just because `fetch` rejected.** For read-only `GET`s, state-change risk is typically low; for side-effecting simple `POST`s, proper CSRF and authorization controls remain mandatory.

## 5. Preflight: Asking Permission Before Certain Actual Requests

Browsers automatically send an **`OPTIONS` preflight** when a request uses methods like `PATCH`/`DELETE` or custom headers/`Content-Type` outside the safelist. Its goal is asking whether the server accepts cross-origin requests with those **intended method and request headers**.

### 5.1. Example with `PATCH` and `X-CSRF-Token`

Test frontend origin:

~~~text
https://app.staging.example.test
~~~

API:

~~~text
https://api.staging.example.test/api/v1/profile
~~~

Preflight request:

~~~http
OPTIONS /api/v1/profile HTTP/1.1
Host: api.staging.example.test
Origin: https://app.staging.example.test
Access-Control-Request-Method: PATCH
Access-Control-Request-Headers: content-type,x-csrf-token
~~~

Valid response per illustrative policy:

~~~http
HTTP/1.1 204 No Content
Access-Control-Allow-Origin: https://app.staging.example.test
Access-Control-Allow-Methods: GET, PATCH
Access-Control-Allow-Headers: Content-Type, X-CSRF-Token
Access-Control-Allow-Credentials: true
Access-Control-Max-Age: 600
Vary: Origin, Access-Control-Request-Method, Access-Control-Request-Headers
~~~

Only once preflight succeeds does the browser send the actual request:

~~~http
PATCH /api/v1/profile HTTP/1.1
Host: api.staging.example.test
Origin: https://app.staging.example.test
Content-Type: application/json
X-CSRF-Token: [TEST_CSRF_TOKEN]
Cookie: SESSION=[TEST_SESSION]

{"displayName":"Sample User"}
~~~

The actual response also requires matching ACAO/ACAC if scripts need to read it; **preflight approval does not replace authorization or CSRF checks on `PATCH`**.

### 5.2. Preflight and Credentials

Per standard, **CORS preflight excludes actual-request cookies/credentials**. Browsers negotiate preflight using `Origin`, requested method, and headers; only the actual request sends credentials when requested and permitted by cookie policy.

Consequently, backend/Spring Security setups must handle **`OPTIONS` preflight** in the CORS layer **prior to session authentication checks**. If security filters reject `OPTIONS` for lacking a cookie, the frontend fails with CORS errors even though authenticated direct API calls succeed.

**Never exempt all `OPTIONS` requests as unprotected endpoints while skipping CORS validation.** Separate preflight negotiation from actual method authorization and keep authn/authz/CSRF enforced on actual requests.

### 5.3. `Max-Age` and Caching

**`Access-Control-Max-Age`** controls browser caching of preflight results; browsers enforce varying upper caps. It **does not cache account data responses**.

When modifying CORS configs and observing no new `OPTIONS` requests, consider preflight caching rather than assuming the new policy failed to deploy. Reproduce in a clean test profile or clear state per approved test procedures.

## 6. Credentials Mode and When Cookies Actually Attach

The JavaScript Fetch API supports **`credentials`**:

| Mode | General Meaning | Notes |
|---|---|---|
| **`omit`** | Never sends credentials | Does not grant permission to read all responses |
| **`same-origin`** | Default for `fetch`; sends credentials on same origin | Does not auto-send cookies cross-origin by default |
| **`include`** | Requests sending credentials cross-origin as well | Cookie/`SameSite`/third-party rules still apply |

Trusted frontend example:

~~~javascript
const response = await fetch(
  "https://api.staging.example.test/api/v1/me",
  {
    method: "GET",
    mode: "cors",
    credentials: "include"
  }
);

if (!response.ok) {
  throw new Error("Request did not succeed");
}

const profile = await response.json();
console.log(profile.userId); // Test data only
~~~

**`credentials: include`** does not guarantee cookies are sent. Browsers still evaluate **`Domain`/`Path`**, **`Secure`**, **`SameSite`**, expiry, third-party cookie restrictions, and login state. Never try reading `HttpOnly` cookies via JavaScript to verify; `HttpOnly` hides cookies from JS while still permitting HTTP transmission under policy.

### 6.1. How `SameSite` and CORS Interact

| Cookie | Scenario | Typical Outcome |
|---|---|---|
| **`SameSite=Strict`** | Cross-site request | Cookie withheld where `Strict` applies |
| **`SameSite=Lax`** | Cross-site `fetch`/XHR | Typically withheld on cross-site `fetch` |
| **`SameSite=None; Secure`** | Cross-site `fetch` with `credentials: include` | Can attach if browser/third-party policy allows |
| **`SameSite=Lax`/`Strict`** | Cross-origin yet same-site subdomains | Can attach if other cookie conditions pass |
| **`Secure`** | HTTPS | Limits cookie to secure channels per browser rules |
| **`HttpOnly`** | Browser JavaScript | JS cannot read via `document.cookie`; does not stop HTTP transmission |

**CORS checks origin; `SameSite` checks site.** A tight origin allowlist still needs matching cookie policies; a `Strict` cookie does not prove CORS config is right. When assessing leaks across **same-site** origins, never assume `SameSite=Lax` blocks cookies.

### 6.2. Third-Party Cookie Restrictions

Certain browsers, profiles, or user settings block third-party cookies, partition storage, or enforce custom policies. When testing from a cross-site origin, cookies may be withheld even with **`SameSite=None; Secure`** and **`credentials: include`**.

Conclusions must distinguish:

- **Server configures an overly broad origin allowlist** — a policy control defect.
- **Test browser withholds cookies** — credentials precondition not met for reproduction.
- **Browser allows reading sensitive response** — concrete impact evidence in the test environment.

Never mark a finding false positive just because a particular browser profile blocked cookies; equally, never claim sensitive data was read if the browser never sent credentials.

## 7. Flaw 1 — Arbitrary Origin Reflection with Credentials

Suspicious pattern:

~~~http
GET /api/v1/me HTTP/1.1
Host: api.staging.example.test
Origin: https://untrusted-origin.test
Cookie: SESSION=[TEST_SESSION]
~~~

Server responds:

~~~http
HTTP/1.1 200 OK
Access-Control-Allow-Origin: https://untrusted-origin.test
Access-Control-Allow-Credentials: true
Vary: Origin
Content-Type: application/json

{"userId":"test-user-A","email":"test-only@example.test"}
~~~

**This indicates an untrusted origin is permitted to read credentialed responses.** To confirm cross-origin data exposure via an authorized test, verify:

1. **That origin is outside the organization's approved allowlist**.
2. The browser sends valid cookies/sessions or meaningful credentials during the test.
3. The browser actually exposes the sensitive JSON to scripts on that test origin.
4. No other active server control blocks the test scenario.
5. The response contains private data rather than public information.

### 7.1. Why Reflection Is Dangerous

Flawed policy code may look like:

~~~javascript
// Anti-pattern: never use for APIs serving private data:
res.setHeader("Access-Control-Allow-Origin", req.headers.origin);
res.setHeader("Access-Control-Allow-Credentials", "true");
~~~

Any external site's origin becomes **permitted** whenever an `Origin` header is present. **`Vary: Origin`** fixes cache partitioning only; it **does not make arbitrary `Origin` reflection safe**.

### 7.2. Distinguishing Valid vs. Invalid Origin Reflection

An app serving multiple trusted frontends may implement:

~~~text
if requestedOrigin ∈ exactTrustedOrigins:
    ACAO = requestedOrigin
else:
    omit ACAO
~~~

**Echoing an `Origin` after strict allowlist verification** is valid. The bug is **allowing everything** or loose matching. During triage, read the implementation and test whether **origins outside the list are echoed**.

## 8. Flaw 2 — Wildcard ACAO with Credentials: Misconfigured, Not Browser-Readable

Configuration:

~~~http
Access-Control-Allow-Origin: *
Access-Control-Allow-Credentials: true
~~~

For requests browsers treat as **credentialed**, the CORS spec **forbids wildcard ACAO**. Browsers block JavaScript from reading the response, reporting an error such as **Credential is not supported if the CORS header `Access-Control-Allow-Origin` is `*`**.

**Accurate conclusion:**

- This config is **incompatible with credentialed CORS** and should be fixed per API contract.
- **It does not prove cookie-authenticated data leaks to arbitrary websites.** Compliant browsers block response reads when credentials apply.
- However, the server **may still have received and executed the request**; for mutating endpoints, evaluate **CSRF/authorization** separately.
- For public endpoints, **`ACAO: *`** with **no ACAC** may be completely appropriate.

### 8.1. ACAO/ACAC Combination Matrix

| ACAO | ACAC | Request Credentials Mode | Cross-Origin JS Readable? | Assessment |
|---|---|---|---|---|
| **`*`** | Absent | `omit` | Yes if other CORS checks pass | Appropriate for public APIs |
| **`*`** | `true` | `include` | **No** per browser CORS | Misconfigured for credentialed CORS; not proof of body leak |
| Exact trusted origin | `true` | `include` | Yes, if cookies/tokens send and checks pass | Valid when origin is trusted |
| Exact untrusted origin | `true` | `include` | Likely yes | High risk with private data and working credential flow |
| Exact trusted origin | Absent | `include` | No in credentialed CORS | Missing ACAC or wrong client mode |
| No ACAO | Absent | `include`/`omit` | Denied to cross-origin JS | Typically right if API disallows CORS |
| **`null`** | `true` | `include` | Possible in matching opaque/`null` origins | Should not be allowed for sensitive data |
| Multiple origins in one header | `true` or absent | Any | Invalid ACAO syntax for browsers | Emit only one origin |

**Beyond ACAO/ACAC**, preflight, response headers, cookies, and browser policies can still block reads. The table covers core conditions, not a substitute for live testing.

## 9. Flaw 3 — Allowing `Origin: null`

Certain browser contexts produce an **opaque origin**, serialized in requests as:

~~~http
Origin: null
~~~

Examples involve sandboxed iframes, **`file:`**, or contexts created with opaque origins. If the server returns:

~~~http
Access-Control-Allow-Origin: null
Access-Control-Allow-Credentials: true
~~~

then diverse contexts **lacking a single stable website identity** may read data if credential flows permit. **Never treat `null` as `localhost` or a single trusted origin.**

### 9.1. Checks to Perform

- Is `null` in the allowlist?
- Does the server return `ACAO: null` with `ACAC: true` on private endpoints?
- Can a sandboxed test page owned by the test team read synthetic private content?
- Are cookies actually attached?
- Is there an exceptional product requirement for `null`? If so, is there a safer design alternative?

**Default recommendation:** never allow **`null`** on APIs serving private data. Any special requirement demands an explicit threat model and independent review rather than treating `null` like a domain.

## 10. Flaw 4 — Broken Allowlists via Substring, Regex, or Subdomain Matching

### 10.1. Substring Matching Is Insufficient

Anti-pattern:

~~~javascript
// Anti-pattern:
if (origin.includes("trusted.example.test")) {
  allow(origin);
}
~~~

This matches unrelated domains containing the substring. Similarly, checking **`endsWith("example.test")`** without a dot boundary or checking only hostname while ignoring scheme/port permits unintended origins.

**Should never match:**

~~~text
https://trusted.example.test.untrusted.test
https://nottrusted-example.test
http://trusted.example.test
https://trusted.example.test:8443
~~~

unless each origin is explicitly evaluated and allowlisted individually. These strings illustrate matching bugs, not real test targets.

### 10.2. Exact Origin Allowlist Comparison

For a finite configuration:

~~~text
Allowed:
  https://app.staging.example.test
  https://admin.staging.example.test

Denied:
  http://app.staging.example.test
  https://app.staging.example.test:8443
  https://app.staging.example.test.untrusted.test
  https://untrusted-origin.test
  null
~~~

**Verify scheme + host + effective port**, not domain names alone. For internationalized domain names (IDN), align parser/normalization with browser origin serialization rather than ad-hoc character regexes.

### 10.3. Wildcard Subdomains Also Carry Risk

A configuration like:

~~~text
https://*.example.test
~~~

may look reasonable, yet ask:

- Are all subdomains under equal trusted administrative control?
- Are there subdomains for **customer-hosted content**, user uploads, or blogs?
- Do any DNS records point to third-party services vulnerable to **subdomain takeover**?
- Are there stale staging, sandbox, or deprecated hosts rarely patched?
- Do iframes/workers/scripts on any subdomain run untrusted code?

If an **allowlisted subdomain runs attacker-controlled code**, CORS grants that code read access across the allowlisted scope. For sensitive credentialed APIs, an **explicit owner-tracked exact origin list** is safer than wildcard subdomains.

### 10.4. Redirects Do Not Create Trust

When browser fetches follow redirects, initial origin, final URL, preflight, and browser policy all affect outcomes; preflight + redirect handling also varies across browsers/versions. **Never conclude an origin allowlist is safe merely because a request redirected to login or another URL.**

In DAST, inspect all **in-scope** redirect targets. Never follow or active-scan unauthorized targets.

## 11. Public Resources vs. Private APIs Need Different Policies

Not all resources require identical CORS restrictions.

| Resource | Recommended Policy | Rationale |
|---|---|---|
| Public fonts or multi-site images | `ACAO: *` if suitable | Public content |
| Unauthenticated public lookup API | `ACAO: *`, no ACAC | Cross-origin public read is intentional |
| `/me`, `/profile`, invoices APIs | Finite origin allowlist, ACAC only when needed | User-specific data |
| Admin APIs | Restrict to trusted admin frontend; **authz still mandatory** | Prevent cross-origin reading of admin data |
| Login/logout endpoints | CORS matched to actual auth flow, never opened broadly | Complex cookie and CSRF/redirect interactions |
| Server-to-server APIs | Typically **no CORS needed** | CORS is a browser policy |
| Webhook receivers | Do not rely on CORS | Verify signatures, mTLS, auth, or shared secrets |
| Public OpenAPI/docs | Depends on sensitivity | Not all API docs are public |

**CORS must match genuine browser read requirements**, never acting as a service-wide toggle to silence frontend console errors.

### 11.1. One API Can Have Multiple CORS Policies

For example:

- **`/public/**`** allows wildcard without credentials.
- **`/api/**`** allows only specific app frontends.
- **`/admin/**`** allows only the separately managed admin UI.
- **`/internal/**`** emits no CORS headers and retains network/auth controls.

In gateways/Spring Security, confirm **path matching** is exact and **401/403/5xx error responses** do not accidentally inherit a broader policy than 200 responses. Inspect path rewrites and ingress rules too.

## 12. CORS Does Not Replace CSRF: What Is the Difference?

**Cross-Site Request Forgery (CSRF)** concerns a browser executing an unintended state-changing action using automatically attached credentials. **CORS** primarily governs **whether cross-origin scripts can read responses** and requires preflight for certain requests.

### 12.1. Why a “Browser CORS Error” Does Not Prove CSRF Prevention

A cross-origin simple `POST` can be **sent to and processed by the server** before the browser denies JavaScript access to the response. If the server relies on cookie sessions without enforcing CSRF tokens/`Origin`/`SameSite` per policy, the action can still execute.

~~~mermaid
sequenceDiagram
    participant X as Authorized cross-origin test page
    participant B as Browser
    participant A as Cookie-authenticated API
    X->>B: Send allowed test simple POST
    B->>A: Request reaches server
    A->>A: Check CSRF, authn, and authz
    A-->>B: Response, possibly lacking ACAO
    B-->>X: Blocks JS read if CORS fails
    Note over A: Without CSRF check, side effect may already have executed
~~~

**Anti-CSRF tests must verify side effects**, not just “`fetch` threw a `TypeError`.” A CORS-blocked response can mask a server-side mutation.

### 12.2. Proper Defenses for Cookie-Based APIs

- **CSRF tokens** or equivalent anti-CSRF mechanisms aligned with Spring Security and architecture.
- **`SameSite`** suited to login flows, never replacing CSRF when other attack paths exist.
- **`Origin`/`Referer`** or Fetch Metadata checks where suitable, explicitly handling absent headers.
- Mandatory authentication and authorization on all state-changing endpoints.
- Never use `GET` for side effects.
- Manage session lifetimes and role/tenant transitions.

### 12.3. Enabling CORS Does Not Bypass Login

Allowing an origin in ACAO **does not log the user in**. If the API returns 401 due to missing cookies, the browser may let the script read the 401 response when CORS allows, yet cannot access another user's data. **CORS governs browser cross-origin reads, not server-side business data authorization.**

## 13. CORS Is Also Not CSP, CORP, or COEP

Related browser mechanisms serve distinct purposes:

| Mechanism | Role | Does Not Replace |
|---|---|---|
| **SOP** | Limits cross-origin script reads | Backend authorization |
| **CORS** | Grants selective cross-origin reads via headers | CSRF, authn, authz |
| **CSP `connect-src`** | Restricts endpoints scripts on a **CSP-protected page** can connect to | CORS response policy on external APIs |
| **CORP** | Controls cross-origin no-cors resource loading | Credentialed `fetch` CORS |
| **COEP/COOP** | Cross-origin isolation policies for documents/resources | API-level authorization |
| **`SameSite` cookie** | Scopes cookies by site and request type | Origin allowlist |
| **Fetch Metadata** | Request-relationship signals (`Sec-Fetch-*`) | Comprehensive authz checks |

For instance, CSP on a trusted frontend prevents its scripts from contacting rogue endpoints, yet **does not fix an API emitting overly broad ACAO/ACAC to external frontends**. Conversely, strict CORS does not eliminate XSS inside an allowlisted frontend.

## 14. CORS Architecture in Java/Spring: Enforcing at the Right Layer

### 14.1. Spring MVC, Spring Security, and Processing Order

In Spring systems, CORS can be configured at:

- **`@CrossOrigin`** on controllers/methods.
- **`WebMvcConfigurer.addCorsMappings`** for routes.
- **`CorsFilter`** and **`CorsConfigurationSource`**.
- **Spring Security filter chain** via CORS integration.
- **API gateway/reverse proxy/CDN** injecting headers externally.

**Avoid conflicting multi-layer configs** where multiple components emit different ACAOs. Browsers require valid ACAO formatting; multiple layers risk duplicates or unsafe overrides. Assign a single **policy owner** and verify final responses past the gateway.

### 14.2. Spring Security Configuration with Exact Allowlists

Example for modern Spring MVC/Spring Security with trusted staging frontends and cookie/session APIs. Use separate policies for production; hostnames are illustrative:

~~~java
import java.util.List;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpMethod;
import org.springframework.web.cors.CorsConfiguration;
import org.springframework.web.cors.UrlBasedCorsConfigurationSource;
import org.springframework.web.filter.CorsFilter;

@Configuration
public class ApiCorsConfiguration {

    @Bean
    UrlBasedCorsConfigurationSource corsConfigurationSource() {
        CorsConfiguration cors = new CorsConfiguration();

        // Only owned and audited origins.
        cors.setAllowedOrigins(List.of(
            "https://app.staging.example.test",
            "https://admin.staging.example.test"
        ));

        // Enable only when frontend genuinely requires sending cookies/sessions.
        cors.setAllowCredentials(true);

        cors.setAllowedMethods(List.of("GET", "POST", "PATCH"));
        cors.setAllowedHeaders(List.of(
            "Content-Type",
            "X-CSRF-Token",
            "Authorization"
        ));

        cors.setExposedHeaders(List.of("X-Request-ID"));
        cors.setMaxAge(600L);

        UrlBasedCorsConfigurationSource source =
                new UrlBasedCorsConfigurationSource();
        source.registerCorsConfiguration("/api/**", cors);
        return source;
    }
}
~~~

And Spring Security chain (illustrative authorization only, not a full app):

~~~java
import static org.springframework.security.config.Customizer.withDefaults;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
class SecurityConfiguration {

    @Bean
    SecurityFilterChain apiSecurity(HttpSecurity http) throws Exception {
        http
            .securityMatcher("/api/**")
            .cors(withDefaults())
            .authorizeHttpRequests(auth -> auth
                .requestMatchers("/api/public/**").permitAll()
                .anyRequest().authenticated()
            );

        // For cookie-based mutating endpoints, configure CSRF
        // per architecture and client; never disable CSRF just because CORS exists.
        return http.build();
    }
}
~~~

**Conditions and limits of this example:**

- **Allowed origins** are an exact set; never copy request `Origin` into the allowlist.
- **`AllowCredentials=true`** applies only when a genuine credentialed CORS use case exists.
- **`"/api/**"`** covers only API paths; other routes require separate review.
- **`.cors(withDefaults())`** integrates Spring Security with the CORS source so preflight runs before session auth.
- Depending on Spring/Security versions, multiple `SecurityFilterChain`s or **`CorsConfigurationSource`** beans may need explicit wiring to avoid ambiguous autoconfiguration.
- **CSRF is not disabled** here; real configs require tokens or context-appropriate controls.
- Every endpoint still requires user/resource/tenant authorization; CORS grants zero business privileges.
- Verify final staging responses past ingress/gateway rather than relying solely on bean unit tests.

### 14.3. Why Default `@CrossOrigin` Can Be Overly Broad

In Spring, **`@CrossOrigin`** defaults allow broad origins, headers, and methods per mapping; **`allowCredentials` is off by default**. For unauthenticated public APIs, that may be fine. On user-specific data controllers, define explicit origin policies and understand Spring Security integration.

Pattern needing audit:

~~~java
@CrossOrigin
@GetMapping("/api/v1/me")
Profile me() { ... }
~~~

**Do not jump to “confirmed data leak”**, since ACAC, cookie flow, gateway, response, and threat model remain unchecked. Still, overly broad annotations on private-data controllers warrant policy and layered review.

### 14.4. `allowedOriginPatterns` Can Match More Broadly Than Intended

In Spring, **`allowedOrigins("*")` cannot combine with `allowCredentials=true`** to emit a wildcard for credentialed requests; the framework rejects it. **`allowedOriginPatterns`** matches patterns and can emit the **specific matched origin** even with credentials enabled.

Meaning:

~~~java
// Anti-pattern of overly broad trust boundary:
cors.setAllowedOriginPatterns(List.of("*"));
cors.setAllowCredentials(true);
~~~

**This is not equivalent to `ACAO: *`** which browsers block: it makes the server echo the **caller's exact origin** alongside `ACAC=true`, creating risk similar to arbitrary `Origin` reflection. Prefer finite **`allowedOrigins`** wherever possible; if patterns are strictly required, verify ownership of every matched domain and write negative tests.

### 14.5. Never Fix CORS Errors by Disabling Spring Security

An `OPTIONS` 401/403 must never lead to:

- Disabling the entire security filter chain.
- Setting **`permitAll()`** on every endpoint.
- Disabling CSRF globally on cookie-session apps.
- Allowing all origins, all methods, all headers, and credentials simultaneously.
- Enabling CORS on admin or internal endpoints that need no cross-origin access.

Fix **CORS/preflight filter ordering**, policies, and frontend configuration while keeping authn/authz/CSRF active on actual requests.

## 15. Gateway / Reverse Proxy / CDN: The Final Response Wins

Requests may traverse:

~~~mermaid
flowchart LR
    B["Browser"] --> G["CDN / reverse proxy"]
    G --> S["Spring Security / CORS layer"]
    S --> A["Controller / data access"]
    A --> S
    S --> G
    G --> B
    G -. "May add/override ACAO" .-> B
~~~

Common issues:

- Spring restricts to Frontend A, while the gateway **adds arbitrary ACAO**.
- Gateway emits an exact origin while backend emits wildcard, causing **duplicate headers**.
- CDN caches Origin A's response and serves it to Origin B due to missing **`Vary: Origin`** or cache keys.
- Reverse proxy path rewrites route **`/admin/**`** through **`/public/**`** CORS policy.
- Error pages/redirects carry different CORS headers than `200` responses.
- Staging CORS policy differs from production via env vars, requiring environment-specific tests.

**Inspect wire responses via DevTools/ZAP**, never inferring from one layer's config. Requests carrying unlisted origins must not have ACAO rewritten to match by the gateway.

### 15.1. Do Not Use CORS to Restrict Service-to-Service Traffic

Backend services, `curl`, mobile clients, or server scripts **are not constrained by browser CORS enforcement** like page JavaScript. To restrict internal APIs, enforce **authentication, authorization, network segmentation, mTLS, API gateway policies**, and logging.

### 15.2. Caching Private Data Requires User/Tenant Partitioning

**`Vary: Origin`** does not replace session/user/tenant cache isolation. For private responses, consider:

~~~http
Cache-Control: private, no-store
Vary: Origin
~~~

Exact headers depend on content and cache policy. If shared CDNs cache responses, inspect **cache keys**, caching rules, and identity segregation; valid CORS headers on a mis-cached response will not prevent cross-user leakage.

## 16. Safe CORS Test Plan Using Two Synthetic Origins

Use a staging sandbox containing:

- **Trusted frontend:** `https://app.staging.example.test`.
- **Trusted admin frontend:** `https://admin.staging.example.test`.
- **Untrusted test origin:** `https://untrusted-origin.test`, team-owned inside the sandbox.
- **Test API:** `https://api.staging.example.test`.
- **Accounts:** `test-user-A`, `test-admin`, sessions with synthetic data.
- **Read-only endpoints:** `GET /api/v1/me` or `/api/v1/public/info`.
- **Side-effecting endpoints:** test only if explicitly approved, with CSRF tokens and rollback.

**Never test on third-party websites.** Never build external sites collecting real data; use only a team-controlled test origin.

### 16.1. Target Matrix

| Case | Resource | Origin | Credentials | Expected |
|---|---|---|---|---|
| C01 | `/api/v1/public/info` | trusted | `omit` | Read succeeds |
| C02 | `/api/v1/public/info` | untrusted | `omit` | Permitted if public API uses wildcard |
| C03 | `/api/v1/me` | trusted | `include`, test cookie | Reads synthetic profile |
| C04 | `/api/v1/me` | untrusted | `include` | Script denied reading private data |
| C05 | `/api/v1/me` | untrusted | `omit` | Unauthenticated / denied private read |
| C06 | `/api/v1/me` | `Origin: null` | `include` | Denied private read |
| C07 | `/api/v1/me` | near-match subdomain | `include` | Denied private read |
| C08 | `/api/v1/me` | trusted HTTP instead of HTTPS | `include` | Denied cross-origin read |
| C09 | `/api/v1/me` | trusted wrong port | `include` | Denied cross-origin read |
| C10 | `/api/v1/profile` `PATCH` | trusted, preflight | `include` | Valid CORS preflight + authorized actual action |
| C11 | `/api/v1/profile` `PATCH` | untrusted, preflight | `include` | Preflight denied; browser skips actual request |
| C12 | simple `POST` test | untrusted | `include` if authorized | CSRF blocks side effect even if CORS blocks read |
| C13 | `/api/v1/me` | trusted, expired session | `include` | Rejected by authentication |
| C14 | `/api/v1/me` | trusted, lower role | `include` | Object/field authorization enforced |
| C15 | `/api/v1/me` | trusted | `include`, warm cache | No cross-origin/cross-user response bleed |

### 16.2. Security vs. Functionality Expectations

A solid test suite covers:

- **Positive:** legitimate frontend reads responses per contract.
- **Negative:** untrusted origins cannot read private responses in browsers.
- **Preflight:** allowed methods/headers succeed without bypassing actual authorization.
- **CSRF:** unauthorized state-changing requests are rejected on the server.
- **Cache:** requests from Origin A never leak cached responses to Origin B.
- **Regression:** legitimate use cases stay intact across config changes.

**Never close a finding merely because “untrusted origin `fetch` failed”** if it failed due to an expired session, missing cookie, or missing resource. Verify baselines and preconditions first.

## 17. Checking CORS with HTTP Clients: Useful, Yet Limited

You can use `curl` on staging to **observe which CORS headers the server returns** for a given `Origin`:

~~~bash
# Run strictly against organization-owned staging hostnames.
curl -i \
  -H "Origin: https://app.staging.example.test" \
  https://api.staging.example.test/api/v1/public/info
~~~

Compare with a simulated untrusted origin:

~~~bash
curl -i \
  -H "Origin: https://untrusted-origin.test" \
  https://api.staging.example.test/api/v1/public/info
~~~

And preflight:

~~~bash
curl -i -X OPTIONS \
  -H "Origin: https://app.staging.example.test" \
  -H "Access-Control-Request-Method: PATCH" \
  -H "Access-Control-Request-Headers: content-type,x-csrf-token" \
  https://api.staging.example.test/api/v1/profile
~~~

**Limitation:** `curl` can forge any **`Origin`** and **does not enforce browser CORS**. It prints HTTP responses even when ACAO is absent or invalid. Thus `curl` checks **server header behavior**, not whether a script on an untrusted origin can actually read data in a browser.

### 17.1. Never Put Real Cookies in CLI Tests

When testing authenticated responses, manage sandbox cookies/tokens via secret stores and secure runners; never hardcode literal tokens in scripts, shell history, or reports. Use only synthetic accounts, synthetic data, and read-only endpoints.

### 17.2. Why `Origin` May Be Absent

Not every HTTP request carries an `Origin` header. Browsers send `Origin` per Fetch/CORS rules; ordinary navigations or non-browser clients can differ. **Missing `Origin` on a `GET` does not prove CORS is broken.** Equally, backends must never treat the presence of `Origin` as proof of user authentication.

## 18. Testing in the Browser: The Authoritative CORS Check

A test page hosted on a **team-owned origin** can execute JavaScript `fetch` against staging APIs. Browser DevTools Network/Console reveal:

- Was preflight sent?
- Did the request carry `Cookie` (as displayed by DevTools per policy)?
- Which ACAO/ACAC headers did the API return?
- Did JavaScript receive a **`Response`** or reject with a CORS error?
- What body content could JavaScript actually read?
- Did redirects/401/403/caches invalidate the test?

### 18.1. Read-Only Script Template on Authorized Page

~~~javascript
async function checkCorsReadOnly() {
  const target =
    "https://api.staging.example.test/api/v1/me";

  try {
    const response = await fetch(target, {
      method: "GET",
      mode: "cors",
      credentials: "include",
      cache: "no-store"
    });

    // Never log bodies/PII/tokens to shared consoles.
    return {
      readable: true,
      status: response.status,
      contentType: response.headers.get("content-type")
    };
  } catch (err) {
    return {
      readable: false,
      errorClass: err?.name ?? "Error"
    };
  }
}
~~~

**Important:** Promise rejections can stem from **DNS/TLS/network/abort**, not solely CORS. Inspect DevTools, verify baselines, and check correlation IDs before concluding. When verifying leaks, use a **fixed synthetic test marker**, never dumping personal data or full JSON into logs.

### 18.2. Test Script on an Untrusted Origin

Run the same function from **`https://untrusted-origin.test`** in the sandbox. The test expects **not readable** for **`/api/v1/me`**, provided:

1. The browser logged `test-user-A` into the valid API.
2. Browser cookie policy is recorded rather than assuming credentials attached.
3. `/me` holds synthetic data restricted to User A's session.
4. Script actually executes from the test origin, not merely a spoofed `Origin` header.
5. No `POST`/`PATCH` or writes execute during read-only tests.

If user-specific data is readable from an untrusted origin, you have evidence of **impactful CORS misconfiguration**. If unreadable because cookies were blocked, record **not reproducible under current browser config** and continue reviewing policy.

## 19. Testing with OWASP ZAP Proxy and Conditional DAST

ZAP is helpful when testers need to:

- Inspect requests/responses and CORS headers in **History**.
- Intercept/modify **`Origin`** on requests to observe server responses.
- Send requests with a valid `Origin` alongside an invalid `Origin`.
- Verify **`OPTIONS` preflight**, ACAO/ACAC, and statuses/redirects.
- Detect duplicate ACAO emitted by gateway and backend.
- Correlate SAST backend config findings with runtime behavior.

**However, ZAP/`curl` are not browser CORS enforcement engines.** Replaying a request in ZAP reads the HTTP response even where browsers block JavaScript reads. Proving browser readability requires real browser verification.

### 19.1. Controlled Manual Workflow

1. Confirm ZAP Scope covers only team-owned staging hosts and test origins.
2. Create a test account and confirm `/api/me` returns the synthetic profile to a trusted browser.
3. Browse via ZAP and archive redacted baseline requests/responses.
4. Record CORS headers when `Origin` is a valid frontend.
5. Replay an equivalent request with an invalid `Origin` via authorized test tooling.
6. Compare ACAO/ACAC and `Vary`; determine whether the server reflects arbitrary `Origin` or checks an allowlist.
7. If risk signals appear, run a **browser origin test** with valid credentials to prove read behavior.
8. Test CSRF separately for approved state-changing requests; inspect server side effects.
9. Classify findings by evidence level and add regression tests.

### 19.2. ZAP Alert 40040

ZAP documentation defines **CORS Header (Scan Rule ID 40040)**, including variants like **CORS Misconfiguration**. Per reviewed docs, this rule sits under **Active Scan Rules beta**, with variants such as **40040-1**, **40040-2**, and **40040-3** carrying differing risk levels.

**Implications:**

- **Never assume Baseline Scan ran rule 40040**, since Baseline uses spider + passive scans.
- Verify whether the add-on/rule 40040 is installed, enabled in policy, and covered by active-scan authorization.
- Alerts describe relaxed CORS headers, while **real impact requires checking data sensitivity, credentials mode, and browser behavior**.
- Missing alerts may indicate **rule did not run, endpoints undiscovered, auth failed, or unsuitable responses**.
- Never auto-escalate every CORS finding to high risk if the API serves public, unauthenticated data.

**Never run Full Scan just to trigger CORS alerts** without active-testing authorization; start with read-only header checks and browser regressions.

### 19.3. Why Modifying `Origin` in ZAP Is Insufficient Alone

When ZAP edits **`Origin: https://untrusted-origin.test`** on a request originally sent from a trusted frontend, the server may reflect that origin. This reveals **server-side CORS policy flaws**, yet frontend JS is still running on the original origin. An independent browser test on the untrusted origin is needed to confirm script read access.

Therefore, separate report sections clearly:

~~~text
Server header observation:
  Did ACAO reflect an invalid Origin?

Browser enforcement observation:
  Could the untrusted test origin read the response?

Credential observation:
  Were cookies/sessions actually attached? Valid auth?

Data classification:
  Is content public or user-specific/tenant-specific?
~~~

## 20. SAST: Catching Dangerous CORS Configs Pre-Deploy

**SAST** inspects source/config for signals such as:

- **`Access-Control-Allow-Origin`** assigned directly from request **`Origin`** without an allowlist.
- **`allowCredentials(true)`** paired with **`allowedOriginPatterns("*")`**.
- Overly broad **`@CrossOrigin`** on user-specific data controllers.
- **`contains`/`endsWith`** string/regex matching used for origin validation.
- Conflicting or overriding multi-tier CORS configs (Spring + gateway).
- CORS policies accidentally applied to **`/admin`**, **`/internal`**, or endpoints needing no cross-origin browser access.
- Dynamic `Origin`-dependent responses cached without `Vary`, or private data lacking cache isolation.
- Unchecked environment/profile config divergence.

**Never treat a single static pattern as confirmed data exposure.** SAST lacks deployment visibility, real frontend origins, cookies, and gateway overrides.

### 20.1. Review-Only Semgrep Rule for Spring

Illustrative rule inventorying broad origin patterns:

~~~yaml
rules:
  - id: java-review-broad-cors-origin-pattern
    languages: [java]
    severity: WARNING
    message: >
      Review wildcard CORS origin patterns and whether
      credentialed or sensitive APIs are exposed.
    pattern-either:
      - pattern: $C.addAllowedOriginPattern("*")
      - pattern: $C.setAllowedOriginPatterns(List.of("*"))
~~~

**This is a narrow educational rule**—it omits other Java idioms (`Arrays.asList`, Kotlin, property files, gateways, annotations) and does not check `ACAC=true`. Validate with **`semgrep --validate`** and **`semgrep --test`** against CI fixtures before gating. Adjust patterns for other framework versions.

### 20.2. False Positives for the Rule Above

- Pattern applies strictly to **public** APIs rejecting credentials and serving public data.
- Broad origin patterns sit in an undeployed **test profile**.
- A verified downstream gateway enforces exact ACAO.
- The rule hits an unused factory/configuration bean.

Even so, if that same config serves user data with `ACAC=true`, inspect the browser credential flow carefully. Never disable the rule repository-wide due to one inapplicable case.

### 20.3. How CodeQL Helps

CodeQL analyzes code, configurations, and dataflows using **custom queries/models** for specific CORS patterns. **Never assume a single built-in query covers all CORS across frameworks, proxies, and browsers.** Record rule/query pack version, query ID, and modeled sources when using CodeQL.

During triage:

1. Identify which code actually sets **ACAO/ACAC**.
2. Trace **`Origin`** source and allowlist policy.
3. Verify conditions enabling credentials.
4. Check middleware/controller call paths and execution order.
5. Check gateway configs and env profiles invisible to SAST.
6. Verify runtime behavior with ZAP/browser tests.

**SAST finds potentially faulty configs; DAST/browsers prove real policy.**

## 21. False Positives, False Negatives, and Coverage Gaps

### 21.1. Typical False Positives

| Alert | Why It May Not Be a Flaw | How to Verify |
|---|---|---|
| `ACAO: *` on public assets | Data is intentionally public | Check data classification and credentials |
| `ACAO: *` + `ACAC: true` | Browsers block wildcard credentialed responses | Test in browser; inspect side effects/CSRF separately |
| Header reflects `Origin` | May echo only after strict allowlist check | Test origins outside allowlist |
| `@CrossOrigin` omits origins | Spring defaults `allowCredentials` to false | Check runtime/gateway and data sensitivity |
| Broad origin in test config | Not deployed to production | Trace build/profile and deployed artifact |
| CORS error due to `OPTIONS` 401 | Functional misconfiguration, not data leak | Check preflight/security chain ordering |
| `Access-Control-Expose-Headers` lists custom header | Header is only request ID, no secret | Inspect values and purpose |

### 21.2. False Negatives or Coverage Gaps

- Scanner tests only public endpoints, skipping **`/me`** and post-login APIs.
- Missing **cookies/sessions** or test browser blocking third-party cookies hides credentialed scenarios.
- ZAP Baseline skips active rule 40040.
- Policy lives in external CDN/gateway configs invisible to repo SAST.
- Allowlist uses wildcard subdomains while scanner never tests real untrusted subdomains.
- Response caches not warmed across alternating origins/users to detect cross-contamination.
- CORS headers vary across `200`, `302`, `401`, `403`, or `500` responses.
- API returns role/tenant-specific data while tests use only one account.
- Browser policy differs across profiles, extensions, or origin contexts.
- Routes use preflighted methods/headers while tests send only `GET`.
- One environment is tight while production profile is permissive.

**Distinction:** an unexecuted test or missing cookie is a **coverage gap/incomplete**; a verified defect missed by an active scanner/rule within its stated scope is a **false negative** for that tool.

### 21.3. Triage Labels

| Label | When to Use | Evidence |
|---|---|---|
| **Confirmed CORS exposure** | Untrusted origin actually reads private data in browser | Cookie path + ACAO/ACAC + response marker |
| **Risky CORS policy / needs hardening** | Overly broad allowlist without reproduced read impact | Config + `Origin` header diff |
| **Functional CORS failure** | Trusted frontend blocked by preflight/headers | DevTools, request/response, and policy |
| **False positive** | Rule misinterpreted public resource or browser rule | Code + runtime tests |
| **CSRF finding** | Unintended state mutation occurs | Server side effect, not just CORS error |
| **Coverage gap** | Untested origins/roles/endpoints/browsers/sessions | Matrix of missing tests |
| **Scanner incomplete** | Tool/add-on/auth/network error | Job status, logs |
| **Accepted risk** | Exception approved by owner | Owner, expiry, review conditions |

## 22. Scenarios Requiring Scrutiny in SPAs and Microservices

### 22.1. SPA Works in Dev Only Under Broad CORS

Dev frontends often run at **`http://localhost:3000`** against a separate HTTPS staging backend. Teams sometimes enable wildcards and `allowCredentials` to clear browser errors—and accidentally ship dev config to staging/prod.

**Solution:** separate exact `allowedOrigins` by environment and test config profiles/artifacts. For same-origin production frontends/APIs, consider a reverse proxy to eliminate cross-origin CORS altogether.

### 22.2. Both API Gateway and Backend Configure CORS

When gateway and service both emit ACAO, responses can carry duplicates or overridden policies. **Do not inspect headers solely in Spring unit tests**; verify final responses from the gateway. Designate one policy owner or guarantee deterministic merging and testing.

### 22.3. Microfrontends and Tenant Custom Domains

A SaaS platform may need to support numerous customer custom domains. Never resort to **`Origin: *` + credentials** or broad subdomain wildcards. Instead:

1. Manage domains per tenant with ownership verification.
2. Permit only registered/approved origins for that tenant and feature.
3. Prevent Tenant A from registering Tenant B's origin.
4. Enforce session, membership, and data isolation per tenant on the server.
5. Support origin revocation and expired/transferred domain cleanup.
6. Partition CORS caching cleanly per origin/tenant.
7. Test two synthetic tenants A/B with synthetic origins and data.

**CORS never replaces tenant isolation.** An allowed origin grants browser read access; object-level server authorization still determines what data the caller can see.

### 22.4. Private Network Access and Emerging Browser Features

Some browsers enforce tighter controls on public-site requests targeting private/localhost addresses, sometimes via **Private Network Access** preflights/headers. Support and behavior vary across browsers.

**Never rely on evolving browser mechanisms as the sole boundary protecting internal APIs.** Enforce network controls, authn/authz, and origin policies independently, and document browser versions in tests.

## 23. CI/CD: Testing CORS Behavior Rather Than Reading YAML Alone

~~~mermaid
flowchart TD
    P["Pull request"] --> A["Unit tests / config validation"]
    A --> S["SAST: Semgrep/CodeQL review"]
    S --> D["Deploy isolated staging"]
    D --> H["HTTP tests: Origin, preflight, ACAO/ACAC/Vary"]
    H --> B["Browser tests: trusted vs untrusted origins"]
    B --> C["Cookie/CSRF/authz & side effect checks"]
    C --> E{"Assertions and coverage met?"}
    E -- "No" --> F["Fix config/code + regression"]
    F --> P
    E -- "Yes" --> Z["Authorized DAST/ZAP, triage alerts"]
    Z --> G["Release quality gate + evidence"]
~~~

### 23.1. Responsibility Split

| Test Layer | What It Verifies | Blind Spots |
|---|---|---|
| **Static config tests** | Allowlists, credentials flags, path mappings | Misses runtime gateway overrides |
| **Semgrep/CodeQL** | Reflection patterns, broad origins, source→header | Lacks browser/cookie context |
| **HTTP integration tests** | Headers per `Origin`, preflight, error responses | Does not enforce SOP/CORS |
| **Browser E2E tests** | Whether JS reads response or browser blocks | Depends on browser/cookie profile |
| **Manual/active ZAP as authorized** | HTTP evidence, anomalous origin policies | Does not understand data sensitivity/CSRF automatically |
| **Security unit tests** | Authn/authz/CSRF/tenant isolation | Does not replace browser tests |
| **CDN/gateway tests** | Final edge headers and cache partitioning | Valid only for tested environment |

### 23.2. Minimum Regression Matrix

~~~text
Origins:
  trusted-app
  trusted-admin
  untrusted-external
  near-match-host
  null
  different-scheme
  different-port

Resources:
  public-info
  authenticated-profile
  user-specific-invoice
  admin-report
  mutating-profile-update

Credentials:
  omit
  include + valid test session
  include + expired test session

Requests:
  simple GET
  preflighted PATCH
  simple POST for separate CSRF test

Assertions:
  exact ACAO or absent ACAO as appropriate
  ACAC only where required
  Vary and cache policy correct
  browser readable only for approved origin
  authorization independent of CORS
  no unintended side effect
~~~

### 23.3. Release Gate Criteria

- **FAIL:** untrusted browser origin reads private data under authorized test conditions; or CSRF/authz tests prove unintended side effects.
- **FAIL/REVIEW per policy:** security-sensitive config uses reflection or broad wildcard patterns on credentialed APIs.
- **INCOMPLETE:** browser test lacked session, hit network errors, could not verify cookies, staging mismatched production config, or tool errored.
- **COVERAGE_GAP:** untested `null` origin, custom tenant domains, admin routes, error responses, or CDN caches.
- **PASS:** in-scope scenarios meet assertions with healthy scan coverage.
- **ACCEPTED_EXCEPTION:** exception has owner, rationale, scope, and expiry.

**Never treat “ZAP 0 alerts = PASS”** without verifying active rules, authentication, origin matrix, and actual response readability.

### 23.4. Evidence to Retain

- Commit/build and environment.
- Frontend/API origins, allowed origins policy, and policy owner.
- Browser/version, cookie policy, and test account role.
- Request `Origin`, method, CORS headers, status, and content type.
- JS readable/unreadable result with synthetic markers; exclude PII/tokens.
- Preflight request/response and cache `Vary`.
- CSRF side-effect test results where applicable.
- ZAP/rule version, SAST rule IDs, and false-positive triage.
- Coverage gaps list, owner, and deadline.

## 24. Reporting an Impactful CORS Finding

Reports should separate **configuration**, **browser evidence**, and **impact**:

~~~text
Finding: CORS-TEST-001
Environment: isolated staging
Build: commit-placeholder

API:
  GET /api/v1/me
  Sensitive response: test user's profile marker only

Trusted frontend origin:
  https://app.staging.example.test

Untrusted test origin:
  https://untrusted-origin.test
  Controlled by: authorized security test team

Observed server behavior:
  ACAO: [actual value]
  ACAC: [actual value]
  Vary: [actual value]

Browser test:
  Browser/version: [actual]
  credentials mode: include
  Cookie sent: [yes/no/unknown; no secret value]
  Script could read test marker: [yes/no/incomplete]

Assessment:
  confirmed exposure / risky policy / not reproducible / false positive

Remediation:
  exact allowlist for credentialed API
  no arbitrary Origin reflection
  authn/authz and CSRF separately verified
  cache Vary/Cache-Control checked

Evidence:
  sanitized request/response IDs, screenshots if allowed
  owner, date, regression test ID
~~~

**Never write “script could read: yes” solely because `curl` returned a body.** Readability must be proven in a real browser or verified CORS-enforcing environment.

## 25. Troubleshooting Misconfigurations

| Symptom | Possible Cause | Safe Diagnostic Step |
|---|---|---|
| `fetch` rejected while server returned `200` | Missing/mismatched ACAO, missing ACAC, `Origin` mismatch | Compare DevTools CORS response headers |
| `credentials: include` with `ACAO: *` blocked | Browsers forbid wildcards with credentials | Use explicit allowlist if credentials are required |
| `OPTIONS` returns `401` | Security filter rejects cookie-less preflight | Process CORS before session auth |
| `OPTIONS` returns `405` | Gateway/router does not handle preflight | Inspect route/`CorsFilter` |
| Preflight PASS, actual request `403` | Authorization or CSRF rejected actual request | Check authn/authz/CSRF; do not widen origins |
| Browser withholds cookie | `SameSite`, `Secure`, `Domain`/`Path`, third-party policy, credentials mode | Inspect DevTools cookie rejection details and profile |
| `curl` reads response, browser errors | `curl` ignores CORS | Run browser test with real origin |
| Untrusted `Origin` echoed | Broken allowlist or gateway rewriting ACAO | Trace final response path and code |
| Origins receive each other's responses | CDN/cache missing `Vary` or partitioning | Test caching with synthetic markers |
| `Origin: null` accepted | Overly permissive policy | Disallow `null` unless strictly required |
| Untrusted subdomain matches allowlist | Wildcard/regex/suffix bug | Compare exact origins, audit ownership |
| Dev SPA works, prod fails | Origin scheme/port/profile differs | Scope config per environment; test deployed build |
| Duplicate ACAO emitted | Both backend and gateway add ACAO | Assign single policy owner |
| JS cannot read custom header | Missing `Access-Control-Expose-Headers` | Expose only needed headers |
| Browser skips preflight after config change | Preflight cache `Max-Age` | Use clean test profile / verify cache |
| Action runs despite `fetch` CORS error | CORS blocked read after server processed simple request | Run CSRF/side-effect tests |
| ZAP silent on CORS | Beta active rule 40040 did not run or endpoint missed | Check add-ons/policy/coverage |
| ZAP flags CORS on public endpoint | Potential non-issue | Check data classification/credentials |
| CORS differs between `200` and `401` | Middleware/gateway error-handling gap | Test error responses explicitly |
| Allowed origin leaks other user's data | Authz/tenant isolation flaw separate from CORS | Test object-level authorization |

## 26. Common Misconceptions

**Misconception 1: CORS blocks all cross-origin HTTP requests.** False: CORS primarily governs browser cross-origin reads and preflights for specific requests. Backends must defend operations independently.

**Misconception 2: `ACAO: *` plus `ACAC: true` always leaks cookie data.** False: browsers reject credentialed responses with wildcard ACAO. It is a misconfiguration, not automatic confirmed data leakage.

**Misconception 3: Reflecting `Origin` is valid because the server echoes only what was sent.** True only if that origin passes a **strict allowlist**. Unvalidated reflection is dangerous.

**Misconception 4: `SameSite=Lax` stops cookies on all cross-origin requests.** False: cross-origin differs from cross-site; same-site subdomains can still send cookies per policy.

**Misconception 5: Enabling `ACAC=true` forces browsers to send cookies.** False: client credentials mode and browser cookie policy control transmission.

**Misconception 6: `OPTIONS` should require login like `GET`/`POST`.** Standard preflights exclude authentication cookies; process CORS before session auth while keeping actual requests authenticated and authorized.

**Misconception 7: Successful CORS preflight proves the endpoint allows `PATCH`.** False: it checks cross-origin method/header consent, not business permissions.

**Misconception 8: If the browser blocks reading the response, CSRF cannot happen.** False: servers can execute simple requests before the browser blocks reads.

**Misconception 9: A CORS error means the server returned no data.** False: the HTTP response may carry a body that the browser simply withholds from scripts.

**Misconception 10: `curl` with an `Origin` header behaves like a real website.** False: `curl` ignores SOP/CORS and sends arbitrary `Origin`s.

**Misconception 11: `@CrossOrigin` in Spring enables credentials automatically.** False by default; inspect `allowCredentials` and gateway layers.

**Misconception 12: Frontend CSP `connect-src` fixes API CORS flaws.** False: one page's CSP does not restrict external origins allowed by the API.

**Misconception 13: Allowing all organizational subdomains is always safe.** Consider user-controlled hosting, subdomain takeovers, staging hosts, and domain lifecycles.

**Misconception 14: `Vary: Origin` makes `Origin` reflection safe.** False: `Vary` governs caching, not origin validation.

**Misconception 15: Any SAST or ZAP CORS alert is automatically a severe leak.** Evaluate data sensitivity, credential flow, browser behavior, and actual scope.

## 27. Hands-On Exercises and Answers

### Exercise A — Wildcard ACAO and Credentials

**Scenario:** Server returns `ACAO: *` and `ACAC: true`. A cross-origin browser `fetch` with `credentials: include` throws `TypeError`, while `curl` reads the JSON.

**Question:** Can you report “other origins read cookie-authenticated data”?

**Answer:** **No.** `curl` does not enforce CORS; browsers block wildcards on credentialed CORS. Report a misconfiguration and verify CSRF/actual side effects separately; there is no proven browser read exposure.

### Exercise B — Server Reflects `Origin`

**Scenario:** `GET /me` with an untrusted `Origin` echoes that exact `Origin` in ACAO alongside `ACAC: true`. A sandbox browser with a valid session cookie sends the cookie and reads the user's synthetic private marker.

**Question:** Conclusion?

**Answer:** **Confirmed credentialed CORS exposure** for the synthetic data and tested endpoint/conditions. Fix the allowlist and verify all responses and cookie flows.

### Exercise C — `Origin: null`

**Scenario:** A private API returns `ACAO: null` and `ACAC: true`; a sandboxed `null`-origin browser context reads the test profile.

**Question:** Risk?

**Answer:** The server trusts opaque/`null` origins representing no single dedicated domain. Disallow `null` on private APIs and revisit design needs.

### Exercise D — Lookalike Subdomain

**Scenario:** Backend checks `origin.includes("trusted.example.test")`, allowing a longer attacker-controlled hostname.

**Question:** How should this be fixed?

**Answer:** Parse and compare exact scheme, host, and port against a finite allowlist—never substrings. Add negative tests for near-matches.

### Exercise E — `SameSite` and Cross-Origin

**Scenario:** Frontend at `app.example.test` and API at `api.example.test`, both HTTPS. `SameSite=Lax` cookies still attach to `fetch` with `credentials: include`.

**Question:** Is this contradictory?

**Answer:** No. Two origins can share a site; `SameSite` is not Same-Origin Policy. Proper CORS remains necessary.

### Exercise F — `OPTIONS` Returns `401`

**Scenario:** `PATCH` from a valid frontend always hits CORS errors. DevTools shows `OPTIONS` returning `401` because Spring Security demands a session.

**Question:** Should `permitAll()` be applied to the entire API?

**Answer:** No. Configure preflight handling before session auth via Spring Security CORS integration while keeping actual `PATCH` requests authenticated, authorized, and CSRF-protected.

### Exercise G — CSRF and Browser CORS Error

**Scenario:** A browser on an authorized test origin sends a simple `POST`; scripts cannot read the response due to missing ACAO, yet the sandbox database changes.

**Question:** Which check failed?

**Answer:** Potential **CSRF/authorization** flaw if the mutation violates policy. Blocking reads via CORS does not stop side effects. Verify CSRF tokens and identity checks.

### Exercise H — Public Font Asset

**Scenario:** A public font asset server returns `ACAO: *` with no ACAC.

**Question:** Is this CORS data exposure?

**Answer:** No, assuming the resource is genuinely public with no private data. This policy is likely appropriate.

### Exercise I — ZAP 40040 Reports Nothing

**Scenario:** CI runs only `zap-baseline.py` against the public homepage. The team concludes authenticated CORS is safe.

**Answer:** Incorrect. Rule 40040 is an active beta rule per reviewed docs; Baseline omits active rules and never reached authenticated endpoints. Record a coverage gap and test origins/cookies separately.

### Exercise J — Both Gateway and Backend Configure CORS

**Scenario:** Spring permits only `app.staging.example.test`, while the gateway reflects any `Origin` with `ACAC: true`.

**Question:** Where is the fix needed?

**Answer:** Designate one policy owner and verify final responses. The gateway expanded the trust boundary; correct Spring config alone cannot protect final edge responses.

### Exercise K — Bearer Token API

**Scenario:** An API accepts only Bearer tokens in `Authorization`. An untrusted origin gets ACAO access, yet scripts there lack the token.

**Question:** Is user data exposure confirmed?

**Answer:** Not yet. Check whether cookie auth, anonymous sensitive responses, separate token leaks, or compromised trusted origins exist; do not assume broad CORS alone steals Bearer tokens.

### Exercise L — CDN and `Vary`

**Scenario:** An API emits allowlisted ACAO, yet the CDN strips `Vary: Origin`. Users hit intermittent CORS errors once caches warm.

**Question:** Action?

**Answer:** Inspect final edge responses, `Vary`/caching policies, cache keys, and user-specific response caching. Fix cache rules and test alternating Origin A/B and user fixtures, not just ACAO.

## 28. Self-Assessment Questions

**Question 1.** What components make up an origin?

**Answer:** Scheme, hostname, and effective port.

**Question 2.** What does CORS primarily protect?

**Answer:** Controls when browsers allow JavaScript to read cross-origin responses, plus preflight checks for qualifying requests.

**Question 3.** When is `ACAO: *` appropriate?

**Answer:** When resources are intentionally public for any origin, usually without credentials; never use as default policy for user-specific APIs.

**Question 4.** Why does `ACAO: *` with `ACAC: true` fail to prove browser data exposure?

**Answer:** Browsers reject credentialed cross-origin reads when ACAO is wildcard.

**Question 5.** How does arbitrary `Origin` reflection differ from allowlist-based reflection?

**Answer:** Allowlists reflect only verified trusted origins; arbitrary reflection exposes responses to any origin.

**Question 6.** Does preflight send session cookies?

**Answer:** No, per standard CORS preflight; actual requests may attach cookies under credentials mode and browser policy.

**Question 7.** Does `SameSite=Lax` block every cross-origin `fetch`?

**Answer:** No, because cross-origin differs from cross-site. Evaluate schemeful site and cookie attributes.

**Question 8.** What is `Vary: Origin` used for?

**Answer:** Tells caches the response varies by `Origin`; it does not validate origins or users.

**Question 9.** Why doesn't `curl` reading JSON prove arbitrary-origin JavaScript can read it?

**Answer:** `curl` does not enforce browser SOP/CORS.

**Question 10.** Why doesn't CORS replace CSRF tokens?

**Answer:** Servers can process simple requests even when browsers block JavaScript from reading the response.

**Question 11.** In reviewed docs, what scan category does ZAP 40040 belong to?

**Answer:** Active Scan Rules beta; verify the rule/add-on is enabled and scanned the right endpoints.

**Question 12.** How do you verify a CORS finding involving user data?

**Answer:** Verify an untrusted origin, real credentials attached, matching ACAO/ACAC, browser JS reading synthetic data, and policy violation.

## 29. Checklist Before Concluding CORS Is Safe

- [ ] Defined frontend/API origins by **scheme + host + port**.
- [ ] Distinguished same-origin from same-site and cookie implications.
- [ ] Separated policies for public APIs versus private-data APIs where needed.
- [ ] Enumerated exact origins genuinely required by trusted frontends.
- [ ] Avoided arbitrary `Origin` reflection into ACAO.
- [ ] Disallowed `Origin: null` on private APIs unless explicitly justified and reviewed.
- [ ] Avoided ambiguous substring/regex/suffix matching.
- [ ] Avoided wildcard subdomains encompassing user- or third-party-controlled origins.
- [ ] Emitted a single valid origin or `*` (where valid) in ACAO—never comma-separated lists.
- [ ] Enabled `ACAC: true` strictly for approved credentialed cross-origin use cases.
- [ ] Understood wildcard ACAO + credentials is blocked by browsers; avoided false leak reports.
- [ ] Verified cookie `SameSite`/`Secure`/`Domain`/`Path` and browser third-party policies.
- [ ] Verified browser `fetch` credentials mode without assuming `include` guarantees cookies attach.
- [ ] Handled `OPTIONS` preflight prior to session auth where applicable while keeping actual requests protected.
- [ ] Confirmed `Access-Control-Allow-Methods`/`Headers` do not replace authorization.
- [ ] Restricted `Access-Control-Expose-Headers` strictly to headers needed by the frontend.
- [ ] Configured `Vary: Origin` and cache policies properly for dynamic responses.
- [ ] Verified CDN/gateway layers do not override Spring policies or emit duplicate ACAO.
- [ ] Checked CORS behavior across `200`, `30x`, `401`, `403`, and `5xx` responses.
- [ ] Tested valid, invalid, near-match, `null`, different-scheme, and different-port origins.
- [ ] Tested both simple `GET` and preflighted methods/headers.
- [ ] Verified actual browser response readability rather than substituting `curl`/ZAP.
- [ ] Used strictly synthetic accounts and markers when testing cookie-authenticated data.
- [ ] Verified CSRF/authorization and side effects separately when testing mutating actions.
- [ ] Triaged SAST findings by origin/credentials/data classification.
- [ ] Ran ZAP active 40040 only with approval, enabled add-on/rule, and scoped targets.
- [ ] Distinguished confirmed exposure, risky policy, functional failure, false positive, and incomplete.
- [ ] Redacted tokens/cookies/PII in reports, noting browser, config, commit, and environment.
- [ ] Maintained a regression matrix and CI/CD gates for CORS, CSRF, and authz.
- [ ] Never broadened permissions, enabled wildcards, or disabled Spring Security just to silence CORS console errors.

## References

- [MDN — Cross-Origin Resource Sharing (CORS)](https://developer.mozilla.org/en-US/docs/Web/HTTP/Guides/CORS) — SOP, preflight, credentialed requests, browser behavior.
- [MDN — CORS Configuration](https://developer.mozilla.org/en-US/docs/Web/Security/Practical_implementation_guides/CORS) — applying CORS by data sensitivity and allowlists.
- [MDN — Access-Control-Allow-Origin](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Access-Control-Allow-Origin) — syntax, wildcards, `null`, and `Vary`.
- [MDN — Access-Control-Allow-Credentials](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Access-Control-Allow-Credentials) — credentialed response mechanics and `true`.
- [MDN — CORS Wildcard Credentials Error](https://developer.mozilla.org/en-US/docs/Web/HTTP/Guides/CORS/Errors/CORSNotSupportingCredentials) — why wildcards fail with credentials.
- [WHATWG — Fetch Living Standard](https://fetch.spec.whatwg.org/) — CORS protocol, fetch credentials mode, and preflight.
- [Spring Framework — CORS](https://docs.spring.io/spring-framework/reference/web/webmvc-cors.html) — `@CrossOrigin`, `allowedOrigins`, `allowedOriginPatterns`, and `allowCredentials`.
- [Spring Security — CORS](https://docs.spring.io/spring-security/reference/servlet/integrations/cors.html) — preflight before auth and `CorsConfigurationSource`.
- [OWASP — Cross Site Request Forgery Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Cross_Site_Request_Forgery_Prevention_Cheat_Sheet.html) — CSRF vs. CORS.
- [OWASP — Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html) — server-side authorization.
- [OWASP Web Security Testing Guide](https://owasp.org/www-project-web-security-testing-guide/) — web security testing workflows.
- [OWASP ZAP — CORS Header Rule 40040](https://www.zaproxy.org/docs/alerts/40040/) — active beta CORS rule and variants.
- [OWASP ZAP — Alert Details](https://www.zaproxy.org/docs/alerts/) — checking risk/type/status of active rules.
- [Semgrep Documentation](https://semgrep.dev/docs/) and [CodeQL Documentation](https://codeql.github.com/docs/) — SAST/custom rules complementing DAST.

**Key takeaway:** CORS is meaningful only in terms of **which Origin the browser permits to read which response, under what real credentials**. **`ACAO: *`** can be valid for public APIs; **`ACAO: *` + `ACAC: true`** is blocked by browsers in credentialed CORS, whereas **arbitrary `Origin` reflection + `ACAC: true`** can leak data if cookies and browser policies allow. Accurate evaluation requires checking **Origin/allowlists, preflight, credentials mode, `SameSite`, caching, browser enforcement, and separate authz/CSRF**. SAST (Semgrep/CodeQL) flags suspicious configs; DAST (ZAP) and browser tests verify real responses, backed by regression and coverage gates in CI/CD.
