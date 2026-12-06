# Why Java or curl Requests Succeed While Browsers Report CORS Errors

> **Chapter: Origins and CORS**  
> **Focus:** The same API can return HTTP `200 OK` to `curl` or a Java program, yet `fetch()` on a web page reports a CORS error. To explain this phenomenon, separate **the server processing HTTP** from **the browser allowing JavaScript to read the response**.

## 1. Scenario: API returns JSON, yet the web page cannot read it

Suppose a web page runs at `https://app.example.test` and an API runs at `https://api.example.test`. A developer tests directly:

```bash
curl -i https://api.example.test/v1/products
```

The server returns:

```http
HTTP/1.1 200 OK
Content-Type: application/json

{"products":[{"id":1,"name":"Keyboard"}]}
```

Similarly, a Java application calls the API with `HttpClient`:

```java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;

public class ApiClient {
    public static void main(String[] args) throws Exception {
        HttpClient client = HttpClient.newHttpClient();
        HttpRequest request = HttpRequest.newBuilder()
                .uri(URI.create("https://api.example.test/v1/products"))
                .GET()
                .build();

        HttpResponse<String> response = client.send(
                request, HttpResponse.BodyHandlers.ofString());

        System.out.println(response.statusCode());
        System.out.println(response.body());
    }
}
```

Yet code running **inside a web page** fails:

```javascript
fetch("https://api.example.test/v1/products")
  .then(response => response.json())
  .then(console.log)
  .catch(console.error);
```

The console may show a message like:

```text
Access to fetch at 'https://api.example.test/v1/products'
from origin 'https://app.example.test' has been blocked by CORS policy:
No 'Access-Control-Allow-Origin' header is present...
```

There is no contradiction: the server **was able to process and return an HTTP response**; the browser **prevented JavaScript on a different origin from reading that response** because the server had not granted permission via CORS. The console error message is an expression of browser-side security policy, and does not by itself prove the server returned `4xx` or that the API went down.

## 2. Origin and the Same-Origin Policy

An **origin** is defined by the URL's **scheme + hostname + port** tuple. Path and query string are not part of this tuple.

| Currently open page | Target URL | Same origin? | Reason |
|---|---|---|---|
| `https://app.example.test` | `https://app.example.test/api` | Yes | Same scheme, host, default port `443` |
| `https://app.example.test` | `https://api.example.test/data` | No | Different hostname |
| `https://app.example.test` | `http://app.example.test/data` | No | Different scheme `https`/`http` |
| `http://localhost:3000` | `http://localhost:8080/api` | No | Different port `3000`/`8080` |
| `https://app.example.test/a` | `https://app.example.test/b?x=1` | Yes | Only path/query differ |

Browsers enforce the **Same-Origin Policy (SOP)** to restrict a document or script on origin A from accessing data from origin B. Without access controls, a malicious page could exploit a user's active login session to read sensitive data from other sites.

**Cross-Origin Resource Sharing (CORS)** is a mechanism using HTTP headers for the server to inform the browser **which origins are permitted to read responses via browser APIs such as `fetch()` and `XMLHttpRequest`**. CORS does not replace HTTP, nor is it a user authentication mechanism.

Key points:

- `curl` is a command-line HTTP client; Java's `HttpClient` is an application-side HTTP client. Neither client **enforces browser CORS**. They can send requests and read whatever responses the server chooses to return.
- JavaScript running on a web page is bound by **browser** policies. JavaScript calling `fetch()` can receive a CORS error even when the request reached the server and the server returned data.
- The server can still reject any client through authentication, authorization, firewalls, rate limiting, or business rules. Not being blocked by CORS **does not** mean permission to access all resources.

```mermaid
flowchart TD
    A[JavaScript on app.example.test] --> B[Browser sends HTTP request]
    B --> C[API at api.example.test]
    C --> D[HTTP response and CORS headers]
    D --> E{Browser checks CORS}
    E -->|Valid| F[JavaScript reads allowed status, headers, body]
    E -->|Invalid| G[JavaScript blocked from reading response]
    H[curl or Java HttpClient] --> I[API returns response per HTTP and server rules]
```

One important note: CORS primarily controls permission to **read results from JavaScript**. It does not block all cross-origin requests. For example, HTML forms or certain resources like images can be submitted/loaded by the browser under their own rules, while access to content from JavaScript remains restricted.

## 3. Successful HTTP responses can still be blocked from reading

For the plain `GET` request at the beginning, the browser typically sends a request like:

```http
GET /v1/products HTTP/1.1
Host: api.example.test
Origin: https://app.example.test
Accept: */*
```

`Origin` indicates the origin of the request-initiating context. The browser manages this header automatically; ordinary JavaScript cannot arbitrarily assign `Origin` via `fetch()`.

If the API returns `200 OK` and JSON **without** an appropriate CORS header, the browser does not pass the body to the JavaScript calling `fetch()`. For requests that do not require preflight, the request **may still have been sent completely to the server**, even when JavaScript receives an error.

When the API wants to permit `https://app.example.test`, the response can be:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Access-Control-Allow-Origin: https://app.example.test
Vary: Origin

{"products":[{"id":1,"name":"Keyboard"}]}
```

At this point the browser inspects `Access-Control-Allow-Origin`, finds the origin matches, and lets `fetch()` read the response (assuming no other security policy intervenes). The `Vary: Origin` header is necessary when the server varies the allowed value by `Origin`, so intermediary caches do not serve the wrong response across origins.

### Three outcome layers to distinguish

| Layer | Question | Example outcomes |
|---|---|---|
| Network and protocol | Can connectivity, TLS, and HTTP exchange occur? | Connection succeeded; or DNS/TLS/timeout error |
| Server processing | Which status and body did the API decide? | `200`, `401`, `403`, `500`; JSON or HTML |
| Browser read permission | Does SOP/CORS let JavaScript see the response? | Readable `Response`; or `fetch()` rejected with a CORS error |

For example, the API returns `401 Unauthorized` yet omits CORS headers on the error branch. `curl` sees `401` clearly; the browser may report only CORS and JavaScript cannot read the detailed status/body. Conversely, if CORS is valid, `fetch()` **does not automatically reject on HTTP `401`/`500`**: application code must inspect `response.ok` or `response.status`.

```javascript
async function loadProducts() {
  try {
    const response = await fetch("https://api.example.test/v1/products");
    if (!response.ok) {
      throw new Error(`API returned HTTP ${response.status}`);
    }
    return await response.json();
  } catch (error) {
    // Could be network, CORS, or the application error thrown above.
    console.error(error);
  }
}
```

## 4. Why does the browser sometimes send OPTIONS first?

Not every cross-origin request has a preflight. The browser decides whether a pre-check is needed based on **method, headers, and certain request conditions**. A common term is *simple request* (a request meeting CORS-safelisted conditions), though the specification defines it via a concrete set of rules.

An ordinary `GET` without custom headers outside the safelist usually **has no preflight**. `HEAD` and `POST` can also skip preflight if they meet the conditions, such as `POST` using `Content-Type: application/x-www-form-urlencoded`, `multipart/form-data`, or `text/plain` without non-safelisted headers. `POST` using JSON (`Content-Type: application/json`), requests with `Authorization`, or requests using `PUT`, `PATCH`, or `DELETE` typically **require preflight**.

For example, the web page sends:

```javascript
fetch("https://api.example.test/v1/orders", {
  method: "POST",
  headers: {
    "Content-Type": "application/json",
    "Authorization": "Bearer <access-token>"
  },
  body: JSON.stringify({ productId: 1, quantity: 2 })
});
```

Before sending the real `POST`, the browser may send:

```http
OPTIONS /v1/orders HTTP/1.1
Host: api.example.test
Origin: https://app.example.test
Access-Control-Request-Method: POST
Access-Control-Request-Headers: authorization,content-type
```

The server returns an approving preflight response:

```http
HTTP/1.1 204 No Content
Access-Control-Allow-Origin: https://app.example.test
Access-Control-Allow-Methods: GET, POST, OPTIONS
Access-Control-Allow-Headers: authorization, content-type
Access-Control-Max-Age: 600
Vary: Origin
```

Once the preflight check succeeds, the browser sends the actual `POST`. **The `POST` response must still contain a valid `Access-Control-Allow-Origin`**; succeeding at the `OPTIONS` step does not automatically grant permission to read subsequent responses.

```mermaid
sequenceDiagram
    participant JS as JavaScript (app.example.test)
    participant B as Browser
    participant API as API (api.example.test)
    JS->>B: fetch POST JSON + Authorization
    B->>API: OPTIONS + Origin + Access-Control-Request-*
    API-->>B: 204 + Access-Control-Allow-*
    alt Preflight approved
        B->>API: POST + Origin + JSON
        API-->>B: HTTP response + CORS headers
        B-->>JS: Response if response CORS is valid
    else Preflight not approved
        B-->>JS: CORS error (actual POST not sent)
    end
```

If the server returns `404`, `403`, an unsupported redirect in that context, or omits required headers when handling `OPTIONS`, the browser will not send the actual request under the failed-preflight flow. This is a common cause of **`curl -X POST` or Java POST succeeding while browser POST fails**: those two HTTP clients do not automatically run and evaluate a preflight step like a browser.

`Access-Control-Max-Age` lets the browser cache the preflight result for a period of time, subject to browser limits. Hence not seeing `OPTIONS` on every call does not prove preflight never occurred.

## 5. Using curl to inspect CORS properly

The `curl` command does not send `Origin` by default and does not enforce browser read-blocking decisions. You can **intentionally send `Origin` to inspect which headers the server returns**, yet `curl` will still display the response even when CORS configuration is wrong.

Checking the actual request response:

```bash
curl -i 'https://api.example.test/v1/products' \
  -H 'Origin: https://app.example.test'
```

Simulating the **HTTP contents of a preflight** (not simulating browser blocking):

```bash
curl -i -X OPTIONS 'https://api.example.test/v1/orders' \
  -H 'Origin: https://app.example.test' \
  -H 'Access-Control-Request-Method: POST' \
  -H 'Access-Control-Request-Headers: authorization,content-type'
```

When reading the output, cross-check:

| Response header | Role |
|---|---|
| `Access-Control-Allow-Origin` | Allows a specific origin, or `*` when applicable conditions permit |
| `Access-Control-Allow-Methods` | Methods permitted in **preflight checks** |
| `Access-Control-Allow-Headers` | Request headers permitted in **preflight checks** |
| `Access-Control-Allow-Credentials` | Allows the browser to expose the response for `credentials: "include"` requests when other CORS conditions hold |
| `Access-Control-Max-Age` | Suggested duration to cache preflight results |
| `Access-Control-Expose-Headers` | Lets JavaScript read additional **response headers** outside the CORS-safelisted list |
| `Vary: Origin` | Preserves per-origin response variants across HTTP caches |

Do not confuse `Access-Control-Allow-Headers` with `Access-Control-Expose-Headers`: the former determines **which request headers can be sent** after preflight; the latter determines **which response headers JavaScript can read**. For example, if JavaScript needs to read the `X-Request-Id` response header, the server can add `Access-Control-Expose-Headers: X-Request-Id`.

`curl` output is evidence of **the server's HTTP response** for a specific set of request headers, not final proof that the browser will accept the request. To verify end-to-end, you still need to run `fetch()` on a web page with the right origin and inspect DevTools.

## 6. Credentials: cookies and Authorization add extra requirements

When needing to send cookies or browser-managed credentials, the frontend can use:

```javascript
fetch("https://api.example.test/v1/account", {
  credentials: "include"
});
```

For a cross-origin request in `credentials: "include"` mode, for JavaScript to read the response, the server must send a **specific origin** and permit credentials:

```http
Access-Control-Allow-Origin: https://app.example.test
Access-Control-Allow-Credentials: true
Vary: Origin
```

You cannot use the following pair to grant access for a request in `include` mode:

```http
Access-Control-Allow-Origin: *
Access-Control-Allow-Credentials: true
```

Wildcard `*` is invalid in this case. If the server has multiple valid origins, it should validate the origin against an **allowlist**, return **the single matching origin**, and add `Vary: Origin`; never blindly reflect every incoming `Origin` value.

Beyond CORS, cookies also follow cookie rules and browser privacy policies. `credentials: "include"` does not guarantee cookies will be sent: it also depends on domain, path, `Secure`, `SameSite`, and third-party cookie policies. The concepts **cross-origin** and **cross-site** also differ; different ports are already cross-origin, yet not necessarily cross-site.

An `Authorization` header attached by JavaScript to a request typically causes the browser to run a preflight; the server must allow `authorization` in `Access-Control-Allow-Headers` if it wants to accept that request. The `Access-Control-Allow-Credentials` header is not a substitute for server-side authentication or authorization.

## 7. Quick diagnostic matrix: same API, three client types

| Scenario | `curl`/Java HTTP client | `fetch()` on another origin |
|---|---|---|
| `GET` returns `200` but lacks `Access-Control-Allow-Origin` | Reads `200` and body | Request was likely sent, yet JavaScript cannot read the body |
| `GET` returns `401` but lacks CORS headers | Clearly sees `401` | May see only a CORS error, unable to obtain status `401` |
| `POST` JSON, preflight `OPTIONS` rejected | Sends `POST` directly if coded that way | Does not send actual `POST` after failed preflight |
| Valid CORS, API returns `403` | Sees `403` | Reads `Response.status === 403`; still not granted access |
| Valid CORS, API returns `200` | Reads response | Reads response, unless blocked by other checks |

Common flawed workarounds:

- **Putting `Access-Control-Allow-Origin` on the request from the frontend:** this is a **response header returned by the server**; the frontend adding it grants no permission and often triggers an unintended preflight.
- **Using `fetch(..., { mode: "no-cors" })` to "fix" the error:** this produces an **opaque** response where applicable, preventing JavaScript from reading the needed status, headers, or body. It does not solve calling an API to get JSON.
- **Disabling browser security or installing an extension to bypass CORS:** hides misconfiguration and does not fix errors in real user environments.
- **Concluding the server's CORS is right just because `curl` works:** `curl` does not evaluate this policy; you must inspect the request `Origin`, preflight, and headers on the actual response.

## 8. Workflow for investigating CORS errors in real projects

1. **Identify both origins.** Note the exact scheme, hostname, and port of the page and API. For instance, `http://localhost:5173` calling `http://localhost:8080` is cross-origin despite being on the same machine.
2. **Open DevTools → Network and Console.** See which request failed, whether the URL redirected, which network/HTTP status appears, and whether `OPTIONS` preceded the main request.
3. **Check `Origin` on the request and `Access-Control-Allow-Origin` on the response.** The header must match. With `credentials: "include"`, also check `Access-Control-Allow-Credentials: true` and ensure `*` is not returned.
4. **If preflight occurred, inspect `OPTIONS` separately.** Compare `Access-Control-Request-Method` and `Access-Control-Request-Headers` with `Access-Control-Allow-Methods` and `Access-Control-Allow-Headers`. Authentication middleware, gateways, reverse proxies, or OPTIONS routing can fail before the real request is sent.
5. **Check both the real request's response and error branches.** CORS headers might be right on `200` yet missing on `401`, `403`, `500`, or proxy-generated responses. CORS configuration must apply consistently to responses the frontend must handle.
6. **Cross-check using `curl` with matching headers.** Inspect HTTP headers and status. If needed, test both `OPTIONS` and the actual method to isolate the server layer; then re-verify in the browser.
7. **Distinguish CORS from other errors.** DNS, TLS, dropped connections, mixed content (an HTTPS page calling a blocked HTTP resource), Content Security Policy, redirects, or blocked cookies can all cause `fetch()` to fail. Read Console and Network messages to pinpoint the cause instead of labeling every `TypeError: Failed to fetch` as CORS.

On the server side, the configuration principle is: recognize trusted origins, handle preflight when needed, emit accurate CORS headers on actual responses, and never widen access arbitrarily. A conceptual origin check:

```text
allowedOrigins = {"https://app.example.test", "https://admin.example.test"}

if request.Origin in allowedOrigins:
    response.Access-Control-Allow-Origin = request.Origin
    response.Vary = "Origin"

if request is CORS preflight:
    check proposed method and request headers
    if permitted: return appropriate Access-Control-Allow-Methods/Headers
```

This is illustrative logic, not a complete framework configuration snippet. In Java/Spring applications or systems behind an API gateway, place configuration at the layer that actually handles requests and ensure security filters do not mistakenly block valid preflights.

## 9. CORS is not a firewall or authorization mechanism

A Java program or `curl` command can attach on its own:

```bash
curl -i 'https://api.example.test/v1/products' \
  -H 'Origin: https://app.example.test'
```

The `Origin` value in that command **does not prove** the client is actually running from that web page. Therefore, never use CORS or the `Origin` header as identity proof to hand out sensitive data to anyone calling the API. The server still needs independent authentication and authorization.

CORS also **does not automatically prevent CSRF** (Cross-Site Request Forgery). Certain cross-origin requests, such as form submissions, can be sent to the server even when JavaScript on the attacking page cannot read the response. For state-changing operations, the server still needs appropriate CSRF defenses such as CSRF tokens, proper `SameSite` cookies, and origin verification per application design.

If a backend truly needs to restrict `curl`, Java clients, and all other clients, it must enforce controls **at the server or infrastructure layer**—it cannot rely on CORS. CORS answers the question **"Does the browser let JavaScript on origin A read the response from origin B?"**, whereas authentication/authorization answers **"Is the caller permitted to access this data or perform this action?"**.

## 10. Check your understanding

**Scenario A.** A cross-origin `GET` returns `200 OK` and JSON without `Access-Control-Allow-Origin`; DevTools shows the request reached the server. `curl` reads the JSON. Why does `fetch()` fail?

**Answer:** The GET request could be sent and the server returned `200`, yet the CORS check on the **response** failed so JavaScript was not allowed to read the result.

**Scenario B.** Frontend sends JSON `POST` with `Authorization`; the server handles POST fine yet returns `404` for `OPTIONS`. Why is POST absent from server logs when called from the browser?

**Answer:** The browser requires preflight. `OPTIONS` was not approved, so the browser did not send the actual POST. Java/curl can send POST directly without running this preflight check.

**Scenario C.** The API returns `Access-Control-Allow-Origin: *` and `Access-Control-Allow-Credentials: true`. The page calls `fetch(url, { credentials: "include" })`. Can the result be read?

**Answer:** Not under CORS. For credentials mode `include`, `Access-Control-Allow-Origin` must be a specific allowed origin, not `*`; the server must also return `Access-Control-Allow-Credentials: true`, and the browser still enforces relevant cookie policies.

**Scenario D.** The API fixed CORS properly, yet the user lacks permission so the server returns `403` with valid CORS headers. What does the frontend receive?

**Answer:** `fetch()` receives a `Response` object with `status = 403`; the application must handle the HTTP error. Valid CORS only permits reading the response details, and does not turn `403` into `200`.

**Remember:** When `curl`/Java succeeds yet the browser reports CORS, trace **origin → whether preflight occurs → CORS headers of the actual response → credentials → authentication rules**. Clearly separate how HTTP is processed from whether the browser allows JavaScript to read the response.
