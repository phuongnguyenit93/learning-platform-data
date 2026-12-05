# Stateless Applications and Credential Sources Browsers Can Still Send Automatically

## Lesson Objectives

In the **CSRF for SPA and API** chapter of the **SPRING_SECURITY_HTTP_PROTECTION** module, a common misconception often leads to flawed security configurations: "An API that creates no server-side session (**stateless**) definitely does not need CSRF protection." That conclusion is **incorrect**. An application may store zero login sessions on the backend while the browser still **automatically sends credentials** with requests, such as a JWT inside a cookie. In that case, an external website can abuse the browser's authenticated state to trigger unintended actions.

This lesson explains the difference between **server-side authentication state** and **how the browser delivers credentials**, presents automatic authentication sources, shows how to evaluate CSRF in SPA/API architectures, covers **Spring Security Servlet** and **Spring Security WebFlux (Reactive)** configurations, along with tests and conflict diagnostics involving CORS, security headers, CSP, HSTS, HTTP firewall, and session protection.

After this lesson, you will be able to:

- Prove why **stateless does not equal immune to CSRF** using a JWT-in-cookie example.
- Classify session cookies, JWT cookies, HTTP Basic, SSO, mTLS, and Bearer headers by whether the browser sends them automatically.
- Evaluate a dangerous endpoint based on **actual authentication paths**, cookie policy, origin/site, and server behavior.
- Conditionally keep or omit CSRF checks across Servlet and Reactive **SecurityFilterChain** configurations.
- Test missing, invalid, and valid token scenarios as well as overlooked cookie authentication paths.

## 1. Stateless Describes the Server; CSRF Describes Browser Behavior

**Stateless authentication** typically means the backend does not store a per-client login session record between requests. Each request carries enough information for the server to verify it, such as a signed JWT or an opaque access token checked against an authorization server.

**CSRF (Cross-Site Request Forgery)** occurs when an attacker tricks **an authenticated user's browser** into sending a request the user did not intend to perform. CSRF exploits the gap between:

- **An authenticated request**: the backend receives valid credentials.
- **An intentional user-initiated request**: the operation genuinely originates from a trusted UI/interaction flow.

A session cookie can make a request authenticated without proving intent. A stateless JWT cookie does the exact same thing.

### 1.1. Example: Stateless JWT in a Cookie

Suppose the API **https://api.example.com** validates JWTs signed by the system and has no session table. After login, the server issues:

~~~http
HTTP/1.1 200 OK
Set-Cookie: AUTH_TOKEN=eyJ...; Path=/; HttpOnly; Secure; SameSite=None
Content-Type: application/json

{"message":"signed in"}
~~~

On subsequent requests, the browser may automatically send the cookie depending on cookie rules and browser policies:

~~~http
POST /api/payment-methods HTTP/1.1
Host: api.example.com
Cookie: AUTH_TOKEN=eyJ...
Content-Type: application/x-www-form-urlencoded

methodId=new-default
~~~

The backend only needs to **verify the JWT's signature, expiration, issuer, audience, and authorities**, without reading a session from a database. Yet if a malicious site causes the browser to send a POST with the cookie attached, the backend still sees a valid JWT. **This is CSRF in a stateless system.**

If the cookie uses **SameSite=None**, the browser can send it in many permitted cross-site contexts; if it uses **Lax/Strict**, the sending scope is narrower. Even so, the SameSite attribute does not replace verifying user intent in all scenarios, especially across different origins on the same site.

### 1.2. Comparison with Bearer Tokens Sent by JavaScript

An SPA holding an access token in memory can call:

~~~javascript
await fetch("https://api.example.com/api/payment-methods", {
  method: "POST",
  credentials: "omit",
  headers: {
    "Content-Type": "application/json",
    Authorization: "Bearer " + accessToken
  },
  body: JSON.stringify({ methodId: "new-default" })
});
~~~

If the backend **only** accepts **Authorization: Bearer** and accepts no cookie or browser-managed mechanism for authentication, a cross-origin page cannot read the SPA's token and cannot forge an authenticated request merely by submitting a form. In this case, traditional CSRF is usually not the primary threat. However, XSS, token leakage, and authorization flaws remain critical risks.

| Property | JWT stored in cookie and API reads cookie | JWT sent by JS in Bearer header |
| --- | --- | --- |
| Does the server need to store a session? | Possibly **no** | Possibly **no** |
| Can the browser automatically send credentials? | **Yes**, if the cookie matches | **Cannot automatically grab** the Bearer token held in the SPA |
| Does a forged HTML form have credentials ready? | May carry the cookie | Does not have the Bearer header actively set by the SPA |
| Is CSRF possible? | **Yes** | Typically no, if genuinely Bearer-only |
| Primary protection concerns | CSRF, cookie policy, XSS, JWT validation, authorization | XSS, token protection, JWT validation, authorization, CORS |

**The deciding line is the channel delivering credentials to the API, not whether the JWT is stateful or stateless.**

## 2. Authentication Sources Browsers Can Send Automatically

Not every application uses cookies. Browsers, operating systems, and proxies sometimes participate in authentication in ways JavaScript cannot directly control.

| Authentication Source | Request Generation Mechanism | When Must CSRF Be Evaluated? |
| --- | --- | --- |
| **JSESSIONID** or framework session cookie | Browser sends cookie based on domain, path, SameSite, Secure, and request type | When the API accepts session cookies to execute operations |
| **JWT/access token in a cookie** | Browser sends cookie; backend verifies JWT statelessly | When the cookie suffices to authenticate state-changing endpoints |
| **Refresh token in an HttpOnly cookie** | Browser may send it to refresh/rotate/logout endpoints | When cookie-based endpoints alter authentication state or other behavior |
| **Cached HTTP Basic / Digest** | Browser may reuse saved credentials within a protection space | When the app relies on browser-managed auth for state-changing requests |
| **Kerberos/Negotiate SSO** | Browser/OS may automatically negotiate with trusted origins per policy | When the server allows actions based solely on automatically sent SSO |
| **TLS client certificates (mTLS)** | Browser may present a selected certificate to a requesting server, subject to policy | When the backend treats mTLS identity as sufficient for browser-triggered actions |
| **Cookie at reverse proxy/BFF** | Proxy validates the cookie and forwards identity/credentials to backend | When the backend is stateless yet the browser still authenticates to the proxy via cookie |
| **Bearer token actively added in JavaScript** | SPA code explicitly sets **Authorization: Bearer ...** | Traditional CSRF is typically low if no automatic fallback authentication exists |

Mechanisms like **HTTP Basic, Negotiate, and mTLS** depend on browser, environment, and deployment policies; do not assume every browser always sends them automatically on every cross-origin request. Observe actual requests and reproduce behavior in a test environment.

### 2.1. Stateless Backend Behind a Cookie-Authenticated Gateway

A common architecture:

~~~mermaid
flowchart LR
    A["SPA in browser"] -->|"Login cookie"| B["Gateway / BFF"]
    B -->|"Identity header or internal access token"| C["Stateless API"]
    D["External site"] -.->|"Request may carry cookie"| B
    B --> E{"Check CSRF and origin policy"}
    E -->|"Valid"| C
    E -->|"Invalid"| F["Reject request"]
~~~

The internal API may receive a Bearer token from the gateway and hold no sessions at all. Yet if the gateway grants access based solely on an automatically sent cookie, **the CSRF defense boundary must sit at browser → gateway**, before the gateway issues internal credentials or executes actions. You cannot declare safety merely because downstream Java code does not read cookies.

### 2.2. “Having an Authorization Header” Is Still Not Enough

The **Authorization** header supports multiple schemes:

~~~http
Authorization: Basic YWxpY2U6cGFzc3dvcmQ=
~~~

or:

~~~http
Authorization: Bearer eyJ...
~~~

For Basic/Digest, the browser can manage credentials after the user logs in. For Bearer added explicitly by an SPA, the browser does not automatically pull values from SPA memory to attach to another site's requests. Thus, check **who creates the header** and **whether the server accepts alternative login paths**.

## 3. Distinguishing Origin, Site, SameSite, and Fetch Credentials

To determine whether the browser sends cookies, distinguish:

- **Origin** = scheme + host + port, e.g., **https://app.example.com:443**.
- **Site** under the schemeful SameSite model typically considers scheme and registrable domain. Two subdomains **app.example.com** and **api.example.com** can be **cross-origin yet same-site**.
- **SameSite** is a cookie policy tied to same-site vs. cross-site context.
- **Fetch credentials mode** controls sending browser credentials and accepting credentials in responses; it is a **JavaScript caller-side** setting, not a property of JWT.

| Call Path | Cross-origin? | Usually same-site? | Cookie Consequence |
| --- | --- | --- | --- |
| **https://app.example.com** → **https://app.example.com** | No | Yes | Fetch's default **same-origin** can send matching cookies |
| **https://app.example.com** → **https://api.example.com** | Yes | Yes | Usually requires **credentials: "include"** for fetch to send cookies; SameSite=Lax does not block merely for different subdomains |
| **https://evil.example.com** → **https://api.example.com** | Yes | Yes | If a subdomain is untrusted, SameSite does not form a complete boundary |
| **https://attacker.test** → **https://api.example.com** | Yes | No | Lax/Strict cookies block many contexts; None cookies depend on browser, request type, and third-party cookie policies |

### 3.1. Which Cookie Attributes Matter?

| Cookie attribute | Meaning | What It Cannot Solve |
| --- | --- | --- |
| **HttpOnly** | JavaScript cannot read the cookie via **document.cookie** | Browser can still automatically send the cookie per policy |
| **Secure** | Only sent over secure connections per browser behavior | Does not prove the user intentionally initiated the request |
| **SameSite=Strict** | Strongly restricts cookies in cross-site contexts | Does not distinguish trusted from untrusted origins within the same site |
| **SameSite=Lax** | Restricts many unsafe cross-site requests | Certain top-level GET navigations still carry cookies; GET must not have side effects |
| **SameSite=None; Secure** | Allows cookies in cross-site contexts per browser policy | Can expand the CSRF surface and remains subject to third-party cookie blocking |
| **Domain** and **Path** | Limits the scope where the browser sends the cookie | Cookies with a Domain shared across subdomains can increase cookie injection risk |

Authentication cookies should use **Secure**, **HttpOnly**, and an appropriate SameSite policy; consider host-only cookies and the **__Host-** prefix (requiring Secure, Path=/, and no Domain attribute) when compatible with the architecture. Never set **HttpOnly=false** on authentication cookies just because an SPA needs a CSRF token.

### 3.2. SameSite=Lax Is Not the Only Defense

With **SameSite=Lax**, many cross-site POSTs will not send cookies, yet certain top-level GET navigations still can. If the application creates orders, deletes accounts, changes emails, or triggers transfers via **GET**, CSRF can still occur even with Lax cookies. Additionally, **same-site does not mean same-origin**: a compromised subdomain can sit on the same site as the API.

In practice, browsers also vary regarding cookies omitting SameSite, default Lax behavior, and grace periods shortly after a cookie is set. Therefore, **test actual behavior** rather than relying solely on assumptions.

## 4. What Role Do CORS and JSON Play in Assessment?

CORS controls whether JavaScript from another origin can **send/read requests under browser rules**. CSRF focuses on whether an attacker can make the browser **execute an authenticated action**, typically without needing to read the response.

- An **HTML form** can send a POST with simple body types without a CORS preflight.
- Fetch sending **Content-Type: application/json** or custom headers like **X-CSRF-TOKEN** from another origin typically triggers an **OPTIONS preflight**.
- CORS rejecting preflight can block the actual request along that path, but the API must still reject unauthorized requests via authentication, authorization, and CSRF where needed.
- If a "JSON API" backend also accepts **application/x-www-form-urlencoded**, **multipart/form-data**, or **text/plain** and parses the payload, an attacker page can choose a request format that skips preflight.
- **Correct CORS** does not force the browser to send cookies blocked by SameSite, Domain, Path, Secure, or third-party cookie policies.
- **Overly permissive CORS**, especially uncontrolled Origin reflection combined with allowing credentials, can expose data to untrusted origins; never use it to "fix" login issues.

Illustrative example in an environment you are authorized to test:

~~~html
<!-- Feasible to send the request; whether it is exploitable
     depends on cookie policy, body types the API accepts, and CSRF checks. -->
<form action="https://api.example.com/api/preferences" method="post">
  <input type="hidden" name="publicProfile" value="true">
  <button type="submit">Submit</button>
</form>
~~~

If a stateless app reads a JWT from a cookie and accepts **form bodies**, this form can trigger an authenticated action in contexts where the browser sends the cookie. If the API **only** accepts JSON and has no alternative path, the form will fail the contract; that is a helpful defense layer, though **it does not prove the entire API is immune to CSRF**.

## 5. Decision Flowchart: When Must CSRF Be Kept?

~~~mermaid
flowchart TD
    A["State-changing endpoint?"] -->|No| B["Read-only GET/HEAD with no side effects"]
    A -->|Yes| C{"Browser auto-sends credentials accepted by server?"}
    C -->|"Yes: JWT/session cookie, Basic, SSO, mTLS, gateway cookie"| D["Evaluate CSRF and enable proper protection"]
    C -->|"No: only client-attached Bearer header"| E["Traditional browser CSRF generally does not apply"]
    D --> F["CSRF token / Origin / SameSite / testing"]
    E --> G["JWT validation / authorization / XSS prevention"]
    C -->|"Multiple auth paths"| H["Separate routes/chains or protect auto-credential path"]
    H --> D
~~~

Assessment questions for a specific route:

1. **Who authenticates the request?** Spring Security, API gateway, reverse proxy, BFF, a custom filter, or an SSO system? Inspect the entire path.
2. **Are any credentials auto-attached?** Session cookie, JWT cookie, refresh cookie, cached Basic, client certificate, or SSO.
3. **What does the endpoint mutate?** POST/PUT/PATCH/DELETE, login/logout, refresh token rotation, config changes, account updates; watch for state-changing GETs.
4. **Which browsers/policies apply?** SameSite, cookie scope, HTTPS, Fetch credentials, navigations/forms, subdomain policies, and third-party cookies.
5. **Is there proof of intentionality?** Session-bound CSRF token or well-hardened double-submit mechanism, Origin/Referer checks, Fetch Metadata, and strict Content-Type contracts.
6. **Does the system have fallback paths?** Bearer is preferred, yet when Bearer is absent does the backend accept a cookie? Does a gateway mint an internal Bearer token from a cookie? Such paths must be audited separately.
7. **Do tests verify data state?** A rejected status code is insufficient if the mutation ran before the filter returned an error.

| Model | Server stores session? | Browser auto-sends credentials? | CSRF Decision |
| --- | --- | --- | --- |
| Session cookie **JSESSIONID** | Usually yes | Yes | Enable CSRF for unsafe operations |
| Stateless JWT in **AUTH_TOKEN** cookie | Not necessarily | Yes | **Still requires CSRF protection** |
| Bearer JWT only in **Authorization** actively sent by SPA | Not necessarily | Usually no | May exempt Bearer-only routes from CSRF after verification |
| Bearer access token + refresh token cookie | Not necessarily | Yes on the refresh route | Evaluate Bearer routes and cookie routes **separately** |
| Stateless API behind a cookie-authenticated BFF | Internal API does not | Yes at the BFF edge | Keep CSRF protection at the browser → BFF boundary |
| Browser-managed SSO or mTLS | Not necessarily | Possibly | Evaluate per actual browser/policy; never exempt CSRF by default |

## 6. Spring Security Servlet: STATELESS Does Not Disable CSRF

In Servlet, **SessionCreationPolicy.STATELESS** instructs Spring Security not to create an **HttpSession** and not to use one to retrieve **SecurityContext**. This setting **does not disable CsrfFilter**, nor does it prove authentication cookies do not exist.

### 6.1. Configuring CSRF for an API Using JWT in a Cookie

The example below illustrates **the CSRF protection part** for a stateless cookie-based API. The application must add an **authentication filter** that validates the JWT cookie via a trusted mechanism before treating the request as authenticated. This snippet does not implement the JWT filter itself and does not treat cookie presence as sufficient proof for authorization.

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.http.SessionCreationPolicy;
import org.springframework.security.web.SecurityFilterChain;
import org.springframework.security.web.csrf.CookieCsrfTokenRepository;
import org.springframework.security.web.csrf.CsrfTokenRequestAttributeHandler;

@Configuration
class CookieJwtSecurityConfig {

    @Bean
    SecurityFilterChain cookieJwtApi(HttpSecurity http) throws Exception {
        return http
            .securityMatcher("/api/**")
            .sessionManagement(session ->
                session.sessionCreationPolicy(SessionCreationPolicy.STATELESS))
            .csrf(csrf -> csrf
                .csrfTokenRepository(
                    CookieCsrfTokenRepository.withHttpOnlyFalse())
                // Accept raw token from the SPA's X-XSRF-TOKEN header.
                .csrfTokenRequestHandler(
                    new CsrfTokenRequestAttributeHandler()))
            .authorizeHttpRequests(auth -> auth
                .requestMatchers(HttpMethod.GET, "/api/csrf").permitAll()
                .anyRequest().authenticated())
            .build();
    }
}
~~~

**Understanding the sample code accurately:**

- **STATELESS** only adjusts session usage for the security context; CSRF remains enabled.
- **CookieCsrfTokenRepository** stores the CSRF token in a cookie, avoiding reliance on server-side HttpSession. With **withHttpOnlyFalse()**, JavaScript within the cookie scope can read **XSRF-TOKEN**.
- **CsrfTokenRequestAttributeHandler** is chosen here to accept the raw token via the **X-XSRF-TOKEN** header in this SPA flow. This choice has implications for masking/BREACH mitigation if the application also embeds tokens in HTML; cross-check the request handler for your Spring Security version and token rendering approach.
- The **JWT authentication** cookie must still be **HttpOnly**, **Secure**, and have an appropriate SameSite value. Only the **CSRF token** cookie needs to be JavaScript-readable in this variant.
- The chain above **does not yet include an authentication filter to read/verify the JWT from the cookie**; without adding proper authentication, **/api/** will not treat the JWT cookie as a valid login. The authentication filter should enforce signature/issuer/audience/expiry, authorization, and 401 handling as designed.

**Double-submit architecture warning:** When the CSRF token is stored in a cookie and the client echoes that value in a header, you must mitigate cookie injection/overwriting from untrusted subdomains or components. **CookieCsrfTokenRepository does not automatically guarantee an HMAC-signed token bound to a login session**. For sensitive systems, consider a **signed double-submit token** pattern bound to identity/session per security best practices, restrict cookie scope, and harden subdomains; or adjust the architecture to use server-side synchronizer tokens where appropriate.

### 6.2. Issuing Tokens to the SPA at the Right Time

Spring Security may defer loading or generating tokens. The SPA should trigger token generation before sending state-changing requests:

~~~java
import java.util.Map;
import org.springframework.security.web.csrf.CsrfToken;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
class ApiCsrfController {

    @GetMapping("/api/csrf")
    Map<String, String> csrf(CsrfToken token) {
        // Call getToken() so the token is materialized.
        return Map.of(
            "headerName", token.getHeaderName(),
            "token", token.getToken()
        );
    }
}
~~~

**Same-origin** client example:

~~~javascript
async function updatePreferences(settings) {
  const csrfResponse = await fetch("/api/csrf", {
    credentials: "same-origin"
  });
  if (!csrfResponse.ok) throw new Error("Cannot get CSRF token");
  const { headerName, token } = await csrfResponse.json();

  const response = await fetch("/api/preferences", {
    method: "PATCH",
    credentials: "same-origin",
    headers: {
      "Content-Type": "application/json",
      [headerName]: token
    },
    body: JSON.stringify(settings)
  });
  if (!response.ok) throw new Error("Update failed: " + response.status);
  return response;
}
~~~

Depending on application requirements, the SPA can also read the **XSRF-TOKEN** cookie and send the **X-XSRF-TOKEN** header instead of reading a JSON token. **When the SPA is at app.example.com and the API is at api.example.com**, JS cannot read **host-only** cookies issued by api.example.com; an endpoint returning JSON over CORS restricted to trusted origins is a cleaner option.

**Never place CSRF tokens in URLs**, as URLs readily appear in browser history, logs, analytics, and Referer headers. For tokens whose lifecycle is bound to a session/login, reissue them when the user logs in or changes authentication state. With stateless double-submit, token lifecycle and replay mitigation must be designed explicitly; do not assume every login automatically invalidates old tokens unless a binding mechanism exists.

### 6.3. Stateless Bearer-Only API: Alternative Configuration Example

Once you have confirmed a group of endpoints **only** accepts a JWT Bearer token in the header, you can isolate a chain and disable CSRF for **that specific group**:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.core.annotation.Order;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.annotation.web.configurers.AbstractHttpConfigurer;
import org.springframework.security.config.http.SessionCreationPolicy;
import org.springframework.security.web.SecurityFilterChain;

@Bean
@Order(1)
SecurityFilterChain bearerOnly(HttpSecurity http) throws Exception {
    return http
        .securityMatcher("/machine-api/**")
        .sessionManagement(session ->
            session.sessionCreationPolicy(SessionCreationPolicy.STATELESS))
        .csrf(AbstractHttpConfigurer::disable)
        .authorizeHttpRequests(auth -> auth.anyRequest().authenticated())
        .oauth2ResourceServer(oauth2 ->
            oauth2.jwt(Customizer.withDefaults()))
        .build();
}
~~~

This is a **JWT Resource Server** pattern. In production, configure a trusted issuer/JWKs or JwtDecoder and verify issuer, audience, expiration, signature, and permissions. **Only** disable CSRF if the Bearer-only chain has no cookie, Basic, SSO, mTLS, or gateway-provided fallback authentication.

If the same application also serves cookie/session login pages, their chain must retain appropriate CSRF protection. With multiple chains, verify **@Order** and **securityMatcher** so a broad chain does not unintentionally intercept requests before a specialized chain.

## 7. Spring Security WebFlux: Same Principles, Different Components

Reactive uses **SecurityWebFilterChain** and **ServerHttpSecurity**. An API can avoid storing **SecurityContext** in WebSession yet still authenticate via a JWT cookie sent automatically by the browser.

The following snippet illustrates **the CSRF and SecurityContext storage setup**, without the cookie-based JWT authentication filter:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.web.server.ServerHttpSecurity;
import org.springframework.security.web.server.SecurityWebFilterChain;
import org.springframework.security.web.server.context.NoOpServerSecurityContextRepository;
import org.springframework.security.web.server.csrf.CookieServerCsrfTokenRepository;
import org.springframework.security.web.server.util.matcher.ServerWebExchangeMatchers;

@Bean
SecurityWebFilterChain reactiveCookieApi(ServerHttpSecurity http) {
    return http
        .securityMatcher(ServerWebExchangeMatchers.pathMatchers("/api/**"))
        .securityContextRepository(
            NoOpServerSecurityContextRepository.getInstance())
        .csrf(csrf -> csrf.csrfTokenRepository(
            CookieServerCsrfTokenRepository.withHttpOnlyFalse()))
        .authorizeExchange(auth -> auth
            .pathMatchers(HttpMethod.GET, "/api/csrf").permitAll()
            .anyExchange().authenticated())
        .build();
}
~~~

To complete this flow, you need to:

1. Register an authentication **WebFilter** (or equivalent Reactive auth mechanism) to read and verify the JWT cookie; never grant permissions from an unverified cookie.
2. Select a **ServerCsrfTokenRequestHandler** and client token-delivery method matching your Spring Security version. The masked token in the request attribute and the raw token read from the cookie **can differ**; do not mix them arbitrarily.
3. Issue the CSRF token to the SPA and ensure the token is subscribed/materialized before the client sends unsafe requests.
4. Protect authentication cookies, CSRF cookies, CORS, subdomains, and login/refresh/logout endpoints using the same model evaluated for Servlet.
5. Verify whether any other component in the pipeline accidentally creates a **WebSession** if strict statelessness is required.

Example JSON token endpoint in WebFlux:

~~~java
import java.util.Map;
import reactor.core.publisher.Mono;
import org.springframework.security.web.server.csrf.CsrfToken;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.server.ServerWebExchange;

@RestController
class ReactiveCsrfEndpoint {

    @GetMapping("/api/csrf")
    Mono<Map<String, String>> csrf(ServerWebExchange exchange) {
        Mono<CsrfToken> token =
            exchange.getAttribute(CsrfToken.class.getName());
        if (token == null) {
            return Mono.error(new IllegalStateException("CSRF not configured"));
        }
        return token.map(value -> Map.of(
            "headerName", value.getHeaderName(),
            "token", value.getToken()
        ));
    }
}
~~~

When the SPA calls the endpoint from another origin, configure **Reactive CORS** with explicit origins and credentials. Do not use Servlet's **CorsConfigurationSource/UrlBasedCorsConfigurationSource** for WebFlux routes; use the types in **org.springframework.web.cors.reactive** with the corresponding filter/integration.

## 8. Stateless CSRF Tokens: Where Are the Key Decisions?

An API without server-side sessions has two typical options for verifying intent on cookie-authenticated requests:

| Protection Approach | How It Works | Pros / Cons |
| --- | --- | --- |
| **Synchronizer token** bound to a server-side session | Server stores a secret token in the session and compares it against header/form | Strong anti-forgery guarantee, but requires server-side state for token/session |
| **Double-submit cookie** | Browser receives a CSRF cookie; client JS reads it or fetches JSON and echoes it in a header; server compares | Avoids server-side state, but must defend against cookie injection and consider signatures/auth binding |
| **Signed double-submit** | CSRF token contains a nonce and binding claims with an HMAC verified by the server | Can remain stateless and stronger against cookie injection if secret, format, and bindings are designed properly |
| **Origin/Referer and Fetch Metadata** | Blocks untrusted request sources using browser-sent headers | Useful as a supplementary layer; must handle missing headers, proxies, subdomains, and legitimate clients |
| **SameSite, blocking form/simple requests, and strict Content-Type** | Narrows when the browser sends credentials or can trigger side effects | Reduces attack surface; not complete proof of intent across all flows |

**Important:** For double-submit, merely comparing cookie and header values is insufficient to claim immunity against all attack variants. A subdomain controlling wide cookie scope or a response injection flaw can forge cookies in certain architectures. Prefer host-only cookies, HTTPS, HSTS, avoid untrusted subdomains, and consider HMAC binding to session/authenticated identity for high-assurance systems.

Each choice must match **the architecture and risk profile**. "Enabling STATELESS" does not automatically generate safe CSRF tokens; "enabling CSRF" likewise offers no protection if clients cannot properly supply tokens.

## 9. Testing Servlet: Proving CSRF Still Applies When Stateless

Assume the **POST /api/preferences** API mutates data and is configured **STATELESS** while keeping CSRF protection enabled. With **spring-security-test**, you can test the filter independently of JWT authentication:

~~~java
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.csrf;
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.user;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.http.MediaType;
import org.springframework.test.web.servlet.MockMvc;

@SpringBootTest
@AutoConfigureMockMvc
class StatelessCookieCsrfTests {

    @Autowired MockMvc mockMvc;

    @Test
    void postWithoutCsrfIsRejectedEvenIfUserIsAuthenticated() throws Exception {
        mockMvc.perform(post("/api/preferences")
                .with(user("alice"))
                .contentType(MediaType.APPLICATION_JSON)
                .content("{\"emailAlerts\":false}"))
            .andExpect(status().isForbidden());
    }

    @Test
    void postWithCsrfCanReachBusinessHandler() throws Exception {
        mockMvc.perform(post("/api/preferences")
                .with(user("alice"))
                .with(csrf().asHeader())
                .contentType(MediaType.APPLICATION_JSON)
                .content("{\"emailAlerts\":false}"))
            .andExpect(status().is2xxSuccessful());
    }

    @Test
    void postWithInvalidCsrfIsRejected() throws Exception {
        mockMvc.perform(post("/api/preferences")
                .with(user("alice"))
                .with(csrf().useInvalidToken())
                .contentType(MediaType.APPLICATION_JSON)
                .content("{\"emailAlerts\":false}"))
            .andExpect(status().isForbidden());
    }
}
~~~

This snippet assumes the corresponding controller and business logic exist, returning **2xx** for valid inputs. **user("alice")** simulates an authenticated user to test the CSRF filter in isolation; it **does not prove that the JWT cookie filter works**. With custom repositories/header handlers, test helpers must match how tokens are issued and transmitted.

To verify the full architecture, write **integration tests with a real JWT cookie**, decoder/authentication filter, and a browser or cookie-aware HTTP client:

1. Send a request without cookies and without tokens: must be rejected.
2. Send a valid **AUTH_TOKEN** but **omit the CSRF header**: must be rejected and data must remain unchanged.
3. Send a valid cookie and an **invalid CSRF token**: must be rejected and data must remain unchanged.
4. Obtain the CSRF token from the configured mechanism and send it with the auth cookie: the request passes CSRF validation, then remains subject to authorization and input validation.
5. Use an expired JWT or one with a bad signature, issuer, or audience: must be rejected **even when the CSRF token is valid**.
6. Send cookies from a malicious site or untrusted subdomain in a test environment: verify SameSite, CORS, Origin/Fetch Metadata, and that data remains unchanged.

### 9.1. Reactive Testing

In **spring-security-test** for WebFlux, use **WebTestClient** with **mockUser()** and **csrf()**:

~~~java
import static org.springframework.security.test.web.reactive.server.SecurityMockServerConfigurers.csrf;
import static org.springframework.security.test.web.reactive.server.SecurityMockServerConfigurers.mockUser;

// webTestClient configured with Spring Security and a handler for /api/preferences.
webTestClient.mutateWith(mockUser("alice"))
    .post().uri("/api/preferences")
    .bodyValue(Map.of("emailAlerts", false))
    .exchange()
    .expectStatus().isForbidden();

webTestClient.mutateWith(mockUser("alice")).mutateWith(csrf())
    .post().uri("/api/preferences")
    .bodyValue(Map.of("emailAlerts", false))
    .exchange()
    .expectStatus().is2xxSuccessful();
~~~

These are test body snippets; when adding them to a test class, import **java.util.Map**, inject WebTestClient, and set up the handler. As with Servlet, **mockUser()** tests filter flow and permissions in mock mode; testing real JWT cookies and CSRF tokens requires an integration environment.

### 9.2. Results Matrix

| Scenario | Expected Result |
| --- | --- |
| Stateless JWT cookie, POST missing CSRF | **403** or corresponding rejection response, no data changes |
| Stateless JWT cookie, POST with forged/stale invalid CSRF token | Rejected, no data changes |
| Stateless JWT cookie, valid CSRF but invalid/expired JWT | Rejected for authentication failure, no data changes |
| Valid JWT cookie and CSRF, missing write permission | **403** due to authorization, no data changes |
| Stateless JWT cookie, CSRF token, and permissions all valid | Operation allowed if input and business rules are valid |
| Bearer-only, old session cookie present without Authorization | **401**/rejected, if genuinely no cookie fallback exists |
| Bearer-only, valid Authorization without CSRF | Processed if the chain validly exempts CSRF and permissions suffice |
| Form/simple POST from an external site | Operation does not execute; whether cookie is sent depends on browser, yet server must maintain proper defenses |
| CORS preflight from a disallowed origin | Browser does not send the actual request for flows requiring preflight |

These status codes are typical outcomes, **not universal invariants**. Filter order, entry points, access denied handlers, and backend setup can alter responses. The key proof is that no unauthorized action is executed.

## 10. Diagnosing Deployment Conflicts

### “Set STATELESS, yet POST without CSRF still returns 403”

This may be **correct behavior** if the API reads JWTs from cookies and CsrfFilter is still active. Check **CookieCsrfTokenRepository**, whether the token was generated, the **X-XSRF-TOKEN** header name, the active request handler, and cookie state. Only disable CSRF after confirming the route relies in no way on browser-auto-sent credentials.

### “Disabled CSRF, yet the API still receives JSESSIONID”

**STATELESS** only restricts how Spring Security uses HttpSession for the security context; it does not forbid other code from creating cookies or sessions. Inspect authentication filters, controllers, session middleware, gateways, and other chains. Test a **cookie-only, no-Bearer** request to verify whether that cookie can actually authenticate.

### “The cookie is HttpOnly, so CSRF is impossible”

**HttpOnly** only stops JavaScript from reading the cookie; it does not stop the browser from sending the cookie. This is one of the most dangerous misconceptions in stateless JWT-cookie designs. CSRF tokens can be delivered via a JSON endpoint or a separate cookie, while the auth cookie remains HttpOnly.

### “SameSite=Lax is set, yet another page still triggers the request”

Check whether the request comes from a **different origin on the same site** (especially an untrusted subdomain). Check for side-effecting GETs, browser default SameSite handling, and recently set cookies. Do not rely on SameSite alone as proof of complete protection.

### “Cross-origin SPA calls /api/csrf successfully, yet POST is missing the cookie”

Fetch defaults to **credentials: "same-origin"**, so a call from **app.example.com** to **api.example.com** may omit cookies. Use **credentials: "include"** if cookie auth is truly intended; CORS must allow the exact origin and credentials, and the browser must accept the cookie. When using JSON-delivered CSRF tokens, JS does not need to read host-only cookies from the API.

### “CORS throws an error before showing 401/403”

Check **OPTIONS preflight**, allowed origins, methods, headers, **Access-Control-Allow-Credentials**, and CORS vs. authentication filter order. Console CORS errors can hide the underlying response; inspect the Network tab. A CORS failure is distinct from JWT validation, missing CSRF tokens, and authorization errors.

### “We have CSP, HSTS, and HTTP firewall, so we don't need CSRF”

**CSP** reduces untrusted script execution risk; **HSTS** helps enforce HTTPS; **HTTP firewall** rejects anomalous requests; **CORS** governs cross-origin access. None of these verifies the intentionality of a cookie-attached browser request. Use them alongside authentication, authorization, XSS prevention, and CSRF when the threat model calls for it.

### “Refresh token is in a cookie, access token is in the Bearer header”

Group routes accordingly. APIs that only accept access tokens in headers can conditionally exempt CSRF, while **/auth/refresh**, **/logout**, and endpoints reading the refresh cookie must be evaluated independently. A third-party request can still affect token rotation or authentication state even without reading the response.

## 11. Practical Case Studies

**Scenario 1 — Stateless JWT cookie:** A payment API reads a signed **AUTH_TOKEN** cookie without HttpSession; the UI sends POST requests with the cookie.  
**Conclusion:** A validated JWT does not prove the user intended to make a payment. Apply CSRF protection alongside controls on cookies, HTTP methods, Origin, and payment permissions.

**Scenario 2 — Stateless JWT Bearer:** An SPA keeps a JWT in memory and sends an Authorization header; the backend only accepts Bearer JWTs with no cookie fallback.  
**Conclusion:** Cross-origin pages do not possess the token; traditional CSRF generally does not apply. Focus on XSS, token exfiltration, audience/scope, CSP, and CORS.

**Scenario 3 — Stateless backend, cookie-based gateway:** The API trusts identity headers from a gateway, while the gateway authenticates browsers via session cookies.  
**Conclusion:** CSRF checks must be placed at the gateway/BFF or trusted boundary before authorizing operations. A stateless backend behind it does not remove the front-end CSRF surface.

**Scenario 4 — Intranet SSO:** An application stores no sessions, yet browsers use Negotiate/SSO for internal access.  
**Conclusion:** Inspect browser policies and automatic authentication behavior. If the browser automatically sends credentials on unintended requests, apply CSRF protection or an equivalent defense.

**Scenario 5 — Double-submit across multiple subdomains:** An SPA reads an XSRF cookie from a parent domain to set a header, while a test subdomain is controlled by a third party.  
**Conclusion:** Account for cookie injection, Domain scope, host-only cookies, and signed double-submit or alternative token designs. Seeing matching cookie and header values alone does not prove safety.

## 12. Summary of Principles

1. **Stateless** only describes whether the server retains sessions; it **does not state** whether the browser automatically sends credentials.
2. **A JWT placed in a cookie** still creates a CSRF surface if the backend uses cookies to authenticate state-changing operations.
3. **Bearer tokens explicitly attached by JavaScript** have a different CSRF profile; only omit CSRF on routes verified to have no cookie/Basic/SSO/mTLS fallback.
4. **Gateways, BFFs, refresh endpoints, and login/logout** must be evaluated as part of the authentication path, even when internal APIs are completely stateless.
5. **CSRF tokens, Origin/Referer, Fetch Metadata, SameSite, and Content-Type** protect different layers; combine and test them according to the architecture.
6. **STATELESS does not automatically disable CSRF** in Spring Security; configure Servlet/Reactive explicitly and separate security chains by authentication type.
7. **Test actual behavior:** check whether cookies pass through automatically, whether requests without tokens are blocked, whether Bearer-only inadvertently accepts cookies, and whether unauthorized mutations occur.

When designing HTTP defenses for SPAs and APIs, the deciding question is **“can the browser automatically supply a credential that the server accepts for this action?”**. If yes, backend statelessness is not enough to eliminate the need for CSRF assessment and protection.
