# Distinguishing CORS or Browser Policies from Network Connectivity Failures

## 1. Context: curl Calls the API Successfully, Browser Reports “Failed to fetch”

A web page at `https://portal.example.test` uses JavaScript to call `https://api.example.test/orders`. Testing the API with `curl`, an engineer gets HTTP 200 and valid JSON. Yet in the browser, `fetch()` rejects with `TypeError: Failed to fetch`, and the Console mentions *Cross-Origin Resource Sharing* (CORS). One person suggests opening firewall TCP/443, another wants to edit DNS or disable CORS in the browser.

**Neither option is supported by that message alone.** The browser may have connected and received HTTP 200, yet **prevented JavaScript from reading the response** because the server lacked matching CORS headers. Or it may **never have sent the actual request** because preflight failed. However, DNS failures, TCP timeouts, TLS certificate errors, proxies, or Content Security Policy (CSP) can also surface to JavaScript with very similar error text.

This lesson belongs to the **HTTP and gRPC** chapter of the **NETWORK_TROUBLESHOOTING** module, focusing on diagnosing from symptoms and scope through DNS, IP, routing, TCP, TLS, and HTTP, then correlating DevTools, logs, and packet captures. The goal is to **prove which layer blocks the request or blocks JavaScript from using the response**, instead of altering configurations by guesswork.

### After This Lesson, You Can

1. Explain the **same-origin policy (SOP)**, an origin’s scheme/host/port tuple, and the role of **CORS**.
2. Separate three scenarios: **request never left the browser**, **OPTIONS preflight failed**, and **response arrived yet JavaScript was blocked from reading it**.
3. Distinguish CORS from **DNS/TCP/TLS/HTTP**, `CSP connect-src`, mixed content, cookies/SameSite, browser extensions, and other browser security policies.
4. Read Network/Console DevTools, simulate requests using `curl` with `Origin` and `Access-Control-Request-*`, and correlate access logs/packet flows.
5. Troubleshoot **gRPC-Web/Connect in the browser** without confusing them with native gRPC.
6. Propose fixes **scoped strictly by origin, method, headers, and credentials**, without disabling system-wide security protections.

> **Illustrative data:** `portal.example.test`, `api.example.test`, `internal.example.test` and IPs `192.0.2.0/24`, `198.51.100.0/24`, `203.0.113.0/24` are documentation addresses. Test only authorized services; never treat these examples as live endpoints. Console logs/captures may contain tokens, cookies, or user data; capture only what is necessary and redact sensitive values.

## 2. Same-Origin Policy: What Is an Origin?

The **origin** of a typical URL is defined by the tuple:

\[
\text{Origin}=(\text{scheme},\text{host},\text{port})
\]

Where **scheme** is typically `http` or `https`, **host** is hostname/IP, and **port** is the effective port (e.g., default 443 for HTTPS). Path `/orders`, query strings, or fragments **do not change the origin**.

Suppose the page runs at `https://portal.example.test`:

| Target URL called | Same origin? | Explanation |
| --- | --- | --- |
| `https://portal.example.test/profile` | Yes | Same scheme, host, default port |
| `https://portal.example.test:443/api` | Yes | 443 is the default port for HTTPS |
| `http://portal.example.test/api` | **No** | HTTP scheme differs from HTTPS |
| `https://api.example.test/orders` | **No** | Different hostname even under same org domain |
| `https://portal.example.test:8443/api` | **No** | Different port |
| `https://192.0.2.20/api` | **No** | IP literal differs from hostname, even if DNS points to same host |
| `https://portal.example.test/orders?x=1` | Yes | Path and query differ, yet origin matches |

**Same-origin** differs from **same-site**. Cookie `SameSite` and site-scoped policies use separate rules considering registrable domain and scheme; two subdomains can be *same-site* while **still cross-origin**. Never cite shared cookies across subdomains to conclude CORS does not apply.

### 2.1. What Does SOP Do?

SOP restricts scripts running in origin A from reading or manipulating resources from origin B. Browsers still permit many **cross-origin resource loads** like images or stylesheets under specific rules; not every cross-origin URL is blocked from loading. For `fetch` or `XMLHttpRequest` to **read response data**, browsers enforce CORS and additional policies.

CORS is a **mechanism for the server to declare to the browser** which origins may read a resource’s response, subject to request conditions. Servers are not “blocked by CORS” as clients: non-browser programs can issue direct HTTP calls and read responses; browsers enforce **JavaScript response-access control**.

### 2.2. CORS Is Neither Authentication Nor a Firewall

An API returning:

~~~http
Access-Control-Allow-Origin: https://portal.example.test
~~~

does not mean only users on that page can **send requests** to the API. The header primarily instructs browsers **whether scripts from that origin can read the response**. Server-to-server callers, CLI scripts, or non-SOP clients can still call the API whenever network and authentication allow.

Therefore **CORS never replaces** authentication, authorization, CSRF protection, firewalls, mTLS, or API access control. Allowing CORS for an origin also does not fix broken DNS, TCP, or TLS.

## 3. Three Distinct Paths DevTools Can Record

~~~mermaid
flowchart TD
    A["JS fetch from portal.example.test to api.example.test"] --> B{"Does browser policy permit network initiation?"}
    B -->|No| C["CSP / mixed content / extension / policy<br/>Request may never be sent"]
    B -->|Yes| D{"Is CORS preflight needed?"}
    D -->|Yes| E["OPTIONS with Origin, Access-Control-Request-*"]
    E --> F{"Preflight response valid?"}
    F -->|No| G["Browser does not send actual request"]
    F -->|Yes| H["Browser sends actual GET/POST/..."]
    D -->|No| H
    H --> I{"Did DNS/TCP/TLS/HTTP complete?"}
    I -->|No| J["Connectivity or HTTP transport error"]
    I -->|Yes| K{"Does response CORS permit JS to read?"}
    K -->|No| L["HTTP response arrived<br/>yet JS is blocked from reading"]
    K -->|Yes| M["JS receives allowed status/headers/body"]
~~~

Three signals to look for on **the exact request at the exact time**:

- **Zero network requests sent:** likely CSP, mixed content, extension, service worker, unexecuted code, or browser policy. Never call this a firewall drop merely because JS threw an error.
- **OPTIONS present, no actual POST/PUT:** suspect preflight failure due to CORS policy, redirect, auth, routing, or **a network error on OPTIONS itself**.
- **Actual request and HTTP response present, yet JS throws CORS error:** suspect response headers disallowing origin/credentials/headers; also inspect redirects, 4xx/5xx responses, and browser policies.

**A single `TypeError: Failed to fetch` line in JavaScript cannot distinguish these three cases.** Browsers deliberately withhold low-level “network error” details from scripts for security; rely on DevTools, logs, and independent probes.

## 4. CORS on Simple Requests: When Is the Response Readable?

A frontend `fetch` example:

~~~javascript
// Script running on https://portal.example.test
async function loadOrders() {
  const res = await fetch("https://api.example.test/orders");
  if (!res.ok) throw new Error("HTTP status " + res.status);
  return await res.json();
}
~~~

For a `GET` matching CORS-safelisted criteria, the browser typically **skips preflight**. It still sends the network request, usually adding an `Origin` header:

~~~http
GET /orders HTTP/1.1
Host: api.example.test
Origin: https://portal.example.test
Accept: */*
~~~

API permitting the origin to read the response:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Access-Control-Allow-Origin: https://portal.example.test
Vary: Origin

{"orders":[{"id":42}]}
~~~

If the API returns **the exact same HTTP 200 and JSON** yet **omits or mismatches** `Access-Control-Allow-Origin`, DevTools shows the request and response succeeded on the wire while the browser blocks JavaScript from reading it per CORS.

### 4.1. `Access-Control-Allow-Origin` Must Match Properly

Common values:

- `Access-Control-Allow-Origin: https://portal.example.test` — allows a specific permitted origin;
- `Access-Control-Allow-Origin: *` — wildcard where permitted by CORS rules, **never valid for credentialed requests**;
- `Access-Control-Allow-Origin: null` — tied to opaque origins in special cases; requires dedicated risk review, **never a general-purpose allowance**.

The header **must not** include a path like `https://portal.example.test/dashboard` and must not list two comma-separated origins in a single `Access-Control-Allow-Origin` header. Servers can check `Origin` against an allowlist and return **one valid matching origin** for that request.

If a server emits ACAO dynamically based on `Origin`, it normally needs `Vary: Origin` so shared caches/CDNs do not serve a response cached with one origin’s CORS header to another origin. Also evaluate cache keys, authenticated response caching, and real infrastructure cache policies.

### 4.2. Which Response Headers JavaScript Can Read Is a Separate Question

A request passing CORS still may not expose **all response headers** to JavaScript. To let JS read a custom header such as `X-Request-ID`, the API may need:

~~~http
Access-Control-Expose-Headers: X-Request-ID
~~~

Certain response headers are CORS-safelisted by default. `Access-Control-Expose-Headers` does not alter **response body** access or preflight rules; it only expands which headers JS can access. `Set-Cookie` cannot be read directly from JS via `response.headers` even if exposed.

## 5. OPTIONS Preflight: Why Does the Browser Call Twice?

Preflight is an `OPTIONS` request sent by the browser to verify **method, request headers, and cross-origin conditions** before sending the actual request. It does not happen for every GET by default, nor is it the server “pinging” the API.

### 5.1. When Is Preflight Typically Triggered?

Requests can skip preflight if they satisfy CORS-safelisted conditions, including `GET`, `HEAD`, or `POST` with safelisted headers/Content-Types and other constraints. Conversely, common **preflight triggers** include:

- `PUT`, `PATCH`, `DELETE`;
- `POST` with `Content-Type: application/json`;
- Custom headers like `X-Request-ID` or script-set `Authorization`;
- Request attributes outside safelisted limits.

A simple `POST` with `Content-Type: text/plain` or `application/x-www-form-urlencoded` **may** skip preflight if other criteria hold. Never claim “POST always preflights.” Detailed rules also depend on header values and browser behavior.

### 5.2. Example JSON POST Requiring Preflight

Frontend:

~~~javascript
const res = await fetch("https://api.example.test/orders", {
  method: "POST",
  headers: {
    "Content-Type": "application/json",
    "Authorization": "Bearer <token-from-authorized-context>"
  },
  body: JSON.stringify({ itemId: 42 })
});
~~~

Here, `Content-Type: application/json` and `Authorization` trigger a preflight permission check first. The browser initially sends:

~~~http
OPTIONS /orders HTTP/1.1
Host: api.example.test
Origin: https://portal.example.test
Access-Control-Request-Method: POST
Access-Control-Request-Headers: authorization,content-type
~~~

Illustrative successful preflight response:

~~~http
HTTP/1.1 204 No Content
Access-Control-Allow-Origin: https://portal.example.test
Access-Control-Allow-Methods: GET, POST, OPTIONS
Access-Control-Allow-Headers: Authorization, Content-Type
Access-Control-Max-Age: 600
Vary: Origin
~~~

Only after validating the preflight does the browser **send the actual POST**:

~~~http
POST /orders HTTP/1.1
Host: api.example.test
Origin: https://portal.example.test
Content-Type: application/json
Authorization: Bearer <token-redacted>

{"itemId":42}
~~~

The actual POST response must also carry valid CORS headers:

~~~http
HTTP/1.1 201 Created
Access-Control-Allow-Origin: https://portal.example.test
Content-Type: application/json
Vary: Origin

{"id":1001}
~~~

> Browser-generated preflight `OPTIONS` **carries neither the payload nor the bearer token of the actual POST**. Per CORS rules, preflight normally omits credentials such as cookies. Consequently, auth middleware requiring `Authorization`/session cookies on **every OPTIONS** returns 401 before the browser is allowed to send POST. TLS client-certificate authentication in certain environments/browsers has specific nuances; never use that as a reason to require bearer tokens on preflight.

### 5.3. Preflight Passing Does Not Guarantee POST Succeeds

`OPTIONS 204` only confirms preflight passed for the browser-checked criteria. The subsequent POST can still:

- Be rejected **401/403** for an expired token or missing permissions;
- Return **404/405/409/422/500** per business rules;
- Fail to connect if network conditions shift between OPTIONS and POST;
- Have JS blocked from reading the response if the POST **error path omits ACAO/ACAC**;
- Hit a different route/reverse proxy and fail.

**Separate preflight rejection from POST auth failure** using Network entries and method/status logs. Never edit CORS allowlists when the real failure is an invalid token.

### 5.4. Preflight Has Its Own Cache

`Access-Control-Max-Age` allows browsers to cache preflight results for a bounded duration subject to policy and implementation caps. Hence:

- Seeing `OPTIONS` on the first call and only `POST` on subsequent calls can be normal.
- Not seeing `OPTIONS` **does not prove** the browser disabled CORS.
- Toggling “Disable cache” in DevTools does not necessarily flush every preflight cache as expected.
- Changing method, headers, origin, URL, or network state can alter preflight behavior.

For reproducible measurements, record exact **origin, request method, header names, URL, and timestamps** rather than relying on one ad-hoc run.

## 6. Credentials, Cookies, and CORS: Why Wildcard Fails

### 6.1. `fetch` Credentials Mode

When frontend calls must include cookies or browser-managed credentials:

~~~javascript
fetch("https://api.example.test/me", {
  credentials: "include"
});
~~~

For credentialed CORS requests, the server normally needs:

~~~http
Access-Control-Allow-Origin: https://portal.example.test
Access-Control-Allow-Credentials: true
Vary: Origin
~~~

**Never use**:

~~~http
Access-Control-Allow-Origin: *
Access-Control-Allow-Credentials: true
~~~

to serve `credentials: "include"` requests. Browsers reject JS access to the response under credentialed CORS rules. The sole valid true value for `Access-Control-Allow-Credentials` is lowercase **`true`** (not `1` or `True`).

### 6.2. “Cookie Not Sent” Is Not Necessarily CORS

Cookies are also governed by:

- `SameSite` attributes and whether the request is same-site or cross-site;
- `Secure`, domain, path, expiration;
- Third-party cookie rules and privacy settings;
- Browser storage isolation/partitioning;
- Redirects, HTTPS scheme, and application policies.

CORS can be completely valid while a cookie is **withheld** due to `SameSite` or third-party cookie restrictions. The server then returns 401; if the 401 response omits CORS headers, the browser surfaces a CORS error, masking the auth cause.

**Check two separate questions**: (1) were cookies/credentials transmitted and accepted by auth, and (2) did response CORS allow scripts to read it? Never try to “fix” this with `Access-Control-Allow-Origin: *`.

### 6.3. CORS Does Not Prevent CSRF the Way Many Assume

CORS governs **script read access to responses**; it is not a complete shield against *Cross-Site Request Forgery*. Certain cross-origin requests can still be transmitted by browsers depending on method, forms, cookies, and policies. Enforce CSRF tokens, Origin checks, `SameSite`, and proper authentication for state-changing actions. Never rely on “CORS blocks reading” to protect transactions.

### 6.4. Never Reflect Arbitrary `Origin` Blindly

Middleware that naively echoes the request’s `Origin` straight back into ACAO is hazardous when combined with credentials and sensitive resources. Reflect only origins matching a **verified allowlist** comparing exact scheme, host, and port. `Origin: null`, user-controlled subdomains, and insecure HTTP origins each carry distinct risks requiring careful review.

## 7. How Does CORS Differ from CSP, Mixed Content, and Other Browser Policies?

### 7.1. Content Security Policy `connect-src`

CSP is a policy declared by the web document itself, typically via frontend page response headers, e.g.:

~~~http
Content-Security-Policy: default-src 'self'; connect-src 'self' https://api-approved.example.test
~~~

If JS on `https://portal.example.test` calls `https://api.example.test` while `connect-src` allows only another origin, the browser **blocks the call before even sending a network request**. Proper CORS on the API server cannot override a **frontend page’s CSP** blocking the connection.

DevTools Console typically states clearly:

~~~text
Refused to connect to 'https://api.example.test/...' because it violates
the following Content Security Policy directive: "connect-src ..."
~~~

`connect-src` governs script connections such as `fetch`/XHR and usually WebSocket/EventSource per spec. If `connect-src` is omitted, `default-src` acts as fallback. Check **the CSP of the document running the script**, not just API headers.

### 7.2. Mixed Content: HTTPS Calling HTTP

An HTTPS page executes:

~~~javascript
fetch("http://api.example.test/data");
~~~

Browsers block **active mixed content** because a secure page is calling plaintext HTTP. Upgrade/block behavior varies across resource types, yet for `fetch` above, never blame DNS/TCP before checking mixed-content rules.

Never tell users to enable “Allow insecure content” across their browsers as a fix. Move the endpoint to HTTPS or configure a controlled same-origin proxy per architecture. When no request leaves the browser, TCP/80 firewall rules are not a proven immediate cause.

### 7.3. Extensions, Service Workers, Sandboxes, and Isolation Headers

Other agents can block or alter browser requests:

| Mechanism | Suggestive symptom | Verification check |
| --- | --- | --- |
| Extension / ad blocker | `ERR_BLOCKED_BY_CLIENT` or URL-pattern cancellation | Test in an authorized clean profile / review extension policy |
| Service worker | Response/cache/routing diverges from network; request handled locally | DevTools Application/Service Workers and handler logs |
| CSP `connect-src` | Console “Refused to connect” naming CSP directive | Inspect page CSP and network initiator |
| Mixed content | Console “Mixed Content” on HTTPS page calling HTTP | Check URL schemes and upgrade to HTTPS per design |
| CORP/COEP/COOP | Resource/window restricted by isolation headers | Read Console and exact resource response headers |
| `X-Frame-Options` / CSP `frame-ancestors` | Cannot embed page in iframe | Do not call this a `fetch` CORS failure |
| Sandbox / opaque origin | `Origin: null` or sandboxed iframe limits | Verify origin, sandbox flags, and architecture |
| Local-network / private-network policy | Browser demands extra checks/permissions for private/local IPs | Check browser/version, console, preflight/permissions, and current policy |

Mechanisms governing **Private Network Access / Local Network Access** vary and evolve across browsers and versions. Some environments introduce extra preflights/headers or permission prompts; **never assume every browser enforces identical rules**. Record exact browser version and traces before proposing headers like `Access-Control-Allow-Private-Network`.

### 7.4. WebSockets Do Not Run `fetch`-Style “CORS Preflight”

Browser WebSockets send an `Origin` header in their handshake, yet **do not execute `fetch`-style CORS preflight**. WebSocket servers must still **validate `Origin` and authenticate** properly, since browsers can initiate cross-origin WebSocket connections per WebSocket rules.

If a WebSocket upgrade/handshake fails, investigate `Origin` validation, `Upgrade`, `Connection`, TLS/WSS, proxy timeouts, and auth. Do not merely slap `Access-Control-Allow-Origin` onto responses expecting WebSockets to follow `fetch` CORS rules.

## 8. DevTools: Finding Where the Request Stopped

### 8.1. Network and Console Inspection Workflow

In the failing browser, open DevTools:

1. Open **Console** and capture exact messages: CORS policy, CSP directive, Mixed Content, TLS certificate, DNS, or `net::ERR_*`.
2. Open **Network**, enable recording, and reproduce **the exact user action**; inspect Fetch/XHR and **OPTIONS** (often view All requests, not Fetch/XHR alone).
3. Locate the exact entry by **URL, method, Initiator, timestamp, and request ID**.
4. Inspect **Request Headers**: `Origin`, `Access-Control-Request-Method`, `Access-Control-Request-Headers`, Content-Type, Authorization (never share secret values).
5. Inspect **Response Status/Headers**: ACAO, ACAM, ACAH, ACAC, `Vary: Origin`, HTTP status, redirects, caching.
6. Check **Timing**, Remote Address/Protocol if available, then correlate ingress/proxy/backend logs in that window.

DevTools sometimes hides response bodies/headers when browsers block access, serve from cache/service worker, or fail on the network; **an empty field in DevTools UI does not prove the server omitted it**. Confirm with `curl` and server logs.

### 8.2. Initial Identification Table

| Observation | Priority hypothesis | Verification test |
| --- | --- | --- |
| Console CSP `connect-src`, zero API requests in Network | Source page CSP or browser policy blocking | Check frontend CSP and initiator |
| Console Mixed Content, HTTP API URL on HTTPS page | Browser blocking mixed content | Verify URL, scheme, HTTPS endpoint |
| `OPTIONS 401`, no `POST` seen | Auth middleware blocking preflight | Server access logs by method/status; preflight headers |
| `OPTIONS 204` yet “header not allowed” | ACAH omits requested header or invalid format | Compare `Access-Control-Request-Headers` against ACAH |
| `POST 200` yet JS fails CORS | Actual response lacks ACAO/ACAC or wrong origin | Check POST response, not only OPTIONS |
| Actual HTTP 401/403, Console says CORS | Auth/policy denial + missing CORS on error path | Confirm status in server logs; check CORS on errors too |
| `ERR_NAME_NOT_RESOLVED` | DNS/hostname resolution | Check OS/browser resolver, A/AAAA, VPN |
| `ERR_CONNECTION_REFUSED` | TCP RST / no listener / reject policy | Check SYN/RST, listener, firewall |
| `ERR_CONNECTION_TIMED_OUT` | TCP/path incomplete, drop, or return path | Two-sided captures and network flows |
| TLS/certificate error | Handshake/certificate/SNI/trust | Inspect TLS endpoint and chain |
| `ERR_BLOCKED_BY_CLIENT` | Extension/filter/client policy | Test in controlled profile, check extension policy |
| HTTP 502 with valid ACAO | Proxy/upstream failure, not browser CORS | Edge/upstream logs and request ID |

Messages like `net::ERR_FAILED` or `TypeError` **do not pinpoint the layer**. A CORS block often pairs with generic `ERR_FAILED`; inspect Console/Network and logs for the concrete reason.

### 8.3. Tricky Case: Console Says “CORS request did not succeed”

Some browsers display a generic message for any **network error** occurring during a CORS-mode request. It can fire when TLS, DNS, TCP, connection resets, or extensions block access—not solely when ACAO is wrong.

Follow the right order: **confirm the request reached the server → confirm whether a status/response was generated → check how the browser evaluated CORS**. Without an HTTP response, checking ACAO cannot confirm “wrong headers” when the real bug is connection refused.

## 9. Using curl as a Control Without Equating It to a Browser

### 9.1. `curl` Does Not Enforce CORS

`curl` is an ordinary HTTP client and **does not enforce browser SOP/CORS**. Therefore:

~~~bash
curl -i https://api.example.test/orders
~~~

returning HTTP 200 only proves **curl’s path to the API and HTTP reply under those conditions**. It does not prove scripts from `https://portal.example.test` will be allowed to read the response in a browser. `curl` may also use different DNS, proxies, certificates, or IPs than the browser; align source and target.

### 9.2. Simulating Cross-Origin GET with an `Origin` Header

~~~bash
# Observe response for a specific Origin; curl won't block invalid CORS itself
curl --noproxy '*' -i --connect-timeout 5 --max-time 15 \
  -H 'Origin: https://portal.example.test' \
  https://api.example.test/orders
~~~

Inspect status, `Access-Control-Allow-Origin`, `Vary: Origin`, and other headers. **Do not assume the browser will allow it** if redirects occur, credentials mode differs, or frontend CSP still blocks.

In a lab, test an **untrusted** origin to verify the allowlist:

~~~bash
curl --noproxy '*' -i \
  -H 'Origin: https://untrusted.example.test' \
  https://api.example.test/orders
~~~

If the server reflects arbitrary origins alongside `Access-Control-Allow-Credentials: true`, that can be a serious policy flaw. Never ship weak configs as a “quick fix.”

### 9.3. Simulating OPTIONS Preflight

~~~bash
curl --noproxy '*' -i -X OPTIONS \
  -H 'Origin: https://portal.example.test' \
  -H 'Access-Control-Request-Method: POST' \
  -H 'Access-Control-Request-Headers: authorization,content-type' \
  https://api.example.test/orders
~~~

Check these attributes:

| OPTIONS response header/status | What to verify |
| --- | --- |
| HTTP status | Did proxy/app handle OPTIONS cleanly without redirects, 401, 403, or 405? |
| `Access-Control-Allow-Origin` | Is the page’s origin permitted? |
| `Access-Control-Allow-Methods` | Is `POST` permitted? |
| `Access-Control-Allow-Headers` | Are `authorization` and `content-type` permitted? |
| `Access-Control-Allow-Credentials` | Needed if the actual request carries credentials? |
| `Access-Control-Max-Age` | How long preflight can be cached within browser caps? |
| `Vary: Origin` | Do shared caches separate dynamic Origin responses? |

**This simulates the HTTP exchange**, not the browser’s CORS evaluator. `curl` may receive a response that a browser rejects for missing or malformed headers. Always **read both status and headers**, never stopping at exit code 0.

### 9.4. Keeping the Same IP, TLS Hostname, and Route in Controls

To prevent `curl` and the browser from hitting different edges/CDNs, use `--resolve` **on authorized services**:

~~~bash
curl --noproxy '*' --resolve api.example.test:443:203.0.113.20 \
  -i -H 'Origin: https://portal.example.test' \
  https://api.example.test/orders
~~~

This directs the hostname to the specified IP inside `curl` while keeping the URL hostname for SNI/Host per proper semantics. **Never pass `-k`/`--insecure` to “get past TLS” and conclude the browser will work**; browsers still enforce valid certificates, and disabling verification breaks comparability.

Also check proxies: `--noproxy '*'` explicitly tests the direct path. If browsers must traverse a corporate proxy, measure **the real proxy path** with matching config.

## 10. Separating DNS, TCP, TLS, and HTTP Failures from CORS

In systematic troubleshooting, separate **transport reachability** from **script read-access policy**.

### 10.1. DNS: Did the Hostname Resolve?

Signs: `ERR_NAME_NOT_RESOLVED`, DNS logs missing IP, VPN resolver differing from LAN, or browser using its own DoH. Control commands:

~~~bash
dig api.example.test. A
dig api.example.test. AAAA

# Linux NSS/getaddrinfo in current context
getent ahosts api.example.test
~~~

If the browser gets no IP and sends no TCP SYN, editing ACAO **cannot fix** DNS. Conversely, `dig` returning an IP does not prove the browser picked the same resolver/IP; compare browser DoH, OS resolver, proxies, and source networks.

### 10.2. TCP: Did SYN/SYN-ACK Complete?

A failed TCP/443 flow can hit RST or timeout. On an authorized Windows host:

~~~powershell
Test-NetConnection -ComputerName api.example.test -Port 443
~~~

On Linux, use verbose curl or capture on the right interface:

~~~bash
curl --noproxy '*' --connect-timeout 5 --max-time 15 \
  -v -o /dev/null https://api.example.test/orders
~~~

`Test-NetConnection` tests only a fresh TCP connect—not CORS, TLS, HTTP, or cookies. When TCP connect fails, investigate IP/routing, firewalls, listeners, and NAT/return paths rather than blaming “CORS block.”

### 10.3. TLS: Certificate, SNI, and Handshake

If TCP connects yet TLS fails, DevTools shows `ERR_CERT_AUTHORITY_INVALID`, `ERR_CERT_COMMON_NAME_INVALID`, `ERR_SSL_PROTOCOL_ERROR`, or equivalents. Check hostname, SNI, certificate chain, trust store, mTLS, and proxy inspection.

JavaScript may still show only “Failed to fetch” when the browser rejects the certificate. **CORS headers only exist inside valid HTTP responses after reaching an HTTP endpoint**; never try to fix a certificate mismatch by adding ACAO.

### 10.4. HTTP: Response Received, Yet What Status?

HTTP 301, 401, 403, 404, 405, 429, 502, and 503 carry different meanings. When CORS is valid, JS can read `res.status` and handle HTTP errors instead of throwing a network-style exception. When error responses omit ACAO, browsers **mask the HTTP status** behind a CORS error.

Investigation order:

1. Did the server/proxy **generate a response**?
2. What is the actual HTTP status and error cause?
3. Do **both success and error responses** include consistent CORS headers?
4. Which headers/body is the frontend reading, and are credentials included?

Never fix only the 204 preflight while leaving actual 401/500 responses without ACAO.

### 10.5. Packet Capture Is Boundary Evidence, Not a Browser Policy Substitute

When needed, on an authorized Linux client or server:

~~~bash
# Bounded capture for TLS/TCP flow to illustrative edge
sudo tcpdump -ni eth0 -tttt -c 120 \
  'host 203.0.113.20 and tcp port 443'
~~~

When HTTPS is encrypted, **you cannot read `Origin`/ACAO directly in raw packet captures**. Use DevTools HTTP headers or logs at the TLS terminator for CORS; use captures for SYN/SYN-ACK, FIN/RST, retransmissions, timings, and direction. Capture at both ends with synchronized clocks, and never treat “packet not seen at point A” as conclusive proof device B dropped it.

## 11. Reverse Proxies, Caches, and Configurations That Break CORS

### 11.1. OPTIONS Misrouted or Blocked by Auth

A reverse proxy can:

- Route `GET`/`POST` to backend A while `OPTIONS` hits 404/405 at the gateway;
- Require auth before CORS middleware runs, returning 401 to preflight;
- Block `OPTIONS` via WAF/rules or allow only `GET`/`POST`;
- Redirect HTTP → HTTPS, rewrite paths, or enforce trailing slashes;
- Let the backend emit valid headers while the gateway **strips or overwrites** them on the way out.

Verification: compare Network request methods, proxy access logs, upstream logs, and response headers at **every boundary**. If preflight receives 301/302, browsers/handlers may fail or redirect cross-origin; check **canonical HTTPS URL/path** and OPTIONS handling instead of expecting clients to cope.

### 11.2. 200 Has CORS While 500 Lacks It

A common bug: middleware injects `Access-Control-Allow-Origin` only on successful handlers, while gateway-generated 500s or auth errors omit it. Users see “CORS error” precisely when the backend crashes.

Control comparison:

~~~text
GET /orders -> 200; Access-Control-Allow-Origin present
GET /orders -> 500; Access-Control-Allow-Origin missing
JS -> TypeError/blocked CORS when backend returns 500
~~~

**Two separate problems exist**: the backend 500 crash, and missing CORS on error paths hiding error details from the frontend. Fix the **root cause of 500**, and ensure error paths emit valid CORS headers so the frontend handles failures gracefully.

### 11.3. CDN/Cache Mixing Headers Across Origins

If the backend varies ACAO by `Origin` yet the CDN cache ignores `Origin`, a client on origin B can receive a cached response carrying origin A’s ACAO—failing intermittently by region/POP or after cache warm-up.

Check `Vary: Origin`, cache keys, `Cache-Control`, access logs, CDN configs, and credentials rules. **`Vary` does not automatically replace proper cache configuration** if the CDN ignores it or uses custom cache keys. Never enable public caching on credentialed responses just for performance.

### 11.4. Duplicate/Multiple ACAO Headers

If the backend returns:

~~~http
Access-Control-Allow-Origin: https://portal.example.test
~~~

while a proxy appends:

~~~http
Access-Control-Allow-Origin: *
~~~

browsers see **multiple ACAO values** and reject the response. Never assume “more headers is safer.” Centralize origin decisions in one place, or configure layers so the final response contains exactly one valid value.

### 11.5. Exact Matching by Scheme, Hostname, Port, Method, and Headers

Allowlists must match **scheme, hostname, and port**, not merely top-level domain. For instance, `http://localhost:3000` and `http://127.0.0.1:3000` are different origins even on the same developer loopback; `http://localhost:3000` and `http://localhost:5173` differ by port.

Never open `*` in production simply because dev servers shift ports. Maintain an explicit dev allowlist or a **same-origin development proxy** per architecture, isolated from production API configs.

## 12. gRPC-Web and Connect in the Browser

### 12.1. Native gRPC and Browser Clients Differ

Native gRPC uses HTTP/2 and gRPC framing/trailers. JavaScript inside a browser cannot control raw HTTP/2 transport/framing like a native gRPC client. Frontends therefore use **gRPC-Web**, **Connect**, or a dedicated gateway.

Common path:

~~~mermaid
flowchart LR
    B["Browser frontend<br/>gRPC-Web / Connect"] --> P["Edge/proxy supporting browser protocol"]
    P --> S["gRPC backend<br/>native HTTP/2"]
    S --> D["Dependency"]
~~~

If `grpcurl` succeeds directly against the backend while browser gRPC-Web fails, that **does not prove** browser protocol and CORS are properly configured. The fault may sit in the gRPC-Web proxy, method routing, preflight, or response headers/trailers.

### 12.2. Why Does gRPC-Web Often Trigger Preflight?

gRPC-Web commonly sends non-CORS-safelisted headers or Content-Types, such as:

~~~http
POST /package.OrderService/GetOrder HTTP/1.1
Origin: https://portal.example.test
Content-Type: application/grpc-web+proto
X-Grpc-Web: 1
X-User-Agent: grpc-web-javascript/...
~~~

The browser preflights with:

~~~http
OPTIONS /package.OrderService/GetOrder HTTP/1.1
Origin: https://portal.example.test
Access-Control-Request-Method: POST
Access-Control-Request-Headers: content-type,x-grpc-web,x-user-agent
~~~

Proxy/edge configs must allow the exact origin, method, and **all headers actually sent by the client**. Never copy a generic allowlist from an example and omit app-specific auth or metadata headers.

### 12.3. Exposing gRPC Status/Metadata If the Client Needs Them

gRPC-Web surfaces gRPC results via response metadata/trailers or payload framing depending on mode. Clients need status, message, trailers, or custom metadata per protocol. In some deployments, proxies expose headers such as:

~~~http
Access-Control-Expose-Headers: grpc-status, grpc-message, grpc-status-details-bin, X-Request-ID
~~~

Not every browser/protocol reads `grpc-status` the **same way** from HTTP response headers; gRPC-Web and Connect handle trailers differently. Check actual library/proxy versions. **HTTP 200 does not guarantee RPC success**; always inspect client-level outcomes (`grpc-status`/Connect error), deadlines, and traces.

### 12.4. Separating Three Failures in One gRPC-Web Ticket

| Observation | Priority fault domain |
| --- | --- |
| OPTIONS fails, gRPC-Web POST absent at proxy | Browser preflight: CORS/route/auth/network for OPTIONS |
| OPTIONS succeeds, POST reaches proxy, backend returns gRPC error | Proxy/backend/dependency or RPC auth; inspect metadata/status |
| POST response carries gRPC error yet browser cannot read it | Actual response lacks CORS/expose or browser policy; investigate RPC error in parallel |
| Direct `grpcurl` OK, browser client fails | gRPC-Web/Connect path, CORS, proxy, headers/credentials differ; do not declare backend healthy for all clients |

## 13. Evidence-Driven Diagnostic Workflow

~~~mermaid
flowchart TD
    A["Record URL, origin, browser/version, action, and time"] --> B["Inspect Console + Network for exact request"]
    B --> C{"Did request leave browser?"}
    C -->|No| D["CSP, mixed content, extension, service worker, code"]
    C -->|Yes| E{"OPTIONS preflight present?"}
    E -->|Yes| F{"Did OPTIONS succeed per CORS?"}
    F -->|No| G["Check status, allow headers/methods/origin, auth/proxy, and network"]
    F -->|Yes| H["Inspect actual request"]
    E -->|No| H
    H --> I{"Actual HTTP response received?"}
    I -->|No| J["DNS/IP/TCP/TLS, flows, captures, server logs"]
    I -->|Yes| K{"Actual response CORS valid?"}
    K -->|No| L["ACAO/ACAC, origin, redirects, duplicate headers, error paths"]
    K -->|Yes| M["HTTP auth/status/body; gRPC status; frontend code"]
    D --> N["Gather independent evidence and controls"]
    G --> N
    J --> N
    L --> N
    M --> N
    N --> O["Apply approved fix only, re-measure end-to-end, update report"]
~~~

### Step 1 — Frame the Symptom

Record: source page `scheme://host:port`, API URL, browser/version, method, credentials mode, header names (no tokens), source network/VPN/proxy, timestamp, and user action. Ask whether it hits all browsers/machines or one profile, production only or localhost.

### Step 2 — Read Console and Network **for the Exact Failing Call**

Separate **OPTIONS** from the actual request. Record status, `Origin`, `Access-Control-Request-*`, `Access-Control-Allow-*`, redirects, and CSP/mixed-content signals. Even if the browser prints “blocked by CORS,” do not rule out DNS/TCP/TLS for that call yet.

### Step 3 — Verify HTTP Independently

Run `curl -i` with `Origin` and simulate preflight; compare **final responses through the exact proxy**. If the browser uses credentials, note that `curl` does not enforce CORS or browser cookie rules. If `curl` succeeds while the browser fails, inspect browser policy/origin/headers/method/proxy rather than assuming the network is completely fine.

### Step 4 — Inspect Server/Proxy Logs and Network Flow

Match **timestamp, path, method, source, and request ID**:

- No OPTIONS at proxy: browser may not have sent it, or DNS/TCP/TLS/network/policy blocked earlier;
- OPTIONS hits proxy and returns 401/405: OPTIONS handling/auth/routing bug;
- OPTIONS 204, POST reaches backend and gets 401: POST auth failure, not preflight;
- POST 200 yet browser blocks: actual ACAO/ACAC or browser policy;
- No HTTP response due to incomplete SYN/TLS: investigate transport/network.

Never treat **absence of server logs** as absolute proof the browser never sent the request; it may have been dropped pre-logging or routed to another replica.

### Step 5 — Single-Variable Control Tests

Controlled comparisons:

- Same API: **cross-origin browser** vs. **`curl` with `Origin`**;
- Same browser: dev port 3000 vs. 5173 (in authorized env);
- Same request: **with vs. without custom header** to check preflight;
- Same API: status 200 vs. 401/500 to inspect CORS on error paths;
- Same client: VPN vs. LAN; watch for DNS/IP and proxy differences;
- Same proxy: responses from two CDN POPs to check caching/`Vary`.

Change one factor at a time where possible; document uncontrolled variables to avoid over-claiming.

### Step 6 — Verify Fix Does Not Widen Access Unintentionally

After an approved config update, verify:

1. Valid allowed origin completes both preflight and actual request;
2. Origin **not on the allowlist** is blocked by the browser from reading responses;
3. Credentials work strictly per policy without invalid wildcards;
4. HTTP error paths carry proper CORS per design so frontend can handle statuses;
5. Auth/authorization/CSRF remain enforced;
6. Real browser succeeds and server logs record the request—never stop at `curl` alone.

Never disable browser web security/CORS, skip certificate validation, or set `Access-Control-Allow-Origin: *` loosely on sensitive endpoints.

## 14. Eight Root-Cause Analysis Scenarios

### Scenario A — GET HTTP 200 Yet JS Cannot Read Body

**Symptom:** DevTools Network shows `GET /orders` returned 200, and `curl` prints JSON. Console reports “No Access-Control-Allow-Origin header.”

**Evidence:** Request carries `Origin: https://portal.example.test`, actual response lacks ACAO; TCP/TLS succeeded, and backend logged the 200 request.

**Inference:** Clear evidence that **CORS response policy blocks JS reading**, not a connectivity fault. Inspect allowlist configs and where proxies add/strip headers. After remediation, verify real JS reads JSON from allowed origins while unknown origins stay blocked.

### Scenario B — OPTIONS 401, POST Never Appears

**Symptom:** Frontend POSTs JSON with Authorization; browser reports CORS. DevTools shows `OPTIONS /orders` returning 401, with no POST.

**Evidence:** API gateway requires bearer tokens on all methods, and OPTIONS lacks a bearer token. Access logs confirm 401 inside auth middleware prior to CORS.

**Inference:** **Preflight is blocked by auth middleware.** Allow OPTIONS/CORS handling per gateway policy while **keeping authentication enforced** on actual POSTs. Never open all endpoints unauthenticated; adjust preflight handling cleanly and verify afterward.

### Scenario C — POST 403 Yet Console Reports CORS

**Symptom:** OPTIONS 204 succeeds, POST goes out and gateway returns 403, yet DevTools reports CORS and JS cannot see status 403.

**Evidence:** Gateway logs `POST /orders 403` due to permission denied; security layer emitted 403 **without ACAO** even though 200 responses include it.

**Inference:** **Two distinct issues**: caller lacks permission, and CORS is inconsistent on error paths. Fix permissions if business-required, and ensure error responses carry valid CORS so the frontend sees 403. Do not blame DNS or TCP for an auth issue.

### Scenario D — CSP Blocks Before Any TCP Request

**Symptom:** Browser Console logs a `connect-src` violation, and Network shows zero requests to `api.example.test`. `curl` from the same host connects over HTTPS cleanly.

**Evidence:** Frontend CSP permits only `'self'` and one other host; the API is missing from `connect-src`.

**Inference:** Request is blocked by **the frontend document’s policy**, with no evidence of firewall blocking. Review CSP allowlist per architecture and add only approved API origins. API CORS may still need checking once CSP no longer blocks.

### Scenario E — Browser Over VPN Reports Failed to fetch, curl Fails TLS

**Symptom:** Frontend shows generic network error; Console logs `ERR_CERT_AUTHORITY_INVALID`. `curl` with standard TLS verification also fails chain validation; `curl -k` returns HTTP 200.

**Evidence:** VPN TLS-inspection proxy uses a CA untrusted by the client; browser rejects the TLS handshake.

**Inference:** This is a **certificate/trust or TLS policy failure**, never solvable via ACAO. Never use `-k` as a “fix”; resolve cert/CA/proxy trust per admin policy and re-test browser with valid TLS.

### Scenario F — CORS Fails Only When Cookies Are Included

**Symptom:** `fetch` without credentials reads JSON; enabling `credentials: "include"` triggers CORS errors.

**Evidence:** Response has `Access-Control-Allow-Origin: *` and lacks `Access-Control-Allow-Credentials: true`. Some requests also drop cookies due to `SameSite`/policy.

**Inference:** Credentialed requests cannot read responses under wildcard ACAO. Server must echo an exact allowlisted origin plus `ACAC: true` where appropriate, alongside **separate** cookie/CSRF/auth checks. Never add `Access-Control-Allow-Credentials: true` next to `*` and assume it works.

### Scenario G — Only One CDN POP Returns Wrong ACAO

**Symptom:** From LAN A the browser works; over VPN B it intermittently throws CORS errors. Same hostname yet different edges.

**Evidence:** Response from POP B carries ACAO for an old origin; backend dynamically reflects an allowlist, yet CDN cache key ignores `Origin` and omits `Vary: Origin`. POP A serves properly.

**Inference:** **Per-POP/Origin CORS cache mismatch**, not necessarily a broken VPN network. Check cache policy on authenticated data; fix cache keys/`Vary` per architecture and verify both allowed and denied origins across POPs.

### Scenario H — gRPC-Web Fails While Native `grpcurl` Succeeds

**Symptom:** `grpcurl` calls the backend unary RPC successfully; browser gRPC-Web throws CORS errors.

**Evidence:** Browser preflight sends `Access-Control-Request-Headers: content-type,x-grpc-web,x-user-agent`, while the proxy allows only `Content-Type`. No actual POST runs.

**Inference:** **gRPC-Web preflight failure at the proxy/browser boundary.** Native backend health does not fix preflight headers. Add required headers per real client/proxy under least privilege, then verify POST reaches backend, `grpc-status` is valid, and RPC completes. Do not tweak TCP keepalives or backend DNS.

## 15. Dangerous Misconceptions

| Hasty conclusion | Why it is insufficient/wrong | How to verify |
| --- | --- | --- |
| “Curl HTTP 200 means CORS is definitely right.” | Curl does not enforce SOP/CORS | Simulate `Origin`/preflight and test in real browser |
| “CORS is a server TCP error.” | CORS is typically script read-access on HTTP responses | Compare DNS/TCP/TLS vs. ACAO in Network |
| “OPTIONS 204 means POST will succeed.” | POST auth/route/backend can fail, and actual response needs ACAO | Inspect POST status and response headers |
| “POST 401 means preflight failed.” | 401 may be the actual request after passing preflight | Separate OPTIONS and POST entries |
| “CORS blocks all cross-origin requests from sending.” | Many requests still transmit; browsers restrict reading | Inspect actual request / server logs |
| “Setting `Access-Control-Allow-Origin *` is safe.” | May expose sensitive data; invalid with credentials | Use allowlists plus auth/CSRF |
| “Comma-separated origins in ACAO work well.” | Invalid ACAO format per CORS spec | Return one valid origin per allowlist |
| “Having ACAO on 200 is enough.” | Error paths/redirects/OPTIONS may lack it | Check every relevant response |
| “Missing cookie means CORS broke.” | `SameSite`/Secure/third-party cookie policies are independent | Inspect Cookies tab and auth logs |
| “No OPTIONS means CORS is off.” | Safelisted GETs or cached preflights skip OPTIONS | Record method/headers/Origin and caching |
| “`ERR_FAILED` is always CORS.” | Generic error covers network/TLS/other policies | Console + Network + logs/captures |
| “CSP is an API header to fix.” | `CSP connect-src` normally belongs to the frontend document | Check CSP response headers of source page |
| “HTTPS page calling HTTP just needs CORS fixed.” | Mixed content blocks before HTTP | Fix scheme/HTTPS per design |
| “`grpcurl` passing means gRPC-Web will work.” | Browser protocol/proxy/CORS differ from native gRPC | Verify preflight/POST/proxy/`grpc-status` |
| “WebSocket just needs CORS headers.” | WebSockets skip fetch preflight; need Origin/auth checks | Inspect handshake and server Origin policy |
| “No API log means browser never sent it.” | Request may hit another proxy or drop pre-logging | Check ingress points and flows/captures |

## 16. Practice Exercises with Guided Solutions

### Exercise 1 — Identify the Exact Origin

A page has origin `https://portal.example.test`. Given URLs:

~~~text
A. https://portal.example.test:443/users
B. http://portal.example.test/users
C. https://api.example.test/users
D. https://portal.example.test:8443/users
E. https://portal.example.test/users?x=1
~~~

**Task:** Classify same-origin vs. cross-origin.

**Hint:** A and E are same-origin; B differs in scheme, C differs in host, D differs in port. Path/query do not alter origin. CORS applies to cross-origin mechanisms where required by the resource/request, not indiscriminately blocking all cross-origin loads.

### Exercise 2 — Where Was Preflight Blocked?

Data:

~~~text
Frontend: POST application/json + Authorization
Network: OPTIONS /orders -> 401
Network: no POST /orders seen
Gateway log: OPTIONS blocked by auth middleware
Backend log: no POST
~~~

**Question:** What is proven, and which layer needs fixing?

**Hint:** The actual request never sent because auth middleware blocked preflight. Handle OPTIONS/CORS per gateway policy while **keeping authentication enforced** for actual POSTs. Re-test both OPTIONS and POST rather than stopping at HTTP 204 OPTIONS.

### Exercise 3 — HTTP 200 Yet `fetch` Rejects

~~~text
GET /users: HTTP 200
Origin: https://portal.example.test
Response: missing Access-Control-Allow-Origin
curl -i GET: HTTP 200, valid JSON
JS: TypeError: Failed to fetch; Console: CORS missing ACAO
~~~

**Question:** Is there evidence of a TCP network failure?

**Hint:** No. HTTP 200 arrived; JS was blocked from reading by response CORS policy. Check middleware/proxy configs, emit valid ACAO for allowed origins, and re-test both browsers and disallowed origins.

### Exercise 4 — Cookies and Wildcard

Frontend sets `credentials: "include"`. Server returns:

~~~http
Access-Control-Allow-Origin: *
Access-Control-Allow-Credentials: true
~~~

**Question:** Is this config valid, and what else needs checking?

**Hint:** Invalid for credentialed CORS; ACAO must be an allowlisted origin paired with `ACAC: true` where needed. Also check `SameSite`/Secure/third-party cookie policies and CSRF/auth; CORS never replaces authorization.

### Exercise 5 — CORS or CSP?

~~~text
Console: Refused to connect because it violates CSP connect-src
Network: no GET/OPTIONS to API
curl HTTPS API from same host: 200
Frontend CSP: connect-src 'self'
~~~

**Question:** Will adding ACAO on the API fix this?

**Hint:** Not yet. The browser blocks before sending the request due to the page’s CSP; update `connect-src` in the frontend accurately per design and re-test. Cross-origin API CORS may still need checking afterward.

### Exercise 6 — 500 Masked by CORS

~~~text
Normal GET: 200 + valid ACAO
Failing GET: 500 + missing ACAO
Browser: CORS error; cannot read error body
Proxy log: upstream timeout
~~~

**Question:** How many issues must be reported?

**Hint:** (1) Upstream/backend timeout causing 500, needing request ID/latency investigation; (2) missing CORS on error path preventing the browser from reading error details. Fix both in their proper domains—never blame CORS for the upstream timeout.

### Exercise 7 — gRPC-Web Headers Not Yet Permitted

Preflight:

~~~http
OPTIONS /package.Service/Call
Origin: https://portal.example.test
Access-Control-Request-Method: POST
Access-Control-Request-Headers: content-type,x-grpc-web,x-user-agent,authorization
~~~

Response:

~~~http
HTTP/1.1 204 No Content
Access-Control-Allow-Origin: https://portal.example.test
Access-Control-Allow-Methods: POST
Access-Control-Allow-Headers: Content-Type, X-Grpc-Web
~~~

**Question:** Can the browser send the actual POST?

**Hint:** Preflight **omits permitted headers** because `x-user-agent` and `authorization` are missing; the browser can reject it. Align allowlisted headers with actual client/proxy needs under least privilege, then check gRPC-Web proxy and `grpc-status` on POST.

### Exercise 8 — Planning Diagnosis for “Browser Fails, curl OK”

You receive a ticket: “Production site fails after CDN migration; `curl` from laptop to API passes; only some VPN staff get `Failed to fetch`.”

**Task:** Outline at least six steps without changing any configuration.

**Guided answer:**

1. Collect browser/version, frontend origin, API URL/method, credentials mode, VPN/proxy, timestamp, and request ID.
2. Inspect Console/Network: CSP/mixed content vs. CORS; OPTIONS/actual? HTTP status?
3. Identify DNS, IP, CDN POP, and real TLS endpoint seen by the browser/laptop.
4. Run `curl` with `Origin` and simulated OPTIONS **through the same proxy/edge** if present.
5. Compare CDN/cache headers, `Vary: Origin`, error paths, redirects, and server access logs.
6. Compare VPN vs. LAN sources and a clean browser profile in the same time window.
7. Formulate competing hypotheses (POP-scoped ACAO/cache; proxy/VPN/TLS; CSP or credentials) and discriminating tests without blindly disabling CORS.

## 17. CORS / Browser Policy Incident Investigation Template

~~~text
Incident ID and user impact:
Timestamp, timezone, browser/version, OS, and profile:
Frontend URL/origin (scheme, host, port):
API URL/path, method, credentials mode:
Request header names, Content-Type, Origin (omit tokens):
Source IP/VLAN/VPN, proxy, DNS, and actual destination IP:
HTTPS/TLS status, certificate/SNI, remote address:
Verbatim Console error, CSP/mixed-content/extension indicators:
DevTools Network: preflight? method, status, initiator, timing:
Access-Control-Request-Method/Headers:
Preflight response: status, ACAO, ACAM, ACAH, ACAC, max-age:
Actual response: status, ACAO, ACAC, ACEH, Vary, redirects:
Cookie sent/withheld, SameSite/Secure/policy (metadata only):
Service worker/cache/CDN POP/edge/backend instance:
Curl simulating Origin/preflight: command, status, and headers:
Server/gateway access logs by method/source/timestamp:
Packet capture/flow: SYN/TLS/HTTP terminator (if any):
gRPC-Web/Connect: proxy, grpc-status, messages/trailers:
Controls across browser/curl/proxy/VPN/same IP and time window:
Verified observations:
Primary hypothesis and supporting evidence:
Competing hypotheses / unproven items:
Next discriminating test:
Approved change, scoped Origin/method/headers:
Re-measurement results for success, 4xx/5xx, and disallowed origin:
~~~

A report saying only “CORS error” without **origin, method, OPTIONS vs. actual request, status, response headers, and proxy logs** rarely helps the next shift find the root cause.

## 18. Key Takeaways and Remediation Principles

- **CORS is a browser policy allowing JavaScript at one origin to read responses from another origin**; it differs from firewalls and DNS/TCP/TLS and does not replace authentication/authorization/CSRF.
- Browsers can **block before sending** (CSP/mixed content), **stop after OPTIONS** (failed preflight), or **receive HTTP 200 yet hide it from JS** (invalid actual-response CORS). These three cases require three distinct tests.
- `curl` can succeed against an API while browsers fail CORS; `curl` **does not enforce SOP/CORS**. Send `Origin` and simulate `OPTIONS` to see server responses, then verify **in a real browser**.
- Passing preflight **does not guarantee** the actual POST/RPC succeeds. Verify status and ACAO/ACAC across both success and error paths.
- With `credentials: "include"`, **never use wildcard ACAO**; inspect cookies/SameSite/Secure, exact allowlists, and CSRF separately.
- CSP `connect-src`, mixed content, extensions, service workers, and browser local-network policies can look like CORS; DevTools Console/Network separates them first.
- For **gRPC-Web/Connect**, inspect browser protocol/proxies, preflight headers, and `grpc-status` results; native gRPC success does not prove browser paths work.
- Valuable conclusions specify **how far the request traveled, whether an HTTP response existed, why the browser blocked, and which metrics confirm the hypothesis**. Modify configs strictly under least privilege, with controls and post-fix verification.

**Final rule:** never turn every `Failed to fetch` into CORS, and never turn every CORS message into a network outage. **Trace step by step from the browser through DNS, TCP, TLS, HTTP, and security policies to isolate the exact fault boundary**, verifying with logs and reproduction probes before editing configs.
