# Request Redirect Mode: Controlling How Fetch Handles HTTP Redirects

When an endpoint returns an HTTP redirect response, the browser can automatically send the next request to the URL in the `Location` header. The Fetch API lets applications choose this behavior via the `redirect` property of `Request`, with three values: `follow`, `error`, and `manual`. This choice affects whether the request automatically proceeds and whether JavaScript receives the final response or a restricted result.

Redirect mode is often confused with request modes such as `cors`/`no-cors`, credentials mode, or page navigation actions. These are separate mechanisms. `redirect` controls how Fetch handles redirect responses; it does not bypass the Same-Origin Policy, CORS, cookie policy, or server-side authorization checks.

This lesson belongs to the **Fetch and XMLHttpRequest** chapter, on the topic **Request redirect mode**, within the scope of **SECURITY_APPLICATION_SECURITY_BROWSER_SECURITY**: analyzing security boundaries between the browser, origin, cookies, and web applications to understand the Same-Origin Policy, CORS, and isolation mechanisms; practicing defense against XSS, CSRF, and clickjacking with CSP, Trusted Types, security headers, and verifying real-world behavior.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain HTTP redirects and the role of the `Location` header.
2. Distinguish `follow`, `error`, and `manual` in the Fetch API.
3. Configure redirect mode using `fetch()` and `Request()`.
4. Read `response.redirected`, `response.url`, and understand the limitations of an `opaqueredirect` response.
5. Distinguish redirect mode from request mode, credentials mode, and navigation.
6. Describe the impact of statuses 301, 302, 303, 307, and 308 on method and body.
7. Explain how redirect mode interacts with CORS, credentials, and cross-origin redirects.
8. Understand why XMLHttpRequest has no equivalent redirect mode option.
9. Identify open redirects, redirect downgrades, and redirect bugs in authentication/API flows.
10. Verify behavior using DevTools and a lab endpoint under your control.

## 2. How do HTTP redirects work?

A redirect is an HTTP response telling the client that a resource or operation needs to move to a different URL. The server typically sends a 3xx status along with a `Location` header.

Example response:

```http
HTTP/1.1 302 Found
Location: /account/current
Cache-Control: no-store
```

If the initial request is a `GET` to `/account`, the browser receives `302` and can send the next request to `/account/current`. The URL in `Location` can be a relative path or an absolute URL. For a relative URL, the client resolves it against the redirect response's URL.

### A redirect chain

```mermaid
sequenceDiagram
    participant JS as JavaScript
    participant B as Browser Fetch
    participant S1 as Server A
    participant S2 as Server B
    JS->>B: fetch("/old")
    B->>S1: GET /old
    S1-->>B: 302 Location: /new
    B->>S1: GET /new
    S1-->>B: 200 OK
    B-->>JS: Final response
```

In `follow` mode, Fetch handles the redirect chain automatically and JavaScript typically receives the final response. JavaScript does not receive each 3xx response as a separate callback chain.

### Redirects vs. page navigation

Two situations must be distinguished:

- **Fetch request:** JavaScript calls `fetch()` or `XMLHttpRequest` to retrieve data. `Request`'s redirect mode applies to the Fetch API.
- **Navigation:** the user clicks a link, submits a form, or the page assigns `location` to navigate the document. The browser manages navigation redirects under separate navigation rules.

You cannot set redirect mode for an `<a>` tag or a `location` assignment by adding a fetch option. If you need to control navigation, design appropriate URLs and navigation flows.

## 3. The three values of `Request.redirect`

Fetch defines three values:

| Value | Behavior | Typical JavaScript outcome |
| --- | --- | --- |
| `follow` | Automatically follows redirects and processes the subsequent response. This is the default. | Receives the final response if the entire chain is valid. |
| `error` | If a redirect is encountered, Fetch terminates with a network error. | The `fetch` Promise rejects, typically observed as a `TypeError`. |
| `manual` | Does not automatically follow redirects in the `follow` manner. The browser returns an `opaqueredirect` filtered response for a redirect response. | Cannot read the status, `Location` header, or body of the redirect response. |

The `Request.redirect` property is read-only when read from an already created `Request`. Choose the value via `RequestInit` when calling `fetch()` or creating a `Request`.

### 3.1. `follow`

`follow` is the default. Example:

```js
const response = await fetch('/legacy-profile');

console.log({
  status: response.status,
  redirected: response.redirected,
  finalUrl: response.url
});

const data = await response.json();
console.log(data);
```

If `/legacy-profile` returns a valid redirect to `/api/profile`, the browser follows the redirect and the final response may be 200. `response.redirected` indicates whether the request went through a redirect; `response.url` indicates the final URL of the response when that information is allowed to be exposed.

`follow` fits many normal requests, such as legacy endpoints redirecting to new endpoints or canonicalized resource URLs. However, do not assume every API endpoint should be allowed to redirect.

### 3.2. `error`

`error` instructs Fetch to fail if the response encounters a redirect:

```js
try {
  const response = await fetch('/api/profile', {
    redirect: 'error'
  });

  const profile = await response.json();
  renderProfile(profile);
} catch (error) {
  console.error('Request did not complete:', error);
  showMessage('Unable to load data from the configured endpoint.');
}
```

If the server returns 301, 302, 303, 307, or 308, `fetch()` rejects instead of automatically sending a request to the next URL. JavaScript does not receive a normal `Response` to read the status or `Location`.

This mode is useful when an API contract requires the endpoint to return a response directly—for example, a JSON endpoint that must not redirect to an HTML login page or another host. It helps detect unexpected redirects by making the request fail explicitly.

**Limitation:** the initial request is still sent to the endpoint. `error` only prevents Fetch from continuing to follow the redirect after receiving the redirect response; it does not block the first request and does not replace authentication, authorization, or CSRF protection.

### 3.3. `manual`

`manual` lets the application request manual redirect handling mode:

```js
const response = await fetch('/lab/redirect', {
  redirect: 'manual'
});

console.log({
  type: response.type,
  status: response.status,
  location: response.headers.get('Location')
});
```

In the browser, if the request encounters a redirect, the response is typically an **opaqueredirect filtered response**. Key characteristics:

- `response.type` is `opaqueredirect`.
- `response.status` is `0`.
- Headers are hidden, so reading `Location` returns `null`.
- The body cannot be read and is typically `null`.

This is an intentional security restriction. Page JavaScript is not directly given a response's redirect URL in a way that could leak cross-origin information or break Fetch policy.

If the request does not encounter a redirect, `manual` does not turn every response into `opaqueredirect`; a normal response can still be returned according to the request mode and corresponding response filtering rules.

### `manual` is not a way to read `Location`

A common misconception is setting `redirect: 'manual'` and then reading:

```js
const response = await fetch('/lab/redirect', {
  redirect: 'manual'
});

const destination = response.headers.get('Location');
```

In browsers, this does not provide the redirect destination URL. For an `opaqueredirect` response, the `Location` header is hidden. If the application needs to know the destination URL to display or make decisions, design a dedicated API endpoint that returns server-validated destination data allowed via appropriate CORS; do not rely on a filtered redirect response.

## 4. Configuring redirect mode

### Passing directly to `fetch()`

```js
const response = await fetch('/api/data', {
  method: 'GET',
  redirect: 'follow'
});
```

If `redirect` is omitted, the default is `follow`.

### Creating a `Request` beforehand

```js
const request = new Request('/api/data', {
  method: 'GET',
  credentials: 'same-origin',
  redirect: 'error'
});

console.log(request.redirect); // error

const response = await fetch(request);
```

A `Request` can be created once with the desired properties and passed to `fetch()`. The `redirect` property is fixed according to the configuration at `Request` creation time; to change it, create a new `Request` or pass an appropriate `RequestInit`.

### Inspecting the current configuration

```js
const request = new Request('/api/report', {
  redirect: 'manual'
});

console.log(request.redirect);
```

The result is the configured `redirect` value. Reading this property does not predict whether the server will redirect and does not reveal the destination URL.

## 5. Redirect statuses and method/body behavior

Not all 3xx statuses have the same semantics for method and body. Fetch applies method-conversion rules when following redirects:

| Status | Common meaning | Method rule in Fetch |
| --- | --- | --- |
| 301 Moved Permanently | The resource has moved permanently. | If the request is `POST`, the method changes to `GET` and the body is dropped. |
| 302 Found | Temporary redirect. | If the request is `POST`, the method changes to `GET` and the body is dropped. |
| 303 See Other | Redirects to another resource to retrieve the result. | Methods other than `GET`/`HEAD` change to `GET` and the body is dropped. |
| 307 Temporary Redirect | Temporary redirect, preserving method. | Preserves method and body. |
| 308 Permanent Redirect | Permanent redirect, preserving method. | Preserves method and body. |

These rules describe Fetch behavior when following redirects. The client may not follow the redirect if redirect mode is `error`/`manual` or if another error occurs.

### Why 307/308 matter for write requests

Suppose the client sends:

```js
await fetch('/api/submit', {
  method: 'POST',
  headers: {
    'Content-Type': 'application/json'
  },
  body: JSON.stringify({ item: 'demo' }),
  redirect: 'follow'
});
```

If the endpoint returns 307 or 308, Fetch preserves `POST` and the body when sending to the new URL. With 301/302, `POST` is converted to `GET`; with 303, any method other than `GET`/`HEAD` is converted to `GET`.

If the body is a non-replayable stream, Fetch may be unable to perform a redirect that requires resending the body, and the request will fail. Do not design write APIs assuming every request body can be replayed.

### Do not use redirects as a transaction retry mechanism

The server may already have received and processed the first request before sending a redirect response. A redirect does not prove the initial operation did not happen. For order creation, payment, or data update operations, use idempotency keys and confirm state from the server.

## 6. Redirect mode vs. other `Request` properties

`Request` has several properties controlling different aspects:

| Property | Example values | Question it answers |
| --- | --- | --- |
| `mode` | `cors`, `same-origin`, `no-cors` | Which origins may the request go to and how is the response filtered? |
| `redirect` | `follow`, `error`, `manual` | How are redirect responses handled? |
| `credentials` | `omit`, `same-origin`, `include` | When are credentials like cookies sent and response credentials processed? |
| `cache` | `default`, `no-store`, `reload`, `force-cache` | How does the browser interact with the HTTP cache? |
| `method` | `GET`, `POST`, `PUT`, `DELETE` | Which HTTP method does the request use? |

Example:

```js
const response = await fetch('https://api.example.test/profile', {
  mode: 'cors',
  credentials: 'include',
  redirect: 'error',
  cache: 'no-store'
});
```

In this example:

- `mode: 'cors'` applies CORS rules for the cross-origin request.
- `credentials: 'include'` tells Fetch to use credentials per browser cookie/credential rules.
- `redirect: 'error'` makes the request fail if it encounters a redirect.
- `cache: 'no-store'` controls HTTP cache interaction per Fetch cache mode.

These properties do not replace one another. `redirect: 'error'` does not turn a request into `same-origin`, does not bypass CORS, and does not disable cookies on the initial request.

### `no-cors` is not a way to bypass redirects/CORS

Request mode `no-cors` produces an `opaque` response with very limited readability. It does not allow JavaScript to arbitrarily read cross-origin responses and is not a replacement for CORS. An `opaque` response differs from `opaqueredirect`: the former relates to `no-cors` responses, while the latter relates to `manual` redirect mode.

## 7. Redirects and CORS

Redirect mode does not disable CORS. If a cross-origin Fetch is configured with `mode: 'cors'`, the browser still enforces CORS on responses per Fetch/CORS rules. Redirecting to a different origin can change where the request goes and can cause CORS errors if the redirect chain or final response fails to meet required checks.

Example:

```text
https://app.example.test
    -> fetch("https://api.example.test/v1/profile")
    -> 302 Location: https://identity.example.test/profile
    -> final response from identity.example.test
```

The application must inspect Console and Network to verify whether the redirect chain is accepted by the browser and whether the final response is allowed to be shared with the calling origin.

### Redirect is not a CORS preflight bypass

A request may require preflight due to a non-simple method or header. Having an endpoint redirect does not turn the request into a simple request and does not bypass preflight/CORS. Some redirect chains combining preflight and cross-origin hops have support differences across browsers; test on target browsers rather than assuming every chain behaves identically.

### CORS credentialed requests

If using `credentials: 'include'` for a cross-origin request, the server must configure appropriate credentialed CORS, including `Access-Control-Allow-Credentials: true` and a specific `Access-Control-Allow-Origin` rather than a wildcard. Cookies also depend on `Domain`, `Path`, `Secure`, `SameSite`, and browser third-party cookie policies.

Redirecting to a different origin does not mean cookies from the first origin are sent unchanged to the destination. The browser evaluates cookies against the destination URL and cookie policy. Nor should an `Authorization` header be assumed to be preserved across cross-origin redirects; Fetch strips `Authorization` when redirecting to a different origin per redirect rules.

### Do not use redirects to bypass CORS

If an API needs the frontend to read data, configure CORS on the endpoint actually serving the data and design clear URLs. Redirecting to another host does not automatically permit the destination host to share its response.

## 8. Redirects and credentials

Credentials in Fetch can include cookies and browser-managed authentication state. Distinguish credentials mode from an `Authorization` header added manually by the application.

### Cookies are re-evaluated against the destination URL

Cookies are sent according to `Domain`/host-only, `Path`, `Secure`, `SameSite`, expiry, and partitioning rules. When a redirect changes the URL or origin, the browser applies these rules to the subsequent request.

Do not place session IDs, access tokens, or secret data in query strings to "pass" them across redirects. URLs can appear in browser history, server logs, proxies, analytics, and `Referer` headers depending on policy.

### `Authorization` header and cross-origin redirects

Example where the client adds `Authorization` manually:

```js
await fetch('https://api.example.test/resource', {
  headers: {
    Authorization: 'Bearer demo-token'
  },
  redirect: 'follow'
});
```

If the request is redirected to a different origin, Fetch strips the `Authorization` header before sending the request to the new origin per redirect rules. This mitigates the risk of sending the original host's credentials to another host.

Do not rely solely on this mechanism to protect all kinds of secrets. Do not embed credentials in the URL or body of a request that might be redirected to an untrusted host. The server must validate and restrict redirect targets.

### Redirect is not a CSRF defense

`redirect: 'error'` only controls whether Fetch continues following redirects. It does not prevent the first request from being sent and is not a CSRF defense. If the browser automatically attaches cookies to the request, the application still needs appropriate `SameSite`, CSRF tokens, `Origin`/`Referer` validation where appropriate, and server-side authorization.

## 9. `manual` mode and `opaqueredirect` responses

`manual` mode has an important limitation that must be clearly understood to avoid flawed designs.

### Why does the browser hide `Location`?

The `Location` header can point to another origin. If JavaScript were always allowed to read cross-origin redirect responses, applications could inadvertently leak information about internal systems or protected resources. Fetch therefore provides a filtered response of type `opaqueredirect`.

### Observing the response

```js
const response = await fetch('/lab/redirect', {
  redirect: 'manual'
});

console.log(response.type); // opaqueredirect when redirected
console.log(response.status); // 0
console.log(response.headers.get('Location')); // null
console.log(response.body); // null
```

Do not use `response.status === 302` to detect redirects in `manual` mode in a browser. The status is masked as `0`.

### When the application needs to know the redirect target

Create a JSON endpoint with an explicit contract, for example:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store

{"nextUrl":"/account/overview"}
```

The frontend reads `nextUrl` as data, then navigates only if the URL passes an appropriate allowlist check. The server should not return an arbitrary user-supplied URL for the client to navigate to without validation.

For cross-origin redirects, the server should return an identifier or a destination validated against business policy. Do not reflect unvalidated `next`/`returnUrl` parameters.

### `manual` in a Service Worker

A service worker can also observe `fetch` events and call `fetch()` with a `Request`. However, redirect responses in `manual` mode are still restricted by filtered responses; the worker cannot rely on it to read a hidden `Location` header. If the worker needs to coordinate navigation, design explicit application responses/routes or construct `Response.redirect()` with a validated destination.

## 10. How does XMLHttpRequest handle redirects?

XMLHttpRequest (XHR) does not provide a redirect mode option equivalent to `Request.redirect`. The browser automatically handles redirects according to the XHR/Fetch network layer rules. JavaScript typically receives the final response if the request succeeds and can read the final URL via `responseURL`.

Example:

```js
const xhr = new XMLHttpRequest();

xhr.open('GET', '/legacy-profile');
xhr.onload = () => {
  console.log({
    status: xhr.status,
    finalUrl: xhr.responseURL,
    responseText: xhr.responseText
  });
};

xhr.onerror = () => {
  console.error('XHR network/CORS error');
};

xhr.send();
```

`responseURL` provides the final URL after redirects as supplied by the browser; it does not expose the entire redirect chain or allow blocking follows via a `redirect` property.

### Comparing Fetch and XHR

| Capability | Fetch | XMLHttpRequest |
| --- | --- | --- |
| Configure `follow`/`error`/`manual` redirect | Yes via `RequestInit.redirect` | No equivalent API. |
| Default behavior | `follow` | Browser automatically follows redirects. |
| Inspect final URL | `response.url` | `responseURL` |
| Know if redirected | `response.redirected` | No equivalent standard `redirected` flag; URLs can be compared if appropriate. |
| Read cross-origin redirect `Location` | Restricted; `manual` returns `opaqueredirect` | No manual redirect mechanism to inspect individual hops. |

If failing on API redirects is required, Fetch with `redirect: 'error'` is the more direct choice. With XHR, server/API contracts and checking the final URL/response content are indirect detection approaches; they do not turn XHR into a manual redirect client.

## 11. `Response.redirect()` is not `Request.redirect`

Two similarly named APIs serve different purposes:

- `Request.redirect` is the request's redirect handling mode: `follow`, `error`, or `manual`.
- `Response.redirect(url, status)` creates a redirect `Response`, commonly used in service workers or response-generating code.

Example:

```js
const redirectResponse = Response.redirect(
  '/account/overview',
  302
);

console.log(redirectResponse.status);
```

This snippet creates a redirect response with the corresponding `Location` header. It does not configure how another `fetch()` handles redirects.

In a service worker, `Response.redirect()` can be returned from a `fetch` handler for the browser to continue handling the redirect. The destination must be validated and within the intended scope of the application; do not forward arbitrary URLs from query parameters.

## 12. Security risks related to redirects

Redirects are valid HTTP behavior but can introduce risks if targets or authentication flows are uncontrolled.

### 12.1. Open redirect

An open redirect occurs when an application accepts a destination URL from untrusted input and redirects the user to that URL without validation.

Dangerous design example:

```text
/login?returnUrl=https://attacker.example/fake-login
```

An attacker can send a link bearing the application's trusted hostname that subsequently sends the user to a spoofed page. Open redirects can also aid phishing or break OAuth flows if redirect URI validation is weak.

Mitigations:

- Prefer internal routes/paths over user-supplied absolute URLs.
- Parse the URL and validate origin/host against an allowlist.
- Reject non-HTTPS schemes in production environments.
- Do not use string checks like `startsWith(domain)` to validate hostnames.
- Normalize the URL before comparison and check username/password components as well if absolute URLs are accepted.
- For OAuth/OIDC, register exact redirect URIs and validate them at the authorization server.

### 12.2. Redirecting to HTTP

An HTTPS page redirected down to HTTP can expose data in transit and cause mixed content/downgrades depending on the request type. Do not use redirect mode to treat a downgrade redirect as safe.

Mitigations:

- Configure only HTTPS URLs in the application.
- Use HSTS for eligible hostnames.
- Inspect redirect chains in DevTools and server logs.
- Do not redirect credentials or sensitive data to HTTP endpoints.

### 12.3. Redirecting to a login page instead of JSON

An API with an expired session may return 302 to a login page. With Fetch's default `follow`, the frontend may receive the login page HTML and fail when parsing JSON. With `redirect: 'error'`, the request rejects immediately upon encountering the redirect, making contract violations clearer to detect.

A better design is for the API to return an appropriate status such as 401/403 and a JSON error payload per the contract. The frontend then explicitly navigates the user if needed.

### 12.4. Long redirect chains or loops

Redirect loops or excessively long chains can cause requests to fail and introduce latency. Browsers enforce limits on redirect counts; applications should not depend on a specific number.

Inspect Network to find redirect loops, incorrect canonical URLs, conflicting HTTP/HTTPS redirects, or authentication middleware continuously redirecting.

### 12.5. Data exposure via URLs

Do not place tokens, passwords, reset codes, or PII in query strings just to carry them across redirects. URLs can be recorded in logs, browser history, analytics systems, or `Referer` depending on policy. Use cookies/sessions or appropriate server-side exchange mechanisms.

### 12.6. Redirect does not replace authorization

The server must verify permissions on every request to the destination endpoint. The fact that a user was redirected from page A to page B does not prove they are authorized to read data at B. Do not trust redirect parameters or UI state as proof of authorization.

## 13. Choosing redirect mode by use case

| Use case | Recommended setting | Reason |
| --- | --- | --- |
| Loading resources from legacy URLs with valid redirects | `follow` | The browser retrieves the final resource. |
| JSON API contract must not redirect | `error` | Fails explicitly if auth middleware or proxy returns an unexpected 3xx. |
| Application wants to control redirect flow | `manual` only if filtered responses are acceptable | Cannot read `Location` in browsers; requires a separate metadata API. |
| Navigating to another page | Use links/forms/`location` | Fetch's redirect mode does not apply to navigation. |
| Legacy XHR | Browser auto-follows; check `responseURL`/contract | XHR has no redirect mode. |
| State-writing `POST` | Design API to return response directly | Avoids unintended method/body transformation and resending. |

No single configuration fits every endpoint. Set redirect policy according to each request's contract and test the 3xx statuses that servers, proxies, or auth layers might return.

## 14. Practice: inspecting redirect mode with DevTools

Practice on localhost or HTTPS staging under your control. Use only mock data and lab endpoints. Do not test redirecting credentials to external hosts.

### 14.1. Prepare lab endpoints

Create three endpoints:

| Endpoint | Response |
| --- | --- |
| `/lab/final` | Returns JSON containing the received URL and method. |
| `/lab/redirect` | Returns 302 with `Location` pointing to `/lab/final`. |
| `/lab/redirect-307` | Returns 307 with `Location` pointing to `/lab/final`. |

Example headers for the redirect endpoint:

```http
HTTP/1.1 302 Found
Location: /lab/final
Cache-Control: no-store
```

For the 307 endpoint, change the status to `307 Temporary Redirect`. The final endpoint should return JSON and echo the mock method/body for observation. Do not log credentials or PII.

### 14.2. Test `follow`

```js
const response = await fetch('/lab/redirect', {
  redirect: 'follow'
});

console.log({
  status: response.status,
  redirected: response.redirected,
  url: response.url
});

console.log(await response.json());
```

Observe Network: the request to `/lab/redirect` receives 302, then the browser sends a request to `/lab/final`. JavaScript receives the final response.

### 14.3. Test `error`

```js
try {
  await fetch('/lab/redirect', {
    redirect: 'error'
  });
  console.log('No redirect occurred');
} catch (error) {
  console.log('Fetch rejected on redirect:', error.name);
}
```

Observe Network and Console. Confirm that the initial endpoint is still called, but the request does not continue to `/lab/final`.

### 14.4. Test `manual`

```js
const response = await fetch('/lab/redirect', {
  redirect: 'manual'
});

console.log({
  type: response.type,
  status: response.status,
  location: response.headers.get('Location'),
  body: response.body
});
```

In the browser, confirm the response is `opaqueredirect`, status `0`, and `Location` is unreadable. Do not interpret `null` as the server omitting `Location`; the header was filtered by the browser.

### 14.5. Compare 302 with 307

Send `POST` with a mock payload:

```js
async function testPostRedirect(path) {
  const response = await fetch(path, {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json'
    },
    body: JSON.stringify({ value: 'demo-only' }),
    redirect: 'follow'
  });

  return response.json();
}

console.log(await testPostRedirect('/lab/redirect'));
console.log(await testPostRedirect('/lab/redirect-307'));
```

Compare the method/body received by `/lab/final`. With 302, `POST` is converted to `GET` and the body is dropped. With 307, `POST` and the body are preserved if the body is replayable.

### 14.6. Test XHR

```js
const xhr = new XMLHttpRequest();
xhr.open('GET', '/lab/redirect');
xhr.onload = () => {
  console.log({
    status: xhr.status,
    responseURL: xhr.responseURL,
    body: xhr.responseText
  });
};
xhr.onerror = () => console.error('XHR failed');
xhr.send();
```

Observe XHR automatically following the redirect and `responseURL` pointing to the final URL. Confirm XHR has no redirect mode option.

### 14.7. Evidence to record

| Evidence | What to confirm |
| --- | --- |
| Network redirect chain | A 3xx response and subsequent request appear when following. |
| `follow` result | `response.redirected` and `response.url` reflect the final result. |
| `error` result | `fetch` rejects and no follow-up request goes to the final endpoint. |
| `manual` result | `response.type` is `opaqueredirect`; status/headers/body are restricted. |
| 302 `POST` | Method changes to `GET` per Fetch redirect rules. |
| 307 `POST` | Method/body preserved if replayable. |
| XHR | Auto-follows and provides final `responseURL`, with no redirect mode. |

## 15. Common errors

| Symptom | Possible cause | Resolution |
| --- | --- | --- |
| `fetch` returns HTML instead of JSON | API redirects to login page and Fetch follows | Have API return 401/403 JSON; frontend navigates per contract. |
| `fetch` rejects with `TypeError` | `redirect: 'error'` encountered 3xx or other network/CORS error | Inspect Network and Console to distinguish causes. |
| `manual` status is `0` | Response is `opaqueredirect` and filtered | Do not read `Location`; use a separate metadata endpoint. |
| `Location` is `null` in `manual` | Header hidden by browser | Expected behavior; do not conclude server omitted the header. |
| `POST` becomes `GET` after redirect | 301/302/303 applies method-change rules | Use non-redirecting endpoint or 307/308 when semantics require preserving method. |
| `POST` 307 fails | Non-replayable stream body or other error | Design replayable bodies and idempotent write APIs. |
| Cross-origin redirect fails CORS | Response/redirect chain fails CORS or credentials policy | Inspect each hop, ACAO, ACAC, cookies, and Console. |
| XHR cannot block redirects | XHR lacks redirect mode | Fix API contract or migrate appropriate requests to Fetch. |
| Redirect goes to an unfamiliar host | Open redirect or server/proxy misconfiguration | Allowlist destinations on the server; do not reflect arbitrary URLs. |
| First request still sent with `error` | `error` only blocks the follow step | Do not use `redirect: 'error'` to block the initial request or as CSRF defense. |

## 16. Production checklist

| Item | Review question | Expected outcome |
| --- | --- | --- |
| API contract | Can JSON endpoints redirect unexpectedly? | API returns clear JSON/401/403 status instead of login HTML redirects. |
| Redirect mode | Should the request use `follow`, `error`, or `manual`? | Configured per use case and contract. |
| `manual` | Does code assume `Location` can be read from `opaqueredirect`? | Uses a separate metadata endpoint if destination must be known. |
| Method/body | Does the server use 301/302/303 or 307/308 for write requests? | Semantics are intentional; write operations are idempotent. |
| CORS | Is the redirect chain cross-origin? | CORS and credential policies tested on target browsers. |
| Credentials | Which hosts can cookies/`Authorization` reach after redirects? | Narrow cookie scope; no secrets in URLs; cross-origin checked. |
| Open redirect | Are `returnUrl`/`next` validated? | Only valid origins/routes allowlisted. |
| Downgrade | Can HTTPS requests be redirected down to HTTP? | Redirect chains stay HTTPS; appropriate HSTS. |
| XHR | Relying on XHR while needing to block redirects? | Use API contracts or Fetch when redirect mode is needed. |
| Observability | Are redirect chains and statuses logged without exposing tokens/PII? | Tracks host/status; masks queries and credentials. |
| CSRF | Is `redirect: 'error'` mistaken for CSRF defense? | Has `SameSite`/CSRF tokens/`Origin` validation and server authorization. |
| Testing | Have `follow`/`error`/`manual` and 302/307 been tested? | DevTools evidence captured on target browsers. |

## 17. Self-check questions

1. What are the three values of `Request.redirect`, and what is the default?
2. How do `follow` and `error` differ in the Promise outcome and response JavaScript receives?
3. Why does `manual` mode in browsers return `opaqueredirect` instead of exposing `Location`?
4. What do `response.redirected` and `response.url` indicate after `follow`?
5. How does redirect mode differ from `cors`/`no-cors` modes and `credentials`?
6. How do 301/302/303 differ from 307/308 regarding method and body?
7. Why does `redirect: 'error'` not prevent the first request from reaching the server?
8. Does a cross-origin redirect bypass CORS or automatically send cookies from the old origin?
9. How does XMLHttpRequest handle redirects and which property shows the final URL?
10. Why is `manual` mode not a solution for detecting open redirects?

**Completion criteria:** learners can choose the appropriate redirect mode for each Fetch request, explain the results of `follow`/`error`/`manual` and `opaqueredirect` limits, analyze method/body behavior across 3xx statuses, distinguish Fetch from XHR, and evaluate impacts on CORS, credentials, open redirects, downgrades, and CSRF through hands-on DevTools practice.
