# Reading Redirect Chains and Identifying Where the Final Response Originates

When calling `GET /account`, a browser may end up on a login page with status `200 OK`. Looking only at the final status makes it easy to think the `/account` API returned `200`; in reality, the initial request might have returned `301`, the next request `302`, and **a different server** returned `200`. To diagnose accurately, you must read the entire **HTTP redirect chain**, distinguishing **each hop's response**, **the final response received by the client**, and **the component that actually generated the response**.

This lesson belongs to the **Observability and Diagnostics** chapter of the **INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS** module. It applies URLs, HTTP methods, status codes, the `Location` header, bodies, connections, and client behavior to determine precisely where an HTTP operation traveled, how it was redirected, and why it produced the final result.

## 1. A Redirect Generates a New Request

A redirect is typically a **3xx** response accompanied by a `Location` header, indicating where the client may send the **next request**. The client decides whether to follow it, within browser or library policies. Therefore:

- Request A goes to the initial URL; the server or an intermediary returns response A (`301`, `302`, `307`, `308`, ...).
- If the client follows `Location`, it issues a **separate request B**. The URL, method, headers, cookies, and sometimes body of B may differ from A.
- Response B may in turn redirect to request C. The **final response** is the response where the client stops, which does not necessarily come from the original host and does not necessarily carry status `200`.

```mermaid
sequenceDiagram
    participant B as Browser
    participant E as App edge / proxy
    participant A as Application
    participant I as Identity service
    B->>E: GET http://app.example.test/account
    E-->>B: 301 Location: https://app.example.test/account
    B->>E: GET https://app.example.test/account
    E->>A: GET /account
    A-->>E: 302 Location: https://id.example.test/signin
    E-->>B: 302 Location: https://id.example.test/signin
    B->>I: GET https://id.example.test/signin
    I-->>B: 200 Content-Type: text/html
```

In this example, the operation **starts** at `app.example.test/account`, but the **final effective URL** is `id.example.test/signin`; the `200` status describes the login page. All three responses matter during an investigation. The `example.test` hostnames in this lesson are illustrative data only.

**Distinguish two questions:** "Which URL/hop sent the final response to the client?" can be seen in Network; "Which component **generated the content** of the final response?" may require logs, cache metadata, or distributed tracing. A CDN can serve a cached copy; a proxy can forward a response from the origin. A hostname or `Server` header alone is not enough to prove the content's origin.

## 2. Understanding Status Codes, `Location`, and Method Changes

Not every 3xx code means "the browser must automatically visit a new URL." Common codes include:

| Status | Primary meaning | Method behavior to watch |
|---|---|---|
| `301 Moved Permanently` | Resource moved permanently; clients or caches may remember the redirect | For `POST`, some historical user agents and browsers switch to `GET`; do not assume the body is preserved |
| `302 Found` | Temporarily at a different location | For `POST`, browsers typically switch to `GET`; verify actual client behavior |
| `303 See Other` | Retrieve another URI to view the result, often after creation/update | Next request is `GET` (except `HEAD` may remain `HEAD`); `POST` body is not replayed |
| `307 Temporary Redirect` | Temporary move, **preserving method and body** | `POST` stays `POST`, not automatically converted to `GET` |
| `308 Permanent Redirect` | Permanent move, **preserving method and body** | Preserves method and body when the client follows |
| `300 Multiple Choices` | Multiple representations/choices exist | May provide options; do not assume a single automatic redirect |
| `304 Not Modified` | Cache revalidation: use the stored copy when appropriate | **Not** a navigation hop to another URL |

Additionally, `201 Created` may include a `Location` pointing to the new resource URI **without being a redirect**. When reading a chain, rely on **status + `Location` + client behavior** together, rather than seeing a `Location` header and assuming redirection.

### Resolving `Location` Relative to the Current Response's URL

```http
GET /users/me?lang=vi HTTP/1.1
Host: api.example.test

HTTP/1.1 302 Found
Location: /login?next=%2Fusers%2Fme
Content-Length: 0
```

Given an initial request to `https://api.example.test/users/me?lang=vi`, `Location: /login?next=%2Fusers%2Fme` is a **relative URL**. The client resolves it to `https://api.example.test/login?next=%2Fusers%2Fme`. Do not assume the redirect preserves the `lang=vi` query parameter: the new URL depends strictly on the `Location` value. If `Location` is an absolute URL like `https://id.example.test/signin`, the new host can differ.

A redirect response is still a normal HTTP response with a status line, headers, possibly an explanatory body, and its own caching rules. However, an intermediate redirect body is **not** the final response body if the client follows the redirect.

## 3. Reading a Concrete Chain: From `/account` to the Login Page

Suppose the browser performs a full-page navigation with `GET http://app.example.test/account` (not `fetch`):

| Hop | Request URL | Method | Response | `Location` or outcome | Component hypothesis |
|---:|---|---|---|---|---|
| 1 | `http://app.example.test/account` | `GET` | `301` | `https://app.example.test/account` | Edge upgrades HTTP to HTTPS |
| 2 | `https://app.example.test/account` | `GET` | `302` | `https://id.example.test/signin?next=%2Faccount` | Auth middleware requires sign-in |
| 3 | `https://id.example.test/signin?next=%2Faccount` | `GET` | `200` | `Content-Type: text/html`; body is the sign-in page | Identity service returns HTML page |

This involves **three HTTP requests** and **three responses**. The `200` at hop 3 does not prove `/account` succeeded functionally: the user is unauthenticated, so the application directed them to the login page. If the caller expected JSON from `/account`, check both the final URL and `Content-Type`, not just the status.

In the example, what is confirmed from the requests/responses is:

- **Starting URL:** `http://app.example.test/account`.
- **Redirect hops:** the `301` and `302` responses are **two separate outcomes**; each `Location` specifies where to go next.
- **Final effective URL:** `https://id.example.test/signin?next=%2Faccount`.
- **Final response:** `200`, `text/html`; body belongs to the login page.
- **Component generating final response:** *hypothesis* is the identity service. To confirm, check gateway/IdP logs, cache state, and the exact request ID for hop 3.

If hop 3 was actually served by a CDN from cache HIT, the place that **served the response for this visit** is the cache, even though the content was originally generated by the origin earlier. During an investigation, state clearly whether you are asking "where it was served from" or "where it was originally generated."

## 4. Inspecting Redirects with Developer Tools

In a browser, open **Developer Tools → Network** before reproducing the issue, enable **Preserve log** so requests are kept across navigations, and then trigger the action. If analyzing cache effects, you can run another pass with **Disable cache** enabled in DevTools and record that condition; do not mix the two runs.

Read in chronological order:

1. **Find the initial request:** match the hostname, path, query, method, and trigger timestamp. Watch out for interleaved requests from clicks, JavaScript, iframes, or preflights.
2. **Open each 3xx response:** inspect **Status Code**, **Request URL**, and **Location** in Response Headers; verify whether the next request was actually sent.
3. **Reconstruct the chain:** take the resolved target URL from `Location`, match the subsequent method, origin/host, Initiator, and navigation relationship. Do not mistakenly link independent requests with the same name.
4. **Open the final hop:** read **Request URL**, status, `Content-Type`, Response/Preview, body size, and Timing; check whether the final hop is a login page, HTML error, expected JSON, or a response from cache/service worker.
5. **Check where each hop went:** look at Remote Address if the tool exposes it, protocol (`h2`, `h3`, ...), cache/timing, and identifying headers. These are clues, not standalone proof of which origin generated the body.

Some DevTools fold redirects into timing views or highlight the final status more prominently; in that case, open **Redirects**, **Headers**, or export a HAR to inspect each hop. HAR files can contain cookies, tokens, and sensitive query strings: redact/remove sensitive data before sharing.

**Distinguish real redirects from browser-internal redirects:** Chromium, for example, may display `307 Internal Redirect` due to HSTS/HTTPS upgrades. This can be handled by the browser **before sending a request over the network**, so it is not equivalent to a server-sent `307`. Check `Non-Authoritative-Reason` (if present), connection/remote address info, and edge logs to avoid blaming the server by mistake.

## 5. Inspecting with `curl`: Single Hop vs. Full Chain

The commands below illustrate Linux/macOS-style shell syntax. On Windows PowerShell, use `curl.exe` (instead of the legacy `curl` alias) and adjust line continuations for PowerShell syntax. Replace the example URLs with actual endpoints you are authorized to test.

**Step A — do not follow redirects automatically** so you see the exact first response:

```bash
curl -sS -D - -o /dev/null \
  -w '\nstatus=%{http_code}\nnext=%{redirect_url}\n' \
  'http://app.example.test/account'
```

If you get a `301`, the printed Response Headers may contain `Location: https://app.example.test/account`; `redirect_url` is the URL `curl` resolves for the next step. Not every 3xx response has a valid target URL.

**Step B — automatically follow up to 10 hops** and print every set of response headers:

```bash
curl -sS -L --max-redirs 10 -D - -o /dev/null \
  -w '\nfinal_status=%{http_code}\nfinal_url=%{url_effective}\nredirects=%{num_redirects}\nredirect_time_s=%{time_redirect}\ntotal_time_s=%{time_total}\n' \
  'http://app.example.test/account'
```

- `-L` enables following redirects; `--max-redirs 10` caps hops to avoid long loops.
- `-D -` prints **headers of the responses traversed**, in order. Each status line + headers block corresponds to one response. `-o /dev/null` discards body content when only inspecting headers.
- `%{http_code}` is the **final status received by curl**; `%{url_effective}` is the **final effective URL**; `%{num_redirects}` is the number of redirects followed.
- `%{time_redirect}` measures time spent in redirect steps before the final transfer; `%{time_total}` measures total transfer time (including redirects). **Do not add** these two numbers together.

To see the method sent at each hop, run with `-v` and inspect request lines (such as `> GET /... HTTP/...`) alongside response headers; only use in authorized environments and mask tokens/cookies before sharing logs. When testing POST, avoid forcing `-X POST` unnecessarily: `-X` overrides the outgoing method string and can make `-L` behave unexpectedly. Use `--data` to express a natural POST request, then observe actual redirect behavior.

**Do not use `curl -I` as a default stand-in for GET.** `-I` sends `HEAD`; an application may return a different status, headers, or redirect than for GET. If you want to trace a GET journey, send GET and discard the body with `-o /dev/null` as shown above.

In a redirect loop or limit exceeded case, `curl` may stop with a **too many redirects** error. In that case there is **no successful final response**: inspect the hops received and look for repeating URLs/statuses. Redirects can also stop at `3xx` if `Location` is missing, the client does not support following, or policy prevents it.

## 6. Identifying Who Generated the Final Response

A system may include a browser/service worker, CDN, WAF, load balancer, reverse proxy, API gateway, application service, and identity provider. Any of these components can generate a response directly or merely **forward** a response generated elsewhere.

| Observed evidence | What can it help reveal? | Limitations |
|---|---|---|
| Request URL and `Location` at each hop | Which hostname and path the client went/was directed to | Hostname may point to a proxy/CDN; does not identify the process generating the body |
| Status, `Content-Type`, response body | Distinguishes login HTML, JSON, error page, or redirect | The same `200` can carry unexpected content |
| `Age`, `Cache-Status`, `Via`, `X-Cache` (if present) | Suggests cache HIT/MISS and intermediary traversal | Not always sent; headers can be modified/hidden, and `X-Cache` is non-standard |
| `Server`, `X-Request-ID`, `traceparent`, `Server-Timing` | Hints at stack, log lookup keys, or timing breakdown | `Server` may reflect a proxy; request ID/trace only helps if backends have matching logs |
| Gateway log: `upstream_status`, `upstream_time`, `cache_status` | Distinguishes direct gateway response, cache hit, or upstream response | Field names and measurement scope depend on gateway; check actual config |
| Origin/IdP logs and traces for the exact request | Can confirm which handler produced status/body and whether request reached origin | Logs may be sampled, missing branches, or use different IDs across hops |

Systematic cross-referencing:

1. **For each hop**, record `timestamp`, host/path, method, status, `Location`, edge ID, and upstream ID (if any).
2. **Look up the edge/gateway log for that exact hop:** if `301` was emitted at the edge with no corresponding upstream call, the edge likely generated the redirect. If the edge logs upstream `302`, trace into the service that emitted `302`.
3. **Inspect the final hop separately:** if the gateway at the final hop reports cache HIT, it served the body from cache; if MISS followed by upstream `200`, check the origin to confirm which component generated the content.
4. **Inspect parent–child trace relationships** within each HTTP request and verify against logs. Post-redirect requests are new HTTP requests; browsers or `curl` **do not automatically preserve the same trace ID across redirects**.
5. **State conclusions with an explicit evidence level:** "the client received `200` from URL X," "the edge served from cache," or "handler Y at the origin generated the response" are three distinct claims, each requiring corresponding data.

Example hypothetical logs:

```text
edge  request=e1 host=app.example.test path=/account scheme=http
      status=301 upstream_status=- location=https://app.example.test/account

edge  request=e2 host=app.example.test path=/account scheme=https
      status=302 upstream_status=302 upstream_request=a2
app   request=a2 route=/account authenticated=false
      status=302 location=https://id.example.test/signin?next=%2Faccount

edge  request=e3 host=id.example.test path=/signin
      status=200 cache_status=MISS upstream_status=200 upstream_request=i3
idp   request=i3 route=/signin status=200 content_type=text/html
```

From these logs—**if reliable and aligned in time**—we can conclude the edge generated hop 1; the application generated the hop 2 redirect and the edge forwarded it; and the identity service generated the HTML at hop 3, which the edge forwarded to the client. Do not treat `Server: nginx` in a response as a substitute for this evidence.

## 7. Analyzing Latency and Failures Across the Chain

Do not look only at the timing of the final response. Each post-redirect request has its own DNS/connection setup, request send, response wait, and body download; connections may be reused when eligible. Switching to a different host may require fresh DNS/TLS. A single user action can trigger multiple round-trips.

Suppose:

| Hop | Status | Client-measured time |
|---:|---:|---:|
| 1: HTTP → HTTPS | `301` | 110 ms |
| 2: App → IdP | `302` | 240 ms |
| 3: IdP page | `200` | 490 ms |
| **Total across sequential requests** | | **840 ms** |

If a tool reports **840 ms** for the whole journey and **490 ms** for the final hop, the **350 ms** difference comes from the two prior hops in this illustrative measurement. Do not attribute all 350 ms to the network: those hops also include edge/app processing and potential queueing. In the waterfall, find which specific redirect had high TTFB and check `Server-Timing` or upstream logs; distinguish `time_redirect` from `time_total` when reading `curl`.

Common confusing cases:

- **Redirect loop:** A → B → A or URL keeps mutating due to cookie/path/scheme mismatches; the browser reports too many redirects. Inspect exact `Location` and `Set-Cookie` headers at each turn.
- **Unexpected final response:** client expects JSON but receives `200 text/html` from a login page, captive portal, or intermediary; inspect the final URL and body before debugging the JSON parser.
- **Final status is an error:** chains like `301 → 302 → 404`, `302 → 500`, or a timeout do not count as success just because earlier hops redirected. Record which hop failed.
- **Auth/cookies across origins:** cookies are scoped by domain, path, `Secure`, and `SameSite`; credentials/sensitive headers may not be forwarded to another host. Do not assume every hop shares the same login session.
- **CORS and `fetch`:** page navigation differs from JavaScript requests. `fetch` normally follows redirects automatically, but when crossing origins, CORS may block JavaScript from reading the result; the browser may throw an error instead of exposing the final body. `response.url` and `response.redirected` are only useful when the response is accessible under policy; with `redirect: 'manual'`, some redirects are masked as `opaqueredirect`.
- **Cached or stale redirects:** `301`/`308` may be cached; subsequent visits might not hit the origin. Test with appropriate cache settings and document the difference.
- **Internal HSTS/HTTPS upgrades:** a `307 Internal Redirect` seen in DevTools may not be an actual server response, so distinguish it from a network-received `307 Temporary Redirect`.
- **Sensitive data exposure:** URLs in `Location`, query parameters, and redirect logs can contain tokens/IDs; control what is logged or shared. Never attempt to "fix" a redirect by forwarding cookies or Authorization headers to an untrusted host.

## 8. Incident Checklist

When investigating reports like "API returns `200` yet redirects," "`POST` loses its body after redirect," or "request suddenly became slow," complete this minimal investigation table:

| Item to record | Questions to answer |
|---|---|
| Initial request | What triggered it, what URL/method/headers/body, was cache or a service worker involved? |
| Each 3xx hop | Which status, verbatim `Location`, how the URL resolved, and what method followed? |
| Final response | Effective URL, status, `Content-Type`, body/error, did the client actually receive/read it? |
| Response source | Which hop sent it to the client? Did cache, proxy, or origin generate the content? From which log/trace evidence? |
| Timing | How long did each hop take, where was TTFB high, how much did redirects add to the total? |
| Client policy | Were there redirect limits, method changes, cookie/CORS/HSTS rules, or cross-host blocks? |

An example verifiable conclusion:

> "Navigating to `GET /account` produced three requests. The edge issued `301` to HTTPS; the application issued `302` to the IdP because the user was unauthenticated. The final request `GET /signin` received `200 text/html` from the IdP via the edge, confirmed by upstream logs. The login page returned an HTTP success status, not JSON for `/account`."

## 9. Self-Check

**Scenario 1.** A browser sends `POST /orders` and receives `303 See Other` with `Location: /orders/123`. What method will the next request normally use? Will the POST body be replayed?

**Answer:** The client follows with `GET /orders/123` (when the original was POST) and does not replay the POST body. This is the Post/Redirect/Get pattern.

**Scenario 2.** `POST /upload` receives `307 Temporary Redirect` with `Location: https://uploads.example.test/upload`. Can we assume the client will send `GET`?

**Answer:** No. `307` preserves both method and body if the client follows the redirect. Verify client policy, whether the body is replayable, and ensure sensitive data is not inadvertently sent to an unintended host.

**Scenario 3.** An initial request gets `302`, and running `curl -L` shows `final_status=200` and `final_url=https://id.example.test/signin`. Should we conclude the original endpoint succeeded?

**Answer:** Not yet. `200` is the response from the login page. Check the body/`Content-Type`, the reason for the redirect, and the functional requirements of the original endpoint.

**Scenario 4.** The gateway returns `200` with `Cache-Status` indicating HIT; origin logs show no request at that time. Who served the final response?

**Answer:** The gateway or an upstream cache layer served the cached copy for this request. You cannot conclude the origin just executed a handler to generate `200`; to verify who originally created the content, inspect appropriate cache/origin metadata.

**Scenario 5.** Network shows `307 Internal Redirect`, yet proxy logs have no corresponding HTTP request. Is it certain the server returned `307`?

**Answer:** No. It may be a browser-internal redirect triggered by HSTS or an HTTPS upgrade policy; check the internal reason and whether any request actually went out on the network.

**Key takeaway:** To read a redirect chain accurately, mark **each hop's request–response**, resolve `Location`, track the **final URL/method/status**, and use **cache metadata, logs, or traces** to confirm both where the response was served from and where it was generated. A `200` at the end does not erase the history of the redirects before it.
