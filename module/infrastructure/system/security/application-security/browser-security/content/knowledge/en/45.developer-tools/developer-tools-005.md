# Network Panel in DevTools

The Network panel is where you observe the requests the browser makes when loading a page and when users interact with an application. For each request, the tool shows which resource was loaded, which component initiated the request, what data was sent, what the server returned, and how long the process took.

In web application security, this information helps verify actual browser behavior: whether cookies are sent, whether a request triggers a CORS preflight, whether responses include security headers, whether resources are blocked by browser policy, and whether sensitive data accidentally appears in URLs or responses. The Network panel is a browser-side observation tool; results should be cross-checked against server configuration, application code, and Console messages as needed.

After this lesson, you can:

- Capture and filter requests generated during a page load session.
- Read URLs, methods, statuses, request headers, response headers, payloads, cookies, and timings.
- Trace the initiator to locate the code snippet or resource that triggered a request.
- Recognize indicators related to CORS, CSRF, XSS, CSP, clickjacking, caching, and authentication.
- Save and share diagnostic data without exposing login credentials or personal data.

## 1. What Does the Network Panel Observe?

When a browser loads a page, it may request HTML documents, stylesheets, scripts, images, fonts, APIs, media, and many other resources. Interactions within the page can also trigger additional requests via `fetch`, `XMLHttpRequest`, form submissions, navigations, or WebSocket connections.

The Network panel records network activity observed by the browser in the current tab. Each row typically corresponds to a request or resource. Selecting a row lets you inspect request and response details.

Keep three limitations in mind when interpreting data:

1. The Network panel is not a full-machine packet capture tool. It focuses on browser resource-loading activity in the inspected tab.
2. A resource may be served from memory cache, disk cache, or a Service Worker. Therefore, not seeing a new connection to the server does not mean the page is not using that resource.
3. The Network panel shows data at the boundary where the browser processes requests and responses. It does not by itself prove authorization logic, database query correctness, or internal server state.

The Network panel usually displays HTTP content after the browser handles the TLS layer. This is a useful vantage point for inspecting application headers and payloads, but it does not replace dedicated network analysis tools when investigating at the connection layer.

## 2. Preparing a Recording Session

Open DevTools before performing the action to inspect, then select the **Network** tab. If you open the Network panel after the page has finished loading, earlier requests may not appear.

Commonly used options:

| Option | Effect | When to Use |
|---|---|---|
| **Preserve log** | Keeps request rows across navigations or page reloads | Inspecting redirects, login flows, and page transitions |
| **Disable cache** | Bypasses the HTTP cache while DevTools is open | Comparing fresh server responses against cached data |
| **Throttling** | Simulates slow connections or bandwidth limits | Finding timeouts, slow resource loads, and race conditions |
| **Clear** | Clears the recorded request list | Starting a clearly scoped test run |

Basic capture workflow:

1. Open the page to inspect and open the Network panel.
2. Enable **Preserve log** if the test flow involves navigation or redirects.
3. Enable **Disable cache** when you need to rule out HTTP cache effects. Turn this off after completing normal measurements.
4. Clear the old request list.
5. Reload the page or perform the exact action causing the issue.
6. Filter relevant requests and open each request to read details.

Use test accounts and dummy data whenever possible. Do not disable browser protections just to make a request succeed; doing so can mask the very security bug you need to find.

## 3. Reading the Request List

The request list provides an overview before drilling into individual rows. Common columns include:

| Column | Meaning |
|---|---|
| **Name** | Resource name or the trailing part of the URL |
| **Status** | HTTP status code or browser-displayed error info |
| **Type** | Resource type, such as `document`, `script`, `stylesheet`, `fetch`, or `xhr` |
| **Initiator** | Component or call chain that initiated the request |
| **Size** | Response size and cache source info if applicable |
| **Time** | Request completion duration as measured by DevTools |
| **Waterfall** | Sequence and duration of request loading phases on a timeline |

You can choose filters such as **All**, **Fetch/XHR**, **Doc**, **JS**, **CSS**, **Img**, **Media**, **Font**, or **WS**. The **Fetch/XHR** filter is especially helpful when investigating APIs. The Filter box lets you filter by URL string, domain, method, status, or other properties depending on browser version.

When searching for a specific request, start with resource type or domain, then narrow down by URL or method. Do not look only at status: a `200` request can still return wrong data, leak information, or contain weak security configurations.

## 4. Reading Details of a Request

Select a row in the list to open the details pane. Tab names and arrangement may vary slightly across Chromium versions, but the main information groups are usually similar.

### 4.1. Headers

The **Headers** tab is usually divided into groups:

- **General**: Request URL, Request Method, Status Code, and related connection info.
- **Response Headers**: headers returned by the server or intermediate layers.
- **Request Headers**: headers sent by the browser to the server.

Example API request:

```http
POST /api/profile HTTP/1.1
Host: app.example.test
Content-Type: application/json
Accept: application/json
Origin: https://app.example.test
Cookie: session=<redacted>
```

Illustrative response:

```http
HTTP/1.1 200 OK
Content-Type: application/json; charset=utf-8
Cache-Control: no-store
X-Content-Type-Options: nosniff
Content-Security-Policy: default-src 'self'; object-src 'none'; base-uri 'self'
```

The values above are examples only. When inspecting real applications, cross-check the URL, method, origin, and headers against business requirements. For instance, state-changing endpoints must not be turned into GET operations simply because that is convenient for testing.

### 4.2. Query String Parameters and Payload

**Query String Parameters** displays parameters in the URL, while **Payload** displays data sent in the request body when present. Depending on request type, payloads may be form data, JSON, text data, or binary content.

Example:

```http
GET /api/orders?status=pending&page=2
```

Or a JSON body:

```json
{
  "displayName": "Demo User",
  "timezone": "Asia/Ho_Chi_Minh"
}
```

URLs can appear in browser history, access logs, analytics systems, `Referer` headers, or diagnostic reports. Therefore, do not put passwords, session IDs, access tokens, or sensitive personal data into query strings. For data sent in the body, applications must still use HTTPS and enforce server-side access control.

### 4.3. Response and Preview

The **Response** tab shows the response body received by DevTools; **Preview** attempts to render the data in a more readable format, such as JSON or images.

When inspecting APIs, verify:

- Does the response have the expected content type?
- Does the returned data exceed the test account's permissions?
- Do errors accidentally contain stack traces, queries, internal paths, or secrets?
- Does the response return unnecessary personal data or credentials?
- Are cache headers appropriate for the data's sensitivity?

A success status does not prove a response is safe. For example, an endpoint might return `200 OK` yet still expose another user's profile due to a server-side authorization bug.

### 4.4. Cookies

Cookies can be sent in requests via the `Cookie` header and set by the server via the `Set-Cookie` header. A request's **Cookies** tab helps inspect sent cookies, excluded cookies, and why the browser blocked a cookie in cases where DevTools supports showing it.

Example session cookie:

```http
Set-Cookie: session=<opaque-value>; Path=/; Secure; HttpOnly; SameSite=Lax
```

Important attributes:

| Attribute | Security Role |
|---|---|
| `Secure` | Sends the cookie only over secure HTTPS connections, except certain browser-defined development behaviors |
| `HttpOnly` | Prevents JavaScript from reading the cookie via APIs like `document.cookie`; the browser can still send it according to matching rules |
| `SameSite` | Controls cookie sending in same-site and cross-site contexts, helping mitigate CSRF risks |
| `Domain` | Defines the domain scope receiving the cookie; omitting it typically creates a host-only cookie |
| `Path` | Restricts request paths the cookie is sent to; not a strong enough security boundary for authorization |
| `Max-Age` / `Expires` | Defines the cookie lifetime |
| `Partitioned` | Marks a partitioned cookie under browser-supported partitioning mechanisms |

If a cookie does not appear in a request, check domain, path, expiration, `Secure`, `SameSite`, navigation context, and whether the request enabled appropriate credentials. For session cookies, prefer `Secure`, `HttpOnly`, and a `SameSite` policy fitting the product flow. `SameSite` does not replace anti-CSRF tokens in all architectures.

`HttpOnly` only prevents page JavaScript from reading cookies. Anyone authorized to open DevTools can still see cookie details in the inspection UI. Therefore, mask cookie values when taking screenshots, copying requests, or sharing HARs.

### 4.5. Initiator and Timing

**Initiator** helps trace what caused a request. Depending on request type, the initiator may be an HTML document, a line in a script, a function call stack, or a Service Worker. Expand the call stack if available to locate the position in application code.

**Timing** breaks down request duration into phases such as queueing, connecting, sending request, waiting for first byte, and receiving response. Phase names may vary by protocol and browser version.

If a request is slow, check whether it was queued before sending, spent long connecting, or waited on a slow server response. If an unexpected request occurs, trace the Initiator to find the relevant script, event handler, or Service Worker.

## 5. Understanding Statuses, Redirects, Caching, and Preflight

### 5.1. Status Codes

Common status codes:

| Group / Code | Common Meaning | Direction to Check |
|---|---|---|
| `200`, `201`, `204` | Request succeeded; `204` has no response body | Check content, access permissions, and actual side effects |
| `301`, `302`, `307`, `308` | Redirect | Enable Preserve log and inspect each redirect step, and whether method and headers are preserved |
| `304` | Cached copy may be reused per conditional validator | Check `ETag`, `Last-Modified`, `Cache-Control`, and response used |
| `400`, `422` | Invalid request or data failed validation | Read payload and error response; do not send sensitive data into logs |
| `401` | Unauthenticated or credentials rejected | Check cookies/tokens, expiration, and login flow |
| `403` | Server denied the operation | Check server permissions and policies; do not infer the user is authenticated solely from this code |
| `404` | Resource not found or server actively hiding the resource | Check URL, route, and access permissions |
| `429` | Rate limited | Check `Retry-After` and rate-limiting policy |
| `5xx` | Server or gateway error | Cross-check request ID, server logs, and timestamp |

Some failures display as `(failed)`, `blocked`, or browser-generated messages instead of an HTTP status. In such cases, the request may not have reached the server, was blocked by browser policy, or the response was disallowed from being exposed to JavaScript. Read the error details and Console to determine the cause.

### 5.2. Redirects

A single navigation can consist of multiple `3xx` responses. When inspecting login flows, enable **Preserve log** and trace the sequence of URLs, statuses, and `Location` headers.

Observe:

- Does the redirect cross to a different domain or origin?
- Is sensitive data placed into the target URL?
- Are cookies sent at the next step matching domain, path, and `SameSite`?
- Do method and body change according to redirect type?

`301` and `302` can cause clients to switch POST to GET under common compatibility behavior; `307` and `308` preserve method and body. Applications must choose redirect types suited to the operation performed.

### 5.3. Cache and Service Workers

Headers like `Cache-Control`, `ETag`, `Last-Modified`, `Age`, and `Vary` explain how responses are cached and reused. For instance, `Cache-Control: no-store` instructs caches not to store the response; `no-cache` allows storage but requires revalidation before use under HTTP semantics.

The Network panel may mark resources as coming from memory cache, disk cache, or Service Worker. If **Disable cache** is enabled, you are changing test conditions; results then do not represent normal user caching behavior.

When inspecting personal data or responses containing account info, examine cache policies at both the browser and proxy/CDN. Sensitive responses should not be shareable across users via public caches.

### 5.4. CORS Preflight

When JavaScript sends certain cross-origin requests outside the CORS-safelisted group, the browser first sends an `OPTIONS` request to ask the server whether the intended method and headers are allowed. This is **preflight**.

For example, a cross-origin JSON request:

```javascript
await fetch("https://api.example.test/profile", {
  method: "POST",
  credentials: "include",
  headers: {
    "Content-Type": "application/json"
  },
  body: JSON.stringify({ displayName: "Demo User" })
});
```

In the Network panel, you may see an `OPTIONS` request with headers like:

```http
Origin: https://app.example.test
Access-Control-Request-Method: POST
Access-Control-Request-Headers: content-type
```

A valid preflight response may contain:

```http
Access-Control-Allow-Origin: https://app.example.test
Access-Control-Allow-Credentials: true
Access-Control-Allow-Methods: POST
Access-Control-Allow-Headers: Content-Type
Vary: Origin
```

For credentialed requests, `Access-Control-Allow-Origin` must specify the allowed origin explicitly; `*` cannot be used with `Access-Control-Allow-Credentials: true`. If the server responds improperly to preflight, the browser may not send the actual request. If preflight succeeds but the actual request's response lacks proper CORS headers, JavaScript may still be unable to read the response.

CORS is a browser mechanism controlling cross-origin response reading by JavaScript. It does not replace server-side authentication, authorization, or CSRF defenses. Do not conclude an endpoint is secure just because a request is blocked by CORS in the browser.

## 6. Using the Network Panel to Inspect Security Mechanisms

### 6.1. Inspecting CORS

When an application reports a CORS error:

1. Filter **Fetch/XHR** and locate the failing request.
2. Identify the target URL, method, and headers sent by the application.
3. Look for an `OPTIONS` request if there is a preflight.
4. Read `Origin`, `Access-Control-Request-Method`, `Access-Control-Request-Headers`, and `Access-Control-Allow-*` headers in the response.
5. Check the actual response, as a successful preflight does not guarantee the final response has valid CORS configuration.

Match the exact scheme, host, and port of the origin. If the server reflects origins against a dynamic allowlist, verify `Vary: Origin` so caches do not reuse another origin's response by mistake.

### 6.2. Inspecting CSRF and Session Cookies

CSRF occurs when a victim's browser sends a state-changing request to an application where the user is logged in, while the application fails to adequately verify user intent.

When inspecting a state-changing operation in an authorized environment, observe:

- What method does the request use and does it change state?
- Is the session cookie automatically sent by the browser?
- Do `SameSite` and navigation context affect cookie sending?
- Does the application send an anti-CSRF token or equivalent verification mechanism?
- Does the server check `Origin` or `Referer` appropriately for the architecture?
- Does the response indicate the request is rejected when tokens are missing or origins mismatch?

The Network panel helps verify actual requests but does not by itself prove CSRF exploitability. Server logic, tokens, cookie policies, and business flows must also be examined. Only test against accounts and systems you are authorized to test.

### 6.3. Inspecting XSS, CSP, and Trusted Types

To inspect content security policies, select the **document** request and inspect response headers:

```http
Content-Security-Policy: default-src 'self'; object-src 'none'; base-uri 'self'; script-src 'self' 'nonce-<per-response-nonce>'
X-Content-Type-Options: nosniff
```

If the application uses Trusted Types, you may see directives like:

```http
Content-Security-Policy: require-trusted-types-for 'script'; trusted-types app
```

Verify whether the policy is sent on the right HTML response, whether it is overridden by redirects or other responses, and where script resources are loaded from. If `Content-Security-Policy-Report-Only` is used, the browser only reports violations without enforcing blocking under that policy.

When a script or resource is blocked, inspect the request row, blocked reason, and corresponding message in Console. The Network panel helps locate script sources and related responses; it cannot prove the application is free of XSS. Verifying XSS still requires checking how data enters the DOM, output encoding, and use of safe DOM APIs.

### 6.4. Inspecting Clickjacking

Clickjacking typically exploits embedding a target page in a frame to trick users into interacting with an overlaid UI. Select the **document** request and check response headers such as:

```http
Content-Security-Policy: frame-ancestors 'none'
```

Or the older compatibility header:

```http
X-Frame-Options: DENY
```

`frame-ancestors` defines which ancestors are allowed to embed the page and must be sent via an HTTP response header; declaring it in a `<meta>` tag does not replace this directive. Check the exact embedded HTML responses, including related routes and login pages.

### 6.5. Inspecting Authentication and Authorization

When an API returns `401` or `403`, check whether the request sent the expected cookie or `Authorization` header, whether credentials expired or were excluded, and whether the response accidentally leaks internal details.

To test authorization, use two test accounts with different roles and call the same endpoint with data belonging to each account. Compare responses to confirm the server returns only data each account is permitted to view. The Network panel provides request and response evidence; authorization decisions must be enforced on the server side.

### 6.6. Inspecting Content Types and Mixed Content

Check response `Content-Type` to ensure resources are served with the right type. For resources at risk of MIME sniffing misinterpretation, verify `X-Content-Type-Options: nosniff` alongside accurate MIME configuration.

If an HTTPS page loads HTTP resources, the browser may block or upgrade certain types of mixed content. The Network panel can show blocked requests; read Console messages to identify the exact URL and resource type causing the issue. Fix URLs and server configuration to serve resources over HTTPS.

## 7. Workflow for Investigating a Network Failure

When an action fails to work, follow this sequence to avoid missing the root cause:

1. **Controlled reproduction:** note the page, test account, action, and timestamp of failure.
2. **Capture requests:** open Network before performing the action, clear old logs, and enable Preserve log if needed.
3. **Narrow scope:** use Fetch/XHR, domain, URL, or status filters to locate the relevant request.
4. **Read the request:** confirm method, URL, query, payload, credentials, and request headers.
5. **Read the response:** confirm status, response body, response headers, and redirects.
6. **Trace the initiator:** use Initiator to locate the script or action that triggered the request.
7. **Read timing:** distinguish queued requests, slow connections, and slow server responses.
8. **Cross-check Console and server:** use request IDs or timestamps to correlate events with server logs if available.
9. **Change one variable at a time:** adjust one condition per attempt to isolate cause, such as cache, account, payload, or login state.

For example, if the "Save Profile" button does nothing, look for the API request created when clicking the button. If there is no request, the bug may be in an event handler or browser-side code. If there is a request returning `400`, check payload and validation. If it returns `401`, check the login session. If it returns `403`, verify server permissions. If it returns `200` yet the UI does not update, inspect the response body and UI update logic.

## 8. Copying Requests and Exporting HARs Safely

DevTools may allow **Copy as cURL** or exporting an entire session as a HAR file. These features are useful for reproducing bugs and sharing technical evidence, but the data can contain:

- Session cookies, bearer tokens, and `Authorization` headers.
- Query strings with access tokens, emails, or personal data.
- Form/JSON payloads containing account details.
- Signed URLs, internal information, or sensitive response data.

Before sending a copied request to others or sharing a HAR:

1. Remove or replace cookies, tokens, API keys, and credentials with placeholders.
2. Mask personal data in URLs, payloads, and response bodies.
3. Check both request and response headers, as secrets may reside on either side.
4. Keep only the requests necessary for the issue under investigation.
5. Use organization-approved sharing channels and follow data retention limits.

A copied cURL command can reuse credentials that are still valid. Review the command contents before running it or saving it into tickets, docs, or shell history.

## 9. Guided Practice

Perform this on a test application you control, with dummy accounts and data.

### Exercise A: Finding the Request for an Action

1. Open the test application and the Network panel.
2. Clear logs, select **Fetch/XHR**, and perform a list-loading action.
3. Find the newly appearing request and record its URL, method, status, and Initiator.
4. Open Headers, Payload, and Response to describe outgoing and incoming data.
5. Identify whether the request sends a session cookie or token; do not copy secret values into notes.

Target outcome: you can describe which UI action corresponds to which request and which response updates UI state.

### Exercise B: Observing CORS Preflight

In a test environment with two separate origins, call an API with a cross-origin JSON request. Observe the `OPTIONS` request, `Access-Control-Request-*` headers, and `Access-Control-Allow-*` response. Then change the configuration to allow a test header and observe the difference between a passing and failing preflight.

Target outcome: you can explain why the browser sends preflight, when the actual request is sent, and why JavaScript might be unable to read the response.

### Exercise C: Checking Security Headers

Select the document response of the test application. Record the present headers: `Content-Security-Policy`, `X-Content-Type-Options`, `Strict-Transport-Security`, `Referrer-Policy`, `Permissions-Policy`, `X-Frame-Options`, or `frame-ancestors` in CSP. Identify which headers are present, which are missing, and which response each policy applies to.

Target outcome: you distinguish headers actually sent from configurations that only exist in source code or on a different response.

### Exercise D: Checking Session Cookies

Log in with a test account, locate the response setting the cookie and the subsequent API request. Cross-check `Set-Cookie` against cookies sent in the request. Try a same-site navigation flow and a safely designed cross-site flow in the test environment to observe the impact of `SameSite`.

Target outcome: you can explain which cookie attributes affect cookie storage and transmission, and know how to mask cookie values when saving evidence.

## 10. Common Misconceptions

- **Seeing `200` means safe:** status only indicates protocol result at a certain level; you must still inspect content, permissions, and exposed data.
- **No request visible means code did not run:** resources may come from cache or a Service Worker; an action can also fail before generating a request.
- **CORS is an authentication mechanism:** CORS controls whether the browser lets JavaScript read cross-origin responses; the server must still authenticate and authorize.
- **A missing cookie means the server did not set it:** cookies may be excluded by the browser due to domain, path, expiration, `Secure`, `SameSite`, or credentials mode.
- **Having CSP means XSS is impossible:** the policy may be overly permissive, not apply to the inspected response, or be in Report-Only mode; you must evaluate how the app processes data.
- **Copy as cURL contains only technical data:** the command can include valid cookies and tokens.
- **Disable cache reflects normal user behavior:** this option alters loading conditions; retest with caching enabled.

## 11. End-of-Inspection Checklist

- [ ] Recorded the exact action and timestamp triggering the issue.
- [ ] Identified the relevant request, method, URL, status, and initiator.
- [ ] Checked request headers, payload, cookies, response headers, and response body.
- [ ] Checked redirects, preflight, cache, or Service Worker where relevant.
- [ ] Verified security headers on the exact response needing protection.
- [ ] Tested access control and returned data using appropriate test accounts.
- [ ] Masked tokens, cookies, personal data, and secrets before sharing evidence.

The Network panel is most effective when you ask a specific question for each observation: what did the browser send, under what conditions, what did it receive back, and which policies affected the outcome. This systematic inspection turns UI bugs or security alerts into verifiable request/response evidence ready for resolution.
