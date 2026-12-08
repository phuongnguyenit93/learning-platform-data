# Production Debugging

## Lesson Objectives

After this lesson, you can:

- Build a workflow to investigate bugs on a production website using browser DevTools without exposing user data.
- Collect reproduction information including browser/version, sanitized URLs, timestamps, request IDs, and network conditions.
- Use Network, Console, Issues, Security, Application, Sources, and Performance to isolate failures.
- Analyze errors involving CORS, preflight, cookies, CSP, mixed content, service workers, caching, and storage.
- Use source maps, error monitoring, and HAR files properly without exposing source code or credentials.
- Distinguish client bugs, backend bugs, CDN/proxy bugs, and browser-state issues.
- Write incident reports with sufficient actionable evidence without containing unnecessary tokens, cookies, or personal data.

## 1. What Is Production Debugging?

Production debugging is the process of investigating incorrect behavior in real user environments or production-like environments. A bug might occur only on a specific browser version, device, account, geographic region, cache state, stale service worker, or network condition. Therefore, accurate reproduction and controlled evidence collection matter more than making random trial changes on a live page.

In web applications, DevTools helps observe requests/responses, JavaScript exceptions, DOM, storage, cookies, certificates, security headers, and performance. However, DevTools also displays sensitive data the browser is processing. Network requests may carry session cookies, bearer tokens, personal info, or business payloads; the Application panel can show cookies and storage; heap snapshots can hold secret strings in memory.

A sound production debugging process must achieve three goals simultaneously:

1. Identify where the bug occurs and under what conditions.
2. Gather enough evidence for development or operations teams to verify and fix it.
3. Minimize the risk of mutating user state or copying sensitive data outside controlled environments.

DevTools is a local observation and experimentation tool. It does not replace server logs, distributed tracing, metrics, alerting, RUM (Real User Monitoring), or incident response processes.

## 2. Starting with Scope and Reproduction Info

Before broadening an investigation, describe the failing behavior using a consistent template. Avoid putting raw URLs containing tokens, sensitive query parameters, or personal data into tickets.

Useful information includes:

- Timestamp of failure and timezone.
- Environment, hostname, and route with sensitive data stripped.
- Browser, version, OS, and device type.
- Whether the user encounters the error every attempt or once; whether it reproduces on a test account.
- Action immediately preceding the error.
- Expected result and actual result.
- System-issued request/correlation ID, if available.
- Network state, VPN/proxy, new/old tab, cache, and service worker if relevant.
- Impact scope: one user, one tenant, one browser, one region, or all users.

Initial report example:

```text
Timestamp: 2026-11-22 09:15 UTC
Browser: Chromium-based browser, version noted in ticket
Route: /account/overview (private query stripped)
Action: open page after logging in
Result: API /api/account returned 401, UI redirected to login page
Frequency: reproduced 3/3 times in test profile
Request ID: req-7f31-demo
Scope: single test tenant
```

This is illustrative data. When recording real cases, do not include usernames, emails, session IDs, cookies, tokens, or business payloads in public examples.

### 2.1. Distinguishing User Issues from System Bugs

A failed load can stem from:

- JavaScript exceptions or client-side logic bugs.
- Requests not sent because code did not execute, was aborted, or was blocked by the browser.
- DNS, TLS, proxy, mobile network, or timeouts.
- Backend returning error statuses or schema-invalid data.
- CORS/preflight, CSP, Permissions Policy, or mixed content blocking the operation.
- Cookies not sent due to `Domain`, `Path`, `Secure`, `SameSite`, partitioning, or browser privacy policies.
- Cache, service workers, or BFCache serving stale state.
- Extensions, privacy tools, or browser configuration altering behavior.

Do not conclude "backend bug" solely from a `Failed to fetch` line. Determine whether the request appears in Network, whether the browser blocked it before sending, and whether the server logged the corresponding request ID.

## 3. Safe Investigation Workflow

A practical sequence:

1. Confirm impact scope and pick an appropriate test account/data.
2. Record browser/version, sanitized route, timestamp, and request ID.
3. Open DevTools before reproducing; enable Preserve log when errors occur across redirects or navigations.
4. Reproduce once in a controlled manner and record the first failing request; avoid reload loops or repeatedly sending write operations.
5. Cross-check Console, Network, Issues, and relevant headers.
6. Inspect cookie/storage/service worker/cache state if hypotheses point there.
7. Correlate the request ID with backend, gateway, and CDN logs.
8. Create a minimal reproduction using a test account or staging.
9. Document conclusions, sanitized evidence, ruled-out hypotheses, and next steps.

In production, prefer read-only actions. Avoid re-submitting payment forms, creating orders, deleting data, changing permissions, refreshing tokens, or performing side-effecting operations just to view an error. If reproducing a write action is necessary, use authorized test accounts and test resources.

## 4. Network Panel: Investigating Requests and Responses

The Network panel is usually the most useful starting point because it shows what the browser sent, what it received, and which requests were blocked.

### 4.1. Observation Settings

Common options:

| Option | Effect | Notes |
| --- | --- | --- |
| Preserve log | Retains requests across navigations/redirects. | May keep sensitive requests in DevTools longer. Turn off and clear logs when finished. |
| Disable cache | Bypasses browser HTTP cache while DevTools is open under supported conditions. | Alters the behavior under investigation; enable only to compare, not as default production state. |
| Throttling | Simulates slow networks or offline. | Used to test reproducibility; does not accurately represent real user networks. |
| Filter | Filters Fetch/XHR, Doc, JS, CSS, Img, WS, or requests by keyword. | Do not share filters/queries containing sensitive data. |
| Initiator | Shows the script, document, or call stack that triggered the request. | Useful for finding code calling APIs or loading assets. |
| Timing | Shows queueing, DNS, connect, TLS, request/response, and download. | Compare multiple requests to find bottlenecks. |

Do not turn on `Disable cache` from the start if you suspect the bug only happens due to caching. Observe the initial state first, then try once with cache disabled to compare.

### 4.2. Reading Requests and Responses

For failing requests, check in order:

- Request URL: verify host/path/method; strip sensitive queries when writing reports.
- Status: 2xx, 3xx, 4xx, 5xx, or `(failed)`.
- Request headers: `Origin`, `Accept`, `Content-Type`, `Authorization`, `Cookie`, and whether custom headers are needed. Do not copy secret values.
- Response headers: `Content-Type`, `Cache-Control`, `Set-Cookie`, CORS headers, CSP, and request ID.
- Payload/response: schema, error codes, missing fields, or abnormal formatting; do not export payloads containing personal data.
- Initiator: file, line, or stack that created the request.
- Timing/Size: whether the request slowed in DNS, TLS, server processing, or download.

A `200` request does not guarantee the business operation succeeded; the response may contain an error inside JSON or invalid data. Conversely, `304` is a normal cache validation response, not a server error. Read status, headers, and body against the API contract.

### 4.3. Distinguishing Browser-Blocked Requests from Server Errors

If a request does not appear in Network, the code may not have executed, hit an earlier exception, been blocked by policy, or been handled by a service worker. If Network shows `(blocked:csp)`, `blocked by client`, a CORS error, or a mixed-content warning, check the exact blocking reason.

If the request appears and has an HTTP status, the browser received a response from some layer; that layer could be a service worker, cache, CDN, proxy, or origin server. Use response headers like `Age`, `Via`, `X-Cache`, or infrastructure request IDs to correlate. Do not assume every response came from the application server.

## 5. Console and JavaScript Errors

The Console helps pinpoint exceptions, rejected Promises, browser warnings, and policy messages. During investigation:

- Preserve full stack traces, filenames, and line numbers.
- Distinguish the first exception from cascading errors that follow.
- Check unhandled Promise rejections and async errors.
- Look for CSP violations, CORS, cookie deprecation/blocking, mixed content, and service worker errors.
- Note browser version since messages and behavior can change across versions.

Error example:

```text
Uncaught TypeError: Cannot read properties of undefined (reading 'id')
    at renderAccount (account.js:84:19)
    at loadAccount (account.js:42:7)
```

The stack trace shows where the exception occurred; trace backward to input data and requests that produced that state. Do not fix by adding optional chaining everywhere without understanding why the data was missing.

### 5.1. Source Maps

Production JavaScript is usually bundled/minified. Source maps map positions in the bundle back to original source so stack traces are easier to read.

There are two common deployment models:

- Public source maps: `.map` files are deployed and browsers can download them. This is convenient for debugging but can disclose source code, module names, internal structure, and comments.
- Private source maps: build artifacts are uploaded separately to an error monitoring/observability service; map files are not served publicly alongside the website. This is usually the right choice for applications with internal source code.

Source maps are not a security mechanism for secrets. Never place API keys, tokens, private config, or user data in original source hoping nobody will view the map. Secrets must not be bundled into client bundles in the first place.

When source maps mismatch:

1. Verify the release/build ID in the error event.
2. Verify the source map belongs to the exact running bundle hash.
3. Verify the map upload pipeline finished before events were processed.
4. Check asset URLs, release names, and debug IDs per the tool in use.
5. Do not swap in a source map from another release to force stack traces to render.

### 5.2. Do Not Run Arbitrary Code in Production Console

The Console can execute JavaScript in the context of the open page. Code run here can read the DOM, call APIs using the active session, or modify data. Do not paste snippets from tickets, chats, or unfamiliar websites into the Console. Run only commands that have been reviewed, whose effects are fully understood, and that are permitted in that environment.

Do not use the Console to extract cookies, tokens, or personal data to send to others. For `HttpOnly` cookies, page JavaScript cannot read them via `document.cookie`, though DevTools or debug tools may display corresponding info; treat any copy as sensitive data.

## 6. Issues and Security Panels

### 6.1. Issues Panel

The Issues panel aggregates certain browser-detected problems, such as blocked cookies or upcoming behavior changes, CORS, deprecations, mixed content, or policy issues. Each issue usually provides a description, related requests/documents, and remediation hints.

When addressing an issue:

- Identify the related URLs and resources.
- Read the detailed reason given by the browser rather than relying only on the warning icon.
- Check response headers and request context.
- Distinguish compatibility warnings from actual blocking errors.
- Test on browser/versions supported by the product.

### 6.2. Security Panel

The Security panel in Chromium-based DevTools shows security details of the page and origin, such as certificates/TLS, insecure origins, or mixed content. Exact UI varies by browser.

When a page reports "Not secure" or mixed content:

1. Check whether the certificate is valid, matches the hostname, and is unexpired.
2. Check chain, issuer, and system clock if there are TLS errors.
3. Identify HTTP resources loaded from an HTTPS document.
4. Check for redirects downgrading from HTTPS to HTTP.
5. Fix resource URLs and HTTPS configuration on the server/CDN; never bypass certificate warnings on the client as a fix.

An HTTPS page can still have issues if scripts, iframes, or APIs are loaded over HTTP. Browsers may auto-upgrade or block mixed content depending on resource type; do not rely on this automatic behavior.

## 7. Debugging CORS and Preflight

When JavaScript calls a cross-origin API, inspect the request in Network and look for an `OPTIONS` request if there is a preflight.

Preflight typically happens when a request is not a "simple request" under CORS rules, such as using methods/headers outside the allowed set or a non-safelisted content type. The browser sends `OPTIONS` to ask the server whether the intended origin, method, and headers are allowed.

Example preflight request:

```http
OPTIONS /api/report HTTP/1.1
Origin: https://app.example.com
Access-Control-Request-Method: POST
Access-Control-Request-Headers: authorization, content-type
```

The response must match the request:

```http
HTTP/1.1 204 No Content
Access-Control-Allow-Origin: https://app.example.com
Access-Control-Allow-Methods: POST, OPTIONS
Access-Control-Allow-Headers: Authorization, Content-Type
Vary: Origin
```

If the request uses credentials, the server must return a specific origin and `Access-Control-Allow-Credentials: true`; wildcard `Access-Control-Allow-Origin: *` is invalid for credentialed CORS responses. Browsers also apply separate cookie rules, so valid CORS does not guarantee cookies will be sent.

Investigation checklist:

- Was the request sent, or was the preflight blocked?
- Does `Origin` match the exact scheme/host/port?
- Does `Access-Control-Allow-Origin` match the allowed origin exactly?
- Are the method and all request headers in the allowlist?
- If using credentials, are `Access-Control-Allow-Credentials: true` and a specific origin present?
- Does the response include `Vary: Origin` when the origin is reflected from an allowlist?
- Does the CDN cache preflight/responses with appropriate keys?
- Does the server handle `OPTIONS` before authentication middleware per architecture?

Do not fix CORS by turning on `Access-Control-Allow-Origin: *` on every route or using `mode: "no-cors"`. Identify which clients need to read the response and grant least privilege.

## 8. Debugging Cookies and Sessions

Cookies may fail to send even when JavaScript calls the right endpoint. In Network, check the request's Cookies section or blocked reasons if shown by the browser.

Attributes to review:

| Attribute | Questions When Debugging |
| --- | --- |
| Domain/host-only | Does the cookie belong to the request host or a different host? Is `Domain` declared too broadly? |
| Path | Does the request path match the cookie `Path`? |
| Secure | Is the request over HTTPS? |
| SameSite | Is the navigation/request same-site or cross-site? Are `Lax`, `Strict`, or `None` appropriate? |
| HttpOnly | Is the cookie read by JavaScript or only sent by the browser? No need to remove `HttpOnly` to debug. |
| Expiration | Has the cookie expired or been removed by session cleanup? |
| Partitioned | Does the cookie carry a partition key and is it on the right top-level site? |
| Browser privacy settings | Are third-party cookies or storage access restricted? |

Do not fix issues by dropping `Secure`, `HttpOnly`, or setting `SameSite=None` everywhere. Determine the exact request context and required policy. When using `SameSite=None`, cookies require `Secure`; browsers may still restrict third-party cookies under privacy policies.

When troubleshooting failing sessions:

1. Confirm whether the request carries cookies/sessions without copying values.
2. Correlate session ID or request ID through protected logging systems.
3. Check cookie domain/path/`SameSite`/partitioning and expiration time.
4. Check whether the backend revoked the session, rotated the session ID, or rejected it due to CSRF/risk policy.
5. Check whether another tab is using a stale session.

## 9. Debugging CSP and Security Headers

CSP violations typically appear in the Console and may be sent to a reporting endpoint if configured in the policy. Find the violated directive, resource URL, and initiator.

Example:

```http
Content-Security-Policy: default-src 'self'; script-src 'self' 'nonce-random-per-response'; object-src 'none'; base-uri 'self'; frame-ancestors 'none'
```

When a script is blocked:

- Identify whether the script is first-party, third-party, inline, or dynamic.
- Check the specific directive (`script-src`, `script-src-elem`, `script-src-attr` if applicable).
- Verify whether a fresh nonce was generated per response and matches the script attribute.
- Verify whether hashes match the exact inline content.
- Check whether a CDN/proxy altered headers or HTML.
- If rolling out, compare `Content-Security-Policy-Report-Only` with the enforcing policy.

Do not add `'unsafe-inline'` or `*` just to make errors disappear. If a new policy blocks a legitimate feature, locate the specific script/endpoint source and update the allowlist deliberately.

### 9.1. Other Related Headers

When investigating browser security, you may need to inspect:

- `Strict-Transport-Security`: whether the browser remembers the HTTPS requirement for the host.
- `X-Content-Type-Options: nosniff`: whether script/style responses have matching MIME types.
- `Cross-Origin-Opener-Policy` (COOP): whether the browsing context is isolated from its opener.
- `Cross-Origin-Embedder-Policy` (COEP): whether cross-origin resources meet embedding requirements.
- `Cross-Origin-Resource-Policy` (CORP): whether a resource permits loading from cross-origin contexts.
- `Permissions-Policy`: whether features like camera, microphone, or geolocation are restricted.
- `Referrer-Policy`: whether requests send the expected amount of referrer info.
- `frame-ancestors` in CSP or `X-Frame-Options`: whether the page is blocked when embedded in an iframe.

A request blocked by CORP/COEP may not be a CORS error. Read Console messages and corresponding headers to identify which mechanism is active.

## 10. Debugging Service Workers, Cache Storage, and Offline

Service workers can modify the responses a page receives. If Network shows a response that differs from the origin server, inspect the service worker before concluding the backend returned bad data.

In the Application panel:

- Check service worker registration, scope, `activated`/`waiting` state, and script URL.
- Check Cache Storage and cache names.
- Inspect Local Storage, IndexedDB, and cookies per origin/partition if supported by the browser UI.
- Try bypassing the service worker for a controlled comparison once.
- Check the update lifecycle: whether a new worker is `waiting` because old tabs are still open.

If a bug appears only after deployment:

1. Record build/version of HTML, JS bundles, and the service worker.
2. Check whether new HTML references old asset hashes or vice versa.
3. Check cache versioning and cleanup in `activate`.
4. Check whether an old worker is serving responses from Cache Storage.
5. Compare with a fresh test profile or bypass worker; do not wipe real users' storage just to test.

Do not click "Clear site data" on a real user profile without understanding the impact. That action can delete sessions, offline data, IndexedDB, and unsynced data. Use a test profile or staging to confirm hypotheses.

## 11. Debugging Browser Storage and Privacy Behavior

The Application/Storage panel helps inspect cookies, `localStorage`, `sessionStorage`, `IndexedDB`, Cache Storage, and service workers. When comparing behavior, note top-level site, frame origin, and browser profile because storage partitioning can give the same third-party origin different data buckets.

If an iframe cannot see a session or storage:

- Determine whether the iframe is same-origin, same-site, or cross-site relative to the parent page.
- Check cookie `SameSite`, third-party cookie policies, and partitioned cookies.
- Check the Storage Access API if the app has a valid use case needing unpartitioned state.
- Check storage keys/partitions displayed by the browser if available.
- Check whether APIs are blocked in third-party contexts.
- Test top-level navigation to the embedded origin to distinguish first-party state from third-party partitions.

Do not assume an iframe's `localStorage` matches `localStorage` when that origin is opened directly at top-level. Do not use real user data to test partitioning when test fixtures can be created.

## 12. Performance and Memory in Production

The Performance panel helps identify long tasks, layout/style recalculation, scripting, rendering, network, and time-consuming operations. The Memory panel can capture heap snapshots or track allocations.

When investigating slowness:

- Identify the specific user action and start/end times.
- Distinguish network wait time from main-thread blocking time.
- Look for long tasks, layout thrashing, repeated DOM updates, and event handlers firing excessively.
- Compare cold loads with warm loads and cache enabled/disabled.
- Inspect bundle sizes, lazy loading, fonts/images, and third-party scripts.
- Use short-duration Performance traces and reproduce on a test account.

Heap snapshots can contain tokens, form contents, emails, profile data, or API responses in the JavaScript heap. Do not upload snapshots from production into tickets or send them in public chats. If deep analysis is needed, use a test account and store artifacts in an access-controlled internal system.

### 12.1. Long Tasks and UI Freezes

If the UI freezes even though requests have completed, inspect the main thread. A large synchronous callback, huge JSON parse, rendering thousands of nodes, or image processing can make the page unresponsive.

Do not blame server CPU solely because users see a spinner for a long time. Compare request timing with a Performance trace. If network is fast while the main thread is busy, optimize client code; if requests wait long on the server, correlate with backend traces.

## 13. Debugging WebSockets and Real-Time Connections

For WebSockets, inspect the handshake request and `101 Switching Protocols` status, then view Frames/Messages if DevTools supports it.

Items to review:

- `wss://` vs. `ws://` URL; production should use TLS.
- `Origin` header and server origin allowlist.
- Whether cookies/sessions are sent during handshake per policy.
- Whether the server authenticates and authorizes channels/topics after handshake.
- Whether ping/pong, close codes, reconnect, and backoff are reasonable.
- Whether message schema, size, and rate limits are enforced.
- Whether tokens are written into query strings or logs.

A successful handshake does not prove all messages are authorized. The server must still check permissions for each channel and action. When sharing logs, strip message payloads containing personal data or credentials.

## 14. HAR, Screenshots, and Debug Evidence

HAR (HTTP Archive) can capture request/response headers, URLs, timings, and sometimes bodies. It is helpful for handing off a Network bug to another team, but can contain cookies, authorization headers, query tokens, form bodies, and personal data.

Before sharing a HAR:

1. Use a test account and minimal reproduction whenever possible.
2. Capture only the needed timeframe and requests.
3. Remove `Cookie`, `Set-Cookie`, `Authorization`, API keys, signed URLs, and tokens from URLs/headers/bodies.
4. Remove emails, phone numbers, profile IDs, payment data, and unnecessary form contents.
5. Check redirect chains and response bodies, not just headers.
6. Open the sanitized HAR file as plain text and search for common secret strings before sending.
7. Share through internal systems with appropriate access control and retention.

DevTools' "sanitized HAR" option may strip certain sensitive headers, but does not guarantee removal of all secrets in query strings, payloads, or response bodies. Always inspect exported files manually before sharing.

Screenshots can also reveal URLs, usernames, emails, cookie panels, or page content. Crop unnecessary regions and mask data before sending. Do not treat hiding part of an image over the original as deleting data if the original file remains attached.

## 15. Source Maps and Observability in Production

Debugging should not depend on operators opening individual users' tabs. Production systems should have proper telemetry:

- Error monitoring capturing stack traces, release/build IDs, and browser metadata.
- RUM recording load times, web vitals, resource errors, and aggregate behavior.
- Distributed tracing linking request IDs across browser, gateway, and backend.
- Structured logs recording event codes, statuses, durations, and controlled principal/tenant identifiers.
- Metrics for error rates, latency, timeouts, CORS/CSP violations, and browser breakdowns.
- Alerts based on thresholds and trends rather than single isolated exceptions.

Design telemetry with data minimization:

- Do not collect tokens, cookies, passwords, payment data, or form contents.
- Do not send full `location.href`; normalize routes and strip queries/fragments.
- Do not log request/response bodies by default; capture only allowlisted and approved fields.
- Pseudonymize user/tenant identifiers where possible; control access permissions and retention.
- Do not enable session replay on sensitive pages without masking, consent, and proper review.
- Verify third-party SDKs do not automatically capture sensitive URLs, inputs, or DOM content.

Source maps should be linked to the exact release and stored in an access-controlled observability system. Do not make source maps public just to make stack traces readable if internal source should not be public.

## 16. Common Production Scenarios

| Symptom | Evidence to Inspect | Investigation Direction |
| --- | --- | --- |
| Blank page after deploy | Console exceptions, document/JS status, release ID, source maps. | Asset hashes, bundle mismatches, runtime errors, and HTML caching. |
| API returns 401 after idle period | Cookie blocked reason, request headers, session expiry, and backend request ID. | Session timeout, cookie expiry, refresh flow, stale tab, or clock skew. |
| Cross-origin API fails | `OPTIONS` preflight, `Origin`, CORS response headers, and Console. | Origin/method/header allowlist, credentials, and CDN cache key. |
| Login redirect loop | Redirect chain, cookies, `state`, sanitized callback URL, and server logs. | Cookies not sent, callback mismatch, session rotation, or redirect URI. |
| Script blocked | CSP violation, initiator, nonce/hash, and response CSP. | New script source, inline code, or out-of-sync policy deployment. |
| Iframe cannot read session | Top-level site, frame origin, cookie `SameSite`/`Partitioned`, and storage access. | Third-party cookie restriction, partitioning, or permissions. |
| Stale content after deploy | `Age`, cache status, service worker version, Cache Storage. | CDN/browser cache, stale HTML, or old worker. |
| Slow page despite fast API | Performance trace, long tasks, layout, and main-thread activity. | JS parse/render, large DOM, third-party scripts, or memory pressure. |
| Download fails to start | Response status, `Content-Disposition`, MIME, blocked download, and Console. | Authorization, browser download policy, headers, or popup/user activation. |
| WebSocket repeatedly closes | Handshake, close code, timing, network changes, and server logs. | TLS, origin/auth, proxy timeout, reconnect, or server capacity. |

## 17. Common Mistakes in Production Debugging

| Mistake | Consequence | Better Practice |
| --- | --- | --- |
| Pasting raw HAR into tickets | Leaks cookies, tokens, queries, and user data. | Use test accounts, sanitize, and re-inspect the entire file. |
| Using Disable cache from the start | Hides bugs caused by caches or service workers. | Observe baseline state first, then compare with/without cache. |
| Clearing site data on real profiles | Loses sessions and offline/unsynced data. | Use test profiles or staging; clear only when impact is understood and authorized. |
| Running unfamiliar snippets in Console | Code can act with the current user's session. | Review code, limit scope, and run only in authorized environments. |
| Retrying write operations repeatedly | Creates duplicate orders, payments, or data mutations. | Use test fixtures/idempotency keys and reproduce in a controlled way. |
| Concluding from one status or one log | Misses caches, proxies, service workers, or browser policies. | Combine Network, Console, request IDs, and backend traces. |
| Making source maps public for quick debugging | Exposes source structure and internal comments. | Upload maps privately per release to observability. |
| Disabling CSP/CORS/SameSite to clear errors | Introduces security vulnerabilities or masks root cause. | Identify the specific directive/attribute and apply minimal config fixes. |
| Collecting excessive telemetry | Increases privacy and data-leakage risk. | Data minimization, allowlisting, masking, and retention. |
| Using uncontrolled remote debugging | Can expose data access and browser profile control. | Use only in test environments, restrict local access, and shut down after session. |

## 18. End-of-Session Debugging Checklist

Before closing DevTools or sending results:

- Have browser/version, timestamp, route, and request ID been recorded?
- Have browser-blocked requests been distinguished from server error responses?
- Have Network, Console, and backend/CDN logs been cross-checked?
- Have cookies, CORS, CSP, caching, or service workers been checked where symptoms point to them?
- Are reproduction steps documented using test accounts/data?
- Have HARs, screenshots, console logs, and traces been checked for sensitive data?
- Did enabling Preserve log, Disable cache, throttling, or breakpoints alter behavior? Has state been recorded and restored properly?
- Was any production data or state modified during testing? If so, was it recorded and handled per procedure?
- Have captures been stopped and unneeded debug tabs/profiles closed?
- Does the conclusion clearly separate evidence, hypotheses, and unverified parts?

## 19. Hands-On Labs

Build a staging application with a login page, same-origin API, cross-origin API, iframe, and service worker. Use two test accounts and dummy data.

1. Open DevTools before loading the page, enable Preserve log, and reproduce a login redirect.
2. Analyze a successful API request and a `401`-returning request; cross-check cookie blocked reasons and request IDs.
3. Trigger a controlled CORS error; inspect the preflight and configure the minimal origin/method/header allowlist fix.
4. Trigger a CSP violation in staging; locate the directive, initiator, and required nonce/hash.
5. Update the service worker while keeping an old tab open; observe `waiting`/`activated` states and responses from Cache Storage.
6. Use the Performance panel to record a slow action; distinguish network time from long tasks on the main thread.
7. Generate source maps for the staging build and link them with the release ID in error monitoring.
8. Export a HAR, strip sensitive cookies/tokens/queries/bodies, and recheck before saving into a test ticket.
9. Write a report covering reproduction conditions, evidence, confirmed root cause, remaining hypotheses, and remediation proposals.
10. End the session by stopping capture, clearing unneeded debug data, and restoring modified DevTools settings.

You complete the exercise when you can reproduce a browser bug, identify the request or policy causing it, correlate client evidence with server logs, and share a sanitized report without leaking credentials or user data.
