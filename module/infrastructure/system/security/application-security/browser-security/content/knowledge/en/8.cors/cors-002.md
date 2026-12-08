# Simple Request

> **Chapter:** CORS  
> **Lesson:** Simple request — cross-origin requests that do not require preflight  
> **Module Scope:** **SECURITY_APPLICATION_SECURITY_BROWSER_SECURITY** — analyzing security boundaries between the browser, origins, cookies, and web applications to understand the Same-Origin Policy (SOP), CORS, and isolation mechanisms; applying them to XSS, CSRF, and clickjacking defenses using CSP, Trusted Types, security headers, and hands-on verification.

## Learning Objectives

After completing this lesson, you will be able to:

1. Explain what a **simple request** is and how it relates to current Fetch concepts such as *CORS-safelisted method* and *CORS-safelisted request-header*.
2. Identify which requests a browser sends directly without an **OPTIONS preflight**.
3. Distinguish **permission to send a request** from **permission for JavaScript to read the response**.
4. Identify the methods, headers, and `Content-Type` values that cause a request to require preflight.
5. Understand CORS with credentials, cookies, `Access-Control-Allow-Origin`, and `Access-Control-Allow-Credentials`.
6. Analyze why a simple request can still cause CSRF or server-side side effects.
7. Verify simple requests, CORS failures, and preflights using DevTools.

## 1. What Is a Simple Request?

**Simple request** is a familiar term in CORS documentation referring to certain cross-origin requests that a browser can send **directly**, without asking first via an **OPTIONS** (preflight) request.

In the current Fetch Standard, these conditions are expressed more precisely using concepts such as:

- **CORS-safelisted method:** a method allowed without preflight, typically **GET**, **HEAD**, and **POST**.
- **CORS-safelisted request-header:** a request header on the safelist whose value meets specific limits.
- Additional conditions related to body type and how the request is constructed.

Thus, "simple request" is a convenient, historical name. When implementing, evaluate the actual Fetch/CORS rules rather than checking only the method.

### 1.1. Why Does the Browser Have This Concept?

Before CORS became widespread, the web already supported many cross-origin operations such as submitting HTML forms to other websites, loading images/stylesheets/scripts from other servers, and navigating users to other websites.

Those behaviors remain necessary for the web to function. CORS lets modern applications read certain cross-origin responses while preserving compatibility with long-standing web request patterns.

A request may be sent without a preflight; **that does not mean JavaScript is free to read the response**. The browser still performs CORS checks on the actual response before exposing data to scripts.

### 1.2. Two Steps to Keep Separate

```mermaid
sequenceDiagram
    participant JS as JavaScript at app.example
    participant B as Browser
    participant API as api.example

    JS->>B: cross-origin fetch, simple request
    B->>API: GET/POST/HEAD + Origin
    API-->>B: Response + Access-Control-Allow-Origin
    B->>B: Check CORS response
    alt Valid ACAO
        B-->>JS: Allow reading response
    else Missing or invalid ACAO
        B-->>JS: Report CORS error, block reading response
    end
```

**A simple request skips the preflight step; it does not skip the CORS response check.**

## 2. Conditions for a Request to Skip Preflight

For a request to belong to the non-preflighted group, the key characteristics are its method, request headers, and how the body is sent.

### 2.1. Safelisted Methods

The three common methods in the CORS-safelisted method group are:

| Method | Common Purpose | Example |
|---|---|---|
| **GET** | Read a resource | Fetch a product list |
| **HEAD** | Read response metadata without the body | Check headers/cache |
| **POST** | Send data in a supported format | Submit a form |

Methods such as **PUT**, **PATCH**, and **DELETE** are not in this group and normally cause a CORS request to require a preflight.

Do not change an update operation from PUT to POST merely to evade preflight. Methods should reflect business semantics accurately; the server must still authenticate, authorize, and validate data.

### 2.2. Safelisted Request Headers

Common headers on the CORS-safelisted request-header list:

| Header | Role | Example |
|---|---|---|
| **Accept** | Content type preferred by the client | application/json |
| **Accept-Language** | Language preferred by the client | vi-VN,vi;q=0.9 |
| **Content-Language** | Language of the sent content | vi |
| **Content-Type** | Media type of the request body, if the value is in the allowed group | application/x-www-form-urlencoded |
| **Range** | Request a simple byte range | bytes=0-99 |

Having the header name on the list is not enough. **The header value must also satisfy Fetch Standard limits**, including length limits and CORS-unsafe request-header bytes. Unusual or overly long values can cause a header to no longer be treated as safelisted.

Custom headers are generally not safelisted:

- **Authorization**
- **X-Api-Key**
- **X-Requested-With**
- **X-CSRF-Token**
- **Content-Type: application/json**

For instance, even when the method is GET, adding `Authorization` can require the browser to send a preflight:

```js
fetch('https://api.example.test/profile', {
  method: 'GET',
  headers: {
    Authorization: 'Bearer example-token',
  },
});
```

**A simple method does not make the entire request simple.** A single non-safelisted request header can trigger a preflight.

### 2.3. Safelisted `Content-Type` Values

For requests with a body, `Content-Type` is often the deciding factor:

| Content-Type | Safelisted? | Example Use |
|---|:---:|---|
| **application/x-www-form-urlencoded** | Yes | Key/value form data |
| **multipart/form-data** | Yes | Forms with files or multiple parts |
| **text/plain** | Yes | Plain text content |
| **application/json** | No | Standard JSON APIs |
| **application/xml** | No | XML APIs |
| **application/octet-stream** | No | Binary data |

The browser also checks the MIME type essence and standard header-value limits. Looking only at a `Content-Type` string while ignoring how it is parsed is insufficient to draw a conclusion.

Example:

```http
POST /search HTTP/1.1
Host: api.example.test
Origin: https://app.example.test
Content-Type: application/x-www-form-urlencoded;charset=UTF-8

q=browser+security
```

This is a body format commonly used in HTML forms and can fall into the simple request group.

By contrast:

```http
POST /search HTTP/1.1
Host: api.example.test
Origin: https://app.example.test
Content-Type: application/json

{"q":"browser security"}
```

`application/json` is not in the safelisted `Content-Type` group, so this Fetch request normally requires a preflight.

**Do not change JSON to `text/plain` just to avoid `OPTIONS`.** The server needs to know the true content type, parse data according to the API contract, and validate input; CORS is not a reason to obscure data formats.

### 2.4. Additional Conditions

A few less common but important conditions:

- The request has no listener registered on `XMLHttpRequest.upload` in a way that triggers preflight.
- The body does not use a `ReadableStream` in a scenario that requires preflight.
- Request headers must satisfy the complete safelist rules, not just header names.

Therefore, "GET/POST is simple" is only an initial rule of thumb. When debugging a specific request, inspect **the entire method, headers, body, and request-creating API**.

## 3. Examples of Requests That Usually Do Not Need Preflight

### 3.1. GET with `Accept`

A frontend running at **https://app.example.test** calls an API at **https://api.example.test**:

```js
const response = await fetch(
  'https://api.example.test/products',
  {
    method: 'GET',
    headers: {
      Accept: 'application/json',
    },
  }
);

const products = await response.json();
console.log(products);
```

The method is GET, the `Accept` header is safelisted, and there are no custom headers. The browser can send the request directly without `OPTIONS`.

The API still needs to return valid CORS response headers if the frontend is supposed to read the JSON:

```http
HTTP/1.1 200 OK
Access-Control-Allow-Origin: https://app.example.test
Vary: Origin
Content-Type: application/json

[{"id":1,"name":"Sổ tay"}]
```

If `Access-Control-Allow-Origin` is missing or does not match, the request may still reach the server, but the Fetch Promise will reject with a CORS error.

### 3.2. POST with `URLSearchParams`

```js
const body = new URLSearchParams({
  keyword: 'browser security',
  language: 'vi',
});

const response = await fetch(
  'https://api.example.test/search',
  {
    method: 'POST',
    headers: {
      'Content-Type': 'application/x-www-form-urlencoded;charset=UTF-8',
    },
    body,
  }
);

console.log(await response.json());
```

Both the POST method and `form-urlencoded` content type belong to the safelist. Provided no other header or condition forces a preflight, the browser sends POST directly.

### 3.3. POST with `FormData`

```js
const form = new FormData();
form.append('title', 'Browser security');
form.append('category', 'web');

const response = await fetch(
  'https://api.example.test/articles',
  {
    method: 'POST',
    body: form,
  }
);

console.log(await response.json());
```

The browser automatically generates `Content-Type: multipart/form-data` with the appropriate boundary. **Do not manually set the `Content-Type` header when the body is `FormData`**, because setting it manually without the boundary can prevent the server from parsing the multipart body.

`FormData` can generally be sent as a non-preflighted request if no other condition makes the request non-safelisted.

### 3.4. Traditional HTML Form

```html
<form
  action="https://api.example.test/subscribe"
  method="POST"
  enctype="application/x-www-form-urlencoded">
  <label>
    Email
    <input name="email" type="email">
  </label>
  <button type="submit">Đăng ký</button>
</form>
```

HTML forms are one of the key historical reasons simple request patterns are supported by browsers. A form can send data to another origin and navigate to the target response.

However, doing so **does not grant the source page permission to read the DOM or response of the form's target origin**. Document navigation and JavaScript response-reading access are two different things.

## 4. What Happens on the Network When Sending a Simple Request?

Suppose:

```text
Frontend: https://app.example.test
API:      https://api.example.test
Method:   GET
Headers:  Accept: application/json
```

A request that needs no preflight can go straight out:

```http
GET /products HTTP/1.1
Host: api.example.test
Origin: https://app.example.test
Accept: application/json
```

The browser sends `Origin` to identify the request's source in a CORS context. `Origin` is a browser-managed header; JavaScript cannot arbitrarily set its value like an ordinary header.

If the server returns:

```http
HTTP/1.1 200 OK
Access-Control-Allow-Origin: https://app.example.test
Content-Type: application/json
Vary: Origin

{"items":[]}
```

The browser checks the response and allows JavaScript to read the content when all other CORS conditions pass.

### 4.1. No `OPTIONS` Still Means CORS Applies

For a simple request, Network usually shows only the actual request:

```text
GET /products
200 OK
```

Seeing no `OPTIONS` **does not mean CORS is disabled**. The browser still checks `Access-Control-Allow-Origin` on the actual response.

### 4.2. Response Missing `Access-Control-Allow-Origin`

If the server returns:

```http
HTTP/1.1 200 OK
Content-Type: application/json

{"privateData":"example"}
```

The browser may have received the response from the server, yet it does not expose the body to cross-origin JavaScript. Fetch typically rejects with a `TypeError`; details are displayed in Console/Network depending on the browser.

**The server may have already executed the business logic before the browser blocked response reading.** This is why simple requests relate directly to CSRF.

## 5. CORS Response Headers for Simple Requests

A simple request does not require the server to return preflight method/header allowance headers, but it still requires appropriate CORS response headers.

### 5.1. `Access-Control-Allow-Origin`

Example for a specific frontend:

```http
Access-Control-Allow-Origin: https://app.example.test
```

If the resource is genuinely public and uses no credentials, the server can return:

```http
Access-Control-Allow-Origin: *
```

`*` means any origin can read the response in a non-credentialed CORS context. Use it only for data designed to be public.

Notes:

- The ACAO value must be `*` or a single valid origin matching the request; not a comma-separated list of origins.
- Do not reflect any `Origin` sent by the client into the response.
- If the server selects an origin from an allowlist and the response varies by `Origin`, add `Vary: Origin` so caches do not serve the wrong response to another origin.
- `Origin: null` is not a trustworthy identity for granting broad access to sensitive data.

### 5.2. Credentials

By default, Fetch uses `credentials: same-origin`; cookies and HTTP credentials are not automatically sent in a cross-origin Fetch just because the request is simple.

If credentials need to be sent:

```js
const response = await fetch(
  'https://api.example.test/account',
  {
    method: 'GET',
    credentials: 'include',
  }
);

const account = await response.json();
```

The server must respond with a specific origin and allow credentials:

```http
Access-Control-Allow-Origin: https://app.example.test
Access-Control-Allow-Credentials: true
Vary: Origin
```

Key rules:

- `Access-Control-Allow-Origin: *` is invalid for responses read under credentials mode `include`.
- `Access-Control-Allow-Credentials` must have the value `true` in browser-accepted syntax.
- Cookies must still satisfy `Domain`, `Path`, `Secure`, `SameSite`, and the browser's third-party cookie/partitioning policies.
- CORS allows JavaScript to read the response; it does not verify that the user is authorized to view the account.

### 5.3. Reading Custom Response Headers

Browsers only let JavaScript read a default set of safelisted response headers. If the frontend needs to read custom headers, the server declares:

```http
Access-Control-Allow-Origin: https://app.example.test
Access-Control-Expose-Headers: X-Request-Id, X-RateLimit-Remaining
Vary: Origin
```

Then:

```js
const response = await fetch('https://api.example.test/products');

console.log(response.headers.get('X-Request-Id'));
console.log(response.headers.get('X-RateLimit-Remaining'));
```

`Set-Cookie` is a forbidden response-header name; it cannot be exposed to JavaScript merely via `Access-Control-Expose-Headers`.

### 5.4. Headers Not Needed for Simple Requests

The following headers are normally used in preflight responses:

- Access-Control-Allow-Methods
- Access-Control-Allow-Headers
- Access-Control-Max-Age

A simple request skips preflight and therefore does not need these headers to authorize the current request's method/headers. However, a server may still return them for endpoints serving both simple and preflighted requests.

**Do not confuse:** `Access-Control-Allow-Methods` is not an API authorization allowlist. It is part of the CORS preflight mechanism; the server must still enforce method and business-logic permissions itself.

## 6. Simple Requests, Forms, and CSRF Risk

This is the most important security section of the lesson.

A malicious page can craft a form or simple cross-origin request to a website where the user is logged in. If the browser automatically attaches matching cookies and the server checks only cookies, state-changing actions can be executed.

Illustrative example:

```html
<form
  action="https://bank.example/transfer"
  method="POST"
  enctype="application/x-www-form-urlencoded">
  <input type="hidden" name="to" value="attacker">
  <input type="hidden" name="amount" value="100">
</form>
```

This snippet only illustrates the risk in a simulated environment; never use it against real systems. A form can send a POST without JavaScript needing to read the bank's response.

### 6.1. CORS Is Not CSRF Protection

Suppose `bank.example` does not allow `evil.example` to read responses via CORS. That **does not guarantee** the form POST will not reach the server.

| Question | CORS Simple Request | CSRF Protection |
|---|---|---|
| Is preflight needed? | Determined by method/headers/body | Not the primary criterion |
| Is the request sent? | Can be sent directly | Must verify the request comes from a valid source/context |
| Can cross-origin JavaScript read the response? | Only if the CORS response allows it | Not the primary goal |
| Prevents unauthorized actions relying on session cookies? | No | Yes, when designed and implemented properly |
| Checks user permissions on the server? | No | Still requires authentication/authorization |

**CORS governs response-reading permission in the browser. CSRF protection governs whether the server accepts an action submitted from an untrusted context.**

### 6.2. Defense in Depth Against CSRF

For state-changing endpoints, apply appropriate controls:

1. **CSRF tokens:** unpredictable tokens bound properly to the session and verified by the server before executing the action.
2. **SameSite cookies:** choose `Lax` or `Strict` per business flow; use `None` only when cross-site is required and always pair it with `Secure`. This is an additional layer.
3. **Origin checking:** compare `Origin` against a trusted server-side allowlist for applicable requests.
4. **Referer:** can serve as a supplementary signal when `Origin` is absent, with a clearly defined strategy for missing headers.
5. **Fetch Metadata:** consider `Sec-Fetch-Site`, `Sec-Fetch-Mode`, and `Sec-Fetch-Dest` to reject unwanted cross-site requests.
6. **Business authorization:** verify resource ownership, balances, order state, and action permissions on the server.
7. **Proper method semantics:** never mutate data via `GET` or `HEAD`.

Do not rely on `Content-Type: application/json` alone as a CSRF defense. It usually causes Fetch to preflight, yet the server might have form-accepting endpoints, other routes, or parsers accepting multiple content types. Protect actions on the server side.

### 6.3. Same-Site Can Still Be Cross-Origin

`https://app.example.com` and `https://api.example.com` are different origins yet may be same-site. A less trusted subdomain could send same-site requests to another application. Therefore:

- `SameSite` is not a same-origin check.
- Do not share `Domain=example.com` cookies unless genuinely necessary.
- Verify `Origin` and permissions on the server.
- Do not assume every same-site request comes from a trusted frontend.

## 7. Can Simple Requests Carry Sensitive Data?

Yes. Skipping preflight does not restrict business data. The browser can send information according to cookie/credentials policy, and the server can receive a client-sent body.

Examples: `GET` querying account data; `POST` submitting a form changing settings; `POST` multipart uploading files; `POST` form-urlencoded performing actions.

That does not mean an API should permit every action via simple requests. The server must check method, content type, authentication, authorization, CSRF, and input data.

### 7.1. Do Not Rely on the Response Being Blocked by CORS

Suppose a server receives a request and updates an email address. Afterward, the browser blocks cross-origin JavaScript from reading the response because ACAO is missing. The email change may still have happened.

When investigating an incident, verify whether the actual request reached the server, whether the server executed the transaction, whether a CSRF token or origin check existed, whether the response was blocked by CORS in the browser or failed with a server business error, and whether audit logs show the action occurred.

Never infer "Fetch threw an error so the server did nothing."

## 8. Comparing Simple Requests and Preflighted Requests

| Characteristic | Simple Request | Request Requiring Preflight |
|---|---|---|
| Method | Usually GET, HEAD, POST | E.g., PUT, PATCH, DELETE |
| Headers | Safelisted headers with valid values | Includes custom headers like Authorization, X-CSRF-Token |
| Content-Type | One of the safelisted types | E.g., application/json |
| OPTIONS before actual request | No | Yes; actual request is sent only if preflight succeeds |
| CORS response check | Yes | Yes |
| Can affect server before JS reads response? | Yes | Actual request is sent only after preflight; can still have side effects afterward |
| Automatically solves CSRF? | No | No |

### Comparison Examples

**A. Simple GET**

```js
fetch('https://api.example.test/items', {
  method: 'GET',
  headers: {
    Accept: 'application/json',
  },
});
```

Normally no `OPTIONS`.

**B. GET with Authorization**

```js
fetch('https://api.example.test/items', {
  method: 'GET',
  headers: {
    Authorization: 'Bearer demo',
  },
});
```

Typically triggers `OPTIONS` because `Authorization` is not safelisted.

**C. POST JSON**

```js
fetch('https://api.example.test/items', {
  method: 'POST',
  headers: {
    'Content-Type': 'application/json',
  },
  body: JSON.stringify({ name: 'Book' }),
});
```

Typically triggers `OPTIONS` due to content type.

**D. POST form-urlencoded**

```js
fetch('https://api.example.test/items', {
  method: 'POST',
  headers: {
    'Content-Type': 'application/x-www-form-urlencoded;charset=UTF-8',
  },
  body: new URLSearchParams({ name: 'Book' }),
});
```

Normally no `OPTIONS` unless another factor makes the request non-safelisted.

## 9. Common Mistakes When Implementing Simple Requests

### 9.1. Assuming No `OPTIONS` Means CORS Is Off

Wrong. The browser skips preflight, yet still checks ACAO on the actual response.

### 9.2. Assuming a CORS Error Means the Server Never Received the Request

Wrong. With a simple request, the server may have already processed the request before the browser refused to expose the response.

### 9.3. Changing JSON to `text/plain` to Evade Preflight

This is neither a security solution nor good architecture. It makes the API contract ambiguous and can introduce parser ambiguity. Choose the proper format and configure preflight when needed.

### 9.4. Allowing Every Origin by Reflecting `Origin`

Wrong without an allowlist and credential controls. Example:

```js
// Unsafe: reflects any Origin.
response.setHeader(
  'Access-Control-Allow-Origin',
  request.headers.origin
);
response.setHeader('Access-Control-Allow-Credentials', 'true');
```

An attacker can serve a page from their own origin and be granted permission by the server to read credentialed responses if cookies and browser policies allow.

### 9.5. Using Wildcard with Credentials

`Access-Control-Allow-Origin: *` cannot be combined to let JavaScript read responses under credentials mode `include`. When credentials are needed, return a verified specific origin and `Access-Control-Allow-Credentials: true`.

### 9.6. Thinking CORS Is a User Allowlist

CORS is solely a browser mechanism controlling read access. Scripts outside a browser can call the API directly; the server must authenticate and authorize on its own.

### 9.7. Forgetting `Vary` When the Response Depends on `Origin`

If the server picks ACAO from an allowlist, `Vary: Origin` is needed so intermediate caches do not serve one origin's response to another origin.

### 9.8. Assuming Cookies Are Always Sent in Simple Requests

No. Cross-origin Fetch does not send credentials by default; if `include` is chosen, cookies remain subject to `SameSite`, `Secure`, domain/path, and browser policies. HTML forms/navigations follow context-specific cookie rules.

## 10. Lab A — Observing a Simple GET in DevTools

Use two servers you control:

```text
Frontend: http://localhost:3000
API:      http://localhost:4000
```

The two URLs are different origins because their ports differ. You can use a dedicated demo environment or HTTPS test domains.

### Steps

1. Open the frontend and DevTools → Network.
2. Enable Preserve log and filter for Fetch/XHR requests.
3. Run:

```js
fetch('http://localhost:4000/data', {
  method: 'GET',
  headers: { Accept: 'application/json' },
})
  .then((response) => response.json())
  .then(console.log)
  .catch(console.error);
```

4. Check Network: is the GET request sent directly; is there an `OPTIONS` request?
5. Have the API return JSON without `Access-Control-Allow-Origin`.
6. Check server logs and Console. Note that GET can reach the server while JavaScript cannot read the response.
7. Add `Access-Control-Allow-Origin: http://localhost:3000` to the response and rerun.

### Expected Results

- No `OPTIONS` if the request meets simple request conditions.
- GET appears in Network and server logs.
- Without ACAO, Fetch does not expose the response to JavaScript.
- With a matching ACAO, JavaScript reads the response if other policies allow.

## 11. Lab B — Comparing POST `form-urlencoded` with POST JSON

From the frontend, run the two requests sequentially against the test API:

```js
// Request normally not needing preflight:
fetch('http://localhost:4000/echo-form', {
  method: 'POST',
  headers: {
    'Content-Type': 'application/x-www-form-urlencoded;charset=UTF-8',
  },
  body: new URLSearchParams({ message: 'hello' }),
});
```

Then:

```js
// Request normally needing preflight:
fetch('http://localhost:4000/echo-json', {
  method: 'POST',
  headers: {
    'Content-Type': 'application/json',
  },
  body: JSON.stringify({ message: 'hello' }),
});
```

Observations:

- The first request normally sends POST directly.
- The second request normally sends `OPTIONS` first; if preflight passes requirements, the browser then sends POST.
- Both still require valid CORS responses if JavaScript needs to read the response.
- Do not use real data or endpoints performing sensitive actions in the lab.

## 12. Lab C — Testing Credentials

Perform only against a demo application you own.

1. Create an API endpoint returning a JSON response and configure a test cookie.
2. Call the endpoint from the frontend with `credentials: 'include'`.
3. Observe whether the request sends the cookie; record the cookie attributes.
4. Test a specific ACAO together with `Access-Control-Allow-Credentials: true`.
5. Test wildcard ACAO and observe the browser refusing to let JavaScript read the credentialed response.
6. Change `SameSite` or source/target sites in an HTTPS test environment to verify real cookie policies.

```js
fetch('https://api.example.test/session-info', {
  method: 'GET',
  credentials: 'include',
})
  .then((response) => response.json())
  .then(console.log)
  .catch(console.error);
```

Never put real session cookies in code, screenshots, or shared logs. Localhost results can differ from deployed environments due to secure contexts and third-party cookie policies.

## 13. Lab D — Verifying Whether a Request Causes Side Effects

The goal is to understand that CORS does not replace CSRF protection, not to perform unauthorized actions.

In your own demo application:

1. Create a mock endpoint accepting POST `form-urlencoded` that only logs a test record.
2. Call the endpoint using an HTML form from another demo origin.
3. Observe that the request reaches the server even though the source page cannot read the response.
4. Add a mandatory CSRF token and verify that requests lacking the token are rejected.
5. Add Origin/Fetch Metadata checks according to application policy.
6. Compare server logs before and after adding the protections.

Do not test on real accounts or third-party systems. The lab should use harmless data and an environment you control.

## 14. Debugging Checklist

| Symptom | Question to Check | Action |
|---|---|---|
| No OPTIONS seen | Is the request genuinely non-safelisted? | Check method, headers, content type, upload listeners, and body |
| GET reached server but Fetch failed | Does the response have a matching ACAO? | Check response headers and Console |
| POST form had side effects despite CORS error | Does the endpoint have CSRF protection? | Tokens, SameSite, Origin/Fetch Metadata, server authorization |
| POST JSON has OPTIONS but no POST | Did preflight succeed? | Check ACAO, ACAM, ACAH, method, and requested headers |
| ACAO present but response unreadable | Are credentials used? Is the header a wildcard? | Use specific origin + proper ACAC when credentials are needed |
| Body readable but custom header unreadable | Is the header exposed? | Configure `Access-Control-Expose-Headers` |
| Cookie missing from request | What are Fetch credentials and cookie policy? | Check credentials, SameSite, Secure, Domain, Path, third-party policy |
| Cached environment serves wrong response | Does response depend on Origin? | Add `Vary: Origin` |
| CORS fails only in browser, curl succeeds | Are you confusing CORS with HTTP server access? | Test in browser; curl does not enforce CORS |

## 15. Self-Check Questions

**1.** Does a simple request mean the request is exempt from CORS checks?  
**Answer:** No. It only typically skips preflight; the browser still checks the response before letting JavaScript read it.

**2.** Can a GET with `Accept: application/json` be a simple request?  
**Answer:** Yes, if the header value satisfies the safelist and no other factor forces a preflight.

**3.** Is a GET with `Authorization: Bearer ...` guaranteed not to need a preflight?  
**Answer:** No. `Authorization` is not a CORS-safelisted request-header and therefore normally triggers preflight.

**4.** Why does a POST with `Content-Type: application/json` usually produce an `OPTIONS` request?  
**Answer:** `application/json` is not among the three safelisted MIME types for `Content-Type`.

**5.** Can a POST with `application/x-www-form-urlencoded` be sent without preflight?  
**Answer:** Yes, if the method, headers, and all other conditions satisfy safelist rules.

**6.** If ACAO is missing, might the server have already processed a POST?  
**Answer:** Yes. The browser may send the request first, then block JavaScript from reading the response.

**7.** Is `Access-Control-Allow-Methods` required for a simple GET?  
**Answer:** It is not needed to permit the current simple request; this header is mainly used in preflight responses.

**8.** Can `Access-Control-Allow-Origin: *` be used when `credentials: 'include'`?  
**Answer:** No. Credentialed responses require a specific origin and `Access-Control-Allow-Credentials: true`.

**9.** Does CORS stop cross-origin HTML forms from sending POSTs?  
**Answer:** Not in the sense of preventing submission. SOP/CORS restrict reading responses; the server still needs CSRF protection.

**10.** Why should you not change JSON to `text/plain` just to avoid preflight?  
**Answer:** Because it breaks format contracts and does not solve authentication, authorization, or CSRF. Choose the right content type and configure preflight when needed.

## Key Takeaways

**A simple request is a CORS request that a browser can send without preflight, yet it must still pass CORS response checks before JavaScript may read the data.** Methods GET, HEAD, and POST, safelisted headers, and content types `application/x-www-form-urlencoded`, `multipart/form-data`, and `text/plain` are the core factors; a custom header or `application/json` can cause a request to require `OPTIONS`.

The most important security takeaway: **no preflight does not mean no risk**. A request can reach the server and cause state changes even if the response is blocked by CORS. Combine CORS allowlists, proper credentials/cookie management, CSRF tokens, origin checks, authentication/authorization, and real verification in DevTools.
