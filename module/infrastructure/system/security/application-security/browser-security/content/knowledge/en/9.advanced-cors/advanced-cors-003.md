# Credentialed CORS: Sharing Responses Across Origins with Credentials

An application may host its frontend at `https://app.example.com` and its API at `https://api.example.net`. When a user logs in using a cookie issued by the API, the frontend needs to call the API and read the returned JSON. Because the two addresses have different origins, the browser enforces the Same-Origin Policy (SOP) and only allows JavaScript to read the response when the API server permits it via CORS.

This scenario is called **credentialed CORS**: a CORS request executed with a mode that sends credentials, typically cookies, where the response is only shared with JavaScript when the server responds with the proper headers permitting credentials. Misconfiguration can prevent the frontend from reading data, leak data to untrusted origins, or introduce additional CSRF risks.

This lesson belongs to the **Advanced CORS** chapter within `SECURITY_APPLICATION_SECURITY_BROWSER_SECURITY`: analyzing the boundaries between the browser, origins, cookies, and web applications; understanding SOP, CORS, and isolation mechanisms; and practicing XSS, CSRF, and clickjacking defenses using CSP, Trusted Types, security headers, and real-world behavior verification.

## 1. Learning Objectives

After this lesson, learners can:

1. Distinguish standard CORS from credentialed CORS.
2. Explain the `credentials` option of the Fetch API and `withCredentials` of `XMLHttpRequest`.
3. Configure `Access-Control-Allow-Origin` and `Access-Control-Allow-Credentials` accurately.
4. Analyze preflight, allowed methods/headers, actual responses, and preflight caching.
5. Understand the impact of `SameSite`, `Secure`, `HttpOnly`, and third-party cookie policies.
6. Design an origin allowlist, avoid arbitrary Origin reflection, and prevent improper response caching.
7. Distinguish CORS from authentication, authorization, and CSRF protection.
8. Verify behavior using DevTools, request/response headers, and server-side data state.

## 2. Origins and Credentials: Two Independent Questions

For HTTP(S), an origin is defined by the tuple **scheme + hostname + effective port**. Two URLs with different paths that share the same scheme, hostname, and port are same-origin; changing the scheme, hostname, or port creates a different origin.

| Frontend | API | Relationship |
| --- | --- | --- |
| `https://app.example.com` | `https://app.example.com/api` | Same origin |
| `https://app.example.com` | `https://api.example.com` | Cross-origin, typically same-site |
| `https://app.example.com` | `https://api.example.net` | Cross-origin, typically cross-site |
| `https://app.example.com` | `http://api.example.com` | Cross-origin and cross-site under schemeful SameSite |
| `https://app.example.com` | `https://api.example.com:8443` | Cross-origin due to different port |

**Credentials** are authentication information that the browser can attach to a request, such as cookies, TLS client certificates, or browser-managed HTTP authentication mechanisms. In common web applications, credentialed CORS usually refers to session cookies.

Two questions must be kept separate:

- **Are credentials sent?** Depends on the request's credentials mode, cookie scope, `SameSite`, `Secure`, login state, and browser privacy policies.
- **Can JavaScript read the response?** Depends on CORS response headers and browser rules.

A request can reach the server carrying cookies while JavaScript is still blocked from reading the response because CORS is invalid. Conversely, a valid CORS configuration does not automatically create cookies, log a user in, or grant access permissions to resources.

## 3. Fetch API: `same-origin`, `include`, and `omit`

The Fetch API has a `credentials` option to determine how the request uses credentials:

| Value | Behavior |
| --- | --- |
| `same-origin` | Only uses credentials for same-origin requests. This is the Fetch API default. |
| `include` | Allows using credentials even with cross-origin requests, if cookies and browser policies permit. |
| `omit` | Does not send credentials and does not handle credentials normally for that request. |

Example of a frontend calling a same-origin API:

```js
const response = await fetch('/api/profile');
const profile = await response.json();
```

With the default `credentials: 'same-origin'`, same-origin cookies may be sent subject to cookie conditions. CORS is not required for this request.

Example of a frontend calling a different-origin API that requires a session cookie:

```js
const response = await fetch('https://api.example.net/profile', {
  method: 'GET',
  credentials: 'include'
});

if (!response.ok) {
  throw new Error('Unable to load profile');
}

const profile = await response.json();
```

`include` instructs Fetch to use credentials for cross-origin requests, but **does not guarantee cookies will be sent**. Cookies must also satisfy host/domain, path, `Secure`, `SameSite`, expiration, and browser third-party cookie policies.

If cross-origin cookies or HTTP authentication are not needed, keep the default `same-origin` or use `omit` as required. Do not enable `include` for every API just to "fix CORS errors."

### XMLHttpRequest

For `XMLHttpRequest`, the corresponding property is `withCredentials`:

```js
const xhr = new XMLHttpRequest();
xhr.open('GET', 'https://api.example.net/profile');
xhr.withCredentials = true;
xhr.onload = () => {
  if (xhr.status >= 200 && xhr.status < 300) {
    console.log(xhr.responseText);
  }
};
xhr.send();
```

`withCredentials = true` requests the use of credentials for a CORS request. The server must still grant credentialed CORS permission; if the response fails the rules, JavaScript cannot read the body.

## 4. The Two Core Headers of Credentialed CORS

Suppose the frontend has origin `https://app.example.com` and the API allows that exact frontend to read credentialed responses. The API can return:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Access-Control-Allow-Origin: https://app.example.com
Access-Control-Allow-Credentials: true
Vary: Origin
```

Meaning:

- `Access-Control-Allow-Origin` (ACAO) specifies the origin allowed to read the response. For credentialed CORS, it must return **one specific origin**, not wildcard `*`.
- `Access-Control-Allow-Credentials` (ACAC) must have the exact lowercase value `true` when the response is shared with a credentialed request. There is no `*`, `yes`, or `True` substitute.
- `Vary: Origin` informs caches that the response can vary by the `Origin` request header, preventing a response allowed for origin A from being mistakenly served to origin B.

The origin in ACAO is an **origin**, not a full URL: no path, query, fragment, or trailing `/`. Scheme, hostname, and port must match the request origin.

### Why Is Wildcard ACAO Invalid?

The following response is invalid for JavaScript to read in a credentialed request:

```http
Access-Control-Allow-Origin: *
Access-Control-Allow-Credentials: true
```

When credentials mode is `include`, the browser does not accept a wildcard ACAO. The server must return a validated specific origin. If the frontend genuinely does not need credentials, a wildcard can be used for appropriate public resources; in that case, do not enable credentials unnecessarily.

### You Cannot List Multiple Origins in One ACAO

A response like:

```http
Access-Control-Allow-Origin: https://app.example.com, https://admin.example.com
```

is not a valid way to allow two origins. The server returns only **one ACAO value** per response. If there is a multi-origin allowlist, the server verifies the request's `Origin` and selects the single matching valid origin to return. Whenever the response varies by Origin, `Vary: Origin` must be sent.

## 5. Preflight in Credentialed CORS

Some cross-origin requests require the browser to send an `OPTIONS` preflight before the main request. This typically occurs when using a non-simple method, custom request headers, or `Content-Type: application/json`.

Example:

```js
await fetch('https://api.example.net/orders/42', {
  method: 'PATCH',
  credentials: 'include',
  headers: {
    'Content-Type': 'application/json',
    'X-CSRF-Token': csrfToken
  },
  body: JSON.stringify({ status: 'confirmed' })
});
```

The browser may send a preflight:

```http
OPTIONS /orders/42 HTTP/1.1
Host: api.example.net
Origin: https://app.example.com
Access-Control-Request-Method: PATCH
Access-Control-Request-Headers: content-type,x-csrf-token
```

The preflight declares the source origin, method, and headers the actual request intends to use. **The preflight request does not carry the actual request's credentials**; the server should not require a session cookie to answer this `OPTIONS` request. After the preflight is accepted, the actual request is sent according to credentials settings and cookie policies.

Illustrative preflight response:

```http
HTTP/1.1 204 No Content
Access-Control-Allow-Origin: https://app.example.com
Access-Control-Allow-Methods: GET, POST, PATCH
Access-Control-Allow-Headers: Content-Type, X-CSRF-Token
Access-Control-Max-Age: 600
Vary: Origin
```

On the actual request, the response needs the appropriate CORS headers, including:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Access-Control-Allow-Origin: https://app.example.com
Access-Control-Allow-Credentials: true
Vary: Origin
```

Ensure error responses also include appropriate CORS headers if the frontend needs to read error details. If only 200 responses have ACAO/ACAC while 401/403/500 responses lack them, the frontend typically sees only a generic CORS error instead of being able to read the actual status/body.

### Wildcards in Preflight Headers and Exposed Headers

For credentialed requests, do not rely on wildcards to replace explicit lists:

- `Access-Control-Allow-Origin: *` is invalid when credentials mode is `include`.
- `Access-Control-Allow-Headers: *` does not act as a general wildcard in credentialed requests; list the required headers.
- `Access-Control-Allow-Methods: *` likewise does not replace an explicit list of methods in credentialed requests.
- `Access-Control-Expose-Headers: *` does not mean exposing all response headers when credentials are used; list the header names to be read.

Explicit example:

```http
Access-Control-Allow-Headers: Content-Type, X-CSRF-Token
Access-Control-Allow-Methods: GET, POST, PATCH
Access-Control-Expose-Headers: X-Request-Id, X-RateLimit-Remaining
```

`Authorization` is a request header that must be explicitly declared in `Access-Control-Allow-Headers` when used; do not assume a wildcard includes it.

## 6. Cookies Remain Subject to Browser Policies

Credentialed CORS permits JavaScript to read the response under CORS; it **does not bypass cookie policy**. Cookies are only sent if they satisfy the relevant attributes and policies.

Example session cookie:

```http
Set-Cookie: __Host-session=OPAQUE_SESSION; Path=/; Secure; HttpOnly; SameSite=None
```

This is an example of a cookie needed in a cross-site context. `SameSite=None` must be paired with `Secure`; `HttpOnly` prevents JavaScript from reading the cookie directly; the `__Host-` prefix requires `Secure`, `Path=/`, and no `Domain` attribute. However, even a cookie valid under these attributes can still be blocked or partitioned by the browser under third-party cookie policies.

### Distinguishing Same-Origin, Same-Site, and Cross-Site

| Frontend and API | Same origin? | Same-site? | Cookie Notes |
| --- | --- | --- | --- |
| `https://app.example.com` and `https://app.example.com/api` | Yes | Yes | Same-origin request, no CORS needed. |
| `https://app.example.com` and `https://api.example.com` | No | Usually yes | Needs CORS for JavaScript to read response; cookie may be same-site depending on scope. |
| `https://app.example.com` and `https://api.example.net` | No | No | Cross-site cookies usually require `SameSite=None; Secure`, though third-party policies may still block them. |
| `http://app.example.com` and `https://api.example.com` | No | No under schemeful SameSite | Must inspect both scheme and cookie attributes. |

An API on a different subdomain is usually cross-origin yet same-site. Therefore, `SameSite=Lax` is not a mechanism that blocks all requests from other subdomains. If a subdomain is compromised or has a lower trust level, same-site cookies may still be sent in certain flows.

### Third-Party Cookie Restrictions and Partitioning

Modern browsers may block, restrict, or partition cookies in third-party contexts. Behavior depends on the browser, privacy settings, browsing mode, enterprise policies, and supported special APIs.

Consequently:

- `credentials: 'include'` does not force the browser to send cookies blocked by privacy policies.
- CORS succeeding does not prove cookies were sent; inspect request headers/cookies in Network.
- `SameSite=None; Secure` cookies are a prerequisite in many cross-site cases, but do not guarantee third-party cookies are always accepted.
- Storage partitioning may cause storage inside a third-party iframe to differ from storage when the same site is opened in a top-level tab.
- If the product depends on third-party login, evaluate top-level redirects, redirect-based login flows, or browser/provider-supported mechanisms.

Do not broaden cookie `Domain` or remove `SameSite` arbitrarily just to make an integration work. Precisely identify the frontend, API, site, and cookie requirements.

## 7. CORS Is Not Authentication, Authorization, or CSRF Protection

This is the most important security takeaway of credentialed CORS:

- **CORS** decides which origin's JavaScript can read the response.
- **Authentication** determines who the user or client is.
- **Authorization** determines what that identity is allowed to do on which resources.
- **CSRF protection** verifies that a state-changing request was sent in a valid context with confirmed intent.

A request can be executed by the server while the response is blocked from JavaScript by the browser due to missing CORS headers. Therefore, CORS does not guarantee that the server did not process the request.

For example, a malicious page can submit a form or a simple request to a banking API. If the browser sends the session cookie and the endpoint lacks CSRF checks, the operation can take place even though the malicious page cannot read the response. This explains why **CORS cannot replace CSRF tokens**.

### Protecting State-Changing Endpoints

For `PATCH /orders/42`, the server should:

1. Authenticate the session or token according to the architecture.
2. Check that the user is authorized to modify order 42 specifically.
3. Verify a CSRF token bound to the valid session/context when using automatically sent cookies.
4. Check `Origin` and/or Fetch Metadata as an additional layer, with a clear policy for absent headers.
5. Validate method, content type, payload data, and business state.
6. Mutate data only after all checks succeed.

Example client sending the token:

```js
await fetch('https://api.example.net/orders/42', {
  method: 'PATCH',
  credentials: 'include',
  headers: {
    'Content-Type': 'application/json',
    'X-CSRF-Token': csrfToken
  },
  body: JSON.stringify({ status: 'confirmed' })
});
```

The server must actually verify `X-CSRF-Token`. Requiring a custom header that triggers preflight can reduce some cross-origin browser requests if preflight is disallowed, but it should not be treated as the sole CSRF defense. Endpoints might be callable via forms or other mechanisms, and a CORS misconfiguration could reopen the path.

`GET` must never mutate business state. Do not create endpoints such as `GET /transfer?to=...` or `GET /delete?id=...`, because top-level navigations and forms can trigger such requests without JavaScript needing to read the response.

## 8. Designing a Safe Origin Allowlist

Servers often need to permit a specific set of frontends. Never reflect whatever `Origin` value the client sends.

### Server-Side Implementation Example

Pseudocode:

```js
const allowedOrigins = new Set([
  'https://app.example.com',
  'https://admin.example.com'
]);

function applyCors(request, response) {
  const origin = request.headers.origin;

  if (origin && allowedOrigins.has(origin)) {
    response.setHeader('Access-Control-Allow-Origin', origin);
    response.setHeader('Access-Control-Allow-Credentials', 'true');
    response.setHeader('Vary', 'Origin');
  }
}
```

This is illustrative logic; real frameworks manage multiple `Vary` headers and response headers in their own ways. If a response already has `Vary: Accept-Encoding`, **append** `Origin` to the `Vary` list instead of overwriting and losing the previous value.

### Unsafe Origin Validation Patterns

| Check Pattern | Problem |
| --- | --- |
| Reflecting any `Origin` into ACAO | Any website can be granted read access to credentialed responses if ACAC is also enabled. |
| Checking `origin.includes('example.com')` | Can accept `https://example.com.attacker.net`. |
| Checking `origin.endsWith('example.com')` | Can accept spoofed hostnames with misleading suffixes if hostname boundaries are not checked. |
| Comparing hostname only, ignoring scheme/port | Can allow HTTP or unintended ports. |
| Accepting `Origin: null` indiscriminately | Opaque-origin documents such as sandboxed iframes or `data:` URLs can send origin `null`. |
| Using overly broad regexes | Can accept untrusted subdomains or unintended hostname strings. |

Parse origins strictly per standards and compare against an exact configured list. The allowlist should be governed as security configuration, reviewed when adding new origins, and never derived directly from user input.

### The `Origin: null` Case

Certain contexts such as sandboxed iframes without `allow-same-origin`, `data:` URLs, or opaque-origin documents can send `Origin: null`. Do not allow `null` merely to make an iframe integration work. If a special flow must be supported, clearly define the threat model, verify messages/sources appropriately, and never grant read access to sensitive data to arbitrary opaque origins.

## 9. Caching and `Vary: Origin`

Suppose an API responds dynamically:

- A request from `https://app.example.com` receives `Access-Control-Allow-Origin: https://app.example.com`.
- A request from `https://admin.example.com` receives `Access-Control-Allow-Origin: https://admin.example.com`.

If a CDN or shared cache does not know the response depends on the `Origin` header, it may serve a response generated for origin A to a request from origin B. This can cause CORS errors or create the risk of sharing responses in the wrong context.

Set:

```http
Vary: Origin
```

when ACAO is selected dynamically based on Origin. Caches must incorporate `Origin` into the cache key per `Vary` semantics. If the response carries user-private data, set an appropriate cache policy such as `Cache-Control: private` or `no-store`, as needed; `Vary: Origin` **does not replace** identity-based cache control.

Do not cache credentialed responses across multiple users under a single cache key just because they share the same origin. Cookies/sessions and response payloads can differ between users on the same origin.

## 10. Common CORS Headers

| Header | Sent By | Role |
| --- | --- | --- |
| `Origin` | Browser | States the source origin of the request when required by request rules. |
| `Access-Control-Allow-Origin` | Server | Specifies the origin permitted to read the response. |
| `Access-Control-Allow-Credentials` | Server | Allows sharing the response when the request uses credentials; value must be `true`. |
| `Access-Control-Allow-Methods` | Server | Lists methods allowed for CORS/preflight requests. |
| `Access-Control-Allow-Headers` | Server | Lists request headers the client is allowed to send. |
| `Access-Control-Expose-Headers` | Server | Allows JavaScript to read additional response headers beyond the safelisted set. |
| `Access-Control-Max-Age` | Server | Suggests how long to cache preflight results, subject to browser limits. |
| `Access-Control-Request-Method` | Browser | The method the actual request intends to use, sent in preflight. |
| `Access-Control-Request-Headers` | Browser | The request headers the actual request intends to send, sent in preflight. |

A more complete response example for a credentialed API:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Access-Control-Allow-Origin: https://app.example.com
Access-Control-Allow-Credentials: true
Access-Control-Expose-Headers: X-Request-Id, X-RateLimit-Remaining
Vary: Origin
```

There is no need to expose every response header. Expose only the headers the frontend actually needs to read. Certain headers like `Set-Cookie` cannot be exposed to JavaScript via `Access-Control-Expose-Headers`; `Set-Cookie` is a forbidden response-header name. The browser handles cookies according to its own policy.

## 11. Hands-On: Credentialed CORS with Two Local Origins

The goal is to observe independently:

1. Whether the cross-origin request uses credentials.
2. Whether the preflight is accepted.
3. Whether JavaScript reads the response.
4. Whether cookies are actually sent.
5. Whether the request has server-side side effects even if the response is blocked by CORS.

Practice only in a local environment you control, with dummy data and test cookies.

### 11.1. Environment Diagram

```text
Frontend: http://localhost:3000
API:      http://localhost:4000
```

The two origins differ because their ports differ. In production, prefer HTTPS and `Secure` cookies; localhost has special rules for certain secure contexts, so HTTP experiments are only for learning CORS and do not fully simulate production cookie configurations.

### 11.2. Frontend Calling the API

```js
async function loadProfile() {
  const response = await fetch('http://localhost:4000/profile', {
    method: 'GET',
    credentials: 'include'
  });

  if (!response.ok) {
    throw new Error('API status: ' + response.status);
  }

  return response.json();
}

loadProfile()
  .then((profile) => console.log(profile))
  .catch((error) => console.error(error));
```

Do not add `mode: 'no-cors'` to "fix" errors. `no-cors` returns an opaque response whose body, status, and headers cannot be read by JavaScript in the normal way.

### 11.3. Expected API Response

For a request from `http://localhost:3000`, the API can return:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Access-Control-Allow-Origin: http://localhost:3000
Access-Control-Allow-Credentials: true
Vary: Origin
Set-Cookie: demo-session=opaque-value; Path=/; HttpOnly; SameSite=Lax
```

The cookie above is a test cookie. `SameSite=Lax` typically permits same-site requests; two localhost ports are different origins yet same-site in this context. To simulate production cross-site behavior, two distinct hostnames/sites and HTTPS are needed, and third-party cookie restrictions must also be taken into account.

### 11.4. Testing Preflight

Try a PATCH request:

```js
await fetch('http://localhost:4000/profile', {
  method: 'PATCH',
  credentials: 'include',
  headers: {
    'Content-Type': 'application/json',
    'X-CSRF-Token': 'demo-token'
  },
  body: JSON.stringify({ displayName: 'Demo' })
});
```

In Network, observe the `OPTIONS` request first. The API must respond allowing the origin, method `PATCH`, and headers `Content-Type` and `X-CSRF-Token`. Preflight does not carry the session cookie; only the actual PATCH request can carry cookies according to credentials/cookie policies.

### 11.5. Testing Deliberate Misconfigurations

Modify configuration only on the local API:

| Test Configuration | Expected Outcome |
| --- | --- |
| ACAO is `*`, ACAC is `true` | Browser refuses to share credentialed response. |
| ACAO does not match frontend origin | JavaScript cannot read the response. |
| Missing ACAC `true` | Credentialed response is not shared with JavaScript. |
| Preflight does not allow `PATCH` | Actual PATCH request is not sent via that preflight flow. |
| Preflight does not allow `X-CSRF-Token` | Actual request is blocked before sending via that preflight flow. |
| Simple GET request, response lacks CORS | Request may have reached the API; JavaScript cannot read the response. |
| Origin not in allowlist | API does not grant ACAO to that origin. |

When testing CORS errors, inspect both **Network and server logs**. A CORS error in the Console only tells you JavaScript was not permitted to read the response; it does not prove the request never reached the server or did not modify data.

## 12. Production Checklist

| Item | Review Question | Expected Outcome |
| --- | --- | --- |
| Origin allowlist | Are origins parsed and matched exactly? | Only approved origins receive ACAO. |
| Credentials | Does the API genuinely need cross-origin cookies? | Enable `include`/`withCredentials` only on requests that need it. |
| ACAO | Do credentialed responses have a specific origin? | Do not use `*`; do not return multiple origins in one header. |
| ACAC | Does the response have the exact value `true` when needed? | Header present on actual responses and related responses. |
| Preflight | Is OPTIONS handled properly for methods/headers? | Does not depend on session cookies to return preflight; actual requests still authenticate. |
| Cookies | Do cookies have appropriate `Secure`, `HttpOnly`, `SameSite`, and scope? | Cookies sent in the right context, without gratuitously widening `Domain`. |
| Third-party policy | Do browsers block/partition cookies? | Test target browsers and privacy modes. |
| CSRF | Do state-changing endpoints have appropriate tokens/Origin/Fetch Metadata? | Do not rely on CORS as the sole CSRF defense. |
| Authorization | Does the API check per-resource permissions? | CORS does not decide which data a user may view or edit. |
| Cache | Do responses varying by Origin have `Vary: Origin`? | Do not share caches across wrong contexts; private data has its own cache policy. |
| Error responses | Do 401/403/4xx/5xx responses have required headers? | Frontend can read legitimate errors; do not mask errors as generic CORS failures. |
| Logging | Are origins, cookies, and tokens over-logged? | Do not log cookies/tokens; redact at gateway, app, and APM. |

## 13. Self-Check Questions

1. Why does `credentials: 'include'` not guarantee cookies will be sent in every cross-origin request?
2. Why is a response with `Access-Control-Allow-Origin: *` and `Access-Control-Allow-Credentials: true` invalid?
3. Which components must the origin in `Access-Control-Allow-Origin` match? May a path or trailing `/` be included?
4. Why does preflight not carry session cookies while the actual request still can?
5. When an allowlist has multiple origins, why does the server return only one ACAO and need `Vary: Origin`?
6. Does CORS allowing a frontend to read a response mean the API has authenticated and authorized the user?
7. If a simple GET reaches the server but its response is blocked by CORS, could data have been changed? How can you verify?
8. How can two cross-origin yet same-site subdomains affect `SameSite` and CSRF?
9. Why should `Access-Control-Allow-Headers: *` not be used in place of an explicit list in credentialed CORS?
10. When browsers block third-party cookies, what architectural alternatives can replace trying to loosen cookie settings?

**Completion criteria:** learners can design a credentialed CORS flow with a clear origin allowlist, proper cookies, accurate preflight, and safe caching; and demonstrate that CORS only controls response sharing, while authentication, authorization, and CSRF protection must be enforced independently on the server.
