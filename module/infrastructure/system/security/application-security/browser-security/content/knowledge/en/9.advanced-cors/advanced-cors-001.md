# Wildcard Origin in CORS: Scope, Limitations, and Safe Usage

## 1. What Problem Does a Wildcard Origin Solve?

A web application at `https://app.example.com` may need to read data from an API at another origin, such as `https://api.example.net`. Under the Same-Origin Policy (SOP), JavaScript is not permitted by default to read cross-origin responses. **Cross-Origin Resource Sharing (CORS)** allows the server to declare which origins the browser may grant permission to read a response.

For public resources, the server can return:

```http
Access-Control-Allow-Origin: *
```

The `*` token is called a **wildcard origin**: any origin can read the response using CORS provided the request does not use credentials mode. This is an appropriate choice for truly public data, such as images, fonts, metadata, or read-only APIs not tied to a login session.

However, the wildcard has an important limitation: if JavaScript makes a request with **credentials mode `include`**, the browser rejects a response containing `Access-Control-Allow-Origin: *`. The server must return a specific allowed origin and declare `Access-Control-Allow-Credentials: true`. You cannot combine a wildcard with credentialed CORS to simultaneously open access to every origin and allow reading login-session data.

In the `SECURITY_APPLICATION_SECURITY_BROWSER_SECURITY` module, this topic connects directly to SOP, CORS, cookies, and web application trust boundaries. The goal is not merely to make CORS errors disappear, but to choose the right policy for the data's level of publicity and verify actual browser behavior.

### Learning Outcomes

After this lesson, learners can:

1. Explain accurately what `Access-Control-Allow-Origin: *` means.
2. Distinguish non-credentialed requests from credentialed CORS requests, even when no cookie is actually sent.
3. Identify the limitations of wildcards in `Access-Control-Allow-Methods`, `Access-Control-Allow-Headers`, and `Access-Control-Expose-Headers`.
4. Design a specific origin allowlist for APIs that require cookies or user data.
5. Handle preflight, caching, and `Vary: Origin` properly.
6. Demonstrate that CORS does not replace authentication, authorization, or CSRF protection.

## 2. Where Does CORS Operate in the Request Flow?

When page A calls API B, the browser checks the CORS policy to decide whether A's JavaScript may read the response from B. Server B is where the response headers expressing permission are sent.

```mermaid
sequenceDiagram
    participant JS as JavaScript at app.example.com
    participant Browser as Browser
    participant API as api.example.net
    JS->>Browser: fetch(cross-origin URL)
    Browser->>API: HTTP request (depending on request type)
    API-->>Browser: Response + Access-Control-Allow-Origin
    Browser->>Browser: Check CORS
    alt Response satisfies CORS
        Browser-->>JS: Allow reading response
    else Response fails CORS
        Browser-->>JS: Block read access, fetch rejects
    end
```

Key distinctions:

- **Is the request sent?** Depends on request type, preflight, CSP, mixed content, browser policies, and other conditions.
- **Can JavaScript read the response?** Depends on CORS response headers and credentials mode.
- **Does the server perform the action?** Depends on request handling, authentication, authorization, CSRF, and server-side business logic.

CORS primarily controls **JavaScript's read access to the response in the browser**. It is not a firewall blocking every HTTP request and not an API authentication mechanism.

## 3. What Does Wildcard `Access-Control-Allow-Origin: *` Mean?

For a CORS request without credentials, the server can return:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Access-Control-Allow-Origin: *

{"status":"ok","catalogVersion":"2026.11"}
```

JavaScript from many different origins can read this response if the other CORS conditions are satisfied. The server does not need to know the list of consuming websites in advance.

### 3.1. Client-Side Example

```js
const response = await fetch("https://api.example.net/public/catalog");

if (!response.ok) {
  throw new Error("Failed to load catalog");
}

const catalog = await response.json();
console.log(catalog);
```

By default, Fetch uses credentials mode `same-origin`. For a cross-origin request like the example above, cookies, HTTP authentication, and related credentials are not sent under that default mode. If the API returns `Access-Control-Allow-Origin: *`, the browser can allow JavaScript to read the response.

### 3.2. Wildcard Is Not a List of Every Subdomain

Valid values for `Access-Control-Allow-Origin` are fundamentally:

- `*`: wildcard for requests without credentials.
- A specific serialized origin, for example `https://app.example.com`.
- `null`: a special value representing an opaque origin in certain contexts; risks must be considered, and it must not be used as a wildcard.

The following forms are **not wildcard patterns supported by CORS**:

```http
Access-Control-Allow-Origin: https://*.example.com
Access-Control-Allow-Origin: https://app.example.com, https://admin.example.com
```

You cannot list multiple origins in a single header value. If multiple frontends must be supported, the server must check the request's `Origin` against an allowlist and return **one specific accepted origin**.

### 3.3. When Is Wildcard an Appropriate Choice?

A wildcard can be appropriate when:

- The data is public and does not depend on user identity.
- The response does not need to be read in a request with credentials mode `include`.
- The API does not expose private data based on cookies or HTTP authentication.
- All data-modifying actions remain independently protected on the server.

Suitable examples typically include public catalogs, reference data, font files, or shared assets. "Publicly readable" must be an explicit product and security decision, not a quick fix for a CORS error.

## 4. Why Can't Wildcard Be Used with Credentials?

### 4.1. What Do Credentials Include?

In the Fetch/CORS context, credentials can include:

- Cookies matching the request URL and context.
- HTTP authentication entries.
- TLS client certificates per browser mechanisms.

Fetch has three credentials modes:

| Value | General Behavior |
| --- | --- |
| `omit` | Does not send credentials and does not use credentials in the response |
| `same-origin` | Only uses credentials for same-origin requests; this is Fetch's default |
| `include` | Allows using credentials even in cross-origin requests, subject to cookie and browser policies |

Example requesting cross-origin cookie transmission:

```js
const response = await fetch("https://api.example.net/me", {
  credentials: "include"
});
```

If the API returns:

```http
Access-Control-Allow-Origin: *
Access-Control-Allow-Credentials: true
```

the browser will **not allow JavaScript to read the response** because the request has credentials mode `include` while `Access-Control-Allow-Origin` is a wildcard. `Access-Control-Allow-Credentials: true` does not make the wildcard valid.

### 4.2. The Error Still Occurs Even If No Cookie Is Actually Sent

An easily misunderstood detail: the CORS decision is based on the **request's credentials mode**, not solely on whether the browser ultimately attaches a cookie.

For example, the client calls `fetch(..., { credentials: "include" })`, but the cookie is excluded due to `SameSite`, `Secure`, domain/path scope, or third-party cookie policy. The request still uses credentials mode `include`; a wildcard response still fails the credentialed CORS rule.

Therefore, do not assume "no Cookie in Network means wildcard will be valid." Check both the Fetch/XHR configuration and the response headers.

### 4.3. Proper Configuration for Credentialed CORS

If only a trusted frontend is allowed to read user data, the API returns the specific origin:

```http
Access-Control-Allow-Origin: https://app.example.com
Access-Control-Allow-Credentials: true
Vary: Origin
```

Client side:

```js
const response = await fetch("https://api.example.net/me", {
  credentials: "include"
});
```

Three conditions to remember:

1. `Access-Control-Allow-Origin` must match the specific allowed origin, not `*`.
2. `Access-Control-Allow-Credentials` must have the exact value `true` when reading a credentialed response is needed.
3. The cookie must still pass `SameSite`, `Secure`, domain/path, expiration, and the browser's privacy policies.

The `Access-Control-Allow-Credentials: true` header does not mean the browser automatically sends cookies; it only allows the browser to accept the CORS response when the request uses credentials and the remaining conditions are valid.

### 4.4. XMLHttpRequest Follows the Same Rules

```js
const xhr = new XMLHttpRequest();
xhr.open("GET", "https://api.example.net/me");
xhr.withCredentials = true;
xhr.onload = () => console.log(xhr.responseText);
xhr.onerror = () => console.error("CORS or network error");
xhr.send();
```

When `withCredentials = true` for a cross-origin request, the server must return a specific origin along with `Access-Control-Allow-Credentials: true`. Do not use a wildcard to grant read access to responses with credentials.

## 5. Wildcards in Other CORS Headers

Besides `Access-Control-Allow-Origin`, CORS has response headers for methods, request headers, and exposed response headers. The `*` token in these headers has its own rules; do not mechanically apply ACAO reasoning to them.

### 5.1. Access-Control-Allow-Methods

`Access-Control-Allow-Methods` indicates which HTTP methods are allowed in a preflight response:

```http
Access-Control-Allow-Methods: GET, POST, PATCH
```

In a non-credentialed request, the wildcard `*` can represent methods according to CORS rules. For requests with credentials mode `include`, the wildcard no longer means "any method"; specific methods must be declared:

```http
Access-Control-Allow-Methods: GET, POST, PATCH
```

Declare only the methods the API actually supports. CORS allows the browser to send requests according to policy, but the server must still reject invalid methods or actions.

### 5.2. Access-Control-Allow-Headers

`Access-Control-Allow-Headers` indicates which request headers are accepted after preflight:

```http
Access-Control-Allow-Headers: Content-Type, X-CSRF-Token
```

The wildcard `*` can represent request headers in a non-credentialed request, with a notable exception: **`Authorization` is a CORS non-wildcard request-header name** and must be listed explicitly. For requests with credentials mode `include`, list all required headers explicitly.

```http
Access-Control-Allow-Headers: Content-Type, Authorization, X-CSRF-Token
```

Do not open every custom header just to avoid configuration. Allowed headers can increase the likelihood of a frontend sending sensitive requests; the server must verify the data and execution permissions.

### 5.3. Access-Control-Expose-Headers

The browser only lets JavaScript read a default set of CORS-safelisted response headers. If reading custom headers is needed, the server declares:

```http
Access-Control-Expose-Headers: X-Request-Id, Content-Disposition
```

In a non-credentialed request, `*` can represent response headers per CORS rules. In a credentialed response, `*` is treated as a literal header name rather than a wildcard; list them explicitly:

```http
Access-Control-Expose-Headers: X-Request-Id, Content-Disposition
```

### 5.4. Summary Table of Wildcard Semantics

| Header | Non-credentialed Request | Credentials Mode `include` |
| --- | --- | --- |
| `Access-Control-Allow-Origin: *` | Allows any origin to read response if other CORS conditions pass | **Invalid**; must return specific origin |
| `Access-Control-Allow-Methods: *` | Method wildcard per CORS rules | Interpreted as literal method value; list specific methods |
| `Access-Control-Allow-Headers: *` | Header wildcard per CORS rules, except `Authorization` must be declared explicitly | Interpreted as literal header name; list specific headers |
| `Access-Control-Expose-Headers: *` | Response headers wildcard per CORS rules | Interpreted as literal header name; list specific headers |

When implementing an API with credentials, the least error-prone choice is **not to use wildcards for method/header/expose lists** and instead declare the required values explicitly.

## 6. Wildcard Origin Does Not Support Subdomain Patterns

Many development teams want to allow all subdomains:

```text
https://app.example.com
https://admin.example.com
https://preview.example.com
```

A configuration like the following does not mean a subdomain wildcard:

```http
Access-Control-Allow-Origin: https://*.example.com
```

Browsers do not interpret `*` inside an origin as a pattern. If a set of origins must be allowed, the server must validate the incoming origin against an allowlist and respond with **one exact origin**.

### 6.1. Static Origin Allowlist

```js
const allowedOrigins = new Set([
  "https://app.example.com",
  "https://admin.example.com"
]);

function getAllowedOrigin(requestOrigin) {
  if (!requestOrigin) return null;
  if (!allowedOrigins.has(requestOrigin)) return null;
  return requestOrigin;
}
```

Compare exact serialized origin strings. Do not use:

```js
// Wrong: attacker.example.com can contain the string example.com.
if (requestOrigin.includes("example.com")) {
  allow();
}

// Also dangerous if allowing every subdomain regardless of trust level.
if (requestOrigin.endsWith(".example.com")) {
  allow();
}
```

If dynamic subdomains are genuinely needed, clearly define DNS, protocol, port, and subdomain ownership boundaries; avoid allowing preview, user-generated, or untrusted third-party subdomains. Being same-site does not mean having the same trust level.

### 6.2. Do Not Blindly Reflect Origin

A common mistake is taking the request's `Origin` header and echoing it back verbatim:

```js
// UNSAFE: every origin is reflected.
res.setHeader("Access-Control-Allow-Origin", req.headers.origin);
res.setHeader("Access-Control-Allow-Credentials", "true");
```

If the browser sends a credentialed request from an attacker's website, that response can grant that website permission to read personal data. The attacker does not need to guess the victim's origin; the server automatically allows whichever origin sent the request.

The right way is to **check the allowlist before reflecting**:

```js
const allowedOrigins = new Set([
  "https://app.example.com",
  "https://admin.example.com"
]);

function applyCors(req, res) {
  const origin = req.headers.origin;
  if (!origin || !allowedOrigins.has(origin)) return false;

  res.setHeader("Access-Control-Allow-Origin", origin);
  res.setHeader("Access-Control-Allow-Credentials", "true");
  res.setHeader("Vary", "Origin");
  return true;
}
```

This snippet illustrates allowlist logic. In a real application, ensure `Vary` is **appended** to existing values rather than overwriting other `Vary` values; also apply headers to both success responses and error responses that the frontend needs to read.

## 7. `null` Origin: Not a Safe Way to Grant Access

Some browser contexts can send:

```http
Origin: null
```

Examples can involve opaque origins such as a sandboxed document missing `allow-same-origin`, a `data:` document, or certain file contexts. If the server returns:

```http
Access-Control-Allow-Origin: null
Access-Control-Allow-Credentials: true
```

then certain opaque-origin documents could be granted permission to read credentialed responses if other conditions pass. Do not allow `null` simply because a CORS error appeared in an iframe or local environment.

**Principle:** reject `Origin: null` unless there is a specific business requirement, a clear threat model, and additional controls. For user data or login-session APIs, never include `null` in the allowlist by default.

## 8. Preflight and Wildcard

### 8.1. When Does the Browser Send a Preflight?

Some cross-origin requests are sent directly without preflight if they meet CORS-safelisted conditions—for instance, certain `GET`, `HEAD`, `POST` requests with a restricted set of headers and content types.

A request typically requires a preflight when using:

- A non-safelisted method, such as `PATCH`, `PUT`, `DELETE`.
- Custom headers like `X-CSRF-Token`.
- `Content-Type: application/json` (not a safelisted content type).
- Other request conditions that disqualify it from being a CORS-safelisted request.

Example:

```js
fetch("https://api.example.net/profile", {
  method: "PATCH",
  headers: {
    "Content-Type": "application/json",
    "X-CSRF-Token": token
  },
  credentials: "include",
  body: JSON.stringify({ displayName: "An" })
});
```

The browser will send an `OPTIONS` preflight before the main request if needed.

### 8.2. Example Preflight with Credentials

A preflight request typically looks like:

```http
OPTIONS /profile HTTP/1.1
Host: api.example.net
Origin: https://app.example.com
Access-Control-Request-Method: PATCH
Access-Control-Request-Headers: content-type, x-csrf-token
```

The preflight does not carry the main request's credentials. The server can return:

```http
HTTP/1.1 204 No Content
Access-Control-Allow-Origin: https://app.example.com
Access-Control-Allow-Credentials: true
Access-Control-Allow-Methods: PATCH
Access-Control-Allow-Headers: Content-Type, X-CSRF-Token
Access-Control-Max-Age: 600
Vary: Origin
```

The browser only proceeds to send the main request if the preflight satisfies the policy. When the main request uses credentials, the main response must also return the specific origin and `Access-Control-Allow-Credentials: true` so JavaScript can read the response.

The server usually needs to handle OPTIONS preflight **before middleware requiring a login session**, because preflight does not carry the main request's session cookie. This does not mean the data endpoint is publicly open: the main request must still perform authentication, authorization, and CSRF checks as usual.

### 8.3. Wildcards in Preflight

For non-credentialed requests, the browser may apply wildcards for the appropriate fields:

```http
Access-Control-Allow-Origin: *
Access-Control-Allow-Methods: *
Access-Control-Allow-Headers: *
```

However, `Authorization` still must be declared explicitly in `Access-Control-Allow-Headers`. When a request uses credentials mode `include`, do not rely on wildcards for origin, methods, or headers; return the specific origin and values.

## 9. Cache, Vary, and the Risk of Leaking Responses Between Origins

If a server always returns the same header:

```http
Access-Control-Allow-Origin: https://app.example.com
```

then the response does not vary with the `Origin` header, and `Vary: Origin` is usually not needed solely for CORS.

Conversely, if the server selects an allowed origin from an allowlist and echoes that origin back, the response **varies by the `Origin` request header**. When an intermediate cache is present, it needs:

```http
Access-Control-Allow-Origin: https://app.example.com
Vary: Origin
```

If `Vary: Origin` is missing, a cache/CDN may store a response with ACAO set for one origin and serve it to a request from another origin. Cache behavior does not necessarily make a browser accept an unauthorized origin, but it can cause read-permission errors, response leakage, or break cache isolation assumptions depending on the design.

When preflight responses are cached at the HTTP layer, if the response headers vary by `Origin`, `Access-Control-Request-Method`, or `Access-Control-Request-Headers`, configure the cache key/`Vary` accordingly. `Access-Control-Max-Age` controls how long the browser keeps the preflight result in its CORS-preflight cache; browsers may enforce their own upper limits.

**Do not confuse the two cache types:**

- `Access-Control-Max-Age`: caches the preflight decision in the browser.
- HTTP cache/CDN: caches responses by cache key and `Vary` headers.

### 9.1. Dynamic Allowlist and Preflight Middleware Example

```js
const allowedOrigins = new Set([
  "https://app.example.com",
  "https://admin.example.com"
]);

const allowedMethods = new Set(["GET", "POST", "PATCH"]);
const allowedHeaders = new Set([
  "content-type",
  "authorization",
  "x-csrf-token"
]);

function appendVary(res, value) {
  const current = res.getHeader("Vary");
  const values = new Set(
    String(current || "")
      .split(",")
      .map(item => item.trim())
      .filter(Boolean)
  );
  values.add(value);
  res.setHeader("Vary", [...values].join(", "));
}

function corsMiddleware(req, res, next) {
  const origin = req.headers.origin;
  const allowed = typeof origin === "string" &&
    allowedOrigins.has(origin);

  // Only add CORS headers for approved origins.
  if (allowed) {
    res.setHeader("Access-Control-Allow-Origin", origin);
    res.setHeader("Access-Control-Allow-Credentials", "true");
    appendVary(res, "Origin");
  }

  if (req.method === "OPTIONS" &&
      req.headers["access-control-request-method"]) {
    if (!allowed) {
      res.writeHead(403);
      res.end();
      return;
    }

    const requestedMethod =
      req.headers["access-control-request-method"].toUpperCase();
    const requestedHeaders = String(
      req.headers["access-control-request-headers"] || ""
    )
      .split(",")
      .map(header => header.trim().toLowerCase())
      .filter(Boolean);

    if (!allowedMethods.has(requestedMethod) ||
        requestedHeaders.some(header => !allowedHeaders.has(header))) {
      res.writeHead(403);
      res.end();
      return;
    }

    res.setHeader(
      "Access-Control-Allow-Methods",
      [...allowedMethods].join(", ")
    );
    res.setHeader(
      "Access-Control-Allow-Headers",
      [...allowedHeaders].join(", ")
    );
    res.setHeader("Access-Control-Max-Age", "600");
    appendVary(res, "Access-Control-Request-Method");
    appendVary(res, "Access-Control-Request-Headers");
    res.writeHead(204);
    res.end();
    return;
  }

  next();
}
```

This is an example illustrating logic, not a complete production-ready middleware for every framework. In a real application:

- Attach the middleware before routes so 401/403/404 error responses also include CORS headers when the origin is valid and the frontend needs to read errors.
- Do not bypass authentication, authorization, or CSRF checks on routes that perform actions.
- If the `Vary` header already has multiple values, preserve them when adding `Origin`.
- Validate the requested method/headers; do not return an overly broad allowlist simply because a preflight arrived.
- Check how your framework handles OPTIONS, duplicate headers, and caching.

## 10. CORS Is Not Authentication, Authorization, or CSRF Protection

This is the most important boundary of the lesson.

### 10.1. CORS Only Applies Inside the Browser

A program outside a browser can send an HTTP request and read the response directly:

```bash
curl -i https://api.example.net/private/profile \
  -H "Origin: https://attacker.test"
```

`curl` does not enforce SOP/CORS like a browser. The server still receives the request and returns a response to the client. The `Origin` header sent by an HTTP client is not proof of identity; non-browser clients can spoof this header.

Therefore, **CORS does not protect an API from curl, server-side scripts, mobile apps, or other HTTP clients**. APIs must have independent authentication and authorization.

### 10.2. CORS Does Not Prevent Simple Requests from Being Sent

A form on another website can send cross-origin requests in forms allowed by the browser without needing to read the response. If an endpoint relies on session cookies and performs state changes, the request can still affect the user's account if the server lacks CSRF protection.

Risk scenario:

1. The user logs into `https://bank.example`.
2. The user visits `https://attacker.test`.
3. The malicious page submits a form POST to the bank endpoint.
4. The browser decides whether cookies are sent according to SameSite and other policies.
5. If the server relies solely on cookies without verifying a CSRF token/request source, the action can be executed.

The fact that the malicious page's JavaScript cannot read the bank's response **does not undo the action that already occurred**.

### 10.3. Layers of Protection That Must Work Together

| Mechanism | Responsibility |
| --- | --- |
| CORS allowlist | Restricts which origins the browser allows to read responses |
| Authentication | Identifies who the user or client is |
| Authorization | Checks whether the principal has permission to act on the resource |
| CSRF token | Verifies valid intent for operations relying on automatically sent credentials |
| `SameSite` cookie | Restricts cookies in certain cross-site contexts |
| Origin / Fetch Metadata validation | Helps the server identify browser request context |
| Input validation | Validates input data against business rules |

In particular, never substitute CORS for a CSRF token just because the API only allows the official frontend to read responses. Likewise, never treat an `Origin` allowlist as authentication for non-browser requests.

## 11. Common Wildcard Configuration Mistakes

| Configuration / Mistake | Consequence | Fix |
| --- | --- | --- |
| `ACAO: *` with request credentials mode `include` | Browser blocks response read access | Return specific origin and `ACAC: true` |
| Reflecting any `Origin` value | Any website can be granted read access to session data if other conditions hold | Check exact allowlist before reflecting |
| `ACAO: https://*.example.com` | Browser does not understand subdomain wildcard patterns | Use a dynamic allowlist and return one specific origin |
| Returning multiple origins in one ACAO | Invalid CORS response | Return only one origin, or `*` when appropriate |
| Allowing `Origin: null` indiscriminately | Opaque-origin documents may be granted read access to responses | Reject by default; only enable with a clear threat model |
| Using `Access-Control-Allow-Headers: *` when `Authorization` is needed | Preflight may fail | List `Authorization` explicitly |
| Using wildcard methods/headers/expose in credentialed requests | Wildcard does not act as a wildcard in those headers | Declare specific values |
| Dynamic ACAO missing `Vary: Origin` | Cache may serve the wrong variant response | Add `Vary: Origin` and configure cache keys |
| Adding CORS headers only to 200 responses | Frontend cannot read 401/403/500 errors | Apply policy consistently to applicable responses |
| Skipping auth middleware for all OPTIONS and assuming the API is safe | Main requests can still reach sensitive routes | Handle preflight separately; authenticate actual requests |
| Assuming CORS prevents CSRF | Forms/simple requests can still be sent | Use CSRF tokens and server-side checks |

## 12. Hands-On: Comparing Wildcard and Credentialed CORS

Create two local origins with Node.js: frontend at `http://localhost:3000`, API at `http://localhost:4000`. Use dummy data, never real accounts or real cookies.

### 12.1. API with Two Endpoints

Create `cors-wildcard-lab.js` in a test directory:

```js
const http = require("node:http");

const frontendOrigin = "http://localhost:3000";

http.createServer((req, res) => {
  if (req.url === "/public") {
    res.writeHead(200, {
      "Content-Type": "application/json",
      "Access-Control-Allow-Origin": "*"
    });
    res.end(JSON.stringify({ kind: "public", value: 42 }));
    return;
  }

  if (req.url === "/private") {
    res.writeHead(200, {
      "Content-Type": "application/json",
      "Access-Control-Allow-Origin": frontendOrigin,
      "Access-Control-Allow-Credentials": "true",
      "Vary": "Origin"
    });
    res.end(JSON.stringify({
      kind: "credentialed",
      cookieSeen: Boolean(req.headers.cookie)
    }));
    return;
  }

  if (req.method === "OPTIONS" && req.url === "/update") {
    res.writeHead(204, {
      "Access-Control-Allow-Origin": frontendOrigin,
      "Access-Control-Allow-Credentials": "true",
      "Access-Control-Allow-Methods": "PATCH",
      "Access-Control-Allow-Headers": "Content-Type, X-CSRF-Token",
      "Access-Control-Max-Age": "300",
      "Vary": "Origin"
    });
    res.end();
    return;
  }

  if (req.url === "/update" && req.method === "PATCH") {
    res.writeHead(200, {
      "Content-Type": "application/json",
      "Access-Control-Allow-Origin": frontendOrigin,
      "Access-Control-Allow-Credentials": "true",
      "Vary": "Origin"
    });
    res.end(JSON.stringify({ updated: true }));
    return;
  }

  res.writeHead(404);
  res.end();
}).listen(4000, "localhost", () => {
  console.log("API lab: http://localhost:4000");
});

http.createServer((_req, res) => {
  res.writeHead(200, { "Content-Type": "text/html; charset=utf-8" });
  res.end(`<!doctype html>
<meta charset="utf-8">
<title>CORS wildcard lab</title>
<h1>CORS wildcard lab</h1>
<button id="public">Read public wildcard</button>
<button id="private">Read private exact origin</button>
<button id="bad">Test private with wildcard</button>
<button id="patch">Test preflight PATCH</button>
<pre id="result"></pre>
<script>
const result = document.querySelector("#result");
async function run(label, url, options = {}) {
  try {
    const response = await fetch(url, options);
    result.textContent += label + ": " +
      JSON.stringify(await response.json()) + "\\n";
  } catch (error) {
    result.textContent += label + ": " + error.name + "\\n";
  }
}

document.querySelector("#public").onclick = () =>
  run("public", "http://localhost:4000/public");

document.querySelector("#private").onclick = () =>
  run("private", "http://localhost:4000/private", {
    credentials: "include"
  });

document.querySelector("#bad").onclick = () =>
  run("wildcard + include", "http://localhost:4000/private", {
    credentials: "include"
  });

document.querySelector("#patch").onclick = () =>
  run("PATCH", "http://localhost:4000/update", {
    method: "PATCH",
    credentials: "include",
    headers: {
      "Content-Type": "application/json",
      "X-CSRF-Token": "demo-token"
    },
    body: JSON.stringify({ value: 1 })
  });
</script>`);
}).listen(3000, "localhost", () => {
  console.log("Frontend lab: http://localhost:3000");
});
```

Run:

```bash
node cors-wildcard-lab.js
```

Open `http://localhost:3000`, open DevTools → Network and Console. The `/public` endpoint uses a wildcard and requires no credentials; `/private` returns a specific origin with `Access-Control-Allow-Credentials: true`; `/update` demonstrates preflight.

**Note on the "wildcard + include" button:** to observe the exact error, temporarily change the `/private` response in the server to `Access-Control-Allow-Origin: *`, keep `credentials: "include"` on the client, and reload the page. The browser will block the response. After the test, restore the specific origin. No actual cookie is needed in the request for the credential mode rule to apply.

### 12.2. Expected Result Matrix

| Test | Request/response | JavaScript Result |
| --- | --- | --- |
| `GET /public`, default | ACAO `*`, no credentials | Reads JSON successfully |
| `GET /private`, `credentials: include`, specific ACAO + ACAC true | Valid credentialed CORS | Reads JSON successfully |
| `GET /private`, `credentials: include`, ACAO `*` | Violates credentialed CORS rule | `fetch` rejects, response unreadable |
| `PATCH /update` with JSON and custom header | OPTIONS preflight first, then PATCH if preflight valid | Reads JSON if main response also has matching CORS headers |
| `PATCH /update` when removing allowed header `X-CSRF-Token` from preflight response | Preflight fails | Browser does not send the main PATCH request |

Do not just look at status 200 in Network. Determine which requests were sent, which responses the browser received, and whether JavaScript was allowed to read the response.

## 13. Wildcard CORS Design Checklist

Before enabling a wildcard:

- [ ] Is the data truly public to every website?
- [ ] Does the API rely on cookies, HTTP authentication, or TLS client certificates?
- [ ] Does the client use `credentials: "include"` or `withCredentials = true`?
- [ ] Does the endpoint perform state changes?
- [ ] Does the API have independent authentication and authorization?
- [ ] Are there custom methods/headers requiring preflight?
- [ ] Do custom response headers need to be exposed?
- [ ] Is there a cache/CDN and does the response vary by `Origin`?
- [ ] Are there `null` origins, preview subdomains, or third-party-managed subdomains?
- [ ] Have error responses and redirects been tested?

Selection rules:

| Requirement | Recommended Configuration |
| --- | --- |
| Public data, no credentials | `Access-Control-Allow-Origin: *` |
| API using session cookies, only approved frontends | Specific origin from allowlist + `Access-Control-Allow-Credentials: true` |
| Multiple trusted frontends | Exact allowlist; return one matching origin per response; `Vary: Origin` |
| All subdomains | Do not use `https://*.example.com` pattern; define clear trust list/conditions |
| Opaque origin / `Origin: null` | Reject by default unless a specific evaluated need exists |

### Key Takeaways

**`Access-Control-Allow-Origin: *` is only suitable for allowing any origin to read non-credentialed CORS responses.** When a request has credentials mode `include`, the server must return a specific allowed origin and `Access-Control-Allow-Credentials: true`. Wildcards in methods, request headers, and exposed headers also have their own rules; for credentialed requests, declare them explicitly. Dynamic origins must rely on an allowlist, and caches must reflect `Origin` using appropriate `Vary` headers. CORS remains solely about response read access in the browser: authentication, authorization, and CSRF are always the server's separate responsibilities.
