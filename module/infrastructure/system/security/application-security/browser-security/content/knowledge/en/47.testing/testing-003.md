# CORS test

## Learning objectives

After this lesson, you can:

- Distinguish origin from site and determine accurately when two URLs are cross-origin.
- Design a reproducible CORS test using two local origins.
- Inspect simple requests, preflight requests, and responses in DevTools.
- Read and evaluate `Access-Control-Allow-Origin`, `Access-Control-Allow-Methods`, `Access-Control-Allow-Headers`, `Access-Control-Allow-Credentials`, and `Access-Control-Expose-Headers`.
- Test credentialed requests, `SameSite` cookies, and wildcard limitations.
- Separate browser CORS errors from HTTP errors, network errors, authentication, and server-side authorization.
- Write a test matrix to verify CORS configuration before deployment.

## 1. What does a CORS test verify?

Cross-Origin Resource Sharing (CORS) is a mechanism where servers use response headers to tell the browser whether JavaScript from a given origin is allowed to read the response of a cross-origin request. CORS is enforced by the browser based on HTTP and Fetch specifications; servers must return headers matching the application's intended access policy.

A CORS test checks three things simultaneously:

1. **Which request does the browser send?** Is the request a simple request or does it require an `OPTIONS` preflight? Are credentials sent?
2. **Which headers does the server return?** Are origin, method, request headers, and credentials allowed accurately?
3. **What does JavaScript receive?** Does the browser allow reading the response or block it via CORS checks?

CORS is not an authentication or business-authorization mechanism. A response with a valid `Access-Control-Allow-Origin` only permits JavaScript in the specified origin to read the response under CORS policy. The server must still authenticate users, check per-resource permissions, and validate input data.

CORS also does not prevent every cross-origin request from being sent. Certain simple requests can reach the server even when JavaScript cannot read the response. For requests requiring preflight, the browser sends `OPTIONS` first and only sends the actual request if preflight succeeds. This difference is critical when evaluating CSRF.

## 2. Preparing the test environment

### 2.1. How is origin defined?

An origin consists of three components:

- Scheme: protocol such as `http` or `https`.
- Host: domain name or IP address.
- Port: connection port.

Two URLs have different origins if at least one of these three components differs.

| URL A | URL B | Result |
|---|---|---|
| `http://app.example.test` | `http://api.example.test` | Different host, cross-origin |
| `https://app.example.test` | `http://app.example.test` | Different scheme, cross-origin |
| `https://app.example.test` | `https://app.example.test:8443` | Different port, cross-origin |
| `http://127.0.0.1:5500` | `http://127.0.0.1:8000` | Different port, cross-origin |
| `https://app.example.test/path-a` | `https://app.example.test/path-b` | Same origin |
| `https://app.example.test:443` | `https://app.example.test` | Same origin by default port |

Paths and query strings do not participate in determining origin. Default ports are normalized by scheme. Note that the concept of *site* used in some cookie rules, such as `SameSite`, differs from *origin*: two different ports can be two origins while still belonging to the same schemeful site because ports do not enter site comparison.

In this lab, we use three loopback addresses:

| Component | Address | Role |
|---|---|---|
| Allowed page | `http://127.0.0.1:5500` | Origin making valid API calls |
| Denied page | `http://127.0.0.1:5501` | Origin used to verify allowlist |
| Test API | `http://127.0.0.1:8000` | Server returning CORS responses |

Three different ports create three distinct origins. All services listen only on loopback `127.0.0.1`, never exposed to the LAN or Internet.

### 2.2. Required tools

- A supported version of Node.js, using the built-in `http` module without installing packages.
- A modern browser such as Chrome, Edge, or Firefox.
- DevTools with the Console and Network tabs.
- Terminal to run the server and send header-check requests with `curl.exe`.

Never use real accounts, real tokens, real cookies, or personal data in the lab. This environment is solely for local machine testing.

## 3. Setting up two origins and a test API

Create `cors-lab.js` in a temporary directory. The example below serves two identical pages on ports 5500 and 5501, alongside an API on port 8000. The API allows only origin 5500 to read responses via CORS.

~~~javascript
const http = require("node:http");

const HOST = "127.0.0.1";
const ALLOWED_ORIGIN = "http://127.0.0.1:5500";

function sendJson(res, status, data) {
  res.writeHead(status, {
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store"
  });
  res.end(JSON.stringify(data));
}

function setCors(res, origin, credentials = false) {
  res.setHeader("Vary", "Origin");

  if (origin === ALLOWED_ORIGIN) {
    res.setHeader("Access-Control-Allow-Origin", origin);

    if (credentials) {
      res.setHeader("Access-Control-Allow-Credentials", "true");
    }
  }
}

function readBody(req, limit = 4096) {
  return new Promise((resolve, reject) => {
    let body = "";
    let tooLarge = false;

    req.on("data", (chunk) => {
      if (tooLarge) {
        return;
      }

      body += chunk;
      tooLarge = Buffer.byteLength(body, "utf8") > limit;
    });

    req.on("end", () => {
      if (tooLarge) {
        reject(new Error("Request body too large"));
      } else {
        resolve(body);
      }
    });
    req.on("error", reject);
  });
}

const page = [
  "<!doctype html>",
  "<html lang='vi'>",
  "<meta charset='utf-8'>",
  "<meta name='viewport' content='width=device-width, initial-scale=1'>",
  "<title>CORS test</title>",
  "<body>",
  "<h1>CORS test</h1>",
  "<p>Current origin: <strong id='origin'></strong></p>",
  "<button id='public'>GET public wildcard</button>",
  "<button id='simple'>GET allowlist</button>",
  "<button id='simple-post'>POST text/plain</button>",
  "<button id='preflight'>POST JSON + custom header</button>",
  "<button id='set-cookie'>Set cookie</button>",
  "<button id='whoami'>Check cookie</button>",
  "<button id='wildcard-credentials'>Wildcard + credentials</button>",
  "<pre id='output'>No test run yet.</pre>",
  "<script>",
  "const API = 'http://127.0.0.1:8000';",
  "const output = document.querySelector('#output');",
  "document.querySelector('#origin').textContent = location.origin;",
  "async function run(label, action) {",
  "  output.textContent = label + ': running...';",
  "  try {",
  "    const result = await action();",
  "    output.textContent = label + ': ' + JSON.stringify(result, null, 2);",
  "  } catch (error) {",
  "    output.textContent = label + ': ' + error.name + ': ' + error.message;",
  "  }",
  "}",
  "document.querySelector('#public').addEventListener('click', () => run('public', async () => {",
  "  const response = await fetch(API + '/public');",
  "  return { status: response.status, body: await response.json() };",
  "}));",
  "document.querySelector('#simple').addEventListener('click', () => run('simple', async () => {",
  "  const response = await fetch(API + '/simple');",
  "  return { status: response.status, trace: response.headers.get('X-Trace-Id'), body: await response.json() };",
  "}));",
  "document.querySelector('#simple-post').addEventListener('click', () => run('simple POST', async () => {",
  "  const response = await fetch(API + '/simple-post', {",
  "    method: 'POST',",
  "    headers: { 'Content-Type': 'text/plain' },",
  "    body: 'hello from a CORS simple request'",
  "  });",
  "  return { status: response.status, body: await response.json() };",
  "}));",
  "document.querySelector('#preflight').addEventListener('click', () => run('preflight POST', async () => {",
  "  const response = await fetch(API + '/update', {",
  "    method: 'POST',",
  "    headers: {",
  "      'Content-Type': 'application/json',",
  "      'X-Demo-Key': 'lab-only'",
  "    },",
  "    body: JSON.stringify({ message: 'hello' })",
  "  });",
  "  return { status: response.status, body: await response.json() };",
  "}));",
  "document.querySelector('#set-cookie').addEventListener('click', () => run('set cookie', async () => {",
  "  const response = await fetch(API + '/set-cookie', { credentials: 'include' });",
  "  return { status: response.status, body: await response.json() };",
  "}));",
  "document.querySelector('#whoami').addEventListener('click', () => run('whoami', async () => {",
  "  const response = await fetch(API + '/whoami', { credentials: 'include' });",
  "  return { status: response.status, body: await response.json() };",
  "}));",
  "document.querySelector('#wildcard-credentials').addEventListener('click', () => run('wildcard credentials', async () => {",
  "  const response = await fetch(API + '/wildcard-credentials', { credentials: 'include' });",
  "  return { status: response.status, body: await response.json() };",
  "}));",
  "</script>",
  "</body>",
  "</html>"
].join("");

function startPageServer(port) {
  const server = http.createServer((req, res) => {
    if (req.url !== "/") {
      res.writeHead(404);
      res.end("Not found");
      return;
    }

    res.writeHead(200, {
      "Content-Type": "text/html; charset=utf-8",
      "Cache-Control": "no-store"
    });
    res.end(page);
  });

  server.listen(port, HOST, () => {
    console.log("Page: http://" + HOST + ":" + port);
  });
}

const allowedMethods = new Set(["GET", "POST"]);
const allowedHeaders = new Set(["content-type", "x-demo-key"]);

const api = http.createServer(async (req, res) => {
  const origin = req.headers.origin;

  if (req.method === "OPTIONS") {
    const requestedMethod = req.headers["access-control-request-method"];
    const requestedHeaders = (req.headers["access-control-request-headers"] || "")
      .split(",")
      .map((value) => value.trim().toLowerCase())
      .filter(Boolean);

    const methodAllowed = allowedMethods.has(requestedMethod);
    const headersAllowed = requestedHeaders.every((name) => allowedHeaders.has(name));

    if (origin !== ALLOWED_ORIGIN || !methodAllowed || !headersAllowed) {
      res.writeHead(403, { "Cache-Control": "no-store" });
      res.end();
      return;
    }

    res.writeHead(204, {
      "Access-Control-Allow-Origin": origin,
      "Access-Control-Allow-Credentials": "true",
      "Access-Control-Allow-Methods": "GET, POST",
      "Access-Control-Allow-Headers": "Content-Type, X-Demo-Key",
      "Access-Control-Max-Age": "60",
      "Vary": "Origin, Access-Control-Request-Method, Access-Control-Request-Headers"
    });
    res.end();
    return;
  }

  if (req.url === "/public" && req.method === "GET") {
    res.setHeader("Access-Control-Allow-Origin", "*");
    sendJson(res, 200, { message: "Public response; no credentials" });
    return;
  }

  if (req.url === "/wildcard-credentials" && req.method === "GET") {
    res.setHeader("Access-Control-Allow-Origin", "*");
    res.setHeader("Access-Control-Allow-Credentials", "true");
    sendJson(res, 200, { message: "This combination is rejected by credentialed CORS" });
    return;
  }

  if (req.url === "/simple" && req.method === "GET") {
    setCors(res, origin);
    res.setHeader("Access-Control-Expose-Headers", "X-Trace-Id");
    res.setHeader("X-Trace-Id", "cors-lab-001");
    sendJson(res, 200, { message: "Allowlisted simple GET" });
    return;
  }

  if (req.url === "/simple-post" && req.method === "POST") {
    setCors(res, origin);
    try {
      const body = await readBody(req);
      sendJson(res, 200, { receivedLength: body.length });
    } catch (error) {
      sendJson(res, 413, { error: error.message });
    }
    return;
  }

  if (req.url === "/update" && req.method === "POST") {
    setCors(res, origin);
    try {
      const body = await readBody(req);
      sendJson(res, 200, { receivedLength: body.length, updated: true });
    } catch (error) {
      sendJson(res, 413, { error: error.message });
    }
    return;
  }

  if (req.url === "/set-cookie" && req.method === "GET") {
    setCors(res, origin, true);
    res.setHeader(
      "Set-Cookie",
      "lab_session=demo123; HttpOnly; SameSite=Lax; Path=/; Max-Age=600"
    );
    sendJson(res, 200, { cookieSet: true });
    return;
  }

  if (req.url === "/whoami" && req.method === "GET") {
    setCors(res, origin, true);
    const cookie = req.headers.cookie || "";
    const received = /(?:^|;\s*)lab_session=demo123(?:;|$)/.test(cookie);
    sendJson(res, 200, { cookieReceived: received });
    return;
  }

  sendJson(res, 404, { error: "Not found" });
});

startPageServer(5500);
startPageServer(5501);

api.listen(8000, HOST, () => {
  console.log("API: http://" + HOST + ":8000");
});
~~~

Start it in a terminal inside the directory containing the file:

~~~powershell
node .\cors-lab.js
~~~

Open the allowed page:

~~~text
http://127.0.0.1:5500/
~~~

Also open the page used to test a denied origin:

~~~text
http://127.0.0.1:5501/
~~~

Both pages share the same UI, yet the API only allows origin port 5500. To stop the servers, return to the terminal and press Ctrl+C.

The lab code listens only on loopback, uses illustrative data, and performs no sensitive operations. Do not deploy this code as a public server.

## 4. Testing simple requests

### 4.1. What is a simple request?

A CORS-safelisted request can be sent without a preflight if it satisfies Fetch's conditions. Common conditions:

- Method is `GET`, `HEAD`, or `POST`.
- Request headers are in the safelisted header list and values meet their respective limits. Common names include `Accept`, `Accept-Language`, `Content-Language`, `Content-Type`, and `Range`; `Range` is only safelisted in the single byte range format allowed by Fetch.
- If `Content-Type` is present, its media type belongs to `application/x-www-form-urlencoded`, `multipart/form-data`, or `text/plain`, and does not violate additional Fetch conditions.
- The request does not contain non-safelisted headers such as `Authorization` or `X-Demo-Key`.

Not every `POST` is a simple request. A `POST` with `Content-Type` `application/json` typically requires preflight; a `POST` with custom headers also requires preflight.

### 4.2. Trying GET from an allowed origin

Open the page on port 5500, open DevTools, select Network, and click **GET allowlist**.

Expected results:

1. The browser sends `GET` to `http://127.0.0.1:8000/simple`.
2. The request includes header `Origin: http://127.0.0.1:5500`.
3. No `OPTIONS` preflight precedes this request.
4. The response contains `Access-Control-Allow-Origin: http://127.0.0.1:5500`.
5. JavaScript reads the JSON and the `X-Trace-Id` header because the response declares `Access-Control-Expose-Headers`.

In Network, inspect Request Headers and Response Headers. Open Console to see errors if `fetch` rejects.

### 4.3. Testing wildcard for public resources

Click **GET public wildcard**. The API returns:

~~~http
Access-Control-Allow-Origin: *
Content-Type: application/json; charset=utf-8
~~~

Both origins 5500 and 5501 can read this response because the public endpoint does not use credentials. This is appropriate for genuinely public resources that do not depend on cookies or user credentials.

Do not use wildcards for personal data, per-account data, or credentialed responses. A wildcard does not prove the caller is an authorized user and does not replace authorization.

Click **Wildcard + credentials** to test the invalid case. The endpoint intentionally returns both `Access-Control-Allow-Origin: *` and `Access-Control-Allow-Credentials: true`; because `fetch` uses `credentials: include`, the browser refuses to let JavaScript read the response. This is a negative test to observe errors in Console and Network.

### 4.4. Trying POST without preflight

From page 5500, click **POST text/plain**. The request uses `POST` and `Content-Type` `text/plain`, without custom headers. The browser can send the request directly without sending `OPTIONS`.

In Network, check:

- Only the `POST` request to `/simple-post` occurs.
- Request `Content-Type` is `text/plain`.
- The response has `Access-Control-Allow-Origin` matching the origin.
- JavaScript reads the JSON response.

Point to note: the request already reached the server before the browser decided whether JavaScript could read the response. This is why a website may still need CSRF protection even with strict CORS configuration.

## 5. Testing preflight requests

### 5.1. When does the browser send OPTIONS?

The browser sends a preflight when a request does not meet CORS-safelisted criteria. Common reasons:

- Using methods such as `PUT`, `PATCH`, or `DELETE`.
- Using `Content-Type` `application/json`.
- Sending custom headers such as `X-Demo-Key`.
- Sending `Authorization`.
- Using other request headers or properties that take the request outside the safelisted set.

A preflight is a browser-generated `OPTIONS` request. It describes the origin, intended method, and list of request headers the actual request wants to use.

Example preflight request corresponding to the **POST JSON** button:

~~~http
OPTIONS /update HTTP/1.1
Host: 127.0.0.1:8000
Origin: http://127.0.0.1:5500
Access-Control-Request-Method: POST
Access-Control-Request-Headers: content-type,x-demo-key
~~~

The server must respond permitting the exact origin, method, and requested headers. For the lab, a valid response looks like:

~~~http
HTTP/1.1 204 No Content
Access-Control-Allow-Origin: http://127.0.0.1:5500
Access-Control-Allow-Credentials: true
Access-Control-Allow-Methods: GET, POST
Access-Control-Allow-Headers: Content-Type, X-Demo-Key
Access-Control-Max-Age: 60
Vary: Origin, Access-Control-Request-Method, Access-Control-Request-Headers
~~~

Only after preflight succeeds does the browser send the actual `POST`. `OPTIONS` requests do not carry cookies or HTTP credentials of the actual request. When the actual request uses credentials, the preflight response must permit credentials via `Access-Control-Allow-Credentials: true` for the browser to accept that flow.

### 5.2. Trying POST JSON and custom header

From page 5500, click **POST JSON + custom header**.

In Network, filter by `update` or `OPTIONS`. You should see two requests:

1. `OPTIONS /update`: preflight.
2. `POST /update`: actual request after preflight is accepted.

Check the fields:

| Field | Expected value |
|---|---|
| `Origin` | `http://127.0.0.1:5500` |
| `Access-Control-Request-Method` | `POST` |
| `Access-Control-Request-Headers` | `content-type,x-demo-key` |
| `Access-Control-Allow-Origin` | `http://127.0.0.1:5500` |
| `Access-Control-Allow-Methods` | Includes `POST` |
| `Access-Control-Allow-Headers` | Includes `Content-Type` and `X-Demo-Key` |

Header name casing is case-insensitive during matching. The header list in the request may be normalized to lowercase by the browser.

### 5.3. Testing an origin outside the allowlist

Open `http://127.0.0.1:5501/` and click **GET allowlist**.

Expected results:

- The server receives `GET /simple`.
- The response lacks a matching `Access-Control-Allow-Origin`.
- JavaScript cannot read the response and `fetch` rejects.
- Console displays the corresponding CORS message.

Because this is a simple request, it can still reach the server. Next, click **POST JSON + custom header**. The browser sends `OPTIONS`, the API returns 403 because the origin is disallowed, and the actual `POST` is not sent.

Comparing the two cases helps distinguish:

- Simple request: the request may have been sent, while the response is withheld from JavaScript.
- Preflighted request: if `OPTIONS` fails, the actual request is not sent under the CORS flow.

### 5.4. Preflight cache

Browsers can cache preflight results according to `Access-Control-Max-Age`, within browser-imposed caps. After changing allowlist or header configurations, a test may still hit a cached result.

When results do not match updated configuration:

- Check Network to see whether a new `OPTIONS` request was sent.
- Wait for the preflight cache to expire or modify the test case to create a new method/header combination.
- Test in a clean browser profile if necessary.
- Distinguish preflight cache from regular HTTP cache; "Disable cache" does not always clear preflight cache.

## 6. Testing credentials and cookies

### 6.1. How do credentialed requests work?

`fetch` defaults to `credentials: same-origin`. For cross-origin requests, cookies and HTTP credentials are not sent by default. If a feature requires sending cookies, the client must use `credentials: include` and the server must return matching CORS headers.

Example:

~~~javascript
const response = await fetch("https://api.example.test/account", {
  method: "GET",
  credentials: "include"
});

const data = await response.json();
~~~

Responses to credentialed requests must specify an exact origin and allow credentials:

~~~http
Access-Control-Allow-Origin: https://app.example.test
Access-Control-Allow-Credentials: true
Vary: Origin
~~~

The value of `Access-Control-Allow-Credentials` must be the lowercase string `true`. A response using `Access-Control-Allow-Origin: *` will not be accepted for requests with `credentials` mode `include`.

### 6.2. Trying cookies in the lab

From page 5500:

1. Click **Set cookie**.
2. After the request succeeds, click **Check cookie**.
3. The API returns `cookieReceived: true` if the browser sent the `lab_session` cookie.
4. Open Network to inspect `/set-cookie` and `/whoami`.
5. Observe that JavaScript cannot read the `Set-Cookie` header directly.

The lab cookie has `HttpOnly` and `SameSite=Lax`. Both pages and the API share host `127.0.0.1`, differing only by port. They are distinct origins yet same-site under cookie scheme-and-site comparison. Therefore, this exercise illustrates same-site cross-origin CORS; it does not fully simulate third-party cookies between two distinct sites.

When testing across two different sites, also evaluate:

- `SameSite=Strict` or `Lax` may prevent cookies from being sent in certain cross-site contexts.
- `SameSite=None` typically requires `Secure`.
- Browser third-party cookie blocking policies may withhold cookies even when CORS headers are correct.
- `Domain`, `Path`, `Secure`, `HttpOnly`, cookie expiration, and partitioning policies also affect outcomes.
- `credentials: include` does not override browser cookie policies.

CORS succeeding does not guarantee cookies were sent. Inspect Request Headers and cookie storage while checking browser cookie policies.

### 6.3. Response headers with credentials and wildcard

The following configuration is invalid for credentialed requests:

~~~http
Access-Control-Allow-Origin: *
Access-Control-Allow-Credentials: true
~~~

The browser denies JavaScript access to the response because wildcard origins cannot be used with `credentials` mode `include`. Return the specific origin after checking an allowlist.

Do not arbitrarily reflect the incoming `Origin`. If a server blindly copies `Origin` into `Access-Control-Allow-Origin`, any website could be allowed to read responses. Parse and compare the origin against an exact allowlist covering scheme, host, and port.

## 7. Testing each CORS response header

| Header | Purpose | How to test |
|---|---|---|
| `Access-Control-Allow-Origin` | Allows an origin to read the response or uses wildcard for public resources | Match scheme, host, and port accurately |
| `Access-Control-Allow-Methods` | Declares allowed methods during preflight | Try methods inside and outside the list |
| `Access-Control-Allow-Headers` | Declares allowed request headers during preflight | Try safelisted headers, custom headers, and `Authorization` |
| `Access-Control-Allow-Credentials` | Permits reading responses on requests with `credentials` mode `include` | Verify `true` and specific origin |
| `Access-Control-Expose-Headers` | Exposes additional response headers beyond safelisted ones to JavaScript | Call `response.headers.get` with a custom header |
| `Access-Control-Max-Age` | Limits how long preflight results are cached | Change policy and test preflight caching |
| `Vary: Origin` | Tells caches that responses depend on `Origin` | Test dynamic responses through a CDN or shared cache |

### 7.1. Access-Control-Allow-Origin

The server can return a specific origin:

~~~http
Access-Control-Allow-Origin: https://app.example.test
~~~

Or wildcard for public resources:

~~~http
Access-Control-Allow-Origin: *
~~~

Do not return multiple comma-separated origins in a single header. If multiple origins must be supported, the server should validate `Origin` against an allowlist and echo the single matching origin for that request. When responses vary by `Origin`, include `Vary: Origin` so caches do not serve one origin's response to another.

### 7.2. Access-Control-Allow-Methods and Access-Control-Allow-Headers

These two headers primarily serve preflights. Their lists must include the method and request headers the browser reports in `Access-Control-Request-Method` and `Access-Control-Request-Headers`.

Do not confuse `Access-Control-Allow-Headers` with the list of response headers JavaScript may read. For response headers, use `Access-Control-Expose-Headers`.

Wildcards in `Access-Control-Allow-Headers` and `Access-Control-Allow-Methods` have special rules when requests use credentials. To avoid unpredictable configurations, explicitly list the needed methods and headers. `Authorization` must be listed explicitly; do not rely on a wildcard to permit it.

### 7.3. Access-Control-Expose-Headers

JavaScript can only read response headers in the CORS-safelisted response headers list or exposed explicitly by the server via `Access-Control-Expose-Headers`.

Example:

~~~http
Access-Control-Expose-Headers: X-Trace-Id, X-Request-Region
~~~

Then:

~~~javascript
const traceId = response.headers.get("X-Trace-Id");
~~~

`Set-Cookie` is a forbidden response-header name and cannot be read by JavaScript via `Access-Control-Expose-Headers`. Use Network or browser cookie inspection tools to verify `Set-Cookie`.

## 8. Testing misconfigurations and common errors

| Configuration or situation | Browser symptom | How to verify |
|---|---|---|
| Missing `Access-Control-Allow-Origin` | Fetch rejects even though server may return HTTP 200 | Check response headers and request `Origin` |
| Origin wrong scheme, host, or port | Works in one environment, blocked in another | Compare `location.origin` with allowlist entries |
| Wildcard used with `credentials` `include` | Console reports wildcard disallowed with credentials | Check ACAO and ACAC |
| Method missing from preflight response | `OPTIONS` fails CORS check; actual request not sent | Compare `Access-Control-Request-Method` with ACAM |
| Request header missing from allowlist | Preflight blocked when custom header is present | Compare ACR-Headers with ACAH |
| `OPTIONS` unhandled | Server returns 404, 405, or redirect | Inspect `OPTIONS` request in Network |
| `OPTIONS` requires login cookie | Preflight fails because preflights do not carry credentials | Have `OPTIONS` check CORS policy without requiring cookies; authenticate the actual request |
| Dynamic origin missing `Vary: Origin` | Cache may serve headers from a different origin | Check cache/CDN and response `Vary` |
| Incorrect `Access-Control-Expose-Headers` | Fetch succeeds yet JavaScript reads `null` for the header | Check safelisted response headers and ACEH |
| Cookie not sent | CORS succeeds yet server sees no cookie | Check credentials mode, `SameSite`, `Secure`, and cookie policy |
| Redirect during preflight or mid-flow | Browser reports CORS error or disallowed redirect | Inspect status, `Location`, and request chain |
| Server returns 401/403 | JavaScript may see CORS or HTTP error depending on headers on error response | Check status and CORS headers on error responses as well |

Console CORS errors often do not explain the full cause. Always inspect Network to see whether the request was sent, what status was returned, which response headers were present, and whether the failure occurred at `OPTIONS` or the actual request.

## 9. Testing with DevTools

### 9.1. Observation workflow

1. Open DevTools before running tests.
2. Select Network and enable **Preserve log** if tracking redirects is needed.
3. Clear old request entries.
4. Click one lab button to trigger a single request.
5. Filter by endpoint name or `OPTIONS`.
6. Open each request and inspect Headers, Payload, Response, and Timing.
7. Record `Origin`, method, request headers, status, and CORS response headers.
8. Compare outcomes against the test case hypothesis.
9. Capture evidence with tokens, cookies, sensitive queries, and user data masked.

### 9.2. Reading preflight in Network

In an `OPTIONS` request, focus on:

- Request URL and `Origin`.
- `Access-Control-Request-Method`.
- `Access-Control-Request-Headers`.
- Response status code.
- `Access-Control-Allow-Origin`.
- `Access-Control-Allow-Methods`.
- `Access-Control-Allow-Headers`.
- `Access-Control-Allow-Credentials` if the flow uses credentials.
- `Vary` and `Access-Control-Max-Age`.

If `OPTIONS` succeeds yet `POST` does not appear, check for JavaScript errors before `fetch`, network errors, or aborted requests. If `POST` appears yet its response is unreadable, inspect the CORS headers on the `POST` response itself, not just the `OPTIONS` response.

### 9.3. Reading Console errors

Common messages:

- `No 'Access-Control-Allow-Origin' header`: response lacks ACAO or an error response lacks CORS headers.
- `The value of the 'Access-Control-Allow-Origin' header in the response must not be the wildcard '*' when the request's credentials mode is 'include'`: wildcard used on a credentialed request.
- `Request header field ... is not allowed by Access-Control-Allow-Headers`: header missing from ACAH.
- `Method ... is not allowed by Access-Control-Allow-Methods`: method missing from ACAM.
- `Response to preflight request doesn't pass access control check`: preflight returned invalid status or headers.

Exact messages vary across browsers and versions. Use Network to locate the first failing request.

## 10. Checking headers with curl

`curl.exe` can send an `Origin` header and print response headers:

~~~powershell
curl.exe -i -H "Origin: http://127.0.0.1:5500" http://127.0.0.1:8000/simple
~~~

Check preflight:

~~~powershell
curl.exe -i -X OPTIONS http://127.0.0.1:8000/update -H "Origin: http://127.0.0.1:5500" -H "Access-Control-Request-Method: POST" -H "Access-Control-Request-Headers: content-type,x-demo-key"
~~~

Check a denied origin:

~~~powershell
curl.exe -i -H "Origin: http://127.0.0.1:5501" http://127.0.0.1:8000/simple
~~~

When reading output, verify status, ACAO, ACAC, ACAM, ACAH, and `Vary`. For preflight, check whether the response allows the requested method and headers.

`curl` does not enforce browser CORS policy. It displays the response even when a browser would block JavaScript from reading it. A `curl` caller can also set any `Origin`, so `Origin` is not proof of caller identity. Use `curl` to verify server-side HTTP configuration; use a browser to verify actual CORS behavior.

## 11. CORS and CSRF: two different test goals

CORS and CSRF are often confused because both involve cross-origin requests, yet they address different problems:

- CORS controls which origin's JavaScript may read cross-origin responses.
- CSRF causes a user's browser to send an unintended authenticated request to a website.
- `SameSite` cookies help restrict sending cookies in certain cross-site contexts.
- CSRF tokens, appropriate `Origin`/`Referer` checks, and secondary confirmation protect state-changing actions server-side.
- Authentication and authorization must still be enforced on every API.

An HTML form can send certain simple cross-origin requests without a preflight. The browser may prevent JavaScript from reading the response, yet the request still reaches the server. If a state-changing endpoint relies solely on session cookies without proper CSRF controls, the application can still be attacked.

Do not add a CORS allowlist and treat it as CSRF protection. Independently test state-changing endpoints, server-side CSRF token verification, `SameSite` cookies, `Origin`/`Referer`, and account permissions.

## 12. CORS and API security

A valid CORS configuration can still accompany an insecure API. When testing APIs, separate these layers:

| Layer | Question to check |
|---|---|
| Network | Are DNS, TLS, connectivity, and routing working? |
| HTTP | Which status and response body does the server return? |
| CORS | Does the browser allow JavaScript to read the response? |
| Authentication | Does the request carry a valid identity? |
| Authorization | Does that identity have permission to access this resource? |
| CSRF | Are cookie-authenticated requests protected from forged actions? |
| Validation | Are body, query, and headers validated? |
| Rate limiting | Does the API enforce appropriate rate limits? |

A CORS allowlist must not be used to decide whether a user may read account data. Non-browser clients can call APIs directly. The server must rely on sessions, tokens, or appropriate authentication and enforce business authorization.

Do not arbitrarily reflect `Origin`. Avoid loose substring or suffix checks such as merely finding `trusted.example` in the origin. Parse the URL and compare the normalized origin against a complete allowlist. Never allow `null` by default; opaque origins can send `Origin: null` in contexts such as sandboxed documents or `file:` pages.

## 13. CORS test matrix

Use the following matrix to test APIs before deployment. Record actual outcomes, status, headers, and Network screenshots for each case.

| ID | Origin | Method | Request headers / credentials | Expected result |
|---|---|---|---|---|
| CORS-01 | Allowed | `GET` | Safelisted headers | No preflight; JavaScript reads response |
| CORS-02 | Disallowed | `GET` | Safelisted headers | Request may reach server; JavaScript cannot read response |
| CORS-03 | Allowed | `POST` | `Content-Type: text/plain` | No preflight if no non-safelisted headers |
| CORS-04 | Allowed | `POST` | `Content-Type: application/json` | `OPTIONS` sent; `POST` sent only if preflight is valid |
| CORS-05 | Allowed | `POST` | `X-Demo-Key` | `OPTIONS` sent; ACAH must allow header |
| CORS-06 | Allowed | `PUT` | Method `PUT` | `OPTIONS` fails because `PUT` is not allowlisted; actual request not sent |
| CORS-07 | Disallowed | `POST` | JSON or custom header | `OPTIONS` rejected; actual request not sent |
| CORS-08 | Allowed | `GET` | `credentials: include`, valid cookie | Specific ACAO, ACAC `true`, and cookie policy permits |
| CORS-09 | Allowed | `GET` | `credentials: include`, ACAO `*` | Browser denies JavaScript from reading response |
| CORS-10 | Allowed | `GET` | Read `X-Trace-Id` | Readable only if header is exposed |
| CORS-11 | Allowed | `GET` | Dynamic response by `Origin` | Includes `Vary: Origin` |
| CORS-12 | `Origin` `null` | `GET` | Opaque origin | Rejected unless `null` is covered by an explicit policy |

### 13.1. PASS criteria

A test case passes only when:

- Requests are sent as expected.
- If preflight occurs, `OPTIONS` contains the expected `Origin`, method, and request headers.
- The server returns status and CORS response headers matching policy.
- The browser permits or blocks JavaScript response reading as expected.
- With credentials, request headers, cookie policy, ACAO, and ACAC all align.
- No sensitive data appears in logs, URLs, or evidence screenshots.
- Results are recorded with browser, version, origin, and test timestamp.

Do not mark PASS simply because `curl` received HTTP 200. Verify in a browser because `curl` does not enforce CORS.

### 13.2. Result recording template

| Field | Values to record |
|---|---|
| Test ID | `CORS-xx` |
| Date/time | Execution timestamp and timezone |
| Browser | Name and version |
| Frontend origin | Scheme, host, port |
| API URL | Endpoint URL |
| Method | `GET`, `POST`, `PUT`, `PATCH`, `DELETE`... |
| Request headers | Relevant headers |
| Credentials | `omit`, `same-origin`, or `include` |
| Preflight | Yes/no; status and response headers |
| Actual response | Status and CORS response headers |
| Console | Error message or no error |
| Result | PASS/FAIL and reason |
| Evidence | Network screenshot with sensitive data masked |

## 14. Troubleshooting unexpected results

Proceed in order from request to response:

1. **Determine the actual origin.** Read `location.origin` on the page calling the API rather than guessing from the hostname visible in the address bar.
2. **Determine whether a request was sent.** Does Network show `OPTIONS`, the actual request, or no request at all?
3. **If `OPTIONS` occurred, check preflight first.** Compare `Access-Control-Request-Method` and `Access-Control-Request-Headers` against ACAM and ACAH.
4. **If the actual request was sent, inspect the actual response.** CORS headers must exist on the response JavaScript intends to read, including error responses if the app needs to read those errors.
5. **Check credentials.** Inspect fetch credentials mode, ACAO, ACAC, cookie attributes, and browser cookie policies.
6. **Check caching and redirects.** Inspect preflight cache, `Vary`, CDNs, proxies, and `Location`.
7. **Check Console and server logs.** Match request timestamps, request IDs, and statuses to pinpoint the exact error.
8. **Repeat with a minimal case.** Strip custom headers or credentials to isolate the cause, then re-introduce each condition one by one.

Cases to distinguish:

- If Console reports CORS yet server logs contain the request, the request likely reached the server and the response was blocked.
- If only `OPTIONS` appears with no `POST`, preflight likely failed.
- If neither `OPTIONS` nor the actual request appears, check client-side code, DNS, TLS, mixed content, or JavaScript errors prior to `fetch`.
- If the server returns 401 or 403, check authentication and authorization. Error responses also need CORS headers if the frontend is allowed to read error details.
- If `curl` succeeds while the browser fails, check preflight, `Origin`, credentials, cookies, and redirects in DevTools.

## 15. Design mistakes to avoid

**Reflecting every `Origin`.** Returning any received `Origin` can grant response-reading permission to attacker-controlled websites. Use an explicit allowlist.

**Using wildcards for sensitive responses.** Wildcards fit genuinely public data. For user-tied data or credentials, specify an exact origin and enforce server-side identity and permission checks.

**Allowing all methods and headers out of habit.** Allow only required methods and request headers. `Authorization` must be declared explicitly.

**Treating preflight as an authentication layer.** `OPTIONS` does not authenticate users and does not replace authorization. Requests can arrive from clients that do not enforce CORS.

**Skipping CSRF checks because CORS is configured.** Simple requests can be sent without preflight. State-changing endpoints still require CSRF protection.

**Omitting `Vary: Origin` on dynamic responses.** Caches may serve one origin's response to another origin. Cache configuration must match how the server responds to origins.

**Assuming `credentials: include` guarantees cookies are sent.** `SameSite`, `Secure`, third-party cookie blocking, partitioning, and domain/path can still withhold cookies.

**Testing on only one browser.** Test all target browsers and supported versions because error messages, caches, and cookie policies can differ.

## 16. Pre-closure checklist for a CORS test

- [ ] Clearly record frontend and API origins.
- [ ] Test cross-scheme, cross-host, and cross-port origins.
- [ ] Test simple `GET` and simple `POST`.
- [ ] Test `Content-Type` `application/json` and custom request headers to trigger preflight.
- [ ] Check `OPTIONS` status, ACAO, ACAM, ACAH, and ACAC.
- [ ] Verify whether the actual request is sent after preflight.
- [ ] Test both allowed and denied origins.
- [ ] Test `credentials` `include` and inspect cookie policies.
- [ ] Verify wildcard with credentials is rejected.
- [ ] Test `Access-Control-Expose-Headers`.
- [ ] Verify `Vary: Origin` on dynamic responses.
- [ ] Check 401/403 responses and redirects.
- [ ] Verify CSRF independently from CORS.
- [ ] Cross-check `curl` results against actual browser behavior.
- [ ] Save masked evidence and record browser/version.

## 17. Self-check questions

### Question 1

Two pages have URLs `http://127.0.0.1:5500` and `http://127.0.0.1:8000`. Do they share the same origin?

A. Yes, because the host is the same.  
B. No, because the ports differ.  
C. Yes, because both use HTTP.  
D. They differ in origin only when paths differ.

**Answer: B.** An origin consists of scheme, host, and port. Two different ports create two distinct origins.

### Question 2

A cross-origin `GET` uses safelisted headers. When the server omits `Access-Control-Allow-Origin`, what can happen?

A. The browser always blocks the request before sending it.  
B. The request may reach the server, yet JavaScript cannot read the response.  
C. The server automatically returns 401.  
D. The browser automatically adds ACAO.

**Answer: B.** CORS checks can block reading the response after a simple request has already been sent.

### Question 3

What typically characterizes a `POST` using `Content-Type` `application/json`?

A. Always a simple request.  
B. Typically requires preflight because this `Content-Type` is not among CORS-safelisted `Content-Type` values.  
C. Not supported by browsers.  
D. Runs only when cookies are present.

**Answer: B.** Browsers typically send `OPTIONS` before a JSON request.

### Question 4

Which header tells the server which method the actual request intends to use during preflight?

A. `Access-Control-Allow-Methods`.  
B. `Access-Control-Request-Method`.  
C. `Access-Control-Expose-Headers`.  
D. `Vary`.

**Answer: B.** The `OPTIONS` request carries `Access-Control-Request-Method`; the server replies with `Access-Control-Allow-Methods`.

### Question 5

A request uses `credentials: include`. Which response is valid?

A. `Access-Control-Allow-Origin: *` and `Access-Control-Allow-Credentials: true`.  
B. `Access-Control-Allow-Origin:` specific origin and `Access-Control-Allow-Credentials: true`.  
C. Only `Access-Control-Allow-Methods` is needed.  
D. No CORS headers needed.

**Answer: B.** Credentialed requests require a specific origin and ACAC set to `true`.

### Question 6

Do preflight requests carry the session cookies of the actual request?

A. Yes, always sends all cookies.  
B. No, CORS preflight requests do not carry credentials of the actual request.  
C. Carries only `HttpOnly` cookies.  
D. Carries only `SameSite=None` cookies.

**Answer: B.** Servers should not require login cookies to process `OPTIONS` preflights.

### Question 7

JavaScript calls `response.headers.get("X-Trace-Id")` and receives `null` even though the response includes that header. What could be the cause?

A. The header was not exposed via `Access-Control-Expose-Headers`.  
B. Headers are always stripped from Network by browsers.  
C. The request must use `POST`.  
D. `credentials: include` must be enabled.

**Answer: A.** Headers outside safelisted response headers must be exposed by the server.

### Question 8

Why does a server need `Vary: Origin` when `Access-Control-Allow-Origin` changes based on the request's `Origin`?

A. To enable TLS.  
B. So caches distinguish responses by `Origin` and avoid serving the wrong response.  
C. To force browsers to send cookies.  
D. To skip preflight.

**Answer: B.** `Vary` tells caches that the response depends on the `Origin` request header.

### Question 9

`curl` receives HTTP 200 yet `fetch` in the browser reports a CORS error. What is the best conclusion?

A. `curl` proved CORS works.  
B. `curl` does not enforce CORS; inspect response headers and the request flow in the browser.  
C. The browser is always wrong when it differs from `curl`.  
D. Simply switch the method to `POST`.

**Answer: B.** `curl` tests HTTP responses, whereas browsers enforce CORS.

### Question 10

Why does CORS configuration not replace CSRF tokens?

A. Because CORS applies only to HTTPS.  
B. Because some simple cross-origin requests can still be sent even if JavaScript is blocked from reading the response.  
C. Because CSRF occurs only on the same origin.  
D. Because preflights always send cookies.

**Answer: B.** CSRF protects authenticated state changes; CORS primarily governs response reading.

### Question 11

A server allows all origins by copying the request's `Origin` verbatim into `Access-Control-Allow-Origin`. What is the main risk?

A. Unable to send `OPTIONS`.  
B. Untrusted websites may be permitted to read responses if other CORS conditions align.  
C. The browser automatically changes host.  
D. Cookies are automatically deleted.

**Answer: B.** Servers must validate `Origin` against an allowlist instead of reflecting it arbitrarily.

### Question 12

If `OPTIONS` fails, what happens to a preflighted `POST` request?

A. The browser still sends `POST` and ignores the response.  
B. The browser does not send the actual request under the CORS flow.  
C. The browser converts `POST` into `GET`.  
D. The server automatically retries via `curl`.

**Answer: B.** Preflight must succeed before the browser sends the actual request.

## 18. Key terms to remember

| Term | Meaning |
|---|---|
| Origin | Tuple of scheme, host, and port |
| Cross-origin | Two URLs differing in at least one origin component |
| Same-site | Concept used in certain cookie policies, distinct from origin |
| CORS | Cross-origin resource sharing mechanism enforced by browsers via response headers |
| Simple request | Request meeting CORS-safelisted criteria and thus requiring no preflight |
| Preflight | `OPTIONS` request checking intended method and headers |
| Credentials mode | Fetch setting controlling credential inclusion in requests |
| Allowlist | List of origins permitted by the server |
| ACAO | `Access-Control-Allow-Origin` |
| ACAM | `Access-Control-Allow-Methods` |
| ACAH | `Access-Control-Allow-Headers` |
| ACAC | `Access-Control-Allow-Credentials` |
| ACEH | `Access-Control-Expose-Headers` |
| `Vary` | Response header instructing caches to vary cached variants by request header |
| CSRF | Forging authenticated requests from a user's browser |
| Opaque origin | Origin lacking a normal scheme/host/port tuple, which may be serialized as `null` |

## References

- WHATWG — [Fetch Standard: CORS protocol](https://fetch.spec.whatwg.org/#http-cors-protocol): defines the CORS protocol, preflight, and checking algorithms.
- MDN Web Docs — [Cross-Origin Resource Sharing (CORS)](https://developer.mozilla.org/en-US/docs/Web/HTTP/CORS): overview of CORS, simple requests, preflight, and response headers.
- MDN Web Docs — [CORS errors](https://developer.mozilla.org/en-US/docs/Web/HTTP/CORS/Errors): how to identify and troubleshoot CORS errors in browsers.
- MDN Web Docs — [Access-Control-Allow-Origin](https://developer.mozilla.org/en-US/docs/Web/HTTP/Headers/Access-Control-Allow-Origin): syntax and usage of ACAO.
- MDN Web Docs — [Access-Control-Allow-Credentials](https://developer.mozilla.org/en-US/docs/Web/HTTP/Headers/Access-Control-Allow-Credentials): requirements when responses are used with credentials.
- MDN Web Docs — [Access-Control-Allow-Headers](https://developer.mozilla.org/en-US/docs/Web/HTTP/Headers/Access-Control-Allow-Headers): controlling request headers during preflight.
- MDN Web Docs — [Access-Control-Expose-Headers](https://developer.mozilla.org/en-US/docs/Web/HTTP/Headers/Access-Control-Expose-Headers): exposing response headers to JavaScript.
- MDN Web Docs — [Using Fetch](https://developer.mozilla.org/en-US/docs/Web/API/Fetch_API/Using_Fetch): Fetch, credentials, and response handling.
- OWASP — [Cross-Site Request Forgery Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Cross-Site_Request_Forgery_Prevention_Cheat_Sheet.html): CSRF defenses and their relationship to cross-origin requests.

CORS is a browser-enforced policy, while server configuration and application access controls must be evaluated independently. During actual testing, cross-check observed behavior against the Fetch Standard and documentation for target browsers.
