# Mode `cors`

## 1. What is Fetch mode `cors`?

The Fetch API allows JavaScript to send requests and receive responses via `fetch()`. A `Request`'s `mode` property determines which request mode the browser enforces across origin boundaries. With `mode: "cors"`, the browser allows requests to other origins under the Cross-Origin Resource Sharing (CORS) mechanism. JavaScript can only read the response if the target server returns appropriate CORS response headers.

For example, a page at `https://app.example.com` calling an API at `https://api.example.net`:

```js
const response = await fetch("https://api.example.net/profile", {
  mode: "cors"
});

if (!response.ok) {
  throw new Error("API returned HTTP " + response.status);
}

const profile = await response.json();
```

In this example, `app.example.com` and `api.example.net` are different origins. The browser sends the request under the CORS protocol. The API server must permit the application's origin to read the response using `Access-Control-Allow-Origin`. If the CORS check fails, JavaScript typically receives only a generic network error, even though the request may have reached the server.

For `fetch()`, the default mode is typically `cors`. Explicitly writing `mode: "cors"` helps documentation and code convey intent, though it is not required on every `fetch` call.

CORS is a browser-enforced mechanism that controls whether scripts can read cross-origin responses. It is not a user authentication mechanism, does not replace server-side authorization, and is not a firewall blocking all cross-origin requests.

### Learning Outcomes

After this lesson, learners can:

1. Explain the meaning of `Request.mode = "cors"` and its relationship to origin.
2. Distinguish same-origin requests, CORS requests, and `no-cors`.
3. Understand simple/CORS-safelisted requests and `OPTIONS` preflight.
4. Read request/response headers in a CORS flow.
5. Configure credentials and response header exposure properly.
6. Build a secure origin allowlist on the server.
7. Diagnose CORS errors, redirects, preflight issues, and credentials failures.
8. Test Fetch and XMLHttpRequest across two local origins.

## 2. Origin and why CORS is needed

An origin is defined by three components: scheme, host, and port. If even one component differs, the origin is different.

| URL A | URL B | Relationship |
| --- | --- | --- |
| `https://app.example.com/a` | `https://app.example.com/b` | Same-origin |
| `https://app.example.com` | `http://app.example.com` | Cross-origin: different scheme |
| `https://app.example.com` | `https://api.example.com` | Cross-origin: different host |
| `https://app.example.com:443` | `https://app.example.com:8443` | Cross-origin: different port |
| `http://localhost:8000` | `http://localhost:8001` | Cross-origin: different port |

The Same-Origin Policy (SOP) restricts scripts on one origin from reading data from another origin. Without CORS, any arbitrary website could try using a user's browser to access another site's API and read private data within the logged-in session. CORS lets the server specify which origins are allowed to read cross-origin responses.

### 2.1. CORS is a coordination between browser and server

CORS is not a request header that JavaScript can arbitrarily set to grant itself permission. The browser automatically adds `Origin` in CORS protocol requests and checks the response headers returned by the server.

Basic flow:

```mermaid
sequenceDiagram
    participant P as Page origin A
    participant B as Browser
    participant S as API origin B
    P->>B: fetch(url, mode cors)
    B->>S: Request + Origin: A
    S-->>B: Response + Access-Control-Allow-Origin: A
    B->>B: Check CORS response
    alt Valid CORS
        B-->>P: Response readable by JavaScript
    else Invalid CORS
        B-->>P: Network error (TypeError)
    end
```

The server does not "send permission" to a specific script. It returns metadata telling the browser whether the response may be exposed to the calling origin. The browser is the party enforcing that rule.

### 2.2. Same-origin requests do not need ACAO

If `https://app.example.com` calls `fetch("/api/profile")`, the request is same-origin. The browser does not need `Access-Control-Allow-Origin` for JavaScript to read the response. CORS headers are not mandatory for every API.

If the same endpoint is called from `https://admin.example.com`, the request becomes cross-origin and needs an appropriate CORS policy if JavaScript wants to read the response.

### 2.3. The `Origin` header

Example request:

```http
GET /profile HTTP/1.1
Host: api.example.net
Origin: https://app.example.com
Accept: application/json
```

`Origin` represents the origin that initiated the request. It does not contain a path. JavaScript cannot manually set `Origin` using Fetch headers because it is a browser-controlled header. The server should not trust `Origin` as proof of identity authentication; it is only a signal for applying CORS/CSRF policy.

## 3. Using `mode: "cors"` in Fetch

### 3.1. Basic cross-origin request

```js
async function loadCatalog() {
  const response = await fetch("https://api.example.net/catalog", {
    method: "GET",
    mode: "cors"
  });

  if (!response.ok) {
    throw new Error("HTTP " + response.status);
  }

  return response.json();
}
```

If the server allows the current origin, Fetch returns a readable `Response`. If the server does not return matching CORS headers, the Promise rejects with a `TypeError` or generic fetch error. JavaScript cannot read the status or body of a CORS-blocked response.

### 3.2. `mode: "cors"` does not force every request to be cross-origin

If the target URL has the same origin, the request is still handled as same-origin. CORS only becomes a factor when the request crosses an origin boundary.

### 3.3. Comparing the three common modes

| Mode | Same-origin URL | Cross-origin URL | JavaScript reads response |
| --- | --- | --- | --- |
| `cors` | Allowed per same-origin rules | Sent under CORS; server must permit | Yes if CORS succeeds |
| `same-origin` | Allowed | Blocked | Only for same-origin responses |
| `no-cors` | Can be sent | Only allows a restricted set of requests; opaque response | Cannot read body/headers/status like a normal response |

`no-cors` is not a way to bypass CORS. It restricts methods/headers and returns an opaque response for cross-origin requests. If the application needs JSON from an API on another origin, use `cors` and configure the server properly.

For cross-origin requests in `no-cors` mode, methods are restricted to `GET`, `HEAD`, or `POST` and request headers must belong to the CORS-safelisted request-header set. JavaScript cannot use this mode to arbitrarily send `PUT`/`DELETE` or an `Authorization` header and read the response. An opaque response also does not tell the application whether the server returned HTTP 200, 403, or 500.

### 3.4. Inspecting mode and response type

```js
const request = new Request("https://api.example.net/catalog", {
  mode: "cors"
});

console.log(request.mode); // "cors"

const response = await fetch(request);
console.log(response.type); // "cors" if the CORS request succeeded
```

Same-origin responses typically have type `basic`; successful cross-origin responses via CORS have type `cors`. With `no-cors`, a cross-origin response is typically `opaque`, displays status `0`, and does not expose headers/body to JavaScript.

## 4. CORS-safelisted requests and preflight

The browser does not send a preflight for every CORS request. Certain simple requests meeting Fetch/CORS safelist conditions can be sent directly. Requests that do not meet these conditions require a preliminary check request called a **preflight**.

### 4.1. Simple requests (CORS-safelisted)

The conditions include a method in `GET`, `HEAD`, or `POST`, request headers within the safelist, and header values meeting standard limits. Common examples:

```js
fetch("https://api.example.net/search?q=browser", {
  method: "GET",
  mode: "cors"
});
```

```js
fetch("https://api.example.net/feedback", {
  method: "POST",
  mode: "cors",
  headers: {
    "Content-Type": "application/x-www-form-urlencoded"
  },
  body: "rating=5"
});
```

Commonly safelisted `Content-Type` values are `application/x-www-form-urlencoded`, `multipart/form-data`, and `text/plain`, provided they meet the standard's syntactic limits. `application/json` is not in this group.

The term "simple request" is a common phrase in CORS documentation. In the current Fetch Standard, it is more accurately understood as a request satisfying CORS-safelisted method/header/value constraints.

### 4.2. When does the browser send a preflight?

Example request using `PUT`, `Content-Type: application/json`, and a custom header:

```js
await fetch("https://api.example.net/profile", {
  method: "PUT",
  mode: "cors",
  headers: {
    "Content-Type": "application/json",
    "X-Client-Version": "2"
  },
  body: JSON.stringify({ displayName: "Lan" })
});
```

The browser will send an `OPTIONS` preflight before the actual request. The preflight asks the server whether the intended origin, method, and headers are allowed.

### 4.3. Preflight request example

```http
OPTIONS /profile HTTP/1.1
Host: api.example.net
Origin: https://app.example.com
Access-Control-Request-Method: PUT
Access-Control-Request-Headers: content-type,x-client-version
```

This request is generated by the browser. The application does not need to manually write an `OPTIONS` call before every fetch.

### 4.4. Preflight response example

```http
HTTP/1.1 204 No Content
Access-Control-Allow-Origin: https://app.example.com
Access-Control-Allow-Methods: GET, POST, PUT
Access-Control-Allow-Headers: Content-Type, X-Client-Version
Access-Control-Max-Age: 600
Vary: Origin
```

If preflight succeeds, the browser sends the actual request. Otherwise, the actual request is not sent in that preflight flow and JavaScript receives a fetch error.

### 4.5. Preflight is not authorization

Preflight only confirms that the browser may proceed with the request under CORS policy. The server must still verify the session/token and check permissions on the actual request. Do not treat allowing `PUT` in preflight as allowing every user to modify every resource.

In particular, CORS-safelisted requests can be sent without preflight. If a server relies on CORS as its sole CSRF measure, another website can still send certain requests on the user's behalf even without reading the response. CSRF must be protected separately.

### 4.6. Preflight cache

`Access-Control-Max-Age` tells the browser how long it may cache a preflight result. Browsers may enforce their own upper cap, so large values are not guaranteed to be honored verbatim. The preflight cache is not the same as the HTTP response cache and does not mean API data is cached.

## 5. Important CORS response headers

### 5.1. `Access-Control-Allow-Origin`

This header indicates which origin is permitted to read the response:

```http
Access-Control-Allow-Origin: https://app.example.com
```

For public resources not using credentials, the server can return:

```http
Access-Control-Allow-Origin: *
```

Do not use `*` for responses requiring credentials. If the server selects an origin dynamically from an allowlist, it must return the exact allowed origin and include `Vary: Origin` so intermediate caches do not serve one origin's response to another origin.

### 5.2. `Access-Control-Allow-Methods`

```http
Access-Control-Allow-Methods: GET, POST, PUT, DELETE
```

This header specifies the allowed methods for CORS/preflight. It does not replace method checks on application routes. The server must still validate routes, principal, CSRF, and business permissions.

### 5.3. `Access-Control-Allow-Headers`

```http
Access-Control-Allow-Headers: Content-Type, Authorization, X-Request-ID
```

This header specifies which request headers can be sent in requests requiring preflight. Only allow headers that the client genuinely needs. Do not expand it indiscriminately just to make errors go away. For `Authorization`, list the header name explicitly rather than relying on a wildcard.

In particular, `Authorization` is a header that must be explicitly listed in the allowlist; do not rely on `Access-Control-Allow-Headers: *` to grant permission for it. When a request uses credentials, wildcards in CORS allowlist headers also do not carry the broad semantics many people assume.

### 5.4. `Access-Control-Max-Age`

```http
Access-Control-Max-Age: 600
```

Value in seconds indicating how long the browser may cache a successful preflight result. Server policy changes may not take effect immediately for cached preflights; when testing, account for preflight caching and browser caching.

### 5.5. `Access-Control-Expose-Headers`

JavaScript can only read a set of safelisted response headers by default. If custom headers need to be read, the server must expose them:

```http
Access-Control-Expose-Headers: ETag, X-Request-ID, X-RateLimit-Remaining
```

Example:

```js
const response = await fetch("https://api.example.net/items", {
  mode: "cors"
});

console.log(response.headers.get("ETag"));
console.log(response.headers.get("X-Request-ID"));
```

Without `Access-Control-Expose-Headers`, the header may appear in DevTools, yet `response.headers.get()` returns `null` to JavaScript.

### 5.6. CORS headers on error responses

CORS is checked on any response the browser intends to expose, not just 2xx responses. If an API returns 401, 403, 404, or 500 without a matching `Access-Control-Allow-Origin`, JavaScript may only receive a generic CORS error instead of reading the status and error body. Apply CORS policies consistently to responses on allowed routes, including errors, while avoiding leaking sensitive information in error payloads.

## 6. Credentials in CORS

### 6.1. Fetch credentials mode

Fetch has a `credentials` property with three values:

| Value | Behavior |
| --- | --- |
| `omit` | Does not send credentials and does not use response credentials |
| `same-origin` | Sends credentials for same-origin requests; this is the default |
| `include` | Allows sending credentials even with cross-origin requests, if other policies allow |

Credentials include cookies, HTTP authentication, and TLS client certificates in the Fetch context. `mode: "cors"` and `credentials` address two separate questions: `mode` controls CORS behavior; `credentials` controls sending credentials.

Example calling an API requiring cross-origin cookies:

```js
const response = await fetch("https://api.example.net/account", {
  mode: "cors",
  credentials: "include"
});
```

### 6.2. The server must allow credentials

The response must include a specific origin and `Access-Control-Allow-Credentials: true`:

```http
Access-Control-Allow-Origin: https://app.example.com
Access-Control-Allow-Credentials: true
Vary: Origin
```

`Access-Control-Allow-Origin: *` cannot be combined with `credentials: "include"` to expose a response. The browser will block the CORS response if a wildcard is used in this case.

### 6.3. Cookies remain subject to `SameSite` and privacy policies

`credentials: "include"` does not guarantee all cookies are sent. Cookies remain subject to conditions such as:

- `Secure`, `Domain`, `Path`, and `SameSite`.
- Whether the cookie has expired or been deleted.
- Browser third-party cookie blocking policies.
- Storage partitioning and platform privacy controls.
- Whether the cookie actually belongs to the receiving host.

Two different origins can still be same-site. Conversely, a cross-site request may have cookies restricted even when fetch uses `credentials: "include"`.

### 6.4. Do not blindly reflect `Origin`

A dangerous configuration is taking any `Origin` value and returning it verbatim in `Access-Control-Allow-Origin` while enabling credentials. This can allow untrusted websites to read users' private data.

Use an exact origin allowlist covering scheme, host, and port. Do not use string checks like `endsWith("example.com")` without parsing hostname boundaries; `evil-example.com` or `example.com.attacker.test` can bypass weak logic.

## 7. CORS and XMLHttpRequest

XMLHttpRequest has no `mode` option like Fetch. The browser automatically enforces CORS when XHR sends cross-origin requests. For requests needing cross-origin credentials, set `withCredentials = true`.

```js
const xhr = new XMLHttpRequest();

xhr.open("GET", "https://api.example.net/profile");
xhr.withCredentials = true;

xhr.onload = () => {
  if (xhr.status >= 200 && xhr.status < 300) {
    console.log(xhr.responseText);
  } else {
    console.error("HTTP", xhr.status);
  }
};

xhr.onerror = () => {
  console.error("Network error or CORS failure");
};

xhr.send();
```

By default `withCredentials` is `false` for cross-origin XHR. If cross-origin cookies/HTTP authentication are not needed, keep the default. If enabled, the server must return `Access-Control-Allow-Credentials: true` and a specific `Access-Control-Allow-Origin`, not `*`.

### 7.1. Comparing Fetch and XHR

| Capability | Fetch | XMLHttpRequest |
| --- | --- | --- |
| Select mode | `RequestInit.mode` such as `cors`, `same-origin`, `no-cors` | No equivalent `mode` property |
| Cross-origin CORS | Enforced automatically by browser | Enforced automatically by browser |
| Cross-origin credentials | `credentials: "include"` | `withCredentials = true` |
| Reading response | Promise and Response API | `response`, `responseText`, events |
| CORS error | Promise rejects, typically `TypeError` | `error` event; limited details |
| Preflight | Sent automatically by browser when needed | Sent automatically by browser when needed |

CORS is a browser policy for both Fetch and XHR. Switching from Fetch to XHR does not solve CORS errors if the server still does not allow the origin.

## 8. Important limitations and misconceptions

### 8.1. CORS does not prevent the server from receiving requests

For simple requests, the browser may send the request first and then check the response. If the response lacks a matching ACAO, JavaScript cannot read the response, yet the server-side action may already have occurred.

Therefore, do not rely on CORS to prevent CSRF. Use CSRF tokens, `Origin`/`Referer` checks per design, `SameSite` cookies, and appropriate Fetch Metadata.

### 8.2. CORS does not replace authentication/authorization

An origin being CORS-allowed does not mean every user on that origin has permission to access every record. The server must verify session/token, tenant, resource ownership, and business permissions on every request.

### 8.3. CORS is not a way to read opaque responses

`no-cors` can allow certain restricted requests, but cross-origin responses are opaque. JavaScript cannot read status/body/headers. Do not use `no-cors` for JSON APIs or to evade CORS configuration.

### 8.4. Redirects can complicate CORS

If an API redirects to another origin, the final response and redirect chain must still comply with Fetch/CORS rules. Preflighted requests may face restrictions on redirects depending on request type and browser. APIs should avoid unnecessary redirects on CORS endpoints; use a stable final URL and inspect the redirect chain in Network.

### 8.5. `null` origin

Some documents can produce an opaque origin and send `Origin: null`, such as certain sandboxed iframes or documents with special schemes. Do not broadly add `null` to an allowlist just to fix errors. Only support cases with a specific requirement and an evaluated threat model.

## 9. Server-side CORS configuration

### 9.1. Allowlist principles

A sound policy should:

- Match origins exactly by scheme, host, and port.
- Allow only required methods.
- Allow only required request headers.
- Enable credentials only when genuinely needed.
- Expose only the response headers the client needs.
- Return `Vary: Origin` if the response depends on `Origin`.
- Handle `OPTIONS` preflight without requiring session cookies, since preflights typically carry no credentials.
- Still authenticate and authorize the actual request.

Do not use wildcard `Access-Control-Allow-Origin` with credentials. Do not reflect `Origin` arbitrarily. Do not treat a successful preflight as permission to access data.

### 9.2. Minimal Node.js HTTP server

The following example illustrates an allowlist and preflight for an API. In production, combine with appropriate authentication, authorization, CSRF, and logging.

```js
const http = require("node:http");

const allowedOrigins = new Set([
  "http://127.0.0.1:8000",
  "https://app.example.com"
]);

function applyCors(req, res) {
  const origin = req.headers.origin;

  if (!origin || !allowedOrigins.has(origin)) {
    return false;
  }

  res.setHeader("Access-Control-Allow-Origin", origin);
  res.setHeader("Vary", "Origin");
  res.setHeader("Access-Control-Allow-Methods", "GET, POST, PUT, OPTIONS");
  res.setHeader(
    "Access-Control-Allow-Headers",
    "Content-Type, X-Client-Version"
  );
  res.setHeader("Access-Control-Expose-Headers", "ETag, X-Request-ID");

  return true;
}

http.createServer((req, res) => {
  const allowed = applyCors(req, res);

  if (req.method === "OPTIONS") {
    if (!allowed) {
      res.writeHead(403);
      res.end();
      return;
    }

    res.writeHead(204);
    res.end();
    return;
  }

  if (req.url === "/api/message" && req.method === "GET") {
    if (!allowed) {
      res.writeHead(403);
      res.end("Origin not allowed");
      return;
    }

    res.writeHead(200, {
      "Content-Type": "application/json; charset=utf-8"
    });
    res.end(JSON.stringify({ message: "CORS request succeeded" }));
    return;
  }

  if (req.url === "/api/message" && req.method === "PUT") {
    if (!allowed) {
      res.writeHead(403);
      res.end("Origin not allowed");
      return;
    }

    let body = "";
    req.on("data", chunk => {
      body += chunk;
      if (body.length > 10000) req.destroy();
    });

    req.on("end", () => {
      res.writeHead(200, {
        "Content-Type": "application/json; charset=utf-8",
        "ETag": '"message-v2"',
        "X-Request-ID": "demo-request-001"
      });
      res.end(JSON.stringify({ saved: true, received: body }));
    });
    return;
  }

  res.writeHead(404);
  res.end("Not found");
}).listen(8001, "127.0.0.1", () => {
  console.log("CORS API: http://127.0.0.1:8001");
});
```

The example does not enable credentials. In real systems, do not use CORS checks in place of authorization; the `PUT` route needs user authentication, permission checks to edit the record, and CSRF protection if cookies are sent automatically.

### 9.3. Express middleware

Example with Express:

```js
const allowedOrigins = new Set([
  "https://app.example.com",
  "https://admin.example.com"
]);

function corsAllowlist(req, res, next) {
  const origin = req.get("Origin");

  if (origin && allowedOrigins.has(origin)) {
    res.set("Access-Control-Allow-Origin", origin);
    res.vary("Origin");
    res.set("Access-Control-Allow-Methods", "GET, POST, PUT, OPTIONS");
    res.set(
      "Access-Control-Allow-Headers",
      "Content-Type, Authorization, X-Request-ID"
    );
    res.set("Access-Control-Expose-Headers", "ETag, X-Request-ID");
  }

  if (req.method === "OPTIONS") {
    if (!origin || !allowedOrigins.has(origin)) {
      return res.sendStatus(403);
    }
    return res.sendStatus(204);
  }

  next();
}

app.use(corsAllowlist);
```

The middleware must run before middleware that might reject preflight for lacking cookies. However, the actual request must still pass through authentication and authorization. Do not skip authentication on `GET`/`POST`/`PUT` merely because the origin is allowed.

### 9.4. Notes when configuring reverse proxies

Reverse proxies or CDNs may add, remove, or overwrite response headers. Inspect the final response the browser receives. Avoid having both the proxy and the application add multiple differing `Access-Control-Allow-Origin` values. If multiple origins are permitted, use a clear allowlist and ensure caches differentiate responses by `Origin` via `Vary: Origin`.

## 10. Diagnosing CORS with DevTools

### 10.1. Network panel

Open DevTools → Network, enable Preserve log, and resend the request. Check:

1. Request URL, scheme, host, and port.
2. Request header `Origin`.
3. Whether an `OPTIONS` preflight request exists.
4. `Access-Control-Request-Method` and `Access-Control-Request-Headers`.
5. Preflight status.
6. Response header `Access-Control-Allow-Origin`.
7. `Access-Control-Allow-Methods` and `Access-Control-Allow-Headers`.
8. `Access-Control-Allow-Credentials` if using credentials.
9. Final response headers of the actual request.
10. Redirect chain and final response.

### 10.2. Console

The browser usually logs more specific messages than JavaScript, such as missing ACAO, invalid wildcard when credentials are enabled, or disallowed method/header. Read Console alongside Network; do not look only at `TypeError: Failed to fetch`.

### 10.3. Distinguishing error categories

| Symptom | Common cause | How to check |
| --- | --- | --- |
| No `OPTIONS`, `GET` request blocked by CORS | `GET` response lacks ACAO or origin is not allowed | Inspect the actual response |
| `OPTIONS` returns 401/403 | Auth middleware blocks preflight or invalid origin | Allow preflight policy before auth; verify allowlist |
| Preflight returns 204 but actual request lacks ACAO | Header added only for `OPTIONS` | Add CORS headers to actual responses as well |
| Wildcard `Access-Control-Allow-Origin` with `credentials: "include"` | Wildcard invalid for credentialed responses | Return specific origin and ACAC `true` |
| Method/header rejected | ACA-Methods/ACA-Headers missing required value | Compare against `Access-Control-Request-*` |
| JavaScript cannot read `ETag` | Header not exposed | Add `Access-Control-Expose-Headers` |
| HTTPS request blocked by mixed content | HTTP target URL from a secure page | Change endpoint to HTTPS; CORS cannot fix this |
| Server logs show request but JavaScript reports CORS | Server processed it, but response was not exposed | Check CORS response and business impact |
| Request redirected to another host | Final origin/response does not satisfy CORS | Check each hop and final destination URL |

### 10.4. CORS errors look like network errors

JavaScript is typically not told the detailed reason why the browser blocked a response. `fetch()` rejects with a generic error; DevTools, server logs, and endpoint checks are needed to identify the cause. Do not display verbatim internal details or sensitive server headers to end users.

## 11. Practice: Fetch `mode: "cors"` between two local origins

The lab creates two servers:

- Frontend page: `http://127.0.0.1:8000`.
- API: `http://127.0.0.1:8001`.

Different ports mean different origins. The lab allows the frontend origin, tests a `GET` CORS request, and tests preflight for `PUT` with JSON/custom headers.

### 11.1. Create the API server

Create file `api-server.js`:

```js
const http = require("node:http");

const allowedOrigins = new Set(["http://127.0.0.1:8000"]);

function setCors(req, res) {
  const origin = req.headers.origin;

  if (!origin || !allowedOrigins.has(origin)) {
    return false;
  }

  res.setHeader("Access-Control-Allow-Origin", origin);
  res.setHeader("Vary", "Origin");
  res.setHeader("Access-Control-Allow-Methods", "GET, PUT, OPTIONS");
  res.setHeader("Access-Control-Allow-Headers", "Content-Type, X-Client-Tag");
  res.setHeader("Access-Control-Expose-Headers", "X-Request-ID, ETag");
  return true;
}

http.createServer((req, res) => {
  const allowed = setCors(req, res);

  if (req.method === "OPTIONS") {
    res.writeHead(allowed ? 204 : 403);
    res.end();
    return;
  }

  if (!allowed) {
    res.writeHead(403);
    res.end("Origin not allowed");
    return;
  }

  if (req.url === "/api/message" && req.method === "GET") {
    res.writeHead(200, {
      "Content-Type": "application/json; charset=utf-8",
      "X-Request-ID": "cors-get-001",
      "ETag": '"message-v1"'
    });
    res.end(JSON.stringify({ message: "GET CORS succeeded" }));
    return;
  }

  if (req.url === "/api/message" && req.method === "PUT") {
    let body = "";

    req.on("data", chunk => {
      body += chunk;
      if (body.length > 10000) req.destroy();
    });

    req.on("end", () => {
      res.writeHead(200, {
        "Content-Type": "application/json; charset=utf-8",
        "X-Request-ID": "cors-put-001",
        "ETag": '"message-v2"'
      });
      res.end(JSON.stringify({
        saved: true,
        received: JSON.parse(body || "{}")
      }));
    });
    return;
  }

  res.writeHead(404);
  res.end("Not found");
}).listen(8001, "127.0.0.1", () => {
  console.log("API listening at http://127.0.0.1:8001");
});
```

### 11.2. Create the frontend server

Create file `app-server.js`:

```js
const http = require("node:http");

const html = String.raw`<!doctype html>
<meta charset="utf-8">
<title>Fetch mode cors lab</title>
<h1>Fetch mode cors lab</h1>
<button id="get" type="button">GET CORS</button>
<button id="put" type="button">PUT with preflight</button>
<pre id="result">Not run yet</pre>
<script>
  const api = "http://127.0.0.1:8001/api/message";
  const result = document.querySelector("#result");

  document.querySelector("#get").addEventListener("click", async () => {
    try {
      const response = await fetch(api, { mode: "cors" });
      const data = await response.json();

      result.textContent = JSON.stringify({
        type: response.type,
        status: response.status,
        requestId: response.headers.get("X-Request-ID"),
        etag: response.headers.get("ETag"),
        data
      }, null, 2);
    } catch (error) {
      result.textContent = error.name + ": " + error.message;
    }
  });

  document.querySelector("#put").addEventListener("click", async () => {
    try {
      const response = await fetch(api, {
        method: "PUT",
        mode: "cors",
        headers: {
          "Content-Type": "application/json",
          "X-Client-Tag": "cors-lab"
        },
        body: JSON.stringify({ note: "cors test" })
      });

      result.textContent = JSON.stringify({
        type: response.type,
        status: response.status,
        data: await response.json()
      }, null, 2);
    } catch (error) {
      result.textContent = error.name + ": " + error.message;
    }
  });
</script>`;

http.createServer((_req, res) => {
  res.writeHead(200, {
    "Content-Type": "text/html; charset=utf-8",
    "Cache-Control": "no-store"
  });
  res.end(html);
}).listen(8000, "127.0.0.1", () => {
  console.log("App listening at http://127.0.0.1:8000");
});
```

### 11.3. Run the lab

Open two terminals in the directory containing the files:

```powershell
node api-server.js
node app-server.js
```

Open `http://127.0.0.1:8000`.

- Click **GET CORS**: the `GET` request is sent directly; the response has type `cors`.
- Click **PUT with preflight**: the browser sends `OPTIONS` first, then sends `PUT` if preflight is valid.
- In Network, check that `OPTIONS` has `Access-Control-Request-Method: PUT` and headers `content-type`, `x-client-tag`.
- Check that the `OPTIONS` response has matching ACAO, ACA-Methods, and ACA-Headers.
- Check that the `PUT` response has ACAO and JavaScript can read the JSON.
- Remove the origin from the allowlist and retry; the browser does not expose the response to the frontend.
- Remove `Access-Control-Expose-Headers` and retry `GET`; `X-Request-ID` and `ETag` are no longer readable from JavaScript even though they may still be visible in Network.

The lab does not enable credentials. To test credentialed CORS, configure valid cookies and have the server return a specific origin alongside `Access-Control-Allow-Credentials: true`; do not replace wildcards by reflecting every origin.

## 12. Test matrix

| ID | Case | Expected outcome |
| --- | --- | --- |
| CORS-01 | Same-origin fetch with `mode: "cors"` | Response readable, no ACAO required |
| CORS-02 | Allowed cross-origin `GET` | Response type `cors` and readable by JavaScript |
| CORS-03 | Cross-origin response missing ACAO | Fetch rejects; JavaScript cannot read body |
| CORS-04 | Origin not on allowlist | Server does not expose response |
| CORS-05 | Safelisted `GET` request | No preflight needed when headers/values are valid |
| CORS-06 | `PUT` request | Browser sends `OPTIONS` first |
| CORS-07 | `Content-Type: application/json` | Typically triggers preflight |
| CORS-08 | Custom request header | Header must be allowed in ACA-Headers |
| CORS-09 | `OPTIONS` preflight returns 401 | Check auth middleware blocking preflight |
| CORS-10 | ACA-Methods missing `PUT` | Preflight fails; `PUT` is not sent |
| CORS-11 | ACA-Headers missing `X-Client-Tag` | Preflight fails |
| CORS-12 | `credentials: "include"` with ACAO wildcard | Browser blocks exposing response |
| CORS-13 | `credentials: "include"`, specific ACAO, and ACAC `true` | CORS can succeed if cookies/other policies permit |
| CORS-14 | Third-party cookies blocked by browser | `include` does not guarantee cookies are sent |
| CORS-15 | Custom response header not exposed | JavaScript header read returns `null` |
| CORS-16 | `no-cors` cross-origin | Opaque response; cannot read status/body |
| CORS-17 | `same-origin` mode calling cross-origin | Request blocked |
| CORS-18 | API redirects to another origin | Check CORS on redirect/final response |
| CORS-19 | `null` origin | Do not allow broadly; only handle if use case is evaluated |
| CORS-20 | Dynamic ACAO missing `Vary: Origin` | Check risk of cache serving wrong response across origins |
| CORS-21 | Simple request causing state change | CSRF defense still needed even if response is unreadable |
| CORS-22 | Cross-origin XHR with `withCredentials` | Server needs specific ACAO and ACAC `true` |

## 13. Common misconceptions

| Misconception | Correct understanding |
| --- | --- |
| Adding `mode: "cors"` grants cross-origin permission itself | The server must return matching CORS response headers |
| CORS blocks all requests from other websites | Simple requests can be sent; CORS primarily controls reading responses |
| CORS replaces CSRF protection | CSRF requires appropriate tokens/`Origin`/`SameSite`/Fetch Metadata |
| `no-cors` helps read CORS-blocked APIs | Responses are opaque; JavaScript cannot read them |
| Wildcard `Access-Control-Allow-Origin` is always safe | Do not use wildcards for credentialed responses |
| `credentials: "include"` guarantees cookies are sent | `SameSite` and third-party cookie policies still apply |
| Successful preflight means the user is allowed to edit data | The server must still authenticate and authorize the actual request |
| Adding ACAO only on `OPTIONS` is enough | Actual responses also need appropriate CORS headers |
| CORS only applies to Fetch | XMLHttpRequest is also subject to CORS |
| Switching from fetch to XHR fixes CORS | The browser enforces the same policy for both |
| CORS error means the server did not receive the request | Simple requests may already have been processed before the response was blocked |
| `Origin` is proof of authentication | `Origin` is only a policy signal; it does not replace authentication |
| A simple hostname regex can be used | Match origins exactly; do not allow lookalike domains |
| All response headers are readable from JS | Custom headers require `Access-Control-Expose-Headers` |

## 14. `mode: "cors"` implementation checklist

- [ ] Identify exact frontend and API origins (scheme, host, port).
- [ ] Use `mode: "cors"` for cross-origin requests needing to read responses.
- [ ] Do not use `no-cors` as a fix for CORS errors.
- [ ] Allow only origins in an exact allowlist.
- [ ] Return ACAO on both preflight and actual responses when required.
- [ ] Allow minimal methods/headers and handle `OPTIONS` before middleware requiring credentials.
- [ ] Do not use wildcard ACAO when credentials mode is `include`.
- [ ] Enable ACAC only when credentials are needed; verify cookie `SameSite`/third-party policies.
- [ ] Add `Vary: Origin` when ACAO depends on `Origin`.
- [ ] Expose only the response headers the client needs to read.
- [ ] Keep authentication, authorization, and CSRF defenses independent of CORS.
- [ ] Check redirects, CDNs, reverse proxies, and duplicate CORS headers.
- [ ] Use DevTools Network/Console to verify preflight and final responses.
- [ ] Test both Fetch and XMLHttpRequest on target browsers.

### Key Takeaway

**`mode: "cors"` allows Fetch to perform cross-origin requests under the CORS protocol; the server decides whether the browser exposes the response to the calling origin.** Safelisted requests can be sent directly, while requests requiring preflight must have their method and headers permitted by the server before the browser sends the actual request. Credentials require a specific origin and `Access-Control-Allow-Credentials: true`, and cookies remain subject to `SameSite` and privacy policies. CORS does not replace authentication, authorization, or CSRF defense. Use an exact origin allowlist, inspect both `OPTIONS` and the final response, and verify behavior with DevTools.
