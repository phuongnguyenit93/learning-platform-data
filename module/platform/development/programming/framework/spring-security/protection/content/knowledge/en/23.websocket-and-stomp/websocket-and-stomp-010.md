# SockJS Fallback and Same-Origin Iframe Requirements

## 1. Opening Scenario: WebSocket Works, Fallback Is Blocked by Iframe

An order-management application lets staff receive real-time transaction statuses. The frontend runs on `https://app.example.com` and the Spring backend sits behind a reverse proxy. In modern browsers, the app opens native WebSocket and STOMP `CONNECT` normally. Yet in an older browser or network environment forcing SockJS to pick a fallback transport, the console prints:

~~~text
Refused to display 'https://api.example.com/ws/iframe.html'
in a frame because it set 'X-Frame-Options' to 'deny'.
~~~

Another environment switched to `X-Frame-Options: SAMEORIGIN`, yet it was still rejected: the parent page is at `https://app.example.com`, while the iframe document is at `https://api.example.com`. Those two URLs are **cross-origin** even though both sit under `example.com`.

Three important conclusions follow:

1. SockJS is a mechanism providing **fallback transports**, not an authentication or authorization system.
2. Some **legacy iframe-based transports** require the browser to load an iframe document served by the SockJS server; anti-clickjacking policies `X-Frame-Options` and CSP can block that document.
3. Changing headers app-wide to allow all iframes, disabling CSRF, or opening a wildcard Origin are unsafe fixes. Choose **which transports truly need support**, identify the origins of the parent page and iframe document, and relax policies strictly at the exact boundary.

This lesson belongs to the **WebSocket and STOMP** chapter of the **SPRING_SECURITY_HTTP_PROTECTION** learning service. The service focuses on practicing HTTP and browser defense layers with Spring Security: CSRF, CORS, security headers, CSP, HSTS, HTTP firewall, and session protection across both Servlet and Reactive. This lesson centers on **SockJS fallback and same-origin iframe requirements**; sections on STOMP `CONNECT`, CSRF, and SEND/SUBSCRIBE authorization place iframe transports accurately in the overall security architecture.

### Learning Outcomes

After this lesson, learners can:

1. Explain why SockJS has multiple transports and when iframes are used.
2. Distinguish the origins of the parent page, iframe HTML, SockJS URL, scripts inside the iframe, and internal backend.
3. Explain `X-Frame-Options: DENY`, `SAMEORIGIN`, and CSP `frame-ancestors`, `frame-src`, `script-src`, and `connect-src`.
4. Understand why `SAMEORIGIN` does not allow `app.example.com` to embed an iframe from `api.example.com`.
5. Design same-origin via a reverse proxy or drop iframe fallback for browsers that do not need legacy transports.
6. Configure Spring WebSocket/STOMP SockJS, `setClientLibraryUrl`, and properly scoped security headers.
7. Recognize situations where explicit `allowedOrigins` affects the availability of iframe transports.
8. Avoid equating iframe transports with HTTP CORS/XHR, HTTP CSRF, or STOMP CONNECT CSRF.
9. Test fallback paths, session cookies, CSP, Origin, and message authorization layer by layer.
10. Diagnose issues in DevTools and apply hardening without weakening clickjacking protection for the rest of the app.

Domains, endpoints, and resource paths in this lesson are illustrative examples. SockJS transport selection and generated URLs depend on version, browser, and configuration; do not treat an illustrative URL as a permanent contract across all versions.

## 2. What Problem Does SockJS Solve?

### 2.1. Native WebSocket and Scenarios Requiring Fallback

Native WebSocket creates a bidirectional connection over an HTTP-upgraded transport. When working normally:

~~~text
Browser
  -> GET /ws (WebSocket handshake)
  <- 101 Switching Protocols
  -> STOMP CONNECT
  <- STOMP CONNECTED
  -> STOMP SEND or SUBSCRIBE
  <- STOMP MESSAGE
~~~

However, some older browsers, proxies, or corporate networks do not fully support WebSocket, or environments impose connection restrictions. SockJS tries to provide a WebSocket-like API by choosing a suitable transport.

Commonly referenced transport families:

| Transport Family | Idea | Necessarily Needs an Iframe? |
| --- | --- | --- |
| Native WebSocket | True WebSocket connection | No |
| XHR streaming | Server sends data over a long-lived HTTP response | Typically not an iframe transport |
| XHR polling | Client repeats HTTP requests to receive data | Typically not an iframe transport |
| EventSource or HTTP variants | Receives data via another streaming mechanism when supported | Depends on browser/variant |
| Legacy iframe-based transport | Uses an iframe to assist fallback communication in older browsers | **Yes** |
| JSONP and other legacy transports | Historical browser compatibility workarounds | Depends on capability, usually not preferred |

Not every SockJS version, browser, or application enables all transports. In modern practice, most browsers have native WebSocket; check **which transport is actually selected**, rather than assuming every SockJS error involves an iframe.

### 2.2. SockJS and STOMP Have Different Responsibilities

**SockJS** supplies the carrier medium for data when WebSocket cannot be used. **STOMP** defines frames like `CONNECT`, `SEND`, and `SUBSCRIBE` running atop that medium.

Example:

~~~text
                         +-- WebSocket transport ------+
                         |                             |
STOMP frames -------------+-- XHR streaming/polling ----+--> Spring STOMP broker
                         |                             |
                         +-- iframe-based fallback ----+
~~~

Changing transports does not mean changing permissions. Whether using native WebSocket or HTTP/iframe fallbacks, the backend still must protect:

- HTTP requests and cookies appropriate to the transport.
- Origin and CORS where enforced by the framework.
- STOMP CONNECT authentication/CSRF per security policy.
- SEND/SUBSCRIBE authorization and business object/tenant ACLs.

### 2.3. One SockJS Endpoint Has Many HTTP Paths

With base endpoint `/ws`, you may see requests like:

~~~text
GET  /ws/info
GET  /ws/<server-id>/<session-id>/websocket
GET  /ws/<server-id>/<session-id>/xhr_streaming
POST /ws/<server-id>/<session-id>/xhr_send
GET  /ws/iframe.html
...
~~~

These paths are **illustrative**; iframe filenames or HTTP methods per transport can vary across versions. When debugging, grab the **actual URLs and HTTP methods in DevTools**. Never write a security rule solely from an illustrative URL name without verifying the routes your framework uses.

## 3. How Does Iframe Fallback Work?

### 3.1. Why Does a Transport Need an Iframe?

Some older browsers lack modern cross-origin/streaming APIs in the way SockJS needs. SockJS uses an iframe document as an intermediate environment to run transport-helper scripts, then coordinates sending/receiving with the parent page using the library's mechanism.

Logical flow example:

~~~mermaid
flowchart TD
    A["Frontend app.example.com"] --> B["SockJS selects transport"]
    B --> C{"Is native WebSocket usable?"}
    C -- "Yes" --> D["Direct WebSocket"]
    C -- "No" --> E{"Are XHR / standard transports suitable?"}
    E -- "Yes" --> F["HTTP streaming/polling"]
    E -- "No; legacy iframe supported" --> G["Load SockJS iframe document"]
    G --> H["Browser checks X-Frame-Options / CSP"]
    H --> I{"Is framing allowed?"}
    I -- "No" --> J["Transport fails before STOMP"]
    I -- "Yes" --> K["Load script in iframe, init fallback"]
    K --> L["STOMP frames flow over transport"]
~~~

The diagram highlights critical checkpoints; SockJS transport selection may attempt multiple fallbacks and is not guaranteed to follow one exact branch in every library version.

### 3.2. At Least Four Origins Must Be Checked

| Subject | Example | Why It Matters |
| --- | --- | --- |
| **Parent page** | `https://app.example.com/dashboard` | Page embedding the iframe |
| **Iframe document** | `https://api.example.com/ws/iframe.html` | Response governed by `X-Frame-Options` and CSP `frame-ancestors` |
| **SockJS client script inside iframe** | `https://api.example.com/assets/sockjs.min.js` | Must load cleanly, satisfy `script-src`/resource integrity policies |
| **HTTP/WebSocket transport endpoint** | `https://api.example.com/ws` or `wss://api.example.com/ws` | Subject to authentication, Origin policy, XHR CORS, cookies, and proxy |

With `X-Frame-Options: SAMEORIGIN`, the first two origins must satisfy the browser's same-origin policy. Being same-site or sharing a registrable domain **is not enough**.

### 3.3. SockJS Does Not Always Mean an Iframe Is Used

If DevTools shows only `GET /ws/info`, `websocket`, or `xhr_streaming` with **no** iframe document loaded, tweaking `X-Frame-Options` usually will not fix that transport error.

For example, HTTP 403 on `POST /ws/.../xhr_send` may be HTTP CSRF or CORS. A STOMP `ERROR` after the transport opens may be CONNECT CSRF or message authorization. Never weaken framing policies when no iframe is even being used.

## 4. What Does “Same-Origin” Mean Precisely?

A web origin essentially consists of **scheme + host + port**. The URL path is not part of the origin identifier.

| Parent Page | Iframe URL | Comparison | `SAMEORIGIN` Result |
| --- | --- | --- | --- |
| `https://app.example.com/home` | `https://app.example.com/ws/iframe.html` | Same scheme, host, default port | Allowed per XFO conditions |
| `https://app.example.com/home` | `https://api.example.com/ws/iframe.html` | Different host | **Blocked** |
| `https://app.example.com/home` | `http://app.example.com/ws/iframe.html` | Different scheme | **Blocked** |
| `https://app.example.com/home` | `https://app.example.com:8443/ws/iframe.html` | Different port | **Blocked** |
| `http://localhost:3000` | `http://localhost:8080/ws/iframe.html` | Different port | **Blocked** |
| `https://app.example.com:443` | `https://app.example.com/ws/iframe.html` | Equivalent default port | Same-origin |
| `https://app.example.com/home` | `https://app.example.com/other/iframe.html` | Different path only | Same-origin |

**Same-site ≠ same-origin.** A `SameSite=Lax` cookie may work across same-site subdomains depending on context, yet `X-Frame-Options: SAMEORIGIN` does not use same-site criteria.

A reverse proxy can present both the frontend and the SockJS iframe to the browser under **the same public origin**, even if backend apps run on different internal hosts/ports. This is the preferred model when iframe fallback is genuinely required.

## 5. X-Frame-Options: DENY and SAMEORIGIN

### 5.1. Spring Security's Default Anti-Clickjacking Header

Spring Security Servlet normally adds the response header:

~~~http
X-Frame-Options: DENY
~~~

`DENY` tells browsers never to display the response in a frame/iframe. This is a valuable **clickjacking** defense for most HTML pages, especially admin pages and sensitive action forms.

However, if a legacy SockJS transport requires the browser to render a server-generated iframe document, `DENY` blocks the transport **before** STOMP CONNECT.

### 5.2. SAMEORIGIN Is a Scoped Relaxation

~~~http
X-Frame-Options: SAMEORIGIN
~~~

`SAMEORIGIN` permits framing when the browser's same-origin relation holds; it **does not** mean “allow subdomains of example.com,” “allow origins with CORS,” or “allow any iframe from logged-in pages.”

Replacing `DENY` with `SAMEORIGIN` is also a clickjacking policy change. Therefore apply it only to resource areas that genuinely need framing, or to a **strictly scoped** security chain, rather than opening all admin pages by default.

### 5.3. When App and API Are Cross-Origin, SAMEORIGIN Does Not Help

Suppose the frontend is at `https://app.example.com` and the iframe loads from `https://api.example.com`. A response:

~~~http
HTTP/1.1 200 OK
Content-Type: text/html
X-Frame-Options: SAMEORIGIN
~~~

still **does not** let the parent embed the iframe because the two hosts differ. Adding:

~~~http
Access-Control-Allow-Origin: https://app.example.com
~~~

also **does not** make the two origins match and does not bypass XFO. CORS controls HTTP response access under a different mechanism, not iframe rendering permission.

### 5.4. Do Not Use ALLOW-FROM as a Modern Solution

`X-Frame-Options: ALLOW-FROM <origin>` has inconsistent/deprecated browser support in modern browsers. Do not rely on it for both clickjacking protection and cross-origin SockJS iframes.

If cross-origin framing is mandatory in modern browsers, consider **CSP `frame-ancestors`** with a very narrow allowlist and drop conflicting XFO on **that exact frame document**, yet carefully check compatibility with browsers/legacy iframe transports. For older browsers that originally needed iframe fallback, that approach may not work; a same-origin proxy or dropping iframes is safer.

## 6. CSP: frame-ancestors Differs from frame-src and connect-src

Checking `X-Frame-Options` alone is insufficient when the app uses Content Security Policy (CSP).

### 6.1. Policy on the Iframe Document: frame-ancestors

The iframe document's response can carry:

~~~http
Content-Security-Policy: frame-ancestors 'self'
~~~

It states **which ancestor pages/origins** may embed the document. If it has:

~~~http
Content-Security-Policy: frame-ancestors 'none'
~~~

the iframe document cannot be framed, even if `X-Frame-Options: SAMEORIGIN` is set. Browsers may handle CSP/XFO interactions differently depending on support level, yet you should never rely on one header to disable the other protective header.

In a same-origin model, the iframe document can use `frame-ancestors 'self'`; other sensitive business pages should keep `frame-ancestors 'none'` if they do not need embedding.

### 6.2. Policy on the Parent Page: frame-src

CSP on the frontend controls which iframes the page **is allowed to load**:

~~~http
Content-Security-Policy: frame-src 'self'
~~~

If the SockJS iframe is on the same `https://app.example.com`, this suffices. If the iframe is at `https://api.example.com`, the frontend must permit `frame-src` to that host **and** the iframe response must permit being framed. Changing only `frame-src` on the frontend **does not override** backend XFO/CSP `frame-ancestors`.

### 6.3. Network Policy: connect-src

Frontend CSP can also restrict WebSocket and Fetch connections:

~~~http
Content-Security-Policy: connect-src 'self' wss://api.example.com
~~~

`connect-src` governs WebSocket/Fetch and script-initiated network connections. It does not permit iframe embedding; `frame-src`/`frame-ancestors` govern that.

If both frontend and SockJS are reverse-proxied under `https://app.example.com`, `connect-src 'self'` may cover same-origin connections in compatible browsers, yet **verify live how target browsers apply `'self'` to ws/wss WebSockets**; list `wss://app.example.com` explicitly when needed. Never open `connect-src *` just because of a CSP error.

### 6.4. Scripts Inside the Iframe: script-src and Client Library URL

The SockJS iframe may load a SockJS client library to run the fallback. If the iframe page has CSP:

~~~http
Content-Security-Policy: script-src 'self'
~~~

while the library is loaded from an external CDN, the browser can block the script. This error differs from `X-Frame-Options`: **the iframe can embed yet the script inside fails to run**.

Configure `setClientLibraryUrl` on the SockJS server to use a library hosted at a suitable public origin, ensuring frontend, iframe, and CSP trust the right resource.

### 6.5. Table Identifying Which Header Needs Fixing

| Observed Error | Relevant Header/Policy | Response to Inspect |
| --- | --- | --- |
| “X-Frame-Options DENY” | `X-Frame-Options` | **Iframe document** |
| “X-Frame-Options SAMEORIGIN” yet different host | `X-Frame-Options` and parent/iframe origins | **Iframe document** and parent page URL |
| “frame-ancestors 'none'” | CSP `frame-ancestors` | **Iframe document** |
| “frame-src blocks ...” | CSP `frame-src` | **Parent page** |
| “script-src blocks SockJS library” | CSP `script-src` | **Iframe document** |
| “connect-src blocks websocket/fetch” | CSP `connect-src` | Page initiating connection |
| XHR fallback reports CORS | ACAO/ACAC/allowed methods/headers | **HTTP transport requests** |
| SockJS transport POST returns 403 | HTTP CSRF/auth/gateway | **Transport POST** |
| STOMP CONNECT gets ERROR | Messaging CSRF/auth | **STOMP frame/server logs** |

## 7. When Should Iframe Fallback Truly Be Supported?

SockJS iframe transports primarily serve historical browsers/compatibility. Before relaxing framing policies, ask:

1. How many users actually use browsers lacking modern native WebSocket/XHR fallback?
2. Does the product have a contract requiring support for very old browsers?
3. Is proxy infrastructure blocking Upgrade, and can the proxy be fixed instead of using iframes?
4. Is SockJS genuinely choosing an `iframe-*` transport or still using `websocket`/`xhr-*`?
5. Are there mandatory CSP, clickjacking, and cookie policies that cannot be relaxed?
6. Can all SockJS endpoints be served via a public same-origin reverse proxy?
7. Does maintaining a legacy transport add more security risk/operational cost than compatibility value?

**Evidence-based decision:** if serving modern browsers only, prefer native WebSocket and XHR fallback when needed, keeping `X-Frame-Options: DENY` on HTML pages that do not need iframes. Never open the entire system just to fix an untested assumption.

### 7.1. Three Architectural Strategies

| Approach | Fits When | Security and Cost |
| --- | --- | --- |
| **A. No iframe needed** | Modern browsers; native WebSocket/XHR suffice | Keep DENY; lower risk |
| **B. Same-origin reverse proxy** | Iframe fallback genuinely needed and public routing is controllable | Narrow framing with SAMEORIGIN; requires accurate proxy/session/CSP |
| **C. Controlled cross-origin iframe** | Modern well-tested environment with legitimate embedding requirement | Narrow CSP `frame-ancestors` allowlist; legacy compatibility and Spring SockJS restrictions may render it unusable |

When aiming to **support legacy iframes**, approach B is usually much easier to reason about securely than C.

## 8. Recommended Same-Origin Reverse Proxy Model

### 8.1. Frontend and SockJS Under the Same Public Origin

Instead of:

~~~text
Page:    https://app.example.com/dashboard
SockJS:  https://api.example.com/ws
Iframe:  https://api.example.com/ws/iframe.html  (cross-origin)
~~~

place a same-origin reverse proxy:

~~~text
Page:    https://app.example.com/dashboard
SockJS:  https://app.example.com/ws
Iframe:  https://app.example.com/ws/iframe.html  (same-origin)
Backend: http://internal-spring:8080/ws          (hidden from browser)
~~~

The browser compares the **public URL**, not the Spring server's internal host. The proxy routes `/ws/**` to the SockJS endpoint while preserving required HTTP/WebSocket semantics.

### 8.2. Deployment Diagram

~~~mermaid
flowchart LR
    B["Browser<br/>https://app.example.com"] --> P["HTTPS Reverse proxy<br/>app.example.com"]
    P --> UI["Frontend HTML/JS<br/>/"]
    P --> JS["SockJS client library<br/>/assets/sockjs.min.js"]
    P --> WS["Spring Servlet<br/>/ws and /ws/**"]
    WS --> ST["Spring Security HTTP + STOMP"]
    ST --> SVC["Business service / broker"]
~~~

This model aligns cookie scope, iframe origin, and frontend CSP, yet **does not automatically create authentication**, CSRF, or message authorization. Those layers still need configuration.

### 8.3. What the Proxy Must Preserve Accurately

- Support HTTP/1.1 WebSocket Upgrade or the supported WebSocket transport mechanism.
- Forward HTTP methods, URLs, paths, and cookies for SockJS transports accurately.
- Never turn `/ws/iframe.html` into an HTML error page carrying unexpected XFO/CSP.
- Never cache token/session-specific responses or STOMP messages.
- Never write session IDs or bearer/CSRF tokens into logs.
- If forwarded headers are needed, trust only trusted proxies and configure Spring accordingly; never trust client-supplied `X-Forwarded-Host`.
- Ensure the WebSocket base URL and generated SockJS URLs use the exact public scheme/host/path.
- Share session stores or configure sticky routing if multiple backend nodes and stateful transports exist.
- Maintain HTTPS/WSS on public paths and HSTS where appropriate; prevent mixed-content iframes/HTTP fallbacks.

**CORS is not the fix for browsers seeing two cross-origin hosts.** A reverse proxy provides one unified public origin rather than trying to use ACAO to bypass XFO.

## 9. Spring WebSocket: Registering Endpoint and Same-Origin SockJS Library

### 9.1. Servlet/STOMP Endpoint Configuration Sample

~~~java
import org.springframework.context.annotation.Configuration;
import org.springframework.messaging.simp.config.MessageBrokerRegistry;
import org.springframework.web.socket.config.annotation.EnableWebSocketMessageBroker;
import org.springframework.web.socket.config.annotation.StompEndpointRegistry;
import org.springframework.web.socket.config.annotation.WebSocketMessageBrokerConfigurer;

@Configuration
@EnableWebSocketMessageBroker
class RealtimeSockJsConfiguration
        implements WebSocketMessageBrokerConfigurer {

    @Override
    public void registerStompEndpoints(StompEndpointRegistry registry) {
        // Browser accesses /ws under the same public origin as the frontend.
        registry.addEndpoint("/ws")
            // Do not open wildcard origins to "fix" iframes.
            // By default Spring SockJS allows same-origin per policy.
            .withSockJS()
            // Library served on the SockJS iframe's public origin.
            .setClientLibraryUrl("/assets/sockjs.min.js");
    }

    @Override
    public void configureMessageBroker(MessageBrokerRegistry registry) {
        registry.setApplicationDestinationPrefixes("/app");
        registry.setUserDestinationPrefix("/user");
        registry.enableSimpleBroker("/topic", "/queue");
    }
}
~~~

The code expresses the intent: browser and iframe see the same public origin, and the SockJS client library URL points to a **genuinely served** file. `/assets/sockjs.min.js` does not exist automatically just by calling `setClientLibraryUrl`; the application or reverse proxy must serve a controlled library version at that path.

### 9.2. What setClientLibraryUrl Does and Does Not Do

In Servlet SockJS configuration, `setClientLibraryUrl` specifies the SockJS client library URL used inside certain iframe-based transports. This differs from the frontend importing `sockjs-client` inside the application bundle.

Verify:

- The URL loads from the **iframe document's context** (relative URLs resolve against the iframe's URL/origin).
- The library version is compatible with Spring/SockJS client; the asset is controlled rather than pointing arbitrarily to an old CDN.
- The iframe's CSP `script-src` allows that URL.
- It is not auth-redirected to login HTML instead of JavaScript.
- Content-Type is accurate and not mis-rewritten/mis-cached by a proxy.
- It does not conflict with XFO/CSP framing on the iframe document.

If iframe fallback is unnecessary, customizing this URL is not required just because SockJS is enabled.

### 9.3. Why Docs Say the Library Needs to Be Same-Origin

Under `SAMEORIGIN`, the iframe document may be framed only when its origin matches the parent page. For iframe-based fallbacks, the library/iframe must be positioned so the framework satisfies same-origin assumptions and site CSP.

Using an external CDN library can hit CSP/script restrictions or other security policies. Hosting a vetted library copy under a consistent public origin reduces external dependencies and eases hardening and observability.

**Do not conflate:** setting a same-origin `clientLibraryUrl` **cannot magically turn** an iframe HTML served from `api.example.com` into same-origin with `app.example.com`. The iframe document's origin is still determined by the **iframe document URL**.

### 9.4. Do Not Set allowedOrigins = "*" to Keep Iframes Alive

Risky example:

~~~java
// Not recommended in apps handling sessions/private user data:
registry.addEndpoint("/ws")
    .setAllowedOrigins("*")
    .withSockJS();
~~~

Wildcards widen which browser websites can attempt to connect, expanding the CSWSH surface when ambient session cookies exist. It provides no authentication/CSRF, does not fix CSP `frame-ancestors`, and is unsafe for private data.

## 10. Allowed Origins Can Affect Iframe Transports

### 10.1. Key Spring SockJS Compatibility Constraint

In Spring SockJS, mechanisms restricting allowed origins **interact with enabling/disabling iframe transports**, because legacy iframe transports have limitations around reliably verifying Origin. When configured to allow only a **specific set of origins**, Spring may **disable iframe-based transports** rather than permitting them without full source control.

Do not conclude:

> “I added `.setAllowedOrigins("https://app.example.com")`, so iframe fallback will definitely work from app.example.com.”

That can be false. Check your **Spring Framework/SockJS version**, `allowedOrigins`/`allowedOriginPatterns` settings, and actual transport list. Certain legacy iframe transports cannot be enabled simply by adding an allowlist entry.

### 10.2. Policy Comparison

| Policy | Intended Effect | Consequence for Iframes |
| --- | --- | --- |
| Default SockJS same-origin | Restricts browser origins to same source as endpoint | Can retain iframe fallback when other framing conditions hold |
| `setAllowedOrigins("https://trusted.example.com")` | Allows specific origins only | Iframe transports may be restricted/disabled in Spring SockJS |
| `setAllowedOriginPatterns(...)` | Supports pattern matching | Still verify version-specific iframe limits; do not assume permitted |
| `setAllowedOrigins("*")` | Broadens origin access | Unsuitable for fixing legacy iframes in apps with private data |

Even when SockJS **lets an iframe transport be selected**, the browser still enforces `X-Frame-Options` and CSP. Those are **two independent sets of conditions**.

### 10.3. What to Do in a Multi-Origin Application?

If frontend and API are cross-origin:

1. Confirm whether legacy iframe-based transports are genuinely required.
2. If not needed, use native WebSocket/XHR fallback per browser support policy, keeping a specific Origin allowlist.
3. If iframes are needed, consider placing the SockJS endpoint **under the frontend's public origin** via reverse proxy/BFF.
4. Check that Spring SockJS allowed-origin restrictions do not disable the required transport.
5. Never drop Origin checks just to “enable” iframes.
6. Test the exact target browser/transport; a modern browser succeeding with websocket does not prove iframes work.

## 11. Configuring X-Frame-Options with Spring Security Servlet

### 11.1. Global Change Is Easy Yet Suboptimal

A common Spring Security pattern to allow same-origin framing is:

~~~java
http.headers(headers ->
    headers.frameOptions(frame -> frame.sameOrigin())
);
~~~

This may be appropriate when **the entire scope of the chain** truly needs same-origin framing. Yet if this is the default chain for all URLs, that change opens framing across **every page** in scope, including admin pages previously protected by `DENY`.

A more cautious design is **scoping the header policy** to SockJS paths/iframe resources, keeping strict policy elsewhere.

### 11.2. Sample SecurityFilterChain Scoped to SockJS Paths

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.annotation.Order;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
class SockJsHttpSecurityConfiguration {

    @Bean
    @Order(1)
    SecurityFilterChain sockJsChain(HttpSecurity http)
            throws Exception {
        return http
            // Scope both base endpoint and transport paths.
            .securityMatcher("/ws", "/ws/**")
            .authorizeHttpRequests(auth ->
                auth.anyRequest().authenticated()
            )
            // Relax framing only within this chain's scope.
            .headers(headers ->
                headers.frameOptions(frame -> frame.sameOrigin())
            )
            .build();
    }
}
~~~

**Very important notes:**

- This is **one part** of HTTP Security, not a complete login/session setup for the project. Other `SecurityFilterChain` beans are needed to protect URLs outside `/ws`, or the app could accidentally leave remaining HTTP routes unprotected.
- `authenticated()` assumes the SockJS endpoint serves logged-in users; if the app has public/anonymous transports, design a separate HTTP policy rather than copying blindly.
- Scoping by `/ws/**` is broader than **just the iframe HTML**, yet narrower than the whole app. If `DENY` must be kept on non-iframe transport paths, use a version-verified specialized header writer/matcher.
- This configuration **does not add CSP `frame-ancestors` automatically**; if the app sets a global CSP, configure it to allow the exact iframe document.
- This configuration **does not solve HTTP CSRF for SockJS POST fallbacks** or the CSRF token in STOMP CONNECT.
- Never claim iframes will work from this snippet alone; same-origin, library availability, and allowed-origins/transport compatibility are still needed.

### 11.3. Protecting the Rest of the Application

For example, the rest of the app can use a separate chain with `DENY` framing policy:

~~~java
// Supplementary illustration in the same project; wire matching authentication.
@Bean
@Order(2)
SecurityFilterChain restOfApp(HttpSecurity http) throws Exception {
    return http
        .authorizeHttpRequests(auth -> auth
            .requestMatchers("/login").permitAll()
            .anyRequest().authenticated()
        )
        .formLogin(org.springframework.security.config.Customizer.withDefaults())
        .headers(headers ->
            headers.frameOptions(frame -> frame.deny())
        )
        .build();
}
~~~

With multiple chains, **only the first matching chain** handles a request. That is why you must test path matching across `/ws`, `/ws/**`, `/login`, and HTTP APIs.

### 11.4. CSP Must Be Controlled on the Right Responses

If the app uses CSP, a sensible policy partition is:

~~~text
Sensitive business pages:
  X-Frame-Options: DENY
  Content-Security-Policy: frame-ancestors 'none'; ...

Same-origin SockJS iframe document (if needed):
  X-Frame-Options: SAMEORIGIN
  Content-Security-Policy: frame-ancestors 'self'; script-src 'self'; ...

Frontend parent:
  Content-Security-Policy: frame-src 'self';
  Content-Security-Policy: connect-src 'self' wss://app.example.com; ...
~~~

This is a **policy sketch**, not a complete copy-paste CSP header for every app. Directives must be merged properly per response without accidentally emitting conflicting policies. Parent CSP and iframe CSP are **two independent HTTP responses**.

## 12. Session Cookies, SameSite, and Iframe Transports

### 12.1. Same-Origin Simplifies Cookies, Not Authentication

When frontend and SockJS HTTP endpoints share the same public origin, browsers can usually send matching session cookies per `Domain`/`Path`/`Secure`/`SameSite`. This reduces complexity compared to third-party iframe cookies, yet **the server still must authenticate the session**.

Example:

~~~http
Set-Cookie: SESSION=<opaque-session-id>; Path=/; Secure; HttpOnly; SameSite=Lax
~~~

- `HttpOnly` prevents JavaScript from reading the cookie, not the browser from sending it.
- `Secure` requires an encrypted transport.
- `SameSite` governs cookie sending by site context; it **does not** verify WebSocket Origin.
- `Path`/`Domain` must match the real public path behind the reverse proxy.
- Changing the public endpoint's origin can stop cookies from being sent as before; test login/handshake.

### 12.2. Cross-Origin Iframes Face Extra Cookie Restrictions

If frontend `app.example.com` frames API `api.example.com`, besides XFO/CSP you can hit:

- Browser third-party cookie policies.
- Incompatible `SameSite` when frontend and iframe are truly cross-site.
- Differing session stores/affinity across HTTP requests.
- Login redirects inside the iframe leading to blocked frames or unintended navigation.
- Differences between cookies on XHR fallback vs. cookies on native WebSocket handshake.

Thus valid CORS does not prove login/session works through an iframe. **Never** disable HttpOnly, SameSite, or HTTP authentication just to appease a legacy transport.

### 12.3. SessionCookieNeeded in SockJS

Some SockJS setups publish a `cookie_needed` attribute via `/info` so clients pick cookie-compatible transports. Conceptual example:

~~~json
{
  "websocket": true,
  "cookie_needed": true,
  "origins": ["*:*"]
}
~~~

This is **protocol/capability metadata**, not a grant allowing every Origin, not a Spring Security principal, and not implying wildcard CORS on responses. The `origins` field in SockJS info must not be taken as the real security allowlist.

A setting like `setSessionCookieNeeded(boolean)` alters how SockJS advertises cookie requirements. It **does not issue session cookies, enable authentication, or replace CSRF/messaging authorization**. If the system uses session login, never set it to false merely to let clients pick transports easily without assessing the consequences.

## 13. HTTP CORS for XHR Fallback Differs from Framing Policy

### 13.1. XHR Fallback Needs CORS When Cross-Origin

If a browser on `https://app.example.com` uses XHR transport to `https://api.example.com/ws`, CORS may apply to those HTTP requests. An appropriate response may contain:

~~~http
Access-Control-Allow-Origin: https://app.example.com
Access-Control-Allow-Credentials: true
Vary: Origin
~~~

If the browser sends credentialed requests, `Access-Control-Allow-Origin: *` cannot be used to let JavaScript read credentialed responses. An OPTIONS preflight **may** appear depending on transport methods/headers; not every SockJS request triggers preflight.

Spring SockJS can emit CORS response headers for matching transports; if a gateway and `CorsFilter` also emit ACAO/ACAC, duplicate headers or conflicting policies can occur. Decide which layer owns the policy and inspect actual responses.

### 13.2. Iframes Are Not Unlocked by CORS

An iframe document carrying:

~~~http
X-Frame-Options: DENY
~~~

still cannot be embedded merely by adding:

~~~http
Access-Control-Allow-Origin: https://app.example.com
~~~

Because ACAO does not change the same-origin relationship between parent and iframe and does not override XFO.

### 13.3. Origin Validation Does Not Prove User Identity

A non-browser client can declare any `Origin`. Origin allowlists restrict which websites run scripts in browsers; they do not replace session/bearer authentication or user/object permissions.

If the app relies on browser-sent cookies, keep strict Origin checks alongside CONNECT CSRF and authorization to mitigate Cross-Site WebSocket Hijacking (CSWSH).

## 14. HTTP CSRF on SockJS POST vs. CSRF in STOMP CONNECT

### 14.1. Two Distinct Checks

In SockJS XHR fallback there may be HTTP POSTs, e.g.:

~~~http
POST /ws/000/abc/xhr_send HTTP/1.1
Host: app.example.com
Cookie: SESSION=<alice-session>
Content-Type: text/plain

["<encoded-SockJS-message>"]
~~~

Spring Security Servlet `CsrfFilter` can reject this POST request if it lacks an HTTP CSRF token per request matchers. That is an **HTTP transport** error, not directly STOMP CONNECT CSRF.

Inside the transport, the client also sends:

~~~text
CONNECT
X-CSRF-TOKEN:<valid-session-token>

^@
~~~

Spring Security Messaging with `@EnableWebSocketSecurity` requires a valid token on **STOMP CONNECT** per default protection; this is a separate check on the client inbound channel.

### 14.2. Do Not Disable CSRF App-Wide to Fix SockJS

Anti-example:

~~~java
// Not recommended as a fix for a SockJS transport.
http.csrf(csrf -> csrf.disable());
~~~

If an exemption for HTTP POST transports is truly needed, scope it **strictly to the SockJS transport request matcher**, verify the namespace contains no business HTTP APIs, and keep protecting other POST/PUT/PATCH/DELETE endpoints. Never drop STOMP CONNECT CSRF.

### 14.3. Classifying a 403 Error

| Observation | Likely Checking Layer |
| --- | --- |
| HTTP `POST /ws/.../xhr_send` returns 403 | HTTP CSRF, CORS, authentication, gateway |
| HTTP `GET /ws/iframe.html` gets 403 | HTTP auth, matcher, or application |
| Iframe HTTP 200 yet browser refuses to render | XFO or CSP `frame-ancestors`/`frame-src` |
| Iframe renders yet script does not run | CSP `script-src`, client library URL/content type |
| Transport opens then STOMP CONNECT gets `ERROR` | CONNECT CSRF, principal, token verifier, protocol |
| CONNECTED yet SEND/SUBSCRIBE rejected | Message authorization/ACL |

Never fix a framing error by disabling CSRF. Likewise, never fix CONNECT CSRF by opening iframes to every origin.

## 15. @EnableWebSocketSecurity Is Still Needed for SEND and SUBSCRIBE

A SockJS transport does not make messages more trustworthy. After STOMP CONNECT succeeds, clients can still send commands or subscribe to disallowed topics if message authorization is missing.

### 15.1. Sample Inbound Message Security Config

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.messaging.Message;
import org.springframework.messaging.simp.SimpMessageType;
import org.springframework.security.authorization.AuthorizationManager;
import org.springframework.security.config.annotation.web.socket.EnableWebSocketSecurity;
import org.springframework.security.messaging.access.intercept.MessageMatcherDelegatingAuthorizationManager;

@Configuration
@EnableWebSocketSecurity
class RealtimeMessageSecurity {

    @Bean
    AuthorizationManager<Message<?>> messageAuthorizationManager(
        MessageMatcherDelegatingAuthorizationManager.Builder messages
    ) {
        return messages
            .nullDestMatcher().authenticated()
            .simpSubscribeDestMatchers("/app/**").denyAll()
            .simpSubscribeDestMatchers(
                "/user/queue/order-results",
                "/topic/public"
            ).authenticated()
            .simpDestMatchers("/app/orders.lookup").hasRole("USER")
            .simpTypeMatchers(
                SimpMessageType.MESSAGE,
                SimpMessageType.SUBSCRIBE
            ).denyAll()
            .anyMessage().denyAll()
            .build();
    }
}
~~~

### 15.2. Why Is Sending Directly to the Broker Dangerous?

Client sends:

~~~text
SEND
destination:/topic/public

{"message":"SYSTEM: Data has been approved"}
^@
~~~

If the broker broadcasts payloads without passing through `@MessageMapping` and service permission checks, an attacker can spoof system announcements. The policy above permits SEND to `/app/orders.lookup` by role while denying MESSAGE/SEND to broker `/topic/**`.

### 15.3. SUBSCRIBE Also Needs Object-Level ACLs

User Alice may try:

~~~text
SUBSCRIBE
id:orders-of-bob
destination:/topic/orders/2002

^@
~~~

If the topic holds private data, `authenticated()` on `/topic/orders/**` is too broad. Verify Alice has permission for order 2002 on SUBSCRIBE and/or right before the server broadcasts. User destinations do not fix missing business ACLs automatically.

### 15.4. Outbound and Session Lifecycle

Inbound security does not automatically protect every server-side publish. When a user logs out, has roles revoked, or leaves a tenant, an old SockJS/WebSocket session may remain alive; you need mechanisms to revoke connections/subscriptions or revalidate permissions against current data. Never treat an initially valid CONNECT as permanent permission.

## 16. SockJS and STOMP Client: Configuring and Observing Transport

### 16.1. Same-Origin Frontend

In the reverse-proxy model, the client uses a same-origin public URL:

~~~javascript
import SockJS from "sockjs-client";
import { Client } from "@stomp/stompjs";

const client = new Client({
  webSocketFactory: () =>
    new SockJS("https://app.example.com/ws"),

  reconnectDelay: 3000,

  // For session-based Spring Messaging, CONNECT typically needs
  // a native CSRF header. Fetch it from the HTTP endpoint on the same session.
  connectHeaders: {
    "X-CSRF-TOKEN": csrfToken
  },

  onConnect: () => {
    client.subscribe("/user/queue/order-results", message => {
      console.log("Result:", message.body);
    });
  },

  onStompError: frame => {
    console.error("STOMP ERROR:", frame.headers.message);
  }
});

client.activate();
~~~

`csrfToken` is a value **the app must fetch/issue**, not a variable auto-generated by SockJS. `webSocketFactory` determines how the SockJS transport opens; `connectHeaders` creates **STOMP native headers**, not arbitrary HTTP headers on every XHR/iframe request.

### 16.2. HTTP Endpoint Issuing Session Token

Example Spring MVC controller:

~~~java
import java.util.Map;

import org.springframework.http.CacheControl;
import org.springframework.http.ResponseEntity;
import org.springframework.security.web.csrf.CsrfToken;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestAttribute;
import org.springframework.web.bind.annotation.RestController;

@RestController
class CsrfTokenController {

    @GetMapping("/api/csrf")
    ResponseEntity<Map<String, String>> token(
        @RequestAttribute("_csrf") CsrfToken csrf
    ) {
        return ResponseEntity.ok()
            .cacheControl(CacheControl.noStore())
            .body(Map.of(
                "headerName", csrf.getHeaderName(),
                "token", csrf.getToken()
            ));
    }
}
~~~

The `/api/csrf` endpoint is **application-created** and must be protected per login policy; it does not exist automatically in Spring Boot. The frontend uses `fetch("/api/csrf", {credentials: "same-origin"})` in the same-origin public model and passes `headerName`/`token` into STOMP CONNECT.

When the session changes after login/logout, refresh the token and reconnect; never hold stale tokens indefinitely.

### 16.3. Observing Transports in the Browser

In DevTools → Network, look for:

- `GET /ws/info` to inspect SockJS discovery.
- `/ws/.../websocket` or Upgrade to identify native WebSocket.
- `/ws/.../xhr_streaming`, `/xhr_send`, `/xhr` to identify HTTP fallbacks.
- `/ws/iframe...html` documents if an iframe transport is actually used.
- Requests loading `sockjs.min.js` inside the iframe.
- STOMP `CONNECT`/`CONNECTED`/`ERROR` in tools showing frames/payloads matching the transport.

If the browser chooses only native WebSocket, that test **does not yet prove** iframe fallback can be embedded.

### 16.4. Forcing a Transport for Scoped Testing

The SockJS client supports options constraining transports depending on version, illustrated by:

~~~javascript
// Testing HTTP XHR fallback in supported environments:
const sock = new SockJS(
  "https://app.example.com/ws",
  null,
  { transports: ["xhr-polling"] }
);
~~~

This tests **XHR fallback**, not iframe transports. To test iframe-based transports, use a browser/runtime genuinely supporting that iframe transport and a matching SockJS version. Forcing an obsolete transport in modern Chrome may fail because the transport **is unsupported**, not because of XFO.

Never claim a passing XHR polling test proves iframe HTML framing works.

## 17. Security Testing for Same-Origin Iframes

### 17.1. Matrix Determining Framing Decisions

| Code | Parent Page | Iframe Response | Expectation |
| --- | --- | --- | --- |
| F1 | `https://app.example.com` | Iframe `https://app.example.com/ws/iframe...` + XFO SAMEORIGIN + CSP allowing same-origin | Framing allowed if browser/transport supports |
| F2 | `https://evil.example.net` | Same app iframe + XFO SAMEORIGIN | Blocked |
| F3 | `https://app.example.com` | Iframe `https://api.example.com/ws/iframe...` + XFO SAMEORIGIN | Blocked due to different origin |
| F4 | Same-origin | Iframe + XFO DENY | Blocked |
| F5 | Same-origin | Iframe + CSP frame-ancestors 'none' | Blocked |
| F6 | Same-origin | Iframe permits framing yet parent CSP has frame-src 'none' | Blocked by parent CSP |
| F7 | Same-origin | Framing allowed, script-src blocks library URL | Frame loads yet library may fail to run |
| F8 | Same-origin | Same-origin iframe yet library URL returns 404 or login redirect | Fallback fails due to library |
| F9 | Cross-origin | Parent CORS/ACAO open yet iframe has XFO SAMEORIGIN | Still blocked |
| F10 | Same-origin | Explicit allowed origins causes framework to disable iframe transport | No iframe transport available to test framing |

F1 is only **the framing prerequisite**; it does not guarantee STOMP CONNECT, authentication, and all fallback behaviors succeed. Older browsers/transports must be tested against a real supported environment matrix.

### 17.2. Clickjacking Regression Testing

When changing XFO/CSP for SockJS iframes, verify other pages:

| Resource | Desired Policy |
| --- | --- |
| Required SockJS iframe document | SAMEORIGIN or properly scoped CSP allowlist |
| Admin page `/admin` | Remains DENY / frame-ancestors 'none' if framing unneeded |
| Password change form | Still protected against framing/clickjacking |
| Payment or private data pages | Embedding not accidentally widened |
| JSON APIs not needing iframes | No framing relaxation just for SockJS |

A test proving iframes work while exposing the admin page to framing from unfamiliar sites is a **security failure**.

### 17.3. Testing Layers After Framing

Once the browser loads the iframe/transport, test:

1. HTTP session cookie is sent and backend resolves the right principal.
2. STOMP CONNECT has the right native CSRF token.
3. CONNECT missing/wrong token is rejected.
4. SEND targets only valid `/app/**` commands.
5. SUBSCRIBE cannot access another user's protected topics.
6. No other user's data is broadcast via the broker.
7. Session logout/revocation stops granting unintended access.
8. No tokens appear in URLs, logs, or iframe script console output.

**“The iframe renders” does not mean “Realtime is secured.”**

## 18. Spring Integration Testing: Headers, Transport, and STOMP

### 18.1. Test HTTP Headers Separately from STOMP

`MockMvc` can verify HTTP response headers for URLs managed by security chains. Skeleton example:

~~~java
// Pseudocode structuring HTTP header tests:
mockMvc.perform(get("/ws/info").with(user("alice")))
    .andExpect(status().isOk())
    .andExpect(header().string(
        "X-Frame-Options", "SAMEORIGIN"
    ));

// Verify admin / sensitive pages remain DENY:
mockMvc.perform(get("/admin").with(user("admin")))
    .andExpect(header().string(
        "X-Frame-Options", "DENY"
    ));
~~~

This is **not** a standalone executed test. It needs imports, test config, handler mappings, and real auth setup. The SockJS iframe HTML response itself should be checked **directly** if you need to confirm exact CSP/XFO headers on the iframe document. A GET `/ws/info` with XFO SAMEORIGIN does not prove the iframe document carries identical headers on every path.

### 18.2. Real Browser Testing for Frame Policies

With Playwright/Selenium or manual checks in product-supported browsers:

~~~text
Given:
  Frontend at https://app.example.com.
  SockJS endpoint on same public origin /ws.
  SockJS iframe transport supported/enabled in test environment.
  SockJS iframe response has XFO SAMEORIGIN.
  Iframe CSP has frame-ancestors 'self' and matching script-src.
  Frontend CSP allows frame-src 'self'.

When:
  Browser actually picks iframe fallback.
Then:
  Iframe document loads without XFO/CSP block.
  Library inside iframe returns 200 + valid type.
  SockJS transport is ready for STOMP CONNECT.
  Principal and CONNECT CSRF are verified properly.

Negative:
  Parent from untrusted origin.
Then:
  Iframe blocked by frame policy; no data leaks.
~~~

A modern headless browser may not support legacy iframe transports, so tests must specify an **environment that truly supports the transport**, rather than just adding `transports:["iframe-*"]` and assuming.

### 18.3. STOMP Integration Tests Are Still Required After Fallback

Use `WebSocketStompClient` against a real server to test STOMP CONNECT/SEND/SUBSCRIBE over native WebSocket. Yet `WebSocketStompClient` does not fully simulate browser iframe fallbacks and CSP restrictions.

For iframes, use a browser integration/harness supporting the transport. For HTTP/SockJS XHR, test HTTP transport requests, cookies, and CSRF rules. Combine multi-layer tests rather than taking one native CONNECTED result to mean all transports are safe.

### 18.4. Checking Fallbacks Through Proxies and Multiple Backend Nodes

If a reverse proxy load-balances traffic, check:

- SockJS requests of the same session route to matching state or share a session mechanism.
- HTTP paths preserve URL/method, Origin, and Cookies.
- CORS/XFO/CSP are not duplicated or overridden by the gateway.
- Sticky sessions if required, never letting random load-balancer routing destabilize sessions.
- Session/token repository shares the same context between HTTP API and WebSocket/SockJS.
- Protocol Upgrade works on the native route; HTTP fallbacks do not return 404.
- The library URL is available across all nodes/public routes.

## 19. Troubleshooting: From Frame Errors to STOMP Errors

| Symptom | Possible Cause | What to Check |
| --- | --- | --- |
| Native WebSocket works, legacy fallback fails | Iframe/XHR fallback unconfigured | Selected network transport and browser support |
| “X-Frame-Options DENY” | Default Spring Security header | Iframe HTML response; scoped SAMEORIGIN if needed |
| “SAMEORIGIN” yet iframe still blocked | Parent and iframe differ in scheme/host/port | Compare exact public origins |
| Changed ACAO yet iframe still blocked | CORS does not override XFO | XFO/CSP framing policies |
| CSP “frame-ancestors 'none'” | CSP on iframe response forbids embedding | Exact document response; narrow policy change |
| CSP “frame-src blocked” | Parent page CSP forbids iframe URL | Parent frame-src |
| Iframe loads yet fails to run | Wrong script URL or script-src blocks | setClientLibraryUrl, library response, script-src |
| CDN SockJS library blocked | CSP script-src allows `'self'` only | Host library under same public origin |
| Iframe URL 302s to login | HTTP auth/redirect on iframe path | Session cookie/path, SecurityFilterChain |
| /ws/info OK yet iframe transport absent | Framework version / allowed origins restriction | Transport configuration, browser support |
| Explicit allowedOrigins disables iframe | Spring SockJS restrictions | Check policy/version, consider same-origin route |
| XHR fallback reports CORS error | ACAO/ACAC/preflight/gateway | HTTP transport response, duplicate CORS |
| XHR POST /xhr_send returns 403 | HTTP CSRF or authentication | HTTP CSRF matcher, cookies |
| Iframe OK yet CONNECT gets ERROR | STOMP CONNECT CSRF/token/principal | Native CONNECT headers |
| HTTP 101 yet not CONNECTED | STOMP auth/CSRF issue | Frames, messaging logs |
| CONNECTED yet SEND denied | Message matcher/role | MESSAGE vs SUBSCRIBE rules |
| CONNECTED yet admin SUBSCRIBE denied | Subscription ACL | Role/destination |
| Receives another user's data | Wrong object/tenant ACL or outbound routing | Service, broker, subscriptions |
| Cookie missing on fallback | Cookie scope/third-party browser policy | Domain/Path/SameSite/Secure, public origin |
| Frame from localhost:3000 to localhost:8080 blocked | Different port means cross-origin | Proxy on same port or test exact policy |
| Browser mixed-content warning | HTTPS page calling HTTP iframe/transport | Use HTTPS/WSS public paths |
| Socket still gets data after logout | Missing lifecycle/revocation | Close/revalidate sessions and subscriptions |
| XFO SAMEORIGIN appears on /admin | Header-scoped chain too broad | SecurityFilterChain matcher ordering |
| Proxy adds CSP/XFO differing from Spring | Headers overridden/duplicated at gateway | Final response observed in browser |

### 19.1. Layered Diagnostic Workflow

~~~mermaid
flowchart TD
    A["SockJS connection failed"] --> B{"What is the actual transport?"}
    B -- "Native WebSocket" --> C["HTTP Upgrade, Origin, TLS, Cookie"]
    B -- "XHR fallback" --> D["HTTP CORS/CSRF, Cookie, proxy paths"]
    B -- "Legacy iframe" --> E{"Can iframe document load?"}
    E -- "No" --> F["XFO DENY/SAMEORIGIN, frame-ancestors, frame-src"]
    E -- "Yes" --> G{"Can SockJS library load/run?"}
    G -- "No" --> H["script-src, setClientLibraryUrl, 404/redirect"]
    G -- "Yes" --> I["Proceed to check HTTP transport and STOMP"]
    C --> I
    D --> I
    I --> J{"STOMP CONNECTED?"}
    J -- "No" --> K["CONNECT CSRF, Principal, token verifier"]
    J -- "Yes" --> L["SEND/SUBSCRIBE, object ACL, outbound routing"]
~~~

Never fix a framing error by disabling authentication; nor fix a STOMP CONNECT error by relaxing `X-Frame-Options` globally.

## 20. Architectural Decision: Better Security by Reducing Legacy Surface

### 20.1. When Serving Modern Browsers Only

If usage telemetry and browser support contracts confirm iframe transports are unnecessary:

- Prefer native WebSocket.
- When HTTP fallback is needed, enable only transports genuinely required and security-compatible.
- Keep strict default framing policies on HTML pages.
- Simplify public origins, CORS, and CSRF to eliminate corner cases.
- Collect telemetry on transport success/fallback rates before dropping a transport.

**Fewer transports** make security verification easier, yet base decisions on product requirements rather than blindly deleting SockJS if operational environments still rely on fallback.

### 20.2. When Older Browsers Must Be Supported

Use a public same-origin path via reverse proxy if possible. Scope XFO/CSP narrowly to the iframe document, host the library same-origin, preserve session authentication/CSRF, and test on browsers genuinely supporting legacy iframes.

Recognize that certain modern requirements (e.g., strict origin allowlists, CSP, blocking third-party cookies) may be **incompatible** with legacy iframes. When reconciliation is impossible, publish a clear browser support policy instead of turning off core protections.

### 20.3. Do Not Treat SockJS as a Security Solution

SockJS helps **connectivity**, and does not guarantee:

- Protection against CSRF or CSWSH.
- User authentication.
- SEND/SUBSCRIBE protection.
- Clickjacking defense.
- Valid CORS/CSP across every transport.
- Socket revocation upon session expiration.
- Multi-tenant isolation.
- Traffic and resource limits.

Each layer requires its own configuration and tests.

## 21. Comparing Servlet SockJS and Native WebFlux

### 21.1. Servlet + Spring STOMP/SockJS

This lesson's path is built on:

~~~text
Spring MVC/Servlet
  -> WebSocketMessageBrokerConfigurer
  -> StompEndpointRegistry.addEndpoint("/ws").withSockJS()
  -> SockJS transport selection
  -> HTTP security headers/cookies/CORS/CSRF on fallback
  -> STOMP CONNECT security
  -> SEND/SUBSCRIBE AuthorizationManager + service ACL
~~~

Legacy iframe XFO/CSP is primarily a **Servlet SockJS iframe HTML response + browser framing policy** concern.

### 21.2. WebFlux Native WebSocket

Native WebFlux provides `WebSocketHandler`/`WebSocketSession`, which is not equivalent to Servlet Spring `@EnableWebSocketMessageBroker`/`withSockJS()` and STOMP `CONNECT`.

HTTP handshake security example:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.web.server.ServerHttpSecurity;
import org.springframework.security.web.server.SecurityWebFilterChain;

@Configuration
class ReactiveHandshakeSecurity {

    @Bean
    SecurityWebFilterChain securityChain(ServerHttpSecurity http) {
        return http
            .authorizeExchange(auth -> auth
                .pathMatchers("/ws").authenticated()
                .anyExchange().denyAll())
            .build();
    }
}
~~~

If a WebFlux app **supplies its own** iframe-based fallback using another library, it still must control browser origin, XFO/CSP, session cookies, and protocol authorization. Never copy `StompEndpointRegistry.withSockJS()` directly into native WebFlux assuming Servlet-style transports and security interceptors exist.

### 21.3. Native WebFlux Message-Level Authorization

A native handler can retrieve the principal from the handshake:

~~~java
import java.security.Principal;

import reactor.core.publisher.Mono;
import org.springframework.security.access.AccessDeniedException;
import org.springframework.web.reactive.socket.WebSocketHandler;

interface RealtimeReactiveService {
    // Parse, validate, and authorize each message/object.
    Mono<Void> authorizeAndHandle(
        Principal principal,
        String payload
    );
}

class SecureReactiveWebSocketHandler {

    static WebSocketHandler create(RealtimeReactiveService service) {
        return session -> session.getHandshakeInfo()
            .getPrincipal()
            .switchIfEmpty(Mono.error(
                new AccessDeniedException("Unauthenticated")))
            .flatMap(principal ->
                session.receive()
                    .concatMap(frame ->
                        service.authorizeAndHandle(
                            principal, frame.getPayloadAsText()
                        ))
                    .then()
            );
    }
}
~~~

This is a skeleton missing handler mapping, outbound send/backpressure, rate limits, and origin guards. Native WebFlux does not include Servlet STOMP's `CsrfChannelInterceptor` when STOMP is not used.

## 22. Production Checklist

- [ ] Confirmed the product **genuinely needs** iframe fallback instead of native WebSocket/XHR only.
- [ ] Observed the active transport via Network tab rather than assuming from the name “SockJS.”
- [ ] Parent page and iframe HTML origins match strictly by scheme, host, and port.
- [ ] If using `SAMEORIGIN`, iframe HTML and parent page share the exact same public origin.
- [ ] Never use CORS `Access-Control-Allow-Origin` to try bypassing XFO.
- [ ] Never use `X-Frame-Options: ALLOW-FROM` as a modern cross-origin solution.
- [ ] Sensitive pages not needing framing retain XFO DENY or CSP frame-ancestors 'none'.
- [ ] XFO SAMEORIGIN applies only to the right SockJS scope without unintended widening.
- [ ] CSP on the **iframe response** has policy-compliant `frame-ancestors`.
- [ ] CSP on the **parent response** has `frame-src` allowing the right iframe origin.
- [ ] CSP `script-src` permits the SockJS client library served from a trusted origin.
- [ ] CSP `connect-src` allows exact required HTTP/WSS endpoints.
- [ ] `setClientLibraryUrl`, if used, points to a real asset of the right version and public path.
- [ ] SockJS `allowedOrigins`/patterns do not disable iframe transports the product must support.
- [ ] Never widen Origin to a wildcard to fix iframe or legacy browser issues.
- [ ] If using a same-origin proxy, verify forwarded headers, WebSocket Upgrade, path rewrites, and cookies.
- [ ] Session cookies have `Secure`, `HttpOnly`, `SameSite`/Domain/Path matching the public origin.
- [ ] Never infer authentication/allowlists from SockJS `/info`'s `cookie_needed`.
- [ ] HTTP CORS/CSRF on SockJS XHR fallback are kept distinct from STOMP CONNECT CSRF.
- [ ] Never disable all HTTP CSRF when only a SockJS transport POST returns 403.
- [ ] STOMP CONNECT enforces valid principal/CSRF per security policy.
- [ ] SEND/SUBSCRIBE use deny-by-default `AuthorizationManager<Message<?>>`.
- [ ] Private topics enforce object/tenant ACLs; server never broadcasts private data onto public topics.
- [ ] Logout/session expiry/role revocation have socket/subscription closing/revalidation mechanisms.
- [ ] Rate limits, connection quotas, frame size limits, idle timeouts, and log redaction are active.
- [ ] Iframe framing tested **with a browser supporting legacy transports**, not substituted by native WS tests.
- [ ] Negative tests prove iframes from unfamiliar origins are blocked and admin pages retain strict clickjacking policies.
- [ ] Native WebFlux is not confused with Spring Servlet SockJS/STOMP integration.

## 23. Applied Questions and Solutions

**Scenario 1 — DENY.** Native WebSocket works, yet an older browser reports the iframe is blocked by `X-Frame-Options: DENY`. Is the STOMP token wrong?

**Answer:** Not necessarily. The iframe transport was blocked **before STOMP CONNECT**. Inspect the iframe response, browser transport, and relax framing narrowly only if genuinely required.

**Scenario 2 — SAMEORIGIN Yet Still Fails.** Page `https://app.example.com` embeds iframe `https://api.example.com/ws/iframe.html` with XFO SAMEORIGIN. Is it allowed?

**Answer:** No. Different hosts mean cross-origin. CORS does not make them same-origin either. Consider a reverse proxy giving the iframe a same-origin public URL or drop iframe fallback.

**Scenario 3 — Same-Site.** `https://shop.example.com` and `https://api.example.com` are same-site. Does SAMEORIGIN permit embedding?

**Answer:** No. Same-site does not mean same-origin. XFO SAMEORIGIN checks scheme/host/port.

**Scenario 4 — Localhost.** Are `http://localhost:3000` and iframe `http://localhost:8080` same-origin?

**Answer:** No, because the ports differ. Proxy them onto the same public port in dev or test exact production policy.

**Scenario 5 — CORS Wildcard.** Backend adds `Access-Control-Allow-Origin: *` yet the iframe still hits DENY. Why?

**Answer:** CORS does not replace XFO; moreover wildcard CORS is invalid/unsafe with credentials. Check framing policy instead of opening CORS.

**Scenario 6 — CSP frame-ancestors.** XFO is already SAMEORIGIN, yet the iframe response still carries `frame-ancestors 'none'`. Does it work?

**Answer:** No. CSP forbids embedding. Policy must be adjusted narrowly on that exact iframe response within the trust boundary.

**Scenario 7 — Parent frame-src.** The iframe allows same-origin yet frontend CSP has `frame-src 'none'`. What needs fixing?

**Answer:** Parent CSP must permit the right iframe URL/origin; fixing the iframe response alone is not enough.

**Scenario 8 — Script-src.** The iframe loads yet the browser blocks the SockJS client from a CDN. Is XFO wrong?

**Answer:** No. That is `script-src`/library URL. Use `setClientLibraryUrl` pointing to an asset hosted under the right origin, version, and CSP.

**Scenario 9 — ClientLibraryUrl.** Does hosting the library same-origin with the API fix an iframe HTML that is cross-origin from the frontend?

**Answer:** No. XFO SAMEORIGIN depends on the **iframe document** origin vs. the parent; script URL does not change the iframe document's origin.

**Scenario 10 — Specific Allowed Origin.** `setAllowedOrigins("https://app.example.com")` was declared, yet legacy iframe transports are disabled. Why?

**Answer:** Spring SockJS restricts iframe transports when specific allowed origins are set because verifying Origin reliably on legacy iframes is limited. Check version/transport config and consider same-origin deployment instead of opening wildcards.

**Scenario 11 — XHR Works.** A forced `xhr-polling` test PASSES. Can we declare iframe fallback PASSES?

**Answer:** No. XHR fallback is not an iframe transport. Use a browser/harness supporting real iframes and check XFO/CSP/scripts.

**Scenario 12 — /info Advertises cookie_needed.** `/ws/info` returns `cookie_needed:true`. Does that mean the user is authenticated?

**Answer:** No. That is metadata SockJS uses when picking transports. Authentication still must occur via HTTP/Spring Security.

**Scenario 13 — POST CSRF.** XHR fallback `POST /ws/.../xhr_send` gets 403 before CONNECT. Did `CsrfChannelInterceptor` reject it?

**Answer:** Not necessarily; HTTP `CsrfFilter`, authentication, CORS, or a proxy can block transport POSTs. Separate HTTP checks from messaging checks.

**Scenario 14 — Disable HTTP CSRF.** A dev wants to disable HTTP CSRF project-wide so fallback works. Is this appropriate?

**Answer:** No. Consider only a very narrow exception for required transports, keep protecting business REST/form POST/PUTs, and preserve STOMP CONNECT CSRF.

**Scenario 15 — CONNECTED Yet Receives No Results.** Iframe works and STOMP is CONNECTED, yet `SUBSCRIBE /topic/orders/2002` is denied. Is it an iframe error?

**Answer:** No. That is subscription/object authorization. The frame transport worked fine, yet the user lacks permission for that order.

**Scenario 16 — Admin Page Framed.** After setting XFO SAMEORIGIN globally, the admin page can also be embedded in a same-origin iframe. What should be done?

**Answer:** Scope the policy strictly to SockJS iframe/transport paths, keep DENY or frame-ancestors 'none' for sensitive pages not needing embedding, and run regression tests.

**Scenario 17 — Proxy Rewrites Host.** Public frontend and iframe share `app.example.com`, yet the backend generates URLs containing `internal-spring:8080`. What to investigate?

**Answer:** Check public URL mapping, forwarded headers from trusted proxies only, SockJS paths, cookie scope, and library URL. Browsers evaluate the public origin of fetched resources, not internal hosts.

**Scenario 18 — Older Browsers and Modern CSP.** A team uses CSP `frame-ancestors` to let another origin embed the iframe, expecting all very old browsers to support it. Is that reliable?

**Answer:** No. Legacy browsers may not support modern CSP; furthermore XFO and SockJS allowed-origin restrictions still apply. Same-origin proxying or adjusting browser support is worth considering.

**Scenario 19 — Native WebFlux.** Does an app using only WebFlux `WebSocketHandler` automatically get SockJS iframe transports from `@EnableWebSocketSecurity`?

**Answer:** No. Native WebFlux is not Spring Servlet SockJS/STOMP. If the app implements its own fallback, protect framing/cookies/Origin and the message protocol per the actual stack.

**Scenario 20 — Data Leak Risk.** Iframes work and SEND/SUBSCRIBE are tightly checked, yet the server broadcasts private orders to `/topic/public`. Is it safe?

**Answer:** No. Outbound routing and business ACLs must still ensure data reaches the right user/tenant; SockJS/XFO does not fix that bug.

---

**Remember:** **SockJS iframe fallback is a transport compatibility need, not a reason to drop clickjacking defenses.** With `X-Frame-Options: SAMEORIGIN`, **the parent page and the iframe document must truly share the same origin (scheme, host, port)**; same-site, valid CORS, or matching DNS root are insufficient. When forced to support legacy iframes, prefer a **public same-origin reverse proxy**, relax XFO/CSP only on required responses, host the SockJS iframe library same-origin, and verify Spring allowed-origin/transport restrictions. When iframes are unneeded, keep DENY on sensitive content and prefer modern transports. Always separate **iframe/CSP, HTTP CORS/CSRF, STOMP CONNECT CSRF, SEND/SUBSCRIBE authorization, and object/tenant ACLs**, because fixing one layer does not protect the others.
