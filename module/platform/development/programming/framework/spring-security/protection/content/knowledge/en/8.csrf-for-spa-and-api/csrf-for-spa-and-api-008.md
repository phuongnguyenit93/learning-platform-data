# Fetching a New Token After Login and Logout

## Objectives and Context

In the **CSRF for SPA and API** chapter of the **SPRING_SECURITY_HTTP_PROTECTION** module, a single-page application (SPA) using login cookies must manage the **CSRF token lifecycle**, not just fetch a token when the UI first opens. A POST may succeed before login yet return **403 Forbidden** immediately after login. After logout, the token in JavaScript memory or the **XSRF-TOKEN** cookie may likewise no longer match the current authentication context.

In Spring Security Servlet, **CsrfAuthenticationStrategy** and **CsrfLogoutHandler** clear the previous CSRF token on successful authentication or logout. At the same time, the **deferred CSRF token** mechanism can delay creating a new token until a request actually uses it. The SPA must proactively **fetch a fresh CSRF token across authentication boundaries** before sending subsequent state-changing operations.

This lesson focuses on the **anonymous → authenticated → anonymous** transitions of an SPA, covering examples on **Servlet (Spring MVC)** and **Reactive (WebFlux)**, as well as interactions with cookies, SameSite, CORS, security headers, CSP, HSTS, the HTTP firewall, and session protection.

After this lesson, you will be able to:

- Describe the token's role **before login**, **after login**, **before logout**, and **after logout**.
- Explain why old tokens may be cleared and why a new token might not be issued immediately in login/logout responses.
- Build **GET /api/csrf** to fetch a token bound to the current cookie/session, even when unauthenticated.
- Design the SPA to avoid stale tokens, prevent race conditions from late bootstrap responses, and handle multiple tabs.
- Distinguish the CSRF token lifecycle of **HttpSessionCsrfTokenRepository** from **CookieCsrfTokenRepository**.
- Test before/after login and logout across Servlet, WebFlux, browsers, and API gateways.

## 1. Why Can an Old Token Become Invalid After Login/Logout?

**Cross-Site Request Forgery (CSRF)** exploits the browser automatically attaching credentials (such as **JSESSIONID** or a JWT cookie) to requests the user did not intentionally initiate. For unsafe operations like POST/PUT/PATCH/DELETE, the backend normally requires a CSRF token explicitly sent in a header or form parameter.

Example of an SPA fetching token A while unauthenticated:

~~~http
GET /api/csrf HTTP/1.1
Host: app.example.com
Cookie: JSESSIONID=anonymous-session
~~~

Illustrative response:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store

{"headerName":"X-CSRF-TOKEN","token":"token-A"}
~~~

When the user authenticates successfully, Spring Security can **clear token A** from the repository. It may also rotate the session ID to protect against **session fixation**. If the frontend keeps A and sends it in the next POST, the server can reject it:

~~~http
PATCH /api/profile HTTP/1.1
Host: app.example.com
Cookie: JSESSIONID=authenticated-session
X-CSRF-TOKEN: token-A
Content-Type: application/json

{"displayName":"Alice"}
~~~

Therefore, the core handling rule is:

> Once the backend **confirms** login or logout succeeded, the frontend must **discard the old CSRF token state** and obtain a token matching the new cookie/session before the next write operation.

**Tokens are not guaranteed to have distinct strings in every case.** Clearing, creation, and rotation policies depend on the repository, strategy, and custom authentication flow. Labels A/B/C below distinguish contexts rather than promising that every implementation emits distinct strings.

### 1.1. A CSRF Token Is Not an Authentication Credential

| Component | Purpose | Impact of Login / Logout |
| --- | --- | --- |
| **JSESSIONID** | Session identifier, auto-sent cookie by browser | Session ID may be rotated or invalidated |
| **JWT/AUTH_TOKEN cookie** | Credential browser can auto-send | May be issued, replaced, or cleared on auth change |
| **CSRF token stored in HttpSession** | Proves unsafe request comes from valid flow | May be cleared by authentication/logout strategy |
| **XSRF-TOKEN cookie** | Provides token for JS to read and attach as header | May be cleared/expired and reissued |
| **Authorization: Bearer** sent explicitly by JS | Credential added actively by frontend | Differs from auto-sent cookies; Bearer-only APIs have a different CSRF model |
| **CSRF token copy in SPA memory** | Value used by frontend on write requests | Does not automatically know when the repository cleared the token |

A valid CSRF token **does not grant login privileges**. After logout, the app can still receive a CSRF token for an anonymous form; that token does not grant access to APIs requiring authentication.

## 2. Standard Timeline: Before Login, After Login, Before Logout, After Logout

~~~mermaid
sequenceDiagram
    autonumber
    participant SPA as Browser / SPA
    participant SEC as Spring Security
    participant API as API Controller
    SPA->>SEC: GET /api/csrf (anonymous cookie)
    SEC-->>SPA: Token A
    SPA->>SEC: POST /login + cookie + token A
    SEC->>SEC: Auth succeeds; may rotate session ID and clear A
    SEC-->>SPA: Login success/redirect and active cookie
    SPA->>SEC: GET /api/csrf with active cookie
    SEC-->>SPA: Token B
    SPA->>SEC: POST /api/orders + cookie + token B
    SEC->>API: Check CSRF, authentication, and authorization
    API-->>SPA: Business result
    SPA->>SEC: POST /logout + cookie + active token
    SEC->>SEC: Logout and clear token per config
    SEC-->>SPA: Logout success/redirect
    SPA->>SEC: GET /api/csrf in new anonymous state
    SEC-->>SPA: Token C
~~~

Two ordering rules must never be inverted:

- **POST login uses the pre-login token**, because POST login itself may be protected by CsrfFilter. **Only after login succeeds** do you fetch a token for the authenticated state.
- **POST logout uses the active token of the logged-in session**. **Only after logout succeeds** do you clear the cached token and fetch a token for the anonymous state.

A common mistake is clearing the client token **before sending logout**, causing the logout POST itself to lack the CSRF header and get rejected. Then the UI may show "logged out" while the backend session stays logged in.

### 2.1. Event-Based Decision Table

| Event | SPA Action | What to Verify |
| --- | --- | --- |
| SPA opens | GET /api/csrf to obtain token A | Token is created in the right cookie/session |
| User clicks Login | Send POST login with A | Login endpoint has CSRF protection and proper cookies |
| Login confirmed successful | Invalidate A, GET /api/csrf for B | New session/cookie has been applied by the browser |
| Authenticated user POST/PATCH/DELETE | Send token B | Valid CSRF, sufficient permissions, valid payload |
| User clicks Logout | Send POST logout with B | Server actually processes logout |
| Logout confirmed successful | Invalidate B, GET /api/csrf for C if needed | App is anonymous, not still on the old session |
| Login/logout fails | Do not falsely switch UI to success state | Inspect server/cookie state and report error clearly |
| Session timeout | Never automatically replay unsafe POSTs | Determine 401/403 cause, prompt login or re-bootstrap |

## 3. Spring Security Servlet: CsrfAuthenticationStrategy and CsrfLogoutHandler

### 3.1. Upon Successful Authentication

In Servlet, **CsrfAuthenticationStrategy** can clear the previous CSRF token from **CsrfTokenRepository** during successful authentication. The goal is to avoid carrying a token used across a lower-trust boundary across an identity transition.

With **HttpSessionCsrfTokenRepository**:

1. Initial GET creates token A and may create an anonymous session to store it.
2. POST login sends valid A and passes the CSRF check.
3. The authentication strategy clears A; session fixation protection may rotate the session ID.
4. GET /api/csrf after login materializes a fresh token within the current session context.
5. Subsequent write requests use the new value, not A.

With **CookieCsrfTokenRepository**, clearing may appear as a **Set-Cookie** expiring the XSRF-TOKEN cookie. Because of **deferred tokens**, the new cookie might not appear on the login response itself. The SPA should call bootstrap GET, wait for the browser to apply cookies, and **re-read the XSRF cookie**.

**Do not rely on a specific Set-Cookie always appearing** after login; filter order, repository, handler, and response strategy affect when the token is emitted.

### 3.2. Session Fixation Protection Does Not Replace CSRF

Spring Security can rotate the session ID at login to mitigate **session fixation**. Distinguish:

- **Session ID changes:** browser must use the new session cookie; session attributes may be managed/migrated per policy.
- **CSRF token cleared:** strategy removes the token from the repository; a fresh bootstrap GET must generate/load a token.
- **Cookie blocked:** Secure, SameSite, Domain/Path, Fetch credentials, or third-party cookie policy places GET and POST in different contexts.
- **Principal/authorities changed:** requests can still 403 due to missing permissions even with a valid CSRF token.

Therefore, a 403 right after login does not automatically prove a CSRF bug; inspect the actual exception, cookies, and headers.

### 3.3. Upon Logout

**CsrfLogoutHandler** in Servlet can clear the CSRF token on logout. Meanwhile, the logout flow can clear **SecurityContext** and invalidate HttpSession according to configuration.

Example for a system using a raw XSRF cookie:

~~~http
POST /logout HTTP/1.1
Host: app.example.com
Cookie: JSESSIONID=current-session; XSRF-TOKEN=raw-B
X-XSRF-TOKEN: raw-B
~~~

This request must be validated with the **active pre-logout token**. Once logout succeeds, never reuse raw-B for another action, even if the UI stays open. With the default HttpSessionCsrfTokenRepository, the header may be **X-CSRF-TOKEN** and the token may be XOR-masked; follow the active request handler.

**Never design side-effecting logout via GET** just to skip CSRF requirements. Logout CSRF can cause session disruption or other risks depending on business requirements.

### 3.4. Custom Authentication/Logout Must Be Checked Separately

A system may use a custom JSON login controller, OAuth/OIDC redirects, an API gateway, a Backend for Frontend (BFF), a custom authentication filter, or JWT cookies. Such flows **do not necessarily** pass through the same strategy/handler as standard formLogin.

Verify explicitly:

- Does login go through Spring Security's authentication mechanism or merely issue a JWT manually?
- At login, is CsrfTokenRepository instructed to clear the old token?
- Does logout actually invoke the logout mechanism and revoke credentials/sessions as designed?
- Does a chain/API gateway read cookies and replace them with internal identity headers?
- Does the SPA fetch the fresh token at the browser-facing boundary rather than from another system?

The essential contract is that **after an authentication event completes**, the frontend has a way to obtain a valid token for the new state and subsequent write requests still pass through CsrfFilter.

## 4. Deferred CSRF Tokens: Why Isn't the XSRF Cookie Present Right After Login?

Modern Spring Security supports **deferred CSRF tokens**: the repository can postpone loading or generating a token until the value is actually accessed.

A normal GET to **/dashboard** might not materialize a new token even after authentication succeeds. With a cookie repository, the browser may see the new login cookie yet **not see the XSRF-TOKEN cookie yet**.

To issue the token at the right time:

1. The SPA calls GET **/api/csrf** after login/logout is confirmed successful.
2. The endpoint actively accesses **CsrfToken.getToken()** in Servlet or subscribes to **Mono<CsrfToken>** in WebFlux.
3. The backend returns the JSON token or triggers the cookie repository to emit the XSRF cookie; the response sets **Cache-Control: no-store**.
4. The frontend waits for completion before enabling new POST/PATCH/DELETE operations.

**A 200/204 GET response alone does not guarantee a token was created** if no code touches the token and the repository performs deferred loading.

## 5. Servlet: GET /api/csrf Before and After Login

The example below uses **Spring Boot 3, Spring Security 6**, form login, and the default Servlet CSRF repository, which typically stores tokens in HttpSession.

### 5.1. SecurityFilterChain

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
class WebSecurityConfiguration {

    @Bean
    SecurityFilterChain securityFilterChain(HttpSecurity http) throws Exception {
        return http
            .csrf(Customizer.withDefaults())
            .authorizeHttpRequests(auth -> auth
                // Token must be obtainable both before login and after logout.
                .requestMatchers(HttpMethod.GET, "/api/csrf").permitAll()
                .requestMatchers("/api/**").authenticated()
                .anyRequest().permitAll()
            )
            .formLogin(Customizer.withDefaults())
            .logout(Customizer.withDefaults())
            .build();
    }
}
~~~

**permitAll** on GET does not disable CSRF for POST. With default formLogin, Spring Security normally accepts form-encoded **POST /login** and redirects on success/failure; this configuration **does not automatically create a JSON login API**. If using multiple SecurityFilterChains, verify that token GETs and token-validated POSTs are handled by compatible repositories/request handlers.

### 5.2. Endpoint Returning a JSON Token

~~~java
import jakarta.servlet.http.HttpServletRequest;
import org.springframework.http.CacheControl;
import org.springframework.http.ResponseEntity;
import org.springframework.security.web.csrf.CsrfToken;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
class CsrfBootstrapController {

    record CsrfPayload(String headerName, String token) {}

    @GetMapping("/api/csrf")
    ResponseEntity<CsrfPayload> csrf(HttpServletRequest request) {
        CsrfToken csrf = (CsrfToken) request.getAttribute(
            CsrfToken.class.getName());

        if (csrf == null) {
            throw new IllegalStateException("CSRF filter not configured");
        }

        return ResponseEntity.ok()
            .cacheControl(CacheControl.noStore())
            .body(new CsrfPayload(csrf.getHeaderName(), csrf.getToken()));
    }
}
~~~

**csrf.getToken()** triggers the deferred token. When the repository stores tokens in HttpSession, this GET request may create an anonymous session; that is security-supporting state, not mutated business data.

The frontend must send **the exact token and headerName from the latest response**. In Spring Security 6, tokens from request attributes may be **XOR-masked** to reduce BREACH risks in compressed responses; the frontend should not decode them or swap in a raw value from another source.

### 5.3. CookieCsrfTokenRepository for SPAs Reading Raw Cookies

If a same-origin SPA wants to read the **XSRF-TOKEN** cookie and send **X-XSRF-TOKEN**, you can replace just the CSRF section with this variant:

~~~java
import org.springframework.security.web.csrf.CookieCsrfTokenRepository;
import org.springframework.security.web.csrf.CsrfTokenRequestAttributeHandler;

// Dedicated variant for SPAs using raw XSRF cookies/headers only:
.csrf(csrf -> csrf
    .csrfTokenRepository(CookieCsrfTokenRepository.withHttpOnlyFalse())
    .csrfTokenRequestHandler(new CsrfTokenRequestAttributeHandler())
)
~~~

This is the **raw token pattern** suited for JSON APIs. If the app also renders HTML forms with XOR-masked tokens, use a **combined SPA CSRF request handler**: XOR for HTML/request attributes and plain for raw headers, rather than applying the plain handler everywhere without a BREACH assessment.

Session cookies **JSESSIONID** or JWT auth cookies must be managed separately with **HttpOnly, Secure, SameSite**. Only the XSRF cookie needs **HttpOnly=false** when JavaScript actually reads the cookie. When using a JSON endpoint for tokens, making the XSRF cookie JS-readable is unnecessary.

After login/logout, the cookie repository may expire the old XSRF cookie. Call **GET /api/csrf**, then re-read the cookie instead of reusing a token cached in SPA state.

### 5.4. Never Switch Repositories Between GET and POST

| Symptom | Possible Cause |
| --- | --- |
| Token A worked before login, yet POST after login returns 403 | Strategy cleared token A; frontend has not fetched a fresh token |
| GET /api/csrf succeeds, POST still returns 403 | Cookie/session mismatch or GET/POST hit two chains with different repositories |
| No XSRF-TOKEN cookie after login | Deferred token not materialized, cookie blocked, or system uses HttpSession repo |
| JSON token changes on every GET | Likely only the XOR mask changing, not the underlying raw token |
| XSRF cookie and raw header match, yet POST returns 403 | Request handler expects a masked token |
| POST logout returns 403 | Missing/invalid current token, wrong chain, or browser did not send cookie |

## 6. JavaScript: Managing Tokens by Authentication Epoch

An SPA may mount multiple components issuing concurrent requests. To prevent an older GET from overwriting a fresh post-login token, track CSRF tokens by **epoch** (authentication generation).

### 6.1. Epoch-Aware Bootstrap Service

~~~javascript
const csrfState = {
  epoch: 0,
  current: null, // { headerName, token }
  loading: null
};

function invalidateForAuthChange() {
  csrfState.epoch += 1;
  csrfState.current = null;
  csrfState.loading = null;
}

async function ensureCsrf() {
  if (csrfState.current) return csrfState.current;
  if (csrfState.loading) return csrfState.loading;

  const expectedEpoch = csrfState.epoch;
  const operation = (async () => {
    const response = await fetch("/api/csrf", {
      method: "GET",
      credentials: "same-origin",
      cache: "no-store"
    });

    if (!response.ok) {
      throw new Error("CSRF bootstrap failed: " + response.status);
    }

    const body = await response.json();
    if (typeof body.headerName !== "string" ||
        typeof body.token !== "string" ||
        !body.token) {
      throw new Error("Invalid CSRF response");
    }

    // A request started before login/logout must not overwrite newer state.
    if (csrfState.epoch !== expectedEpoch) {
      throw new Error("Obsolete CSRF response");
    }

    csrfState.current = {
      headerName: body.headerName,
      token: body.token
    };
    return csrfState.current;
  })();

  csrfState.loading = operation;
  try {
    return await operation;
  } finally {
    if (csrfState.loading === operation) csrfState.loading = null;
  }
}

async function refreshAfterAuthChange() {
  invalidateForAuthChange();
  return ensureCsrf();
}
~~~

**Race scenario:** GET for token A starts while anonymous, login succeeds, GET for token B starts, and A's response arrives **after** B's. If state accepted A last, the next POST could 403. Epoch causes stale responses to be rejected instead of overwriting token B.

### 6.2. Write Requests Require a Matching-Epoch Token

~~~javascript
async function savePreferences(preferences) {
  const startEpoch = csrfState.epoch;
  const csrf = await ensureCsrf();

  if (csrfState.epoch !== startEpoch) {
    throw new Error("Auth state changed while preparing request");
  }

  const response = await fetch("/api/preferences", {
    method: "PATCH",
    credentials: "same-origin",
    headers: {
      "Content-Type": "application/json",
      [csrf.headerName]: csrf.token
    },
    body: JSON.stringify(preferences)
  });

  if (response.status === 401) {
    throw new Error("Session missing or expired");
  }
  if (response.status === 403) {
    csrfState.current = null;
    throw new Error("Request denied: inspect CSRF and authorization");
  }
  if (!response.ok) {
    throw new Error("Update failed: " + response.status);
  }

  return response.status === 204 ? null : response.json();
}
~~~

Epochs reduce client-side race risk, yet **do not replace server-side session/CSRF/authorization checks**. Login or logout can still occur right after the epoch check; the backend remains the final line of defense. While an auth transition is in progress, disable new write actions in the API service/UI.

**Never auto-retry POST/PATCH on 403**. A 403 can stem from missing permissions, and retrying side-effecting operations requires dedicated safety policies.

### 6.3. After Successful Login

~~~javascript
// authenticateUser and the UI helpers below are implemented by the application.
async function onLogin(credentials) {
  setWriteActionsDisabled(true);
  try {
    await authenticateUser(credentials);
    // Call only after the backend confirms login succeeded.
    await refreshAfterAuthChange();
    setAuthenticatedUi();
  } finally {
    setWriteActionsDisabled(false);
  }
}
~~~

**authenticateUser** must send the pre-login token if POST login is protected by CsrfFilter. It must verify login **genuinely succeeded**, rather than merely checking a 200 status after redirects.

With Spring Security's **default formLogin**, browsers normally navigate via redirects and the SPA bootstraps fresh on the new page. If you build a JSON/204 login API, explicitly customize authentication success/failure flows; the client snippet above assumes such a contract exists.

### 6.4. Logout: Clear the Old Token Only After Success

~~~javascript
// signOutUsingToken is an adapter matching your project's actual logout endpoint.
async function onLogout() {
  setWriteActionsDisabled(true);
  try {
    const csrf = await ensureCsrf();
    await signOutUsingToken({
      headerName: csrf.headerName,
      token: csrf.token
    });

    // Only once the server confirms logout succeeded.
    await refreshAfterAuthChange();
    setAnonymousUi();
  } finally {
    setWriteActionsDisabled(false);
  }
}
~~~

**signOutUsingToken** must issue **POST logout** with the active cookie and current CSRF token; the app must handle the backend's redirect or success handler policy. If logout fails, **never claim the user is logged out** simply by wiping client tokens or UI state.

## 7. SPA Variant Using Raw XSRF Cookies After Auth Transitions

With CookieCsrfTokenRepository, the frontend can read **XSRF-TOKEN** from document.cookie. After login/logout, the refresh process is **GET the token endpoint so the backend reissues the cookie, then re-read the new cookie**:

~~~javascript
function readCookie(name) {
  const prefix = encodeURIComponent(name) + "=";
  const item = document.cookie
    .split("; ")
    .find(part => part.startsWith(prefix));
  return item ? decodeURIComponent(item.slice(prefix.length)) : null;
}

async function refreshRawXsrfCookie() {
  const response = await fetch("/api/csrf", {
    method: "GET",
    credentials: "same-origin",
    cache: "no-store"
  });
  if (!response.ok) {
    throw new Error("Cannot refresh XSRF token");
  }

  const token = readCookie("XSRF-TOKEN");
  if (!token) {
    throw new Error("XSRF cookie missing after bootstrap");
  }
  return token;
}

async function postOrder(order) {
  const rawToken = readCookie("XSRF-TOKEN") ||
      await refreshRawXsrfCookie();

  return fetch("/api/orders", {
    method: "POST",
    credentials: "same-origin",
    headers: {
      "Content-Type": "application/json",
      "X-XSRF-TOKEN": rawToken
    },
    body: JSON.stringify(order)
  });
}
~~~

After successful login/logout, the frontend **must explicitly call refreshRawXsrfCookie()** rather than keeping an old cookie value or in-memory token. The XSRF cookie may be expired/cleared and recreated depending on the repo. In HTTPS production, configure **Secure, SameSite, Domain/Path** properly; never remove HttpOnly from **authentication cookies**.

If the frontend fetches a **JSON token from an XOR request attribute** instead of a raw cookie, headers must follow the **masked token contract**. Never mix raw cookie values with a handler expecting masked tokens, or pass masked JSON to a handler treating headers as raw.

## 8. Reactive/WebFlux: Same Lifecycle Problem, Different APIs

Spring Security WebFlux uses **CsrfWebFilter**, **ServerHttpSecurity**, **ServerCsrfTokenRepository**, and **ServerWebExchange**. Tokens can be attached to the exchange as a **Mono<CsrfToken>** and are only generated when the pipeline subscribes.

### 8.1. SecurityWebFilterChain

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.web.server.ServerHttpSecurity;
import org.springframework.security.web.server.SecurityWebFilterChain;

@Bean
SecurityWebFilterChain reactiveSecurity(ServerHttpSecurity http) {
    return http
        .csrf(Customizer.withDefaults())
        .authorizeExchange(auth -> auth
            .pathMatchers(HttpMethod.GET, "/api/csrf").permitAll()
            .pathMatchers("/api/**").authenticated()
            .anyExchange().permitAll()
        )
        .formLogin(Customizer.withDefaults())
        .logout(Customizer.withDefaults())
        .build();
}
~~~

**CsrfAuthenticationStrategy** and **CsrfLogoutHandler** are Servlet-related class names; **do not use those Servlet classes directly in WebFlux**. When writing custom Reactive authentication/logout, test directly whether tokens are cleared, reissued, and stored in the expected repository rather than assuming Servlet behavior.

### 8.2. Reactive GET /api/csrf Endpoint

~~~java
import java.util.Map;
import org.springframework.http.CacheControl;
import org.springframework.http.ResponseEntity;
import org.springframework.security.web.server.csrf.CsrfToken;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.server.ServerWebExchange;
import reactor.core.publisher.Mono;

@RestController
class ReactiveCsrfBootstrapController {

    @GetMapping("/api/csrf")
    Mono<ResponseEntity<Map<String, String>>> csrf(ServerWebExchange exchange) {
        Mono<CsrfToken> tokenMono =
            exchange.getAttribute(CsrfToken.class.getName());

        if (tokenMono == null) {
            return Mono.error(
                new IllegalStateException("CSRF not configured"));
        }

        return tokenMono.map(token -> ResponseEntity.ok()
            .cacheControl(CacheControl.noStore())
            .body(Map.of(
                "headerName", token.getHeaderName(),
                "token", token.getToken()
            )));
    }
}
~~~

**Never call block()** in a WebFlux controller. After Reactive login/logout, the SPA calls this GET with the active cookie/WebSession to fetch the matching token.

### 8.3. CookieServerCsrfTokenRepository

~~~java
import org.springframework.security.web.server.csrf.CookieServerCsrfTokenRepository;
import org.springframework.security.web.server.csrf.ServerCsrfTokenRequestAttributeHandler;

// Dedicated variant for Reactive SPAs sending raw XSRF cookies in headers:
.csrf(csrf -> csrf
    .csrfTokenRepository(
        CookieServerCsrfTokenRepository.withHttpOnlyFalse())
    .csrfTokenRequestHandler(
        new ServerCsrfTokenRequestAttributeHandler())
)
~~~

This variant is for raw tokens; apps serving HTML with XOR-masked tokens need the matching Reactive request handler. Never copy **HttpServletRequest** or Servlet handlers verbatim to **ServerWebExchange**.

After authentication/logout in WebFlux, inspect **WebSession**, CSRF cookies, the token repository, and the request handler to confirm which token is valid—do not check just a single HTTP status.

## 9. Cross-Origin: Fetching the New Token Must Use the New Session Cookie

Suppose the SPA runs at **https://app.example.com** and the API at **https://api.example.com**. These are **cross-origin** even if same-site. Fetch defaults to **credentials: "same-origin"**, so when calling a cross-origin API, the browser does not automatically attach cookies the way the frontend might expect.

For cookie-authenticated APIs, all three request types need an explicit credentials contract:

1. **Login/logout requests**: active cookies must be sent or new responses must be storable by the browser per the flow.
2. **GET /api/csrf after login/logout**: must use the cookie of the **latest authentication state**.
3. **Subsequent POST/PATCH/DELETE**: must share the same cookie context as the token GET and attach the CSRF header.

Example SPA fetching a token after login:

~~~javascript
const API = "https://api.example.com";

async function csrfFromCurrentApiSession() {
  const response = await fetch(API + "/api/csrf", {
    method: "GET",
    credentials: "include",
    cache: "no-store"
  });

  if (!response.ok) {
    throw new Error("Cannot get CSRF token: " + response.status);
  }
  return response.json();
}

async function createOrder(order) {
  const csrf = await csrfFromCurrentApiSession();

  return fetch(API + "/api/orders", {
    method: "POST",
    credentials: "include",
    headers: {
      "Content-Type": "application/json",
      [csrf.headerName]: csrf.token
    },
    body: JSON.stringify(order)
  });
}
~~~

Here every POST fetches a token to illustrate correctness clearly; real apps can cache the token within one epoch and reuse it until authentication state changes. Whether cached or not, **token GET and POST must share the same valid cookie/session**.

### 9.1. Sample Servlet CORS

~~~java
import java.util.List;
import org.springframework.context.annotation.Bean;
import org.springframework.web.cors.CorsConfiguration;
import org.springframework.web.cors.CorsConfigurationSource;
import org.springframework.web.cors.UrlBasedCorsConfigurationSource;

@Bean
CorsConfigurationSource corsConfigurationSource() {
    CorsConfiguration cors = new CorsConfiguration();
    cors.setAllowedOrigins(List.of("https://app.example.com"));
    cors.setAllowedMethods(List.of("GET", "POST", "PUT", "PATCH", "DELETE"));
    cors.setAllowedHeaders(List.of(
        "Content-Type", "X-CSRF-TOKEN", "X-XSRF-TOKEN"));
    cors.setAllowCredentials(true);

    UrlBasedCorsConfigurationSource source =
        new UrlBasedCorsConfigurationSource();
    source.registerCorsConfiguration("/api/**", cors);
    return source;
}
~~~

In Servlet, wire CORS into HttpSecurity with **.cors(Customizer.withDefaults())**, configuring login/logout paths and preflight to match real requests. In WebFlux, use **Reactive CORS** components instead of Servlet classes.

**CORS alone does not make cookies valid.** Browsers still enforce **SameSite, Secure, Domain, Path, third-party cookie policies**, and Fetch credentials. When SPA and API are cross-site, **SameSite=None; Secure** may be needed if architecture permits, yet third-party cookies may still be blocked; consider a BFF or same-site deployment instead of loosening policies recklessly.

**Never enable CORS credentials for all origins.** The JSON endpoint returning CSRF tokens should only be readable by trusted origins. Wildcard CORS or uncontrolled Origin reflection can leak tokens and auth contexts.

### 9.2. Host-Only Cookies and XSRF Tokens

When **api.example.com** issues XSRF-TOKEN with no Domain attribute, it is normally a **host-only cookie**. JavaScript at **app.example.com** cannot read it via document.cookie.

Consequently, cross-origin SPAs should usually obtain the token via a **JSON response** from GET /api/csrf with a CORS allowlist. Do not widen **Domain=example.com** just to read the XSRF cookie: untrusted subdomains can increase cookie injection risk.

If the JSON response delivers an XOR-masked token, the frontend must send that exact JSON string to a matching XOR handler. If the backend uses a plain handler for raw headers, the JSON response must likewise supply a raw token. **Re-fetching tokens after login/logout cannot fix a raw/masked contract mismatch.**

## 10. Testing Servlet: Token of the Current Session

### 10.1. MockMvc Testing Token GET and POST in the Same Session

Suppose the app provides **POST /api/preferences** for authenticated users to update settings, uses the **default HttpSessionCsrfTokenRepository**, and includes **spring-security-test**.

~~~java
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.user;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import com.jayway.jsonpath.JsonPath;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.http.MediaType;
import org.springframework.mock.web.MockHttpSession;
import org.springframework.test.web.servlet.MockMvc;
import org.springframework.test.web.servlet.MvcResult;

@SpringBootTest
@AutoConfigureMockMvc
class CsrfLoginLogoutBootstrapTests {

    @Autowired MockMvc mvc;

    @Test
    void tokenFromGetIsAcceptedWithinCurrentSession() throws Exception {
        MvcResult getResult = mvc.perform(get("/api/csrf"))
            .andExpect(status().isOk())
            .andReturn();

        String json = getResult.getResponse().getContentAsString();
        String headerName = JsonPath.read(json, "$.headerName");
        String token = JsonPath.read(json, "$.token");
        MockHttpSession session =
            (MockHttpSession) getResult.getRequest().getSession(false);

        if (session == null) {
            throw new AssertionError("Expected session-backed CSRF token");
        }

        mvc.perform(post("/api/preferences")
                .session(session)
                .with(user("alice"))
                .contentType(MediaType.APPLICATION_JSON)
                .content("{\"emailAlerts\":false}"))
            .andExpect(status().isForbidden());

        mvc.perform(post("/api/preferences")
                .session(session)
                .with(user("alice"))
                .header(headerName, token)
                .contentType(MediaType.APPLICATION_JSON)
                .content("{\"emailAlerts\":false}"))
            .andExpect(status().is2xxSuccessful());
    }
}
~~~

This example relies on an actual controller and permissions; the 2xx expectation holds only when the endpoint exists and payload is valid. **user("alice")** is a test helper mocking a principal; it **does not perform real login**, nor does it prove CsrfAuthenticationStrategy cleared the token or session fixation protection ran. Integration tests with your real authentication mechanism are required for the main goal of this lesson.

### 10.2. Integration Test: Real Login Must Refresh the CSRF Token

In an authorized test environment:

1. Create an anonymous browser session and GET /api/csrf to obtain token A.
2. POST login with token A, its matching cookie, and valid test credentials.
3. Verify login **truly succeeded** via a principal/session check endpoint or authentication success handler, not just a 200 status after redirects.
4. Keep the **active cookie** issued after login, especially if the session ID rotated.
5. Under the default token-clearing configuration, try POSTing to the API with A: it must be rejected and data must remain **unchanged**.
6. GET /api/csrf in the new authenticated session to fetch token B.
7. POST to the API with B, the authenticated cookie, and sufficient permissions: it should pass CSRF and execute business logic.
8. Test token B with a user lacking write permissions: valid CSRF alone is still insufficient to bypass authorization.

**Do not hardcode an assertion that string A differs from string B across every custom app.** The goal is verifying validity/invalidation and protection behavior in your actual deployment setup.

### 10.3. Integration Test: Real Logout and Fresh Anonymous State

1. Log in successfully and GET /api/csrf to obtain token B.
2. POST logout with B and the active session cookie; verify the backend genuinely logged out.
3. Call a protected API after logout: it must be rejected, even if a valid anonymous CSRF token is supplied.
4. GET /api/csrf after logout to receive token C for the anonymous state if needed.
5. POST to a public CSRF-protected endpoint using token C (if the app has such a route): the token must pass CsrfFilter; protected routes must still demand authentication.
6. Log back in as another account and verify token/session synchronization.
7. Verify that **POST logout with missing/invalid CSRF token** is blocked before the session is logged out.

With default formLogin/logout, responses may **redirect (3xx)**. When calling via Fetch, handle redirects and real auth state; a final 200 response might just be the HTML login page rather than proof of successful login.

### 10.4. Results Matrix

| Scenario | Security Expectation |
| --- | --- |
| GET /api/csrf when anonymous and permitAll | Obtains valid token A for the current session |
| POST login missing token when protected | Blocked, does not log in |
| POST login with valid A and valid credentials | Authenticates; verify server state |
| POST API with old A right after login | Rejected if strategy clears A; data unchanged |
| GET token after login with new cookie | Obtains valid token for authenticated session |
| POST with B and sufficient permissions | Passes CSRF and action can execute |
| POST logout missing current token | Blocked per cookie-based logout policy |
| POST logout with current token B | Logout succeeds if other conditions are met |
| GET token after logout | Receives anonymous token if write actions are needed |
| POST protected API after logout, even with valid CSRF token | Still blocked due to missing authentication |
| Login fails | UI does not falsely transition to authenticated |
| Token GET and POST use different session cookies | Rejected or token mismatch; inspect browser cookies |
| Valid token but missing role | Rejected by authorization, not a CSRF error |

Exact 401/403/3xx codes depend on authentication entry points, request handlers, and success/failure handlers. **Checking data side effects** is what proves unauthorized requests were truly blocked.

## 11. WebTestClient and Reactive Token Lifecycle

You can use **spring-security-test** with WebFlux:

~~~java
import static org.springframework.security.test.web.reactive.server.SecurityMockServerConfigurers.csrf;
import static org.springframework.security.test.web.reactive.server.SecurityMockServerConfigurers.mockUser;

// Test body snippet; webTestClient wired with Spring Security,
// POST /api/preferences has a real handler.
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

These are test body snippets; provide **java.util.Map**, WebTestClient, and the real controller. **mockUser()** and **csrf()** verify CsrfWebFilter, **without simulating full Reactive authentication/logout**.

For targeted verification, use a client maintaining cookies/WebSession across the sequence: GET token A → real authentication → GET token B → POST → real logout → GET token C. Track tokens/cookies alongside the session and verify the bootstrap endpoint's Mono is subscribed. If using a CSRF cookie repository, test raw headers and handler; if using the WebSession repository, retain the matching WebSession across steps.

## 12. Race Conditions, Multi-Tab, and Account Switching

### 12.1. An Old GET Response Arrives After Login

~~~text
T0: GET /api/csrf for anonymous starts, response pending
T1: Login succeeds
T2: GET /api/csrf for authenticated starts
T3: T2 response returns token B, SPA saves B
T4: T0 response returns token A late
T5: SPA breaks if it overwrites B with A
~~~

The **epoch** mechanism in section 6 rejects responses belonging to outdated states. You can also use **AbortController** to cancel old GETs on the client, while still checking epochs because aborting a network call does not guarantee the backend halted processing.

### 12.2. Logout Concurrent with Write Operations

One component may send a POST at the same moment another logs out. Whether the POST is processed before or after logout depends on request arrival order at the backend; JavaScript cannot enforce total ordering with a flag alone.

Practical defenses:

- Pause new write actions when login/logout begins.
- Check token and auth epoch right before sending requests.
- Enforce session, CSRF, and authorization checks server-side on **every request**.
- For sensitive operations, apply transactions/idempotency and dedicated retry policies.
- Never auto-replay writes when the session changes or after a 403.

### 12.3. Multiple Tabs Share Cookies Yet Not JavaScript State

Same-origin cookies can be shared across tabs, while in-memory token variables are isolated per tab. If tab A logs out or logs in, tab B may keep holding a CSRF token from the old session.

You can use **BroadcastChannel** signals to notify same-origin tabs that "login state changed," or re-verify token/session when a tab regains focus. Never broadcast secret tokens over BroadcastChannel merely to signal an event. Signals can be missed, so the backend remains the ultimate authority.

When switching from account A → B in an SPA, clear old account data, stale tokens, and sensitive caches, then GET a token in the new session. **A CSRF token does not replace authorization or per-account data isolation.**

## 13. Diagnosing Common Errors

### “Login succeeds, yet the first POST gets 403; reloading the page fixes it”

Most commonly, the frontend still holds the pre-login token. Check whether GET /api/csrf was called **after login succeeded**, whether the session cookie updated, and whether POST sends the right headerName and fresh token. Inspect **InvalidCsrfTokenException** or **MissingCsrfTokenException** in safe logs.

### “No XSRF-TOKEN cookie appears after login”

With **HttpSessionCsrfTokenRepository**, tokens live in the session and are issued via JSON with no XSRF cookie. With **CookieCsrfTokenRepository**, check deferred loading, whether bootstrap GET accesses the token, Secure/Domain/Path attributes, and browser cookie blocking.

### “Logout POST returns 403, yet the frontend shows logged out”

The frontend may have cleared the CSRF token **before** sending logout. Check LogoutFilter, endpoint/method, active session cookie, and active token. Never mark logout complete without backend confirmation; if logout failed, the session may still be authenticated.

### “After logout, GET /api/csrf creates a new JSESSIONID”

With an HttpSession repository, an anonymous token may need a new session for storage. **A new JSESSIONID does not mean the user is still logged in.** Verify SecurityContext/principal and protected API access.

### “The token after login looks similar to before login”

You might be comparing a masked representation with a raw token, or the app may have a custom lifecycle. XOR masking can change strings even if the raw token is unchanged, or vice versa. Never diagnose solely by token length/appearance; inspect the repository and request behavior.

### “New token and cookies are valid, yet requests still return 401/403”

Check authentication, permissions, JWT audience/scopes if applicable, the matched Spring Security chain, and the actual exception thrown. A valid CSRF token grants no access permissions.

### “Cross-origin SPA only fails after login”

Check **credentials: include** on login, token GET, and POST; **CORS** preflight, redirects and Set-Cookie, SameSite/Secure, Domain/Path, and third-party cookies. Never fix this by enabling Access-Control-Allow-Credentials for unrestricted Origins.

### “If we already use JWT Bearer, do we still need a CSRF token after login?”

APIs that exclusively accept client-attached **Authorization: Bearer** with no cookie/browser-managed fallback typically do not face traditional browser CSRF on those routes. However, **cookie-based login/refresh/logout**, BFFs, or gateway session cookies must still be evaluated separately for CSRF. Backend statelessness is not the sole criterion.

## 14. HTTP Defense Layers Still Required

| Defense Layer | Effect and Limitations |
| --- | --- |
| **HttpOnly session cookie** | Reduces JS reading the session ID; browser can still auto-send cookies |
| **Secure + HTTPS/HSTS** | Protects cookies/responses in transit, does not prove request intent |
| **SameSite** | Limits many cross-site requests; same-site is not always trustworthy |
| **CORS allowlist** | Restricts which JS origins can read JSON CSRF tokens and use credentials; does not replace token verification |
| **CSP + XSS defense** | Reduces risk of same-origin malicious scripts reading XSRF tokens or calling APIs |
| **HTTP firewall** | Blocks certain anomalous requests, does not replace CsrfFilter |
| **Authentication + authorization** | Verifies identity/permissions independently of CSRF tokens |
| **Session fixation protection** | Mitigates pre-login session ID abuse; still requires CSRF token resync |
| **Cache-Control: no-store** | Prevents shared caches from storing session-scoped token responses |

Never put **CSRF tokens, JSESSIONID, or JWTs** in URLs, logs, analytics, or error responses. When debugging, log exception types, routes, authentication outcomes, and correlation IDs—never secrets.

## 15. Practice Exercises

**Exercise A — Before/after login:** With formLogin and default session CSRF, fetch anonymous token A, log in using A, then test A on an API POST and token B after bootstrap GET. Explain the results based on repository and strategy.

**Exercise B — Proper logout order:** Log in and hold B, send POST logout with B, confirm server logout, then fetch token C. Prove C grants no access to protected APIs while anonymous.

**Exercise C — Cookie repository:** Switch to CookieCsrfTokenRepository for a same-origin SPA with a raw handler. Observe whether the XSRF cookie is cleared/recreated across auth transitions and which GET materializes the token.

**Exercise D — Race condition:** Intentionally delay the anonymous token GET response, log in, fetch the authenticated token, and let the stale response arrive afterward. Verify epochs prevent the stale token from overwriting.

**Exercise E — Multiple tabs:** Open two tabs, log in/out in tab A and POST from tab B; design an auth-changed signal and fresh-token fetch flow.

**Exercise F — Cross-origin:** SPA at app.example.com, API at api.example.com, cookie sessions. Compare post-login bootstrap GET with and without credentials include; verify CORS allowlist, preflight, and cookie policies.

**Exercise G — WebFlux:** Use SecurityWebFilterChain, a Mono<CsrfToken> endpoint, and a CSRF-protected POST API. Test Reactive authentication/logout lifecycles with real WebSession/cookies and Mono subscription.

**Exercise H — Failed login:** Submit a wrong password, verify the SPA does not report authenticated state, and check whether session/CSRF state changed before allowing further actions.

## 16. Principles to Remember

1. **Login/logout are authentication boundaries:** once the backend confirms success, the frontend must never blindly reuse old tokens.
2. **POST login needs the pre-login token** and **POST logout needs the active pre-logout token**, whenever those endpoints use CSRF protection.
3. **CsrfAuthenticationStrategy and CsrfLogoutHandler** in Servlet can clear old tokens; **deferred loading** means new tokens may only appear on the next GET.
4. **GET /api/csrf** must use the matching repository, cookie/session, and request handler, materialize the token, and disallow shared caching.
5. **Session IDs and CSRF tokens have separate lifecycles:** session IDs may rotate for session fixation protection; tokens may be cleared independently.
6. **Raw XSRF cookies and XOR-masked tokens have different formats**, so keep frontend and request handler aligned after every refresh.
7. **Cross-origin SPAs need proper credentials and CORS** for both token GETs and write operations, yet CORS does not replace CSRF.
8. **Synchronize state across concurrent requests and multiple tabs**, never letting stale GETs overwrite fresh tokens or retrying unsafe POSTs just on 403.
9. **WebFlux has its own APIs and lifecycle mechanics**, requiring tests against real Reactive authentication/logout.
10. **CSRF tokens do not replace XSS prevention, authentication, authorization, cookie hardening, and input validation**; verify data state in tests.

A resilient Spring Security SPA executes the exact order at every boundary: **confirm login/logout succeeded with the backend → synchronize active cookies/session → fetch a CSRF token matching the new state → enable subsequent write operations**. That prevents stale-token errors and preserves consistent HTTP protection whenever users sign in, sign out, or switch accounts.
