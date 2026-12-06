# Testing CORS in the Browser and Distinguishing It from Non-Browser Calls

A developer calls an API with `curl` and receives `200 OK` along with valid JSON. Yet when the web UI calls that exact same URL with `fetch()`, the browser reports:

```text
Access to fetch at 'http://127.0.0.1:9090/api'
from origin 'http://127.0.0.1:8080'
has been blocked by CORS policy ...
```

Both outcomes **can be simultaneously true**. The API may have processed the request and sent a `200` response, yet the browser refuses to let JavaScript read the response because the server has not granted cross-origin access. `curl`, Postman, and most server-side HTTP clients **do not enforce browser CORS policies**.

This lesson belongs to the **Communication Testing** chapter of the **INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS** module. Throughout the HTTP request–response journey, URLs, methods, status codes, headers, bodies, protocol versions, and connections all matter; CORS adds a **browser** control layer over whether JavaScript can access responses from another origin. The goal is to test the full journey through a browser, distinguish CORS failures from HTTP/transport failures, and read the roles of request/response headers accurately.

After this lesson, you will be able to:

- Determine whether two URLs share the **same origin**, and when a browser requires CORS.
- Distinguish **simple/ordinary CORS requests**, **`OPTIONS` preflight**, **actual requests**, and **responses readable by JavaScript**.
- Verify `Access-Control-Allow-Origin`, headers permitting methods/headers, cookies/credentials, and exposed response headers.
- Reproduce the scenario where `curl` returns `200` while `fetch()` fails against a local Java server.
- Use DevTools and browser automation to isolate issues in preflight, gateways, APIs, caches, or other security policies.

## 1. What Is an Origin and Why Does the Browser Care?

An **origin** is defined by the triple **scheme + hostname + port**. Path, query string, and fragment are not part of the origin.

| URL A | URL B | Same origin? | Why? |
|---|---|---|---|
| `https://app.example.test/home` | `https://app.example.test/api/orders` | Yes | Same scheme, host, default port 443 |
| `https://app.example.test` | `http://app.example.test` | No | Different scheme |
| `https://app.example.test` | `https://api.example.test` | No | Different hostname |
| `http://127.0.0.1:8080` | `http://127.0.0.1:9090` | No | Different port |
| `https://api.example.test/v1?a=1` | `https://api.example.test/v2?a=2` | Yes | Different path/query does not create a new origin |
| `http://localhost:8080` | `http://127.0.0.1:8080` | No | Different hostname even if pointing to the same machine |

Browsers enforce the **Same-Origin Policy (SOP)** to restrict a document/script from origin A from reading private data from origin B. CORS (*Cross-Origin Resource Sharing*) is the mechanism using **HTTP headers** by which origin B permits JavaScript on origin A to access its responses.

Example:

```mermaid
sequenceDiagram
    participant JS as JavaScript @ 127.0.0.1:8080
    participant B as Browser
    participant API as API @ 127.0.0.1:9090
    JS->>B: fetch("http://127.0.0.1:9090/api")
    B->>API: GET /api + Origin: http://127.0.0.1:8080
    API-->>B: 200 + JSON + Access-Control-Allow-Origin
    alt CORS allows
        B-->>JS: Readable response
    else CORS denies
        B--xJS: CORS error / TypeError
    end
```

CORS controls **response access from JavaScript code inside a browser**. It is not an authentication protocol and does not guarantee dangerous requests will not reach the server. Some cross-origin requests are still sent before the browser blocks JavaScript from reading the response.

### Cross-Origin Differs from Cross-Site

**Cross-origin** compares exact scheme, host, and port. **Cross-site** in the `SameSite` cookie mechanism typically evaluates scheme and *registrable domain* (e.g. `example.test`), without distinguishing ports.

- `https://app.example.test` → `https://api.example.test`: **cross-origin**, yet typically **same-site**.
- `http://127.0.0.1:8080` → `http://127.0.0.1:9090`: **cross-origin**, yet **same-site** despite different ports.
- `https://app.example.test` → `https://payments.example-pay.test`: typically both **cross-origin** and **cross-site**.

This explains why **CORS** and **`SameSite`** cookies frequently appear in the same bug yet solve two distinct problems. When testing, record the page origin, API origin, and cookie configuration explicitly.

## 2. The Real-World Problem: API Returns 200 Yet `fetch()` Fails

Suppose a page is opened at:

```text
http://127.0.0.1:8080/
```

JavaScript calls:

```js
const response = await fetch("http://127.0.0.1:9090/api");
console.log(response.status);
console.log(await response.json());
```

The browser typically sends a request with browser-managed headers:

```http
GET /api HTTP/1.1
Host: 127.0.0.1:9090
Origin: http://127.0.0.1:8080
Accept: */*
```

If the API responds:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Content-Length: 11

{"ok":true}
```

both the JSON and HTTP framing are valid, yet the response **lacks `Access-Control-Allow-Origin`**. JavaScript is not permitted to read the response. In `fetch()`, the promise normally rejects with a `TypeError` instead of resolving to a `Response` with `status = 200`.

If the API also returns:

```http
Access-Control-Allow-Origin: http://127.0.0.1:8080
```

the browser permits JavaScript to access the response for a non-credentialed request violating no other policies.

**Two facts must always be recorded separately in test reports:**

1. **What did the server do?** Did it receive the request, and what HTTP code, body, and headers did it return?
2. **What did the browser expose to JavaScript?** Did it receive a valid `Response`, get blocked by CORS, or hit a connection/TLS/CSP error?

Never write "the API returned 0" when `fetch()` is blocked: code `0` in certain UIs or opaque responses **is not an HTTP status returned by the server**. Real network errors also cause `fetch()` to reject with `TypeError`, so combine the Network panel and console to determine the cause.

## 3. When Does the Browser Send a Preflight `OPTIONS`?

Not every cross-origin request triggers a preflight. The browser may send the **actual request** directly for requests satisfying *CORS-safelisted* criteria.

Common scenarios:

| JavaScript request | Preflight typically sent? | Explanation |
|---|---|---|
| `GET` with no custom non-safelisted headers | No | Method is in the safelisted group |
| Standard `HEAD` | No | Method is in the safelisted group |
| `POST` with `Content-Type: text/plain` and standard headers | No | Satisfies safelisted conditions in ordinary cases |
| `POST` with `Content-Type: application/x-www-form-urlencoded` | No | Safelisted content type |
| `POST` with browser-generated `Content-Type: multipart/form-data` | No, in ordinary cases | Safelisted content type, subject to other header/value limits |
| `POST` with `Content-Type: application/json` | **Yes** | `application/json` is not a safelisted content type |
| `PUT` or `DELETE` | **Yes** | Method is not safelisted |
| `GET` adding `Authorization` or `X-Client-Version` | **Yes** | Script-set header is not safelisted |
| `GET` with `credentials: "include"` and no custom headers | Not solely due to credentials | Browser-managed cookies do not automatically trigger preflight |

These are practical rules for ordinary `fetch()` requests. The Fetch standard specifies further details on header values and body handling; do not attribute every difference solely to the method.

### A Complete Preflight Exchange

JavaScript:

```js
await fetch("https://api.example.test/v1/orders", {
  method: "POST",
  headers: {
    "Content-Type": "application/json",
    "Authorization": "Bearer demo-token"
  },
  body: JSON.stringify({ cartId: "cart-17" })
});
```

From `https://app.example.test`, the browser may send a preflight:

```http
OPTIONS /v1/orders HTTP/1.1
Host: api.example.test
Origin: https://app.example.test
Access-Control-Request-Method: POST
Access-Control-Request-Headers: authorization,content-type
```

The server/gateway must allow the origin, method, and corresponding request headers:

```http
HTTP/1.1 204 No Content
Access-Control-Allow-Origin: https://app.example.test
Access-Control-Allow-Methods: GET, POST, OPTIONS
Access-Control-Allow-Headers: Authorization, Content-Type
Access-Control-Max-Age: 600
Vary: Origin, Access-Control-Request-Method, Access-Control-Request-Headers
```

Only if preflight succeeds does the browser send the actual request:

```http
POST /v1/orders HTTP/1.1
Host: api.example.test
Origin: https://app.example.test
Content-Type: application/json
Authorization: Bearer demo-token
Content-Length: 20

{"cartId":"cart-17"}
```

The actual response still needs CORS headers:

```http
HTTP/1.1 201 Created
Content-Type: application/json
Access-Control-Allow-Origin: https://app.example.test
Vary: Origin

{"orderId":"ord-901"}
```

**Preflight success does not replace CORS on the actual response.** If `OPTIONS` returns complete headers yet `POST` returns `201` without `Access-Control-Allow-Origin`, JavaScript is still blocked.

### Why Preflight Should Not Require an Active Login Session

By standard, preflight requests are sent **without user credentials** in ordinary cases. If a gateway enforces that every `OPTIONS` request must carry a cookie, session, or Bearer token, preflights easily receive `401/403` and actual requests are never sent.

This does not mean "disabling authentication for the API". The gateway should handle preflight per CORS rules; actual `POST/GET` requests must still authenticate, authorize, and validate inputs as usual.

### Preflight Caching

`Access-Control-Max-Age` allows the browser to cache preflight results for a duration; browsers may cap the maximum duration below the server's value. This is a **dedicated preflight cache**, distinct from ordinary HTTP caching of JSON responses.

When changing CORS configurations and `OPTIONS` no longer appears, test with a new origin/URL, unique data, or fresh browser profile; also inspect CDN/proxy caching layers. Do not conclude "the browser skipped preflight" from a single Network panel check.

## 4. Reading CORS Headers Accurately

| Header | Where? | Role to test |
|---|---|---|
| `Origin` | Browser-generated request | Indicates the origin requesting API access |
| `Access-Control-Request-Method` | Preflight request | Method the browser wants to use for the actual request |
| `Access-Control-Request-Headers` | Preflight request | Non-safelisted request headers needing permission |
| `Access-Control-Allow-Origin` | Preflight and actual responses | Which origin may read the response; a specific origin or `*` where permitted |
| `Access-Control-Allow-Methods` | Preflight response | Methods permitted during preflight |
| `Access-Control-Allow-Headers` | Preflight response | Headers permitted on the actual request |
| `Access-Control-Allow-Credentials` | Preflight and actual responses when using credentials | Must be `true` paired with an explicit origin for credentialed CORS requests |
| `Access-Control-Max-Age` | Preflight response | Hint for how long to cache the preflight result |
| `Access-Control-Expose-Headers` | Actual response | Allows JavaScript to read response headers beyond the default exposed list |
| `Vary: Origin` | Responses through HTTP caches | Prevents mixing responses with different ACAO values across origins |

**Header warning:** `Access-Control-Allow-Origin` does not accept a list like `https://a.test, https://b.test`. When multiple origins are valid, the server checks `Origin` against an allowlist and returns **one exact origin** matching the request. When responses vary by origin, include `Vary: Origin` and configure caching properly.

For preflights whose responses vary by `Access-Control-Request-Method` or `Access-Control-Request-Headers`, those fields may also need to be included in `Vary` on shared-cached responses.

## 5. Cookies, Credentials, and Wildcards

A cross-origin `fetch()` defaults to `credentials: "same-origin"`: under this default, the browser **does not send cookies to another origin**. If the API needs cookies on the target origin, code must typically specify:

```js
const response = await fetch("https://api.example.test/me", {
  credentials: "include"
});
```

For credentialed CORS requests, the response must look like:

```http
Access-Control-Allow-Origin: https://app.example.test
Access-Control-Allow-Credentials: true
Vary: Origin
```

The following configuration is **invalid when the browser sends a request with `credentials: "include"`**:

```http
Access-Control-Allow-Origin: *
Access-Control-Allow-Credentials: true
```

The browser will block JavaScript from reading the response. `*` is suitable only for non-credentialed access under CORS rules; you cannot "enable both" to permit cookies from every site.

### Cookies Remain Subject to Their Own Policies

Even when CORS permits access, cookies may still be withheld/not stored because:

- Cookie lacks or has mismatched `Domain`/`Path` for the URL.
- `Secure` requires a secure connection per browser rules.
- `SameSite=Lax`/`Strict` blocks cookies in certain **cross-site** contexts.
- Cross-site cookies typically require `SameSite=None; Secure` when allowed; browsers may still impose third-party cookie restrictions.
- User or browser blocks cookies, or the test profile holds stale cookie state.

**CORS is not CSRF protection.** A cross-site request can still be sent by the browser under certain conditions even if JavaScript cannot later read the response. State-changing APIs require proper anti-CSRF/authorization defenses alongside cookie policies; never treat "CORS locked down" as guaranteeing nobody can submit requests.

### Which Response Headers Can JavaScript Read?

Actual response example:

```http
HTTP/1.1 200 OK
Access-Control-Allow-Origin: https://app.example.test
Access-Control-Expose-Headers: X-Trace-Id
X-Trace-Id: trace-abcdef
Set-Cookie: session=demo; HttpOnly; Secure; SameSite=None

{"ok":true}
```

JavaScript:

```js
const r = await fetch("https://api.example.test/me", {
  credentials: "include"
});
console.log(r.headers.get("X-Trace-Id")); // readable if exposed
console.log(r.headers.get("Set-Cookie"));  // null: browser never exposes this header
```

Response headers like `Content-Type`, `Content-Length`, and `Cache-Control` belong to the default CORS-safelisted response headers readable under appropriate conditions. `Set-Cookie` is a *forbidden response-header name* for JavaScript and **cannot be exposed via `Access-Control-Expose-Headers`**.

## 6. Building a CORS Lab in Java

You need an environment where you know for certain **there are two distinct origins**. Below is a Java program serving:

- **Web page:** `http://127.0.0.1:8080/`.
- **API:** `http://127.0.0.1:9090/api?mode=good`.

The two addresses differ in port, making them cross-origin despite sharing the same machine. The program binds only to `127.0.0.1` and uses built-in **Java 17+** APIs with no external frameworks or dependencies.

Create a `CorsLab.java` file for hands-on practice:

```java
import com.sun.net.httpserver.HttpExchange;
import com.sun.net.httpserver.HttpServer;
import java.io.IOException;
import java.net.InetSocketAddress;
import java.nio.charset.StandardCharsets;

public class CorsLab {
    private static final String UI_ORIGIN = "http://127.0.0.1:8080";

    public static void main(String[] args) throws IOException {
        HttpServer ui = HttpServer.create(
                new InetSocketAddress("127.0.0.1", 8080), 0);
        HttpServer api = HttpServer.create(
                new InetSocketAddress("127.0.0.1", 9090), 0);

        ui.createContext("/", exchange -> {
            String html = """
                <!doctype html>
                <html lang="vi">
                  <meta charset="utf-8">
                  <title>CORS Lab</title>
                  <h1>CORS Lab</h1>
                  <p>Mo DevTools Console de chay cac lenh trong bai.</p>
                </html>
                """;
            byte[] body = html.getBytes(StandardCharsets.UTF_8);
            exchange.getResponseHeaders().set(
                    "Content-Type", "text/html; charset=utf-8");
            exchange.sendResponseHeaders(200, body.length);
            try (var out = exchange.getResponseBody()) {
                out.write(body);
            }
        });

        api.createContext("/api", CorsLab::handleApi);
        ui.start();
        api.start();
        System.out.println("UI:  " + UI_ORIGIN + "/");
        System.out.println("API: http://127.0.0.1:9090/api?mode=good");
    }

    private static void handleApi(HttpExchange ex) throws IOException {
        String query = ex.getRequestURI().getRawQuery();
        String mode = "good";
        if (query != null) {
            for (String part : query.split("&")) {
                if (part.startsWith("mode=")) {
                    mode = part.substring("mode=".length());
                }
            }
        }

        String origin = ex.getRequestHeaders().getFirst("Origin");
        var headers = ex.getResponseHeaders();
        headers.set("Cache-Control", "no-store");
        headers.set("Vary",
                "Origin, Access-Control-Request-Method,"
                        + " Access-Control-Request-Headers");

        if ("wildcard".equals(mode) || "badcred".equals(mode)) {
            headers.set("Access-Control-Allow-Origin", "*");
            if ("badcred".equals(mode)) {
                headers.set("Access-Control-Allow-Credentials", "true");
            }
        } else if ("wrong-origin".equals(mode)) {
            headers.set("Access-Control-Allow-Origin",
                    "http://127.0.0.1:7000");
        } else if (!"missing".equals(mode)
                && !"error-nocors".equals(mode)
                && UI_ORIGIN.equals(origin)) {
            headers.set("Access-Control-Allow-Origin", UI_ORIGIN);
            headers.set("Access-Control-Allow-Credentials", "true");
            headers.set("Access-Control-Expose-Headers", "X-Trace-Id");
        }

        if ("OPTIONS".equals(ex.getRequestMethod())) {
            if ("preflight-denied".equals(mode)) {
                ex.sendResponseHeaders(403, -1);
            } else {
                headers.set("Access-Control-Allow-Methods",
                        "GET, POST, OPTIONS");
                headers.set("Access-Control-Allow-Headers",
                        "Content-Type, Authorization, X-Client-Version");
                headers.set("Access-Control-Max-Age", "60");
                ex.sendResponseHeaders(204, -1);
            }
            ex.close();
            return;
        }

        String method = ex.getRequestMethod();
        if (!"GET".equals(method) && !"POST".equals(method)) {
            ex.sendResponseHeaders(405, -1);
            ex.close();
            return;
        }

        // Read body only in demo environment; no business logic.
        ex.getRequestBody().readAllBytes();

        String cookie = ex.getRequestHeaders().getFirst("Cookie");
        boolean cookieSeen =
                cookie != null && cookie.contains("labSession=demo");
        if ("cookie".equals(mode)) {
            headers.set("Set-Cookie",
                    "labSession=demo; HttpOnly; SameSite=Lax; Path=/");
        }

        boolean error = "error".equals(mode)
                || "error-nocors".equals(mode);
        headers.set("Content-Type", "application/json; charset=utf-8");
        headers.set("X-Trace-Id", "trace-demo-001");

        String json = "{\"ok\":" + (!error)
                + ",\"cookieSeen\":" + cookieSeen + "}";
        byte[] body = json.getBytes(StandardCharsets.UTF_8);
        ex.sendResponseHeaders(error ? 503 : 200, body.length);
        try (var out = ex.getResponseBody()) {
            out.write(body);
        }
    }
}
```

Compile and run (in the directory containing the file):

```bash
javac CorsLab.java
java CorsLab
```

Visit **`http://127.0.0.1:8080/` in a browser** and open Developer Tools → **Console**. Opening the page from port 8080 is critical: running snippets from `about:blank`, `file://`, or another origin yields different results and may send `Origin: null`.

The demo server provides modes:

| `mode` | API behavior |
|---|---|
| `good` | Returns exact origin; supports preflight, credentials, and exposes `X-Trace-Id` |
| `missing` | Omits `Access-Control-Allow-Origin` |
| `wrong-origin` | Sends ACAO for a different origin |
| `wildcard` | Sends `Access-Control-Allow-Origin: *` |
| `badcred` | Sends `*` simultaneously with `Access-Control-Allow-Credentials: true` |
| `preflight-denied` | Returns `403` for `OPTIONS` |
| `error` | Returns `503` **with** proper CORS |
| `error-nocors` | Returns `503` **without** ACAO |
| `cookie` | Sets an illustrative cookie and reports whether the cookie was received on the request |

Note: the server is intentionally simple; `Authorization` in tests is a dummy string and the server does not implement authentication. A real system must authenticate and authorize **after** preflight is handled properly, while controlling origin allowlists and methods per API. Do not expose this lesson server on public network interfaces.

## 7. Practicing in DevTools: Same API, Different Browser Outcome

Inside the **Console** of the `http://127.0.0.1:8080/` tab, define:

```js
const api = "http://127.0.0.1:9090/api";

async function checkCors(mode, options = {}) {
  try {
    const response = await fetch(
      api + "?mode=" + encodeURIComponent(mode),
      options
    );
    const body = await response.text();
    console.log({
      mode,
      status: response.status,
      ok: response.ok,
      type: response.type,
      traceId: response.headers.get("X-Trace-Id"),
      body
    });
  } catch (error) {
    console.log({
      mode,
      errorName: error.name,
      errorMessage: error.message
    });
  }
}
```

### 7.1. A GET Request Permitted by CORS

```js
await checkCors("good");
```

Expected: `status: 200`, `ok: true`, `type: "cors"`, JSON, and `traceId: "trace-demo-001"`. The browser received the actual response and allowed reading `X-Trace-Id` thanks to `Access-Control-Expose-Headers`.

Open the **Network** tab, enabling Preserve log if needed. Select the request to port 9090 and inspect **Request Headers** showing `Origin: http://127.0.0.1:8080`, and **Response Headers** showing `Access-Control-Allow-Origin: http://127.0.0.1:8080`. This GET normally does not generate an OPTIONS request.

### 7.2. HTTP 200 Yet Blocked by Browser Due to Missing CORS

```js
await checkCors("missing");
await checkCors("wrong-origin");
```

Expected: Console prints a CORS notice; `checkCors()` catches an error, typically `TypeError`. The Network panel may still show the actual request received **HTTP 200**.

Those are two separate facts:

- **Network HTTP response:** the server returned `200` and a body.
- **JavaScript access path:** blocked by the browser, providing no `Response` object to read `status` or `body`.

Try next:

```js
await checkCors("error");
await checkCors("error-nocors");
```

With `error`, JavaScript can read the `503` response, `response.ok === false`, and the error body. With `error-nocors`, the network response is still `503` yet JavaScript is blocked by CORS. Thus, a CORS error on screen can mask real HTTP 401/403/500/503 errors.

### 7.3. Preflight Triggered by `POST application/json`

```js
await checkCors("good", {
  method: "POST",
  headers: {
    "Content-Type": "application/json",
    "X-Client-Version": "1.0"
  },
  body: JSON.stringify({ itemId: 7 })
});
```

In Network, filter by `api` or `OPTIONS`. Expect two exchanges:

1. Browser sends `OPTIONS` with `Origin`, `Access-Control-Request-Method: POST`, and `Access-Control-Request-Headers` containing `content-type, x-client-version`.
2. After preflight succeeds, browser sends the actual `POST` and lets JavaScript read the JSON.

Browsers may use the preflight cache, so `OPTIONS` does not necessarily appear on every rerun. Use a distinct URL/query or fresh browser profile when proving preflight was sent.

### 7.4. Preflight Fails: Actual Request Is Not Sent

```js
await checkCors("preflight-denied", {
  method: "POST",
  headers: { "Content-Type": "application/json" },
  body: JSON.stringify({ itemId: 7 })
});
```

Expect `OPTIONS` to receive `403`. The browser aborts before issuing the actual `POST`. Check API/gateway logs to verify **no POST reached the handler** in this case. Seeing only a "CORS error" makes it very easy to mistakenly think the POST was sent and failed.

### 7.5. Wildcard and Credentials

Without credentials:

```js
await checkCors("wildcard");
```

Normally succeeds: `ACAO: *` allows requests not using credentials.

Instructing the browser to send credentials:

```js
await checkCors("wildcard", { credentials: "include" });
await checkCors("badcred", { credentials: "include" });
await checkCors("good", { credentials: "include" });
```

The first two requests are blocked because wildcards cannot be used with credentialed CORS requests. The `good` request is permitted by CORS due to the exact origin header and `Access-Control-Allow-Credentials: true`. CORS permission **does not by itself prove a cookie existed or was sent**.

### 7.6. Cookies: Checking Transmission, Receipt, and Readability

Using the demo cookie with `cookie` mode:

```js
// Optionally open a private tab or clear site data before this case.
await checkCors("cookie", { credentials: "include" });
await checkCors("cookie", { credentials: "include" });
```

If the browser permits storing cookies in this context, the first call returns `Set-Cookie`, and the next request sends `Cookie: labSession=demo`, flipping the JSON from `"cookieSeen":false` to `true`. Because the two origins differ only by **port** and remain same-site, `SameSite=Lax` works in this example. In true **cross-site** systems, cookie policies may differ.

Open Network → Cookies/Request Headers and Application/Storage to inspect. In JavaScript, `response.headers.get("Set-Cookie")` remains unreadable even when CORS succeeds. Do not mistake the cookie's absence from `Response.headers` for the cookie not being stored.

### 7.7. Trying `mode: "no-cors"` to Understand Its Limits

```js
const opaque = await fetch(api + "?mode=missing", {
  mode: "no-cors"
});
console.log(opaque.type);   // "opaque"
console.log(opaque.status); // 0 (not a real HTTP status)
console.log(await opaque.text()); // body unreadable as a JSON API
```

`mode: "no-cors"` **does not unlock CORS**. It executes the fetch in a restricted mode, producing an `opaque` response in many cases; JavaScript cannot read the body, status, or normal headers. Browsers also restrict methods/headers allowed in this mode. Never use it to "fix" an app that needs to read a JSON API.

## 8. Why Can `curl` or Postman Succeed?

From a terminal while the Java server is still running:

```bash
curl --include \
  'http://127.0.0.1:9090/api?mode=missing'
```

Expect HTTP `200` and the JSON body. `curl` does not restrict body reading under browser CORS rules.

Try adding an `Origin` header manually:

```bash
curl --include \
  -H 'Origin: http://127.0.0.1:8080' \
  'http://127.0.0.1:9090/api?mode=missing'
```

The result is still readable: adding `Origin` does not turn `curl` into a browser enforcing the Same-Origin Policy. Non-browser HTTP clients can send `Origin` for testing purposes; in web apps, `Origin` is browser-managed and ordinary JavaScript cannot set it arbitrarily.

Simulating a preflight request with `curl`:

```bash
curl --include --request OPTIONS \
  -H 'Origin: http://127.0.0.1:8080' \
  -H 'Access-Control-Request-Method: POST' \
  -H 'Access-Control-Request-Headers: content-type,x-client-version' \
  'http://127.0.0.1:9090/api?mode=good'
```

Expect status `204` and `Access-Control-Allow-*` headers. This is **server-side CORS contract testing**, useful for debugging configuration. Yet `curl` **will not decide** whether to send an actual POST based on the OPTIONS outcome; only browsers enforce that rule.

Sending a POST outside the browser:

```bash
curl --include \
  -H 'Content-Type: application/json' \
  --data '{"itemId":7}' \
  'http://127.0.0.1:9090/api?mode=missing'
```

Even with `application/json`, `curl` sends the POST directly without automatically issuing an `OPTIONS` preflight. Consequently, non-browser API client tests and web UI tests must be **two separate test layers**.

### What Does "It Works in Postman" Prove?

It proves that client could connect to the endpoint and process HTTP under the sent conditions. It **does not prove** browsers will accept `Access-Control-Allow-Origin`, send preflight properly, store cookies, expose response headers to JavaScript, or pass CSP.

Conversely, if `curl` also fails to connect, diagnose DNS, TLS, firewall, URL, method, or server errors before blaming everything on CORS.

## 9. Automating Tests with a Real Browser

When a pipeline needs to verify frontend CORS, use Playwright or Selenium running Chromium/Firefox/WebKit. The Playwright example below assumes `@playwright/test` is installed and `CorsLab` is running. Place the example in a test file in your practice project when needed.

```js
import { test, expect } from "@playwright/test";

test.beforeEach(async ({ page }) => {
  await page.goto("http://127.0.0.1:8080/");
});

test("GET with valid CORS allows JavaScript to read JSON", async ({ page }) => {
  const result = await page.evaluate(async () => {
    const response = await fetch(
      "http://127.0.0.1:9090/api?mode=good"
    );
    return {
      status: response.status,
      body: await response.json(),
      traceId: response.headers.get("X-Trace-Id")
    };
  });

  expect(result.status).toBe(200);
  expect(result.body.ok).toBe(true);
  expect(result.traceId).toBe("trace-demo-001");
});

test("GET missing CORS is blocked by browser", async ({ page }) => {
  const result = await page.evaluate(async () => {
    try {
      await fetch("http://127.0.0.1:9090/api?mode=missing");
      return "unexpected-success";
    } catch (error) {
      return error.name;
    }
  });

  expect(result).toBe("TypeError");
});

test("HTTP 503 with CORS still exposes status", async ({ page }) => {
  const result = await page.evaluate(async () => {
    const response = await fetch(
      "http://127.0.0.1:9090/api?mode=error"
    );
    return { status: response.status, ok: response.ok };
  });

  expect(result.status).toBe(503);
  expect(result.ok).toBe(false);
});

test("Credentialed request rejects ACAO wildcard", async ({ page }) => {
  const result = await page.evaluate(async () => {
    try {
      await fetch("http://127.0.0.1:9090/api?mode=wildcard", {
        credentials: "include"
      });
      return "unexpected-success";
    } catch (error) {
      return error.name;
    }
  });

  expect(result).toBe("TypeError");
});
```

The decisive step is calling `page.goto()` to the UI origin and then executing `fetch()` **inside `page.evaluate()`**. Using the test runner's standalone request API or a Java HTTP client outside the browser will not enforce the Same-Origin Policy and can yield false-green CORS tests.

In a complete test suite, add `OPTIONS` cases and verify the actual `POST` never reaches the server when preflight fails. Capture browser requests via Network events and cross-check backend logs. Control preflight caching so tests do not depend on prior request history in the same context.

## 10. CORS Testing Matrix for Real APIs

Each case should run **from the real UI origin** in a browser, inspecting Network and JavaScript outcomes. Use `curl` alongside to compare server responses.

| ID | Scenario | Expected outcome |
|---|---|---|
| **CORS-01** | Cross-origin GET from allowed origin | JavaScript reads status/body without CORS block |
| **CORS-02** | GET from origin outside allowlist | Browser denies response access; server does not echo arbitrary origin |
| **CORS-03** | GET missing ACAO despite HTTP 200 | `fetch()` rejects; Network may still show HTTP 200 |
| **CORS-04** | ACAO returns a different origin | Browser blocks response access |
| **CORS-05** | ACAO `*`, non-credentialed request | CORS permits per request rules |
| **CORS-06** | ACAO `*` with `credentials: "include"` | Browser blocks, even if server returns 200 |
| **CORS-07** | Explicit ACAO, ACAC `true`, credentials include | Browser permits reading response; check cookies separately |
| **CORS-08** | Explicit ACAO yet missing ACAC with include | Browser blocks |
| **CORS-09** | `POST application/json` | Valid preflight precedes actual POST if uncached |
| **CORS-10** | `PUT/DELETE` or `Authorization` header | Preflight requests the exact needed method/headers |
| **CORS-11** | `OPTIONS` gets 401/403/405 at gateway | Actual request prevented; fix preflight route/auth policy |
| **CORS-12** | Preflight allows origin but not method/header | Browser prevents actual request |
| **CORS-13** | Preflight succeeds, actual 201 lacks ACAO | Actual may have executed; JavaScript is still blocked |
| **CORS-14** | Actual 400/401/403/500/503 | API still emits proper CORS so UI reads error status/body per contract |
| **CORS-15** | Redirect 301/302/307/308 across hosts | Verify final route, method, auth, Origin, and CORS on relevant responses |
| **CORS-16** | `X-Trace-Id` unexposed/exposed | Header readable only when exposed appropriately |
| **CORS-17** | `Set-Cookie` on valid response | Cookie obeys browser policy; JavaScript cannot read Set-Cookie header |
| **CORS-18** | SameSite cookie across same-site/cross-site contexts | Cookie sent or blocked per context, independent of CORS |
| **CORS-19** | Two valid origins sharing CDN/cache | ACAO and content do not leak via cache key; `Vary: Origin` accurate |
| **CORS-20** | `Origin: null`, unknown origin, or HTTP/HTTPS mismatch | Rejects origins outside secure allowlist |
| **CORS-21** | Cached preflight | Behavior stays accurate across method/header/URL/allowlist changes; do not misinterpret missing OPTIONS |
| **CORS-22** | `mode: "no-cors"` | Opaque response prevents reading body/status as JSON API |
| **CORS-23** | Request blocked by CSP `connect-src` or mixed content | Distinguish these policies from server CORS responses |
| **CORS-24** | Real browser vs `curl` on same URL | Document enforcement differences; never conclude CORS passes from `curl` |

Not every service uses cookies or CDNs. Select cases matching your system, but always cover **allowed origins**, **rejected origins**, **preflight**, **HTTP error actual responses**, and **JavaScript outcomes**.

## 11. Failure Scenarios Commonly Misattributed to CORS

### 11.1. HTTP 401/403 Differs from "Browser Not Allowed to Read 401/403"

For an ordinary cross-origin request, an API can genuinely return:

```http
HTTP/1.1 401 Unauthorized
Content-Type: application/json
Access-Control-Allow-Origin: https://app.example.test
Vary: Origin

{"error":"unauthorized"}
```

The browser lets JavaScript read `status = 401` if CORS is valid. When a gateway returns `401` yet **drops the ACAO header**, the UI sees only a generic CORS error and cannot display an accurate business message. Configure CORS on **error response paths** in gateways, middleware, WAFs, and reverse proxies—not just `2xx` responses.

For preflight, it is different: an `OPTIONS 401` prevents the actual request from running. Check which request received 401 before applying a fix.

### 11.2. DNS/TLS/Network Errors Cannot Be Fixed with `Access-Control-Allow-Origin`

If DNS fails to resolve, the TLS certificate is invalid, the socket resets, or the gateway times out before responding, the browser may also raise `TypeError: Failed to fetch`. These errors **do not become CORS errors simply because they happened during a cross-origin fetch**. Check Network: did response headers arrive, what is the specific network error code, TLS path, and gateway log?

### 11.3. CSP, Mixed Content, and Extensions Can Block Requests First

If an HTTPS page attempts to call an insecure HTTP API, browsers typically apply mixed-content rules; if a page has CSP `connect-src 'self'`, fetching a cross-origin API can be denied before the request even leaves. Browser extensions or service workers can also alter behavior. A perfect ACAO response **cannot override** those other security policies.

### 11.4. Redirects Can Change URLs and CORS Conditions

An `/api` endpoint redirecting to `/login` on another hostname can alter the final hop's origin/URL/credentials unexpectedly. Browsers enforce CORS and redirects per the Fetch pipeline; certain post-preflight redirects or redirects carrying credentials in URLs are restricted. Inspect the **entire redirect chain** in Network, especially:

- Status `301/302/303/307/308`, `Location` header, and target scheme/host.
- Whether method/body is preserved per each redirect code.
- Whether `Authorization`/cookies are transferred per security policies.
- Whether the final response grants CORS to the UI origin.

Do not set `redirect: "manual"` to "dodge" CORS issues: browsers can return an opaque-redirect response that prevents JavaScript from reading `Location`.

### 11.5. CDNs Can Cache Wrong CORS Headers

Suppose a CDN caches a response with `Access-Control-Allow-Origin: https://app-a.example.test` and serves that same object to `https://app-b.example.test`. App B gets blocked even though B is valid. If responses vary by origin, include `Vary: Origin` and a compatible cache key. If responses contain personal data, also verify `Cache-Control`, cookies/auth, and data isolation: CORS does not replace cache control.

An even riskier bug is a backend reflecting **every** `Origin` without checking an allowlist while also allowing credentials. Then an untrusted page could be permitted by the browser to read a user's personalized response if cookies are attached. Emit ACAO only for explicitly authorized origins.

### 11.6. `Origin: null` Is Not an Option to "Allow Localhost"

Opaque sources such as certain `file://` documents, sandboxed iframes, or special URLs may send `Origin: null`. Never broadly allow `null` as a dev-environment workaround, because untrusted pages can also produce opaque origins. Instead, serve the UI over HTTP at a well-defined origin during development.

### 11.7. WebSockets, Navigations, and Embedded Resources Have Separate Rules

CORS governs many script-initiated requests and CORS-enabled resources, yet not every cross-origin browser activity triggers an `OPTIONS` preflight. Normal page navigations, embedded images, and `WebSocket` connections have separate semantics and policies. A WebSocket handshake may carry `Origin`, yet WebSockets are **not protected by fetch-style CORS preflight/ACAO checks**; the WebSocket server must validate `Origin` and authenticate explicitly. Do not infer WebSocket protection from fetch test results.

## 12. Workflow for Diagnosing a CORS Bug in Production

When the UI reports a CORS error, follow an observable chain of questions:

```mermaid
flowchart TD
    A["JavaScript fetch failed"] --> B{"Network shows request to API?"}
    B -- "No" --> C["Check CSP, mixed content, URL, and pre-network browser errors"]
    B -- "Yes" --> D{"Was there an OPTIONS preflight?"}
    D -- "Yes" --> E{"Did browser accept OPTIONS?"}
    E -- "No" --> F["Check Origin, allowed method/headers, OPTIONS 2xx, auth/WAF/gateway"]
    E -- "Yes" --> G["Inspect actual request"]
    D -- "No" --> G
    G --> H{"Did actual receive a complete HTTP response?"}
    H -- "No" --> I["Check DNS/TLS/timeout/stream/network"]
    H -- "Yes" --> J{"Do ACAO/ACAC match origin and credentials?"}
    J -- "No" --> K["Fix CORS config at response-emitting layer, including 4xx/5xx"]
    J -- "Yes" --> L["Inspect status, body, auth/cookies, redirects, and app parser"]
```

**Concrete steps:**

1. Confirm the URL open in the address bar. Record the exact origin (scheme, hostname, port); do not swap `localhost` and `127.0.0.1` interchangeably.
2. In DevTools → Network, select the failed request. Record method, URL, request `Origin`, preflight headers, and actual status if present.
3. If `OPTIONS` occurred, inspect the **OPTIONS response** first. On preflight failure, the actual request may never have run.
4. If preflight passed or was not required, inspect the **actual response**. Check ACAO/ACAC, redirects, `401/403/5xx`, and body.
5. Use `curl` to simulate individual HTTP requests and verify what headers the server/gateway returns; then **re-verify in a browser**.
6. Check cookies, `SameSite`, `credentials`, CSP, and caching if symptoms are not explained by ACAO alone.
7. After fixing, retest with a profile or URL with controlled cache state. Verify both success and error paths emit valid CORS headers.

### Recording the Bug in a Report

A diagnostically useful CORS bug report should contain at minimum:

```text
UI origin:        https://app.example.test
API URL:          https://api.example.test/v1/orders
Browser:          Chromium, test version
Fetch:            POST, Content-Type: application/json,
                  credentials: include
Preflight:        OPTIONS 401 at gateway
Actual request:   Not sent
Console:          CORS preflight failure
Curl observation: OPTIONS with same Origin also receives 401
Expected:         OPTIONS 204 with ACAO=UI origin,
                  ACAM containing POST, ACAH containing Content-Type,
                  ACAC=true per contract
Owner to fix:     Gateway / preflight routing
```

Avoid logging live tokens or user cookie values in test logs. Sensitive headers can be redacted; simply state the header name and presence/absence.

## 13. Practice Exercises

### Exercise A — Preflight Gets `401`

The frontend at `https://app.example.test` calls `POST https://api.example.test/orders` with `Content-Type: application/json` and a Bearer token. Network shows `OPTIONS 401` and no `POST`.

**Question:** Is the token wrong? What should you change to test?

**Hint:** You cannot conclude the token is wrong yet, because preflight normally omits Authorization tokens. Check gateway/auth rules for `OPTIONS` and responses ACAO/ACAM/ACAH; the actual POST must still be authenticated.

### Exercise B — `curl` Gets 200 Yet Browser Sees CORS

`curl -i https://api.example.test/me` returns `200`. A browser from the app origin receives 200 in Network yet `fetch()` rejects with `TypeError`; the response lacks ACAO.

**Question:** The API processed correctly, so why can't the UI use it?

**Hint:** SOP/CORS governs browser read access. The server must grant the right `Access-Control-Allow-Origin` for the UI; `curl` does not enforce that policy.

### Exercise C — ACAO Present, Yet Cookie Not Sent

The response has `Access-Control-Allow-Origin: https://app.example.test`, yet the API receives no session cookie when the UI calls from another origin.

**Question:** Where should you check?

**Hint:** `fetch credentials`, `Access-Control-Allow-Credentials`, `SameSite`/`Secure`/`Domain`/`Path` attributes, browser cookie restrictions, and whether the two origins are same-site or cross-site.

### Exercise D — API Returns 503 Yet UI Reports CORS

The gateway emits `503` when upstream dies without adding ACAO. The UI displays only "Failed to fetch".

**Question:** What should you test after fixing?

**Hint:** Ensure the gateway still emits valid CORS headers on error responses so JavaScript sees `status = 503`. Do not turn 503 into 200; the UI must distinguish server errors from CORS errors.

### Exercise E — Adding `mode: "no-cors"` Makes the Promise Resolve

A developer fixes the error with:

```js
const r = await fetch("https://api.example.test/me", {
  mode: "no-cors"
});
console.log(r.status); // 0
```

**Question:** Why does the UI still fail to display account information?

**Hint:** Opaque responses prevent JavaScript from reading status/body/headers. Configure the API's CORS headers properly and ensure credentials/cookies if needed.

### Exercise F — Cache Serves ACAO Belonging to Another Origin

A CDN serves two allowed UI origins: `https://admin.example.test` and `https://app.example.test`. App gets blocked frequently right after Admin calls the same API first.

**Question:** What do you suspect?

**Hint:** The cache is returning ACAO intended for another origin. Check the allowlist, `Vary: Origin`, and how the CDN constructs cache keys. Separate personal data from shared caches per appropriate policy.

## 14. CORS Testing Completion Checklist

A CORS test suite meets requirements when evidence exists for these criteria:

- **Origins precisely defined:** scheme, hostname, and port of UI and API are explicitly documented.
- **Real browser used:** verifies what JavaScript can actually read, not solely `curl`/Postman responses.
- **Both request branches covered:** non-preflight requests and `OPTIONS`-preflighted requests triggered by method/headers/content type.
- **Both preflight and actual responses checked:** origin, allowed methods/headers, credentials, exposed headers, and error paths.
- **Cookies verified independently:** `credentials`, `SameSite`, `Secure`, `Domain`, `Path`, and browser state are observed.
- **No overly permissive settings:** never reflect untrusted origins, never combine `*` with credentials, never treat CORS as auth/CSRF defense.
- **Real HTTP errors tested:** `401/403/503` must be readable by JavaScript when required by contract; never emit CORS headers only on `2xx`.
- **Caching, redirects, and gateways tested:** CORS remains accurate along real routes, on preflight cache hits, and on intermediary-generated responses.
- **Failures distinguished:** DNS/TLS, CSP, mixed content, CORS, HTTP status, and JSON/business validation are never lumped together.
- **Reproducible:** request headers, response headers, preflight/actual statuses, console, Network, and test page origin are recorded.

Key takeaway: **Non-browser HTTP clients verify whether an API returns a response; browsers additionally decide which origin's JavaScript is allowed to read that response.** A CORS test suite is complete only when it verifies both network responses and actual JavaScript outcomes from the right UI origin.
