# Testing HTTP security headers

HTTP security headers are response headers that instruct browsers to enforce protective policies for web pages and resources. They can restrict script sources, prevent unauthorized page framing, control referrers, enforce HTTPS connections, limit hardware feature access, and determine how browsers process content types or cross-origin resources.

Header testing verifies that security configurations actually reach the browser and apply to the right responses. Seeing a header in application config does not prove it is delivered through a CDN, reverse proxy, or gateway. Likewise, seeing headers on the homepage does not guarantee login routes, APIs, error pages, file downloads, and redirect responses carry proper policies.

In the browser security module, header testing connects mechanisms such as CSP, Trusted Types, HSTS, Same-Origin Policy, CORS, CORP/COEP, cookies, and clickjacking to actual browser behavior. The goal is verifying policies against product requirements, catching missing or conflicting configurations, and ensuring deployment changes do not weaken security boundaries.

After this lesson, you can:

- Build a header matrix by response type and security requirement.
- Inspect response headers using DevTools, `curl`, and automated tests.
- Evaluate CSP, HSTS, `X-Content-Type-Options`, `frame-ancestors`, `Referrer-Policy`, and `Permissions-Policy`.
- Test cross-origin headers such as COOP, COEP, CORP, and CORS when architecture requires them.
- Verify cookies, caching, redirects, error responses, and static resources in proper context.
- Integrate header tests into CI/CD and re-verify after deployment.

## 1. Scope and testing principles

### 1.1. Inspecting response headers

HTTP requests carry request headers and response headers. When testing security headers, the focus is normally response headers returned by servers or intermediaries. Example:

```http
HTTP/1.1 200 OK
Content-Type: text/html; charset=utf-8
Strict-Transport-Security: max-age=31536000; includeSubDomains
X-Content-Type-Options: nosniff
Referrer-Policy: strict-origin-when-cross-origin
Content-Security-Policy: default-src 'self'; object-src 'none'; base-uri 'self'; frame-ancestors 'none'
```

The values above illustrate one baseline. Real policies must align with how the application loads scripts, embeds frames, calls APIs, shares resources, and serves content. Never copy samples verbatim into production without evaluating compatibility.

### 1.2. Test by response, not only by domain

A website produces many response types and paths. Define scope before writing tests:

| Response type | Examples | What to verify |
|---|---|---|
| HTML document | Homepage, login, profile, admin pages | CSP, HSTS, frame protection, `Referrer-Policy`, `Permissions-Policy` |
| JSON API | `/api/profile`, `/api/orders` | CORS if cross-origin, cache policy, `Content-Type`, anti-sniffing header where appropriate |
| Redirect | HTTP to HTTPS, legacy route to new route, login redirect | Destination, status, headers applied on redirect response and final response |
| Error pages | `401`, `403`, `404`, `429`, `500` | No data leaks; required protective headers still sent |
| Static resources | JS, CSS, fonts, images | Accurate MIME, `nosniff`, cache policy, CORS if shared |
| Downloads | PDF, CSV, user-downloaded files | `Content-Type`, `Content-Disposition`, cache, and content-opening policy |

Headers may be added at the application, web server, CDN, WAF, or reverse proxy. Inspect the final response received by the browser because multiple layers can add, strip, or overwrite headers.

### 1.3. Establish an evidence-based baseline

Before testing, build a requirements table specifying:

- Routes or route groups to test.
- Expected response types and valid HTTP statuses.
- Required headers and expected values or directives.
- Approved exceptions with rationale, owner, and review date.
- Target environment: local, staging, or production.

Not every header belongs on every response. For instance, HSTS applies only over HTTPS; an HTML document's CSP differs from policies for JSON APIs; `Access-Control-Allow-Origin` is needed only when resources are shared cross-origin. Tests must reflect design rather than blindly checking a fixed header list.

## 2. General testing workflow

```mermaid
flowchart TD
    A[Select route and response type] --> B[Define baseline]
    B --> C[Collect actual response]
    C --> D[Check headers and values]
    D --> E{Meets requirements?}
    E -- Yes --> F[Run regressions and browser tests]
    E -- No --> G[Classify missing / invalid / conflicting]
    G --> H[Fix at appropriate config layer]
    H --> C
    F --> I[Add to CI and verify post-deploy]
```

Follow this sequence:

1. Select representative routes and actions, including public pages, authenticated pages, and pages with embedded content.
2. Document expected responses and policies for each route.
3. Collect response headers using the Network panel or CLI tools.
4. Check presence, syntax, and semantic meaning of values.
5. Check redirects, error responses, caches, and related secondary hosts.
6. Run automated tests and browser behavioral tests.
7. Fix configuration at the right response-generating layer, then re-run all related checks.
8. Repeat on the post-deploy environment to catch discrepancies from CDNs, proxies, or production config.

## 3. Collecting headers with DevTools

Open the target page, open DevTools, and select **Network**. Enable **Preserve log** if redirects must be observed, then reload the page. Select the **document** request to inspect the HTML document's headers.

In the **Headers** tab, focus on:

- **General**: Request URL, Request Method, Status Code.
- **Response Headers**: actual headers received by the browser.
- **Request Headers**: `Origin`, `Cookie`, `Referer`, and relevant input headers.

Inspect every document request, not just the first one. If the page redirects from HTTP to HTTPS, read both the redirect response and the final HTTPS response. If HTML loads via a CDN while APIs use another host, inspect APIs and assets on that host separately.

Points to note:

- Browsers may display header names with varying letter casing; HTTP field names are case-insensitive.
- A header may appear multiple times. For CSP, multiple policies apply simultaneously and each adds constraints; do not assume values merge into a broader policy.
- If DevTools shows headers from memory cache, disk cache, or a Service Worker, identify where the observed response originated.
- For cookies, use the **Cookies** tab to see why a cookie was sent or excluded. `Set-Cookie` cannot be read by JavaScript via `response.headers` in the browser.

## 4. Collecting headers with curl

`curl` displays status and response headers from a specific machine. To send a `GET` and print only headers:

```bash
curl -sS -D - -o /dev/null https://app.example.test/
```

On Windows PowerShell, call `curl.exe` explicitly to avoid the `curl` alias:

```powershell
curl.exe -sS -D - -o NUL https://app.example.test/
```

To observe a redirect chain:

```bash
curl -sS -L -D - -o /dev/null http://app.example.test/
```

With `-L`, `curl` follows redirects and prints header blocks along the way. Inspect each block to identify which response sent which headers. To inspect only the initial response, omit `-L`.

Notes when using `curl`:

- `-I` sends `HEAD`; servers may handle `HEAD` differently from `GET`. Use `GET` with `-D - -o /dev/null` when testing `GET` responses.
- `curl` does not enforce CSP, Same-Origin Policy, CORS, cookie policies, or Service Workers like browsers do.
- Results depend on DNS, proxies, trust stores, and the machine's network.
- Never use `-k`/`--insecure` to skip TLS verification during production checks; that option hides certificate error evidence.
- Never pass tokens, cookies, or signed URLs into commands saved in shell history.

## 5. Testing Content-Security-Policy

CSP restricts resource sources and certain document behaviors. When testing, verify the policy is delivered via an HTTP response header on the right HTML document and is in enforcing mode.

### 5.1. Checking enforcing headers

Example policy:

```http
Content-Security-Policy: default-src 'self'; script-src 'self' 'nonce-r4nd0m'; object-src 'none'; base-uri 'self'; frame-ancestors 'none'; connect-src 'self' https://api.example.test
```

Verify:

- An enforcing `Content-Security-Policy` is present, not solely `Content-Security-Policy-Report-Only`.
- `object-src 'none'` if the app does not need plugin objects.
- `base-uri` is restricted to mitigate unintended base URL changes.
- `frame-ancestors` accurately reflects where embedding is permitted.
- `script-src` uses nonces or hashes when inline scripts are needed; nonces must be unpredictable and freshly generated per response.
- `connect-src` allows only endpoints the application genuinely needs.
- Neither `unsafe-eval` nor `unsafe-inline` is present without an approved compatibility rationale.

Do not check solely for the string `default-src 'self'`. Specific directives can broaden sources for scripts, styles, images, fonts, workers, frames, or connections. Evaluate the policy per resource type.

### 5.2. Distinguishing enforcing and Report-Only

`Content-Security-Policy-Report-Only` reports violations without blocking resources under that policy. It is useful when trialing a new policy. When testing production, confirm the protective policy is delivered via `Content-Security-Policy`.

An enforcing policy and a Report-Only policy can be sent simultaneously. These two headers serve distinct roles; the presence of Report-Only does not replace an enforcing policy.

### 5.3. Checking nonces and hashes

If `script-src` uses nonces, confirm the header nonce matches the `nonce` attribute of legitimate scripts in the HTML, is regenerated per response, and is not reused across caches in ways that leak or repeat nonces. Never assert a static nonce value in production tests; check format, presence, and correlation between header and HTML.

For hash sources, confirm hashes match the exact allowed script/style contents. Changing one character in an inline script breaks the hash match.

### 5.4. Testing CSP behavior in the browser

Create staging tests confirming scripts from disallowed origins are blocked, legitimate scripts still execute, and Console logs expected violations. Use test data rather than placing exploit payloads into production. Test iframes, workers, WebSockets, and APIs as well if the app uses them.

Trusted Types are normally enabled via CSP, for example:

```http
Content-Security-Policy: require-trusted-types-for 'script'; trusted-types app
```

Header tests confirm this directive is present; enforcement testing requires additional browser tests proving dangerous DOM sinks reject strings not passed through a valid Trusted Types policy.

## 6. Testing HSTS

HTTP Strict Transport Security instructs browsers to use HTTPS for the host for a specified duration. Sample header:

```http
Strict-Transport-Security: max-age=31536000; includeSubDomains
```

Verify:

- The header is sent on HTTPS responses.
- `max-age` is greater than 0 and meets the organization's baseline duration.
- `includeSubDomains` is enabled only when every covered subdomain reliably supports HTTPS.
- `preload` is used only when the organization satisfies preload criteria and plans to maintain HTTPS across the entire scope.
- Never expect browsers to honor HSTS from insecure HTTP responses.

`max-age=31536000` is commonly used as a one-year strict baseline, though domain scope must be evaluated before enabling. An older subdomain supporting only HTTP can be impacted if `includeSubDomains` is enabled on the parent domain.

To test, access endpoints over HTTPS and inspect response headers. Do not test only HTTP-to-HTTPS redirects: redirects are server behavior, whereas HSTS is a browser-remembered policy after receiving the header over HTTPS. When testing remembered behavior, use a clean test browser profile or isolated test environment.

## 7. Testing MIME and X-Content-Type-Options

`X-Content-Type-Options: nosniff` instructs browsers not to interpret certain responses as a different content type than the declared MIME type. This header is especially important when serving scripts and stylesheets.

```http
X-Content-Type-Options: nosniff
Content-Type: text/javascript; charset=utf-8
```

Verify:

- `X-Content-Type-Options` has value `nosniff`.
- JavaScript is served with a valid JavaScript MIME type.
- CSS is served with `text/css`.
- JSON APIs return `application/json` or an appropriate JSON media type.
- File downloads have accurate `Content-Type` and appropriate `Content-Disposition`.
- Untrusted uploads are never served from the application origin with executable MIME types.

`nosniff` does not replace upload content inspection, authorization, or origin isolation. For HTML, SVG, and formats with active content, evaluate how files are opened/embedded and their origin. Check MIME types on actual responses, including after passing through a CDN.

## 8. Testing anti-clickjacking protections

Clickjacking abuses page framing to trick users into interacting unintentionally. Two common response mechanisms are CSP `frame-ancestors` and the legacy `X-Frame-Options` header.

Example disallowing framing:

```http
Content-Security-Policy: frame-ancestors 'none'
X-Frame-Options: DENY
```

When allowing only the same origin:

```http
Content-Security-Policy: frame-ancestors 'self'
X-Frame-Options: SAMEORIGIN
```

Verify:

- `frame-ancestors` is sent via HTTP response headers; `<meta>` tags cannot replace this directive.
- The ancestor list matches product needs without unnecessary broad wildcards.
- `X-Frame-Options` does not conflict with compatibility policy.
- Sensitive routes, login pages, and admin pages all carry appropriate policies.

In modern browsers, CSP `frame-ancestors` takes precedence over `X-Frame-Options` when both are supported. Tests should verify the active CSP policy while retaining `X-Frame-Options` if older browsers require support per baseline.

Test behavior using a cross-origin test page attempting to embed the target page in an iframe. Confirm the browser blocks embedding per policy with no unintended exceptions. Never run this against real transaction pages or real accounts.

## 9. Testing Referrer-Policy

`Referrer-Policy` determines how much URL information is sent in the `Referer` header during navigations or subresource fetches.

Common baseline example:

```http
Referrer-Policy: strict-origin-when-cross-origin
```

Valid values include `no-referrer`, `same-origin`, `origin`, `strict-origin`, `origin-when-cross-origin`, `strict-origin-when-cross-origin`, and `no-referrer-when-downgrade`. `unsafe-url` can leak full paths and query strings and should be avoided unless explicitly required.

Test by navigating from a test page to an endpoint under your control and inspecting the received `Referer` header. Verify:

- Same-origin carries the level of detail required.
- Cross-origin receives only minimal necessary information.
- HTTPS-to-HTTP downgrades do not leak full source URLs.
- Query strings containing sensitive data are not sent to third parties.

The response header sets the document's default policy; applications may also set per-element or per-request policies. Inspect final behavior rather than solely checking the header value.

## 10. Testing Permissions-Policy

`Permissions-Policy` restricts documents and frames from using specific browser features such as camera, microphone, geolocation, fullscreen, payment, or clipboard depending on supported features.

Example permitting only certain features on the same origin:

```http
Permissions-Policy: camera=(), microphone=(), geolocation=(self), fullscreen=(self)
```

Testing must reflect features the application actually uses:

- Disable unneeded features.
- Restrict allowlists to required origins.
- Define policies for iframes and delegated permissions.
- Verify features are denied in the browser when disallowed by policy.

Do not apply one template policy string across all apps. Browser-supported syntax and directive lists evolve; check compatibility documentation before adding new directives to baselines. `Permissions-Policy` also does not replace user permission prompts or OS permissions.

## 11. Testing cross-origin headers

Some applications must share cross-origin resources or enable cross-origin isolation. These headers must be tested together per architecture because they affect resource embedding and cross-window communication.

### 11.1. CORS response headers

Example allowing a specific origin to read an API:

```http
Access-Control-Allow-Origin: https://app.example.test
Access-Control-Allow-Methods: GET, POST
Access-Control-Allow-Headers: Content-Type, X-CSRF-Token
Access-Control-Allow-Credentials: true
Vary: Origin
```

Test:

- Allowed origins match scheme, host, and port exactly.
- Disallowed origins do not receive broadened CORS responses.
- With credentials, never use `Access-Control-Allow-Origin: *`.
- `OPTIONS` preflight permits only required methods and request headers.
- Actual responses also include appropriate CORS headers.
- When echoing dynamic origins, `Vary: Origin` is configured so caches distinguish origins.

CORS does not authenticate users, authorize resources, or prevent CSRF. Tests must verify the server still enforces identity, permissions, and anti-CSRF tokens on state-changing actions.

### 11.2. COOP, COEP, and CORP

Common headers:

```http
Cross-Origin-Opener-Policy: same-origin
Cross-Origin-Embedder-Policy: require-corp
Cross-Origin-Resource-Policy: same-origin
```

- **COOP** controls whether a document shares a browsing context group with cross-origin windows and affects `window.opener` relationships.
- **COEP** requires cross-origin resources loaded into a document to meet sharing conditions.
- **CORP** lets resource owners restrict which cross-origin contexts may load that resource.

Enable strict configurations only when the application needs them and third-party resources are prepared. Cross-origin isolation typically requires COOP `same-origin` alongside COEP `require-corp` or another browser-supported mode. Verify in the browser via `window.crossOriginIsolated` and confirm required resources still load.

CORP is typically placed on shared resource responses, whereas COEP and COOP apply to documents. Do not enforce identical values across every route and resource.

## 12. Testing cookie and cache headers

### 12.1. Set-Cookie

Session cookies need attributes matching the authentication model. Example:

```http
Set-Cookie: __Host-session=<opaque>; Path=/; Secure; HttpOnly; SameSite=Lax
```

Check:

- Session cookies carry `Secure` when served over HTTPS.
- Authentication cookies carry `HttpOnly` if JavaScript does not need to read them.
- `SameSite` fits navigation flows and login architecture.
- Cookies have minimal necessary `Domain` and `Path` scope.
- `__Host-` prefix satisfies conditions: `Secure`, `Path=/`, no `Domain`.
- Cookie lifetime aligns with session and logout policies.

`Set-Cookie` is a sensitive response header. Never record cookie values in test reports. In browser JavaScript, `Set-Cookie` is a forbidden response header unreadable via Fetch API; inspect it via the Network panel or server-side tools. When automating in Node, use APIs returning individual `Set-Cookie` values if supported by the runtime rather than splitting comma-joined strings, because `Expires` also contains commas.

### 12.2. Cache-Control

Cache headers must reflect response sensitivity:

```http
Cache-Control: no-store
```

`no-store` suits sensitive responses that must avoid caching. `no-cache` allows storage yet requires revalidation before reuse. Static assets with content-hashed filenames can use `public, max-age=31536000, immutable` if contents are genuinely immutable per URL.

Test by response type:

- Account pages and APIs carrying personal data: forbid shared caching across users; verify appropriate `private`/`no-store` policies.
- Version-hashed public assets: verify long cache lifetimes and URL changes when content updates.
- Responses varying by cookies or request headers: inspect `Vary` and CDN configuration to avoid serving one user's response to another.
- Redirects and error responses: check cache policies separately to avoid caching error pages or session-bearing responses.

Do not apply `no-store` mechanically to every resource; that hurts performance. Equally, never use `public` on private responses just to boost cache hits.

## 13. Automated tests with Node.js

Node.js built-in `node:test` and `fetch` can verify baseline responses from staging. The example below checks several HTML routes. Adapt routes and assertions to your application.

Create `header.test.mjs`:

```javascript
import test from "node:test";
import assert from "node:assert/strict";

const baseUrl = new URL(process.env.BASE_URL ?? "https://app.example.test");
const htmlRoutes = ["/", "/login", "/account"];

function parseDirectives(policy) {
  const directives = new Map();
  for (const part of policy.split(";")) {
    const tokens = part.trim().split(/\s+/).filter(Boolean);
    if (tokens.length === 0) continue;
    const name = tokens[0].toLowerCase();
    assert.equal(directives.has(name), false, `Duplicate CSP directive: ${name}`);
    directives.set(name, tokens.slice(1).join(" "));
  }
  return directives;
}

for (const route of htmlRoutes) {
  test(`security headers: ${route}`, async () => {
    const response = await fetch(new URL(route, baseUrl), { redirect: "follow" });
    assert.equal(response.status, 200);
    assert.match(response.headers.get("content-type") ?? "", /^text\/html\b/i);

    assert.equal(
      response.headers.get("x-content-type-options")?.toLowerCase(),
      "nosniff"
    );

    const csp = response.headers.get("content-security-policy");
    assert.ok(csp, "An enforcing Content-Security-Policy header is required");
    const directives = parseDirectives(csp);
    assert.equal(directives.get("object-src"), "'none'");
    assert.ok(directives.has("base-uri"));
    assert.ok(directives.has("frame-ancestors"));

    const referrerPolicy = response.headers.get("referrer-policy");
    assert.ok(referrerPolicy, "Referrer-Policy must be present");
    assert.notEqual(referrerPolicy.toLowerCase(), "unsafe-url");

    if (baseUrl.protocol === "https:") {
      const hsts = response.headers.get("strict-transport-security") ?? "";
      const maxAge = hsts.match(/(?:^|;)\s*max-age=(\d+)/i);
      assert.ok(maxAge, "HSTS max-age must be present on HTTPS");
      assert.ok(Number(maxAge[1]) >= 31536000, "HSTS max-age must meet the one-year baseline");
    }
  });
}
```

Run tests against a staging URL:

```bash
BASE_URL=https://staging.example.test node --test header.test.mjs
```

In PowerShell:

```powershell
$env:BASE_URL = "https://staging.example.test"
node --test header.test.mjs
```

This example assumes HTML routes return status `200`, use a single CSP header, and enforce a one-year HSTS baseline. If the application uses multiple CSP policies, redirect pages, or authenticated routes, extend the tests to check each response against its real contract. Do not force identical policies onto all routes if clear product reasons exist.

### 13.1. Automating CORS preflight checks

A server-side test can send `OPTIONS` with `Origin` and `Access-Control-Request` headers to verify configuration:

```javascript
import assert from "node:assert/strict";

const apiUrl = process.env.API_URL ?? "https://api.example.test/profile";
const appOrigin = process.env.APP_ORIGIN ?? "https://app.example.test";

const response = await fetch(apiUrl, {
  method: "OPTIONS",
  headers: {
    Origin: appOrigin,
    "Access-Control-Request-Method": "POST",
    "Access-Control-Request-Headers": "content-type"
  }
});

assert.ok([200, 204].includes(response.status));
assert.equal(response.headers.get("access-control-allow-origin"), appOrigin);
assert.match(response.headers.get("access-control-allow-methods") ?? "", /\bPOST\b/i);
assert.match(response.headers.get("access-control-allow-headers") ?? "", /\bcontent-type\b/i);
assert.equal(response.headers.get("access-control-allow-credentials"), "true");

const vary = (response.headers.get("vary") ?? "").toLowerCase().split(",").map(v => v.trim());
assert.ok(vary.includes("origin"), "Dynamic origin responses should vary by Origin");
```

This test verifies the API's preflight response. Browser integration tests are still required to verify that browsers send preflight under the right conditions, handle credentials/cookies, and permit or deny JavaScript response reads as expected.

## 14. Browser testing and CI/CD integration

Node or `curl` header tests confirm what the server returns. They do not prove browsers enforce policies across all flows. For policies affecting browser behavior, integration testing is required.

Scenarios to include:

| Scenario | Expected result |
|---|---|
| Main HTTPS page | HSTS and baseline document headers present |
| Script outside CSP allowlist | Blocked; Console records violation |
| Legitimate script with nonce/hash | Executes per policy |
| Page framed from disallowed origin | Frame blocked by `frame-ancestors`/XFO |
| Cross-origin navigation | `Referer` contains no data exceeding policy |
| API preflight from allowed origin | `OPTIONS` and actual response carry matching headers |
| API from disallowed origin | JavaScript cannot read response; server still enforces authz/CSRF |
| Mismatched-MIME resource with `nosniff` | Browser refuses processing in requested context |
| `403` or `500` error routes | No stack trace leaked; required protective headers present |
| Offline page via Service Worker | Fallback works properly without serving another user's cached data |

In the CI/CD pipeline:

1. Run header tests on builds or integration environments.
2. Run browser tests for CSP, framing, CORS, and directly enforced policies.
3. Run staging checks once reverse proxy/CDN configurations are applied.
4. Store pass/fail results, routes, and sanitized header values.
5. Re-run after changes to web servers, CDNs, WAFs, gateways, frameworks, or domains.

Tests must not dump full response bodies or cookies into CI logs. On failure, print only header names, routes, and values stripped of sensitive data.

## 15. Misconfigurations and warning signs

| Issue | Impact | How to check |
|---|---|---|
| Headers present only on homepage | Sensitive routes may lack protection | Test full route and response matrix |
| CSP only in Report-Only | Violating resources still load | Verify enforcing CSP header |
| CSP has `unsafe-inline` or broad wildcards | Reduces script-source restriction effectiveness | Audit directives and exception rationale |
| HSTS sent only over HTTP | Browsers ignore the policy | Check HTTPS responses and redirects |
| `includeSubDomains` enabled prematurely | Subdomains lacking HTTPS may break | Inventory all subdomains before enabling |
| `X-Frame-Options` and `frame-ancestors` out of sync | Framing behavior differs across browsers | Verify modern CSP and fallback |
| `Access-Control-Allow-Origin: *` with credentials | Invalid CORS response for credentialed requests | Check specific origin and credentials |
| Headers overwritten or stripped by CDN | Origin server config does not match final response | Test externally via public endpoints |
| Unintended multiple CSP policies | Policies enforce simultaneously and may break app | Check all header fields and config per layer |
| Cache sharing private responses | May leak data between users | Check `Cache-Control`, `Vary`, and CDN cache keys |
| Cookies missing attributes | Increases theft or unintended cookie-sending risk | Inspect `Set-Cookie` in Network |

## 16. Reporting test results

A finding should document scope and evidence clearly so implementation teams can act on it:

- Environment, hostname, route, and test timestamp.
- Response type, status, and collection method.
- Expected header, actual header, and discrepancy.
- Security or functional impact grounded in the specific architecture.
- Reproduction steps and sanitized evidence.
- Recommended fix layer: application, web server, CDN, proxy, or gateway.
- Approved exceptions, owner, and review date.

Never attach HARs or responses containing cookies, tokens, or account data to reports. If missing headers are found in production, assess impact by page type, exploitability, and handled data; prioritize fixing sensitive routes and re-verify after deployment.

## 17. Completion checklist

- [ ] Defined header baselines by route and response type.
- [ ] Inspected actual responses over HTTPS and across relevant CDN/proxy layers.
- [ ] Verified enforcing CSP, required directives, and nonces/hashes if used.
- [ ] Verified HSTS over HTTPS and evaluated subdomain scope.
- [ ] Checked `X-Content-Type-Options`, MIME types, and file serving.
- [ ] Checked `frame-ancestors`/`X-Frame-Options` via browser tests.
- [ ] Checked `Referrer-Policy` and `Permissions-Policy` per product needs.
- [ ] Checked CORS, COOP, COEP, and CORP when used by architecture.
- [ ] Checked `Set-Cookie` and `Cache-Control` on sensitive responses.
- [ ] Checked redirects, error responses, APIs, and static resources.
- [ ] Integrated appropriate checks into CI/CD and verified post-deployment.
- [ ] Stripped cookies, tokens, and personal data from reports.

Testing HTTP security headers delivers value when results reflect the responses users actually receive and the behaviors browsers actually enforce. A clear baseline, complete route matrix, and automated post-deploy tests help catch missing, misconfigured, or infrastructure-altered headers early.
