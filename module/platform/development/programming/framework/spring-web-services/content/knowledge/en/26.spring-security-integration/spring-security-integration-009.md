# CSRF, SOAP POST Requests, and Designing Appropriately Scoped Exemptions

When integrating **Spring Security** with **Spring Web Services (Spring-WS)**, a very common symptom is a Java/partner client sending SOAP via HTTP `POST` and receiving `403 Forbidden` before the `@Endpoint` method is ever invoked. One possible cause is Spring Security's **CSRF protection**: a state-changing HTTP POST request lacks a valid CSRF token. A quick fix like `http.csrf(csrf -> csrf.disable())` often gets the SOAP client working, yet can inadvertently **strip CSRF protection from the web UI and cookie-session endpoints** in the same application.

This lesson, **"CSRF, SOAP POST Requests, and Designing Appropriately Scoped Exemptions,"** belongs to the **Spring Security Integration** chapter of the `SPRING_WEB_SERVICES` module. The module context is **contract-first** SOAP development with XSD/WSDL, JAXB, `@Endpoint`, `WebServiceTemplate`, SOAP Faults, interceptors, XML security, WS-Security, certificates, and enterprise interoperability testing. This lesson focuses on the **HTTP-layer CSRF threat model**, distinguishing **machine-to-machine SOAP clients** from **browser users**, scoping exemptions by **HTTP method, servlet URL, and authentication mechanism**, and proving that fixing HTTP 403 **does not weaken other endpoints**.

Examples target **Spring Security Servlet stack 6.x** and `SecurityFilterChain`/lambda DSL syntax on JDK 17+ and compatible Spring-WS. Spring Security 7.x retains equivalent mechanisms though APIs/matcher defaults may differ; **verify your exact dependency version** before copying code. Paths, operations, authorities, URLs, and certificates in this lesson are illustrative—never ready-to-use production configuration.

> **Core rule:** Do not ask "Should CSRF be turned off for SOAP?" and answer solely by technology. Ask **who can issue the request, whether a browser automatically attaches credentials, whether the request has side effects, and what forces the sender to prove intent**. If machine-to-machine clients explicitly supply credentials that browsers do not auto-send, a **narrowly scoped CSRF exemption** may be considered; if the endpoint accepts cookie sessions or browser HTTP Basic ambient credentials, evaluate CSRF seriously.

## 1. What Is CSRF and Why Does Spring Security Care About HTTP POST?

**Cross-Site Request Forgery (CSRF)** occurs when an attacker-controlled website tricks a logged-in user's browser into **sending a request to a target system**; the browser can automatically attach credentials such as session cookies or other ambient credentials. If the system checks only "is the user authenticated?" without verifying **whether the request genuinely originated from the user's intent**, state-changing actions can execute unintendedly.

### 1.1. Illustrating a CSRF Attack Flow

~~~mermaid
sequenceDiagram
    participant U as Logged-in user
    participant B as Browser
    participant A as Attacker site
    participant S as App with cookie session

    U->>S: Log in and receive session cookie
    S-->>B: Set-Cookie: SESSION=...
    B->>A: User visits untrusted page
    A->>B: HTML form/script triggers request to S
    B->>S: POST /account/change with cookie if browser policy permits
    S->>S: Cookie authenticates user
    Note over S: If CSRF protection is missing and request is accepted
    S-->>B: Action executes against user's intent
~~~

This is a **conceptual model**. Whether a cookie is actually sent depends on `SameSite` attributes, browser policies, top-level navigation, request type, and deployment; whether an attacker can craft a matching `Content-Type`/SOAP XML also requires concrete evaluation. **Do not assume every SOAP endpoint is trivially exploitable via any random HTML form**, yet never treat XML/SOAP itself as sufficient CSRF defense.

### 1.2. CSRF vs. XSS, SSRF, and CORS

| Issue | Target | Why Distinguish When Working With SOAP? |
| --- | --- | --- |
| **CSRF** | Abuses credentials auto-attached by browsers on unintended requests. | Filters may block SOAP POSTs missing a token. |
| **XSS** | Executes untrusted scripts within the app's origin. | Can defeat CSRF protections if an attacker controls same-origin script. |
| **SSRF** | Forces the server to open connections to attacker-controlled URIs. | Involves WS-Addressing `ReplyTo`, XML resolvers, service URLs; never fixed by CSRF tokens. |
| **CORS** | Browser policy governing cross-origin JavaScript access and certain requests. | Does not replace CSRF; form POSTs can still be sent without reading responses. |
| **WS-Security** | Protects SOAP messages with tokens, signatures, timestamps, and encryption per policy. | Not Spring Security `CsrfFilter`; HTTP POST can still be blocked before WSS4J runs. |

**Authentication** answers "who is calling?"; **authorization** answers "what may the caller do?"; **CSRF protection** addresses a separate risk: requests exercising **ambient browser credentials** without user intent. Never assume one control replaces the others.

### 1.3. Default `CsrfFilter` Behavior on HTTP Methods

In the Servlet stack, Spring Security enforces CSRF protection by default on **unsafe HTTP methods**, typically excluding:

~~~text
GET
HEAD
TRACE
OPTIONS
~~~

and requiring a token on other methods such as:

~~~text
POST
PUT
PATCH
DELETE
~~~

This relies on HTTP safe/unsafe method semantics, not **SOAP Body QNames** or operation names. A standard SOAP request looks like:

~~~http
POST /ws HTTP/1.1
Host: orders.example.test
Content-Type: text/xml; charset=utf-8
SOAPAction: "urn:example:orders:v1/CreateOrder"
Authorization: Bearer <access-token>
~~~

Because the method is **POST**, `CsrfFilter` checks it even when the Body holds WSDL-valid XML and the right `SOAPAction` header.

**Do not confuse CSRF defaults with SOAP defaults:** Spring Security does not parse `<soap:Body>` to decide CSRF; it operates at the **Servlet Filter** layer prior to Spring-WS's endpoint mapping and JAXB steps.

## 2. Where 403 Happens in the Spring-WS Pipeline

A Spring-WS service receives HTTP requests via `MessageDispatcherServlet`, yet `springSecurityFilterChain` processes requests **before the Servlet is invoked**.

~~~mermaid
flowchart TD
    A["HTTP POST /ws: SOAP Envelope"] --> B["Reverse proxy / TLS / gateway"]
    B --> C["Servlet container + Spring Security FilterChainProxy"]
    C --> D{"CSRF requirement & token valid?"}
    D -- "No" --> E["HTTP 403; never enters SOAP dispatcher"]
    D -- "Yes or narrowly exempted" --> F["Authentication + Authorization filters"]
    F --> G{"Authorized for operation/endpoint?"}
    G -- "No" --> H["HTTP 401/403 per security entry point/policy"]
    G -- "Yes" --> I["MessageDispatcherServlet"]
    I --> J["SOAP MessageFactory, EndpointMapping, Interceptors"]
    J --> K["WSS4J / XML validation / JAXB / @Endpoint"]
    K --> L["SOAP response or SOAP Fault"]
~~~

This diagram is **simplified**: actual filter ordering depends on security configuration and version. `CsrfFilter` typically runs early in the filter chain; do not assume every HTTP 403 comes from CSRF. Gateways, method security, authentication/authorization, rate limits, or custom filters can also return 403.

### 2.1. HTTP 403 Is Not Necessarily a SOAP Fault

| Symptom | Common Error Layer | What the Client Sees |
| --- | --- | --- |
| Missing/invalid CSRF token | `CsrfFilter` in HTTP servlet filter chain. | `403` with possible HTML/JSON/empty body; **no standard SOAP Fault**. |
| Invalid bearer token | Authentication filter / resource server. | `401 Unauthorized` or entry-point policy; no SOAP Fault. |
| Authenticated caller missing authority | HTTP authorization or method security. | `403`; may not have reached `@Endpoint`. |
| Invalid WS-Security Signature | WSS4J SOAP interceptor after parsing Envelope. | Security SOAP Fault when pipeline can construct a SOAP response. |
| Invalid XSD payload | Spring-WS validation/endpoint adapter. | SOAP Fault or response per contract/policy. |
| Wrong `SOAPAction`/Body QName | SOAP endpoint mapping. | SOAP Fault/server mapping error or transport-specific status. |
| Bad HTTPS trust/certificate | TLS/JSSE/gateway. | Handshake failure **without necessarily an HTTP response**. |

If a Java client receives HTTP 403, **inspect `Content-Type` and the raw response** rather than blindly wrapping it as a `SoapFaultClientException`. Rejections from `CsrfFilter` happen before `Wss4jSecurityInterceptor` or `@Endpoint` ever runs.

### 2.2. Why WSDL GET Works While SOAP POST Fails

A WSDL may be published as:

~~~text
GET  /ws/orders.wsdl  → 200 OK
POST /ws              → 403 Forbidden
~~~

`GET` belongs to the methods exempted from CSRF by default. `POST` requires a token when the chain enforces CSRF without an exemption. **A working WSDL download does not prove the SOAP endpoint has proper authentication, authorization, or CSRF settings.**

Also distinguish the WSDL URL from the SOAP execution URL: `/ws/orders.wsdl` serves the contract, while `/ws` receives SOAP POSTs in this example. Never exempt `/ws/**` broadly just to make SOAP POST work; wide patterns can cover unrelated URLs or future endpoints.

## 3. Decide CSRF by Authentication Mechanism, Not Merely "SOAP"

The core question is: **can a browser issue a valid request that automatically attaches the victim's credentials?**

### 3.1. Usage Model Matrix

| Client / Credential Type | Does a Browser Auto-Send Credentials on Attacker-Triggered Requests? | CSRF Decision |
| --- | --- | --- |
| **M2M SOAP** via backend-injected `Authorization: Bearer`, not stored in cookies | Normally **no**. Attacker sites cannot read backend bearer tokens. | **Narrow** exemption acceptable if endpoint accepts only this mechanism, paired with authn/authz. |
| M2M SOAP using **mTLS private client key** verified and authorized by server | Not a cookie session; however, browsers can hold client certs and auto-select per policy in some setups. | Evaluate browser reachability/client-cert UX; do not treat mTLS as universally CSRF-immune. |
| M2M SOAP with mandatory **WS-Security Signature** on Body using backend-owned private key | Attacker sites normally cannot forge a valid signature. | Narrow exemption acceptable if **every request** is verified before side effects. |
| SOAP using web app **session cookies** | **Yes**, depending on `SameSite`/browser policy. | **Keep CSRF protection** and verify tokens. |
| SOAP using **HTTP Basic** from a browser (cached ambient credentials) | Browsers may auto-attach cached Basic credentials in some contexts. | Never treat HTTP Basic as an automatic reason to turn off CSRF. |
| SOAP using Bearer tokens **stored in cookies** | Cookies can be sent automatically with requests. | **Evaluate CSRF like cookie auth**, even though the token is named Bearer/JWT. |
| SOAP using Bearer tokens in **`Authorization` header**, yet still accepting session cookies as fallback | Browsers can exploit the cookie fallback. | **Do not exempt CSRF** until ambient auth is eliminated from the SOAP endpoint. |
| Read-only SOAP operation still using POST | POST still triggers default CSRF protection. | Never drop checks merely because the business action is read-only; keep contract/security policies aligned. |
| Non-browser SOAP service co-hosted with a form-login UI | UI has its own CSRF risk. | Precise SOAP exemptions **must never bleed into the UI**. |

**Important:** `SessionCreationPolicy.STATELESS` **does not prove CSRF is unnecessary**. It governs how Spring Security uses/creates sessions for `SecurityContext`, not whether cookies or other ambient auth mechanisms are accepted by the app or gateway. An API accepting JWTs **inside cookies** still carries CSRF risk even if labeled "stateless."

### 3.2. SOAP XML/Content-Type Is Not Sufficient Proof to Drop CSRF

Some teams argue attackers cannot send `Content-Type: text/xml` via standard HTML forms, so CSRF is impossible. That reduces exploitability in specific setups, **not as a universal security guarantee**:

- Browsers restrict cross-origin JS and content types requiring CORS preflight, yet exact behavior depends on endpoints, CORS/gateways, and request encodings.
- A SOAP endpoint or reverse proxy may accept **multiple `Content-Type` values** or parse payloads permissively.
- Certain actions may be reachable via alternate paths, methods, or legacy adapters.
- Browser, proxy, and SOAP framework behaviors can shift across upgrades.

Therefore, **never rely solely on "SOAP POST uses `text/xml`" to disable CSRF**. Require an authentication mechanism browsers never auto-attach from untrusted origins, and keep all SOAP/business checks per contract.

### 3.3. CORS Is Not CSRF Protection

CORS mainly restricts cross-origin JavaScript from sending certain requests or reading responses; many form submissions can still **fire requests** even when attackers cannot read the response. A strict `Access-Control-Allow-Origin` is good hygiene, yet **never replaces CSRF tokens** when endpoints accept session cookies.

Likewise, never assume CORS blocks all impact merely because `fetch()` cannot read the response body. In CSRF, the attacker often needs only **the side effect to execute**, not to see the output.

### 3.4. SameSite Cookies Do Not Replace Overall Design Either

Cookie attributes `SameSite=Lax/Strict/None` mitigate certain cross-site cookie attachments; however, browser compatibility, cross-site vs. same-site semantics, subdomain trust, redirects, and login flows still matter. Layer cookie attributes, `Origin`/`Referer`/`Sec-Fetch-*` checks (where appropriate), CSRF tokens, and authorization for defense in depth.

Never switch cookies to `SameSite=None`/`Secure` just to help a browser SOAP client bypass CSRF without analyzing risks and testing thoroughly.

## 4. Principles for Designing a Narrowly Scoped CSRF Exemption

Once you verify the SOAP endpoint serves **exclusively** M2M clients with credentials browsers never auto-attach, use a "this exact request only" exemption rather than disabling CSRF app-wide.

### 4.1. An Exemption Policy Must Answer Five Questions

1. **Which method?** Strictly `POST` or all HTTP methods? For SOAP-over-HTTP request-response, exemptions typically target **`POST`** alone.
2. **Which servlet URL?** `/ws`, `/ws/`, `/services/orders`, or `/ws/orders.wsdl`? Derive from **actual servlet mapping + endpoint URL**, never guessed from the WSDL name.
3. **Who may call?** Which Bearer/mTLS/WS-Security mechanism authenticates callers? Is session cookie fallback blocked?
4. **Which actions are permitted?** HTTP authorities, SOAP operation authorization, tenant and business permissions; a CSRF exemption is not an authorization exemption.
5. **What must stay intact?** CSRF on UI/admin/session routes, other HTTP methods, security headers, and malformed-request checks.

A safe exemption takes the form:

~~~text
EXCLUDE CSRF if:
    method = POST
    AND servletPath = "/ws"
    AND pathInfo ∈ {null, "/"}
    AND request is handled by the machine-to-machine SOAP chain

STILL REQUIRE:
    authentication + authorization
    valid SOAP Envelope + XSD/WSDL contract
    WS-Security signature/token if mandated by policy
    TLS/mTLS/egress controls per design
~~~

Only the **method and path conditions** belong in the `RequestMatcher`; authentication, authorization, and WS-Security must still be enforced by **dedicated components**. Never try to stuff credential checks inside a CSRF ignore matcher.

### 4.2. Why Not Unconditionally Ignore `"/ws/**"`?

Example risking unintended exposure:

~~~java
// Too broad if the application exposes multiple URLs under /ws.
http.csrf(csrf -> csrf.ignoringRequestMatchers("/ws/**"));
~~~

Drawbacks:

- Unconstrained by HTTP method. Adding `POST /ws/admin/reset` or `POST /ws/browser/settings` later strips their CSRF protection.
- The pattern may match extra endpoints or miss the intended SOAP path depending on servlet mapping/matcher semantics.
- Code fails to document **why** SOAP POST is exempted and which auth mechanisms are permitted.
- Future servlet mapping edits can silently shift the ignored surface without test failures.

**Instead, write a precise matcher and unit/integration tests for every URL.** In multi-chain apps, chain scope and CSRF exemption scope are **two distinct matching layers**.

### 4.3. Never Rely Solely on Easily Spoofed Headers or `Content-Type`

Rules like these are **insufficient** as security boundaries:

~~~text
if (Content-Type contains "text/xml") ignore CSRF
if (SOAPAction header exists) ignore CSRF
if (User-Agent equals "Java") ignore CSRF
if (X-Requested-With equals "XMLHttpRequest") ignore CSRF
if (request body starts with "<soap:Envelope>") ignore CSRF
~~~

HTTP headers such as `SOAPAction`, `User-Agent`, and `X-Requested-With` are client-supplied; their presence **proves no identity**. `Content-Type` is an input protocol check, not a replacement for authentication, authorization, or CSRF threat modeling.

Also never make `CsrfFilter` parse the XML Body to locate `SOAPAction` or a business element: doing so can consume the input stream before Spring-WS, widen XXE/DoS attack surface, and break streaming/MTOM.

## 5. A Spring Security 6.x Design: Separate SOAP Chain and UI Chain

Suppose a Spring Boot application has:

~~~text
Servlet mapping:
    MessageDispatcherServlet  →  /ws/*

SOAP endpoint:
    POST /ws
    POST /ws/

WSDL:
    GET /ws/orders.wsdl

Web UI:
    GET/POST /account/**
    GET/POST /admin/**
    GET/POST /login
~~~

**Security assumption:** SOAP POST accepts only JWT Bearer tokens obtained by a backend client from a trusted issuer; JWTs are **never** read from session cookies or fallback browser credentials. The UI uses form login + session cookies. SOAP flows may still mandate WS-Security Signatures/mTLS per contract.

### 5.1. Sample Two-`SecurityFilterChain` Configuration

~~~java
package com.example.orders.security;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.annotation.Order;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.annotation.web.configuration.EnableWebSecurity;
import org.springframework.security.config.http.SessionCreationPolicy;
import org.springframework.security.web.SecurityFilterChain;
import org.springframework.security.web.util.matcher.RequestMatcher;

@Configuration
@EnableWebSecurity
public class SecurityConfig {

    private static final RequestMatcher WS_SERVLET = request ->
        "/ws".equals(request.getServletPath());

    private static final RequestMatcher SOAP_POST = request ->
        WS_SERVLET.matches(request)
        && "POST".equals(request.getMethod())
        && (request.getPathInfo() == null
            || "/".equals(request.getPathInfo()));

    private static final RequestMatcher ORDERS_WSDL_GET = request ->
        WS_SERVLET.matches(request)
        && "GET".equals(request.getMethod())
        && "/orders.wsdl".equals(request.getPathInfo());

    @Bean
    @Order(1)
    SecurityFilterChain soapChain(HttpSecurity http) throws Exception {
        http
            // Only requests handled by the /ws/* servlet.
            .securityMatcher(WS_SERVLET)
            .csrf(csrf -> csrf
                // Exempts ONLY SOAP POST, never disables CSRF app-wide.
                .ignoringRequestMatchers(SOAP_POST))
            .sessionManagement(session -> session
                .sessionCreationPolicy(SessionCreationPolicy.STATELESS))
            .authorizeHttpRequests(auth -> auth
                .requestMatchers(ORDERS_WSDL_GET).permitAll()
                .requestMatchers(SOAP_POST)
                    .hasAuthority("SCOPE_soap.invoke")
                .anyRequest().denyAll())
            .oauth2ResourceServer(oauth2 -> oauth2
                .jwt(Customizer.withDefaults()));

        return http.build();
    }

    @Bean
    @Order(2)
    SecurityFilterChain uiChain(HttpSecurity http) throws Exception {
        http
            // Fallback chain for UI and all remaining routes.
            .authorizeHttpRequests(auth -> auth
                .requestMatchers("/login", "/public/**").permitAll()
                .requestMatchers("/admin/**").hasRole("ADMIN")
                .anyRequest().authenticated())
            .formLogin(Customizer.withDefaults())
            .csrf(Customizer.withDefaults());

        return http.build();
    }
}
~~~

**This example is a reference architecture only**; it will not run standalone without registering `MessageDispatcherServlet`, JWT decoder/issuer/JWK settings, Spring Security OAuth2 Resource Server, JAXB/WSDL, SOAP endpoint mappings, and business permissions. Some imports and APIs differ in Spring Security 7.x; always check your active dependencies.

**Crucial:** `getServletPath()`/`getPathInfo()` in this example assume the **`/ws/*` servlet mapping**. If your app uses `/services/*`, exact `/ws` mapping, default servlet, reverse-proxy rewrites, or another context path, those two values differ. Always **verify with tests on the running servlet container**—never assume full request URI, servlet path, context path, and path info are interchangeable.

### 5.2. Why Place the SOAP Chain at `@Order(1)`?

Spring Security allows **multiple `SecurityFilterChain` beans**, and `FilterChainProxy` picks the **first matching chain** in order. For example:

~~~text
POST /ws
  └── WS_SERVLET matches → soapChain
        ├── CSRF ignores SOAP_POST only
        ├── Bearer JWT authentication
        ├── requires SCOPE_soap.invoke
        └── MessageDispatcherServlet / SOAP handler

POST /account/change-email
  └── WS_SERVLET does not match → uiChain
        ├── CSRF still requires token
        ├── session authentication
        └── UI handler
~~~

If the UI chain has a catch-all matcher with higher priority **before** the SOAP chain, `/ws` requests enter the wrong chain and hit CSRF 403. If there is **no** catch-all chain afterward, some URLs can go **completely unprotected by Spring Security**. Always check **both chain ordering and the final fallback**.

### 5.3. Distinguishing `securityMatcher` and `requestMatchers`

| API in Example | Effect | Consequence if Misunderstood |
| --- | --- | --- |
| `http.securityMatcher(WS_SERVLET)` | Decides which requests enter the **entire filter chain**. | If it misses, SOAP chain authn/authz/CSRF **never run**. |
| `csrf.ignoringRequestMatchers(SOAP_POST)` | Skips **only CSRF checking** for matched requests; does not skip auth. | If too broad, other unsafe requests lose CSRF protection. |
| `authorizeHttpRequests.requestMatchers(SOAP_POST)` | Specifies **required authority** when SOAP POST matches. | If different from CSRF matcher, requests get blocked or opened unintentionally. |
| `anyRequest().denyAll()` in SOAP chain | Denies other URLs/methods entering the WS servlet chain. | Prevents `GET /ws/other` from becoming a public route. |
| `uiChain` catch-all | Protects all remaining requests, including session UI. | Omitting it leaves non-SOAP routes exposed. |

In code reviews, always ask **which chain handles a given request**, and only then evaluate whether it is exempted from CSRF.

### 5.4. Must the WSDL Be Public?

**No.** The example uses `permitAll()` on `GET /ws/orders.wsdl` solely to illustrate a model where partners download contracts publicly. In enterprise environments, WSDLs can expose operation names, schemas, and data structures; access may need authentication, IP allowlists/VPNs, API gateways, or offline distribution.

If the WSDL must be protected, replace `permitAll()` with an appropriate condition such as a dedicated contract-retrieval scope. Using GET and needing no CSRF by default **does not mean everyone should be allowed to read the WSDL**.

### 5.5. A CSRF Exemption Does Not Bypass SOAP Authorization

`hasAuthority("SCOPE_soap.invoke")` is only a **coarse-grained route permission**; holding that scope does not grant access to every SOAP operation or tenant on `/ws`.

Remaining required checks:

- Authentication identity: JWT signature/issuer/audience/expiry, or mTLS/WS-Security identity per profile.
- Authorization by SOAP operation and business resource: e.g., `CreateOrder` vs. `CancelOrder`.
- Tenant permissions, subject-organization mappings, idempotency, and replay protection.
- XML parser security/size limits, XSD validation, and WS-Security signed parts if mandated.
- Safe Fault mapping and logging: authorization failures must never leak sensitive data.

**Never use `SOAPAction` or Body QName as authorization proof**; they aid routing, never identity or authorization.

## 6. Single-Filter-Chain Apps: Still Use a Narrow Exemption

If an app has no UI and defines **only one** `SecurityFilterChain`, configure a precise `RequestMatcher`:

~~~java
import org.springframework.security.web.util.matcher.RequestMatcher;

RequestMatcher soapPost = request ->
    "POST".equals(request.getMethod())
    && "/ws".equals(request.getServletPath())
    && (request.getPathInfo() == null
        || "/".equals(request.getPathInfo()));

http.csrf(csrf ->
    csrf.ignoringRequestMatchers(soapPost));
~~~

This is only an **inline fragment inside a method taking `HttpSecurity http`**, not a full configuration. You **still need** `authorizeHttpRequests`, authentication, and default deny/fallback per threat model.

If session-login UI is added to the same app later, that rule exempts only matching SOAP POST paths while protecting UI POSTs. Still re-evaluate whether the SOAP URL **accepts UI session cookies**: a narrow matcher remains unsafe if SOAP POST permits ambient session cookies. In that case, **separate authentication mechanisms/chains** or keep CSRF tokens on SOAP.

### 6.1. A URL-Narrow Exemption With the Wrong Threat Model Is Still Dangerous

Consider:

~~~text
POST /ws is the sole endpoint on the CSRF allowlist
SOAP POST accepts UI session-cookie auth
Browsers can attach the cookie on cross-origin requests
SOAP endpoint modifies data
~~~

**The vulnerability persists right on the exempted endpoint.** Narrowing the URL shrinks blast radius; it **does not eliminate the attack condition**. Thus the prerequisite is that the M2M SOAP endpoint **never relies on browser auto-attached credentials**, or enforces equivalent controls designed and tested separately.

## 7. When SOAP Is Called From a Browser: Keep CSRF Tokens Instead of Exempting

Not every SOAP client is a backend daemon. Internal/legacy portals may have JavaScript or browser components calling a same-origin SOAP gateway with session cookies. When **browsers are genuine clients**, exempting SOAP POSTs from CSRF opens the exact vulnerability Spring Security prevents.

### 7.1. Preserving the Token Flow

A proper browser/session flow:

~~~mermaid
sequenceDiagram
    participant B as Same-origin browser
    participant S as Spring Security + SOAP service

    B->>S: GET /ui or session bootstrap
    S-->>B: CSRF token per repository + request handler
    B->>B: Store token per app mechanism
    B->>S: POST /ws with session cookie + HTTP X-CSRF-TOKEN
    S->>S: Compare token against session/repository
    S->>S: Authenticate + authorize
    S->>S: Dispatch SOAP XML / WSS4J / @Endpoint
    S-->>B: SOAP response or SOAP Fault
~~~

The exact header is typically `X-CSRF-TOKEN` or `X-XSRF-TOKEN` depending on `CsrfTokenRepository` and Spring Security config; **it is not a standard WS-Security SOAP Header**. `CsrfFilter` reads **HTTP request headers/parameters** per its handler before SOAP Headers are parsed.

If a client adds:

~~~xml
<soap:Header>
  <app:CsrfToken>...</app:CsrfToken>
</soap:Header>
~~~

Spring Security **does not automatically treat** this custom element as a CSRF token unless you build a custom token resolver and secure its boundaries properly. Prefer keeping CSRF tokens at the HTTP/browser layer as Spring Security provides out of the box.

### 7.2. Repository and Request Handler Must Be Designed Together

Spring Security Servlet CSRF support uses `CsrfTokenRepository` and `CsrfTokenRequestHandler` to issue, read, and verify tokens. Two common setups:

| Case | Typical Option | Notes |
| --- | --- | --- |
| Server-rendered form + session | Default `HttpSessionCsrfTokenRepository`. | Spring Security injects tokens into requests/forms; POST submits session-bound token. |
| SPA / browser JS reading token | `CookieCsrfTokenRepository` with matching request handler per Spring Security's SPA guide. | Setting `HttpOnly=false` so JS reads the token is a **security trade-off**; prevent XSS and follow version-specific docs. |
| Cookie-free M2M SOAP | CSRF token unnecessary if threat model holds. | Still requires authentication/authorization and precise exemption. |

With `CookieCsrfTokenRepository.withHttpOnlyFalse()`, JavaScript can read the CSRF cookie, though readable cookies must not be misread as "unconditionally safe." In Spring Security 6.5 and 7.x, changes around deferred CSRF tokens, BREACH/XOR masking, and SPA request handlers mean copying old snippets often triggers **403 even when the header is present**. Follow the official SPA pattern for your exact version and test login/logout and session regeneration.

**Never turn off CSRF just because an SPA cannot locate the token after login.** Fix the bootstrap/token handler, cookie flags, and lifecycle per docs, and test real CSRF tokens in a browser environment.

### 7.3. How Does a Plain Java SOAP Client Send HTTP Tokens?

If a legacy contract mandates **session-cookie authentication** from a SOAP client, the client must follow a server-agreed browser-like flow:

1. Hold a valid server-issued **session**.
2. Fetch the CSRF token from a dedicated, secured server bootstrap endpoint rather than guessing from the WSDL.
3. Keep the token paired with the session cookie across its lifecycle.
4. Send SOAP POST with the **HTTP CSRF token header** expected by the repository/handler plus the session cookie.
5. Refresh tokens on session/login/CSRF-strategy changes; classify HTTP 403 token errors separately from SOAP Faults.

`WebServiceTemplate` does not automatically know about Spring MVC browser CSRF tokens. You can attach HTTP headers via the transport/callback of your chosen sender, though **mechanisms vary across `HttpURLConnection`, Apache HttpClient, and JDK HttpClient**; never write a `SoapActionCallback` expecting it to inject HTTP `X-CSRF-TOKEN`.

To simplify B2B SOAP where possible, migrate to **dedicated machine credentials** (client-credentials JWT, mTLS/WS-Security) on a separate URL/chain rather than forcing partners to emulate browser sessions. Still, never force an immediate rewrite if a legacy system lacks a migration path—**keep CSRF protection active** in the meantime.

### 7.4. Conditions When Keeping CSRF on Session-Based SOAP

A browser-facing `POST /ws` endpoint can follow the UI's CSRF policy: **do not ignore SOAP POST**. Add tests:

~~~text
Logged-in browser + valid session + SOAP POST + missing CSRF → 403
Logged-in browser + valid session + SOAP POST + invalid CSRF → 403
Logged-in browser + valid session + SOAP POST + valid CSRF   → reaches authz/SOAP
Anonymous + SOAP POST + forged CSRF                          → never granted permissions
XSD-valid SOAP payload missing CSRF                          → still blocked
~~~

**CSRF tokens do not replace authorization**: a request with a valid token must still be denied if the user lacks permission for the SOAP operation.

## 8. Common Misconfigurations

### 8.1. Disabling CSRF App-Wide Just Because SOAP POST Returned 403

~~~java
// Not recommended when the app also serves UI/session endpoints.
http.csrf(csrf -> csrf.disable());
~~~

Consequence: POSTs changing emails, passwords, or admin state lose CSRF protection even though only one SOAP route needed an exemption. If an application is genuinely a **standalone machine-to-machine API**, disabling CSRF **within that chain** can make sense after threat-model review—never copy that setting to UI chains or claim all endpoints are safe.

### 8.2. Bypassing the Entire Spring Security Filter Chain

~~~java
// Dangerous: NEVER use this to fix SOAP CSRF.
web.ignoring().requestMatchers("/ws/**");
~~~

`WebSecurityCustomizer#ignoring` (or `FilterChainProxy` request ignoring) removes **all Spring Security filters** from that path, not just `CsrfFilter`. That differs sharply from:

~~~java
csrf.ignoringRequestMatchers(soapPost);
~~~

The second preserves authentication, authorization, security headers, and remaining chain controls, skipping **only the CSRF check** on matched requests. Registration syntax for `WebSecurityCustomizer` varies by version; the snippet above illustrates the **anti-pattern**, not a runnable app.

### 8.3. Using `permitAll()` Thinking It Exempts CSRF

~~~java
http.authorizeHttpRequests(auth -> auth
    .requestMatchers("/ws/**").permitAll());
~~~

`permitAll()` is an **authorization rule**, not a `CsrfFilter` bypass. A POST permitted anonymously by authorization **can still get CSRF 403** if it lacks a token. Conversely, combining `permitAll` with CSRF exemption on a side-effecting SOAP endpoint removes both defenses.

**Never use `permitAll()` to "solve" a 403** caused by CSRF or missing permissions. Identify the actual filter/exception first.

### 8.4. Attaching the Exemption to the Wrong Filter Chain

Suppose code defines:

~~~text
@Order(1) uiChain:   anyRequest()
@Order(2) soapChain: securityMatcher("/ws/**")
~~~

Because the first chain matches every request, `soapChain` **is never selected**. Tweaking `csrf.ignoringRequestMatchers` inside `soapChain` has zero effect. Inspect `FilterChainProxy` and `@Order`, and test which chain actually receives the request.

### 8.5. Exempting CSRF Based on a Client-Settable Header

~~~java
csrf.ignoringRequestMatchers(
    request -> "SOAP".equals(request.getHeader("X-Client-Type")));
~~~

`X-Client-Type` proves nothing about caller trust and can be sent by arbitrary clients; if the endpoint accepts cookie credentials or has permissive CORS, this rule strips CSRF on unwanted requests. To separate SOAP from UI, use **endpoint URL/path + method + authentication mechanism**, never a self-declared header alone.

### 8.6. Calling `stateless()` Alone and Assuming CSRF Is Gone

~~~java
http.sessionManagement(session -> session
    .sessionCreationPolicy(SessionCreationPolicy.STATELESS));
~~~

This setting **does not disable `CsrfFilter`**. Nor does it automatically purge every ambient cookie accepted by upstream proxies or custom auth filters. Users can still be authenticated via HTTP Basic or cookies if other filters permit it.

### 8.7. Treating HTTP 403 as a SOAP Fault and Fixing the Wrong Layer

Some SOAP clients wrap 403 inside a transport exception. Engineers hunting XSD, `@PayloadRoot`, or WSS4J certificate issues waste time because the request **never reached the SOAP dispatcher**.

Fix: inspect HTTP status, response content, controlled filter-chain traces, CSRF logs, and matched servlet paths; debug SOAP/Security layers only after confirming the request cleared the filter chain.

## 9. Integrating With WS-Security, mTLS, and Operation Authorization

CSRF is an **HTTP/browser control**, whereas B2B SOAP also relies on WS-Security, TLS, and dedicated permissions.

### 9.1. Recommended Machine-to-Machine Control Flow

~~~mermaid
flowchart TD
    A["Partner POST SOAP"] --> B["HTTPS / mTLS (if required)"]
    B --> C["Spring Security FilterChain"]
    C --> D["Bearer JWT or M2M identity mechanism"]
    D --> E["Scope/role for SOAP endpoint"]
    E --> F["CSRF exemption: exact POST /ws"]
    F --> G["SOAP MessageDispatcherServlet"]
    G --> H["WSS4J Signature, Timestamp, Replay checks"]
    H --> I["XSD validation + JAXB"]
    I --> J["Operation/tenant + business authorization"]
    J --> K["Response/Fault + audit"]
~~~

This is a responsibility model, not a universal filter/interceptor sequence for every Spring-WS deployment. When WS-Security signature is the **primary authentication**, there may be no HTTP Bearer JWT; still guarantee every SOAP operation passes **WSS4J verification and authorization before side effects**. Gateways propagating identity via signed/trusted HTTP headers must prevent header spoofing and verify trust boundaries.

### 9.2. A WS-Security Token Is Not a CSRF Token

| Security Artifact | Layer | What It Protects |
| --- | --- | --- |
| `X-CSRF-TOKEN`/`X-XSRF-TOKEN` | HTTP Servlet / Web security. | Request intent/origin when browsers auto-send credentials. |
| `Authorization: Bearer ...` | HTTP Authentication. | M2M call identity/scope when token is properly validated. |
| mTLS client certificate | TLS handshake. | TLS peer identity once trusted and mapped to permissions. |
| `wsse:UsernameToken` | SOAP Header. | Partial SOAP authentication; needs transport security, password policy, nonce/timestamp, and replay checks. |
| `ds:Signature` | SOAP / WS-Security. | Integrity + signer verification for covered parts. |
| `wsu:Timestamp` | SOAP / WS-Security. | Validity window, assisting replay prevention per policy. |
| `wsa:MessageID` | WS-Addressing. | Message ID/correlation; neither authorization nor a CSRF token. |

Presence of `wsse:Security` does not automatically instruct `CsrfFilter` to skip HTTP POST. When an endpoint exempts CSRF, prove a **separate control genuinely authenticates and authorizes** before business logic runs. Merely seeing a `wsse:Security` header does not prove the server verified signatures or tokens.

### 9.3. Cookies/Sessions Must Not Act as Fallback Auth on the SOAP Chain

When co-hosted with a UI, a SOAP chain can accidentally accept session cookies through shared auth configs or custom filters:

~~~text
SOAP POST with Authorization: Bearer → expected machine identity
SOAP POST with SESSION cookie       → unexpected browser identity
SOAP POST without both              → should be unauthenticated
~~~

A CSRF exemption is justified only when unintended ambient browser credentials are excluded or controlled. **Test that a request carrying a session cookie without a Bearer token** gains zero M2M SOAP access. Likewise with mTLS, verify TLS identity rather than silently falling back to a user session.

### 9.4. Per-Operation Authorization Still Belongs Inside SOAP

Because multiple operations share one endpoint URL, route-level `hasAuthority("SCOPE_soap.invoke")` is too coarse to govern all permissions.

For example:

~~~text
CreateOrderRequest → requires ORDER_CREATE for tenant X
CancelOrderRequest → requires ORDER_CANCEL for tenant X
GetOrderRequest    → requires ORDER_VIEW and ownership/sharing rights
~~~

Those checks live in the service layer or method security via `@PreAuthorize`/`@EnableMethodSecurity` once `Authentication`/`SecurityContext` is wired accurately. With WSS4J identities, principal propagation into Spring `SecurityContext` must be designed and tested—**never assume every SOAP Signature generates an authority-mapped `Authentication`**.

### 9.5. CSRF Exemptions Do Not Relax XML or Replay Protections

Skipping CSRF tokens on SOAP POST **never justifies** dropping:

- Secure XML parsers: disable external entities/DTD/XXE per policy.
- XSD validation using trusted schemas, never trusting client-supplied `xsi:schemaLocation`.
- WS-Security signatures, timestamps, and nonce/replay controls where mandated.
- Rate limiting, request size/MTOM attachment limits, and timeouts.
- Idempotency on side-effecting operations (especially after HTTP timeouts).
- TLS trust/certificate rotation and secret management.

**CSRF, replay, and idempotency are three distinct problems**: CSRF addresses ambient browser credentials; replay addresses message/credential reuse; idempotency addresses business effects when requests repeat. No single control solves all three.

## 10. Mandatory Test Matrix: Verify Both Allow and Deny

A proper security configuration is never just "SOAP POST with JWT returns `200`." Test **requests that must work** and **requests that must be rejected**. Adding CSRF exemptions without negative tests easily drifts out of scope when servlet mappings or chains evolve.

### 10.1. Illustrative Cases for `/ws/*` With JWT and UI Sessions

| Case | HTTP Request | Credential / CSRF | Expected Outcome |
| --- | --- | --- | --- |
| 1 | `POST /ws` | Valid JWT, `SCOPE_soap.invoke`, **no CSRF** | Clears CSRF/authz and reaches SOAP. |
| 2 | `POST /ws/` | Valid JWT, valid scope, **no CSRF** | If handled by the SOAP servlet, clears filters. |
| 3 | `POST /ws` | **No JWT**, no CSRF | Rejected by authentication, **not** by CSRF. |
| 4 | `POST /ws` | Expired/invalid-sig JWT, no CSRF | Never executes business logic. |
| 5 | `POST /ws` | Valid JWT **missing scope** | `403` authorization; never enters SOAP. |
| 6 | `POST /ws` | **UI session cookie only**, no JWT | Never treated as machine identity. |
| 7 | `GET /ws/orders.wsdl` | No JWT | Per `permitAll` example, WSDL downloads; test contract access policy. |
| 8 | `POST /ws/orders.wsdl` | Valid JWT, **no CSRF** | **Must not** match SOAP POST exemption; blocked by CSRF/authz. |
| 9 | `POST /ws/admin/reset` | Valid JWT, no CSRF | Not a valid SOAP endpoint; rejected. |
| 10 | `PUT /ws` | Valid JWT, no CSRF | Excluded from CSRF exemption. |
| 11 | `DELETE /ws` | Valid JWT, no CSRF | Excluded from CSRF exemption. |
| 12 | `POST /account/change-email` | Session user, **no CSRF** | `403` from UI chain CSRF. |
| 13 | `POST /account/change-email` | Session user, **valid CSRF** | Clears CSRF; authorization/business logic still decides. |
| 14 | `POST /admin/action` | Session user lacking admin role, valid CSRF | `403` authorization. |
| 15 | `POST /admin/action` | Has admin role, invalid CSRF | `403` CSRF. |
| 16 | `POST /ws` | Valid JWT, malformed SOAP Envelope XML | HTTP chain passes; SOAP parser/validation rejects per contract. |
| 17 | `POST /ws` | Valid JWT, invalid WS-Security signature | HTTP auth passes; WSS4J **blocks** business execution. |
| 18 | `POST /ws` | Valid JWT, side-effecting payload retried | Executes per idempotency policy; no duplicates. |

**Note:** exact HTTP status codes can vary by `AuthenticationEntryPoint`, `AccessDeniedHandler`, gateway, and Spring Security version. CSRF blocks typically return **403**; unauthenticated resource-server calls typically return **401**. Tests should assert agreed behavior rather than turning every error into HTTP 500 or a SOAP Fault.

### 10.2. Unit-Testing `RequestMatcher` by Servlet Path and Method

This verifies the highest-risk part of an exemption: **which exact requests skip CSRF**. A clean matcher for servlet mapping `/ws/*`:

~~~java
import org.springframework.security.web.util.matcher.RequestMatcher;

public final class SoapMatchers {

    private SoapMatchers() {}

    public static final RequestMatcher SOAP_POST = request ->
        "POST".equals(request.getMethod())
        && "/ws".equals(request.getServletPath())
        && (request.getPathInfo() == null
            || "/".equals(request.getPathInfo()));
}
~~~

Test the matcher with Spring Test and JUnit 5:

~~~java
import org.junit.jupiter.api.Test;
import org.springframework.mock.web.MockHttpServletRequest;

import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;

class SoapMatchersTest {

    private MockHttpServletRequest request(
            String method, String servletPath, String pathInfo) {

        MockHttpServletRequest req =
            new MockHttpServletRequest(method, servletPath);
        req.setServletPath(servletPath);
        req.setPathInfo(pathInfo);
        return req;
    }

    @Test
    void matchesOnlyExactSoapPost() {
        assertTrue(SoapMatchers.SOAP_POST.matches(
            request("POST", "/ws", null)));
        assertTrue(SoapMatchers.SOAP_POST.matches(
            request("POST", "/ws", "/")));

        assertFalse(SoapMatchers.SOAP_POST.matches(
            request("GET", "/ws", null)));
        assertFalse(SoapMatchers.SOAP_POST.matches(
            request("PUT", "/ws", null)));
        assertFalse(SoapMatchers.SOAP_POST.matches(
            request("POST", "/ws", "/orders.wsdl")));
        assertFalse(SoapMatchers.SOAP_POST.matches(
            request("POST", "/ws", "/admin/reset")));
        assertFalse(SoapMatchers.SOAP_POST.matches(
            request("POST", "/account", "/change-email")));
    }
}
~~~

**Limitation:** hand-crafted `MockHttpServletRequest` instances test boolean matcher logic, yet **do not prove your production servlet container computes `servletPath`/`pathInfo` identically**. Pair with integration tests exercising real servlet mappings, app context paths, reverse proxies, and encoded paths/trailing slashes. In Spring Boot tests, test both request filters and servlet dispatch in a representative environment.

### 10.3. Security Integration Tests Must Exercise the Whole Chain

Tools:

- `spring-security-test`: `SecurityMockMvcRequestPostProcessors.csrf()`, `user()`, `jwt()` to simulate auth/CSRF states.
- `MockMvc` or an embedded Servlet container to test `SecurityFilterChain` + SOAP servlet mapping.
- Spring-WS `MockWebServiceClient`/`MockWebServiceServer` for SOAP Bodies, Faults, and WSS4J client/server logic.
- Real HTTP tests through the gateway for TLS/mTLS, CORS/Origin policies, Bearer JWT validation, and end-to-end routing.

Example verifying the UI session remains CSRF-protected:

~~~java
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.user;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

// Inside a test wired with MockMvc and the Spring Security filter chain:
mockMvc.perform(
    post("/account/change-email")
        .with(user("alice")))
    .andExpect(status().isForbidden());
~~~

This is a CSRF boundary test (POST missing token → 403), which does not even require a real controller at `/account/change-email` since the filter runs before the handler; a complete integration test should also verify **POST with a valid CSRF passes the filter** and undergoes controller authorization/logic.

For M2M SOAP, tests with a JWT and no CSRF must prove requests **are not blocked by `CsrfFilter`**, while separately testing XML/WS-Security contracts. Because `spring-security-test`'s `jwt()` helper can **bypass the cryptographic JWT decoder**, keep HTTP integration tests sending real valid/invalid-signature/expired JWTs through a real decoder config.

### 10.4. Testing Ambient Browser Credentials

A worthwhile test suite when co-hosting UI and SOAP:

~~~text
1. POST /ws + UI session cookie only → never authenticated into SOAP
2. POST /ws + valid Bearer token     → authenticates machine identity
3. POST /ws + expired Bearer token   → rejected
4. POST /ui/change + session no CSRF → 403
5. POST /ui/change + valid CSRF      → clears CSRF, still needs authz
6. POST /ws/orders.wsdl              → never treated as SOAP POST
7. POST /ws/unknown                  → receives no CSRF exemption
8. OPTIONS /ws                       → CORS/preflight policy, never loosens auth
~~~

Do not assert HTTP status codes alone: verify **zero side effects** in the DB/queues and no sensitive info in SOAP responses for rejected calls. Bypassing authentication in test helpers easily masks real deployment risks.

### 10.5. Testing Behind Reverse Proxies and Context Paths

An app with context path `/orders` and servlet mapping `/ws/*` may receive:

~~~text
Public URL:  https://api.example.test/orders/ws
Internal:    http://orders-service:8080/orders/ws
ServletPath: /ws
ContextPath: /orders
PathInfo:    null
~~~

Values are illustrative; reverse proxies strip or rewrite prefixes in various ways. A custom matcher checking:

~~~java
request.getRequestURI().equals("/ws")
~~~

can **fail to match** when an app has a context path. Matchers using `servletPath`/`pathInfo` also need live testing because mappings vary. Pay close attention to URL encoding, double slashes, and trailing slashes—never write ad-hoc normalization that silently waives protection on unusual paths.

**Verify under your real container + reverse proxy**, not just Java unit tests.

## 11. Real HTTP Testing and Distinguishing 401, 403, and SOAP Faults

### 11.1. Sample SOAP 1.1 Request

In a test environment, suppose WSDL publishes SOAP endpoint `https://orders.example.test/ws` and operation `CreateOrder` using SOAP 1.1:

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<soap:Envelope
    xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/"
    xmlns:ord="urn:example:orders:v1">
  <soap:Body>
    <ord:CreateOrderRequest>
      <ord:clientOrderId>WEB-20261127-009</ord:clientOrderId>
      <ord:amount>1200000.00</ord:amount>
    </ord:CreateOrderRequest>
  </soap:Body>
</soap:Envelope>
~~~

Save as `create-order.xml`. Send using an authorized test HTTP client:

~~~bash
curl --include --request POST \
  --header 'Content-Type: text/xml; charset=utf-8' \
  --header 'SOAPAction: "urn:example:orders:v1/CreateOrder"' \
  --header 'Authorization: Bearer REPLACE_WITH_VALID_TEST_TOKEN' \
  --data-binary '@create-order.xml' \
  'https://orders.example.test/ws'
~~~

The token here is a **placeholder**, not a real credential. Never record real Bearer tokens in shell history, logs, or docs; use approved CI secret injection. `SOAPAction` and URL must come from the live WSDL. This curl command **does not test CSRF tokens itself**: it verifies an M2M endpoint assumed to have a CSRF exemption.

If sent **without Bearer**:

~~~bash
curl --include --request POST \
  --header 'Content-Type: text/xml; charset=utf-8' \
  --data-binary '@create-order.xml' \
  'https://orders.example.test/ws'
~~~

the sample SOAP chain returns `401` from the resource server. Conversely, with a valid JWT and no CSRF, the request **clears the CSRF filter** yet can still produce a SOAP Fault if XML/WSS4J/business logic fails. **Never equate "no CSRF 403" with "SOAP operation succeeded."**

### 11.2. Classifying Responses by Layer

~~~text
HTTP 401 / 403, Content-Type: application/json or text/html
  → likely authentication/authorization/CSRF/gateway;
     may not contain a SOAP Envelope.

HTTP 500, Content-Type: text/xml, Body has soap:Fault
  → SOAP 1.1 Fault; inspect faultcode/faultstring/detail.

HTTP 200, Body has <CreateOrderResponse> inside SOAP Envelope
  → SOAP transport succeeded; still check business status.

No HTTP response, SSLHandshakeException
  → TLS/transport failure; neither CSRF nor SOAP Fault.
~~~

In SOAP 1.2, media type is typically `application/soap+xml` and Faults use `Code/Reason/Detail`; do not mechanically apply SOAP 1.1 HTTP status rules to every binding. Also distinguish a 403 from an API gateway/WAF from a 403 from Spring's `CsrfFilter` using request IDs, filter-chain logs, and sanitized response metadata.

### 11.3. When You Do Not Need Web Searches or Newer Docs

In a version-pinned project with solid tests, consult **that exact version's Javadoc** and dependency tree. `current` docs can differ across `Spring Security 6.0/6.5/7.x` regarding matcher selection, CSRF token handlers, or Spring MVC integration. Never copy snippets from a newer release without confirming your running version.

## 12. Troubleshooting: Why Does SOAP POST Still Return 403 After Configuring Ignore?

| Symptom | Likely Cause | Investigation Step |
| --- | --- | --- |
| WSDL GET 200, SOAP POST 403 | GET skips CSRF by default, POST needs a token; or POST lacks authority. | Inspect `CsrfFilter`, `AuthenticationEntryPoint`, matched chain, and status/body. |
| `ignoringRequestMatchers` set, yet still CSRF 403 | Matcher misses `servletPath/pathInfo`, request hit another chain, or proxy rewrote path. | Safely log method/`servletPath`/`pathInfo`; inspect filter chain order. |
| Skipping CSRF reveals HTTP 401 | CSRF stopped blocking, but client lacks or sent bad Bearer token. | Check JWT issuer/audience/signature/expiry, header, resource server config. |
| Skipping CSRF reveals HTTP 403 | Authorization missing scope/role, method security, gateway policy, or custom filter. | Check `AccessDeniedHandler` and authority/principal mapping; don't disable more filters. |
| SOAP POST to `/ws/` works, `/ws` fails | Servlet mapping or path normalization differs. | Test trailing slash, WSDL URL, container behavior, and exact endpoint contract. |
| `GET /ws/orders.wsdl` returns 401/403 | WSDL not `permitAll`, hit another SOAP chain, or gateway requires auth. | Confirm whether WSDL is meant to be public and review authz policy. |
| Session UI POST still 403 after `csrf()` | Browser omitted token, token handler/repository mismatch, or session rotated. | Follow version-exact SPA/session docs; verify token header/cookie lifecycle. |
| Browser UI POST **stops** returning 403 when token missing | App-wide `csrf.disable()`, overly broad exemption, or request hit another chain. | Run UI/session negative tests; audit `csrf.disable()` and `web.ignoring()`. |
| Cookie-only UI request invokes SOAP without JWT | SOAP chain allows ambient auth fallback or chains/matchers overlap. | Isolate identity mechanisms; check `SecurityContext`, session filters, gateway headers. |
| WSS4J signature fails while HTTP auth passes | WS-Security and Spring Security HTTP auth are two separate layers. | Inspect SOAP security interceptor/actions/certs/trust; verify business logic skipped. |
| HTTP 403 body is HTML/JSON, not SOAP XML | Blocked before dispatcher or at gateway. | Check `Content-Type`, sanitized response body, request ID, Servlet filters. |
| SOAP Fault Sender/Client 500 | SOAP message parsed; likely XML/WSS4J/endpoint failure. | Check SOAP Fault code, detail, WSDL/XSD, security policy. |
| SOAP 1.2 `application/soap+xml` receives 415 | SOAP version/binding mismatch before or after filters. | Check `MessageFactory`/WSDL and HTTP `Content-Type`; do not confuse with CSRF. |
| `@Endpoint` is never invoked | CSRF, auth, routing, XML parser, or SOAP mapping rejected upfront. | Trace layer by layer from `FilterChainProxy` to `MessageDispatcherServlet`. |
| Backend works, yet browsers can POST too | Endpoint exposed to browsers where CORS/cookies/mTLS create risk. | Review browser credential threat model, `SameSite`, `Origin`, strict content type, chains. |
| `MockWebServiceClient` passes, HTTP integration gets 403 | Spring-WS mock skips `springSecurityFilterChain` and real proxies. | Run MockMvc with filters / embedded HTTP container / network tests. |
| Matcher behaves differently after Spring Security upgrade | `RequestMatcher` selection, servlet mapping, or URL normalization changed. | Check exact version Javadoc, `servletPath/pathInfo`, and negative tests. |

### 12.1. `MissingCsrfTokenException` vs. `InvalidCsrfTokenException`

Spring Security may raise `MissingCsrfTokenException` when no token is supplied and `InvalidCsrfTokenException` when the token fails verification. Client-facing output may simply be HTTP 403.

**Never return stack traces or token values to partners.** In access-controlled logs, record only metadata such as:

~~~text
event=HTTP_REQUEST_DENIED
layer=SPRING_SECURITY
reason=CSRF_MISSING
method=POST
servletPath=/account
pathInfo=/change-email
requestId=req-73a
principalType=SESSION_USER
status=403
~~~

This log is **illustrative**, not default framework output. Never log raw JWTs, session cookies, CSRF tokens, SOAP Bodies, WS-Security UsernameTokens, client private keys, or full secret-bearing headers.

### 12.2. When to Use Security Tracing

In test/staging environments, enabling Spring Security loggers helps pinpoint which filter chain matched and why a request was denied. However, DEBUG/TRACE can emit high log volumes and sensitive metadata; never leave it on unconditionally in production.

Suggested workflow:

1. Reproduce with both an **allowed request and a denied request** in tests.
2. Check HTTP method, public URI, `contextPath`, `servletPath`, and `pathInfo`.
3. Identify which `SecurityFilterChain` was selected and the chain order.
4. Determine whether 403 came from `CsrfFilter`, authorization, gateway, or WS-Security.
5. Inspect tokens/credentials **without logging raw secrets**.
6. If the exemption missed, narrow/fix the matcher as tightly as possible.
7. Re-run negative tests on UI/WS endpoints and live tests through the servlet/proxy.
8. Confirm SOAP requests reach the dispatcher and operations enforce business authorization.

### 12.3. Fixing 403 at the Right Layer

~~~mermaid
flowchart TD
    A["SOAP POST fails"] --> B{"HTTP response present?"}
    B -- "No" --> C["TLS/DNS/network/sender: not CSRF"]
    B -- "Yes" --> D{"HTTP status 403?"}
    D -- "No" --> E["Inspect status and SOAP response/Fault per layer"]
    D -- "Yes" --> F{"Rejected by CsrfFilter?"}
    F -- "Yes" --> G{"Ambient-auth browser client?"}
    G -- "Yes" --> H["Keep CSRF, provision token properly"]
    G -- "No; verified M2M" --> I["Narrow method + URL + chain; keep authn/authz"]
    F -- "No" --> J["Authorization/gateway/custom filters/WS-Security"]
    H --> K["Run positive + negative tests"]
    I --> K
    J --> K
~~~

**Never make `csrf.disable()` your first troubleshooting step.** Identify the client type and error source before touching configuration.

## 13. Practical Scenarios With Answers

### Scenario A — Java SOAP Client Gets 403 While WSDL Download Works

A `WebServiceTemplate` client fetches `GET /ws/orders.wsdl` cleanly, yet sending `POST /ws` with a valid SOAP Body returns 403. The backend uses machine bearer JWTs.

**Answer:** First confirm 403 comes from `CsrfFilter` rather than a missing scope or gateway rule. If the SOAP chain genuinely accepts only backend-sent Bearer tokens with no cookie/session fallback, apply `csrf.ignoringRequestMatchers(soapPost)` for **that exact POST endpoint**. Keep requiring JWT + scopes, and test WSS4J/XSD downstream of HTTP filters.

### Scenario B — Developer Disables CSRF App-Wide

An app hosts both `/ws` SOAP services and admin pages using `JSESSIONID`. To fix SOAP 403, a developer adds `http.csrf(csrf -> csrf.disable())` on the single chain.

**Answer:** Replace with a narrow exemption strictly for M2M SOAP POST **after confirming SOAP rejects UI session credentials**, or split SOAP and UI chains. Keep CSRF on the UI; verify `POST /admin/action` with a valid session and missing CSRF still returns 403.

### Scenario C — Accepts Bearer JWT yet Still Accepts Session Cookies

An app advertises its SOAP endpoint as a stateless API, yet a custom authentication filter still falls back to `JSESSIONID` if the Bearer header is missing.

**Answer:** Calling the endpoint "stateless" **does not eliminate ambient credentials**. To safely exempt CSRF, separate credential acceptance: SOAP accepts only machine credentials per policy with zero UI-session fallback. If browser cookie auth remains allowed, keep CSRF tokens and browser defenses.

### Scenario D — Exempting CSRF via the `SOAPAction` Header

To leave the UI untouched, code ignores CSRF whenever an HTTP `SOAPAction` header exists. Any untrusted form/client can attach that header.

**Answer:** Never use a self-asserted header as a security boundary. Match on **servlet path + HTTP method + security chain**, and keep verifying credentials and authorization. `SOAPAction` is for routing/binding, not proving authentication.

### Scenario E — SOAP POST Missing JWT Returns 401 After Fixing CSRF

Before the change, a request missing both Bearer and CSRF returned 403. After adding the targeted CSRF exemption, it returns 401.

**Answer:** That **can be the exact right signal**: the request cleared the CSRF check, and JWT authentication properly rejected the anonymous caller. Never change it to `permitAll()` just to get 200. Ensure the caller supplies a valid JWT.

### Scenario F — WSDL Exposed Publicly

After deployment, `GET /ws/orders.wsdl` is publicly accessible while company policy restricts contracts to partners.

**Answer:** CSRF is unrelated here because normal GETs do not require tokens. Apply **authorization/network exposure policies** to the WSDL. Replace `permitAll()` with an explicit scope/allowlist, or distribute static WSDLs via authenticated channels. Never try turning CSRF onto GET to solve WSDL read authorization.

### Scenario G — Browser JavaScript Must Call SOAP With a Session

An internal portal sends SOAP POSTs from JavaScript using session cookies. The team wants to drop CSRF because payloads are XML and CORS is enabled.

**Answer:** **Keep CSRF** and implement the token flow using `CsrfTokenRepository`/`CsrfTokenRequestHandler` for your Spring Security version. `SameSite`/CORS play supporting roles but do not replace CSRF tokens. To switch to M2M, redesign origins/credentials/endpoints rather than relying on `Content-Type`.

### Scenario H — Request Missing CSRF Never Hits Endpoint; Dev Rotates WSS4J Certificates

In production, a SOAP client reports 403. A developer rotates WSS4J certificates and tweaks XML signatures, yet the failure persists.

**Answer:** Inspect the HTTP response `Content-Type` and Spring Security filter chain first. When `CsrfFilter` rejects, the WSS4J interceptor **never executed**. Debug certificates only after confirming the failure stems from WS-Security or TLS; key rotation never fixes CSRF.

### Scenario I — Ignore Matcher Uses Right Path on the Wrong Chain

The app has `@Order(1) uiChain` matching all requests, followed by `@Order(2) soapChain` matching `/ws/**`. Even though `soapChain` exempts CSRF properly, SOAP still returns 403.

**Answer:** The first chain **captures every request**, so `soapChain` is never reached. Move the SOAP chain with its specific `securityMatcher` ahead of the UI catch-all, verify `FilterChainProxy`, and re-run all authorization/CSRF tests.

### Scenario J — SOAP POST Works Without Operation Authorization

The SOAP route requires `soap.invoke`, and a caller holding that scope sends `CancelOrderRequest` for another tenant's order. Endpoint mapping matches the Body QName and invokes the method.

**Answer:** A CSRF exemption addresses only HTTP browser risks; **operation/tenant authorization** remains mandatory. Service methods must verify ownership, tenant, and granular scopes, plus WS-Security signatures if contracted. Never assume JAXB validation or `@PayloadRoot` authorizes canceling an order.

### Scenario K — Valid Proxied SOAP Request Misses Matcher

The public URL has prefix `/orders/ws`, and the proxy forwards to servlet `/ws/*`. A developer checks `getRequestURI()=="/ws"` and wonders why SOAP POST still returns 403.

**Answer:** `getRequestURI()` may include `contextPath`, whereas `getServletPath()`/`getPathInfo()` follow the container's servlet mapping. Inspect and test against the real path instead of fragile prefix string manipulation.

### Scenario L — Sending the CSRF Token Inside a SOAP Header

A browser client places `<app:CsrfToken>abc...</app:CsrfToken>` inside the SOAP Header, yet Spring Security still returns 403.

**Answer:** Spring's `CsrfFilter` reads tokens via `CsrfTokenRequestHandler` from HTTP headers/parameters by default, never parsing custom SOAP Headers. Send the token in the expected **HTTP header** alongside the matching session/repository; avoid turning `CsrfFilter` into an XML parser.

## 14. Review Process Before Approving a CSRF Exemption

A sound security change documents **rationale**, **scope**, and **test evidence** in code review. Follow this sequence:

### 14.1. Step 1 — Capture Baseline State

Record:

~~~text
Spring Security version: 6.x (verify exact patch version)
Spring Web Services version: 4.x (verify exact version)
HTTP servlet mapping: /ws/*
SOAP POST endpoint: /ws, /ws/
WSDL GET endpoint: /ws/orders.wsdl
UI endpoints: /account/**, /admin/**, /login
SOAP auth: JWT Bearer only (example)
UI auth: form login + session
WS-Security policy: Signature/Timestamp if applicable
Proxy context path: /orders or per environment
~~~

This is a **checklist template for live facts**, not an output from checking the current repo. If SOAP accepts cookies, browser Basic, or other ambient auth, **conditions are not met** to approve an M2M exemption.

### 14.2. Step 2 — Prove the Matcher Matches Only Intended Requests

For `/ws/*`, test:

~~~text
Allowed for CSRF exclusion:
  POST /ws              yes
  POST /ws/             yes

Not excluded:
  GET  /ws              no exemption needed by default
  POST /ws/orders.wsdl  no
  POST /ws/admin/reset  no
  PUT  /ws              no
  POST /account/change  no
~~~

Do not rely solely on documented URL strings; test actual **`servletPath/pathInfo`**, context paths, and proxy rewrites. If the endpoint moves to another URL, update code and tests **together** rather than widening to `/ws/**` "for convenience."

### 14.3. Step 3 — Prove Authentication and Authorization Still Enforce

After exempting SOAP POST from CSRF, verify:

- Missing Bearer → rejected.
- Invalid/expired Bearer → rejected.
- Bearer missing scope → rejected.
- UI session cookie without Bearer → rejected.
- Bearer with valid scope → enters SOAP dispatcher without bypassing XSD/WSS4J.
- Valid endpoint scope lacking operation/tenant permission → rejected by business authorization.
- Replayed/duplicate requests → zero side effects beyond idempotency policy.

When SOAP authenticates solely via WS-Security at the SOAP layer, prove that **improperly signed requests** are always rejected before business logic runs. Such setups often require extra gateway/network constraints and thorough testing because HTTP authorization may not know the principal until WSS4J inspects the Envelope.

### 14.4. Step 4 — Prove the Web Application Remains Unaffected

Minimum checks:

~~~text
UI POST + session + missing CSRF   -> 403
UI POST + session + invalid CSRF   -> 403
UI POST + session + valid CSRF     -> clears CSRF, still needs authz
Admin POST + valid CSRF + no role  -> 403
SOAP URL outside target matcher    -> receives no exemption
~~~

If a test that previously returned CSRF 403 stops doing so, the exemption or filter chain likely widened accidentally. **Never treat a passing SOAP integration test as sufficient proof on its own.**

### 14.5. Step 5 — Rollout and Monitoring

Monitor safely:

| Metric / Log Event | Purpose |
| --- | --- |
| HTTP 401 on SOAP endpoint | Missing/invalid auth, token lifecycle issues. |
| HTTP 403 by CSRF vs. authz layer | Confirms requests and browser routes stay protected. |
| Security/validation SOAP Faults | Tracks WSS4J/XSD failures downstream of HTTP filters. |
| SOAP POSTs missing Bearer | Flags misconfigured clients or anomalous probing. |
| Missing/invalid CSRF on UI | Flags broken browser integrations or suspicious activity. |
| Endpoint match anomalies | Flags new paths falling outside approved matchers. |
| Certificate/JWT key rotation failures | Separates TLS/identity issues from CSRF. |

Never log raw JWTs, CSRF tokens, session IDs, certificate private keys, SOAP Envelopes with PII, or WS-Security credentials. Always keep a **config rollback** path during rollouts and compare against baseline tests beforehand.

## 15. End-of-Lesson Checklist

| Question | Passing Criterion |
| --- | --- |
| Client type identified accurately? | Distinguishes cookie/session browsers from M2M backends. |
| Ambient credentials ruled out? | Exempted SOAP routes never auto-accept browser cookies/Basic credentials. |
| CSRF risk thoroughly evaluated? | Never relies solely on XML `Content-Type`, CORS, or `SameSite`. |
| SOAP URLs clearly separated? | Distinguishes `POST /ws` from `GET /ws/orders.wsdl` and other URLs. |
| Exemption tightly scoped? | Matcher checks **POST + exact servlet path/pathInfo** and is tested. |
| Not disabled app-wide? | UI/admin/session chains keep `CsrfFilter` active. |
| Security filters not bypassed? | Never uses `web.ignoring()` to fix SOAP 403. |
| `SecurityFilterChain` order right? | SOAP chain precedes UI catch-all; fallback covers all remaining paths. |
| Matcher APIs distinguished? | `securityMatcher` selects the chain; `requestMatchers` in authz and CSRF have distinct roles. |
| `permitAll` not misused for 403? | Authorization still mandates principals/scopes/operation permissions. |
| `STATELESS` understood properly? | `STATELESS` neither replaces CSRF threat modeling nor disables cookie auth automatically. |
| Browser SOAP protected? | If session cookies are used, version-accurate CSRF token/repository/handler are intact. |
| WSDL access policy clear? | Public vs. private is an authorization decision, not a CSRF question. |
| WS-Security remains active? | WSS4J Signature/UsernameToken/Replay/Timestamp verified when contracted. |
| TLS/mTLS and JWT verified? | Chain/hostname trust, JWT issuer/audience/expiry/scope enforced without logging secrets. |
| Per-operation authorization? | `CreateOrder`/`CancelOrder` and tenant/resource permissions enforced. |
| Matcher unit tests pass? | Exact paths, trailing slashes, methods, and alternate `pathInfo` tested. |
| HTTP integration tests pass? | Servlet path/`contextPath`/proxy, authenticated SOAP requests, and 401/403 verified. |
| Negative UI tests pass? | Session POST without CSRF still returns 403 after SOAP changes. |
| SOAP Faults classified? | HTTP 403 from filters never confused with `soap:Fault` from WSS4J/XSD. |
| Safe logging/monitoring? | Correlation IDs and error categories logged without exposing tokens/Bodies. |
| Upgrade/rollback plan ready? | Spring Security matchers and CSRF token handlers re-tested after upgrades. |

### 15.1. Review Questions

1. Why does Spring Security's CSRF filter block a SOAP POST even when the XML Body is XSD-valid?
2. How does an HTTP 403 from `CsrfFilter` differ from a SOAP Fault from `Wss4jSecurityInterceptor`?
3. Why doesn't a successful WSDL GET prove SOAP POST is permitted?
4. What are the two minimum criteria of a narrow CSRF ignore matcher? What else must still be verified?
5. Why shouldn't a SOAP endpoint accepting session cookies skip CSRF just because it uses `Content-Type: text/xml`?
6. How do `http.securityMatcher`, `csrf.ignoringRequestMatchers`, and `authorizeHttpRequests.requestMatchers` differ?
7. How do `csrf.disable()` and `web.ignoring()` differ in terms of bypassed filter protections?
8. What must happen when a UI form POST has a valid user session but no CSRF token?
9. Does `SessionCreationPolicy.STATELESS` by itself make CSRF protection unnecessary?
10. When can a CSRF exemption be considered for M2M SOAP?
11. How does a browser-carried JWT in a cookie differ from a backend-injected JWT in `Authorization`?
12. If Spring-WS sends a valid SOAP Signature yet HTTP 403 occurs before the servlet, will tweaking WSS4J fix it?
13. Why doesn't `permitAll()` automatically fix a CSRF 403?
14. Why shouldn't all `/ws/**` requests be unconditionally exempted from CSRF?
15. Which negative tests prove UI/session routes remain safe after adding a SOAP exemption?
16. Can a URL-narrow exemption still be dangerous if the SOAP endpoint accepts browser cookie credentials?
17. Does Spring Security's JWT test helper verify real JWT signatures, issuers, and audiences?
18. If a reverse proxy alters the context path, which attributes must be checked before editing matchers?

## 16. Official References

Always verify against your **resolved Spring Security/Spring-WS version** rather than reading docs for newer releases in place of the JARs actually running:

- **Spring Security — [CSRF protection (Servlet)](https://docs.spring.io/spring-security/reference/servlet/exploits/csrf.html)**: CSRF threat model, token repository/request handler, ignoring paths, and SPA integration.
- **Spring Security 6.5 — [CsrfConfigurer Javadoc](https://docs.spring.io/spring-security/reference/6.5/api/java/org/springframework/security/config/annotation/web/configurers/CsrfConfigurer.html)**: `ignoringRequestMatchers(RequestMatcher...)` and `requireCsrfProtectionMatcher`.
- **Spring Security — [Java configuration and multiple SecurityFilterChain](https://docs.spring.io/spring-security/reference/servlet/configuration/java.html)**: `securityMatcher`, `requestMatchers`, `@Order`, filter chains, and fallbacks.
- **Spring Security — [Authentication/Authorization architecture](https://docs.spring.io/spring-security/reference/servlet/architecture.html)**: filter pipeline and filter-chain responsibilities.
- **Spring Security 6.5 — [CSRF reference](https://docs.spring.io/spring-security/reference/6.5/servlet/exploits/csrf.html)**: cookie/session/SPA CSRF token considerations.
- **Spring Security — [Spring Security Test, Servlet testing](https://docs.spring.io/spring-security/reference/servlet/test/index.html)**: `MockMvc`, `csrf()`, `user()`, and authentication test support.
- **Spring Web Services — [Reference 4.1.4](https://docs.spring.io/spring-ws/docs/4.1.4/reference/html/)**: `MessageDispatcherServlet`, WSDL GET, SOAP POST, SOAP endpoints/interceptors.
- **Spring Web Services — [MessageDispatcherServlet Javadoc 4.1.4](https://docs.spring.io/spring-ws/docs/4.1.4/api/org/springframework/ws/transport/http/MessageDispatcherServlet.html)**: servlet routing and lifecycle.

Documentation may differ between Spring Security 6.x and 7.x on matcher selection, default token handlers, and DSL APIs. For any specific system exercise, inspect the **dependency tree** and test live requests through your actual `SecurityFilterChain`/`MessageDispatcherServlet`.

### Takeaways

- **SOAP POST is an HTTP POST:** Spring Security's `CsrfFilter` can require a token before Spring-WS reads the SOAP Body; that is often why WSDL GET succeeds while SOAP POST returns 403.
- **Never disable CSRF app-wide just to fix SOAP 403.** Consider exemptions strictly for **machine-to-machine endpoints free of ambient browser credentials**, matched by **exact HTTP method + URL/servlet mapping**.
- **A CSRF exemption is not an authentication/authorization exemption.** Keep JWT/mTLS/WS-Security, operation/tenant permissions, XML validation, and replay/idempotency policies intact.
- **If SOAP clients are browsers using session cookies, keep CSRF tokens** and configure the version-appropriate repository/request handler. Custom SOAP Headers are not automatically treated as HTTP CSRF tokens by Spring Security.
- **`securityMatcher`, `ignoringRequestMatchers`, `requestMatchers`, and `web.ignoring()` differ**; wrong filter-chain ordering or matchers cause both false 403s and unintended exposures.
- **Test both allow and deny paths.** Valid JWT SOAP POSTs clear CSRF; unauthenticated/unauthorized SOAP POSTs, tokenless UI POSTs, and non-exempted URLs/methods remain blocked per policy.
- **HTTP 401/403 and SOAP Faults belong to different layers.** Inspect responses, filter chains, servlet paths, and WSS4J before tweaking certificates, XSDs, or sensitive debug logs.
