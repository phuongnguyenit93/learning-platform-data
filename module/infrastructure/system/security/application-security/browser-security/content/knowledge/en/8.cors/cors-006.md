# Allowed Methods in CORS

In CORS, **`Access-Control-Allow-Methods`** is a response header indicating which HTTP methods a server permits a browser to use in a cross-origin request requiring a **preflight**. This header participates in the browser's decision before sending the main request; it is **not** a business authorization allowlist, does not replace server-side method restrictions per endpoint, and does not prevent all cross-origin requests.

This lesson belongs to the **CORS** chapter of the **Browser Security** module (`SECURITY_APPLICATION_SECURITY_BROWSER_SECURITY`). It focuses on the relationship between methods, `OPTIONS` preflights, actual requests, and response headers, clarifying the security boundaries between browsers, origins, cookies, and web applications. In implementation, combine CORS allowlists with server-side authentication, authorization, and CSRF defenses.

## 1. Learning Objectives

After completing this lesson, you will be able to:

1. Explain the role of `Access-Control-Allow-Methods` in the CORS preflight process.
2. Distinguish `Access-Control-Allow-Methods` from HTTP `Allow`, `Access-Control-Request-Method`, and server-side route method allowlists.
3. Identify when `GET`, `HEAD`, and `POST` are sent without method-triggered preflight, and when `PUT`, `PATCH`, `DELETE`, or other methods trigger preflight.
4. Read and generate `OPTIONS` responses matching the method and request headers requested by the browser.
5. Configure CORS with an origin allowlist and minimal method set, accounting for credentials, preflight caching, and error responses.
6. Explain why CORS is not an authentication, authorization, or CSRF protection mechanism.
7. Use DevTools and Node.js to verify whether the main request is sent after preflight.

## 2. HTTP Methods and CORS Methods Are Two Separate Control Layers

An HTTP method describes the type of action a client wants to perform on a resource. Common methods:

| Method | Common Meaning | Example |
| --- | --- | --- |
| GET | Retrieve a representation of a resource | Read a profile or order list |
| HEAD | Like GET, but retrieve headers only with no response body | Check resource metadata |
| POST | Submit data for processing or create an action/resource | Create an order, submit a form |
| PUT | Create or replace a resource representation at a URI | Replace profile configuration |
| PATCH | Partially update a resource | Modify specific profile fields |
| DELETE | Delete a resource | Delete a session or data item |
| OPTIONS | Query communication options for a resource/server; also used by browsers for CORS preflight | Preflight or endpoint capability discovery |

The server defines which endpoint accepts which methods and what permissions an action requires. CORS adds a different question: **does the browser allow JavaScript from this origin to send and read the result of a cross-origin request using the specified method?**

### Diagram of Control Layers

```mermaid
flowchart TD
    A["JavaScript wants to call cross-origin API"] --> B["Browser checks CORS"]
    B --> C{"Is preflight needed?"}
    C -->|No| D["Send actual request"]
    C -->|Yes| E["OPTIONS: Access-Control-Request-Method"]
    E --> F["Server returns Access-Control-Allow-Methods"]
    F --> G{"Method allowed<br/>and preflight checks pass?"}
    G -->|No| H["Browser does not send main request"]
    G -->|Yes| D
    D --> I["Server checks route method"]
    I --> J["Authentication + Authorization + CSRF as needed"]
    J --> K["Process or return HTTP error"]
    K --> L["Browser checks CORS on response"]
    L --> M["JavaScript may read response if valid"]
```

The diagram separates **browser permission** from **server-side business permission**. A browser can block a request before sending if preflight fails; once a request is sent, the server must still verify the method, identity, permissions, and data.

## 3. What Is `Access-Control-Allow-Methods`?

It is an **HTTP response header** used in CORS preflight responses. Its value is the list of HTTP methods the server permits for the queried cross-origin request.

For example, a browser running JavaScript from `https://app.example.com` wants to send `PATCH` to `https://api.example.com/profile`. The browser may send:

```http
OPTIONS /profile HTTP/1.1
Origin: https://app.example.com
Access-Control-Request-Method: PATCH
Access-Control-Request-Headers: content-type, authorization
```

The server can respond:

```http
HTTP/1.1 204 No Content
Access-Control-Allow-Origin: https://app.example.com
Access-Control-Allow-Methods: GET, PATCH
Access-Control-Allow-Headers: Content-Type, Authorization
Vary: Origin
```

The browser checks whether the intended method `PATCH` is in the permitted method set, while also checking origin and request headers. If all required conditions pass, the browser sends the main `PATCH` request.

**Note:** `Access-Control-Allow-Methods` is a header returned by the server to the browser. It is not a header for the frontend to declare which method it wants to use. The requested method appears in the **`Access-Control-Request-Method`** request header.

### 3.1. Reading the Three Method Headers

| Header | Direction | Meaning |
| --- | --- | --- |
| Access-Control-Request-Method | Browser → server, in preflight | Method the browser intends to use in the main request |
| Access-Control-Allow-Methods | Server → browser, in preflight response | Methods the server allows via CORS |
| Allow | Server → client, in standard HTTP responses (especially 405) | Methods supported by the resource/route under HTTP |

For example, a route supporting only `GET` and `PATCH` may return an unsupported-method error:

```http
HTTP/1.1 405 Method Not Allowed
Allow: GET, PATCH
Content-Type: application/json
```

The `Allow` header does not replace `Access-Control-Allow-Methods`. Conversely, declaring `PATCH` in `Access-Control-Allow-Methods` does not force the route to execute `PATCH`; the server can still reject with `405` or `403` according to policy.

HTTP method names are case-sensitive tokens under HTTP semantics. Standard methods are uppercase (`GET`, `POST`, `PATCH`); if an application supports extension methods, compare the exact protocol token rather than arbitrarily normalizing all method names.

### 3.2. `Access-Control-Allow-Methods` Is Not a Method Firewall

Suppose a server returns:

```http
Access-Control-Allow-Methods: GET, PATCH
```

That does not mean the server has blocked `POST`, `PUT`, or `DELETE` system-wide. The header is used by browsers during CORS preflight. Non-browser clients such as `curl`, backend services, or custom scripts can send methods directly; the server must enforce method checks on the route itself.

At the same time, cross-origin requests using CORS-safelisted methods such as `GET`, `HEAD`, or `POST` can be sent without needing preflight due to the method alone. If the response lacks valid CORS headers, the browser can block JavaScript from reading the response **after the server has already received the request**.

This is why `Access-Control-Allow-Methods` must never be used as the sole control against unauthorized actions or CSRF.

## 4. When Does the Browser Send a Preflight?

Browsers use preflight to query the server before sending certain cross-origin requests. A request may require preflight because its method, request headers, or `Content-Type` fall outside the CORS-safelisted group.

### 4.1. Three CORS-Safelisted Methods

The methods considered CORS-safelisted methods are:

- GET
- HEAD
- POST

Provided other CORS-safelisted conditions are satisfied, the method itself does not trigger a preflight. `POST` does not automatically mean preflight.

By contrast, `PUT`, `PATCH`, `DELETE`, and methods outside that group normally require preflight when used in a CORS request.

| Request | Preflight Due to Method? | Notes |
| --- | :---: | --- |
| GET /items | No | GET is a safelisted method |
| HEAD /items/1 | No | HEAD is a safelisted method |
| POST /contact with form-urlencoded | No | If Content-Type and headers also satisfy safelist conditions |
| POST /api with application/json | Not due to method, but usually **yes** due to Content-Type | application/json is not a CORS-safelisted Content-Type |
| PUT /profile/1 | Yes | PUT is not a safelisted method |
| PATCH /profile/1 | Yes | PATCH is not a safelisted method |
| DELETE /sessions/1 | Yes | DELETE is not a safelisted method |
| GET with X-Client-Version header | Yes | Custom header is not in safelisted request headers |

A request can trigger preflight for multiple reasons simultaneously. When investigating, inspect the method, `Content-Type`, and full header list; do not draw conclusions from the method alone.

### 4.2. Example: `GET` Without Method-Triggered Preflight

```js
const response = await fetch('https://api.example.com/products');
const products = await response.json();
```

If the request satisfies safelist conditions, the browser sends `GET` directly. The API still needs to return a matching `Access-Control-Allow-Origin` for JavaScript to read the response. Having no preflight **does not mean** the request has been granted permission to read the response.

### 4.3. Example: `POST` Without Preflight

```js
const body = new URLSearchParams({
  email: 'user@example.com',
});

const response = await fetch('https://api.example.com/contact', {
  method: 'POST',
  body,
});
```

`URLSearchParams` typically produces `Content-Type: application/x-www-form-urlencoded`, which belongs to the safelisted `Content-Type` group. If no non-safelisted headers are added and other conditions match, the browser can send `POST` directly without asking `OPTIONS` first.

This is a critical example when analyzing CSRF: HTML forms and certain simple `POST` requests can be sent across origins without preflight. The server cannot rely on "the browser will ask CORS first" to protect actions.

### 4.4. Example: `PATCH` Triggering Preflight

```js
const response = await fetch('https://api.example.com/profile', {
  method: 'PATCH',
  headers: {
    'Content-Type': 'application/json',
  },
  body: JSON.stringify({ displayName: 'Lan' }),
});
```

The browser needs confirmation that the API permits `PATCH` and `Content-Type` first. If preflight fails, the browser does not send the main `PATCH` request.

## 5. Structure of a Full CORS Preflight

### 5.1. `OPTIONS` Request

A preflight request typically looks like:

```http
OPTIONS /profile HTTP/1.1
Host: api.example.com
Origin: https://app.example.com
Access-Control-Request-Method: PATCH
Access-Control-Request-Headers: content-type, x-request-id
```

Fields to understand:

- `Origin`: origin of the document initiating the request.
- `Access-Control-Request-Method`: method intended for the main request.
- `Access-Control-Request-Headers`: non-safelisted headers the main request wants to send.

Preflight is generated automatically by the browser. It is not the main `PATCH` request and should not mutate business data.

### 5.2. `OPTIONS` Response

```http
HTTP/1.1 204 No Content
Access-Control-Allow-Origin: https://app.example.com
Access-Control-Allow-Methods: GET, PATCH
Access-Control-Allow-Headers: Content-Type, X-Request-Id
Access-Control-Max-Age: 600
Vary: Origin
```

The browser verifies:

1. The origin is allowed.
2. The method in `Access-Control-Request-Method` is included in `Access-Control-Allow-Methods`.
3. The requested headers are included in `Access-Control-Allow-Headers`.
4. Credentials conditions and other CORS policies match if the request requires credentials.

`204 No Content` is the status commonly used for successful preflights. Servers may also return another suitable `2xx` status; no response body is needed.

### 5.3. Main Request Sent Only After Successful Preflight

If preflight is valid, the browser then sends:

```http
PATCH /profile HTTP/1.1
Origin: https://app.example.com
Content-Type: application/json
X-Request-Id: 12345

{"displayName":"Lan"}
```

The main request's response also needs matching CORS headers for JavaScript to read it. A successful preflight does not automatically allow reading the final response if that response lacks or has invalid CORS headers.

### 5.4. What Happens When Preflight Fails?

For example, the browser asks for `PATCH`, yet the server only returns:

```http
Access-Control-Allow-Methods: GET, POST
```

The browser rejects the preflight and does not send the main `PATCH` request. JavaScript typically receives a generic network error from `fetch`; CORS details appear in Console/Network depending on the browser.

If the main request does not appear in Network or server logs only record `OPTIONS`, that indicates preflight prevented the main request. Distinguish this scenario from a safelisted `GET`/`POST` that reached the server while its response was blocked from being read.

## 6. `Access-Control-Allow-Methods` vs. HTTP `Allow`

These two headers have similar names yet different scopes:

| Criterion | Access-Control-Allow-Methods | Allow |
| --- | --- | --- |
| Standard / context | CORS | HTTP |
| Purpose | Tells the browser which methods are permitted in CORS preflight | Lists methods supported by the resource |
| Typical occurrence | `OPTIONS` preflight responses | `OPTIONS` or `405` responses |
| Consumer | Browser CORS implementation | HTTP clients and API operators |
| Replaces authorization? | No | No |
| Replaces server method routing? | No | No |

Example:

```http
HTTP/1.1 405 Method Not Allowed
Allow: GET, HEAD, PATCH, OPTIONS
Content-Type: application/json
Access-Control-Allow-Origin: https://app.example.com
```

If a `405` response needs to be readable by cross-origin JavaScript, the server must also include appropriate CORS headers. Without them, the browser may report only a CORS error instead of exposing the `405` status to script.

Not every `405` response is required to include CORS headers; that depends on clients and policy. However, when a valid frontend needs to read HTTP errors, configure CORS consistently on error responses too.

## 7. Configuring a Secure Method Allowlist

### 7.1. Allow Only Methods the Frontend Actually Needs

For example, an API that only reads profiles and performs partial updates:

```http
Access-Control-Allow-Methods: GET, PATCH
```

Do not declare every method "just to be safe." A broad method set increases integration surface area and can unintentionally expose unnecessary endpoints. Still, shrinking the CORS list does not replace server-side method enforcement.

### 7.2. Per-Route Configuration

Not every endpoint needs the same set of methods:

| Route | Business Methods | Unintended Methods |
| --- | --- | --- |
| /api/profile | GET, PATCH | POST, DELETE |
| /api/sessions/current | GET, DELETE | PUT, PATCH |
| /api/orders | GET, POST | PATCH, DELETE |
| /api/reports/export | POST | GET if export creates a job or has side effects |

The server should define a method allowlist per route, return `405` for unsupported methods, and enforce per-user/per-resource authorization. CORS policy can be configured per route or API group so browsers only use the exact methods needed.

### 7.3. Handling `OPTIONS` Properly

Some frameworks or reverse proxies handle `OPTIONS` automatically; some applications need dedicated route middleware. Either way, ensure:

- `OPTIONS` preflight is identified via `Origin` and `Access-Control-Request-Method`.
- Appropriate CORS headers are returned for allowlisted origins/methods/headers.
- No `POST`/`PATCH`/`DELETE` business logic executes inside the preflight handler.
- Session cookies are not required on preflight as though it were a business request; browsers normally do not send credentials in preflight.
- The main request still undergoes authentication, authorization, CSRF checks, and validation as usual.
- `Access-Control-Allow-Methods` is never returned by arbitrarily reflecting client-supplied data.

If an endpoint supports `OPTIONS` as a genuine business method, distinguish it from preflight using the CORS headers. Receiving `OPTIONS` never implies every other method is permitted by default.

### 7.4. CORS Allowlist and Credentials

Example preflight and actual response headers when the frontend uses cookies:

```http
Access-Control-Allow-Origin: https://app.example.com
Access-Control-Allow-Methods: GET, PATCH
Access-Control-Allow-Headers: Content-Type, X-Request-Id
Access-Control-Allow-Credentials: true
Vary: Origin
```

For credentialed requests, `Access-Control-Allow-Origin` must be a specific origin; never use wildcard `*`. If the server returns dynamic origins from an allowlist, add `Vary: Origin` so caches differentiate responses by `Origin`.

Wildcards in `Access-Control-Allow-Methods` also have a special rule: when a request has credentials mode `include`, `*` does not act as a wildcard covering all methods, but is treated as a literal method named `*`. Always list required methods explicitly, especially when the API supports cookies/sessions.

A typical preflight request carries no session cookies, even when the actual request uses `credentials: include`. The server needs to handle `OPTIONS` to return CORS policy without relying on the main request's cookies. Identity and data-access checks are performed on the actual request.

## 8. `Access-Control-Max-Age` and Preflight Caching

A server can specify how long the browser may cache a preflight result using:

```http
Access-Control-Max-Age: 600
```

The value is in seconds. In this example, the browser can reuse the preflight result for a period instead of sending `OPTIONS` for every similar request. Browsers may enforce their own upper cap.

**Benefit:** reduces the number of `OPTIONS` requests, latency, and API load.

**Trade-off:** when CORS policy changes, browsers may keep using the old cached decision until expiration or eviction. Therefore:

- Choose a TTL based on how often policies change and acceptable revocation latency.
- During development, a low TTL can be helpful.
- When revoking origin/method access, still enforce business controls on the server; do not expect preflight caches to immediately block previously permitted requests.
- Do not confuse the preflight cache with regular HTTP response caching.

## 9. CORS Methods Do Not Replace CSRF Protection

This is one of the most dangerous misconceptions.

Suppose another website builds a `POST` form targeting an email-update endpoint. A `POST` with `form-urlencoded` content type can be a simple request requiring no preflight. The browser can send the request and attach session cookies if cookie policy permits. The originating website does not necessarily read the response, yet the server may still process the action.

Therefore:

1. **Do not rely on `Access-Control-Allow-Methods`** to block form POSTs or non-browser requests.
2. Use CSRF tokens or anti-CSRF defenses matching your cookie/session architecture.
3. Configure `Secure`, `HttpOnly`, and `SameSite` cookies properly; understand that same-site does not mean same-origin.
4. Check `Origin`/`Referer` and Fetch Metadata where appropriate, combined with tokens rather than treating a single header as absolute proof.
5. Never use `GET` for state-changing actions.
6. Enforce server-side authentication, authorization, and resource ownership checks on every request.

**CORS governs JavaScript's permission to read responses in the browser; CSRF defense verifies whether a state-changing request came from an authorized flow.** The two goals are related but do not replace each other.

## 10. Node.js Example: CORS Method Allowlist and Route Method Allowlist

This lab uses Node.js 18+ with no external packages. Two origins:

- `http://localhost:3000`: frontend.
- `http://localhost:3001`: API.

Different ports mean different origins. The goal is to observe preflight for `PATCH`, method-allowance responses, and `405` responses when a method is not supported by the route.

### 10.1. Create the API

Create `api.mjs` in a dedicated practice directory:

```js
import { createServer } from 'node:http';

const allowedOrigin = 'http://localhost:3000';
const allowedCorsMethods = ['GET', 'PATCH'];
const allowedCorsHeaders = ['content-type', 'x-request-id'];

function setCorsHeaders(req, res) {
  // Response varies by Origin so caches must key variants.
  res.setHeader('Vary', 'Origin');
  if (req.headers.origin === allowedOrigin) {
    res.setHeader('Access-Control-Allow-Origin', allowedOrigin);
  }
}

createServer((req, res) => {
  setCorsHeaders(req, res);
  res.setHeader('Cache-Control', 'no-store');

  // CORS preflight: query method and headers before main request.
  if (req.method === 'OPTIONS' &&
      req.headers.origin &&
      req.headers['access-control-request-method']) {
    const requestedMethod = req.headers['access-control-request-method'];
    const requestedHeaders = (req.headers['access-control-request-headers'] || '')
      .split(',')
      .map(value => value.trim().toLowerCase())
      .filter(Boolean);

    const headersAllowed = requestedHeaders.every(header =>
      allowedCorsHeaders.includes(header),
    );

    if (!allowedCorsMethods.includes(requestedMethod) || !headersAllowed) {
      res.writeHead(403).end();
      return;
    }

    res.setHeader('Access-Control-Allow-Methods', allowedCorsMethods.join(', '));
    res.setHeader('Access-Control-Allow-Headers', 'Content-Type, X-Request-Id');
    res.setHeader('Access-Control-Max-Age', '120');
    res.writeHead(204).end();
    return;
  }

  // Server-side route method allowlist; independent of CORS.
  if (req.url === '/profile' && req.method === 'GET') {
    res.writeHead(200, { 'Content-Type': 'application/json' });
    res.end(JSON.stringify({ displayName: 'Lan' }));
    return;
  }

  if (req.url === '/profile' && req.method === 'PATCH') {
    let body = '';
    req.on('data', chunk => { body += chunk; });
    req.on('end', () => {
      res.writeHead(200, { 'Content-Type': 'application/json' });
      res.end(JSON.stringify({
        updated: true,
        received: body,
      }));
    });
    return;
  }

  if (req.url === '/profile') {
    res.writeHead(405, {
      'Allow': 'GET, PATCH',
      'Content-Type': 'application/json',
    });
    res.end(JSON.stringify({ error: 'Method Not Allowed' }));
    return;
  }

  res.writeHead(404).end('Not found');
}).listen(3001, () => console.log('API: http://localhost:3001'));
```

This is a minimal demo lacking authentication, authorization, CSRF, or full JSON validation. Never use it as a production API. The key point is that the server has **two separate layers**: CORS preflight handling and route method checking.

### 10.2. Create the Frontend

Create `app.mjs`:

```js
import { createServer } from 'node:http';

const html = `<!doctype html>
<html lang="vi">
<head><meta charset="utf-8"><title>CORS Allowed Methods</title></head>
<body>
  <h1>CORS Allowed Methods</h1>
  <button id="get">GET /profile</button>
  <button id="patch">PATCH /profile</button>
  <button id="delete">DELETE /profile</button>
  <pre id="log"></pre>
  <script>
    const api = 'http://localhost:3001/profile';
    const log = message => {
      document.querySelector('#log').textContent += message + '\\n';
    };

    async function call(method) {
      try {
        const options = { method };
        if (method === 'PATCH') {
          options.headers = {
            'Content-Type': 'application/json',
            'X-Request-Id': 'demo-001',
          };
          options.body = JSON.stringify({ displayName: 'Lan mới' });
        }
        const response = await fetch(api, options);
        log(method + ': HTTP ' + response.status + ' ' + await response.text());
      } catch (error) {
        log(method + ': fetch rejected - ' + error.message);
      }
    }

    document.querySelector('#get').onclick = () => call('GET');
    document.querySelector('#patch').onclick = () => call('PATCH');
    document.querySelector('#delete').onclick = () => call('DELETE');
  </script>
</body>
</html>`;

createServer((_req, res) => {
  res.writeHead(200, {
    'Content-Type': 'text/html; charset=utf-8',
    'Cache-Control': 'no-store',
  });
  res.end(html);
}).listen(3000, () => console.log('App: http://localhost:3000'));
```

Run in two separate terminals:

```bash
node api.mjs
```

```bash
node app.mjs
```

Open `http://localhost:3000`, press F12, and select Network. If DevTools has filters, select Fetch/XHR and enable Preserve log.

### 10.3. Observe Each Method

| Button | Request in Network | Expected Outcome |
| --- | --- | --- |
| GET | GET /profile, no method-triggered preflight | JavaScript reads JSON 200 |
| PATCH | OPTIONS first, then PATCH /profile | OPTIONS allows PATCH; main request returns JSON 200 |
| DELETE | OPTIONS first; preflight response does not allow DELETE | Browser does not send main DELETE; fetch rejects due to CORS |

When clicking `PATCH`, open the `OPTIONS` request and observe:

```http
Access-Control-Request-Method: PATCH
Access-Control-Request-Headers: content-type, x-request-id
```

Response:

```http
Access-Control-Allow-Methods: GET, PATCH
Access-Control-Allow-Headers: Content-Type, X-Request-Id
```

Then inspect the main `PATCH` request. When clicking `DELETE`, the API receives `OPTIONS`, but `DELETE` is absent from `Access-Control-Allow-Methods`, so the browser does not send the main `DELETE` request.

### 10.4. Distinguishing CORS Rejection from Server `405`

Try adding `POST` to the frontend (or using an HTTP client) to call `/profile`. The server does not allow `POST` and returns `405` with `Allow`. If called from a cross-origin browser and the `405` response includes valid CORS headers, JavaScript can read status `405`. If CORS headers are invalid, the browser may hide the response from script and report only a CORS error.

The experiment demonstrates:

- **CORS preflight rejection:** the browser does not send the main request.
- **Server method allowlist rejection:** the main request reached the server, and the server returned `405`.
- **CORS response check failure:** the server may have returned a response, but the browser does not let script read it.

## 11. CORS Methods Implementation Checklist

Before deploying an API to production:

1. **Enumerate methods per route:** determine which `GET`/`POST`/`PUT`/`PATCH`/`DELETE` methods are genuinely needed; never open all methods by default.
2. **Separate CORS policy from route policy:** `Access-Control-Allow-Methods` serves browser preflight; routes must still validate methods and return `405` properly.
3. **Origin allowlist:** accept only trusted origins; never reflect the `Origin` header arbitrarily.
4. **Request header allowlist:** allow only needed headers; validate `Access-Control-Request-Headers`.
5. **Handle `OPTIONS`:** respond to preflight with no side effects and without requiring session cookies as for business requests.
6. **Configure credentials accurately:** if cookies are needed, use a specific origin and `Access-Control-Allow-Credentials`; verify cookie policies separately.
7. **CORS on actual responses:** include both success and error responses if the frontend needs to read statuses/bodies.
8. **Intentional preflight caching:** set `Access-Control-Max-Age` based on policy change frequency and acceptable revocation delay.
9. **CSRF and authorization:** protect state-changing requests independently of CORS; enforce permissions on the server.
10. **Test with non-browser clients:** use `curl` or backend clients to verify the server still rejects unauthorized methods; CORS does not apply to those clients.

## 12. Common Misconceptions to Avoid

| Misconception | Accurate Understanding |
| --- | --- |
| "`Access-Control-Allow-Methods` is the list of methods the server supports." | It is the list of methods for CORS preflight; HTTP `Allow` and server routing serve separate purposes. |
| "If `POST` is omitted from `Access-Control-Allow-Methods`, browsers cannot send `POST`." | Safelisted `POST` requests can be sent without preflight; reading the response may be blocked afterward. |
| "Every `POST` requires `OPTIONS`." | `POST` can skip preflight if method, `Content-Type`, and headers meet safelist conditions. |
| "Preflight `OPTIONS` is the actual `PATCH`/`DELETE` request." | `OPTIONS` only queries beforehand; the business request is sent after preflight succeeds. |
| "Successful preflight means the API authorizes the user to update data." | The server must still authenticate, authorize, validate, and defend against CSRF. |
| "CORS rejection means the server did not process the request." | For non-preflighted requests, the server may have processed the request before the browser blocked response reading. |
| "HTTP `Allow` replaces `Access-Control-Allow-Methods`." | `Allow` describes resource methods under HTTP; ACA-Methods serves CORS preflight. |
| "Permitting a method in CORS makes it secure." | Server-side method allowlists, authorization, and side-effect controls are still required. |

## 13. Self-Assessment Questions

**Question 1.** A browser sends a cross-origin `PATCH`. Which header announces the intended method in preflight, and which header does the server use to permit it?

**Answer hint:** The browser sends `Access-Control-Request-Method: PATCH`; the server returns `Access-Control-Allow-Methods` containing `PATCH`.

**Question 2.** An API omits `POST` from `Access-Control-Allow-Methods`. Can another website still submit a `POST` form to the API?

**Answer hint:** Possibly yes. A `POST` with a safelisted content type can be sent without preflight. The server must protect the endpoint and enforce CSRF defenses itself.

**Question 3.** Preflight permits `PATCH`, yet the main request returns `405`. Is this a contradiction?

**Answer hint:** No. CORS policy permits the browser to send `PATCH`, while the server route may reject the method under HTTP or business policy. They are two independent layers.

**Question 4.** Why should a server return CORS headers on `405`/`403` error responses?

**Answer hint:** So an allowed frontend origin can read the error status and body. Without CORS headers, the browser may conceal the response and make the frontend see only a CORS error.

**Question 5.** Can `Access-Control-Max-Age` alter how the server checks method permissions?

**Answer hint:** No. It caches preflight results for a period; the server must still verify the method and authorization on the actual request.

**Question 6.** Does preflight carry session cookies? How does this affect API design?

**Answer hint:** Preflight normally does not carry the main request's credentials. The `OPTIONS` handler must return CORS policy without demanding session cookies; the actual request still needs authentication and authorization.

## References

- MDN — [Cross-Origin Resource Sharing (CORS)](https://developer.mozilla.org/en-US/docs/Web/HTTP/Guides/CORS).
- MDN — [Access-Control-Allow-Methods](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Access-Control-Allow-Methods), [Access-Control-Request-Method](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Access-Control-Request-Method), [Allow](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Allow).
- WHATWG — [Fetch Standard: CORS protocol and preflight](https://fetch.spec.whatwg.org/).
- RFC 9110 — [HTTP Semantics: Method and Allow](https://www.rfc-editor.org/rfc/rfc9110).
- OWASP — [Cross-Site Request Forgery Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Cross-Site_Request_Forgery_Prevention_Cheat_Sheet.html), [REST Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/REST_Security_Cheat_Sheet.html).
