# Access-Control-Allow-Origin: Controlling Origins Permitted to Read CORS Responses

## Learning Objectives

After completing this lesson, learners will be able to:

1. Explain the role of the **`Access-Control-Allow-Origin` (ACAO)** response header in Cross-Origin Resource Sharing (CORS).
2. Identify valid ACAO values as a **serialized origin**, distinguishing an origin from a full URL, hostname, site, and IP address.
3. Choose correctly between the wildcard `*` and a specific origin; explain why wildcards cannot be used with requests in credentials mode `include`.
4. Design a secure origin allowlist, avoiding arbitrary `Origin` reflection, avoiding accepting `null`, and avoiding substring/prefix matching.
5. Configure CORS consistently for **preflight responses** and **actual responses**, and handle caching with `Vary: Origin`.
6. Distinguish CORS from authentication, authorization, SOP, and CSRF; verify results using DevTools and backend examples.

> **Context:** The Browser Security module analyzes boundaries between the browser, origins, cookies, and web applications. ACAO is a core part of CORS, enabling a server to declare which origins may read responses via JavaScript. It complements SOP, cookies, CSRF defenses, and security headers; by itself, this header does not authenticate users or authorize data access on the server side.

## 1. What Problem Does ACAO Solve?

Under the **Same-Origin Policy (SOP)**, JavaScript on one origin is generally not free to read responses from another origin. CORS allows a target server to explicitly share certain cross-origin responses with code running in a browser.

Suppose a frontend at `https://app.example.test` needs to read an API at `https://api.example.test`. The two URLs are **different origins** because their hostnames differ, even though they may be same-site. The frontend sends:

```http
GET /profile HTTP/1.1
Host: api.example.test
Origin: https://app.example.test
```

If the server wants to let JavaScript from the frontend read the response, the server can return:

```http
HTTP/1.1 200 OK
Access-Control-Allow-Origin: https://app.example.test
Content-Type: application/json

{"id": 42, "displayName": "An"}
```

The browser compares the request's origin with the ACAO value in the response according to the CORS algorithm. When the remaining checks also pass, the browser lets the script receive the response content. If ACAO is missing or does not match, JavaScript cannot read the response and DevTools typically displays a CORS error.

**ACAO is a server declaration on the response:** "this origin is allowed to share the response with JavaScript." It is not a request header and does not mean the server has authenticated or authorized the user.

## 2. Syntax and How Browsers Match ACAO

For a typical CORS response, the ACAO value takes one of two forms:

```http
Access-Control-Allow-Origin: *
```

Or:

```http
Access-Control-Allow-Origin: https://app.example.test
```

- **`*`:** allows sharing the response with any origin when the request does not use credentials mode `include`.
- **A specific serialized origin:** allows only an origin matching that value exactly.

For an HTTP(S) origin tuple, the serialized origin consists of **scheme + host + effective port**; default ports are normalized and there is no path or trailing slash.

| ACAO Value | Result for Request from `https://app.example.test` | Explanation |
| --- | --- | --- |
| `https://app.example.test` | Valid if other CORS checks pass | Matches serialized origin |
| `https://app.example.test:443` | Not the canonical representation to send | Default HTTPS origin is normalized without port |
| `https://app.example.test/` | Does not match | Contains trailing slash/path; not a serialized origin |
| `http://app.example.test` | Does not match | Different scheme |
| `https://api.example.test` | Does not match | Different host |
| `https://app.example.test:8443` | Does not match | Different port |
| `*` | Valid for requests without credentials mode `include` | Wildcard |
| `https://app.example.test, https://admin.example.test` | Invalid | ACAO does not accept a comma-separated list of origins |

**Never** send multiple ACAO values to list multiple origins:

```http
# WRONG
Access-Control-Allow-Origin: https://app.example.test, https://admin.example.test

# WRONG: two separate ACAO headers are not an allowlist mechanism either
Access-Control-Allow-Origin: https://app.example.test
Access-Control-Allow-Origin: https://admin.example.test
```

A response should have only **one ACAO value** suitable for the current request. If multiple frontends are needed, the server selects the current origin from an allowlist and returns that single origin, or uses `*` when the data is truly public and does not require credentials.

### Do Not Confuse Origin with Site or Full URL

Taking `https://app.example.test` as the permitted origin:

| Origin Sent in Request | Matches Specific ACAO? | Reason |
| --- | :---: | --- |
| `https://app.example.test` | Yes | Same scheme, host, port |
| `https://app.example.test:443` | Yes after normalization | Default HTTPS port |
| `https://app.example.test:8443` | No | Different port |
| `http://app.example.test` | No | Different scheme |
| `https://admin.example.test` | No | Different subdomain |
| `https://app.example.test.attacker.test` | No | Different host |

Do not include a path in ACAO. For example, `https://app.example.test/dashboard` is a URL, not a valid origin value for this header.

## 3. Wildcard `*` and Credentialed Requests

A request can carry credentials such as cookies, HTTP authentication, or related browser-managed authentication credentials. In the Fetch API, the `credentials` option determines how credentials are sent and how responses are handled:

```js
// Default: credentials mode "same-origin"
fetch("https://api.example.test/public-data");

// Send credentials in cross-origin request (if browser permits)
fetch("https://api.example.test/profile", {
  credentials: "include"
});
```

If credentials mode is `include`, the server must return a **specific origin** and allow credentials:

```http
Access-Control-Allow-Origin: https://app.example.test
Access-Control-Allow-Credentials: true
```

The `Access-Control-Allow-Credentials` header only allows the exact lowercase string `true`. For requests with credentials mode `include`, the browser **does not accept** the wildcard ACAO `*`, even if no cookie happens to be sent at that moment.

| Fetch Credentials Mode | ACAO | `Access-Control-Allow-Credentials` | CORS Result |
| --- | --- | --- | --- |
| `omit` or `same-origin` for cross-origin request | `*` | Not needed | May be valid |
| `include` | `*` | `true` | **Invalid** |
| `include` | Specific origin matching request | Missing | Invalid |
| `include` | Specific origin matching request | `true` | May be valid if other checks pass |
| `include` | Origin different from request | `true` | Invalid |

**Cookie note:** Passing CORS does not guarantee cookies will be sent. Cookies remain subject to `SameSite`, `Secure`, domain/path, third-party cookie policies, partitioning, and browser privacy settings. `Access-Control-Allow-Credentials` also does not create a login session by itself.

### Invalid Response Example

```http
# WRONG: wildcard cannot be used with credentials mode include
Access-Control-Allow-Origin: *
Access-Control-Allow-Credentials: true
```

Fix:

```http
Access-Control-Allow-Origin: https://app.example.test
Access-Control-Allow-Credentials: true
```

Only use a credentialed configuration when the frontend genuinely needs credentials. If an endpoint serves public data, consider omitting credentials and keeping the configuration simple.

## 4. `null` Origin and Opaque Origins

In certain contexts, browsers serialize an origin as the string `null`, such as documents with an **opaque origin**. Examples include:

- a sandboxed iframe without the `allow-same-origin` token;
- documents created from certain `data:` URLs;
- certain file/local contexts or special documents, depending on browser policy.

When a request has `Origin: null`, the following response can satisfy ACAO matching for that serialized origin:

```http
Access-Control-Allow-Origin: null
```

However, you **should not** allow `null` by default. Many distinct opaque origins serialize to this same string; it does not identify a single trusted website or application. A malicious page can create a sandboxed iframe and issue requests with serialized origin `null`.

Practical rules:

- Do not add `null` to an allowlist just to "fix CORS errors" for files, sandboxed iframes, or local environments.
- Do not automatically reflect `Origin: null` as ACAO `null`.
- If there is a special integration requirement involving an opaque origin, perform a dedicated threat model assessment; it is usually better to redesign using a dedicated HTTPS origin with a clear identity.

## 5. Allowing Multiple Frontends with a Secure Allowlist

A backend may serve multiple frontends:

- `https://app.example.test`
- `https://admin.example.test`

On each request, the browser sends `Origin`; the backend checks this value against an **exact allowlist** before returning the matching ACAO.

```text
Request A:
Origin: https://app.example.test

Response A:
Access-Control-Allow-Origin: https://app.example.test
Vary: Origin

Request B:
Origin: https://admin.example.test

Response B:
Access-Control-Allow-Origin: https://admin.example.test
Vary: Origin
```

### Do Not Reflect Arbitrary Origins

Dangerous misconfiguration:

```js
// WRONG: accepts any origin sent by the client
res.setHeader("Access-Control-Allow-Origin", req.headers.origin);
res.setHeader("Access-Control-Allow-Credentials", "true");
```

When combined with credentials, this pattern can let an attacker-controlled website read responses containing a logged-in user's data. The browser only enforces the policy declared by the server; it does not know which origins your application business logic trusts.

### Exact Matching, Never Substring or Prefix Checks

Examples of flawed checks:

```js
const origin = req.headers.origin;

// WRONG: accepts spoofed hosts with a matching suffix
origin.endsWith("example.test");

// WRONG: trusted origin appears anywhere in the string
origin.includes("app.example.test");

// WRONG: accepts unexpected subdomains or suffixes
origin.startsWith("https://app.example.test");
```

Values such as `https://app.example.test.attacker.test`, `https://evil.test/?next=app.example.test`, or `https://app.example.test.evil` can bypass naive string checks.

Example of an explicit allowlist:

```js
const allowedOrigins = new Set([
  "https://app.example.test",
  "https://admin.example.test"
]);

function getAllowedOrigin(originHeader) {
  if (typeof originHeader !== "string") return null;
  if (!allowedOrigins.has(originHeader)) return null;
  return originHeader;
}
```

For known configurations, comparing the **serialized origin** directly against an allowlist is usually the easiest approach to audit. If a system accepts URL inputs and needs normalization, parse with a standard URL parser, restrict the scheme to `https:`, and then compare `url.origin` against the defined origin set; avoid hand-rolling regex parsers.

**Origin is not user identity.** An allowlisted origin only means the browser is permitted to share responses with scripts running there. The backend must still verify sessions, roles, per-object permissions, and business intent.

## 6. ACAO in Preflight and Actual Responses

A CORS request can be a **simple request** or require a **preflight**. A preflight is an `OPTIONS` request automatically sent by the browser before the actual request when the method, headers, or content type do not meet Fetch/CORS simple-request rules.

For example, the frontend sends:

```js
fetch("https://api.example.test/orders/42", {
  method: "PUT",
  credentials: "include",
  headers: {
    "Content-Type": "application/json",
    "X-CSRF-Token": "token-value"
  },
  body: JSON.stringify({ status: "confirmed" })
});
```

The browser may send a preflight:

```http
OPTIONS /orders/42 HTTP/1.1
Origin: https://app.example.test
Access-Control-Request-Method: PUT
Access-Control-Request-Headers: content-type,x-csrf-token
```

The server can return:

```http
HTTP/1.1 204 No Content
Access-Control-Allow-Origin: https://app.example.test
Access-Control-Allow-Credentials: true
Access-Control-Allow-Methods: GET, POST, PUT
Access-Control-Allow-Headers: Content-Type, X-CSRF-Token
Access-Control-Max-Age: 600
Vary: Origin, Access-Control-Request-Method, Access-Control-Request-Headers
```

If the preflight is valid, the browser proceeds with the `PUT` request. The **actual response** also needs a matching ACAO; with credentials mode `include`, the actual response also needs `Access-Control-Allow-Credentials: true`. Returning the right headers on `OPTIONS` while omitting them on the `PUT` response will still prevent JavaScript from reading the data.

| Stage | Relevant Headers | Role |
| --- | --- | --- |
| Preflight `OPTIONS` request | `Origin`, `Access-Control-Request-Method`, `Access-Control-Request-Headers` | Browser asks server whether origin, method, and planned headers are allowed |
| Preflight response | `Access-Control-Allow-Origin`, `Access-Control-Allow-Methods`, `Access-Control-Allow-Headers`, possibly `Access-Control-Allow-Credentials` | Server permits the actual request to proceed |
| Actual request | `Origin`; possibly cookies when credentials mode and cookie policy permit | Request performs the actual operation |
| Actual response | `Access-Control-Allow-Origin`; `Access-Control-Allow-Credentials` when needed | Browser decides whether to share the response with JavaScript |

**Preflight is not a general-purpose CSRF defense.** Some simple requests need no preflight and can reach the server even when the response is not shared with JavaScript. Furthermore, the server must never treat the occurrence of a preflight as authentication or authorization.

## 7. Caching and `Vary: Origin`

When a backend returns different ACAO values depending on the request's `Origin`, the response depends on that request header. Intermediate caches (proxies/CDNs) must know that responses can vary by `Origin`:

```http
Access-Control-Allow-Origin: https://app.example.test
Vary: Origin
```

Without `Vary: Origin`, a cache may store a response meant for frontend A and mistakenly serve it to frontend B, or cause an ACAO mismatch. The result is usually a CORS error or, in severe misconfigurations, sharing a response outside the intended policy.

- **Fixed ACAO `*`:** `Vary: Origin` is not needed solely to distinguish ACAO, since the value does not change by `Origin`. Other caching factors may still require `Vary`.
- **Dynamic ACAO from an allowlist:** use `Vary: Origin` because the response header changes based on the received `Origin`.
- **HTTP caching of preflight:** if `OPTIONS` responses are generated differently by origin, method, or requested headers, consider adding the corresponding headers to `Vary`; the browser also maintains its own preflight cache via `Access-Control-Max-Age`.
- When adding `Vary`, **merge** with existing values (such as `Accept-Encoding`) instead of accidentally overwriting cache settings from other middleware.

## 8. Backend Configuration Examples

### Java Spring MVC Example

When there are two trusted frontends and the API needs cookies/sessions, configure specific origins:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.web.servlet.config.annotation.CorsRegistry;
import org.springframework.web.servlet.config.annotation.WebMvcConfigurer;

@Configuration
public class ApiCorsConfiguration {

    @Bean
    WebMvcConfigurer corsConfigurer() {
        return new WebMvcConfigurer() {
            @Override
            public void addCorsMappings(CorsRegistry registry) {
                registry.addMapping("/api/**")
                    .allowedOrigins(
                        "https://app.example.test",
                        "https://admin.example.test"
                    )
                    .allowedMethods("GET", "POST", "PUT", "DELETE")
                    .allowedHeaders("Content-Type", "X-CSRF-Token")
                    .allowCredentials(true)
                    .maxAge(600);
            }
        };
    }
}
```

Spring generates CORS responses based on this configuration; you do not need to manually reflect `Origin` in controllers. In Spring Security applications, ensure CORS is integrated at the right position in the security filter chain and `OPTIONS`/preflight requests are not blocked before CORS processing runs. The MVC configuration above is a foundational example and does not replace API security checks.

If the data is truly public and does not use credentials, you can configure a wildcard for that endpoint. Never use a wildcard just because it makes Console errors disappear.

### Plain Node.js Example: Allowlist and Preflight

The snippet below illustrates how to select a single origin from an allowlist. It is not a complete production server:

```js
const allowedOrigins = new Set([
  "https://app.example.test",
  "https://admin.example.test"
]);

function appendVary(response, names) {
  const current = response.getHeader("Vary");
  const values = new Set(
    String(current || "")
      .split(",")
      .map(value => value.trim())
      .filter(Boolean)
  );
  for (const name of names) values.add(name);
  response.setHeader("Vary", [...values].join(", "));
}

function applyCors(request, response) {
  const origin = request.headers.origin;
  const allowed =
    typeof origin === "string" && allowedOrigins.has(origin);

  // ACAO policy varies by Origin, so caches must differentiate.
  appendVary(response, ["Origin"]);

  if (allowed) {
    response.setHeader("Access-Control-Allow-Origin", origin);
    response.setHeader("Access-Control-Allow-Credentials", "true");
  }

  const isPreflight =
    request.method === "OPTIONS" &&
    request.headers["access-control-request-method"];

  if (isPreflight) {
    appendVary(response, [
      "Access-Control-Request-Method",
      "Access-Control-Request-Headers"
    ]);

    if (!allowed) {
      response.writeHead(403);
      response.end();
      return true;
    }

    response.setHeader(
      "Access-Control-Allow-Methods",
      "GET, POST, PUT"
    );
    response.setHeader(
      "Access-Control-Allow-Headers",
      "Content-Type, X-CSRF-Token"
    );
    response.setHeader("Access-Control-Max-Age", "600");
    response.writeHead(204);
    response.end();
    return true;
  }

  return false; // Continue route handling; route response retains ACAO if allowed.
}
```

Notes:

- Call `applyCors` before route handling so appropriate error responses also receive CORS headers when required by policy.
- For disallowed requests, do not send ACAO. The server must still independently reject unauthorized operations and return an error without executing business logic.
- Production systems must validate actual methods/headers, handle `OPTIONS` properly, scope origins by environment, merge `Vary`, and ensure middleware/proxies do not overwrite ACAO.
- Never copy arbitrary origins from the request; only echo a value confirmed in the allowlist.

## 9. CORS Does Not Replace Authentication, Authorization, or CSRF

This is the most critical boundary when designing APIs.

| Mechanism | Question Answered | Does Not Replace |
| --- | --- | --- |
| **ACAO/CORS** | JavaScript from which origin may read the response? | Login, business permissions, stopping all forged requests |
| **SOP** | Can a script read/manipulate cross-origin data? | API authorization and CSRF protection |
| **Authentication** | Who is the caller? | Which data/actions that caller is permitted to access |
| **Authorization** | Is this user permitted to perform this action on this resource? | Another origin's permission to read a response |
| **CSRF defense** | Was a request using the victim's credentials intentionally authorized? | XSS defense and business-level authorization |
| **Cookies SameSite/HttpOnly/Secure** | When are cookies sent, who can read cookies from script, and do cookies require HTTPS? | Full CORS or authentication/authorization |

For example, a `POST /transfer` endpoint is not secure just because the server omits ACAO for an attacker's website. A simple request can still reach the server; the browser only blocks scripts from reading the response. The server must:

1. Authenticate the session/token.
2. Verify the user has permission to transfer funds from the source account.
3. Verify a CSRF token or appropriate CSRF defense, combined with `Origin`/`Referer` and Fetch Metadata where appropriate.
4. Validate business data and amount/recipient limits.
5. Record the transaction outcome and return a response under the appropriate CORS policy.

**CORS is not a firewall and not an authorization layer.** Non-browser clients (`curl`, server-to-server calls, backend scripts) can send requests directly without browser CORS enforcement; the server must never assume every caller obeys browser policies.

## 10. Testing ACAO with Browser DevTools

Suppose frontend `https://app.example.test` calls API `https://api.example.test` in an authorized test environment:

### Checking the Request

1. Open DevTools → **Network**, enabling Preserve log if needed.
2. Call the API via `fetch()` from the frontend.
3. Select the request and inspect **Request Headers**: does `Origin` match the frontend's exact origin? For preflight, also inspect `Access-Control-Request-Method` and `Access-Control-Request-Headers`.
4. If `OPTIONS` is present, verify that the server/proxy answered it before the actual request ran.

### Checking the Response

1. Inspect **Response Headers** of `OPTIONS`: does ACAO contain exactly one origin matching the request? Are the requested method and headers in the allowlist? If credentials mode is `include`, is `Access-Control-Allow-Credentials: true` present?
2. Inspect **Response Headers** of the actual `GET`/`POST`/`PUT`: ACAO must still match; if credentials are used, the actual response also needs ACAC `true`.
3. If the server selects origins dynamically, check `Vary: Origin`; verify CDNs/proxies do not cache responses across two origins.
4. Check Console to distinguish preflight errors, ACAO mismatches, wildcard-with-credentials errors, missing credentials headers, or network/TLS errors.

### Test Matrix

| Test Case | Server Configuration | Expected Result |
| --- | --- | --- |
| Allowlisted frontend | ACAO is exact origin | Browser can allow JS to read response if other conditions pass |
| Non-allowlisted frontend | No ACAO | JS cannot read response |
| Public endpoint | ACAO `*`, request uses no credentials | JS can read response if other conditions pass |
| Credentials include + wildcard | ACAO `*`, ACAC `true` | Browser refuses to share response |
| Credentials include + specific origin | Matching ACAO, ACAC `true` | Readable if cookies/policy and other checks pass |
| Spoofed origin with suffix | Allowlist performs exact comparison | Rejected |
| `Origin: null` | No approved exception | Rejected |
| Valid OPTIONS but GET lacks ACAO | Only preflight has CORS headers | Request may be sent, but JS cannot read actual response |
| Dynamic ACAO without Vary | Caches response by URL without keying on Origin | Risk of serving wrong headers/cache across frontends |

**Never use Postman/curl as proof that CORS works.** Those tools do not enforce SOP/CORS like a browser; they are useful for checking what headers the server returns, whereas the decision to share a response must be verified in a real browser.

## 11. Common Configuration Errors

| Error | Consequence | Fix |
| --- | --- | --- |
| Sending `Access-Control-Allow-Origin: https://app.example.test/` | Trailing slash does not match serialized origin | Send exact origin without path/trailing slash |
| Sending multiple origins or a comma-separated list | Invalid ACAO | Select a single origin from the allowlist per response |
| Using `*` with credentials mode `include` | Browser rejects response | Return a specific origin and ACAC `true` |
| Reflecting any `Origin` | Any website can be granted read access to responses | Allowlist exact origins |
| Configuring CORS only for `OPTIONS` | Actual response lacks ACAO/ACAC | Configure both preflight and actual responses |
| Forgetting `Vary: Origin` with dynamic ACAO | Cache may serve wrong response | Add/merge `Vary: Origin` |
| Arbitrarily allowing `Origin: null` | Shares responses with many unidentifiable opaque contexts | Disallow `null` unless specifically designed and assessed |
| Relying on CORS to stop CSRF | Requests can reach server and cause side effects | CSRF tokens, Origin/Fetch Metadata checks, SameSite, and authentication |
| Adding CORS headers in controller while proxy overwrites | Duplicate or conflicting ACAO | Designate a single place to manage CORS and verify final response |
| Using `mode: "no-cors"` to bypass CORS | Response becomes opaque; JavaScript cannot read content | Configure server/API sharing properly or use a protected backend proxy |

## 12. Review Questions

**Question 1.** A request from `https://app.example.test` receives `Access-Control-Allow-Origin: https://app.example.test/`. Why does it still fail?

**Answer:** ACAO must match the serialized origin; a trailing slash is not part of the origin and must not be included.

**Question 2.** Why is `Access-Control-Allow-Origin: *` invalid when the frontend uses `credentials: "include"`?

**Answer:** CORS does not allow wildcard ACAO under credentials mode `include`. The server must return a specific origin matching the request and `Access-Control-Allow-Credentials: true`.

**Question 3.** A server has two valid frontends. Can it send two ACAO lines in a single response to allow both?

**Answer:** No. The server must check whether the request's origin is in the allowlist and return exactly **one** origin for that response; if ACAO varies per request, add `Vary: Origin`.

**Question 4.** Why should you not allow `Origin: null` merely to let a sandboxed iframe application run?

**Answer:** `null` is the serialization of many different opaque origins and does not represent a single trusted application. Design a dedicated HTTPS origin or evaluate a secure custom protocol instead.

**Question 5.** Preflight `OPTIONS` succeeds, yet JavaScript still reports a CORS error after `PUT`. Where should you look?

**Answer:** Inspect the **actual `PUT` response** to see whether it has a matching ACAO and ACAC `true` when using credentials; do not inspect only `OPTIONS`.

**Question 6.** If CORS blocks JavaScript from reading a response, does that mean the server did not execute the request?

**Answer:** No. Simple requests can still be dispatched and processed by the server. CORS primarily governs response sharing with scripts; the server must still enforce CSRF defenses and authorization.

## 13. Summary

**`Access-Control-Allow-Origin`** is the core CORS response header: the server returns `*` for public non-credentialed data, or returns **a single specific serialized origin** when restricting access to chosen frontends. Under credentials mode `include`, wildcards are invalid; the server needs a specific origin matching the request and `Access-Control-Allow-Credentials: true`. With dynamic allowlists, validate origins strictly and use `Vary: Origin` so caches do not mix responses.

Remember: ACAO **does not authenticate, does not authorize, and does not prevent CSRF**. Inspect the final response in a browser, configure both preflight and actual responses, and keep responsibility for data protection on the backend.

## References

1. [Fetch Standard — CORS protocol and credentials](https://fetch.spec.whatwg.org/#http-cors-protocol): CORS algorithm, ACAO, credentials, and serialized origins.
2. [Fetch Standard — CORS check](https://fetch.spec.whatwg.org/#cors-check): how browsers match ACAO and ACAC.
3. [MDN — Access-Control-Allow-Origin](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Access-Control-Allow-Origin): syntax, wildcard, specific origin, and Vary.
4. [MDN — Access-Control-Allow-Credentials](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Access-Control-Allow-Credentials): conditions for sharing credentialed responses.
5. [MDN — CORS guide](https://developer.mozilla.org/en-US/docs/Web/HTTP/Guides/CORS): simple requests, preflight, and CORS responses.
6. [MDN — Origin header](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Origin): meaning of the Origin request header.
7. [OWASP — Cross-Site Request Forgery Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Cross-Site_Request_Forgery_Prevention_Cheat_Sheet.html): distinguishing CORS from server-side CSRF defenses.
