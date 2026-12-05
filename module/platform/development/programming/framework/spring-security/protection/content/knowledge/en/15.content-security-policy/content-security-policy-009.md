# connect-src for fetch, WebSocket, and Client-Side Connections

> **Chapter:** Content Security Policy (CSP)  
> **Module:** `SPRING_SECURITY_HTTP_PROTECTION` — applying HTTP and browser defense layers in Spring Security, from CSRF, CORS, security headers, CSP, and HSTS to HTTP firewall and session protection. Learners configure both Servlet and Reactive, test web attack scenarios, and diagnose security conflicts during deployment.

## 1. Problem: JavaScript Can Run, But Where Can It Connect?

A dashboard application loads JavaScript from the page's own origin and then performs several tasks:

- Calls a REST API at `https://api.example.com` via `fetch`.
- Receives real-time notifications over `wss://events.example.com`.
- Tracks progress via `EventSource` at an event-stream endpoint.
- Sends operational metrics when the user leaves the page using `navigator.sendBeacon`.

Allowing scripts from the same origin does not mean the browser should be permitted to connect to any address requested by a script. In **Content Security Policy (CSP)**, the **`connect-src`** directive controls connection targets in this category.

For example, the HTML page at `https://app.example.com` returns:

~~~http
HTTP/1.1 200 OK
Content-Type: text/html; charset=UTF-8
Content-Security-Policy: default-src 'none'; script-src 'self'; connect-src 'self' https://api.example.com wss://events.example.com; object-src 'none'; base-uri 'self'
~~~

Under that policy, same-origin scripts are allowed to load; connections within `connect-src`'s scope can only be opened to the listed sources. A script attempting to contact `https://unknown.example/collect` will be blocked by CSP if no other permitting policy applies.

**Lesson objectives:**

1. Understand which client-side connection APIs `connect-src` controls and what it does not control.
2. Design accurate allowlists for REST APIs, Server-Sent Events, WebSockets, and telemetry.
3. Distinguish `connect-src` from CORS, CSRF, WebSocket Origin validation, and other directives.
4. Configure the policy in Spring Security Servlet and Reactive/WebFlux.
5. Test with browsers, MockMvc/WebTestClient, Report-Only, and diagnose production errors.

## 2. Where Does connect-src Fit in the CSP Model?

A CSP header contains multiple directives; each directive governs a specific resource type or behavior:

| Action on the Page | Primary CSP Directive |
|---|---|
| Loading `<script src="...">` | `script-src-elem` → `script-src` → `default-src` via fallback |
| Loading a stylesheet | `style-src-elem` → `style-src` → `default-src` |
| Loading an image via `<img>` | `img-src` → `default-src` |
| Calling `fetch`/`XMLHttpRequest` | **`connect-src`** → `default-src` |
| Opening a `WebSocket` | **`connect-src`** → `default-src` |
| Subscribing to `EventSource`/SSE | **`connect-src`** → `default-src` |
| Sending `navigator.sendBeacon` | **`connect-src`** → `default-src` |
| Sending pings from a link's `ping` attribute | **`connect-src`** → `default-src` |
| Submitting an HTML form | `form-action`; **not** `connect-src` |
| Embedding a page in `<iframe>` | `frame-src`; not `connect-src` |
| Allowing another website to embed the current page | `frame-ancestors`; not `connect-src` |
| Direct navigation via links/location | Not implicitly governed by `connect-src` |

Newer connection APIs (such as certain WebTransport cases) may also fall under CSP's fetch/connect scope depending on browser and spec support. The table above focuses on common web application behaviors; verify on target browser versions when adopting new APIs.

### Fallback Mechanism from default-src

When `connect-src` is **omitted**, the browser uses `default-src` as the fallback source:

~~~http
Content-Security-Policy: default-src 'self'
~~~

Under this fallback, connections governed by `connect-src` are generally allowed only to same-origin sources. If you declare:

~~~http
Content-Security-Policy: default-src 'self'; connect-src https://api.example.com
~~~

then the allowed list for connections is `https://api.example.com`: **`'self'` is not automatically added** to `connect-src`. A `fetch("/api/profile")` back to the page's own origin can be denied.

To allow both:

~~~http
Content-Security-Policy: default-src 'self'; connect-src 'self' https://api.example.com
~~~

An easy-to-audit design approach is starting with `default-src 'none'`, then opening explicit sources for each group the application genuinely needs. That policy can break a live frontend if you have not completed a full inventory, so test via Report-Only or a staging environment first.

## 3. Source Expressions: Scheme, Host, and Port All Matter

Suppose HTML is served from `https://app.example.com` and the policy is:

~~~http
Content-Security-Policy: connect-src 'self' https://api.example.com wss://events.example.com
~~~

Typical cases:

| Connection Target | Policy Outcome | Reason |
|---|---|---|
| `https://app.example.com/api/me` | Allowed | Same origin |
| `https://api.example.com/v1/me` | Allowed | API origin is listed |
| `https://api.example.com:8443/v1/me` | Can be blocked | Port does not match the source expression for default HTTPS |
| `https://admin.example.com/api` | Blocked | A different subdomain is not automatically part of `'self'` |
| `https://unknown.example/collect` | Blocked | Host is not allowed |
| `wss://events.example.com/stream` | Allowed | Secure WebSocket origin is listed |
| `wss://other.example.com/stream` | Blocked | Different WebSocket origin |
| `ws://events.example.com/stream` | Not allowed merely because `wss://...` is listed | Different scheme; on HTTPS it can also be blocked as mixed content |

When the browser evaluates a URL, source expression matching follows CSP rules for scheme, hostname, port, and path if the policy specifies a path. Therefore **origin and port must be accounted for in real configurations**, especially in local setups with frontend ports 3000/5173 and backend port 8080.

### 'self' with WebSocket: Do Not Rely on Inference

A common pitfall: `'self'` is not interpreted uniformly across all browsers as automatically including the corresponding `ws:`/`wss:` target. To avoid compatibility conflicts, **explicitly declare required WebSocket sources**, for example:

~~~http
Content-Security-Policy: connect-src 'self' wss://app.example.com wss://events.example.com
~~~

If the application runs WebSockets on a non-default port, declare the exact host and port. Avoid using `connect-src *` as a quick fix for WebSocket errors.

### Why Avoid https: or *

~~~http
Content-Security-Policy: connect-src https:
~~~

This policy opens connections to vast numbers of HTTPS hosts, not just APIs managed by the application. A script running on the page could send data to far broader external destinations. `connect-src *` is likewise overly broad for most dashboards, and carries scheme-matching subtleties as well.

Instead, identify each required origin—APIs, real-time services, observability, payment SDKs, or telemetry endpoints—and declare them explicitly. This improves reviewability and reduces unintended data exfiltration channels.

## 4. fetch and XMLHttpRequest: CSP Checks Before Other Protections

Web page code:

~~~javascript
// JavaScript running at https://app.example.com
const response = await fetch("https://api.example.com/profile", {
  credentials: "include"
});

if (!response.ok) {
  throw new Error("API request failed");
}
const profile = await response.json();
~~~

To prevent requests in this scope from being refused by CSP, the document needs an appropriate policy:

~~~http
Content-Security-Policy: default-src 'none'; script-src 'self'; connect-src 'self' https://api.example.com
~~~

However, `connect-src` only answers: **is the document allowed by CSP to open a connection to this target?** It does not guarantee the API exists, accepts authentication, or lets JavaScript read a cross-origin response.

A similar example with XHR:

~~~javascript
const xhr = new XMLHttpRequest();
xhr.open("GET", "https://api.example.com/profile");
xhr.withCredentials = true;
xhr.onload = () => console.log(xhr.status);
xhr.send();
~~~

Both XHR and `fetch` undergo the document's `connect-src` check. Enabling `credentials: "include"` or `withCredentials` also triggers separate CORS/cookie requirements on cross-origin connections; CSP **does not** enable cookies, alter `SameSite`, or grant data read access.

### Different Errors When Calling the Same API

| What Does the Browser Report? | Likely Cause | Where to Fix |
|---|---|---|
| `Refused to connect ... violates Content Security Policy ... connect-src` | Page disallows the connection target | CSP on the **HTML response** |
| Missing matching `Access-Control-Allow-Origin` | API does not grant cross-origin read permission | **CORS configuration on the API** |
| `OPTIONS` preflight fails | API/proxy does not handle CORS preflight properly | CORS, API authentication/filter chain |
| `401 Unauthorized` | Missing or invalid authentication | API security/authentication |
| `403 Forbidden` on POST | Could be CSRF, authorization, or business logic | Logs, server CSRF/authorization |
| `404/500` | Missing route or server processing error | Backend API/service |
| `Mixed Content` | HTTPS page attempts to use an insecure resource | `https:`/`wss:` URLs and HTTPS configuration |

Multiple check layers can interact simultaneously. When a request is blocked early by CSP, the browser may never send an HTTP request to the API, leaving zero API logs. Always inspect both DevTools Console **and** Network before blaming the Spring backend.

## 5. WebSocket: connect-src Does Not Replace Server-Side Origin Validation

Real-time notification application:

~~~javascript
const socket = new WebSocket("wss://events.example.com/live");

socket.addEventListener("open", () => {
  console.log("Real-time channel connected");
});

socket.addEventListener("message", event => {
  console.log("Incoming event:", event.data);
});

socket.addEventListener("error", () => {
  console.error("WebSocket connection failed");
});
~~~

If CSP does not allow `wss://events.example.com` in `connect-src`, the browser can refuse to establish the connection. Example policy:

~~~http
Content-Security-Policy: default-src 'self'; connect-src 'self' wss://events.example.com
~~~

### Two Independent Directions of Protection

| Mechanism | Who Decides? | What Does It Defend Against? |
|---|---|---|
| CSP `connect-src` | Source page and browser | That page's scripts cannot arbitrarily connect to WebSocket origins outside the allowlist |
| `Origin` check during WebSocket handshake | WebSocket server | Rejects connections originating from unapproved websites |
| WebSocket authentication/authorization | Server | Verifies identity and permissions for channels/rooms/messages |
| HTTPS/WSS and proper cookies/sessions | Browser and server | Protects transport, session handling, and related risks |

CSP on **your application's page** does not control the CSP of another malicious website. That site can allow its own pages to connect to your WebSocket server. Therefore, **the WebSocket server must still validate Origin** and perform proper authentication/authorization; never treat `connect-src` as a substitute for server-side protection against cross-site WebSocket hijacking.

An important note: the WebSocket handshake does not use CORS preflight in the way cross-origin `fetch` usually does. Configuring CORS for REST APIs **does not mean** the WebSocket endpoint is protected. Configure allowed origins on the WebSocket handshake and authorize individual channel operations.

### Common Deployment Errors

- Local uses `ws://localhost:8080`, whereas HTTPS production requires `wss://...`.
- Frontend runs at `https://app.example.com` and socket at `wss://events.example.com`, yet policy only has `connect-src 'self'`.
- Reverse proxy misroutes the WebSocket upgrade or drops the connection—not a CSP error.
- Handshake succeeds, then server closes the connection due to Origin/authentication; check WebSocket server logs.
- Connection opens, yet messages are rejected due to authorization; `connect-src` does not govern in-channel permissions.

## 6. EventSource, sendBeacon, and ping: Easily Overlooked Connections

### 6.1. EventSource / Server-Sent Events

SSE lets the browser receive events over a long-lived HTTP connection:

~~~javascript
const updates = new EventSource("https://api.example.com/events", {
  withCredentials: true
});

updates.addEventListener("message", event => {
  console.log("SSE payload:", event.data);
});

updates.addEventListener("error", () => {
  console.warn("SSE disconnected or blocked");
});
~~~

This connection is governed by `connect-src`, e.g., `connect-src 'self' https://api.example.com`. For cross-origin SSE, also check **CORS**, credentials, and corresponding cookies. The browser may automatically reconnect when SSE drops; every connection attempt remains subject to the document's restrictions.

In a WebFlux backend, SSE can be implemented using `Flux<ServerSentEvent<T>>` or `text/event-stream` responses. However, `connect-src` lives on the **frontend HTML response**, not solely on the SSE response returned by the API.

### 6.2. navigator.sendBeacon

Browsers offer a *fire-and-forget* API for small payloads, often used for telemetry:

~~~javascript
const payload = JSON.stringify({
  event: "dashboard_closed",
  version: "1.0"
});

navigator.sendBeacon(
  "https://telemetry.example.com/collect",
  new Blob([payload], { type: "application/json" })
);
~~~

The target of `sendBeacon` is governed by `connect-src`. With only `connect-src 'self' https://api.example.com`, `https://telemetry.example.com` is not permitted. Declare it explicitly if genuinely needed:

~~~http
Content-Security-Policy: connect-src 'self' https://api.example.com https://telemetry.example.com
~~~

Beyond CSP, sending data cross-origin is also subject to Beacon API request mode, CORS, and content-type rules; an `application/json` payload can trigger stricter requirements than simple payloads. Never assume opening `connect-src` guarantees the browser will send successfully or the server will accept the data. Some `sendBeacon` calls return `false` because the data could not be queued, not necessarily because of CSP; inspect Console/Network carefully.

**Privacy:** telemetry can include user data or sensitive URLs. Allowing an origin in CSP does not mean arbitrary data may be sent there; govern payload contents, retention, and privacy in your application design.

### 6.3. Ping on Link Clicks

HTML supports the `ping` attribute on links to notify tracking endpoints:

~~~html
<a href="/help" ping="https://telemetry.example.com/click">Help</a>
~~~

The ping target falls under `connect-src`. However, clicking the link to navigate to `/help` is a **different** action; `connect-src` does not replace navigation policies or `form-action`. Support for the `ping` attribute and privacy settings can vary across browsers.

### 6.4. Not Every Network Connection Falls Under connect-src

Examples:

~~~html
<img src="https://images.example.com/avatar.png" alt="Avatar">
<form action="https://payments.example.com/checkout" method="post">
  <button type="submit">Pay</button>
</form>
<iframe src="https://docs.example.com/guide"></iframe>
~~~

Images are governed by `img-src`, forms by `form-action`, and iframes by `frame-src`. Tightening `connect-src` alone does not control those loading or data-transmission paths. In particular, sensitive data appended to an image URL or form destination can leak through another resource group if its corresponding policy is too broad.

## 7. Building a Policy for an App with REST APIs and Real-Time Channels

Suppose the architecture is:

| Component | Origin / protocol |
|---|---|
| HTML, JavaScript, CSS, images, fonts | `https://app.example.com` |
| REST API and SSE | `https://api.example.com` |
| Notification WebSocket | `wss://events.example.com` |
| Approved telemetry | `https://telemetry.example.com` |
| HTML form submission target | Same origin as the page |
| Websites allowed to embed dashboard | None |

A starting CSP:

~~~http
Content-Security-Policy: default-src 'none'; script-src 'self'; style-src 'self'; img-src 'self'; font-src 'self'; connect-src 'self' https://api.example.com wss://events.example.com https://telemetry.example.com; object-src 'none'; base-uri 'self'; form-action 'self'; frame-ancestors 'none'
~~~

This policy makes the following assumptions:

1. JavaScript and CSS load from same-origin files, with no inline scripts/styles requiring nonces or hashes.
2. REST APIs and SSE use HTTPS; WebSockets use WSS.
3. No object/embed, external iframes, or third-party form submissions are needed.
4. Telemetry goes only to a single approved origin.
5. The application actually serves HTML at `app.example.com`; if the frontend lives on a separate CDN, CSP must be configured on the HTML responses there.

### Building the Allowlist from Requirements Rather Than Console Errors

When the frontend reports a blocked connection, the right process is not copying every host seen in errors into CSP:

- Verify **which feature** requires that connection.
- Verify **the destination origin** is an approved, controlled service.
- Verify **the deployment environment** (dev, staging, production), port, and protocol are correct.
- Consider whether the request carries sensitive data or cookies/authorization headers.
- Open only the exact required source; write tests to prevent accidentally dropping critical sources in future updates.

When third-party SDKs are involved, inventory all endpoints they may call instead of observing just one request on initial page load. Secondary features, error branches, or checkout actions may contact additional endpoints.

## 8. Spring Security Servlet: Configuring connect-src

In a Spring MVC/Servlet application, CSP can be configured via `HttpSecurity.headers(...).contentSecurityPolicy(...)`:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
class SecurityConfig {

    private static final String CSP_POLICY =
            "default-src 'none'; " +
            "script-src 'self'; " +
            "style-src 'self'; " +
            "img-src 'self'; " +
            "font-src 'self'; " +
            "connect-src 'self' https://api.example.com " +
                "wss://events.example.com https://telemetry.example.com; " +
            "object-src 'none'; " +
            "base-uri 'self'; " +
            "form-action 'self'; " +
            "frame-ancestors 'none'";

    @Bean
    SecurityFilterChain securityFilterChain(HttpSecurity http) throws Exception {
        http.headers(headers -> headers
            .contentSecurityPolicy(csp -> csp
                .policyDirectives(CSP_POLICY)
            )
        );
        return http.build();
    }
}
~~~

When an HTML page response passes through the matching security chain, Spring Security writes the `Content-Security-Policy` header with the application-provided string. The browser decides whether `fetch`, WebSocket, or SSE connections are rejected under CSP. Spring Security does not scan which URLs the frontend calls to generate `connect-src`.

### CSP and CORS Configuration Are Independent Steps

An application may simultaneously declare:

~~~java
http.cors(cors -> {});
http.headers(headers -> headers
    .contentSecurityPolicy(csp -> csp
        .policyDirectives(CSP_POLICY)
    )
);
~~~

In this example, `http.cors(...)` tells Spring Security to integrate the application's CORS configuration; this call by itself **does not create** a full CORS allowlist for an API on another origin. When a frontend at `app.example.com` calls an API at `api.example.com`, the API server must allow the frontend origin via CORS if the request falls under CORS rules, while the frontend's HTML page must allow the API in `connect-src`.

Watch out for **multiple `SecurityFilterChain` beans**: configuring CSP only on the `/api/**` chain does not guarantee `/dashboard` HTML responses are protected if those pages traverse a different chain. Check route matching and actual responses received in the browser.

## 9. Spring Security Reactive/WebFlux: Same Policy, Different Configuration API

With WebFlux, use `ServerHttpSecurity` and `SecurityWebFilterChain`:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.web.server.ServerHttpSecurity;
import org.springframework.security.web.server.SecurityWebFilterChain;

@Configuration
class ReactiveSecurityConfig {

    @Bean
    SecurityWebFilterChain springSecurityFilterChain(ServerHttpSecurity http) {
        String policy =
            "default-src 'none'; " +
            "script-src 'self'; " +
            "style-src 'self'; " +
            "img-src 'self'; " +
            "font-src 'self'; " +
            "connect-src 'self' https://api.example.com " +
                "wss://events.example.com https://telemetry.example.com; " +
            "object-src 'none'; " +
            "base-uri 'self'; " +
            "form-action 'self'; " +
            "frame-ancestors 'none'";

        http.headers(headers -> headers
            .contentSecurityPolicy(csp -> csp
                .policyDirectives(policy)
            )
        );
        return http.build();
    }
}
~~~

Browser-side semantics of `connect-src` are **identical** whether pages are served via Servlet or WebFlux. The difference lies in the server-side HTTP security chain configuration API.

### If WebFlux Only Serves REST/SSE APIs

Suppose:

- `https://app.example.com` serves HTML/JS from a CDN.
- `https://api.example.com` is Spring WebFlux serving REST and SSE.

Putting CSP on WebFlux JSON or `text/event-stream` responses **does not apply that policy to the HTML page** at `app.example.com`. Document CSP must be emitted on the **HTML responses** rendered by the browser. This is especially important when Spring Security code lives in an API repository while the frontend deploys through an independent pipeline.

## 10. Report-Only and the connect-src Rollout Workflow

When migrating an application toward a strict CSP, starting with `Content-Security-Policy-Report-Only` helps observe existing connections without breaking them solely due to the experimental policy:

~~~http
Content-Security-Policy-Report-Only: default-src 'none'; script-src 'self'; connect-src 'self' https://api.example.com wss://events.example.com; object-src 'none'; report-uri /_csp/report
~~~

If the frontend still calls `https://old-api.example.net`, the browser can report a `connect-src` violation in the Console; requests can still succeed if not blocked by an enforcing CSP or another mechanism.

Suggested rollout workflow:

1. **Inventory:** list endpoints for fetch/XHR, SSE, WebSocket, sendBeacon, ping, and third-party SDKs.
2. **Run Report-Only:** capture candidate policy violations across target HTML pages and browsers.
3. **Triage:** correlate each violation with feature, environment, and frontend version; retire legacy or unapproved endpoints.
4. **Align backend:** verify CORS, authentication, WebSocket Origin, and TLS/WSS separately.
5. **Enable controlled enforcement:** switch to `Content-Security-Policy` on HTML responses; test core flows and edge branches.
6. **Monitor post-rollout:** keep in mind requests blocked by CSP may never show up in API access logs; rely on browser/report telemetry.

To receive automated reports, configure an endpoint and `report-uri` or Reporting API `report-to` matching supported browsers; adding a Report-Only header alone does not create a server collector. CSP reports can contain sensitive URLs or metadata, so the endpoint must minimize stored data, validate payloads, and enforce retention limits.

**Do not open permissions immediately for every violation.** Browser extensions, SDK endpoint changes, or injected scripts can also trigger alerts. Before adding a source, confirm it reflects a legitimate product requirement.

## 11. Server-Side Testing: Verifying the CSP Header

### 11.1. Servlet with MockMvc

Assuming the application has the `/dashboard` HTML route and tests use Spring Security filters:

~~~java
import static org.hamcrest.Matchers.containsString;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.header;

mockMvc.perform(get("/dashboard"))
    .andExpect(header().string(
        "Content-Security-Policy",
        containsString("connect-src 'self' https://api.example.com")
    ))
    .andExpect(header().string(
        "Content-Security-Policy",
        containsString("wss://events.example.com")
    ));
~~~

The test proves the server emits a policy containing the configured source expressions. It **does not** prove the browser successfully calls the API or the WebSocket server accepts the handshake.

### 11.2. Reactive with WebTestClient

~~~java
// Inside a WebFlux test class configured with WebTestClient and the /dashboard route.
webTestClient.get()
    .uri("/dashboard")
    .exchange()
    .expectHeader()
    .valueMatches(
        "Content-Security-Policy",
        ".*connect-src 'self' https://api.example.com.*"
    );
~~~

If `/dashboard` redirects to login, returns 401/403, or final HTML comes from another server, inspect the exact document the browser renders. Looking only at an intermediate response can lead to wrong conclusions about CSP coverage.

### 11.3. When Testing Report-Only

When configuring a candidate policy with `Content-Security-Policy-Report-Only`, tests must assert **that exact header name** instead of `Content-Security-Policy`. A Report-Only policy creates no blocking enforcement on its own; never use a header unit test to conclude the frontend is safe against exfiltration.

## 12. Browser Testing with a Demo Page

Set up a page with same-origin `/js/dashboard.js` and CSP:

~~~http
Content-Security-Policy: default-src 'none'; script-src 'self'; connect-src 'self' https://api.example.com wss://events.example.com; object-src 'none'; base-uri 'self'
~~~

Test each of the following cases in **an environment you control**:

| Behavior | Expected CSP Outcome | Additional Verification Needed |
|---|---|---|
| `fetch("/api/me")` | Allowed by `'self'` | Endpoint, auth, HTTP status |
| `fetch("https://api.example.com/me")` | Allowed by API source | CORS, token/cookie, status |
| `fetch("https://unknown.example/collect")` | Blocked by `connect-src` | Browser Console/Network |
| `new WebSocket("wss://events.example.com/live")` | Allowed under CSP | WebSocket server Origin/auth/upgrade |
| `new WebSocket("wss://other.example/live")` | Blocked | Whether policy includes the approved endpoint |
| `new EventSource("https://api.example.com/events")` | Allowed under CSP | CORS/SSE endpoint |
| `navigator.sendBeacon("https://telemetry.example.com/collect", ...)` | Blocked if telemetry is not yet allowed | Beacon/CORS behavior once source is opened |
| `<img src="https://unknown.example/i.png">` | Not decided by `connect-src`; in this policy can be blocked by `default-src 'none'` via `img-src` | Check `img-src`/fallback |
| `<form action="https://unknown.example">` | Not decided by `connect-src` | `form-action`; omitted in sample policy |

**Verification steps:**

1. In DevTools → Network, open the **HTML document** request and read the full CSP response header.
2. Watch Console/Issues when testing `fetch` or WebSocket to an unlisted source; look for messages naming `connect-src`.
3. Cross-check Network to see whether the request left the browser. A CSP failure can occur before the API ever receives a request.
4. For allowed APIs, proceed to check CORS, preflight, credentials, and status; for WebSockets, verify server-side handshake/Origin and authorization.
5. Test `sendBeacon`/SSE against real endpoints you control. Browsers can handle APIs and report errors differently; record results per browser.
6. Repeat on staging/production when hostnames, ports, HTTPS/WSS, or proxies differ from local.

**Note:** code typed manually into the DevTools Console is not always handled identically by the browser to code actually loaded and executed by the page. To verify CSP along the application flow, place test cases in a same-origin JavaScript file on the demo page and test via UI/Network.

## 13. Diagnosing Errors in Real Applications

| Symptom | Cause to Check | Resolution |
|---|---|---|
| No request logs on REST API, browser reports CSP | `connect-src` missing host/port/scheme | Open exact source expression on HTML response |
| API emits CORS headers yet fetch stays blocked | Page's CSP blocks connection before or independently of CORS | Check Console and `connect-src` |
| CSP allows API yet browser reports CORS | API does not grant matching origin/method/header/credentials | Fix **API CORS config**, do not loosen CSP |
| WebSocket breaks when moving to HTTPS production | Using `ws:` instead of `wss:`, or policy/proxy mismatch | Use WSS, check CSP and reverse proxy |
| WebSocket rejected even though `connect-src` lists WSS host | Server rejects Origin or authentication; upgrade fails | Inspect handshake and WebSocket server logs |
| Works locally, fails on staging | Port and origin differ; CSP hard-coded per environment | Manage allowlists per environment under review |
| SSE fails to connect | `connect-src`, CORS, endpoint, or proxy timeout | Diagnose across browser/network/server layers |
| Telemetry stops after enabling CSP | `sendBeacon` or ping targets an unlisted host | Verify actual endpoint; open exact approved origin |
| Images still missing after opening `connect-src` | Images use `img-src`, not `connect-src` | Fix the image directive |
| Used `'self'` yet WSS is still blocked | Browser differences in WebSocket `'self'` matching | Explicitly declare `wss://host[:port]` |
| CSP on API, yet page is unprotected | Frontend HTML served by separate CDN/service | Put CSP on **HTML responses** |
| Code CSP looks right yet browser still blocks | Multiple enforcing policies from Spring/proxy/CDN | Inspect all headers and every policy |
| Report-Only shows violations yet requests proceed | Report-Only does not block | Test enforced CSP in a controlled manner |
| API returns 403 after POST | Likely CSRF/authz or business logic, not CSP | Inspect response and Spring Security logs |

### Special Case: Multiple Content-Security-Policy Headers

A response can include a CSP added by Spring Security plus a CSP added by a reverse proxy/CDN. The browser applies **all enforcing policies**. For example:

~~~http
Content-Security-Policy: default-src 'self'; connect-src 'self' https://api.example.com
Content-Security-Policy: default-src 'self'; connect-src 'self'
~~~

In this situation, `https://api.example.com` can still be blocked by the second policy, even though the first policy allows it. Never assume a later header overrides an earlier one or inspect only a single policy in DevTools.

### CSP Does Not Prevent Every Data Leakage Path

Restricting `connect-src` helps reduce the ability of scripts to send data to unlisted HTTP/WebSocket endpoints, yet it is **insufficient** to conclude data cannot leak:

- An overly broad `img-src` can allow encoding data into image URLs.
- An omitted `form-action` can leave form submission targets open.
- Already-trusted scripts can misuse legitimate API endpoints.
- Browser extensions, non-browser clients, and flows outside CSP's scope follow different control models.

Therefore, a practical policy coordinates `script-src`, `img-src`, `form-action`, `base-uri`, `object-src`, server-side defenses, and safe data handling. CSP **does not replace** validation, authorization, CSRF protection, secure cookies/sessions, or CORS.

## 14. Capstone Practice Exercise

**Context:** A dashboard at `https://app.example.com` loads same-origin JS, calls REST API `https://api.example.com`, opens WebSocket `wss://events.example.com`, and sends telemetry to `https://telemetry.example.com`.

1. Write a CSP with `default-src 'none'`, `script-src 'self'`, and `connect-src` listing the exact three origins needed (including `'self'` if the frontend calls same-origin APIs).
2. Configure the policy in Spring Security Servlet and use MockMvc to check the CSP header on the **HTML route**.
3. Test `fetch` to the allowed API and to an unauthorized host; distinguish CSP messages from CORS errors.
4. Set up a WebSocket endpoint in the test environment; verify `wss://` in `connect-src` and separate server-side Origin/authorization validation.
5. Use `EventSource` for SSE; document behavior when `connect-src` omits the API source.
6. Use `navigator.sendBeacon` to telemetry; first observe the violation when the source is undeclared, then open the approved source.
7. Remove `connect-src` from the policy to test falling back to `default-src 'none'`; then restore `connect-src 'self' https://api.example.com ...`.
8. Test an HTML form and an external-host image to explain why `connect-src` does not govern these two actions.
9. Repeat the configuration on WebFlux using `ServerHttpSecurity` and verify headers with WebTestClient.
10. Enable Report-Only to observe a candidate policy, then enforce it in the test environment and document the observed differences.

**Self-assessment questions:**

1. When `connect-src` is omitted, which directive can serve as fallback?
2. Does `default-src 'self'; connect-src https://api.example.com` automatically permit `fetch("/api/me")`?
3. Why is `connect-src 'self'` not enough to guarantee same-host WSS WebSockets work across all browsers?
4. If CSP already permits an API, why can the browser still report a CORS error?
5. Why cannot a WebSocket server rely solely on frontend CSP to prevent cross-site WebSocket hijacking?
6. Which APIs besides `fetch` and XHR should be inventoried when designing `connect-src`?
7. Why does `connect-src` not replace `form-action` and `img-src`?
8. Is it abnormal for a CSP-blocked request to be absent from API access logs?
9. When frontend HTML is served by a CDN while Spring only returns JSON/SSE, where must CSP be emitted?
10. If a response carries two enforcing CSPs—one allowing the API and the other not—what happens?

## 15. Key Takeaways

**`connect-src` restricts connection destinations initiated by the document**, including `fetch`/XHR, WebSockets, EventSource/SSE, `sendBeacon`, and certain ping mechanisms. When the directive is absent, `default-src` can act as fallback; once `connect-src` is declared, sources from `default-src` **are not automatically appended**. List exact required schemes, hostnames, and ports, especially for `wss://`.

In Spring Security Servlet and Reactive/WebFlux, the application configures the CSP header on **HTML responses**, while the browser enforces the limits. CSP permitting a connection does not mean the API permits CORS, the user is authenticated, or the WebSocket server accepts the Origin. Testing must trace from HTML CSP to Network, CORS, authentication/CSRF, handshakes, and proxies. `connect-src` is a vital defense layer, working alongside other CSP directives and the HTTP/session protections in `SPRING_SECURITY_HTTP_PROTECTION`.
