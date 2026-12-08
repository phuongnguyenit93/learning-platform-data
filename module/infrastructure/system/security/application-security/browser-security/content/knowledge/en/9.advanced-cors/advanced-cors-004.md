# Preflight Cache in CORS

> **Chapter:** Advanced CORS  
> **Topic:** Preflight cache  
> **Module:** `SECURITY_APPLICATION_SECURITY_BROWSER_SECURITY` — analyzing security boundaries between the browser, origins, cookies, and web applications to understand the Same-Origin Policy, CORS, and isolation mechanisms; practicing XSS, CSRF, and clickjacking defenses using CSP, Trusted Types, security headers, and real-world behavior verification.

## Learning Objectives

After this lesson, you can:

1. Explain why the browser sends a CORS preflight and what data is sent in the `OPTIONS` request.
2. Distinguish the **CORS-preflight cache** from HTTP caches and business-response caches.
3. Configure `Access-Control-Max-Age`, understand its duration, internal browser limits, and cache-matching conditions.
4. Predict when the browser can skip a preflight, when it must send one again, and why CORS policy changes do not always take effect immediately.
5. Analyze the impact of caching on credentialed requests, dynamic CORS configurations, and policy rollouts.
6. Use DevTools and Node.js to observe `OPTIONS` on the first request, preflight cache reuse on subsequent requests, and behavior when the cache expires or the URL changes.

## 1. Reviewing CORS Preflight

**CORS (Cross-Origin Resource Sharing)** allows a server to declare which origins may have JavaScript read cross-origin responses. For certain requests, the browser must ask the server beforehand using an `OPTIONS` request called a **preflight**.

For example, a page at `http://localhost:3000` runs:

```js
const response = await fetch('http://localhost:4000/items/42', {
  method: 'PUT',
  headers: {
    'Content-Type': 'application/json',
    'X-Lab-Tag': 'lesson',
  },
  body: JSON.stringify({ label: 'demo' }),
});
```

The request uses `PUT`, which is not a CORS-safelisted method; `Content-Type: application/json` and the custom header `X-Lab-Tag` also cause the browser to require a preflight. Before sending `PUT`, the browser typically sends:

```http
OPTIONS /items/42 HTTP/1.1
Host: localhost:4000
Origin: http://localhost:3000
Access-Control-Request-Method: PUT
Access-Control-Request-Headers: content-type,x-lab-tag
```

If accepted, the server replies:

```http
HTTP/1.1 204 No Content
Access-Control-Allow-Origin: http://localhost:3000
Access-Control-Allow-Methods: PUT
Access-Control-Allow-Headers: Content-Type, X-Lab-Tag
Access-Control-Max-Age: 60
Vary: Origin, Access-Control-Request-Method, Access-Control-Request-Headers
```

Only if the preflight succeeds does the browser send the actual `PUT` request. The actual request's response must also pass CORS checks, such as having a matching `Access-Control-Allow-Origin`. **A successful preflight does not automatically make all subsequent responses readable.**

### 1.1. Which Requests Require a Preflight?

A request generally does not require a preflight if its method, request headers, and header values satisfy CORS-safelisted conditions. Cases that commonly trigger a preflight:

- Methods other than `GET`, `HEAD`, or `POST`, such as `PUT`, `PATCH`, `DELETE`.
- Application-added headers such as `X-Api-Key` or `X-Requested-With`.
- `Content-Type` with a non-safelisted value, such as `application/json`.
- Certain header values exceeding limits or failing safelist conditions.

A simple request can be sent directly without `OPTIONS`. That does not mean its response is guaranteed to be readable: the browser still checks CORS on the actual response.

> **Security note:** CORS preflight is a step where the browser asks permission to send a particular kind of cross-origin request. It is not authentication, authorization, or a CSRF token. Requests that do not require preflight can still be sent to the server even if JavaScript is not permitted to read the response.

## 2. What Is the Preflight Cache?

If every `PUT` call from an application had to send an identical `OPTIONS` request, an extra network round trip would occur every time. The **CORS-preflight cache** allows the browser to remember preflight permissions approved by the server for a period of time, so matching subsequent requests can skip `OPTIONS`.

```mermaid
sequenceDiagram
    participant JS as App JavaScript
    participant UA as Browser
    participant API as Cross-origin API
    JS->>UA: fetch PUT + application/json
    UA->>API: OPTIONS (preflight)
    API-->>UA: Allow-Origin, Allow-Methods, Allow-Headers, Max-Age
    UA->>UA: Store permission in CORS-preflight cache
    UA->>API: Actual PUT request
    API-->>UA: Response + CORS headers
    UA-->>JS: Allow reading response if CORS valid
    JS->>UA: Send compatible PUT request again
    UA->>UA: Find unexpired cache entry
    UA->>API: Direct PUT, skip OPTIONS
    API-->>UA: Response + CORS headers
    UA-->>JS: Check response CORS again
```

This cache stores **preflight approval results**, not endpoint response bodies. Nor does it store business data, request JSON, or the outcome of the `PUT` operation.

For example, if the browser already has permission to send `PUT` to `/items/42` with headers `content-type` and `x-lab-tag`, a compatible subsequent request can send `PUT` directly while that entry remains valid.

## 3. `Access-Control-Max-Age` Controls Duration

The server declares the maximum duration the browser may reuse a preflight result via the response header:

```http
Access-Control-Max-Age: 600
```

The value is specified in **seconds**. In the example above, the server proposes that the browser cache the preflight permission for up to 600 seconds (10 minutes).

- If `Access-Control-Max-Age` is absent, the standard default duration is **5 seconds**.
- If present, the browser may use that value while still enforcing an **internal maximum cap**. The cap varies by user agent and version; do not assume every browser caches for the exact number the server sends.
- Large values reduce `OPTIONS` requests, but CORS policy changes may take longer to take full effect on browsers holding cached entries.
- Small values let policy changes take effect sooner at the cost of more preflights and latency.

| Configuration | Expected Behavior | Trade-off |
|---|---|---|
| Header absent | Browser uses short default duration | More preflights |
| `Access-Control-Max-Age: 0` | Does not retain permission beyond the current moment | May require frequent preflights |
| `Access-Control-Max-Age: 60` | Proposes caching for 60 seconds | Balanced for demos or relatively frequent policy changes |
| `Access-Control-Max-Age: 3600` | Proposes caching for 1 hour | Fewer OPTIONS, longer delay for policy changes |
| `Access-Control-Max-Age: 86400` | Proposes caching for 24 hours | Browsers may apply a lower cap; requires a suitable policy-change workflow |

`Access-Control-Max-Age` is a directive for the **CORS-preflight cache**. It is not a TTL for JSON/HTML responses and does not replace `Cache-Control` for resources.

## 4. What Does the Browser Cache and When Is It Reused?

The preflight cache is not a blanket "this origin is trusted" flag. The browser records specific permissions approved by the server. Under the Fetch model, a cache entry is bound to network context and origin, target URL, credentials condition, and the allowed method or header name. A subsequent request can only reuse an entry when the corresponding conditions match and the entry has not expired.

Key factors:

| Factor | Impact |
|---|---|
| Initiating origin | Permission granted to `http://app.example.test` is not automatically granted to `http://admin.example.test` |
| Request URL | Preflight permission for one endpoint should not be assumed to cover every other endpoint |
| Method | Caching `PUT` permission does not mean `DELETE` is cached |
| Request header name | Permission for `X-Client-Id` does not automatically grant `X-Admin-Mode` |
| Credentials mode | Credentialed requests must satisfy matching cache and CORS conditions |
| Expiration | Once an entry expires, the browser must preflight again if the request still requires preflight |
| Network partition/context | Modern browsers may partition caches by network context; do not assume profiles or all contexts share a cache |

Some details vary across browser implementations, but the safe rule is: **never assume one preflight grants permanent permission or covers every request to the same host**.

### 4.1. Methods and Headers Are Cached Separately

Suppose the server returns:

```http
Access-Control-Allow-Methods: PUT, PATCH
Access-Control-Allow-Headers: Content-Type, X-Client-Id
Access-Control-Max-Age: 300
```

The browser can remember allowed methods/headers within the preflight cache scope. A `PUT` request with `Content-Type` can match the entry; a `DELETE` request or adding `X-Admin-Mode` needs different corresponding permissions and can trigger a new preflight.

Header names are evaluated case-insensitively per HTTP rules. Specific values of a custom header are normally not what `Access-Control-Request-Headers` lists; preflight asks about **header names**. However, values must still satisfy other CORS conditions and business validation.

### 4.2. Changing the Body Does Not Necessarily Cause a Cache Miss

If two requests share the same origin, URL, method, credentials mode, and set of headers requiring permission, changing the JSON body usually does not cause a preflight cache miss. Preflight does not validate schemas or body contents. The server must still validate every body and authorize every operation.

For example, two `PUT` requests with different bodies but the same `Content-Type` and `X-Lab-Tag` headers can share the same preflight permission. The cache does not imply the second request's payload is valid.

## 5. Preflight Cache Differs from HTTP Cache

Both mechanisms involve HTTP, yet serve different purposes and use different controls:

| Criterion | CORS-Preflight Cache | HTTP Cache |
|---|---|---|
| What does it store? | Approved preflight permissions | Reusable HTTP responses |
| What is it used for? | Skipping OPTIONS while matching requests still have permission | Avoiding re-fetching responses or reducing server load |
| Primary control header | `Access-Control-Max-Age` | `Cache-Control`, `Expires`, `ETag`, `Last-Modified` |
| Scope | User-agent-specific mechanism, potentially partitioned by context | Browser cache and/or intermediary caches like CDNs, proxies |
| Stores API JSON responses? | No | Possibly, depending on cache policy |
| Role of `Vary`? | Not a preflight cache TTL | Selects response variants in HTTP caches |

**`Vary: Origin` does not replace `Access-Control-Max-Age`.** When a server returns CORS headers based on a dynamic origin, `Vary: Origin` prevents an HTTP cache/proxy from serving origin A's response to origin B. For preflight responses cached through an HTTP intermediary, request headers that affect the response—such as `Origin`, `Access-Control-Request-Method`, and `Access-Control-Request-Headers`—also need to be considered in `Vary`.

Conversely, `Cache-Control: no-store` governs HTTP caches per HTTP rules; it is not a standard directive to clear or disable the CORS-preflight cache. Do not treat the two mechanisms as the same cache.

## 6. Credentials and the Preflight Cache

When fetch uses:

```js
fetch('https://api.example.test/profile', {
  method: 'PUT',
  credentials: 'include',
  headers: { 'Content-Type': 'application/json' },
  body: JSON.stringify({ displayName: 'Lan' }),
});
```

The browser must evaluate both CORS and cookie conditions. Key points to remember:

1. **Preflight requests do not carry user credentials** such as session cookies. They are browser-generated `OPTIONS` requests querying policy.
2. If the actual request uses credentials, the server must return `Access-Control-Allow-Credentials: true` and `Access-Control-Allow-Origin` must be a specific allowed origin; `*` is invalid for credentialed responses.
3. The preflight response must permit the origin, method, and required headers; the actual response must also pass CORS checks for JavaScript to read it.
4. Whether cookies are actually sent also depends on `SameSite`, `Secure`, Domain/Path, third-party cookie policies, and the browser. `credentials: 'include'` does not force the browser to bypass those limits.
5. Cache entries for credentialed requests must satisfy the corresponding credentials condition; do not treat a non-credentialed preflight permission as unconditional permission for all requests.

Example response for a credentialed API:

```http
Access-Control-Allow-Origin: https://app.example.test
Access-Control-Allow-Credentials: true
Access-Control-Allow-Methods: PUT
Access-Control-Allow-Headers: Content-Type
Access-Control-Max-Age: 120
Vary: Origin
```

In production, allow only origins from an exact allowlist. Never reflect arbitrary `Origin` values simply because a request sent a successful preflight.

## 7. Caching Is Not a Revocation or API Protection Mechanism

This is the most critical point when operating CORS.

Suppose at 10:00, an API allows `PUT` from `https://app.example.test` and sends `Access-Control-Max-Age: 3600`. The browser caches the preflight permission. At 10:05, the operations team removes `PUT` from `Access-Control-Allow-Methods`.

The browser may **still skip OPTIONS** while the old entry remains valid and send the actual `PUT` request. However, the browser still checks CORS on the **actual response**. If the response no longer has a valid `Access-Control-Allow-Origin`, JavaScript cannot read the response. Even so, the request reached the server and the business operation may already have executed.

Therefore:

- Do not use preflight as a firewall or authorization gate.
- Do not rely on "the browser will ask OPTIONS first" to protect data-modifying operations.
- The server must verify sessions/tokens, authorization, CSRF, and payload data on the **actual request**.
- When revoking cross-origin read access, update actual CORS responses; when changing allowed methods/headers, wait for old caches to expire or use an appropriate versioning/endpoint strategy.
- For sensitive endpoints or frequently changing policies, choose a shorter `Access-Control-Max-Age` and test rollout procedures.

### 7.1. Why Are Simple Requests Still a Risk?

A cross-origin form can submit certain requests without preflight. If the server relies on session cookies and lacks CSRF protection, the request can still alter state. The browser blocking JavaScript from reading the response does not mean the request was not processed.

Defense layers that must work together:

- CSRF tokens or equivalent mechanisms for cookie-authenticated operations.
- Appropriate `Origin`/`Referer` checks and Fetch Metadata such as `Sec-Fetch-Site` on the server.
- Per-endpoint authentication and authorization.
- Never using `GET` to mutate state.
- An exact CORS allowlist, deliberate credentials configuration, and consistent response headers.

### 7.2. Preflight Does Not Authenticate the Client

The `Origin`, `Access-Control-Request-Method`, and `Access-Control-Request-Headers` headers describe the browser's request intent. They do not prove user identity. Non-browser clients can craft `OPTIONS` requests themselves or send actual requests directly without following preflight.

Consequently, never respond to OPTIONS thinking "the origin is allowed so trust the sender" and skip checks on the actual request. Preflight only helps the browser decide whether to proceed with a CORS request.

## 8. Configuring Dynamic CORS and Caching Properly

If the server allows multiple frontends, use a full origin allowlist:

```js
const allowedOrigins = new Set([
  'https://app.example.test',
  'https://admin.example.test',
]);

function corsOriginFor(origin) {
  if (origin && allowedOrigins.has(origin)) {
    return origin;
  }
  return null;
}
```

Avoid checks like:

```js
// Unsafe: can match spoofed hostnames like app.example.test.attacker.test
origin.endsWith('example.test');

// Unsafe: only checks substring inclusion of domain name
origin.includes('example.test');
```

When an origin is reflected from an allowlist, the response should include `Vary: Origin`. For OPTIONS responses, if allowance varies by requested method/headers, consider:

```http
Vary: Origin, Access-Control-Request-Method, Access-Control-Request-Headers
```

This is for HTTP caches/intermediaries. It does not make the CORS-preflight cache live longer; `Access-Control-Max-Age` is what governs how long the browser caches preflight permission.

Implementation principles:

1. Return `Access-Control-Allow-Origin` only for verified origins.
2. Return `Access-Control-Allow-Methods` and `Access-Control-Allow-Headers` following the minimal required allowlist.
3. Return `Access-Control-Allow-Credentials: true` only when cookies/credentials are genuinely required.
4. Do not rely on wildcards for credentialed requests; never reflect `null` unless you clearly understand the opaque-origin use case and have a dedicated design.
5. Ensure actual responses and preflight responses have consistent policies.
6. Configure CDNs/proxies so an OPTIONS response is never mistakenly reused for another origin, method, or header.
7. Choose Max-Age based on policy-change frequency and performance needs; do not set an excessively huge value merely to reduce OPTIONS logs.

## 9. Hands-On: Observing the Preflight Cache

This lab uses Node.js with no external packages. We run a frontend at `http://localhost:3000` and an API at `http://localhost:4000`. A `PUT` request with `application/json` and a custom header will trigger a preflight. The server proposes caching for 60 seconds.

### Step 1 — Create `preflight-cache-lab.cjs`

```js
const http = require('node:http');

const allowedOrigin = 'http://localhost:3000';
const allowedHeaders = new Set(['content-type', 'x-lab-tag']);

const page = `<!doctype html>
<html lang="en">
<head><meta charset="utf-8"><title>CORS preflight cache lab</title></head>
<body>
  <h1>CORS preflight cache</h1>
  <button id="send">Send PUT</button>
  <pre id="result"></pre>
  <script>
    let counter = 0;
    document.querySelector('#send').addEventListener('click', async () => {
      counter += 1;
      const output = document.querySelector('#result');
      try {
        const response = await fetch('http://localhost:4000/items/42', {
          method: 'PUT',
          headers: {
            'Content-Type': 'application/json',
            'X-Lab-Tag': 'demo',
          },
          body: JSON.stringify({ updateNumber: counter }),
        });
        const data = await response.json();
        output.textContent = JSON.stringify(data, null, 2);
      } catch (error) {
        output.textContent = error.name + ': ' + error.message;
      }
    });
  </script>
</body>
</html>`;

http.createServer((req, res) => {
  if (req.url === '/') {
    res.writeHead(200, {
      'Content-Type': 'text/html; charset=utf-8',
      'Cache-Control': 'no-store',
    });
    return res.end(page);
  }
  res.writeHead(404);
  res.end('Not found');
}).listen(3000, () => {
  console.log('App: http://localhost:3000');
});

http.createServer((req, res) => {
  const origin = req.headers.origin;

  if (req.method === 'OPTIONS') {
    const requestedMethod = req.headers['access-control-request-method'];
    const requestedHeaders = (req.headers['access-control-request-headers'] || '')
      .split(',')
      .map((value) => value.trim().toLowerCase())
      .filter(Boolean);

    console.log('OPTIONS', req.url, {
      origin,
      requestedMethod,
      requestedHeaders,
    });

    if (origin !== allowedOrigin) {
      res.writeHead(403, { 'Vary': 'Origin' });
      return res.end();
    }
    if (requestedMethod !== 'PUT') {
      res.writeHead(405, { 'Vary': 'Origin' });
      return res.end();
    }
    if (requestedHeaders.some((name) => !allowedHeaders.has(name))) {
      res.writeHead(403, { 'Vary': 'Origin' });
      return res.end();
    }

    res.writeHead(204, {
      'Access-Control-Allow-Origin': allowedOrigin,
      'Access-Control-Allow-Methods': 'PUT',
      'Access-Control-Allow-Headers': 'Content-Type, X-Lab-Tag',
      'Access-Control-Max-Age': '60',
      'Vary': 'Origin, Access-Control-Request-Method, Access-Control-Request-Headers',
    });
    return res.end();
  }

  if (req.method === 'PUT' && req.url === '/items/42') {
    let body = '';
    req.setEncoding('utf8');
    req.on('data', (chunk) => { body += chunk; });
    req.on('end', () => {
      console.log('PUT /items/42', {
        origin,
        labTag: req.headers['x-lab-tag'],
        body,
      });
      const responseHeaders = {
        'Vary': 'Origin',
        'Content-Type': 'application/json; charset=utf-8',
        'Cache-Control': 'no-store',
      };
      if (origin === allowedOrigin) {
        responseHeaders['Access-Control-Allow-Origin'] = allowedOrigin;
      }
      res.writeHead(200, responseHeaders);
      res.end(JSON.stringify({
        ok: true,
        message: 'Actual request reached the API',
        received: body,
      }));
    });
    return;
  }

  res.writeHead(404);
  res.end('Not found');
}).listen(4000, () => {
  console.log('API: http://localhost:4000');
});
```

Run:

```sh
node preflight-cache-lab.cjs
```

Open `http://localhost:3000`, open Developer Tools → **Network**, enable **Preserve log**, and observe both Network and the Node.js terminal.

### Step 2 — Send the Same Request Multiple Times

1. Click **Send PUT** the first time. In Network, you typically see `OPTIONS /items/42` before `PUT /items/42`. The terminal also logs both OPTIONS and PUT.
2. Click the button again immediately afterward. If the browser still holds a matching preflight cache entry, you will typically see only `PUT`; the terminal shows no new OPTIONS log.
3. Wait at least 60 seconds and send again. Once the entry expires and the request still requires preflight, the browser must send OPTIONS again. Browser internal caps and exact timing can affect observations.
4. Change the API URL in the code to another path, such as `/items/43`, and update the server route accordingly. That is a different URL and typically causes a cache miss.

The JSON body changes with the counter while method, URL, and header names remain the same; the preflight cache does not need to inspect body contents. The API still receives every actual PUT request.

### Step 3 — Try Changing the Method or Header

Add `X-Another-Header` to the fetch without adding it to the server's `allowedHeaders`. The browser will send a new preflight (or check the corresponding cache entry); the server returns 403, so the PUT request is not sent. Then add the header name to the allowlist and `Access-Control-Allow-Headers` and test again with a new URL or fresh browser context so old entries do not affect the experiment.

Changing `PUT` to `DELETE` also requires the corresponding method permission. Changing only the body usually does not trigger a new preflight permission; adding a method or header can.

### Step 4 — Try Changing the Policy While Cached

After caching the `PUT` permission, change the server to disallow `PUT` in the `OPTIONS` response while keeping the actual CORS response. Send the request again before the cache expires:

- The browser may skip the cached OPTIONS and send PUT.
- The server can still receive and process PUT.
- The CORS check on the actual response still runs; if the actual response lacks or mismatches `Access-Control-Allow-Origin`, JavaScript cannot read the response.

This illustrates why **the preflight cache is not an authorization mechanism**. Do not rely on changing OPTIONS policy to revoke operational permissions; enforce authorization checks on the PUT request at the server.

### Step 5 — Distinguish from the HTTP Cache

Setting `Cache-Control: no-store` on the OPTIONS response or PUT response is not a standard way to clear the CORS-preflight cache. Observe separately:

- Does OPTIONS appear again? This indicates a preflight cache miss/expiration.
- Is PUT sent? This is the business request.
- Can JavaScript read the response? This is the CORS check on the actual response.

To test cleanly from scratch, use a new URL or a new test browser profile. The **Disable cache** toggle in DevTools primarily controls the HTTP cache; do not assume it clears every CORS-preflight cache in every browser.

## 10. Troubleshooting and Operations

When OPTIONS appears repeatedly or requests still run after changing CORS:

1. **Inspect Network in chronological order.** Is there an OPTIONS? What are the status and response headers of OPTIONS? Is the actual PUT/POST sent?
2. **Check whether a cache entry could match.** Are origin, URL, method, header names, credentials mode, and expiration the same as the previous request?
3. **Check Max-Age.** Was the header stripped or overwritten by a proxy? Does the browser apply a lower internal cap? Did the request actually preflight successfully?
4. **Separate OPTIONS from the actual response.** A successful OPTIONS while the PUT response lacks ACAO will still block JavaScript from reading it.
5. **Check HTTP caches/CDNs.** Dynamic origins require `Vary: Origin`; OPTIONS responses that depend on method/headers need appropriate cache keys if intermediaries cache them.
6. **Check credentials.** Preflight does not carry cookies; actual requests may need `credentials: 'include'`, a specific ACAO, and ACAC `true`.
7. **Check server authorization.** Any request sent by the browser must still pass authentication, authorization, CSRF, and validation.

| Symptom | Possible Cause | Where to Check |
|---|---|---|
| No OPTIONS seen on second call | Cache entry still valid | Compare method/header/URL and wait for Max-Age to expire |
| OPTIONS appears every time | Not cacheable, entry mismatch, low Max-Age, or browser policy | Inspect OPTIONS response and request conditions |
| OPTIONS 204 but PUT does not run | Invalid Allow-Methods/Allow-Headers/Allow-Origin or preflight check failed | Read Console and OPTIONS response |
| PUT runs but JavaScript reports CORS error | PUT response missing/mismatched ACAO or ACAC | Inspect actual response, not just OPTIONS |
| Removed OPTIONS permission yet PUT still reaches server | Browser using valid preflight cache or request does not need preflight | Check server logs; protect endpoint at business layer |
| Origin A receives origin B's policy via CDN | HTTP cache not distinguishing origin variants | Configure `Vary: Origin` and proper cache keys |
| Credentialed fetch blocked | Wildcard origin, missing ACAC `true`, or cookies not sent | Check ACAO, ACAC, credentials mode, and cookie policies |

## 11. Self-Check Questions

**1.** Does `Access-Control-Max-Age: 600` mean the browser caches the JSON response for 10 minutes?  
**Answer:** No. It proposes caching the preflight permission for up to 600 seconds; JSON responses have their own HTTP cache policy.

**2.** What requests can occur on the first `PUT` call with `Content-Type: application/json`?  
**Answer:** Typically an `OPTIONS` preflight first; only if preflight succeeds is the actual `PUT` sent.

**3.** Why might the second identical request show no `OPTIONS`?  
**Answer:** The browser already holds a valid, unexpired preflight cache entry matching the origin, URL, method, headers, and credentials condition.

**4.** Does changing the JSON body while keeping URL, method, and headers necessarily trigger a new preflight?  
**Answer:** No. Preflight grants permission by method/headers within the request scope; it does not check schemas or body content.

**5.** Does `Cache-Control: no-store` replace `Access-Control-Max-Age`?  
**Answer:** No. One header controls HTTP caches, while the other controls the browser's CORS-preflight cache.

**6.** If the preflight cache is still valid after the server removes a method from `Access-Control-Allow-Methods`, can a `PUT` request still reach the server?  
**Answer:** Possibly. The browser may reuse the cached permission and send `PUT`; response CORS is still checked separately. The server itself must reject the operation if it is no longer permitted.

**7.** Do preflight requests send session cookies?  
**Answer:** No. Browser-generated preflights do not carry user credentials; actual credentialed requests must satisfy CORS configuration and cookie policies.

**8.** Why does CORS not replace CSRF tokens?  
**Answer:** Some cross-origin requests are sent without preflight, and the preflight cache does not enforce authorization. The server must verify state-changing requests.

## Summary

The **CORS-preflight cache** lets the browser remember server-approved permissions for a combination of cross-origin request parameters for a duration suggested by `Access-Control-Max-Age`, subject to user-agent caps. It reduces `OPTIONS` round trips without caching business responses, replacing HTTP caching, skipping CORS checks on actual responses, or authenticating users. When configuring or revoking CORS policies, consider cache duration, origin/method/header/credentials matching, `Vary` in HTTP caches, and CDN behavior; most importantly, always enforce **authentication, authorization, CSRF protection, and validation on the actual request**.
