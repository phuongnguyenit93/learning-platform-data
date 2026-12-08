# Testing Behavior in Real Browsers

## 1. Why must CORS be tested in real browsers?

Cross-Origin Resource Sharing (CORS) is a browser-enforced mechanism that controls whether JavaScript at one origin can read a response from another origin. A backend CORS configuration can look right in unit tests or when invoked with `curl`, yet actual behavior still depends on the same-origin policy, preflight, credential mode, cookie policies, caching, redirects, and the browser engine.

An API returning the right `Access-Control-Allow-Origin` does not guarantee a browser application can read the response. Conversely, a browser may send a request to the server yet block JavaScript from reading the response. These two situations differ in security impact and must be tested separately.

Common mistakes:

- The backend allows the origin, yet omits CORS headers on `401`, `403`, `429`, or `500` error responses.
- A simple request is sent to the server even though the response is later blocked by the browser.
- A request with `Authorization` or `Content-Type: application/json` requires a preflight, but `OPTIONS` is rejected by authentication middleware.
- CORS permits credentials yet uses a wildcard origin or omits `Access-Control-Allow-Credentials`.
- Cookies are blocked by the browser due to `SameSite`, `Secure`, or third-party cookie policies despite valid CORS headers.
- Response headers appear in the HTTP response, yet JavaScript cannot read them because `Access-Control-Expose-Headers` is missing.
- Preflight caching causes test results to differ between a fresh browser context and a context that already called the API.
- Redirects or proxies make the effective origin differ from the checked origin.
- Tests use `curl`, Postman, or an HTTP client and therefore never execute the same-origin policy.

Within the scope of `SECURITY_API_SECURITY`, CORS must be tested where it is enforced: in the browser. Tests must verify both whether a request was sent, what the server received, whether the browser lets JavaScript read the response, and whether cookies/credentials were actually sent.

After this lesson, learners can:

1. Build a test environment with two genuinely distinct origins.
2. Test the same-origin policy, CORS-safelisted requests, and preflight.
3. Test credentials, cookies, exposed response headers, and caching.
4. Distinguish CORS failures from authentication, authorization, network, and application failures.
5. Test Fetch, XMLHttpRequest, EventSource, WebSocket, and browser resource APIs.
6. Write browser automation using Playwright or an equivalent tool.
7. Design a test matrix running across multiple browser engines and verify production configurations.

## 2. How do browsers enforce CORS?

Browsers apply the same-origin policy to restrict how a document or script reads resources from another origin. An origin is defined by the tuple:

- Scheme, for example `https`.
- Host, for example `app.example.test`.
- Port, for example `443`.

The following three URLs have different origins:

| First URL | Second URL | Reason for different origin |
|---|---|---|
| `https://app.example.test` | `http://app.example.test` | Different scheme |
| `https://app.example.test` | `https://api.example.test` | Different host |
| `https://app.example.test` | `https://app.example.test:8443` | Different port |

The path does not participate in the origin. `https://app.example.test/home` and `https://app.example.test/profile` remain same-origin.

CORS is a mechanism letting the server selectively relax cross-origin data-reading restrictions. The server responds with HTTP response headers; the browser reads those headers and decides whether to hand the response to JavaScript.

### 2.1. CORS is not a request firewall

For certain simple requests, the browser sends the cross-origin request first and inspects the response afterward. If the response lacks valid CORS headers, JavaScript cannot read the response, yet the request may already have reached the server and caused side effects.

For example, a form POST with a safelisted content type can be sent without a preflight. If the server executes a fund transfer relying merely on whether the browser can read the response, that design is insecure.

Therefore:

- CORS controls JavaScript's ability to read responses.
- Authentication verifies the caller or credentials.
- Authorization decides whether the caller has permission to execute an action.
- CSRF protection protects endpoints using ambient credentials such as cookies from requests triggered by other sites.
- Rate limiting and validation protect resources and data.

Do not use CORS in place of authorization or CSRF defense.

### 2.2. Distinguishing origin and site

Origin and site are not the same. `app.example.test` and `api.example.test` are different origins, yet usually the same site under how browsers compute schemeful sites. This affects `SameSite` cookies.

When testing, create separate scenarios for:

- Cross-origin but same-site: two different subdomains.
- Cross-site: two different registrable domains.
- Same-origin: same scheme, host, and port.

Testing only two subdomains checks CORS without fully testing cross-site cookie behavior.

## 3. Preparing a two-origin test environment

Browser tests must run from a page loaded at origin A calling an API at origin B. Do not simply construct two fake URLs in test code; two servers must actually listen and the browser must distinguish them.

Example:

| Role | Origin |
|---|---|
| Web application | `https://app.example.test` |
| API | `https://api.other.test` |
| Untrusted web origin | `https://attacker.other.test` |
| Same-site API variant | `https://api.example.test` |

Test hostnames can be mapped to loopback in a local environment with appropriate certificates. To test `Secure` cookies, `SameSite=None`, and HTTPS behavior, use local HTTPS instead of relying on `localhost` exemptions.

### 3.1. Do not use file:// to test CORS

Pages opened from `file://` may have an opaque origin or be serialized by browsers as `null`. This does not represent normal production web applications and can produce confusing results.

Use a real web server to serve test pages. Never configure a production allowlist for the `null` origin just to test local files.

### 3.2. Separate API test fixtures from business APIs

An API fixture should provide endpoints with deterministic behavior:

- An endpoint returning JSON with CORS allow.
- An endpoint with no CORS headers.
- An endpoint allowing only one specific origin.
- An endpoint requiring preflight.
- An endpoint allowing credentials.
- An endpoint returning response headers to be exposed.
- Endpoints returning `401`, `403`, `429`, and `500`.
- An endpoint redirecting to the same origin or another origin.
- An endpoint recording request methods/headers so tests can verify which requests the server received.

Do not use production data or real credentials in fixtures. Test logs should contain request IDs and needed metadata without storing raw secrets.

### 3.3. Ensure requests actually pass through the browser

Use Playwright `page.evaluate`, UI interactions, or Selenium/WebDriver to issue requests from a loaded page. Do not substitute:

- `curl`.
- Postman.
- Java `HttpClient`.
- Playwright `APIRequestContext`.
- Tests calling controllers directly with `MockMvc` without a browser.

These tools are useful for API contract or integration testing, but they do not execute full browser CORS behavior.

### 3.4. Do not try to set Origin from JavaScript

JavaScript in a browser cannot freely set the `Origin` request header. The browser generates this value automatically from the document origin. This is a key reason to test with a real page: tests must observe the `Origin` sent by the browser, not simulate it with a manually assigned header in test code.

## 4. Simple requests and preflight

Browsers can send certain CORS-safelisted requests without sending a preflight. Other requests require sending `OPTIONS` first to ask the server whether the method and request headers are permitted.

### 4.1. CORS-safelisted requests

A request may avoid preflight if its method, headers, and header values satisfy safelist conditions. Common cases:

- Method is `GET`, `HEAD`, or `POST`.
- Request headers consist only of safelisted headers and meet corresponding value constraints.
- `Content-Type` is within safelisted media types such as `application/x-www-form-urlencoded`, `multipart/form-data`, or `text/plain`.

Do not call every `POST` a simple request. For example, a `POST` with `Content-Type: application/json` usually requires preflight. Adding `Authorization`, `X-Request-ID`, or an application-specific header also normally causes the browser to preflight.

### 4.2. Preflight requests

When preflight is required, the browser sends an `OPTIONS` request to the API. Example:

```http
OPTIONS /v1/orders HTTP/1.1
Host: api.other.test
Origin: https://app.example.test
Access-Control-Request-Method: POST
Access-Control-Request-Headers: authorization, content-type
```

The server may respond:

```http
HTTP/1.1 204 No Content
Access-Control-Allow-Origin: https://app.example.test
Access-Control-Allow-Methods: GET, POST
Access-Control-Allow-Headers: Authorization, Content-Type
Access-Control-Max-Age: 300
Vary: Origin
```

After the preflight succeeds, the browser sends the actual request. If the preflight fails, the actual request method is normally not sent.

### 4.3. Preflight is not a business request

Preflight is a request generated by the browser to check CORS permissions. The server should not require a user access token or session cookie on preflight as if it were a business request. Preflight normally does not carry the cross-origin request's credentials; authentication middleware may block `OPTIONS` before CORS middleware responds.

Configure CORS to handle preflight at the right position in the middleware chain. This does not mean opening every `OPTIONS` operation to anonymous access: preflight only returns CORS metadata, while the actual request still requires authentication and authorization.

### 4.4. Verify both preflight and actual request

When testing a request that needs preflight, observe two events:

1. The browser sends `OPTIONS` with the correct `Origin`, requested method, and requested headers.
2. Only when the preflight is accepted does the browser send the actual method.

Do not assert only the `OPTIONS` response. A server might return a valid preflight while the `POST` response lacks `Access-Control-Allow-Origin`, still preventing JavaScript from reading the result.

## 5. Testing the Origin allowlist

`Origin` is sent automatically by the browser and contains scheme, host, and port. It does not contain a path. The server must compare the origin against a structured allowlist rather than using substring checks or overly broad regexes.

### 5.1. Required cases

| Origin sent by browser | Policy | Expected result |
|---|---|---|
| `https://app.example.test` | Allowed | JavaScript reads response if other conditions hold |
| `https://admin.example.test` | Disallowed | Browser blocks JavaScript from reading response |
| `http://app.example.test` | HTTPS-only allowed | Rejected |
| `https://app.example.test:8443` | Port not in allowlist | Rejected |
| `https://evil-app.example.test` | Similar host that does not match | Rejected |
| `null` | No dedicated policy | Rejected |

### 5.2. Do not reflect Origin arbitrarily

A dangerous configuration is accepting any `Origin` and returning that exact value in `Access-Control-Allow-Origin`. Combined with credentials, a malicious page could read a logged-in user's data.

If a dynamic allowlist is needed:

1. Parse `Origin`.
2. Compare scheme, host, and port against the allowlist.
3. Return only the matched origin.
4. Add `Vary: Origin` when responses depend on `Origin`.
5. Reject `null` unless there is a specific use case and threat model.
6. Avoid suffix checks lacking domain boundaries.

### 5.3. Do not return multiple Access-Control-Allow-Origin headers

Responses must not combine multiple origins into a comma-separated value for the browser to pick from. `Access-Control-Allow-Origin` must hold a single specific origin or a wildcard when appropriate. If the server or a proxy produces duplicate headers, browsers may reject the response.

Tests must inspect both raw/received response headers and the fetch outcome in the browser.

## 6. Testing credentials and cookies

Credentials change CORS requirements. In the Fetch API, `credentials` supports `omit`, `same-origin`, and `include`. The default is `same-origin`; to send credentials in cross-origin requests, `include` is typically required.

### 6.1. CORS headers for credentialed requests

When the browser sends a credentialed cross-origin request:

- `Access-Control-Allow-Origin` must be a specific origin, never `*`.
- The server must return `Access-Control-Allow-Credentials: true`.
- The origin must be in the allowlist.
- The actual response must include the required CORS headers.
- Cookies must still satisfy the browser's cookie policies.

Example:

```http
Access-Control-Allow-Origin: https://app.example.test
Access-Control-Allow-Credentials: true
Vary: Origin
```

The `true` value of `Access-Control-Allow-Credentials` is case-sensitive under CORS rules. Never return `True` or `TRUE`.

### 6.2. Testing Fetch credentials

```javascript
const response = await fetch("https://api.other.test/v1/profile", {
  method: "GET",
  mode: "cors",
  credentials: "include"
});

const profile = await response.json();
```

Tests must confirm both sides:

- Did the browser actually send the cookie/credential?
- Did the server receive the expected session/user?
- Does the response contain the exact allowed origin and `Access-Control-Allow-Credentials: true`?
- Can JavaScript read the body?

Do not check only `response.ok`, because a response may fail to be exposed by the browser due to CORS.

### 6.3. SameSite and Secure

Cross-site cookies must satisfy cookie policies independently of CORS. For instance, cookies intended to be sent in cross-site contexts generally require `SameSite=None; Secure`. `Secure` cookies are sent only over secure transport per browser rules.

If a cookie is not sent, possible causes include:

- `SameSite=Lax` or `Strict`.
- Missing `Secure` when using `SameSite=None`.
- Mismatched `Domain` or `Path`.
- Expired or cleared cookie.
- Browser blocking third-party cookies.
- Browser privacy settings or tracking protection.
- Cookie partitioning policies.

CORS cannot force the browser to send a cookie blocked by cookie policy. Tests must inspect the cookie jar and actual requests inside the browser context.

### 6.4. Third-party cookie restrictions

Even when CORS headers are exact, browsers may restrict third-party cookies based on privacy settings or browser policies. Therefore, cross-site credential tests must run in the browser versions and privacy modes supported by the product.

Do not disable all privacy protections in CI and conclude that production cookie flows work. If the application needs cross-site cookies, also evaluate login architecture, top-level navigation, partitioned cookies, and target browser policies.

### 6.5. Never use wildcards with credentials

The following configuration pair is invalid for credentialed CORS:

```http
Access-Control-Allow-Origin: *
Access-Control-Allow-Credentials: true
```

Browsers do not let JavaScript read responses under this configuration. Tests should confirm wildcards can still work for uncredentialed requests in public use cases, while failing when requests use credentials.

## 7. Testing request headers and methods

An API may allow an origin while permitting only certain methods and headers.

Tests must cover:

- `GET`, `HEAD`, `POST`, `PUT`, `PATCH`, `DELETE`.
- `Authorization`.
- `Content-Type: application/json`.
- `X-Request-ID`, `Idempotency-Key`, or application headers.
- Disallowed headers.
- Header names with varying uppercase/lowercase casing.
- Multiple headers requested in the same preflight.
- Disallowed methods.

### 7.1. Access-Control-Allow-Methods

This header tells the browser which methods are permitted in CORS. It does not grant business permissions to users and does not replace method authorization.

If preflight requests `DELETE` while the server only permits `GET, POST`, the browser will not send the actual `DELETE`. If the browser sends a simple request that needs no preflight, the server must still enforce method and permission checks itself.

### 7.2. Access-Control-Allow-Headers

The server must permit the request headers clients need to send. `Authorization` should be explicitly listed when the API requires bearer tokens. Do not assume a header wildcard covers all headers in all cases, especially when requests carry credentials.

Tests must verify an allowed header and a disallowed header. The browser must abort before the actual request when preflight does not allow a required header.

### 7.3. Non-safelisted headers

Example:

```javascript
await fetch("https://api.other.test/v1/orders", {
  method: "POST",
  headers: {
    "Content-Type": "application/json",
    "Authorization": "Bearer test-token",
    "X-Request-ID": "test-123"
  },
  body: JSON.stringify({ itemId: "item-1" })
});
```

This request requires preflight. Tests should confirm the server returns matching allow headers and the actual `POST` appears only when the preflight is accepted.

## 8. Testing exposed response headers

Browsers allow JavaScript to read only a safelisted set of response headers by default. Other headers must be listed in `Access-Control-Expose-Headers`.

For example, the server wants the client to read `X-Request-ID` and `Content-Disposition`:

```http
Access-Control-Expose-Headers: X-Request-ID, Content-Disposition
```

In the browser:

```javascript
const response = await fetch("https://api.other.test/v1/export");
const requestId = response.headers.get("X-Request-ID");
const disposition = response.headers.get("Content-Disposition");
```

Tests should verify:

- Safelisted headers are readable by default.
- Custom headers are unreadable when not exposed.
- Custom headers are readable once exposed.
- `Set-Cookie` is not exposed to JavaScript.
- A header visible in DevTools does not mean JavaScript is permitted to read it.

Do not place tokens or secrets into response headers simply so client JavaScript can read them. `HttpOnly` cookies are managed by the browser and must not be accessible to JavaScript.

## 9. Testing errors and unsuccessful responses

CORS must be handled consistently across success and error responses. If only `200` responses have CORS headers, the frontend may receive a generic `TypeError` when the API returns `401` or `500`, making error handling and debugging difficult.

Checks needed:

| HTTP response | What to verify |
|---|---|
| `200` | Browser reads status, body, and exposed headers |
| `201` | Resource-creation response carries CORS headers |
| `204` | No body, yet response is still exposed |
| `400` | Frontend can read the error contract |
| `401` | CORS headers are present; authentication error is distinguishable |
| `403` | Authorization error is exposed properly |
| `404` | Error behavior matches contract |
| `413` | Payload limit error is readable |
| `429` | Rate-limit response and `Retry-After` are exposed if needed |
| `500` | Stack trace not leaked, yet frontend reads safe error code |

If a response is blocked by the browser due to missing CORS headers, JavaScript normally receives only a network-style error and cannot read status/body. This differs from `response.status === 401` or `403` that the browser has permitted to be exposed.

## 10. Testing the Fetch API

The Fetch API is the standard way frontends call REST APIs. Test the modes and options affecting CORS.

### 10.1. mode=cors

`mode: cors` enables cross-origin requests under the CORS protocol. The browser may send a preflight and exposes the response only when the CORS check passes.

Test:

- Allowed origin.
- Disallowed origin.
- Request requiring preflight.
- Request not requiring preflight.
- Credentials `omit`, `same-origin`, `include`.
- Response header exposure.
- Redirects and error responses.

### 10.2. mode=no-cors

`mode: no-cors` is not a way to bypass CORS to read responses. The response is normally opaque: JavaScript cannot read status, headers, or body. Requests are also restricted in methods/headers in this mode.

Tests should confirm opaque responses cannot be used as a workaround for APIs requiring JSON. Switching to `no-cors` simply to eliminate CORS errors is not recommended.

### 10.3. Abort and timeout

Fetch supports `AbortController`; tests can abort requests to verify UI cleanup and behavior when requests are canceled. An abort is not a CORS failure. Distinguish:

- Browser blocks due to CORS.
- Request aborted by the application.
- DNS/TLS/network failure.
- Server returns HTTP error.
- Request times out at proxy or backend.

### 10.4. Fetch and redirect modes

Fetch supports redirect modes such as `follow`, `error`, and `manual`. Test redirects from the API to:

- Same origin.
- Another allowed origin.
- Another disallowed origin.
- HTTPS to HTTP.
- Endpoint returning a redirect after preflight.

Redirects in CORS have compatibility rules and differences across browsers/versions. For APIs requiring predictable behavior, avoid unnecessary redirects and test the entire redirect chain in target browsers.

## 11. Testing XMLHttpRequest

Some legacy applications or libraries still use `XMLHttpRequest` (XHR). XHR's CORS credential behavior uses `withCredentials`.

Example:

```javascript
const xhr = new XMLHttpRequest();
xhr.open("GET", "https://api.other.test/v1/profile");
xhr.withCredentials = true;

xhr.onload = () => {
  console.log(xhr.status);
  console.log(xhr.responseText);
};

xhr.onerror = () => {
  console.error("Network or CORS failure");
};

xhr.send();
```

Tests must verify:

- `withCredentials = true` sends credentials when cookie policy permits.
- Response includes `Access-Control-Allow-Credentials: true`.
- Response origin is a specific origin, not a wildcard.
- `withCredentials = false` behaves appropriately.
- `onerror` is not confused with HTTP `401` or `403`.
- Custom request headers trigger preflight as expected.

Do not assume Fetch and XHR share the exact same API surface or error reporting. Test the client APIs the product actually uses.

## 12. EventSource, WebSocket, and other browser APIs

Not every browser API uses CORS the same way Fetch does.

### 12.1. EventSource

`EventSource` is used to receive server-sent events. When opening a cross-origin stream, browsers apply CORS; the API provides a `withCredentials` option for credential mode.

Tests must verify:

- Allowed/disallowed origins.
- Response has the correct `text/event-stream` media type.
- Credential mode and cookie policy.
- Long-lived stream maintains valid CORS headers.
- Reconnect after connection loss.
- Error responses at stream start or reconnect.
- Caches/proxies do not buffer or corrupt the stream per configuration.

### 12.2. WebSockets do not use a CORS handshake like Fetch

A WebSocket handshake is not protected by a CORS response-header check in the way Fetch/XHR uses it. The browser sends `Origin` in the handshake; the server must explicitly validate `Origin` against an allowlist, authenticate the session/token, and enforce authorization on channels/subscriptions.

Particularly with cookie authentication, checking `Origin` helps mitigate Cross-Site WebSocket Hijacking (CSWSH). Never rely on `Access-Control-Allow-Origin` to protect WebSockets.

WebSocket tests must include:

- Valid origin.
- Disallowed origin.
- `null` origin if it can occur in supported environments.
- Missing credentials.
- Expired session.
- User lacking permission to subscribe to a channel.
- Valid origin, yet user lacks permission on the resource.
- Reconnect and session revocation.

### 12.3. Images, canvas, and fonts

A cross-origin image can be displayed on a page, yet reading pixels via canvas is restricted unless the resource is loaded with an appropriate CORS mode. When a canvas becomes tainted, pixel-reading operations like `getImageData` or export can be blocked.

Fonts, module scripts, and certain resource types follow distinct cross-origin rules. Testing resource APIs requires checking actual browser behavior rather than generalizing Fetch results to every resource type.

### 12.4. Service workers

A service worker can perform fetches on a page's behalf and intercept requests/responses within its origin scope. Tests must verify:

- Whether the service worker caches stale responses.
- How CORS failures are handled.
- Whether Cache Storage retains responses that are no longer valid.
- Whether updating the service worker alters request modes or credential behavior.
- Whether a fresh test context has an old service worker installed.

When testing, decide explicitly whether to enable the real service worker or use a clean context to isolate CORS behavior.

## 13. Redirects and CORS behavior

Redirects are a hard-to-diagnose source of errors because a request can traverse multiple origins. An API gateway may redirect HTTP to HTTPS, route an old version to a new version, or forward to a CDN.

Test:

1. Does the initial request require a preflight?
2. Does the browser accept the preflight response?
3. Do redirect responses carry the CORS headers required by the flow?
4. Is the final origin permitted?
5. Are the method and body preserved or altered according to the redirect status?
6. Are credentials forwarded to another origin?
7. Does the final response carry appropriate CORS headers?

Never forward bearer tokens or cookies to untrusted origins. Redirects `301`, `302`, `303`, `307`, and `308` have different semantics for method/body; tests must use the exact status codes the API actually returns.

Whenever possible, return responses directly from the canonical API origin and avoid redirects in cross-origin XHR/Fetch flows.

## 14. Preflight cache and HTTP cache

Browsers can cache preflight results per `Access-Control-Max-Age`, within browser-enforced limits. This causes consecutive tests potentially not to resend `OPTIONS`.

### 14.1. Testing cold and warm preflight

- Fresh context: verify the browser sends `OPTIONS`.
- Second call with the same origin/method/headers: verify preflight cache.
- Changing method: verify new cache key/decision.
- Changing request headers: verify re-preflight when required.
- Changing origin: verify origin policy is evaluated properly.
- Changing browser context: verify cache is not unexpectedly shared.

Do not depend on a fixed `Access-Control-Max-Age` number, as browsers may enforce their own upper bound.

### 14.2. Vary: Origin

If the server responds with `Access-Control-Allow-Origin` based on the request's `Origin`, cached responses must distinguish origins. `Vary: Origin` informs HTTP caches that the response depends on this header.

Omitting `Vary: Origin` can cause a response cached for origin A to be served to origin B with inappropriate CORS headers. Tests should go through a real cache/CDN or an equivalent test proxy rather than calling the application directly.

### 14.3. Caches must not leak tenant data

If responses depend on user, tenant, or cookie, CORS does not guarantee cache isolation. Verify `Cache-Control`, cache keys, and `Vary` against auth/data semantics. Never publicly cache sensitive responses simply because CORS allows an origin.

## 15. Testing null origin and sandboxed documents

Some contexts can create an opaque origin serialized as `null`, such as a sandboxed iframe without `allow-same-origin`, certain data URLs, or file contexts.

Do not allow `null` generally. Many unrelated documents can all send `Origin: null`, so this value does not identify a specific trusted site.

If a use case requires sandboxed documents:

- Create a test fixture with exact sandbox attributes.
- Verify the origin sent by the browser.
- Do not use `null` as a tenant or user identity.
- Use scoped, time-limited capability tokens if access is needed.
- Verify it cannot read data from another user's session.
- Re-evaluate the threat model before allowing it.

## 16. CORS and CSRF: testing two distinct mechanisms

CORS and CSRF are related but do not replace each other.

A simple form request can be sent cross-site with cookies by the browser, even when JavaScript on the source site cannot read the response. If the endpoint mutates state and relies on session cookies, appropriate CSRF defenses are needed.

Tests should cover:

- Cross-site simple request with a session cookie.
- Request with a valid CSRF token.
- Request missing or carrying an invalid CSRF token.
- `SameSite` cookie behavior.
- `Origin`/`Referer` validation if used by the system.
- CORS allow/deny response.
- Authorization and business permissions.

A passing CORS test does not prove an endpoint resists CSRF. A failing CSRF token test likewise does not prove CORS is configured properly.

## 17. Testing in real browsers with Playwright

Playwright can run Chromium, Firefox, and WebKit. Use real pages so the browser automatically generates `Origin`, sends preflights, and enforces CORS.

The example below assumes two test servers running at two different origins and an API fixture exposing `/cors/allow`:

```typescript
import { test, expect } from "@playwright/test";

test("browser can read an allowed cross-origin response", async ({ page }) => {
  await page.goto("https://app.example.test");

  const result = await page.evaluate(async () => {
    const response = await fetch(
      "https://api.other.test/cors/allow",
      { mode: "cors" }
    );

    return {
      status: response.status,
      body: await response.json()
    };
  });

  expect(result.status).toBe(200);
  expect(result.body.message).toBe("allowed");
});
```

This test proves the browser can read a response from an allowed origin. It does not replace preflight, credential, or negative-case tests.

### 17.1. Testing CORS denial

```typescript
test("browser rejects an origin outside the allowlist", async ({ page }) => {
  await page.goto("https://attacker.other.test");

  const result = await page.evaluate(async () => {
    try {
      await fetch("https://api.other.test/cors/private");
      return "readable";
    } catch {
      return "blocked";
    }
  });

  expect(result).toBe("blocked");
});
```

This test only confirms JavaScript cannot read the response. For a simple request, the server may still have received the request. Inspect the fixture server logs/counters to verify whether the request arrived.

### 17.2. Testing preflight with custom headers

```typescript
test("browser preflights a request with Authorization", async ({ page }) => {
  const methods: string[] = [];

  page.on("request", request => {
    if (request.url().includes("/cors/preflight")) {
      methods.push(request.method());
    }
  });

  await page.goto("https://app.example.test");

  await page.evaluate(async () => {
    const response = await fetch(
      "https://api.other.test/cors/preflight",
      {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
          "Authorization": "Bearer test-token"
        },
        body: JSON.stringify({ value: 1 })
      }
    );

    return response.status;
  });

  expect(methods).toContain("OPTIONS");
  expect(methods).toContain("POST");
  expect(methods.indexOf("OPTIONS")).toBeLessThan(methods.indexOf("POST"));
});
```

In real tests, also assert the response and server-side request logs. If the preflight is rejected, `POST` must not be sent. Use fake test tokens; never place real secrets in source code or traces.

### 17.3. Testing rejected preflight

```typescript
test("failed preflight prevents the actual method", async ({ page }) => {
  const methods: string[] = [];

  page.on("request", request => {
    if (request.url().includes("/cors/deny-preflight")) {
      methods.push(request.method());
    }
  });

  await page.goto("https://app.example.test");

  const result = await page.evaluate(async () => {
    try {
      await fetch("https://api.other.test/cors/deny-preflight", {
        method: "DELETE",
        headers: { "X-Admin-Action": "true" }
      });
      return "readable";
    } catch {
      return "blocked";
    }
  });

  expect(result).toBe("blocked");
  expect(methods).toContain("OPTIONS");
  expect(methods).not.toContain("DELETE");
});
```

This test verifies an important distinction between a preflight failure and a simple request blocked at response time. On preflight failure, the browser does not send the actual `DELETE`.

### 17.4. Testing credentials

```typescript
test("credentialed CORS response is readable with exact origin", async ({ page }) => {
  await page.goto("https://app.example.test");

  const result = await page.evaluate(async () => {
    const response = await fetch(
      "https://api.other.test/cors/session",
      {
        mode: "cors",
        credentials: "include"
      }
    );

    return {
      status: response.status,
      body: await response.json()
    };
  });

  expect(result.status).toBe(200);
  expect(result.body.authenticated).toBe(true);
});
```

This test passes only if a valid cookie has been set in the browser context, cookie policy allows sending it, and the server returns the exact CORS headers. Separate tests should verify the actual request carries the cookie, along with negative tests using disallowed origins.

### 17.5. Do not use APIRequestContext to conclude CORS behavior

Playwright `APIRequestContext` is an HTTP client for API testing, not page JavaScript subject to the same-origin policy. Tests via `APIRequestContext` can verify status/headers at the HTTP layer, but they do not prove browser CORS behavior.

Use `page.goto` to establish a document origin and then invoke `fetch` inside `page.evaluate` or interact through the UI.

## 18. Running tests across multiple browser engines

Browsers can differ in preflight caching, redirect behavior, cookie privacy, error messages, and new features. Run tests on the engines supported by the product.

| Engine | Test suite |
|---|---|
| Chromium | CORS, credentials, cookies, preflight, redirects, caching |
| Firefox | CORS, credentials, cookies, preflight, redirects, caching |
| WebKit | CORS, credentials, cookies, preflight, redirects, caching |

Example Playwright configuration:

```typescript
import { defineConfig, devices } from "@playwright/test";

export default defineConfig({
  projects: [
    {
      name: "chromium",
      use: { ...devices["Desktop Chrome"] }
    },
    {
      name: "firefox",
      use: { ...devices["Desktop Firefox"] }
    },
    {
      name: "webkit",
      use: { ...devices["Desktop Safari"] }
    }
  ]
});
```

This configuration specifies browser projects; corresponding browser binaries must be installed in CI. Record browser versions so behavior changes after upgrades can be explained.

### 18.1. Test in clean browser contexts

Each independent test should use a fresh context or explicitly clear cookies/cache/service workers. Reusing contexts allows preflight caches and cookies from earlier tests to cause flaky results.

For preflight cache tests, purposefully issue two calls within the same context; for cold preflight tests, use a fresh context. Do not clear cache between the two calls when verifying cache behavior.

### 18.2. Testing desktop and mobile browsers

If the product supports mobile browsers, test at least the target browsers/versions on appropriate devices or emulators. Cookie policies, WebViews, and embedded browsers can differ from desktop browsers.

Do not infer iOS WebView or Android WebView behavior solely from desktop Safari/Chrome. Record browser engine, OS, and version in test results.

## 19. Comprehensive CORS test matrix

A test suite should include the following categories:

| Category | Positive case | Negative case |
|---|---|---|
| Origin | Origin in allowlist | Unknown origin, different scheme/port, `null` |
| Method | Allowed method | Disallowed method |
| Header | Allowed header | Disallowed custom header |
| Preflight | Valid `OPTIONS` then actual request | `OPTIONS` denied, actual request not sent |
| Credentials | Exact origin + ACAC + valid cookie | Wildcard + credentials, missing ACAC |
| Cookie | Proper `SameSite`/`Secure` | Blocked cookie or wrong domain/path |
| Response headers | Exposed header readable | Unexposed header unreadable |
| Error | `401`/`403`/`429`/`500` has CORS headers | Error response missing CORS headers |
| Cache | Proper `Vary: Origin` | Cached response from origin A served to origin B |
| Redirect | Permitted redirect chain | Redirect to disallowed origin |
| Fetch mode | CORS response readable | `no-cors` returns opaque response |
| XHR | Proper `withCredentials` | CORS error and HTTP error distinguished |
| EventSource | Permitted stream | Invalid origin or credentials |
| WebSocket | Valid origin and user | Unknown origin, unauthorized user |
| Resource API | Canvas readable when CORS is right | Canvas tainted when CORS is missing |
| Browser engine | Correct behavior on supported engines | Engine/version differences detected |

### 19.1. Recording both browser and server evidence

Each test case should collect:

- Browser engine and version.
- Document origin.
- API origin.
- Request mode and credentials mode.
- Request method and request headers.
- Whether preflight occurred.
- Response status and CORS headers.
- JavaScript result/error.
- Server-side request log.
- Whether cookies were sent.
- Redirect chain and cache behavior.

Do not rely solely on console screenshots as proof. Combine browser automation assertions, network events, and server-side logs.

## 20. Diagnosing CORS failures in DevTools

When the browser blocks a response, JavaScript typically sees only a generic message. DevTools helps distinguish preflight, response-header, network, and cookie errors.

### 20.1. Inspecting the Network panel

- Look for the `OPTIONS` request if the request requires preflight.
- Inspect `Origin`.
- Inspect `Access-Control-Request-Method`.
- Inspect `Access-Control-Request-Headers`.
- Check the status and response headers of the preflight.
- Confirm whether the actual request was sent.
- Inspect response headers of the actual request.
- Review the redirect chain.
- Inspect request cookies/blocked reasons if DevTools supports them.

### 20.2. Common symptoms

| Symptom | Possible cause |
|---|---|
| `OPTIONS` returns `401`/`403` | Authentication middleware blocks preflight |
| `OPTIONS` succeeds yet `POST` is not sent | Allowed method/header mismatch |
| `POST` reached the server yet JS reports CORS | Actual response lacks or has incorrect CORS headers |
| `200` in Network yet `fetch` rejects | Browser refuses to expose the response |
| Cookie absent from request | `SameSite`, `Secure`, domain/path, or third-party cookie policy |
| `response.headers.get()` returns `null` | Header not exposed or absent |
| Fails only after deploy/CDN | Cache missing `Vary: Origin` or different edge config |
| Fails only on redirect | Final origin or preflight/redirect behavior incompatible |
| Fails only in one browser | Engine, privacy policy, or version differences |

### 20.3. Console is not the whole answer

CORS error messages can differ across browsers. Test automation should assert observable behavior such as fetch resolve/reject, status/body, and server logs; avoid asserting verbatim console message text because phrasing is unstable across versions.

## 21. Private Network Access and changing browser policies

Some browsers implement or experiment with additional mechanisms when a public page accesses resources on a private network. These changes can add preflights or require dedicated response headers depending on browser/version and configuration.

If an application accesses an internal-network API from a public origin:

- Check the actual supported browsers/versions.
- Test private-network-related preflights if used by target browsers.
- Configure the server per browser documentation and deployment environment.
- Never treat browser permissions as a replacement for network segmentation or authentication.
- Never rely on an evolving browser feature as the sole security boundary.

Record versions and flags in CI when testing such features. Avoid enabling special flags just to make tests pass if production browsers lack the same configuration.

## 22. Integrating browser tests into CI/CD

Browser CORS tests should run as part of the security regression suite.

Reference pipeline:

1. Start the frontend test origin and API fixture origin.
2. Configure DNS/hosts and HTTPS certificates for test domains.
3. Start the gateway/reverse proxy if production uses one.
4. Seed test data and fake credentials.
5. Run unit/integration tests for policy and middleware.
6. Run Playwright on Chromium, Firefox, and WebKit.
7. Collect browser traces, screenshots, and server request logs on failure.
8. Clean up contexts, cookies, storage, and test data.
9. Block release if an unknown origin can read data or preflight policy is wrong.

### 22.1. Keeping tests deterministic

- Use a fixture server with fixed responses.
- Do not depend on third-party Internet APIs.
- Synchronize clocks when testing expiry.
- Create fresh contexts for independent tests.
- Wait for server logs using a correlation ID rather than fixed sleeps.
- Avoid sharing browser caches across tests unless controlled.
- Record browser versions and test environment details.
- Retry tests only to investigate flakiness, never to mask security failures.

### 22.2. Testing through a real gateway or equivalent configuration

If production CORS headers are added at the CDN/API gateway, tests hitting only the application port can miss actual behavior. Include at least one suite running through the same gateway configuration or an equivalent test deployment.

Ensure the gateway and application do not both add duplicate `Access-Control-Allow-Origin` headers, overwrite `Vary`, or drop CORS headers on error responses.

## 23. Common design mistakes

1. **Using `curl` to prove CORS works.** `curl` does not enforce the same-origin policy.
2. **Using Playwright `APIRequestContext` to test browser CORS.** It is an HTTP client, not a page context.
3. **Checking only `OPTIONS`.** The actual response can still lack CORS headers.
4. **Checking only that `fetch` rejects.** Does not reveal whether a simple request reached the server.
5. **Allowing every `Origin` via reflection.** Can let malicious websites read data.
6. **Using a wildcard with credentials.** Browsers refuse to expose the response.
7. **Forgetting `Vary: Origin`.** Caches may serve responses with the wrong CORS headers.
8. **Requiring authentication on preflight.** `OPTIONS` gets `401`/`403` before CORS middleware runs.
9. **Assuming CORS prevents CSRF.** Simple requests can still reach the server.
10. **Assuming CORS applies to WebSockets like Fetch.** WebSockets require server-side `Origin` validation and authorization during handshake.
11. **Confusing origin with site.** Testing subdomains does not cover cross-site cookies.
12. **Ignoring third-party cookie policies.** CORS is valid yet cookies are still withheld.
13. **Testing only `200` responses.** Error responses missing CORS headers prevent the frontend from reading errors.
14. **Not testing preflight caching.** Tests can pass due to stale cached entries.
15. **Using `Origin: null` as a trusted origin.** Opaque origins do not identify a trusted site.
16. **Not testing redirects.** Requests may terminate at a different origin.
17. **Running only Chromium.** Firefox/WebKit differences go undetected.
18. **Testing controllers while bypassing the gateway.** Headers may be added, stripped, or duplicated at the edge.
19. **Asserting verbatim browser console messages.** Tests become brittle when browsers reword messages.
20. **Putting production credentials into tests.** Traces or reports can leak secrets.

## 24. Browser CORS testing checklist

Before releasing CORS changes, verify:

- [ ] Tests run from a real document origin calling a different API origin.
- [ ] Same-origin, cross-origin same-site, and cross-site cases are tested.
- [ ] Tests use a browser page context, not only `curl` or `APIRequestContext`.
- [ ] `Origin` is generated automatically by the browser; tests do not mock it with manually set headers.
- [ ] Cases cover allowed origin, denied origin, differing scheme/port, and `null`.
- [ ] Cases cover safelisted requests without preflight.
- [ ] Cases cover requests requiring preflight due to method/header/content type.
- [ ] Preflight is processed before appropriate authentication middleware.
- [ ] Tests confirm the actual request is not sent when preflight fails.
- [ ] Tests confirm simple requests can reach the server even if JS cannot read the response.
- [ ] Credential tests use an exact allowed origin and `ACAC: true`.
- [ ] Wildcard origins with credentials are rejected.
- [ ] Cookie tests verify `SameSite`, `Secure`, domain, path, and third-party policies.
- [ ] Custom response headers are readable only when exposed.
- [ ] `4xx`/`5xx` error responses exhibit proper CORS behavior.
- [ ] Cache tests check `Vary: Origin` and cold/warm preflight.
- [ ] Redirect chains are verified through a real browser.
- [ ] Fetch, XHR, and EventSource are tested if used by the application.
- [ ] WebSockets have dedicated `Origin` validation and authorization.
- [ ] Resource APIs such as image/canvas are tested if cross-origin data reading is needed.
- [ ] Tests run on product-supported browser engines/versions.
- [ ] Server-side logs exist to correlate actual requests.
- [ ] CI retains traces/screenshots on failure without recording real credentials.
- [ ] Tests run through a gateway or production-equivalent deployment.
- [ ] CORS is treated as a response-sharing policy, not a replacement for authorization or CSRF protection.

## 25. Conclusion

CORS is a browser-enforced mechanism, so a configuration is considered verified only when tested from a real document origin inside a browser. Tests must distinguish preflighted from non-preflighted requests, assert both `OPTIONS` and actual responses, and correlate JavaScript outcomes with what the server actually received.

Credentials and cookies must be checked together with `Access-Control-Allow-Origin`, `Access-Control-Allow-Credentials`, `SameSite`, `Secure`, and third-party cookie policies. Response headers must be properly exposed; caches must differentiate `Origin`; redirects, error responses, and other browser APIs must also be tested against actual behavior.

A strong suite runs across target browser engines, uses clean contexts and a two-origin fixture, captures server-side evidence, and tests through a production-like gateway. CORS does not replace authorization or CSRF defense. By testing right where the browser enforces policy, engineering teams catch issues that unit tests and ordinary HTTP clients miss.
