# Observing HTTP with the Browser's Network Tool

A web page displaying "Failed to load data" does not mean the server returned HTTP `500`. The request might never have been sent, might have been blocked by CORS, canceled midway, answered with a `200 text/html` login page instead of JSON, or fulfilled from cache. The **Network** tab in browser Developer Tools lets you inspect the requests and responses handled by the browser, distinguishing protocol, transport, configuration, and application logic issues.

This lesson belongs to the **Observability and Diagnostics** chapter of the **INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS** module. The goal is to practice tracing the HTTP request–response journey via URL, method, status code, headers, body, HTTP version, and connections, while accurately reading caching, redirects, content negotiation, and transport failures in the browser. All `example.test` addresses and log samples in this lesson are illustrative examples.

## 1. Capture the Right Session Before Analyzing

In Chrome or Microsoft Edge, open Developer Tools with `F12` or `Ctrl+Shift+I` (on macOS, typically `Cmd+Option+I`) and select the **Network** tab. Firefox also provides a Network tab in Developer Tools. Safari requires enabling developer tools in its settings before opening Web Inspector. Button names, positions, and columns may vary by browser and version, but the observation workflow remains the same.

1. **Open Network before reproducing the error.** Verify the recording button is active. Requests fired before Network starts capturing may lack complete details.
2. **Clear old records**, then perform a single specific action: load the page, click "Save", search, or sign in. Note the timestamp and visible UI result.
3. **Enable Preserve log** when the action triggers navigation, login, redirects, or a new page. Otherwise, the request list may be cleared on page transitions.
4. **Leave caching in its normal state on the first pass.** Afterward, you can run another pass with **Disable cache** for comparison. Depending on the browser, this option only applies while DevTools is open and does not bypass every caching mechanism, such as service workers.
5. **Control test conditions:** same account, URL, query, method, connection, cache state, and wait time. If Network throttling or offline simulation is enabled, document it explicitly; otherwise restore normal settings before drawing conclusions.

Do not enable multiple emulation modes and assume the results represent real users. **Hard reload**, incognito tabs, disabling cache, bypassing service workers, or using a different account can all alter the request path.

### Distinguish Three Time Intervals

- **User interaction time:** from clicking the button until the UI displays the result; includes JavaScript and rendering.
- **Request time in Network:** from when the browser begins processing the request until the request completes or fails, within the tool's scope.
- **Server-side processing time:** the portion recorded by the server/gateway; do not equate it with TTFB or total client-observed time.

When investigating slowness, clarify which interval is being measured before comparing numbers.

## 2. Reading the Network Table: What Each Column Answers

After performing an action, Network lists resources: HTML documents, stylesheets, scripts, images, fonts, API requests, WebSockets, and others. You can filter by **Fetch/XHR**, **Doc**, **JS**, **CSS**, **Img**, or enter a URL substring; choose **All** when looking for missing requests. These filters are DevTools presentation categories, not official HTTP status groups.

| Common column | How to read it | Pitfalls to avoid |
|---|---|---|
| **Name / URL** | Resource name, path, or full URL | Two rows with the same name can still differ in query, method, or host |
| **Status** | HTTP status (`200`, `304`, `404`, `500`) or browser state (canceled, blocked...) | A "failed" row did not necessarily receive an HTTP status |
| **Type** | Document, fetch, xhr, script, image, websocket... | Tool-inferred type; does not replace `Content-Type` |
| **Initiator / Cause** | What triggered the request: HTML parser, script, redirect, call stack... | Initiator is the client-side trigger, not the origin server handling it |
| **Size / Transferred** | Transferred size or cache source as reported by the tool | Compressed size on the wire differs from decoded resource size |
| **Time / Duration** | Time taken to execute the request | Do not equate directly with server processing time |
| **Waterfall** | Timeline of requests relative to one another | Parallel request durations cannot be summed to get total page load time |

One row typically represents one request; however, browsers may display a redirect chain across multiple rows or group redirect details inside a single request view. To see how many actual HTTP hops occurred, inspect URL, status, `Location`, **Redirects/Timing**, and related requests.

### Selecting the Right Request Among Hundreds of Rows

Suppose a user clicks "View orders" and the app calls `GET /api/orders?page=1`. Filter by `orders`, then verify **method**, **host**, **query**, **Initiator**, and the click timestamp. If the table shows multiple requests with the same path (polling, retries, prefetch), select the exact attempt that caused the issue. Identical resource names do not guarantee they are the same HTTP request.

## 3. Reading Headers, Payload, Preview, and Response Details

Click a request to view its detail tabs. Tab names and layouts vary across Chrome, Edge, Firefox, and Safari.

### General: URL, Method, Status, and Connection

Commonly displayed information includes:

- **Request URL:** the target URL the browser used for this request. Check scheme (`http` vs `https`), host, port, path, and query.
- **Request Method:** `GET`, `POST`, `PUT`, `PATCH`, `DELETE`, `OPTIONS`, `HEAD`, etc. Method determines request semantics and affects caching, preflight, and redirects.
- **Status Code:** the response code for the inspected hop, if an HTTP response was received. Do not use the final request's status to infer the status of earlier redirect hops.
- **Remote Address:** the peer IP address observed for the connection, when provided by the browser. This may be a CDN, proxy, or gateway IP, not the origin application server's IP.
- **Protocol:** may show `http/1.1`, `h2`, or `h3`. HTTP/2 and HTTP/3 transmit headers via binary frames/streams and do not use text status lines like HTTP/1.1 examples.

For instance, a browser request over HTTP/2 may be displayed in DevTools with `:method`, `:scheme`, `:authority`, `:path` (pseudo-headers). These are not literal HTTP/1.1 header lines; the DevTools UI renders them from the underlying protocol.

### Request Headers: What Did the Client Send?

Diagnostic headers of interest:

| Request header | Questions it raises |
|---|---|
| `Accept` | What content type does the client prefer, e.g., `application/json`? |
| `Accept-Language` | Did the server choose the Vietnamese or English variant? |
| `Accept-Encoding` | Does the client support `gzip`, `br`, or other compression formats? |
| `Content-Type` | If a body is present, is it declared as JSON, form, or multipart? |
| `Authorization` | Is header-based authentication present? **Never copy token values into public logs.** |
| `Cookie` | Did the browser send cookies matching domain/path/policy? |
| `If-None-Match` / `If-Modified-Since` | Is the request revalidating a cached entry? |
| `Origin` | Does the request include origin info for CORS? |
| `Referer` / `Sec-Fetch-*` | Hints at request context; not proof of authenticated user identity |

**Note:** some headers are added automatically by the browser; DevTools sometimes displays "Provisional headers are shown," meaning the shown request info may not reflect everything actually sent on the wire. For example, a request blocked before transmission may lack a full wire header set. Furthermore, headers or cookies may be hidden/redacted in the UI due to permissions and security policies.

### Payload: How Body and Query Differ

- **Query String Parameters:** come from the `?key=value` part of the URL; not the request body.
- **Request Payload:** typically holds JSON or other body data (e.g., `POST`, `PUT`, `PATCH`).
- **Form Data:** may be `application/x-www-form-urlencoded` or `multipart/form-data`, depending on how it was sent.
- **Response/Preview:** shows the response body or a parsed/rendered view for readability. Preview is a DevTools presentation feature, not a separate HTTP response.

Illustrative example rendered in HTTP/1.1 notation for readability:

~~~http
POST /api/orders?source=web HTTP/1.1
Host: shop.example.test
Accept: application/json
Content-Type: application/json
Content-Length: 39

{"sku":"BOOK-01","quantity":2,"gift":0}
~~~

Here `source=web` is a query parameter; the JSON is the **request body**. When inspecting Network, check both areas. Do not assume `GET` always carries a meaningful body or that backends handle `GET` bodies uniformly: `GET` body semantics are not generally defined for applications to rely on.

A corresponding response might be:

~~~http
HTTP/1.1 201 Created
Content-Type: application/json
Location: /api/orders/8472
Cache-Control: no-store

{"id":8472,"status":"created"}
~~~

`201 Created` with `Location` pointing to the new resource is **not** a redirect. The HTTP outcome here is `201`; the browser will not automatically navigate to the URL in `Location` as it would for a valid `303` response.

## 4. Reading Timings in Waterfall and Timing

The Waterfall shows whether requests ran sequentially or in parallel; the **Timing** tab (or equivalent) breaks down each request's duration into phases. Exact phase names and precision depend on the browser, protocol, and measurement approach.

| Phase | Meaning when observed | Suspect if prolonged |
|---|---|---|
| **Queueing / Stalled / Blocked** | Browser waiting for permission to send or waiting for a resource/connection | Request priority, connection limits, main thread, proxy, scheduling |
| **DNS lookup** | Resolving hostname | DNS resolver, network, DNS cache |
| **Initial connection** | Establishing transport connection, e.g., TCP for typical HTTP/1.1 or HTTP/2 | High RTT, packet loss, frequent new connections |
| **SSL / TLS** | Security handshake, when broken out separately | Connection setup cost, network, certificate issues |
| **Request sent** | Transmitting request headers and body | Large upload, slow uplink, or buffering |
| **Waiting / TTFB** | From after sending the request until receiving the first byte of the response as measured by the tool | Proxy queue, server processing, upstream, network, cache MISS |
| **Content Download** | Time spent receiving the response body | Large body, download bandwidth, slow server streaming |

**TTFB (Time to First Byte)** is measured from the browser's perspective, not an application-only metric. TTFB can include network transit, gateways, queues, and server logic. When HTTP/2 multiplexes streams or HTTP/3 runs over QUIC, connection setup phases do not necessarily appear as in HTTP/1.1; a zero-duration phase may simply reflect **connection reuse**, not an error.

Hypothetical example of a cold request with non-overlapping phases:

~~~text
Queue / stalled        20 ms
DNS                    30 ms
Connect                60 ms
TLS                    90 ms
Request sent           10 ms
Waiting / TTFB        350 ms
Content download       80 ms
--------------------------------
Total                 640 ms
~~~

Seeing **350 ms waiting** and concluding "the server ran for 350 ms" is inaccurate. To break it down further, correlate gateway measurements and application traces for the **same request**. Likewise, do not sum durations of parallel requests to derive total page load time.

### Confirming Slow Client vs. Slow Rendering

If Network shows the API completed in 120 ms yet the UI takes two seconds to display the data, inspect the **Performance** tab/JavaScript profiling, JSON parsing/transformation, state updates, or rendering. Network explains the requests; it does not prove which part of UI code delayed interaction after the response arrived.

## 5. Analyzing Status, Cache, and Redirects

You must read **status + headers + body + path** together to understand what actually happened.

### Commonly Misinterpreted Status Codes

| Signal | Interpretation |
|---|---|
| `200 OK` | Request succeeded at the HTTP level; does not guarantee the body matches the format the app expects |
| `201 Created` | Resource created; `Location`, if present, typically indicates the resource URI rather than a redirect instruction |
| `204 No Content` | Success with no response body; JSON parsers should not attempt to parse an empty body |
| `301/302` | May trigger a new request; for `POST`, many clients/browsers switch to `GET` |
| `303 See Other` | After `POST`, client follows with `GET` to the target URI (with specific exception for `HEAD`) |
| `307/308` | When following the redirect, the client preserves the request method and body as specified |
| `304 Not Modified` | Cache revalidation: a `304` response carries no new representation body; not a redirect |
| `401/403` | Authentication or authorization issue; check which component emitted the status and any explanatory body |
| `429` | Likely rate-limited; inspect `Retry-After` and policy |
| `502/503/504` | Usually proxy/gateway or upstream related; confirm via gateway/error logs |

### Identifying Cache Sources

In the Size/Transferred column or request details, DevTools may display **from memory cache**, **from disk cache**, **service worker**, or other cache statuses. Also inspect:

- `Cache-Control`: `max-age`, `no-store`, `no-cache`, `private`, and other directives governing storage, reuse, or revalidation.
- `ETag` / `If-None-Match` and `Last-Modified` / `If-Modified-Since`: used to validate whether a stored entry is still valid; the server may reply `304`.
- `Vary`: requests differing in `Accept-Encoding` or `Accept-Language` may select different representations or cache entries.
- `Age` and `Cache-Status` (if present): can suggest the response was served from an intermediary cache such as a CDN.

**Browser cache, service worker, and CDN are distinct layers.** Enabling "Disable cache" in DevTools can stop the browser from using its regular HTTP cache, but it does not guarantee every request reaches the origin: service workers or CDNs can still intercept or serve responses.

### Reading the Redirect Chain Instead of Only the Final Status

Suppose an interaction starts at:

~~~text
GET http://shop.example.test/cart
  -> 301 Location: https://shop.example.test/cart
GET https://shop.example.test/cart
  -> 302 Location: https://login.example.test/signin
GET https://login.example.test/signin
  -> 200 Content-Type: text/html
~~~

The final `200` response is the **login page**. You must not report that `GET /cart` returned the shopping cart successfully. Enable **Preserve log**, read `Location` and the URL of each request, and use HAR export if the UI only displays part of the chain.

Chromium browsers sometimes display `307 Internal Redirect` due to HSTS/HTTPS upgrades. This can be a **browser-internal redirect**, not an actual `307` response sent over the network by the server. To verify, inspect the reason details in DevTools and proxy/edge logs.

## 6. Observing Content Negotiation and Body Size

HTTP uses request and response headers to negotiate and describe representations. When data differs from expectations, inspect **headers on both sides**:

| Client sent | Server returned | What to verify |
|---|---|---|
| `Accept: application/json` | `Content-Type: text/html` | Did the server or a redirect return a login/error HTML page instead of JSON? |
| `Accept-Language: vi` | `Content-Language: en` (if present) | Did the server pick a language based on request, policy, or account settings? |
| `Accept-Encoding: gzip, br` | `Content-Encoding: br` | Response is compressed; wire transfer bytes differ from decoded JSON size |
| `If-None-Match: "v7"` | `304 Not Modified` | Did the browser fulfill the operation using its cached representation? |
| `Range: bytes=0-1023` | `206 Partial Content` | Did the server return the requested byte slice with `Content-Range`? |

`Content-Type` describes the representation's media type. `Accept` expresses client preferences or constraints; the server is not always required to return the top preference—it may return another representation or `406 Not Acceptable` if it cannot satisfy the request. `Content-Encoding` such as `gzip` or `br` describes how the content is encoded on the wire; never treat the decompressed response size as the actual bytes transferred over the network.

In the browser, distinguish **Transferred size**, **Resource size/decoded size**, and download time as reported by the tool. `Content-Length`, if present, also has its own scope (the body length transferred at that HTTP layer, possibly compressed); streaming responses or HTTP/2/3 responses do not always include `Content-Length`. Do not estimate bandwidth by dividing "JSON character count by time" without knowing compression, framing, and actual wire bytes.

## 7. Investigating CORS, Preflight, and Browser-Blocked Requests

A JavaScript request may **fail to access the response** even though the server or gateway returned a valid status. DevTools Network and Console must be inspected together.

### When Does an `OPTIONS` Preflight Appear?

For many cross-origin requests that do not qualify as simple CORS requests, the browser sends an `OPTIONS` **preflight** before the main request to check allowed methods and headers.

~~~http
OPTIONS /api/orders HTTP/1.1
Host: api.example.test
Origin: https://shop.example.test
Access-Control-Request-Method: POST
Access-Control-Request-Headers: authorization,content-type
~~~

An illustrative allowed response:

~~~http
HTTP/1.1 204 No Content
Access-Control-Allow-Origin: https://shop.example.test
Access-Control-Allow-Methods: POST, OPTIONS
Access-Control-Allow-Headers: authorization, content-type
Access-Control-Max-Age: 600
~~~

Once the preflight passes according to browser policy, the main `POST` request is sent; if the preflight fails, **the `POST` may never be sent**. When inspecting, filter for both `OPTIONS` and `POST`; do not see a `204` on `OPTIONS` and assume the `POST` API succeeded.

For credentialed requests (such as cookies), the actual response also needs matching CORS headers—e.g., `Access-Control-Allow-Credentials: true` and a specific `Access-Control-Allow-Origin` rather than `*` when credentials are used. CORS does not replace server-side authentication or authorization checks.

### When Network Shows a Response but JavaScript Still Errors

- A cross-origin `200` response may reach the browser yet remain unreadable to JavaScript if valid CORS headers are missing.
- Cookies may be withheld due to `SameSite`, `Secure`, domain/path, third-party cookie policies, or `fetch`'s `credentials` option; inspect the **Cookies** tab or browser-reported block reasons.
- A request may be blocked due to mixed content (HTTPS loading insecure HTTP resources), Content Security Policy (CSP), TLS certificates, DNS, or browser extensions.
- If a request is `canceled` due to navigation, `AbortController`, or leaving the page, there may be **no final HTTP response** to inspect.
- A service worker may intercept the request, return a synthetic response, or serve offline content. Check the response source and Application/Service Workers when suspected.

The **Console** usually states the browser policy reason, while **Network** shows which requests were actually sent/received and with what status/body. A server-returned HTTP `403` is fundamentally different from the browser blocking a request before any response arrives.

## 8. Linking Network Data with Gateway and Application Logs

Network is invaluable for seeing **what the client observed**, but it does not by itself tell you which function, service, or database produced the final response—especially behind a CDN or gateway.

Information to collect for a suspect request:

1. **Request identity:** URL, method, timestamp, status, protocol, remote address (if shown), initiator, and related requests.
2. **Received outcome:** final URL, `Content-Type`, status, redirect chain, error/body summary, response headers; explicitly note cache or service worker indicators if seen.
3. **Timing:** Queue, DNS, connect, TLS, request sent, TTFB, download, and total request time per DevTools. For redirects, record each hop separately.
4. **Correlation:** `X-Request-ID` or system-provided ID header to cross-reference gateway and application access logs. Do not treat a client-supplied ID as trustworthy proof unless normalized by the gateway.
5. **Server-Timing:** if the server returns `Server-Timing: app;dur=140, db;dur=90`, it helps break down some internal work. Durations can be nested, so do not sum them automatically to 230 ms.

Example:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
X-Request-ID: req-7e21
Server-Timing: app;dur=140, db;dur=90
~~~

Suppose DevTools reports `420 ms` TTFB, while `app;dur=140`. **The 280 ms difference is not enough to prove it is network latency**: it also includes proxies, queues, request upload, server metric reporting time, and measurement scope differences. Inspect per-hop logs and traces for `req-7e21` to determine the cause.

When using the JavaScript Resource Timing API, note that detailed timing fields for **cross-origin resources** are often restricted unless the server permits them via `Timing-Allow-Origin`. By contrast, DevTools can display more debugging details than page JavaScript is allowed to read. Do not infer application-accessible data from what DevTools shows.

## 9. Three Guided Investigation Labs

### Lab A — API Returns `200` but UI Fails Parsing JSON

**Hypothetical observation:**

~~~text
Request URL: https://shop.example.test/api/profile
Request Method: GET
Status: 200
Final URL: https://login.example.test/signin
Content-Type: text/html
Response: <html>...Sign in...</html>
~~~

**How to read it:** The `200` status describes the login page at the final URL, whereas the original call expected JSON profile data. Enable Preserve log to find the `302` redirect from `api/profile` and inspect sent cookies. If this is a cross-origin `fetch`, also check CORS because scripts may be unable to read the HTML even though Network shows the request. **Verifiable conclusion:** HTTP returned a login page response; investigate the auth/redirect flow rather than assuming the JSON parser is broken.

### Lab B — Slow Request, Fast Server Log

**Hypothetical observation:**

~~~text
Network:
  Queueing         100 ms
  DNS/connect/TLS  170 ms
  Request sent      20 ms
  Waiting (TTFB)   700 ms
  Download          30 ms
  Total           1020 ms

Application log:
  handler_ms=110
~~~

**How to read it:** The `110 ms` handler does not cover everything the client waited for. Check each gateway hop, upstream retries, network round-trips, upload time, queue logs, and how the metric is measured. Re-test on a reused connection, same network region, and same cache state to isolate connection setup effects. Avoid claiming `700 - 110 = 590 ms` is all network latency.

### Lab C — Browser Sends `OPTIONS` but No `POST`

**Hypothetical observation:**

~~~text
OPTIONS https://api.example.test/orders 403
POST    https://api.example.test/orders (does not appear)
Console: CORS preflight failure
~~~

**How to read it:** The preflight was rejected, so the browser never sent the main POST. Compare `Origin`, `Access-Control-Request-Method`, `Access-Control-Request-Headers`, and the OPTIONS response; inspect gateway/CORS middleware rules. Do not conclude "POST /orders returned 403," because the POST request never occurred.

## 10. Using Network Effectively Without Leaking Data

DevTools supports **Copy as cURL**, **Copy request headers**, **Copy response**, and **Save all as HAR with content**. These features are helpful for reproducing issues or sharing evidence, but require security care:

- HAR files can contain URLs/queries, bodies, `Authorization`, `Cookie`, `Set-Cookie`, session IDs, and personal data. **Mask/remove sensitive data before sharing**, including in screenshots.
- "Copy as cURL" often copies headers and cookies; do not run it on untrusted systems or post it publicly.
- Test state-changing requests such as `POST`, `PATCH`, and `DELETE` only in authorized environments with test data. "Replay" can create duplicate orders/transactions if the API lacks idempotency.
- Actions like "Disable cache", clearing storage, unregistering service workers, or editing headers alter baseline conditions; document every change so you know which results reflect real users.
- Network logs and headers can reflect client-supplied data; do not trust `X-Forwarded-For`, `User-Agent`, or request IDs as authenticated identity.

### Short Diagnostic Checklist

| What to verify | Questions |
|---|---|
| **Right request?** | Do host, path, query, method, and timestamp match the failing action? |
| **Sent on the network?** | Is there an HTTP status, was it returned by cache/service worker, or blocked/canceled by the browser? |
| **Any redirects?** | Which URL/method did each `3xx` lead to, and what was the final response? |
| **Status and body match?** | Is `200` the expected JSON or login HTML? Does `204` have a body to parse? |
| **Appropriate headers?** | `Content-Type`, `Accept`, `Content-Encoding`, CORS, cookies, conditional cache headers? |
| **Which phase is slow?** | Queue, DNS/connect, upload, TTFB, or download? |
| **True response source?** | Browser cache, service worker, CDN, gateway, or upstream? Confirmed by logs/traces? |
| **Reproducible?** | Same account, cache state, connection, URL, network conditions, and action? |

## 11. Self-Check

**Question 1.** Network shows `GET /api/me` with final status `200`, `Content-Type: text/html`, and final URL `https://login.example.test/signin`. Can we conclude the API returned JSON successfully?

**Answer:** No. Status `200` belongs to the final login page response. Inspect the redirect chain and auth reason instead of equating the login page's success status with the functional outcome of `GET /api/me`.

**Question 2.** The browser shows `OPTIONS /api/orders` returning `403` and no `POST` afterward. Can we say the application server failed while processing the POST?

**Answer:** No. Because the preflight was rejected, the POST was likely never sent. Check CORS/gateway configuration on the OPTIONS request and corresponding logs.

**Question 3.** The Size column says `(from disk cache)`; did the origin necessarily just process that request?

**Answer:** No. The browser may have used a stored copy without sending a new request to the origin on this pass. To verify the path, inspect timing, headers, cache state, and actual requests sent.

**Question 4.** Timing shows `Waiting (TTFB) = 800 ms` and backend metric `handler = 120 ms`. Can we immediately confirm the network took 680 ms?

**Answer:** No. That gap can also include proxy/gateway traversal, queueing, upload, dependencies, and differing measurement boundaries. Correlate logs/traces for the same request.

**Question 5.** Network shows `200 OK` from a cross-origin API yet `fetch` still throws a CORS error. Is that a contradiction?

**Answer:** No. The HTTP response can arrive at the browser, yet JavaScript is barred from reading it due to CORS policy. Inspect the Console, CORS response headers, and credentials configuration.

**Question 6.** Why doesn't `Content-Length` or the JSON size in Preview always match the bytes downloaded over the network?

**Answer:** Compression, encoding, caching, transfer framing, and how DevTools measures cause transferred size to differ from decoded resource size. Check `Content-Encoding` and choose the right metric.

**Key takeaway:** Network lets us reconstruct what **the browser actually requested, received, blocked, or served from cache**. Always connect **URL + method + status + headers + body + timing + redirect/cache state** for the exact request; when you need to verify which backend handled it and why it was slow, bring in gateway logs, application logs, and distributed tracing.
