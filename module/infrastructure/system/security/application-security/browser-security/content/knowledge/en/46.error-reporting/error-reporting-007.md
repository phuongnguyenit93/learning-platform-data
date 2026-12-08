# Network errors in web applications

A network error is a situation where the browser or application fails to complete a network operation as expected. Errors can arise during domain resolution, connection establishment, TLS certificate verification, sending requests, receiving responses, or when browser security policies block data usage. An operation can also be canceled by the user, time out, or be routed through an offline branch by a Service Worker.

In web application security, you must identify the exact layer where an error originated before changing configurations. A request blocked by CORS means something different from an unresponsive server; status `403` differs from a DNS failure; and a `200` request can still return improperly authorized data. Accurate classification resolves issues without inadvertently relaxing CORS, bypassing TLS, disabling CSP, or exposing credentials.

After this lesson, you can:

- Distinguish network errors at the browser, transport, HTTP, and application layers.
- Use the Network panel, Console, and timing breakdowns to locate failing requests.
- Recognize common causes such as DNS, TLS, CORS, mixed content, CSP, cookies, proxies, and Service Workers.
- Handle timeouts, request cancellations, and retries safely.
- Collect diagnostic evidence that correlates with server logs without exposing tokens or personal data.

## 1. What is a network error?

In user interfaces, many distinct situations are loosely referred to as a "network error." During investigation, distinguish at least four categories:

| Category | What happened | Example |
|---|---|---|
| Connection or transport error | Browser failed to establish a connection or receive a complete HTTP response | DNS failure, server refused connection, connection reset, timeout |
| Browser policy error | Request or response restricted by browser security policy | CORS, mixed content, CSP, CORP/COEP, or blocked content |
| HTTP error response | Server or gateway returned an HTTP response with an error code | `401`, `403`, `404`, `429`, `500`, `502`, `503`, `504` |
| Application-layer error | Request completed, but data or state failed business conditions | Malformed JSON, validation failure, rejected operation, response missing required fields |

Additionally, requests can be intentionally canceled—for example when a user leaves a page, types a new query, or application code calls `AbortController.abort()`. This is an outcome to handle separately, not necessarily a server failure.

### 1.1. Do not equate network errors with HTTP statuses

An HTTP response with status `404` or `500` proves the browser received a response from a server or gateway. Conversely, DNS or TLS failures usually occur before an HTTP response readable by the application exists.

With `fetch()`, the Promise generally rejects only when an error prevents the request from delivering a response to JavaScript, such as network errors, CORS failures, or aborted requests. Statuses `404`, `500`, and other HTTP codes still produce a `Response` object; the application must check `response.ok` or `response.status`.

```javascript
const response = await fetch("/api/profile");

// fetch does not reject solely because the server returns 404 or 500.
if (!response.ok) {
  throw new Error(`HTTP ${response.status}`);
}

const profile = await response.json();
```

Some libraries or wrapper layers proactively throw on unsuccessful statuses. Check your library's contract before concluding a request failed at the transport layer.

### 1.2. Why the UI might show only "Network Error"

Browsers restrict details JavaScript is allowed to read when a cross-origin request is blocked. With CORS, the application may receive only a generic `TypeError` like `Failed to fetch`, while Console specifically explains that the response lacked a header allowing the origin. Certain TLS, DNS, or connection errors are also surfaced by browsers via generic messages.

Therefore, exception text in application code is rarely enough to pinpoint the cause. Combine the Network panel, Console, connection state, request IDs, and server-side logs.

## 2. Layers where errors can occur

A request traverses multiple components before the application receives data. The sequence below is a diagnostic model; protocols, proxies, caches, and Service Workers can alter the actual path.

```mermaid
flowchart TD
    A[Application creates request] --> B{Request policy check?}
    B -- Blocked --> C[CSP / mixed content / extension]
    B -- Allowed --> D[DNS and routing]
    D --> E[TCP or QUIC connection]
    E --> F[TLS and certificate verification]
    F --> G[Proxy / CDN / gateway]
    G --> H[Web server and API]
    H --> I[HTTP response]
    I --> J{Response allowed to be exposed?}
    J -- No --> K[CORS / CORP / COEP block]
    J -- Yes --> L[Application processes data]
```

| Layer | Common indicators | Questions to answer |
|---|---|---|
| Application code | No request, synchronous error before `fetch`, aborted request | Did the function actually run and initiate the request? |
| Browser policy | Console reports CORS/CSP/mixed content; request shows blocked | Which policy applied and which response set it? |
| DNS and network | Host unresolved, timeout, no connectivity | Does the domain resolve properly and is the network path working? |
| TLS | Certificate warnings or handshake failures | Are hostname, validity period, trust chain, and TLS config valid? |
| Proxy/CDN/gateway | `502`, `503`, `504`, responses differ across networks | Which intermediary received the request and returned the error? |
| API/server | `4xx`, `5xx`, wrong or slow responses | Which request did server logs record and how far did processing go? |
| Response handling | HTTP succeeded but UI failed | Are JSON, schema, and business state valid? |

## 3. Reading errors in the Network panel and Console

Open DevTools before reproducing the issue, select **Network**, and then repeat the failing action. If navigation or redirects occur, enable **Preserve log** to retain the request chain. Clear old entries before each new attempt to avoid confusing requests from prior actions.

### 3.1. Finding the right request

1. Filter by **Fetch/XHR** if the error happens during an API call; select **Doc** if the page fails to load or navigation fails.
2. Filter by domain or part of the URL.
3. Inspect the Status column and rows marked `(failed)`, `blocked`, or displaying an error icon.
4. Select the request to inspect Headers, Payload, Response, Cookies, Initiator, and Timing where available.
5. Open Console to check messages emitted by the browser or application code.

Do not rely solely on color or a single status line. Examine error details, URL, method, timestamp, initiator, and preceding related requests. For requests blocked before sending, response headers or a response body may not exist.

### 3.2. Reading Timing phases

Timing helps identify which phase the request stalled in. Phase names may vary by browser version and protocol.

| Phase | Diagnostic meaning |
|---|---|
| Queueing / Stalled | Request waiting on browser resources, connection slots, or scheduling conditions |
| DNS Lookup | Browser resolving domain name to network address |
| Initial connection | Establishing connection to server or proxy |
| SSL / TLS | Negotiating and verifying TLS connection when shown as a distinct phase |
| Request sent | Sending request to the connected peer |
| Waiting / TTFB | Waiting for first byte of response; can include server processing and network time |
| Content Download | Receiving remainder of the response |

If DNS Lookup is slow or fails, check DNS and network settings. If connection succeeds but Waiting is very long, correlate API processing time, queues, and gateways. If Content Download is slow, check response size, bandwidth, and whether transfer was interrupted.

### 3.3. Inspecting blocked reasons

Some DevTools versions show the block reason in request details or a dedicated column. For instance, a request may be blocked by an extension, CSP, mixed content, CORP/COEP, or content policy. When the UI displays a generic error code, Console messages often provide extra context.

Chromium's Network panel can display `net::ERR_*` codes. These are diagnostic codes specific to Chromium-based browsers, not standard HTTP codes, and are not guaranteed to appear identically in Firefox or Safari.

## 4. Common connection errors

| Common indicator or code | Possible cause | Investigation direction |
|---|---|---|
| `ERR_NAME_NOT_RESOLVED` | DNS failed to resolve domain | Check hostname, DNS records, resolver, VPN, and network config |
| `ERR_CONNECTION_REFUSED` | Target refused connection or nothing listening on that port | Check host, port, service status, firewall, and reverse proxy |
| `ERR_CONNECTION_RESET` | Connection closed abruptly by peer or middlebox | Correlate proxy, gateway, server logs, and network conditions |
| `ERR_CONNECTION_TIMED_OUT` | Failed to establish connection within timeout | Check routing, firewall, server load, and timeouts across layers |
| `ERR_INTERNET_DISCONNECTED` | Browser detects device has no network connection | Check network state and offline behavior of the app |
| `ERR_CERT_AUTHORITY_INVALID` | Certificate not accepted by device trust chain | Check CA, certificate chain, TLS inspection proxy, and trust store |
| `ERR_CERT_DATE_INVALID` | Certificate expired/not yet valid or wrong device clock | Check certificate validity dates and system time |
| `ERR_CERT_COMMON_NAME_INVALID` | Accessed hostname does not match certificate identity | Check certificate SANs and URL hostname |
| `ERR_BLOCKED_BY_CLIENT` | Extension or client-side filter blocked request | Check extensions, device policies, and filter lists |
| `ERR_ABORTED` | Request canceled or superseded by navigation | Check user actions, routing, `AbortController`, and lifecycle |

These codes are investigative hints, not sole proof of root cause. A failure can stem from a proxy, VPN, security software, corporate network, or developer workstation environment. Compare the same request on a controlled network and device when needed.

### 4.1. DNS and hostnames

Verify whether the hostname in the Request URL matches the right environment: development, staging, and production may use different domains. Misconfigured DNS or stale records can route requests to unintended servers, causing connection failures or certificate mismatches.

When checking, confirm:

- Hostname is spelled correctly and has expected DNS records.
- Machine is connected to the required VPN, resolver, or internal network.
- CDN or DNS caches are not holding stale addresses after infrastructure changes.
- No hosts file or local proxy configuration points to the wrong target.

Never send requests carrying tokens or sensitive data to an unfamiliar hostname just to test if it responds.

### 4.2. TLS and certificates

HTTPS protects confidentiality and integrity in transit while authenticating server identity via certificates. TLS errors can occur before the server receives any HTTP request. Therefore, the Network panel may have no HTTP status to read.

Inspect hostname, certificate validity, intermediate certificate chain, trusted CA, and endpoint TLS configuration. An incorrect system clock can also cause valid certificates to be evaluated as not yet valid or expired.

Do not instruct users to bypass certificate warnings in live environments. Bypassing can send credentials and session data to a spoofed server. With HSTS, the browser may also refuse to let users proceed over an insecure connection.

### 4.3. Proxies, VPNs, and gateways

Requests can traverse corporate proxies, VPNs, CDNs, WAFs, or reverse proxies. An intermediary can block connections, substitute certificates, enforce rate limits, or return `502`, `503`, `504`.

Determine whether the response was generated by the API or a gateway. Use request ID, timestamp, and route details so operations teams can correlate logs. Do not disable organization-managed security proxies or VPNs as a temporary workaround.

## 5. Distinguishing HTTP errors from network errors

When the Network panel displays an HTTP status, treat it as a response to analyze. Common codes include:

| Status | Meaning | Next investigation |
|---|---|---|
| `400` / `422` | Malformed syntax or invalid request data | Check schema, payload, and server-side validation |
| `401` | Missing or unaccepted authentication credentials | Check session, token, expiration, and refresh mechanism |
| `403` | Server denies action per policy or permissions | Check principal permissions and requested resource |
| `404` | Route/resource not found or server hides existence | Check URL, route, API version, and permissions |
| `408` | Server or intermediary did not receive full request within allowed time | Check connection, upload, and server-side timeout |
| `429` | Rate limited | Inspect `Retry-After`, quotas, and rate-limit policy |
| `500` | Server-side internal error | Correlate exception and request ID in server logs |
| `502` | Gateway received invalid response from upstream | Check upstream, proxy, and internal connectivity |
| `503` | Service temporarily unavailable | Check health, maintenance, overload, and retry policy |
| `504` | Gateway did not receive upstream response in time | Check timeouts between gateway and service |

A status alone does not explain the full cause. For example, `403` might stem from access permissions, CSRF protection, WAF rules, or business logic. Read the response body safely, inspect headers, and check server logs to distinguish.

## 6. Errors caused by browser security policies

A request can fail even when the server is operating normally. In these cases, fix the policy in the right place while preserving the security objective.

### 6.1. CORS

CORS controls whether JavaScript can read responses from another origin. When a response lacks a matching `Access-Control-Allow-Origin`, the browser can block application code from reading the response. DevTools may show a failed `OPTIONS` request, a blocked actual request, or a request sent whose response could not be read.

Example JSON request that can trigger a preflight:

```javascript
await fetch("https://api.example.test/profile", {
  method: "POST",
  credentials: "include",
  headers: { "Content-Type": "application/json" },
  body: JSON.stringify({ displayName: "Demo User" })
});
```

Inspect these request headers:

```http
Origin: https://app.example.test
Access-Control-Request-Method: POST
Access-Control-Request-Headers: content-type
```

And the preflight response may require:

```http
Access-Control-Allow-Origin: https://app.example.test
Access-Control-Allow-Methods: POST
Access-Control-Allow-Headers: Content-Type
Access-Control-Allow-Credentials: true
Vary: Origin
```

For credentialed requests, the server must return the specific allowed origin; `Access-Control-Allow-Origin: *` is invalid when combined with `Access-Control-Allow-Credentials: true`. Check both the preflight response and the actual response. If origins are echoed dynamically, `Vary: Origin` helps caches distinguish responses by origin.

Never fix CORS errors by allowing all origins or enabling insecure browser modes. CORS is not an authentication mechanism and does not replace CSRF protection. A simple cross-origin request may still be transmitted in certain situations even if JavaScript cannot read the response.

### 6.2. CSP and blocked resources

Content Security Policy can block scripts, connections, images, fonts, workers, or frames that fail to match directives. For example, `connect-src` governs destinations accessible via APIs such as `fetch`, XHR, and WebSocket.

```http
Content-Security-Policy: default-src 'self'; connect-src 'self' https://api.example.test; object-src 'none'; base-uri 'self'
```

If an API is blocked, select the request in Network and read the CSP message in Console. Verify the exact document response that set the policy and the applicable directive. Narrowly update the allowlist at the required domain/path level; never add broad wildcards just to silence errors.

If the policy uses `Content-Security-Policy-Report-Only`, the browser reports violations without blocking under that policy. Distinguish this mode from an enforced CSP.

### 6.3. Mixed content

An HTTPS page loading resources over HTTP may be blocked or automatically upgraded by the browser depending on resource type and browser behavior. The Network panel may mark the request blocked and Console indicates the offending URL.

Fix resource URLs, CDN configurations, and endpoints to use HTTPS. Never downgrade the main page to HTTP to avoid warnings, as doing so weakens protection for the entire session.

### 6.4. CORP, COEP, and cross-origin content

Policies like Cross-Origin Resource Policy (CORP) and Cross-Origin Embedder Policy (COEP) can prevent cross-origin resources from being embedded when sharing conditions are unmet. Some browsers may also block suspicious content via their own protections.

When seeing errors related to cross-origin resources, inspect the resource's response headers and the embedding document's policy. Verify the intended sharing model before adding `Cross-Origin-Resource-Policy` or changing COEP. Do not blindly add `crossorigin` or CORS headers if a resource should not be shared.

### 6.5. Cookies and credentials

A request can complete without carrying session cookies due to domain, path, expiration, `Secure`, `SameSite`, or credential mode mismatches. With `fetch`, the default `credentials` mode is `same-origin`; cross-origin requests require appropriate configuration if the architecture genuinely uses cross-site cookies.

```javascript
const response = await fetch("https://api.example.test/account", {
  credentials: "include"
});
```

When using cross-origin credentials, the server must also configure CORS for the specific origin and `Access-Control-Allow-Credentials: true`. Browsers may still apply third-party cookie restrictions, partitioning, and `SameSite` rules. Thus, `credentials: "include"` does not guarantee cookies will always be sent.

If a request returns `401`, check session or token state. If it returns `403`, check permissions, CSRF tokens, and server policy. Never log cookie values or `Authorization` headers into error reports.

## 7. Service Workers and offline state

A Service Worker can intercept page requests, return responses from Cache Storage, forward to the network, or serve an offline page. Therefore, a request appearing successful did not necessarily reach the server; conversely, errors may originate from Service Worker logic.

When investigating:

1. Check whether the request was served by a Service Worker or cache.
2. Inspect the Service Worker's Console and related error messages.
3. Review `fetch` event logic, cache keys, cache versions, and offline fallback branches.
4. Compare behavior with the Service Worker active versus a test environment controlling Service Worker bypass.
5. Check the update lifecycle to ensure clients are not unexpectedly stuck on an old worker version.

Bypass a Service Worker only as a controlled diagnostic test; doing so alters the request path and can mask bugs in real offline mechanisms. Never wipe all browser data for users to work around an undiagnosed bug.

## 8. Error handling in JavaScript code

Application code should distinguish HTTP errors, network errors, timeouts, and canceled operations. The UI can present concise messages while technical logs record sanitized information to aid investigation.

### 8.1. Catching errors and checking HTTP status

```javascript
async function loadProfile() {
  try {
    const response = await fetch("/api/profile", {
      headers: { Accept: "application/json" }
    });

    if (!response.ok) {
      // Do not put unvetted response bodies into user-visible logs.
      throw new Error(`HTTP_ERROR_${response.status}`);
    }

    const contentType = response.headers.get("content-type") || "";
    const mediaType = contentType.split(";", 1)[0].trim().toLowerCase();
    if (mediaType !== "application/json" && !mediaType.endsWith("+json")) {
      throw new Error("UNEXPECTED_CONTENT_TYPE");
    }

    return await response.json();
  } catch (error) {
    if (error.name === "AbortError") {
      // Request was canceled; may be due to navigation or user action.
      throw new Error("REQUEST_ABORTED");
    }

    if (error instanceof TypeError) {
      // Could be a network error or a browser-masked error such as CORS.
      // DevTools/telemetry is needed for more accurate classification.
      throw new Error("NETWORK_OR_BROWSER_POLICY_ERROR");
    }

    throw error;
  }
}
```

Avoid showing raw exceptions to users if they may contain internal URLs, payloads, or infrastructure details. Also avoid collapsing every error into "check your Internet": `401`, `403`, `429`, and validation errors require different guidance.

### 8.2. Timeouts and AbortController

A request can hang indefinitely if the application does not set a timeout suited to the operation. `AbortController` lets you cancel a request after a timeout or when the user no longer needs the result.

```javascript
async function fetchWithTimeout(url, timeoutMs = 8000) {
  const controller = new AbortController();
  let timedOut = false;

  const timer = setTimeout(() => {
    timedOut = true;
    controller.abort();
  }, timeoutMs);

  try {
    return await fetch(url, { signal: controller.signal });
  } catch (error) {
    if (timedOut) {
      throw new Error("REQUEST_TIMEOUT");
    }
    if (error.name === "AbortError") {
      throw new Error("REQUEST_CANCELLED");
    }
    throw error;
  } finally {
    clearTimeout(timer);
  }
}
```

Timeout values should reflect operation characteristics, network conditions, and UX. Too short a timeout cancels valid requests on slow networks; too long makes the UI appear frozen. Aborting in the browser also does not guarantee the server stopped processing if the request already arrived.

### 8.3. Controlled retries

Retries can help with transient failures like certain `429`, `502`, `503`, `504` responses or brief disconnects. However, retrying is not appropriate for every request.

- Prefer retrying idempotent operations, such as GET or idempotently designed PUTs.
- For `429` and some transient responses, honor `Retry-After` if present.
- Use exponential backoff and jitter so many clients do not retry simultaneously.
- Cap attempt count and total retry duration.
- Never automatically retry transaction-creating, payment, or non-idempotent state-changing operations without duplicate-execution protection.

Example of a simple backoff policy for read operations:

```javascript
function delay(ms) {
  return new Promise(resolve => setTimeout(resolve, ms));
}

async function getWithRetry(url, attempts = 3) {
  for (let attempt = 0; attempt < attempts; attempt++) {
    try {
      const response = await fetch(url);

      if (response.ok) return response;

      const temporary = [429, 502, 503, 504].includes(response.status);
      if (!temporary || attempt === attempts - 1) {
        throw new Error(`HTTP_${response.status}`);
      }

      await response.body?.cancel();
      const retryAfter = Number(response.headers.get("Retry-After"));
      const backoff = Math.min(500 * (2 ** attempt), 5000);
      const jitter = Math.random() * 250;
      await delay(retryAfter > 0 ? retryAfter * 1000 : backoff + jitter);
    } catch (error) {
      if (attempt === attempts - 1 || error.message.startsWith("HTTP_")) {
        throw error;
      }
      await delay(Math.min(500 * (2 ** attempt), 5000) + Math.random() * 250);
    }
  }
}
```

This snippet illustrates the principle for read requests only. Real applications must classify network errors more specifically, avoid waiting twice for the same error, handle `Retry-After` in both seconds and HTTP-date formats, support user cancellation, and avoid retrying past deadlines. For write operations, use server-managed idempotency keys where supported by business logic; do not generate a fresh key on each retry of the same logical operation.

## 9. Network error investigation workflow

Follow this workflow for a concrete error so it can be reproduced and handed off to the responsible team.

### Step 1: Record reproduction conditions

Note the environment (development, staging, or production), browser and version, timestamp, route, action, test account, and frequency. Record whether the error affects all users or only a specific network, device, or account.

### Step 2: Locate the request

Open Network before reproducing. Find the URL, method, resource type, status, or blocked reason. If no request appears, check whether code reached `fetch`, event handlers, client-side validation, and cancellation conditions.

### Step 3: Classify the result

- HTTP status present: read response headers/body and classify `4xx` vs `5xx`.
- No HTTP status: check DNS, connectivity, TLS, CORS, CSP, mixed content, proxy, or abort.
- Successful response but UI fails: check MIME type, JSON parsing, schema, data, and UI update logic.

### Step 4: Inspect request and response

Check URL, method, origin, credentials, request headers, payload, redirects, response headers, and response body. Verify whether cookies were excluded, CSRF tokens were sent, and the response has the right `Content-Type`.

### Step 5: Use Timing and Initiator

Identify whether the request stopped at DNS, connection, TLS, waiting on the server, or content download. Use Initiator to trace the code that triggered the request and verify prior requests established required state.

### Step 6: Correlate server-side

Use the request ID or trace ID to find matching logs. If the server recorded no request, investigate DNS, network, TLS, proxies, or browser policies. If the server recorded the request without completing it, check the application, database, upstream dependencies, and timeouts.

### Step 7: Change one variable at a time

Test in a controlled environment: same URL with a different test account, same account on a different network, or same request after verifying cache state. Record conditions and outcomes for each run rather than changing multiple settings at once.

### Step 8: Verify the fix

Reproduce the original action after fixing. Test both success and failure paths, such as API returning `401`, timeout, offline, or `429`. Ensure the change did not weaken CORS, TLS, CSP, cookies, or authorization.

## 10. Cross-checking with curl and other tools

`curl` helps check whether an endpoint responds over HTTP, inspect statuses, and view headers from a given environment:

```bash
curl -i --connect-timeout 5 --max-time 15 https://api.example.test/health
```

To inspect resolution, connection, and TLS details further, use verbose mode in a test environment:

```bash
curl -v --connect-timeout 5 --max-time 15 https://api.example.test/health
```

A successful `curl` run does not prove the browser will allow JavaScript to read the response. `curl` does not enforce Same-Origin Policy, CORS, CSP, browser cookie policies, or Service Workers the way browsers do. `curl` may also use a different DNS, proxy, trust store, and cookie jar than a user's machine.

Never paste bearer tokens, session cookies, or signed URLs into commands saved in shell history or tickets. When testing authenticated endpoints, use short-lived test credentials following environment policies.

## 11. Recording and reporting errors safely

A useful error report needs enough data for someone else to reproduce without containing secrets.

Information to record:

- Timestamp and timezone when the error occurred.
- Environment, browser, and version.
- Route and action performed.
- URL stripped of sensitive queries; method, status, or browser error code.
- Request ID/trace ID if provided by the system.
- Error duration and notable Timing phases.
- Console messages reviewed for sensitive data.
- Reproduction results and relevant network conditions.

Do not include the following in tickets or general logs:

- Session cookies, refresh tokens, access tokens, API keys, and `Authorization` headers.
- Passwords, one-time codes, or password reset URLs.
- Personal data, account payloads, and responses containing sensitive details.
- Query strings with signatures, access codes, or secret identifiers.

HAR exports, "Copy as cURL", and Network panel screenshots can contain live authentication credentials. Before sharing, strip cookies, tokens, sensitive headers, queries, and private payloads; retain only necessary requests. If live secrets are accidentally shared, treat it as an information exposure incident: revoke or rotate credentials per organizational procedure.

## 12. Real-world scenario examples

### Scenario A: API shows "Failed to fetch" while server is healthy

An app at `https://app.example.test` calls an API at `https://api.example.test`. The page reports `TypeError: Failed to fetch`, yet checking the API health endpoint shows the server is running.

Investigation steps:

1. Check Console for CORS messages.
2. Filter Fetch/XHR and inspect the `OPTIONS` request if preflight occurred.
3. Compare `Origin`, method, and request headers against the server's allowlist.
4. Inspect the preflight response and actual request response.
5. If using cross-origin cookies, check `credentials`, `Access-Control-Allow-Credentials`, specific origin, and cookie policies.

Draw conclusions only after identifying which step browser policy blocked. Never enable wildcard origins or disable browser protections to mask errors.

### Scenario B: Only corporate network users see certificate errors

Users outside the corporate network connect normally, while internal users see TLS warnings or `ERR_CERT_AUTHORITY_INVALID`.

Investigation steps: check whether a proxy performs TLS inspection, whether the proxy-issued certificate has a valid trust chain on the device, whether hostnames match, and whether device trust store policies are accurate. Coordinate with network administrators to fix the certificate; never ask users to bypass warnings.

### Scenario C: User clicks "Save" twice after seeing a timeout

The UI reports a timeout, but the first request may have reached the server and completed the transaction. If the client automatically resends the POST, the action may execute twice.

Resolution: design an idempotency key per logical operation, persist processing state server-side, and let the client query the outcome when state is uncertain. Never treat a browser timeout as proof the transaction did not execute.

### Scenario D: Page shows stale data even though request succeeded

Network panel shows the API returned `200`, but the UI does not update. Inspect response body, `Cache-Control`, cache source, Service Worker, JSON parsing, and state synchronization logic. HTTP-level success does not prove the application consumed fresh data.

## 13. Common misconceptions

- **Every `fetch` error means no Internet:** CORS, CSP, TLS, aborts, and browser errors can also reject the Promise.
- **`404` or `500` makes `fetch` reject automatically:** you must check `response.ok` or `response.status`.
- **A CORS error means the server never received the request:** for simple requests, the browser may send the request while blocking JavaScript from reading the response.
- **CORS is an authentication control:** CORS does not replace authentication, authorization, or CSRF protection.
- **Timeout means the server did not process the request:** the server may have received and finished the operation after the client stopped waiting.
- **Retrying is always safe:** retrying write operations can cause duplicate side effects without idempotency.
- **`curl` working means the browser must work:** `curl` does not enforce browser security policies like CORS, CSP, and cookie rules.
- **Disabling TLS verification or CSP fixes the issue:** doing so removes protections and masks the real root cause.
- **No request in Network means the network failed:** code may not have issued a request, the request was aborted early, or the action did not use network APIs.

## 14. Investigation completion checklist

- [ ] Reproduced the error and recorded environment, timestamp, and action.
- [ ] Found the exact request or confirmed code never created a request.
- [ ] Distinguished HTTP status, connection error, browser policy, and application error.
- [ ] Inspected Console, blocked reason, Headers, Payload, Response, Initiator, and Timing as appropriate.
- [ ] Evaluated DNS, TLS, proxy, CORS, CSP, mixed content, cookies, and Service Workers based on observed signs.
- [ ] Correlated request ID with server logs if the request reached infrastructure.
- [ ] Verified retries and timeouts do not cause duplicate operations or bypass auth errors.
- [ ] Scrubbed tokens, cookies, personal data, and secrets from HARs, cURL, screenshots, and tickets.
- [ ] Re-tested after fixing and verified security policies remain enforced.

A network error is only the outward symptom of a request failing to reach the expected outcome. By classifying layer by layer, correlating browser evidence with server-side systems, and handling timeouts, cancellations, and HTTP statuses distinctly, you can resolve issues cleanly while preserving web application security boundaries.
