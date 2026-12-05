# Roles of the Server, Browser, and Intermediate Infrastructure

> **Chapter:** Protection Map  
> **Module:** `SPRING_SECURITY_HTTP_PROTECTION` — applying HTTP and browser defense layers in Spring Security: CSRF, CORS, security headers, Content Security Policy (CSP), HSTS, HTTP firewall, and session protection; implementing for Servlet and Reactive (WebFlux), testing web-attack scenarios, and diagnosing security failures in real systems.

## 1. Why Look at All Three Sides of a Request?

Consider an account management application with a UI at `https://app.example.com`, an API at `https://api.example.com`, and a reverse proxy in front of the API. The user is logged in, the browser stores a session cookie, and Spring Security authenticates and checks permissions on requests.

At this point, changing an email address involves **at least three parties**:

1. **The browser**: decides when to send cookies; issues CORS preflights when needed; allows JavaScript to read responses only according to the same-origin policy and CORS; enforces CSP, HSTS, iframe rules, and caching.
2. **The application server**: authenticates sessions, checks permissions, validates CSRF tokens, applies the HTTP firewall, executes business logic, and returns responses and intentional security headers.
3. **Intermediate infrastructure**: terminates TLS, forwards methods/hosts/paths, may redirect HTTP to HTTPS, handles `Forwarded`/`X-Forwarded-*`, caches responses, applies rate limits, and sometimes injects CORS or security headers itself.

**No single party can replace all the others.** CORS is a browser policy announced by the server; it does not act as an "API firewall" for every client. HSTS is sent by the server, yet primarily enforced by the browser. A reverse proxy can secure transport, yet cannot know on its own whether a user is allowed to edit someone else's account. Spring Security can validate CSRF tokens, yet cannot fix HTML vulnerable to XSS by itself.

### Learning Objectives

After this lesson, learners will be able to:

- Identify which party **decides** and which party **enforces** each mechanism across CSRF, CORS, CSP, HSTS, HTTP firewall, and session management.
- Trace request/response flows across the browser, TLS proxy, and Spring Security, pointing out trust boundaries at each hop.
- Distinguish *same-origin* from *same-site* and explain their impact on fetch, cookies, CORS, and CSRF.
- Configure and test representative flows in **Servlet** and **WebFlux**, accounting for reverse proxies.
- Diagnose `400`, `401`, `403`, preflight errors, redirect loops, missing HSTS, CSP violations, unsent cookies, and sensitive data caching.

## 2. Overall Map: Where Does a Request Travel?

```mermaid
flowchart LR
    B["Browser: origin, cookies, CSP, HSTS"] -->|"HTTPS request"| E["TLS terminator / reverse proxy"]
    E -->|"Internal HTTP(S) + forwarded metadata"| F["HTTP firewall / request filters"]
    F --> S["Spring Security: CSRF, authn, authz"]
    S --> A["Controller / Reactive handler"]
    A --> D[("Data and business logic")]
    D --> A
    A --> S
    S -->|"Security headers and response"| E
    E -->|"Final HTTP response"| B
    O["External origin website"] -. "Initiates request via browser" .-> B
    E -. "Cache, redirects, path rewrite" .-> E
```

This is a **responsibility diagram**, not a fixed execution order of every filter. In practice, Spring Security orders filters according to the stack and configuration. Some policies, such as HSTS, take effect on **subsequent** visits once the browser has remembered the policy.

| Question | Primary Responsible Party | What to Verify |
| --- | --- | --- |
| Who is the user? | Spring Security / identity provider | Valid credentials, principal, session or token |
| What is the user allowed to do? | Spring Security and business logic | Authorities, roles, object/tenant permissions |
| Did a cookie-based POST genuinely pass CSRF? | Spring Security; frontend supplies token | Valid token, session/token lifecycle, HTTP method |
| Can a script from an external origin read the response? | **Browser** based on server-provided CORS headers | `Origin`, allow-origin, credentials, preflight |
| Which scripts or iframes may run or embed? | **Browser** per CSP/frame policy | `Content-Security-Policy`, `X-Frame-Options` |
| Does the browser enforce HTTPS for the host? | **Browser** per HSTS received over HTTPS | HSTS on valid HTTPS responses, all subdomains |
| Are unusual URLs/methods accepted? | HTTP parser, gateway, Spring Security HTTP firewall | Canonicalization, encoding, matcher alignment |
| How are cookies/sessions created, sent, and revoked? | Server/session store and browser together | `Set-Cookie`, `SameSite`, `Secure`, timeout, logout |
| Were requests/responses altered in transit? | TLS, proxy, network/edge | TLS termination, forwarding, header rewriting, caching |

**Distinguish three verbs:** the server **announces** a policy, the browser **enforces** the browser-facing parts, and the proxy can **forward or alter** the traffic carrying that policy.

## 3. The Browser: Not Just an HTTP Client

A modern browser enforces built-in protections that `curl`, mobile apps, or server-to-server API callers do not automatically apply.

### 3.1. Origin and the Same-Origin Policy

**Origin = scheme + host + port**. The following addresses relate as shown:

| Address A | Address B | Relationship |
| --- | --- | --- |
| `https://app.example.com` | `https://app.example.com` | Same origin |
| `https://app.example.com` | `https://api.example.com` | Cross-origin, potentially same-site |
| `https://app.example.com` | `http://app.example.com` | Cross-origin; typically cross-site under schemeful same-site |
| `https://api.example.com` | `https://api.example.com:8443` | Cross-origin due to port |

The **same-origin policy** restricts scripts from one origin from reading sensitive data from another origin. CORS is a mechanism for a server to grant **selective cross-origin read access** in the browser.

**Site** is a different concept from origin. Cookie `SameSite` typically evaluates scheme and *registrable domain*; therefore `app.example.com` and `api.example.com` can be **same-site** despite being **cross-origin**. Do not use these two terms interchangeably.

### 3.2. Browsers Auto-Send Cookies According to Their Own Rules

A browser can attach cookies to requests even when JavaScript cannot read the cookie contents. Sending depends on:

- Host/domain, path, expiration, and scheme.
- `Secure`, `SameSite`, and top-level vs. cross-site context.
- `credentials` on `fetch()` or XHR when initiated by JavaScript.
- Browser third-party cookie policies, private browsing modes, and embedded contexts.

Example:

```javascript
// app.example.com calls a cross-origin API with the session cookie.
fetch("https://api.example.com/profile", {
  method: "GET",
  credentials: "include"
});
```

`credentials: "include"` allows the browser to send matching credentials and handle cookie-bearing responses in a cross-origin context. It **does not override** `SameSite`, `Secure`, or third-party cookie blocking. At the same time, the API must return CORS headers allowing the specific origin if JavaScript is to read the response.

### 3.3. Being Allowed to Send a Request Does Not Mean Being Allowed to Read the Response

A site at `https://untrusted.example.net` can trigger certain cross-origin requests, such as navigations or HTML form submissions. The browser may send the request under current rules, yet block JavaScript from reading the response without CORS permission.

This leads to two **separate** questions:

- **Does the request reach the server and cause side effects?** Answered by authentication, authorization, CSRF, and business logic.
- **Can JavaScript from another origin read the response?** Enforced by the browser's same-origin policy/CORS.

A common mistake is thinking "we blocked CORS, so external forms cannot change data." CORS provides no such guarantee.

### 3.4. The Browser Enforces Headers, It Does Not Pick App-Specific Policies

For `Content-Security-Policy`, `X-Frame-Options`, `Strict-Transport-Security`, `Referrer-Policy`, and `X-Content-Type-Options`, the browser reads responses and applies the corresponding constraints. The server/proxy must emit the right headers, while the **actual protective effect** is verified in the browser.

If a page passes through a CDN or proxy that overwrites headers, the browser sees only the **final response**, not the "intent" of your Spring Security configuration.

## 4. The Server: Making Access Decisions and Protecting Requests

Spring Security runs on the server (Servlet filter chain or Reactive web filter chain), enforcing rules that **must hold for every client**, including non-browser clients.

### 4.1. Authentication, Authorization, and Business Checks

A server must never assume that hiding a "Delete account" button in the browser stops a user from calling the delete API. A user can craft requests directly or use another HTTP client.

Example:

```http
DELETE /api/users/42 HTTP/1.1
Host: api.example.com
Cookie: JSESSIONID=<opaque-session-id>
X-CSRF-TOKEN: <valid-token>
```

Even with a valid cookie and matching CSRF token, the server must still verify **whether the principal is authorized to delete account #42**. Authentication and CSRF never replace object permissions.

- **Route/method authorization**: blocks entire endpoint groups or actions lacking privileges.
- **Object-level authorization**: checks owner, tenant, ACL, or business states.
- **Validation**: validates input values; blocks mass assignment and invalid transitions.
- **Auditing**: records subject, object, action, and outcome; avoids logging sensitive credentials.

### 4.2. CSRF Is a Server-Side Check

For requests using session cookies, the browser may auto-attach cookies to forged requests. Spring Security validates a **CSRF token** on protected methods; legitimate forms or JavaScript must submit the token per the app's flow.

The browser cannot guarantee by itself that a cookie-bearing POST reflects genuine user intent. `SameSite` helps reduce some CSRF vectors but does not replace CSRF tokens everywhere.

### 4.3. HTTP Firewall Inspects Request Representations

A URL with encoded paths, unusual characters, or semicolons may be parsed differently by a proxy, container, and request matcher. Spring Security provides layers to reject many suspicious request representations:

- **Servlet:** `HttpFirewall`, typically `StrictHttpFirewall`.
- **Reactive:** `ServerWebExchangeFirewall`, typically `StrictServerWebExchangeFirewall`.

The firewall helps keep inspected requests consistent. It does not identify a resource's tenant/owner and does not replace business authorization.

### 4.4. The Server Produces Response Headers and Session State

In a typical Spring Security setup, the framework may add several default security response headers. **CSP is a policy each application must design and configure explicitly**; HSTS depends on HTTPS and version/configuration. The server also manages login, logout, session timeouts, and token lifecycles.

Never assume every response passes through your app's security filter chain; error responses returned directly by a gateway may lack headers that your backend normally attaches.

## 5. Intermediate Infrastructure: Forwarding, Securing Transport, and Potentially Breaking Policies

"Intermediate infrastructure" can include DNS, CDNs, WAFs, reverse proxies, API gateways, ingress controllers, load balancers, service meshes, edge caches, and TLS terminators.

Not every component exists in every deployment. Map the actual hops instead of assuming a textbook topology.

### 5.1. TLS Termination and HTTPS

A common deployment path:

```mermaid
flowchart LR
    B["Browser"] -->|"HTTPS (Internet)"| E["Edge / Proxy (TLS termination)"]
    E -->|"Internal HTTP or HTTPS"| A["Spring Boot"]
    A -->|"Response"| E
    E -->|"HTTPS response"| B
```

If the backend receives plain HTTP from a proxy after TLS termination, the application may think the request arrived over HTTP unless configured to recognize the external scheme. Consequences can include:

- Incorrect HTTPS redirects, redirect loops, or broken OAuth2 callbacks.
- Omitting HSTS at the application layer when it only emits HSTS for requests recognized as HTTPS.
- `Secure` cookies or generated absolute URLs using the wrong scheme.
- Misbehaving `Host`/scheme authorization rules or CORS origin checks.

The fix is configuring **trusted reverse proxies** and stack-appropriate forwarded header handling, while ensuring those headers come only from trusted proxies. If an app blindly trusts `X-Forwarded-Proto` from any client, an attacker can **spoof the scheme**.

Whether the internal **proxy → application** hop uses HTTPS/mTLS depends on architecture and risk requirements; HTTPS from browser to edge **does not automatically secure** an internal plain-HTTP hop over an untrusted network.

### 5.2. Path Rewriting and HTTP Firewall

If a gateway rewrites `/service/api/documents/42` to `/api/documents/42`, check which representation gateway rules and Spring Security rules evaluate.

A path containing `%2F`, `;`, `//`, or unusual encoding may be rejected by one layer, normalized by another, and routed by a third. **Consistent URL interpretation** is a prerequisite for authorization matchers to work as intended.

Never relax `StrictHttpFirewall` solely to silence an HTTP `400` without first checking whether the request is legitimate, whether a safer URL form exists, and whether relaxing it introduces matcher mismatches.

### 5.3. Proxies Can Add, Strip, or Merge Response Headers

If the backend adds CSP while a CDN overwrites it with another CSP, the browser gets an unintended policy. If a proxy adds CORS headers while Spring Security also adds CORS headers, the response may end up with duplicate `Access-Control-Allow-Origin` headers, breaking browser requests.

Decide clearly **which layer owns each policy** per route type. You may place CORS or HSTS at the edge or in the application; what matters is that the final response is accurate and consistent—including error pages, redirects, preflights, and CDN cache hits.

### 5.4. Caching at CDNs and Reverse Proxies

Proxy caches do not inherently know "this response belongs exclusively to Alice." If `GET /api/profile` is cached publicly and served to Bob, backend authorization may have been completely right **on the first request**, yet data still leaks through a downstream layer.

For private user data, apply appropriate `Cache-Control` policies—often `no-store` for highly sensitive data or `private` by design—and verify whether your CDN honors headers and cache keys. `Vary: Origin` helps with multi-origin CORS, but **never makes a personal-data response safe for public caching**.

## 6. CSRF: The Browser Auto-Sends Credentials; the Server Must Verify Request Intent

Suppose a user logs into `api.example.com` with a session cookie. Another site tries to make the browser submit an email-change form:

```html
<form action="https://api.example.com/profile/email" method="post">
  <input name="email" value="someone@example.net">
  <button type="submit">Submit</button>
</form>
```

Depending on cookie policy and context, the browser may send the session cookie. The server will receive a request with valid credentials **if the cookie is attached**. Without server-side CSRF verification, the operation may execute against the user's intent.

### 6.1. Who Does What?

```mermaid
sequenceDiagram
    participant U as User / Browser
    participant F as Legitimate Frontend
    participant P as Reverse Proxy
    participant S as Spring Security
    participant E as Malicious Site
    U->>F: Open UI
    F->>P: Request page/form/token
    P->>S: Forward request
    S-->>U: Mechanism issuing CSRF token to UI
    F->>P: POST + cookie + CSRF token
    P->>S: Forward headers/body
    S-->>F: Passes CSRF if token valid; still checks permissions
    E-->>U: Causes browser to fire another POST
    U->>P: POST + cookie if policy permits, missing CSRF token
    P->>S: Forward request
    S-->>U: Rejected if request is within CSRF protection scope
```

- **Frontend/browser:** obtains and sends the token when required and enforces cookie policies; the browser does not invent valid Spring Security tokens on its own.
- **Spring Security:** manages/validates tokens and rejects CSRF-protected requests when tokens are missing or invalid.
- **Proxy:** must not drop token headers/parameters or rewrite methods/paths incorrectly; if enforcing CSRF at the edge, maintain a single coherent design rather than conflicting layers.

### 6.2. When Can CSRF Exemption Be Considered?

An API that **genuinely only accepts** bearer tokens explicitly set by the client in the `Authorization` header faces a different CSRF risk than a cookie/session app. You may exempt CSRF for that scope after verifying **no cookie authentication or auto-attached credential paths exist**. Calling an app "REST", using JWTs, or setting `STATELESS` does not prove this condition on its own.

A valid CSRF token also does not prove the user is authorized for specific data. Combine it with authentication and authorization.

## 7. CORS: Server Announces, Browser Enforces, Proxy Keeps Consistent

CORS causes the most confusion when multiple layers participate.

### 7.1. Where Does a Preflight Travel?

Frontend `https://app.example.com` wants to send a `PUT` with custom headers to `https://api.example.com`. Before the actual request, the browser may send:

```http
OPTIONS /api/profile HTTP/1.1
Host: api.example.com
Origin: https://app.example.com
Access-Control-Request-Method: PUT
Access-Control-Request-Headers: content-type,x-csrf-token
```

The server—or edge delegated CORS ownership—responds, for example:

```http
HTTP/1.1 204 No Content
Access-Control-Allow-Origin: https://app.example.com
Access-Control-Allow-Methods: GET,POST,PUT
Access-Control-Allow-Headers: content-type,x-csrf-token
Access-Control-Allow-Credentials: true
Vary: Origin
```

The browser evaluates the preflight response before permitting the actual request to proceed if the policy allows it.

**Preflight requests do not carry session cookies like regular requests.** If an authentication filter blocks `OPTIONS` for lacking a session before CORS runs, the browser reports a CORS error. Spring Security configuration must ensure CORS runs **before authentication steps that might reject preflights**.

### 7.2. CORS Does Not Make a Request Authorized

Suppose the server allows origin `https://app.example.com`. A script from that origin is permitted by the browser to read matching CORS responses, yet the server must still:

- Authenticate the cookie/JWT.
- Verify roles/scopes and object-level permissions.
- Validate CSRF on cookie-based state changes.
- Restrict returned data to the principal.

CORS does not block `curl`, Java programs, or mobile clients from calling endpoints. Those clients do not enforce browser same-origin policy.

### 7.3. Common Conflicts

| Symptom | Likely Source | What to Inspect |
| --- | --- | --- |
| Preflight `OPTIONS` returns `401` | Authentication ran before CORS | CORS integration and chain matchers |
| Browser reports missing `Access-Control-Allow-Origin` | Gateway-generated error lacks header, or origin disallowed | Final response and allowlist |
| Two `Access-Control-Allow-Origin` values | Both proxy and app add the header | CORS policy ownership |
| Credentials enabled alongside `*` | Invalid CORS policy for credentialed responses | Explicit origins and `allowCredentials` |
| CORS passes but cookies aren't sent | `fetch credentials`, `SameSite`, `Secure`, browser policy | Browser Network/Cookies and site/origin rules |
| GET works but PUT is blocked | Method/header disallowed in preflight | `Access-Control-Allow-Methods/Headers` |
| CDN serves response for wrong origin | Cache key/`Vary` mismatch | `Vary: Origin` and cache configuration |

**When is CORS unnecessary?** If the UI and API share the same origin and no cross-origin access is needed, do not create an allowlist just to "turn on extra security." CORS grants read permission; it is not a deny-by-default firewall for your entire API.

## 8. CSP, Clickjacking, MIME Sniffing, and Caching: Protection When Responses Reach the Browser

These layers highlight the division of duties especially well: **the server/edge emits headers, and the browser enforces them**.

| Policy | Configured / Sent By | Enforced By | Goal |
| --- | --- | --- | --- |
| `Content-Security-Policy` | Spring Security or edge | Browser | Restrict scripts/resources/frames/forms |
| `X-Frame-Options` | Server/edge | Browser | Mitigate iframe-based clickjacking |
| CSP `frame-ancestors` | Server/edge | Browser | Restrict who may embed the page |
| `X-Content-Type-Options: nosniff` | Server/edge | Browser | Prevent MIME sniffing on certain resources |
| `Referrer-Policy` | Server/edge | Browser | Limit URL data sent in `Referer` |
| `Cache-Control` | Server/edge | Browser and intermediate caches | Control response storage/reuse |

### 8.1. CSP Limits XSS Impact

Example starter policy for a page loading assets from the same origin:

```http
Content-Security-Policy: default-src 'self'; script-src 'self'; object-src 'none'; base-uri 'self'; frame-ancestors 'none'; form-action 'self'
```

The server sends the policy, while the browser decides which scripts/frames are blocked. **CSP does not replace output encoding or sanitization**: if untrusted data is injected into HTML/scripts, the XSS bug must be fixed in the application. CSP reduces execution surface, yet scripts running validly within the origin can still abuse session privileges.

If the frontend needs inline scripts, use proper nonces/hashes; never open `'unsafe-inline'` just to clear warnings. You can monitor violations using `Content-Security-Policy-Report-Only` before turning on blocking; report-only does not stop execution.

### 8.2. Clickjacking via Iframes

A malicious website can embed a money-transfer screen, overlay UI elements, and trick users into clicking. `X-Frame-Options` and CSP `frame-ancestors` let the browser decide who may embed the page. Distinguish `frame-ancestors` (who may embed **this page**) from `frame-src` (which sources **this page** may embed).

Systems requiring partner iframes must maintain an explicit allowlist; relaxing iframe policies never grants partners permission to call APIs or view confidential data.

### 8.3. Caching Sensitive Data

`Cache-Control: no-store` suits many responses holding highly sensitive data. Fingerprinted assets can safely use long-term caching. Private responses must be configured consistently across both backend and CDN, especially when cache keys do not vary by principal/cookie.

Browser caches, proxy caches, and CDN caches can all retain content. **Seeing no error in Spring Security** does not mean a cache will not replay data to another user.

## 9. HSTS: Server Only Requests It; Browser Remembers and Enforces

`Strict-Transport-Security` tells the browser to prefer HTTPS for a host after the browser **receives the header over a valid HTTPS connection**.

```http
Strict-Transport-Security: max-age=31536000
```

If you include `includeSubDomains`, the policy applies to subdomains that might not be HTTPS-ready yet. `preload` carries separate operational commitments and criteria. Never enable those options without inventorying all affected hosts.

### 9.1. HSTS Is Not Just a Simple HTTP Redirect

- **HTTP → HTTPS redirect** is performed by the server/proxy for an HTTP request that already reached the server; the initial request can still traverse plain HTTP before receiving the redirect.
- **Remembered HSTS** makes the browser automatically upgrade subsequent requests to HTTPS before sending them.
- **HSTS preload** can help close the first-visit gap if the host is added to browser preload lists, subject to strict criteria and operational planning.

HSTS does not replace certificates, TLS tuning, redirects, or proxy controls. HSTS sent over plain HTTP is not trusted by browsers the way HSTS over valid HTTPS is.

### 9.2. TLS Termination Scenarios

If TLS terminates at a load balancer and the backend speaks HTTP, the backend might not recognize external HTTPS. A deployment can choose to let the **edge emit HSTS**, or configure trusted proxy scheme detection so the app emits it accurately. Avoid emitting conflicting duplicate HSTS headers.

Inspect the **final HTTPS response** in the browser, including edge redirects and error pages. When hosting staging under a subdomain shared with production, be especially cautious with HSTS `includeSubDomains`.

## 10. HTTP Firewall and Proxies: Consistent Request Representation Is a Prerequisite for Authorization

Suppose:

- The gateway evaluates the initial path under one rule.
- The Servlet container or Reactive server decodes paths under another rule.
- The Spring Security matcher sees one representation.
- The handler/service acts on a normalized representation.

Then an unusual path can slip past an unintended policy. Representations to test include encoded slashes `%2F`, semicolons, backslashes, double slashes, and disallowed HTTP methods.

| Component | Role | Risk When Misaligned |
| --- | --- | --- |
| Edge/WAF | Parses, normalizes, rewrites, routes HTTP requests | Routes to app differently than expected by policy checks |
| HTTP parser/container | Interprets path, query, method, encoding | Produces URL form differing from security matchers |
| Spring Security HTTP firewall | Rejects many invalid/suspicious requests | Over-relaxing reopens potential bypass representations |
| Authorization matcher | Evaluates route/function rules by path and method | Policy may apply to the wrong endpoint |
| Service | Verifies real resource/tenant/ACL | Missing checks leak data even when route matchers work |

In Servlet, use `StrictHttpFirewall` when integrating `FilterChainProxy`. In WebFlux, use the corresponding `StrictServerWebExchangeFirewall`. If a real app needs matrix variables or special URLs, confirm the requirement and test end-to-end before changing firewall rules.

Firewall rejections may produce HTTP `400` or whatever status a configured error handler returns; authentication typically yields `401` or a login redirect, while authorization/CSRF yields `403`. **Status codes are only an opening signal**, not conclusive proof of where a failure occurred.

## 11. Sessions: Responsibility Boundaries Across Browser, Server, and Proxy

A login session is protected by several coordinated mechanisms:

```mermaid
sequenceDiagram
    participant B as Browser
    participant E as HTTPS Proxy
    participant S as Spring Security + Session Store
    B->>E: POST /login + credentials
    E->>S: Forwarded request
    S->>S: Authenticate and establish session
    S-->>E: Set-Cookie session + security headers
    E-->>B: HTTPS response
    Note over B: Store cookie per Domain/Path/Secure/HttpOnly/SameSite
    B->>E: GET /api/me + Cookie if browser permits
    E->>S: Forward Cookie
    S->>S: Look up session, authenticate, authorize
    S-->>B: Permitted data + response headers
    B->>E: POST /logout + cookie + valid CSRF token
    E->>S: Forward
    S->>S: Invalidate session as configured
    S-->>B: Response and cookie clearing when configured
```

**Cookies live in the browser; session state typically lives on the server/session store.** The cookie carries an ID or credential token; the server must verify that value remains valid. A browser can delete a cookie, yet ensuring a session is truly invalidated must be handled properly on the server.

### 11.1. Cookie Attributes and Their Limits

```http
Set-Cookie: JSESSIONID=<opaque-id>; Path=/; Secure; HttpOnly; SameSite=Lax
```

This example illustrates the attributes, not a claim that Spring Security or the servlet container sets them identically by default.

- `Secure` restricts cookie transmission to HTTPS connections per browser rules; proxies must enforce external HTTPS properly.
- `HttpOnly` prevents scripts from reading the cookie, yet XSS running in a trusted origin can still fire requests using that cookie.
- `SameSite=Strict/Lax/None` controls cookie sending in site contexts. In modern browsers, `SameSite=None` requires `Secure`; third-party cookie restrictions may impose further limits.
- `Domain`/`Path` scope where cookies are sent; keep scopes minimal.
- `Max-Age`/`Expires` and server session timeouts must align with the app's lifecycle.

### 11.2. Session Fixation, Logout, and Login

If an attacker knows a session ID before the victim logs in, the system needs **session fixation** protection—typically rotating the session ID after authentication. Spring Security Servlet supports this (commonly `changeSessionId` on modern containers); verify it when customizing login, SSO, or external session stores.

Logout must invalidate the session/credential for the active mechanism. With standalone bearer tokens, browser logout does not automatically invalidate an unexpired token unless your architecture implements revocation or suitable lifetimes.

### 11.3. Which Stack Issues the Cookie?

- **Servlet**: cookies may be emitted by the servlet container or Spring Session; configure attributes where `Set-Cookie` is generated.
- **Reactive**: `WebSession` and related components manage sessions/cookies; APIs differ from Servlet.
- **Edge**: gateways sometimes emit their own cookies for sticky sessions or identity. Distinguish edge cookies from app auth cookies; avoid unexpected `Set-Cookie` rewrites or policy overrides.

## 12. Servlet: A Spring Security Setup with a Cross-Origin Frontend

The example below uses **Spring MVC/Servlet** with form login and a session cookie. The frontend is at `https://app.example.com`, and the API is at `https://api.example.com`. The app enforces CSRF on state-changing actions, handles CORS for allowed origins, and sets a CSP.

```java
@Configuration
@EnableWebSecurity
class ServletProtectionConfig {

    @Bean
    SecurityFilterChain securityFilterChain(HttpSecurity http)
            throws Exception {
        return http
            .cors(Customizer.withDefaults())
            .csrf(Customizer.withDefaults())
            .headers(headers -> headers
                .contentSecurityPolicy(csp -> csp.policyDirectives(
                    "default-src 'self'; script-src 'self'; " +
                    "object-src 'none'; base-uri 'self'; frame-ancestors 'none'"
                ))
            )
            .authorizeHttpRequests(auth -> auth
                .requestMatchers("/login", "/assets/**", "/error").permitAll()
                .requestMatchers(HttpMethod.GET, "/api/profile")
                    .authenticated()
                .requestMatchers(HttpMethod.POST, "/api/profile/email")
                    .authenticated()
                .anyRequest().denyAll()
            )
            .formLogin(Customizer.withDefaults())
            .build();
    }

    @Bean
    UrlBasedCorsConfigurationSource corsConfigurationSource() {
        CorsConfiguration cors = new CorsConfiguration();
        cors.setAllowedOrigins(List.of("https://app.example.com"));
        cors.setAllowedMethods(List.of("GET", "POST", "PUT"));
        cors.setAllowedHeaders(List.of(
            "Content-Type", "X-CSRF-TOKEN", "X-XSRF-TOKEN"
        ));
        cors.setAllowCredentials(true);

        UrlBasedCorsConfigurationSource source =
            new UrlBasedCorsConfigurationSource();
        source.registerCorsConfiguration("/api/**", cors);
        return source;
    }
}
```

In Servlet, import `org.springframework.web.cors.UrlBasedCorsConfigurationSource`. This is an **illustrative skeleton** using the lambda DSL; it omits imports, user stores, how the frontend obtains/sends CSRF tokens, object-level authorization, and cookie emission settings. Because the frontend is cross-origin, `fetch()` needs compatible credentials settings and the browser must accept cookies under real same-site/cross-site rules.

Responsibility breakdown:

- `cors(withDefaults())` and `corsConfigurationSource()` cause Spring Security to return matching CORS headers for API requests hitting this chain.
- `csrf(withDefaults())` keeps token validation on POSTs. Integrate token handling into the frontend; **do not** disable CSRF just because the frontend is cross-origin.
- `authorizeHttpRequests` checks route authentication; the service still verifies the user's real permissions on the profile.
- `contentSecurityPolicy` is a sample policy; if the frontend is served from a separate host, place CSP on the **frontend's HTML response** (from the HTML-serving host)—do not expect CSP headers on a JSON API to govern scripts on the frontend HTML page.
- CORS applies to `/api/**`, so if form login or a token endpoint is called cross-origin, design those routes explicitly as well; never assume all login flows work automatically.

### 12.1. Does the Server Need to Know the External Scheme?

If the backend sees plain HTTP behind TLS termination, you may need `Forwarded`/`X-Forwarded-*` handling—such as Spring Boot's forward-headers configuration or Servlet's `ForwardedHeaderFilter` **once the proxy strips client-supplied values and forwards only trusted metadata**.

Never blindly trust forwarded headers if the app is reachable directly from the Internet or if the proxy fails to sanitize incoming header values.

## 13. Reactive WebFlux: Equivalent Mechanisms, Different APIs

WebFlux uses `ServerHttpSecurity` and `SecurityWebFilterChain` instead of `HttpSecurity` and `SecurityFilterChain`. Applying CORS, CSRF, and headers follows the **same security principles**, while the filter types, context, and session model differ.

Example **WebFlux form login/session**, which still **requires CSRF** on state-changing operations:

```java
@Configuration
@EnableWebFluxSecurity
class ReactiveProtectionConfig {

    @Bean
    SecurityWebFilterChain securityWebFilterChain(ServerHttpSecurity http) {
        return http
            .cors(cors -> cors.configurationSource(reactiveCorsSource()))
            .csrf(Customizer.withDefaults())
            .headers(headers -> headers
                .contentSecurityPolicy(csp -> csp.policyDirectives(
                    "default-src 'self'; script-src 'self'; " +
                    "object-src 'none'; base-uri 'self'; frame-ancestors 'none'"
                ))
            )
            .authorizeExchange(auth -> auth
                .pathMatchers("/login", "/assets/**", "/error").permitAll()
                .pathMatchers("/api/profile/**").authenticated()
                .anyExchange().denyAll()
            )
            .formLogin(Customizer.withDefaults())
            .build();
    }

    @Bean
    org.springframework.web.cors.reactive.CorsConfigurationSource
            reactiveCorsSource() {
        CorsConfiguration cors = new CorsConfiguration();
        cors.setAllowedOrigins(List.of("https://app.example.com"));
        cors.setAllowedMethods(List.of("GET", "POST", "PUT"));
        cors.setAllowedHeaders(List.of(
            "Content-Type", "X-CSRF-TOKEN", "X-XSRF-TOKEN"
        ));
        cors.setAllowCredentials(true);

        org.springframework.web.cors.reactive.UrlBasedCorsConfigurationSource
            source = new org.springframework.web.cors.reactive
                .UrlBasedCorsConfigurationSource();
        source.registerCorsConfiguration("/api/**", cors);
        return source;
    }
}
```

This illustrative snippet requires standard imports and verification against your Spring Security version. Specifically:

- `CorsConfigurationSource` belongs to the **reactive package**, distinct from Servlet.
- `SecurityWebFilterChain` applies to WebFlux; do not use Servlet `HttpServletRequest`/`HttpSession` to reason about `WebSession`.
- Authentication context handling in Reactive relies on Reactor context, not thread-locals as in Servlet.
- If building a **bearer-only API** with no browser auto-sent credentials, you can design a different CSRF policy after verifying every auth path. In the cookie/session example above, **keep CSRF**.
- CSP takes effect on HTML documents rendered by the browser. If WebFlux serves mostly JSON while HTML comes from another server, attach CSP at the HTML-serving host.

### 13.1. Side-by-Side Stack Comparison

| Aspect | Servlet | Reactive WebFlux |
| --- | --- | --- |
| Security configuration | `HttpSecurity` | `ServerHttpSecurity` |
| Security chain | `SecurityFilterChain` | `SecurityWebFilterChain` |
| Filters | Servlet `Filter` / `FilterChainProxy` | `WebFilter` / `WebFilterChainProxy` |
| Authn and authz | `authorizeHttpRequests` | `authorizeExchange` |
| Common default CSRF token repository | `HttpSessionCsrfTokenRepository` | `WebSessionServerCsrfTokenRepository` |
| CORS | `org.springframework.web.cors.*` | `org.springframework.web.cors.reactive.*` |
| Firewall | `StrictHttpFirewall` | `StrictServerWebExchangeFirewall` |
| Security context | `SecurityContextHolder` and request/thread model | `ReactiveSecurityContextHolder` in Reactor context |
| Session | Servlet `HttpSession` | Reactive `WebSession` |
| Request testing | `MockMvc` | `WebTestClient` |

## 14. Proxies and Forwarded Headers: Route Accurately Before Securing Accurately

A reverse proxy might receive:

```http
GET /api/profile HTTP/1.1
Host: api.example.com
Origin: https://app.example.com
Cookie: JSESSIONID=<opaque-id>
```

And forward it to an internal service at `http://profile-service:8080`. The application needs to know the **trusted external host/scheme**, without trusting client-injected headers.

### 14.1. Trusted Forwarding Design Workflow

1. The proxy accepts requests only for valid hosts/services.
2. The proxy **strips/overwrites** client-sent forwarded headers and generates fresh metadata from trusted connection attributes.
3. Only trusted proxy addresses/hops can reach the backend or supply forwarding metadata.
4. The application enables forwarded-header support appropriate for its stack and topology.
5. Test redirect URLs, `Secure` cookies, HSTS, CORS origins, absolute links, and route matching **from browser to backend**, not just against the internal backend directly.

Common forwarding metadata examples:

```http
Forwarded: for=198.51.100.10;proto=https;host=api.example.com
X-Forwarded-Proto: https
X-Forwarded-Host: api.example.com
```

These values are **illustrative examples only**. Never assume a request "from the proxy" is trustworthy if the backend also accepts direct Internet traffic or if the proxy passes through spoofed client headers untouched.

### 14.2. TLS and Header Configuration Should Have One Clear Policy Owner

An architecture might assign:

- Edge handles HTTPS redirects, HSTS, and error-page headers.
- Spring Security handles CORS, CSRF, authentication/authorization, and most headers on app-served resources.
- CDN caches only static assets, never personal data.

Or another split if operationally justified. Clearly designate **who owns the final policy** and inspect the final response. Avoid overlapping configs—especially for `Access-Control-Allow-Origin`, `Content-Security-Policy`, `Strict-Transport-Security`, and cache headers.

### 14.3. Do Not Blindly Trust Edge-Generated Responses

A request can be rejected by a CDN/WAF/gateway before reaching Spring Boot. That error response might lack CSP, frame policy, CORS, or HSTS headers, causing browser behavior that differs from local tests. Separately test **200**, **redirects**, **401/403**, **400**, and **edge-generated error responses**.

## 15. Responsibility Matrix: Who Detects, Who Blocks, Who Verifies?

| Scenario | Browser | Server / Spring Security | Proxy / Edge | Expected Evidence |
| --- | --- | --- | --- | --- |
| CSRF form from external origin | May attach cookie per policy; cannot verify intent | Validates token and rejects invalid request | Forwards cookies/tokens accurately | POST missing token makes no data changes |
| External origin tries reading API | Enforces same-origin policy/CORS | Returns CORS allowlist and checks permissions | Avoids injecting bad wildcards | Browser blocks reading response; API still requires authn/authz |
| XSS in HTML | Enforces CSP if present | Encodes/sanitizes output; emits CSP | Does not overwrite policy | Malicious script fails to run; CSP violations reported |
| Admin screen embedded in iframe | Enforces frame policy | Emits CSP `frame-ancestors`/XFO | Preserves headers to browser | Untrusted origin cannot embed |
| SSL downgrade | Remembers and enforces HSTS | Runs behind HTTPS; may emit HSTS | TLS + redirect + HSTS per design | Browser forces HTTPS after remembering HSTS |
| Suspicious URL path | Sends request | Firewall and route/method authorization | Parses and rewrites consistently | Request rejected or routed properly without bypass |
| Compromised cookie/session | Manages cookie sending by attributes | Session timeout, fixation protection, logout, authn | TLS on appropriate hops | Old session unusable after invalidation |
| Private response cached | Enforces cache directives | Emits cache policy, limits payloads | Honors cache policy and cache keys | User B never receives User A's response |
| Preflight OPTIONS rejected | Sends preflight and reports error | Processes CORS before rejecting auth | Forwards method/headers and handles if edge owns CORS | Browser preflight succeeds for valid origin |
| Wrong scheme in callback/redirect | Follows server-supplied URL | Generates redirects with trusted scheme | Supplies trusted forwarding metadata | Final redirect uses proper HTTPS host |

When debugging, inspect both the **actual request reaching Spring Security** and the **actual response reaching the browser**. Seeing only half the picture is rarely enough.

## 16. End-to-End Testing Across Parties

### 16.1. Capturing Requests/Responses and Comparing Hops

Collect the following while redacting sensitive values:

- URL, scheme, host, path, method, request `Origin`.
- Whether cookies **were sent**, without logging session ID values.
- Whether `Authorization` or CSRF tokens are present—log only presence/absence.
- Response status, `Location`, `Set-Cookie` attributes, CORS, and security headers.
- Which chain/filter rejected the request; whether the response came from backend or proxy.
- Whether preflight ran before the actual request and which layers handled it.

Remember **never to include real passwords, JWTs, cookies, or CSRF tokens in shared logs**.

### 16.2. HTTP Tools: Inspecting Headers and Preflights

```bash
# Valid preflight from frontend.
curl -i -X OPTIONS https://api.example.com/api/profile \
  -H 'Origin: https://app.example.com' \
  -H 'Access-Control-Request-Method: PUT' \
  -H 'Access-Control-Request-Headers: content-type,x-csrf-token'

# Preflight from origin outside allowlist.
curl -i -X OPTIONS https://api.example.com/api/profile \
  -H 'Origin: https://untrusted.example.net' \
  -H 'Access-Control-Request-Method: PUT' \
  -H 'Access-Control-Request-Headers: content-type,x-csrf-token'

# Inspect security response headers over HTTPS.
curl -I https://app.example.com/
```

**curl does not enforce CORS, CSP, HSTS, SameSite, or iframe policies like a browser.** It only reveals raw HTTP requests and responses. If curl succeeds while the browser fails, inspect Network/Console/Cookies/HSTS in a real browser.

### 16.3. Servlet: Using `MockMvc` to Separate Layers

With `spring-security-test`, assuming `POST /api/profile/email` is defined:

```java
// Principal present, but CSRF missing: rejected by default.
mvc.perform(post("/api/profile/email").with(user("alice")))
   .andExpect(status().isForbidden());

// CSRF token present: request clears CSRF check.
// Final result depends on validation and business permissions.
mvc.perform(post("/api/profile/email")
        .with(user("alice"))
        .with(csrf()));

// CORS preflight: verify Origin, method, and headers per policy.
mvc.perform(options("/api/profile")
        .header("Origin", "https://app.example.com")
        .header("Access-Control-Request-Method", "PUT"));
```

Ensure `MockMvc` integrates the security filter chain; `user()`/`csrf()` simulate principal and token inside tests and do not verify real login/sessions through a proxy.

### 16.4. WebFlux: `WebTestClient` with CSRF Policy

For WebFlux login/session flows:

```java
// With CSRF token: request can clear CSRF,
// while authn/authz and handler still decide the final result.
webTestClient.mutateWith(csrf())
    .post()
    .uri("/api/profile/email")
    .exchange();

// Run a matching request without csrf() to confirm it is rejected.
```

If using mock authentication, configure `spring-security-test` and `WebTestClient` accordingly. For bearer-only APIs, test the JWT decoder, scopes, and resource permissions rather than blindly copying cookie-app CSRF tests.

### 16.5. Browser and Edge Testing

Real tests should cover:

1. Cross-origin `fetch` with `credentials: "include"`, verifying cookies and CORS headers.
2. Disallowed origins cannot read responses even when attempting credentials.
3. Scripts violating CSP are blocked; in report-only mode they are logged without blocking.
4. Sensitive transaction pages cannot be framed by untrusted origins when disallowed.
5. HTTPS responses carry proper HSTS; HTTP redirects avoid loops and callbacks preserve HTTPS.
6. Login/logout verify session ID rotation, cookie attributes, and session invalidation.
7. CDN/proxy caches never serve User A's data to User B.
8. Anomalous request paths and gateway-rejected responses still satisfy security requirements.

### 16.6. When to Use Integration Tests Behind a Real Proxy?

If an issue only manifests after deployment, local Servlet `MockMvc` or `WebTestClient` tests might not reproduce it because they lack TLS termination, path rewriting, WAFs, or CDNs. In that case, test through an environment with the **same proxy architecture** or an equivalent setup, scoping tests strictly to sample accounts and test data.

## 17. Typical Diagnostic Failure Cases

### Case A: "API Works in curl, Browser Reports CORS"

**Symptoms:** curl GET returns `200`; frontend reports preflight blocked.

**Explanation:** curl does not enforce same-origin policy/CORS. The browser likely sent a cookie-less `OPTIONS` blocked by an auth filter, or received a response missing `Access-Control-Allow-Origin`. Duplicate CORS headers from both proxy and app can also cause errors.

**Resolution:** inspect the preflight in DevTools, the final post-proxy response, `Origin`, allow-origin, methods/headers, and credentials; configure CORS for the right stack and chain.

### Case B: "POST Returns 403, Disabling CSRF Makes It Work"

**Symptoms:** app uses cookie login; email-change request lacks or sends an invalid token.

**Explanation:** the server is blocking a potentially forged CSRF action, even though the user is logged in.

**Resolution:** update the frontend to receive/send tokens and refresh tokens after login/logout/session changes; keep endpoint authorization intact. Never disable CSRF globally just to make an error disappear.

### Case C: "App Only Sees HTTP Even Though Users Visit HTTPS"

**Symptoms:** redirect loops, wrong-scheme OAuth2 callbacks, missing HSTS or `Secure` cookies.

**Explanation:** TLS terminates at the proxy; the backend receives plain HTTP or misses proper forwarded metadata.

**Resolution:** verify TLS termination, proxy host/scheme, trusted forwarding, and final HTTPS responses; block clients from spoofing `Forwarded`. You may delegate HSTS emission to the edge if that is your agreed policy owner.

### Case D: "Proxy Returns an Error, Security Headers Disappear"

**Symptoms:** backend responses include CSP/HSTS, while WAF `403` responses lack them.

**Explanation:** the request was blocked before Spring Security; the edge-generated response never passed through backend header filters.

**Resolution:** apply required security headers to edge-generated error responses and inspect what the browser actually receives. Never assume all responses come from the backend.

### Case E: "Cookie Has SameSite=None Yet Still Isn't Sent"

**Symptoms:** browser omits the session cookie in an iframe or cross-site fetch.

**Explanation:** missing `Secure`, missing credentials in fetch, wrong domain/path, browser third-party cookie blocking, or cross-site architectural restrictions.

**Resolution:** verify *site*, *origin*, and request flow details, inspect browser cookie diagnostics, and prefer architectures that minimize reliance on third-party cookies where possible.

### Case F: "Changing a Path at the Gateway Broke Authorization"

**Symptoms:** a crafted URL hits a different handler than intended by policy.

**Explanation:** inconsistent path normalization/rewriting across WAF, container, Spring Security matcher, and controller.

**Resolution:** inspect URL representations across every hop, keep `StrictHttpFirewall` enabled where possible, and add path/method regression tests. Always enforce resource permissions in the service layer.

### Case G: "Another User's Personal Data Appears on the Dashboard"

**Symptoms:** direct backend API calls enforce permissions properly, yet via CDN another user's data appears.

**Explanation:** cache keys or cache policies fail to partition responses by principal/cookie.

**Resolution:** disable shared caching on sensitive responses or design reliable cache partitioning; verify `Cache-Control`, CDN rules, and test with two distinct user sessions.

### Case H: "Added CSP to JSON API, Yet XSS Still Runs on the SPA"

**Symptoms:** backend API returns CSP headers, while frontend HTML from the CDN does not.

**Explanation:** CSP governs the document rendered by the browser. Headers on a JSON response **do not become the CSP of the HTML document running the SPA**.

**Resolution:** attach CSP to the **HTML response loaded by the browser** on the frontend host, combine CSP with output escaping/sanitization, and test untrusted payloads.

## 18. Deployment Responsibility Checklist

| Question | Responsible Party | How to Verify |
| --- | --- | --- |
| Do users truly reach the app over HTTPS? | Browser, edge | Certificates, redirects, final URL |
| Is HSTS received with the right scope? | Edge/app emits, browser enforces | HTTPS response and browser HSTS state |
| Does backend trust forwarded headers only from trusted proxies? | Edge + app | Header spoofing tests and trusted proxy config |
| Are URLs/methods/hosts interpreted consistently? | Gateway, firewall, handler | Encoded paths, rewrites, unexpected method tests |
| Does CORS match origins, methods, headers, and credentials? | App/edge emits, browser enforces | Preflight + actual responses in browser |
| Is CSRF enforced on cookie-based state changes? | App | Token-less POST blocked, valid token evaluated for authz |
| Are cookies `Secure`, `HttpOnly`, `SameSite` correct? | Server emits, browser enforces | `Set-Cookie`, DevTools, cross-site flows |
| Are CSP/frame policies on the right HTML documents? | Frontend server/edge + browser | CSP violations, iframe tests |
| Is caching of sensitive data controlled? | App, CDN, browser | Response headers, A/B user cache tests |
| Are user/resource permissions tight enough? | Spring Security + service | Negative authorization tests, tenant boundaries |
| Do logout/expiry/rotation work? | Session store + browser | Old cookies no longer grant access |
| Do gateway-generated errors carry needed headers? | Edge | Inspect 4xx/5xx responses from gateway |

## 19. Comprehensive Hands-On Exercise

### Context

A payment system has:

- Frontend SPA: `https://pay.example.com`.
- Spring Boot API: `https://api.example.com`.
- A reverse proxy handling TLS termination and traffic routing.
- Browser login using a session cookie.
- API `POST /api/transfers` to create money transfers.
- API `GET /api/transfers/{id}` to read transaction details.

### Tasks

1. Trace the request flow through **browser → proxy → Spring Security → service**.
2. Specify **who** enforces HSTS, CSP, CORS, CSRF, cookies, and transaction permissions.
3. For `POST /api/transfers`, list every requirement that must pass: authenticated session, CSRF token, transfer authority, limit checks, recipient checks, and replay/idempotency protection.
4. Design CORS exclusively for the SPA frontend, explaining why preflight does not rely on session cookies.
5. Check `SameSite` implications between the two origins above; do not assume they are cross-site merely because subdomains differ.
6. When the proxy forwards internal HTTP to the backend, explain how to verify HSTS, redirects, forwarded headers, and `Secure` cookies.
7. Design tests covering two distinct accounts, missing CSRF tokens, disallowed origins, XSS in transfer descriptions, and unsafe caching.
8. Using a browser, inspect headers on **the SPA's HTML** vs. **the API's JSON response**, and explain why CSP behaves differently.

### Suggested Responsibility Mapping Answers

| Question | Primary Mechanism |
| --- | --- |
| Can this account be used? | Authentication / session |
| Is the account allowed to transfer funds? | Authorization |
| Is the user allowed to view transfer #42? | Object-level authorization |
| Can a POST be forced from another site? | CSRF token and cookie policy |
| Can an external origin read API responses? | Server-returned CORS, browser-enforced |
| Can malicious script run in the SPA? | Output encoding/sanitization and HTML page CSP |
| Will the browser keep preferring HTTPS? | HSTS remembered by browser |
| Can an unusual URL bypass matchers? | Proxy normalization, Spring Security HTTP firewall |
| Is the session still valid after logout? | Server-side session invalidation, cookie lifecycle |
| Can the CDN replay another user's data? | Cache policy and proxy cache keys |

## 20. Summary for Self-Checking Knowledge

Before adding any security configuration, ask three questions:

**(1) Who announces the policy?** Spring Security, the frontend server, API gateway, CDN, or identity provider?

**(2) Who enforces it?** The server decides authentication/authorization/CSRF/firewall; the browser enforces CORS/CSP/HSTS/cookies/frames; the proxy maintains TLS, routing, forwarding, and caching per policy.

**(3) Where do we verify it?** Server unit/integration tests, HTTP responses seen at the edge, and a real browser. Inspecting only one layer risks missing bugs introduced at another.

Mistakes to avoid:

- **"Enabling CORS protects the API."** CORS mainly governs cross-origin reading in browsers; the server still needs authentication and authorization.
- **"HSTS in the backend means the browser is definitely protected."** The browser must receive the header over valid HTTPS; proxies can strip or overwrite headers.
- **"HTTPS at the edge secures every hop."** The link from proxy to backend must be evaluated separately.
- **"CSP on a JSON API protects the SPA."** CSP must be on the HTML document to govern scripts in the running page.
- **"HttpOnly cookies make XSS harmless."** In-origin XSS can still fire requests even without reading cookies directly.
- **"Spring Security HTTP firewall replaces authorization."** The firewall constrains request representations; object permissions belong in the service.
- **"Servlet and WebFlux share identical filter/session configs."** Both stacks share principles yet have distinct types, filters, contexts, and test helpers.

## 21. Official Reference Documentation

Check your active dependency version before using APIs or defaults in real projects:

- [Spring Security — Servlet Security Architecture](https://docs.spring.io/spring-security/reference/servlet/architecture.html)
- [Spring Security — Reactive Security Architecture](https://docs.spring.io/spring-security/reference/reactive/architecture.html)
- [Spring Security — Servlet CSRF](https://docs.spring.io/spring-security/reference/servlet/exploits/csrf.html)
- [Spring Security — WebFlux CSRF](https://docs.spring.io/spring-security/reference/reactive/exploits/csrf.html)
- [Spring Security — Servlet CORS](https://docs.spring.io/spring-security/reference/servlet/integrations/cors.html)
- [Spring Security — WebFlux CORS](https://docs.spring.io/spring-security/reference/reactive/integrations/cors.html)
- [Spring Security — HTTP Security Headers (Servlet)](https://docs.spring.io/spring-security/reference/servlet/exploits/headers.html)
- [Spring Security — HTTP Security Headers (Reactive)](https://docs.spring.io/spring-security/reference/reactive/exploits/headers.html)
- [Spring Security — Servlet HTTP Firewall](https://docs.spring.io/spring-security/reference/servlet/exploits/firewall.html)
- [Spring Security — Reactive HTTP Firewall](https://docs.spring.io/spring-security/reference/reactive/exploits/firewall.html)
- [Spring Security — Servlet Session Management](https://docs.spring.io/spring-security/reference/servlet/authentication/session-management.html)
- [Spring Security — MockMvc Security Testing](https://docs.spring.io/spring-security/reference/servlet/test/mockmvc/index.html)
- [Spring Security — Reactive WebTestClient Security Testing](https://docs.spring.io/spring-security/reference/reactive/test/web/index.html)
- [Spring Framework — Forwarded Headers](https://docs.spring.io/spring-framework/reference/web/webmvc/filters.html#filters-forwarded-headers)
- [MDN — Cross-Origin Resource Sharing](https://developer.mozilla.org/en-US/docs/Web/HTTP/CORS)
- [MDN — Content-Security-Policy](https://developer.mozilla.org/en-US/docs/Web/HTTP/Headers/Content-Security-Policy)
- [MDN — Strict-Transport-Security](https://developer.mozilla.org/en-US/docs/Web/HTTP/Headers/Strict-Transport-Security)

**Target learning outcome:** when a request behaves unexpectedly or a security control appears ineffective, learners can identify the **policy issuer**, the **enforcing party**, the **trust boundary**, **how to test it**, and the **exact configuration fix** across both Servlet and WebFlux.
