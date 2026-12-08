# Credentials mode — Controlling Credentials in Fetch and XMLHttpRequest

> **Chapter:** Fetch and XMLHttpRequest  
> **Objective:** Understand Fetch's credentials mode and distinguish `omit`, `same-origin`, and `include`; understand how credentials affect request and response cookies; configure credentialed CORS and preflight; compare with `XMLHttpRequest.withCredentials`; understand the limits of `SameSite` and third-party cookies; prevent CSRF and cache leaks, and test using DevTools.

## 1. What is credentials mode?

When the browser sends a request, in addition to the URL, method, and body, the request may carry authentication information such as cookies, HTTP authentication state, or TLS client certificates. These are collectively referred to as **credentials** in the Fetch model.

Credentials mode determines whether the browser sends credentials with a request and whether it accepts certain credentials from the response. This is part of the Fetch model and is especially important when a request goes to another origin.

Example:

```js
const response = await fetch("https://api.example.net/profile", {
  credentials: "include",
});
```

Here, the application asks Fetch to use credentials even when the URL has a different origin. This is still subject to other constraints such as CORS, cookie attributes, third-party cookie policy, secure context, and browser privacy policies.

**Credentials mode is not authorization.** It only controls how the browser uses authentication information in the request/response. The server must still verify identity, session, and resource access permissions.

## 2. What do credentials include?

In the context of Fetch, credentials typically include:

- **Cookies:** session cookies, login cookies, and other cookies matching the URL/request context.
- **HTTP authentication entries:** HTTP authentication credentials managed by the browser, such as Basic/Digest authentication state under browser mechanisms.
- **TLS client certificates:** client certificates if the connection and environment use this authentication mechanism.

An application-set header such as a bearer token in `Authorization` must be managed explicitly at the application and CORS layers. Do not assume that setting `credentials: "include"` causes the browser to automatically generate an access token or add an API authorization header.

Credentials are also not synonymous with every header in a request. For example, `Origin`, `Accept`, or `Content-Type` are metadata/request headers; they are not cookies or authentication credentials merely because they appear in a request.

## 3. The three Fetch credentials modes

Fetch supports three values:

| Mode | Sending credentials | Handling credentials from response |
| --- | --- | --- |
| `omit` | Does not send credentials | Does not use credentials from the response |
| `same-origin` | Sends credentials only for same-origin requests | Uses credentials only from same-origin responses |
| `include` | Allows sending credentials even with cross-origin requests | Allows using credentials from the response, subject to other browser policies |

Example:

```js
// Do not send credentials, even for a same-origin request.
fetch("/public-data", { credentials: "omit" });

// Send credentials only when the URL shares the same origin as the document.
fetch("/account", { credentials: "same-origin" });

// Allow credentials even when the URL is on a different origin.
fetch("https://api.example.net/account", {
  credentials: "include",
});
```

Fetch's default value is `same-origin`. Therefore, normal same-origin requests can carry matching cookies; cross-origin requests do not automatically send cookies by default just because the browser holds cookies for the target host.

## 4. `omit` mode

`omit` tells Fetch not to use credentials for the request:

```js
const response = await fetch("https://cdn.example.net/catalog.json", {
  credentials: "omit",
});

const catalog = await response.json();
```

This mode is suitable when loading public data or resources that do not need to be tied to the user's session.

Key points to remember:

- The browser does not send matching cookies with the request.
- The browser does not process response credentials such as cookies set from that response.
- The server cannot rely on a session cookie to identify the user via this request.
- CORS still applies if the request is cross-origin and JavaScript needs to read the response.
- `omit` does not delete cookies already stored in the browser; it only controls the current request.

If the application explicitly adds a header such as `Authorization`, treat it as an application-provided credential and verify the corresponding header/CORS rules. Do not use `omit` as a way to clear or revoke tokens in storage.

## 5. `same-origin` mode

`same-origin` is Fetch's default value:

```js
const response = await fetch("/api/me", {
  credentials: "same-origin",
});
```

For same-origin requests, the browser can send matching cookies and credentials. If the request goes to a different origin, the browser does not send credentials under this mode.

Example for a document at `https://app.example.com`:

| Request URL | Relationship | Credentials with `same-origin` |
| --- | --- | --- |
| `https://app.example.com/api/me` | Same-origin | Can send matching credentials |
| `https://app.example.com:8443/api/me` | Cross-origin | Not sent |
| `https://api.example.com/me` | Cross-origin | Not sent |
| `http://app.example.com/api/me` | Cross-origin | Not sent |

This mode is typically appropriate for applications calling same-origin APIs with session cookies. It does not mean the browser will send every cookie; cookies must still match Domain/Path, `Secure`, `SameSite`, expiry, and other browser policies.

## 6. `include` mode

`include` allows Fetch to send credentials even with cross-origin URLs:

```js
const response = await fetch("https://api.example.net/profile", {
  method: "GET",
  credentials: "include",
});

const profile = await response.json();
```

The target server must configure appropriate credentialed CORS if JavaScript needs to read the response. In addition, the browser only sends cookies when cookie policy permits it in that request context.

`include` does not guarantee cookies will be sent. A cookie can be excluded because:

- Domain or Path does not match.
- `Secure` is missing when the request requires HTTPS.
- `SameSite` does not allow the cookie in a cross-site context.
- Third-party cookies are blocked by the browser or user.
- The cookie has expired or been deleted.
- Storage/cookie partitioning places the cookie in a different partition.

Therefore, inspect the actual request in DevTools and do not infer that cookies were sent merely because the code sets `credentials: "include"`.

## 7. Credentials mode affects the response as well

Credentials mode does not only determine what is sent to the server. It also affects whether Fetch applies credentials from the response.

For example, the server returns:

```http
Set-Cookie: session_id=opaque-value; Path=/; Secure; HttpOnly; SameSite=None
```

If the request uses an appropriate credentials mode and cookie policies allow it, the browser can process `Set-Cookie`. If the request uses `omit`, or `same-origin` for a cross-origin response, cookies from that response are not processed as Fetch credentials.

JavaScript cannot read `Set-Cookie` using `response.headers.get("Set-Cookie")`. It is a forbidden response header name for frontend scripts; the browser handles cookies according to its rules.

Even when a CORS response succeeds, it does not mean JavaScript can read `Set-Cookie` values.

## 8. CORS required for credentialed cross-origin Fetch

Suppose a page runs at `https://app.example.com` and calls an API at `https://api.example.net`:

```js
const response = await fetch("https://api.example.net/profile", {
  credentials: "include",
});
```

If the API wants to allow the app's JavaScript to read a credentialed response, the server needs to return a specific origin and allow credentials:

```http
Access-Control-Allow-Origin: https://app.example.com
Access-Control-Allow-Credentials: true
Vary: Origin
```

Important requirements:

- `Access-Control-Allow-Origin` must be an explicitly allowed origin, not `*`.
- `Access-Control-Allow-Credentials` must be `true`.
- If the response varies by request `Origin`, use `Vary: Origin` and configure caches/CDNs accordingly.
- The server must validate `Origin` against an allowlist; do not echo back arbitrary client-sent values.
- Cookies remain subject to `SameSite`, `Secure`, and third-party cookie restrictions.

If the CORS check fails, JavaScript cannot read the response. The request may still have been sent and the server may have executed the action; CORS is neither authorization nor a CSRF defense.

## 9. Why wildcard is invalid with credentials

The following response is invalid for credentialed CORS:

```http
Access-Control-Allow-Origin: *
Access-Control-Allow-Credentials: true
```

When credentials mode is `include`, the browser requires `Access-Control-Allow-Origin` to exactly match the caller's origin. A wildcard cannot express that the server trusts a specific origin when sharing a credentialed response.

Correct example for a single application:

```http
Access-Control-Allow-Origin: https://app.example.com
Access-Control-Allow-Credentials: true
Vary: Origin
```

If supporting multiple applications, the server can:

1. Read the request `Origin`.
2. Compare it against a server-side configured allowlist.
3. If allowed, return the single verified origin in ACAO.
4. Return `Vary: Origin` so caches know the response depends on `Origin`.
5. Reject or withhold CORS permission for disallowed origins.

Do not do this:

```js
// Unsafe: reflecting Origin without verification.
res.setHeader("Access-Control-Allow-Origin", req.headers.origin);
res.setHeader("Access-Control-Allow-Credentials", "true");
```

Arbitrary reflection can turn every website into an allowed origin able to read credentialed responses.

## 10. Preflight and credentials

A CORS request with a non-simple method or header may require an `OPTIONS` preflight before the actual request.

Example:

```js
fetch("https://api.example.net/orders", {
  method: "PUT",
  credentials: "include",
  headers: {
    "Content-Type": "application/json",
    "X-Request-Id": "req-123",
  },
  body: JSON.stringify({ status: "confirmed" }),
});
```

The browser may send a preflight:

```http
OPTIONS /orders HTTP/1.1
Origin: https://app.example.com
Access-Control-Request-Method: PUT
Access-Control-Request-Headers: content-type,x-request-id
```

The preflight request does not carry the actual request's credentials. However, the preflight response must allow the required origin, method, and headers; when the actual request uses credentials, the CORS response must satisfy credentialed CORS requirements, including `Access-Control-Allow-Credentials: true` and a specific origin.

Example preflight response:

```http
HTTP/1.1 204 No Content
Access-Control-Allow-Origin: https://app.example.com
Access-Control-Allow-Credentials: true
Access-Control-Allow-Methods: PUT
Access-Control-Allow-Headers: Content-Type, X-Request-Id
Access-Control-Max-Age: 600
Vary: Origin
```

After the preflight succeeds, the browser sends the actual request according to the CORS protocol. If the preflight fails, the actual request is not sent in that flow.

Do not require the preflight endpoint to authenticate using the actual request's cookie; preflight does not carry credentials. Configure `OPTIONS` to return the proper CORS policy and protect the actual endpoint with authentication/authorization.

## 11. Preflight is not a complete CSRF measure

Not all cross-origin requests require a preflight. Certain simple requests, form submissions, or navigations can be sent without a preflight.

Therefore:

- CORS primarily controls whether JavaScript can read the response.
- Preflight restricts certain non-simple requests before the actual request is sent.
- CORS does not guarantee the server will not receive cross-site requests.
- CORS does not replace CSRF tokens, `SameSite` cookies, or `Origin` checks.

State-changing endpoints relying on session cookies require appropriate CSRF protection. Do not infer from an unreadable response that the operation did not occur.

## 12. `SameSite` cookies can block cookies even with `include`

Cookies have a `SameSite` attribute:

```http
Set-Cookie: session=opaque; Path=/; Secure; HttpOnly; SameSite=Lax
```

Common values:

| Value | General behavior |
| --- | --- |
| `Strict` | Restricts sending the cookie in cross-site contexts |
| `Lax` | Allows certain safe top-level navigations; restricts many other cross-site requests |
| `None` | Allows the cookie in cross-site contexts under `SameSite`, typically requiring `Secure` |

If a cookie is `SameSite=Lax` or `Strict`, a cross-site Fetch using `credentials: "include"` still cannot force the browser to send the cookie against the `SameSite` policy.

For cookies that need to work cross-site:

```http
Set-Cookie: session=opaque; Path=/; Secure; HttpOnly; SameSite=None
```

However, `SameSite=None; Secure` only satisfies the `SameSite` requirement; browsers can still block third-party cookies according to privacy settings or platform policies.

## 13. Third-party cookie blocking and storage partitioning

A request can be both cross-origin and third-party in an embedded context. Modern browsers may block or partition third-party cookies/storage to reduce tracking.

Example:

- Top-level site: `https://news.example`.
- Iframe/API: `https://accounts.partner.example`.
- The iframe calls the API with `credentials: "include"`.

Even though the code specifies `include`, third-party cookies may not be sent if the browser or user blocks third-party cookies. Some browsers have partitioned cookies/storage mechanisms; data may be partitioned by top-level site rather than shared globally.

This means the same embedded origin can have different state when embedded in two different top-level sites.

Do not build login or user identification assuming third-party cookies are always available. Prefer first-party architectures, appropriate redirect/login flows, or conditional storage access mechanisms when the product genuinely needs them.

## 14. Partitioned cookies and CHIPS

Cookies with the `Partitioned` attribute (CHIPS) are designed to store cookie state per partition key, typically tied to the top-level site:

```http
Set-Cookie: widget_session=opaque; Secure; HttpOnly; SameSite=None; Partitioned; Path=/
```

Partitioned cookies allow certain embedded integrations to maintain separate state for each top-level site without sharing the same third-party cookie across all websites.

Points to remember:

- Support and behavioral details depend on the browser.
- `Partitioned` does not replace CORS.
- The cookie still needs appropriate attributes and conditions, typically including `Secure` and `SameSite=None`.
- Partitioning does not make an iframe same-origin with its parent.
- Do not use partitioned cookies as the sole authorization mechanism; the server still verifies sessions and permissions.

When debugging, identify the top-level site, embedded origin, cookie attributes, and browser support. Do not assume a cookie was lost simply because it is not visible in another partition.

## 15. Fetch credentials and cookie attributes

Even when Fetch uses `include`, a cookie is only sent if all relevant conditions are satisfied:

| Condition | Question |
| --- | --- |
| Domain | Does the request host match the cookie host/domain? |
| Path | Does the request path match the cookie `Path`? |
| Secure | Is a `Secure` cookie being sent over HTTPS? |
| SameSite | Does the request context allow the cookie? |
| Expiry | Is the cookie still valid? |
| Third-party policy | Does the browser/user block third-party cookies? |
| Partition key | Does the cookie belong to the current top-level site's partition? |

Thus, credentials mode is one condition among many. It does not override cookie matching or privacy policies.

## 16. Comparing `XMLHttpRequest.withCredentials`

XMLHttpRequest uses the `withCredentials` property to control credentialed CORS requests:

```js
const xhr = new XMLHttpRequest();
xhr.open("GET", "https://api.example.net/profile");
xhr.withCredentials = true;
xhr.onload = () => {
  console.log(xhr.status, xhr.responseText);
};
xhr.onerror = () => {
  console.error("Request or CORS failed");
};
xhr.send();
```

Key differences:

| API | Credentials configuration | Default |
| --- | --- | --- |
| Fetch | `credentials: "omit" / "same-origin" / "include"` | `same-origin` |
| XMLHttpRequest | `xhr.withCredentials = true/false` | `false` for cross-origin credential sharing |

With XHR, `withCredentials` primarily controls sending credentials in cross-origin requests and accepting cookies from cross-origin responses. For same-origin requests, this property does not change how the browser sends same-origin credentials.

Therefore, do not interpret `withCredentials = false` as "XHR never sends cookies." Same-origin XHR can still send matching cookies according to browser rules.

## 17. XHR: setting `withCredentials` before `send`

Set the property before sending the request:

```js
const xhr = new XMLHttpRequest();
xhr.open("GET", "https://api.example.net/profile");
xhr.withCredentials = true;
xhr.responseType = "json";

xhr.onload = () => {
  if (xhr.status >= 200 && xhr.status < 300) {
    renderProfile(xhr.response);
  } else {
    showError("Unable to load profile.");
  }
};

xhr.onerror = () => showError("Network or CORS error.");
xhr.send();
```

Setting `withCredentials` after `send()` is too late to affect the request already sent. Set the property after `open()` and before `send()` for clear, readable code.

For a cross-origin XHR with `withCredentials = true`, the server must still return:

```http
Access-Control-Allow-Origin: https://app.example.com
Access-Control-Allow-Credentials: true
Vary: Origin
```

If the response does not satisfy CORS, JavaScript is not allowed to read the response even though the server may have received the request.

## 18. Comparing Fetch and XHR by scenario

| Scenario | Fetch | XHR |
| --- | --- | --- |
| Same-origin API using session cookie | Default `same-origin` is usually sufficient | Same-origin credentials are sent per browser rules; `withCredentials` does not need to be enabled just because it is same-origin |
| Cross-origin API not needing cookies | `credentials: "omit"` or default `same-origin` | `withCredentials = false` |
| Cross-origin API needing cookies | `credentials: "include"` | `withCredentials = true` |
| Cross-origin response needs to be read | CORS response must be valid | CORS response must be valid |
| Credentialed CORS | Specific ACAO + ACAC `true` | Specific ACAO + ACAC `true` |
| Third-party cookies blocked by browser | `include` does not bypass policy | `withCredentials` does not bypass policy |

Both Fetch and XHR are subject to CORS, cookie policy, and server authorization. Choose the API based on application needs; do not choose XHR merely to bypass CORS or cookie restrictions.

## 19. Explicit `Authorization` header vs. credentials mode

Applications can add a bearer token manually:

```js
fetch("https://api.example.net/data", {
  headers: {
    Authorization: "Bearer " + accessToken,
  },
});
```

This is an application-supplied header. It is not automatically generated by the browser merely because credentials mode is set to `include`.

The `Authorization` header typically causes cross-origin requests to require a preflight, and the server must allow that header:

```http
Access-Control-Allow-Headers: Authorization, Content-Type
```

Do not put tokens in URL query strings. URLs can appear in history, logs, analytics, or `Referer` depending on context. Keep tokens in an appropriate credential management mechanism and send them over HTTPS.

If using cookie sessions, CSRF protection is still needed. If using bearer tokens, tokens still need protection against XSS, logging, and insecure storage.

## 20. Credentials, CSRF, and authorization

Credentialed requests cause the browser to automatically attach session information in certain contexts. This is why cookie-based sessions require CSRF protection.

For example, another site might attempt to make a request to a state-changing endpoint. Even if that site's script cannot read the response due to CORS, a simple request may still be sent.

Defense layers:

- Session-bound CSRF tokens verified on the server.
- Appropriate `SameSite` cookies.
- Server-side `Origin`/`Referer` validation per policy where appropriate.
- Fetch Metadata such as `Sec-Fetch-Site` as an additional signal.
- Never use `GET` for state changes.
- Verify authentication, authorization, and resource ownership on the server.
- Accurate CORS allowlist for clients that need to read responses.

Do not treat `credentials: "omit"` on one frontend as a CSRF defense for an endpoint. An attacker can craft requests from another client or use forms/navigations independent of the application's Fetch code.

## 21. Redirects and credentials

Fetch may encounter a redirect from the initial URL to a different origin. The browser applies Fetch/CORS/credentials rules to requests in the redirect chain; do not assume credentials will be forwarded to every host in the redirect chain.

Implementation principles:

- Avoid redirecting credentialed APIs to hosts outside the allowlist.
- Do not put session tokens in query strings to pass them across redirects.
- Inspect the final origin and the destination endpoint's CORS response.
- Do not let user-controlled redirect endpoints point to arbitrary hosts.
- For cross-origin redirects, inspect Network to see which requests are actually sent and which cookies the browser selects.

A redirect does not merge two origins into one. The destination server must still authenticate the request and enforce its CORS policy.

## 22. Caching and responses containing credential-dependent data

Responses that vary by session or user should not be unintentionally cached in shared caches.

Example profile response:

```http
Cache-Control: private, no-store
Vary: Origin
Access-Control-Allow-Origin: https://app.example.com
Access-Control-Allow-Credentials: true
```

`private` restricts shared caches from storing the response; `no-store` instructs caches not to store the response. Choose the policy based on data sensitivity and cache architecture.

If ACAO varies by request `Origin`, `Vary: Origin` helps caches distinguish variants. However, CDNs may have their own cache keys; configure and test actual caching behavior.

Do not cache credentialed responses under a URL-only key if content changes by cookie/session. Misconfigured caching can serve one user's data to another user.

## 23. Complete example: Fetch credentialed CORS

Frontend:

```js
async function loadAccount() {
  const response = await fetch("https://api.example.net/account", {
    method: "GET",
    credentials: "include",
    headers: {
      Accept: "application/json",
    },
  });

  if (!response.ok) {
    throw new Error("Account request failed: " + response.status);
  }

  return response.json();
}
```

Server response:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Access-Control-Allow-Origin: https://app.example.com
Access-Control-Allow-Credentials: true
Vary: Origin
Cache-Control: private, no-store
```

Cookies previously set on the API host can be sent if Domain/Path, `Secure`, `SameSite`, expiry, partitioning, and third-party policies all permit it.

If the frontend and API are cross-site, cross-site cookies typically need appropriate configuration such as `SameSite=None; Secure`, though browsers may still block third-party cookies. Test on target browsers.

## 24. XHR credentialed CORS example

Frontend:

```js
function loadAccountWithXHR() {
  return new Promise((resolve, reject) => {
    const xhr = new XMLHttpRequest();
    xhr.open("GET", "https://api.example.net/account");
    xhr.withCredentials = true;
    xhr.responseType = "json";

    xhr.onload = () => {
      if (xhr.status >= 200 && xhr.status < 300) {
        resolve(xhr.response);
      } else {
        reject(new Error("HTTP " + xhr.status));
      }
    };

    xhr.onerror = () => reject(new Error("Network or CORS error"));
    xhr.send();
  });
}
```

The server needs the same credentialed CORS principles as Fetch: a specific origin, ACAC `true`, and appropriate cache variation.

Same-origin XHR does not require `withCredentials` just to send same-origin cookies. This property is primarily meaningful for cross-origin requests.

## 25. Testing credentials mode with DevTools

Practice in staging or a lab with two origins you control, such as `https://app.example.test` and `https://api.example.test`. Use mock cookies; do not use real sessions or real account data.

### Step 1 — Create test endpoints and cookies

The lab API sets non-sensitive cookies with variants:

- `SameSite=Lax`.
- `SameSite=None; Secure`.
- `Partitioned` if supported by the browser.

Record the host, `Path`, `Domain`, expiry, and `Secure`/`HttpOnly` attributes.

### Step 2 — Compare Fetch modes

From the app origin, send three requests to the API:

```js
fetch(API_URL, { credentials: "omit" });
fetch(API_URL, { credentials: "same-origin" });
fetch(API_URL, { credentials: "include" });
```

In Network, check whether request cookies are sent and compare the responses.

### Step 3 — Check CORS

Test:

- ACAO matching specific origin + ACAC `true`.
- ACAO wildcard + ACAC `true`.
- Missing ACAC.
- Origin not on the allowlist.

Observe CORS errors and determine whether the request reached the server.

### Step 4 — Check preflight

Send a `PUT` or custom header to trigger `OPTIONS`. Verify that the preflight does not carry cookie credentials, that the response allows the method/headers, and that the actual request is only sent when preflight succeeds.

### Step 5 — Compare XHR

Send a cross-origin XHR with `withCredentials=false` and then `true`. Then test same-origin XHR with both values to observe that the property does not change same-origin credential sending.

### Step 6 — Test `SameSite` and third-party policy

Embed the API/widget in a different top-level site. Test `Lax`, `Strict`, and `None; Secure` cookies and check whether the browser blocks third-party cookies or partitions cookies.

### Step 7 — Check response `Set-Cookie`

Inspect Application/Storage and the cookie jar. Try reading `response.headers.get("Set-Cookie")` in JavaScript; verify that scripts are not permitted to read this header. Check whether the cookie is actually stored or rejected by the browser.

## 26. Common error diagnosis

| Symptom | Possible cause | Resolution |
| --- | --- | --- |
| Cross-origin Fetch does not send cookies | Default `same-origin` mode or blocked by cookie policy | Use `include` when needed and check cookie attributes/browser policy |
| `include` is set but cookies still do not appear | `SameSite`, `Secure`, `Domain`, `Path`, expiry, or third-party blocking | Inspect the cookie jar and request context |
| CORS error when `credentials: "include"` | Wildcard ACAO, missing ACAC `true`, or origin mismatch | Return a specific origin and ACAC `true` |
| Preflight fails | `OPTIONS` missing allow-method/header or CORS response | Configure preflight; do not require cookies on `OPTIONS` |
| Actual request is not sent | Preflight did not succeed | Inspect `OPTIONS` in Network and fix the policy |
| Server processes request but JavaScript reports CORS | Response failed CORS check | Check server response; evaluate CSRF/side effects separately |
| XHR does not send cross-origin cookies | `withCredentials` not enabled or cookies blocked | Set `true` before `send()` and verify server CORS |
| Same-origin XHR lacks cookies | Invalid/expired/deleted cookie attributes or session | Check cookie host/path/`Secure`/expiry |
| Cannot read `Set-Cookie` from Fetch | Header is forbidden from frontend script access | Inspect cookies in browser storage; do not read the header via JS |
| Third-party cookies work in one browser but not another | Different privacy policies and partitioning | Design without relying on global third-party cookies |
| CDN returns ACAO for wrong origin | Cache does not vary by `Origin` or wrong cache key | Use `Vary: Origin` and configure cache keys/purge |

## 27. Common misconceptions

| Misconception | Correct understanding |
| --- | --- |
| "`include` guarantees the browser sends cookies." | Cookies remain subject to `SameSite`, `Secure`, `Domain`/`Path`, expiry, third-party blocking, and partitioning. |
| "`same-origin` mode sends all cookies." | Only credentials matching the URL and cookie policy are sent. |
| "`omit` deletes cookies from the browser." | `omit` only affects the current request/response; it does not delete stored cookies. |
| "CORS wildcard works with credentials." | Credentialed CORS requires a specific ACAO origin and ACAC `true`. |
| "Preflight sends cookies like the actual request." | CORS preflight does not carry the actual request's credentials. |
| "CORS blocks cross-site requests." | CORS primarily controls response sharing; simple requests can still reach the server. |
| "`withCredentials=false` means XHR does not send same-origin cookies." | Same-origin XHR still sends matching credentials; the property primarily affects cross-origin requests. |
| "Fetch `include` automatically adds a bearer token." | Applications must manage the `Authorization` header separately. |
| "`Set-Cookie` can be read via `response.headers`." | `Set-Cookie` is a forbidden response header for frontend JavaScript. |
| "`SameSite=None` bypasses all third-party cookie policies." | Browsers can still block or partition third-party cookies. |

## 28. Credentials mode checklist

- Choose `omit` for requests not needing credentials; `same-origin` for same-origin requests; `include` only when credentialed cross-origin is needed.
- Remember Fetch defaults to `same-origin`.
- Distinguish browser-managed credentials from application-set `Authorization` headers.
- For credentialed CORS, use a specific ACAO origin and ACAC `true`.
- Do not reflect `Origin` arbitrarily; use an allowlist and `Vary: Origin`.
- Configure `OPTIONS`/preflight without depending on the actual request's cookies.
- Do not treat CORS as CSRF protection or authorization.
- Verify `SameSite`, `Secure`, `Domain`, `Path`, expiry, and third-party cookie restrictions.
- Evaluate storage/cookie partitioning in embedded contexts.
- For cross-origin XHR needing credentials, set `withCredentials = true` before `send()`.
- Do not enable `withCredentials` just to send same-origin cookies.
- Do not try to read `Set-Cookie` from JavaScript; inspect browser cookie storage.
- Set appropriate `Cache-Control` for responses containing session-dependent data.
- Do not cache credentialed responses in shared caches if cache keys do not distinguish user/`Origin`.
- Test redirects, preflights, multiple browsers, and different top-level sites.
- Verify authentication, authorization, and CSRF on the server for all sensitive operations.

## 29. Self-check questions

1. What two directions of request/response does credentials mode control?
2. How do the three values `omit`, `same-origin`, and `include` differ?
3. Why is `same-origin` the default for Fetch?
4. Does `include` guarantee that cross-site cookies will be sent?
5. Which headers does a credentialed CORS response require?
6. Why is wildcard ACAO invalid when credentials mode is `include`?
7. Does preflight carry cookie credentials?
8. Why does CORS not replace CSRF protection?
9. What does `SameSite=None; Secure` solve and what does it not solve?
10. How do third-party cookie blocking and partitioning affect `include`?
11. How does Fetch credentials mode differ from `XMLHttpRequest.withCredentials` in its default?
12. Why can XHR with `withCredentials=false` still send same-origin cookies?
13. Why cannot JavaScript read `Set-Cookie`?
14. How should caching be configured for responses that vary by `Origin` or session?

**Key takeaway:** Fetch credentials mode determines to what extent the browser sends and processes credentials: `omit` uses no credentials, `same-origin` uses them only for the same origin and is the default, and `include` allows them even cross-origin. `include` does not bypass `SameSite`, `Secure`, third-party cookie blocking, or partitioning. Credentialed CORS requires a specific origin and ACAC `true`; preflight does not carry credentials. With XHR, `withCredentials` primarily enables cross-origin credential sharing, while same-origin credentials still follow browser rules. CORS does not replace server-side CSRF, authentication, or authorization.
