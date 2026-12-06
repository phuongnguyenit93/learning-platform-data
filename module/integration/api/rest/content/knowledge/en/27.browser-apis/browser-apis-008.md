# CSRF When Browsers Automatically Send Cookies or Credentials

## 1. The Problem: An HTTP-Valid Request Not Initiated Intentionally by the User

An employee is logged in to **https://shop.example.com** with a session cookie. An external site tricks the browser into sending **POST /api/orders/123/cancel** along with that cookie. If the server checks only the session without verifying intent/origin, the order can be canceled under the employee's identity.

**CSRF** occurs when an untrusted party causes the **victim's browser** to send a request carrying **automatically attached credentials**. The attacker usually **does not need to read the response** to trigger side effects.

This lesson belongs to **Browser APIs** in the **INTEGRATION_API_REST** module, connecting resources/URIs, HTTP methods/statuses, caching, idempotency, OpenAPI, authentication, authorization, errors, and Java/Spring. The focus is **unsafe requests with cookies/sessions**.

**Objectives:** recognize CSRF, distinguish CORS/XSS, configure **Spring Security CSRF**, send tokens via Fetch, and test `403` rejections.

## 2. Threat Model: Which Credentials Are Sent Automatically by Browsers?

Not every authenticated API carries the same CSRF risk. The core question is: **can another site make the browser send a request with valid credentials without knowing those credentials?**

| Mechanism | Can Credentials Be Attached Automatically? | CSRF Assessment |
| --- | --- | --- |
| **Session/remember-me cookie** | Yes, per `Domain`/`Path`/`Secure`/`SameSite` and browser policy. | **At risk** on state-changing operations; requires CSRF defense. |
| **JWT/access token inside a cookie** | Yes; JWT format does not change how cookies are sent. | **Similar risk** to session cookies. |
| **Browser-cached HTTP Basic/Digest** | Browser may reuse credentials within the protection space. | **At risk** on browser-accessible endpoints. |
| **TLS client certificate (mTLS)** | Browser may send a selected certificate in the TLS session. | **Not immune to CSRF by default**. |
| **Bearer token in `Authorization` header explicitly set by JS** | External sites neither hold the token nor can set arbitrary headers to the API. | Lower traditional CSRF risk, yet still assess XSS, CORS, and token leakage. |
| **API key attached by a backend client** | Not an ambient browser credential. | Traditional CSRF is usually not the primary vector; still enforce authn/authz. |

**CSRF succeeds** when the browser sends a request with ambient credentials to a side-effecting action and the server fails to verify origin/intent. **CORS blocking response reads does not mean the request did not execute.**

### 2.1. CSRF Is Neither XSS Nor CORS

- **CSRF** abuses existing ambient credentials to issue unintended requests; it does not require running JavaScript inside the target origin.
- **XSS** is executing script inside a trusted origin. If XSS can run code with the user's privileges, it can usually read or use CSRF tokens—so **CSRF tokens do not cure XSS**.
- **CORS** is a browser mechanism governing **cross-origin scripts' response-read access and preflighted requests**. CORS does not block HTML forms, navigations, or requests already processed server-side.
- **Object/tenant authorization** remains mandatory: a valid CSRF token never grants permission to view or modify another user's order.

## 3. Origin, Site, and When Cookies Are Sent

**Origin** = scheme + host + port. **Site** in modern `SameSite` rules is typically scheme + registrable domain (public suffix + 1):

| Address Pair | Relationship |
| --- | --- |
| **https://app.example.com** and **https://api.example.com** | **Cross-origin**, yet typically **same-site**. |
| **https://shop.example.com** and **https://evil.example.net** | Cross-origin and cross-site. |
| **http://shop.example.com** and **https://shop.example.com** | Different schemes, **cross-site** under schemeful `SameSite`. |
| **https://shop.example.com:443** and **https://shop.example.com:8443** | Cross-origin, yet same-site. |

A compromised subdomain can still be **same-site**; **`SameSite` does not replace `Origin` checks or CSRF tokens**.

Cookies are sent by browsers only when scope and policies align:

- **`Domain`**: host-only cookies do not expose to subdomains; wide `Domain` expands the trust surface.
- **`Path`**: restricts URL paths receiving the cookie, **not a strong security boundary** across apps on the same host.
- **`Secure`**: sent only over secure transport, requiring HTTPS.
- **`HttpOnly`**: scripts cannot read the cookie value directly; **does not stop the browser from sending the cookie**, so it does not prevent CSRF.
- **`SameSite`**: governs attaching cookies in certain cross-site contexts. It is an important defense yet depends on navigation mode, browser, and third-party cookie rules.

### 3.1. SameSite Reference Table

| Session Cookie Attribute | Core Behavior | Limitations |
| --- | --- | --- |
| **`SameSite=Strict`** | Strongly restricts sending cookies from cross-site contexts. | Can break inbound link navigation from other sites; same-site subdomains remain an issue. |
| **`SameSite=Lax`** | Usually omitted on cross-site subresources/`POST`; can be sent on **safe top-level navigations** such as `GET`. | **`GET` must have zero side effects**; some browsers apply temporary exceptions for newly created cookies under default Lax. |
| **`SameSite=None; Secure`** | Permits cross-site contexts where browser/third-party cookie policies allow. | **Not an anti-CSRF mechanism**; requires tokens/`Origin` and proper CORS. |
| **`SameSite` omitted** | Many modern browsers default to Lax-like behavior. | Do not rely on defaults; configure explicitly and test target browsers. |

Cookie behavior varies across browsers and versions; never rely on testing a single browser.

## 4. An HTTP Scenario Illustrating CSRF

A flawed design lets a form `POST` mutate order state while checking only the session:

~~~http
POST /api/orders/123/cancel HTTP/1.1
Host: shop.example.com
Cookie: SESSION=<session-id>
Content-Type: application/x-www-form-urlencoded
Origin: https://untrusted.example.net

reason=changed-my-mind
~~~

A cross-site page can create an HTML form like this (lab illustration only, never use against external systems):

~~~html
<form action="https://shop.example.com/api/orders/123/cancel"
      method="post">
  <input type="hidden" name="reason" value="changed-my-mind">
  <button type="submit">Send request</button>
</form>
~~~

HTML forms send **`urlencoded`, `multipart`, or `text/plain`** without needing CORS read permission; if the cookie attaches and the server checks only the session, the action can succeed.

**CORS does not block form `POST`s.** **`SameSite=Lax`** usually blocks cookies on cross-site `POST`s, yet other cookies, same-site subdomains, and browser exceptions remain.

### 4.1. GET Must Not Cause Side Effects

**`GET /api/orders/123/cancel`** or **`GET /logout`** violates HTTP safe-method semantics; simple navigations can trigger them, and `SameSite=Lax` still attaches cookies on top-level `GET`s. Move mutations to **`POST`/`PATCH`/`DELETE`** with CSRF protection.

**`GET`/`HEAD`/`OPTIONS`** must not perform business mutations; access logs/metrics are acceptable technical side effects.

## 5. Defense in Depth: Choosing Controls by Trust Boundary

| Control | Role | Cannot Solve Alone |
| --- | --- | --- |
| **Session-bound synchronizer CSRF token** | Proves a state-changing request came from a page/client served within the valid session. | Does not cure XSS or enforce object permissions. |
| **Session-bound signed double-submit cookie** | Fits stateless architectures with proper HMAC design and cookie scoping. | Naive value comparison without session binding is vulnerable to cookie injection. |
| **`SameSite=Lax`/`Strict`**, `Secure`, `HttpOnly` | Reduces automatic cookie attachment in many cross-site flows; protects session confidentiality. | Does not stop same-site attackers or legacy browsers. |
| **`Origin`/`Referer` validation** | Checks the source of unsafe requests on the server. | Headers can be absent or altered by proxies; needs an explicit fallback policy. |
| **Fetch Metadata** such as `Sec-Fetch-Site` | Detects requests arriving from cross-site contexts. | Older/non-browsers may omit it; same-site is not automatically trusted. |
| **CORS allowlist and JSON-only requests** | Restricts cross-origin JS and triggers preflight via non-simple headers. | HTML forms/navigations and server flaws still need defense. |
| **Authentication + authorization** | Decides who is allowed to do what to a resource. | Does not prove the user intentionally triggered a `POST`. |

With **session cookies**, combine **CSRF tokens + `SameSite` + `Origin`/Fetch Metadata + per-order authorization** according to your threat model.

### 5.1. How Synchronizer Tokens Work

1. After establishing a valid session, the server generates an **unpredictable token using a secure RNG**, bound to the session or verifiable server storage.
2. The server delivers the token to HTML/JS running in a **trusted origin** via hidden form fields, same-origin responses, or an equivalent designed channel.
3. On `POST`/`PATCH`/`PUT`/`DELETE`, the client sends the token in a **custom header** or form field—**never in the URL**.
4. The server compares the token against the session-bound value/object and **rejects before executing side effects** if missing or invalid.
5. Upon login/logout/session rotation, the client receives a token for the new session; stale tokens are not accepted by default.

~~~http
POST /api/orders/123/cancel HTTP/1.1
Host: shop.example.com
Cookie: SESSION=<session-id>
Content-Type: application/json
X-CSRF-TOKEN: <csrf-token>

{"reason":"changed-my-mind"}
~~~

**The cookie attaches automatically**, while **`X-CSRF-TOKEN`** is supplied explicitly by the trusted client. A CSRF token **does not replace an access token, idempotency key, or object authorization**.

### 5.2. Double-Submit Cookies: Avoid Naive Comparisons

Double-submit sends the token in both a **cookie and a header/form field**, and the server compares them. Comparing two strings without binding to a session is vulnerable to **cookie injection**. A stronger form uses a **server-side HMAC binding session and nonce**, rather than letting clients mint matching values.

Evaluate `CookieCsrfTokenRepository`, token masking, cookie scoping, and request handlers for your Spring version. When sessions exist, server-managed Spring tokens are generally safer than rolling custom crypto.

## 6. How Origin, Fetch Metadata, and CORS Support CSRF Defense

### 6.1. Server-Side Origin Checks for Unsafe Methods

`Origin` carries the scheme/host/port of the request source. For unsafe cookie requests, match `Origin` against an **allowlist**; proxies must normalize `Host`/`Forwarded` headers rather than trusting client-supplied headers.

A complementary defense policy:

~~~text
Unsafe request carrying a session cookie:
  1. Spring Security authenticates the session.
  2. Verify the CSRF token matches the session and is present.
  3. If Origin is present, match scheme + host + port exactly
     against a trusted allowlist; reject invalid Origins.
  4. If Origin is absent, evaluate Referer or an explicit fallback policy.
  5. Domain service verifies actor permissions on the actual order.
~~~

`Origin` can be **absent/`null`**, and `Referer` can be stripped; define clear fallback rules. For non-browser clients lacking these headers, use a separate API authentication path instead of carving broad exceptions that weaken CSRF.

### 6.2. Fetch Metadata Detects Cross-Site Requests

Supporting browsers send headers such as:

~~~http
Sec-Fetch-Site: cross-site
Sec-Fetch-Mode: navigate
Sec-Fetch-Dest: document
~~~

The backend can reject state-changing requests with `Sec-Fetch-Site: cross-site` outside defined exceptions. However, `same-site` **does not mean every subdomain is trusted**, and older browsers/non-browsers omit Fetch Metadata. Hence Fetch Metadata only complements CSRF tokens and `Origin` policies. Avoid breaking legitimate OAuth callbacks, payment flows, or webhooks without analyzing their call paths; those flows need dedicated authentication/anti-forgery checks.

### 6.3. CORS Does Not Prevent CSRF on Its Own

Cross-origin `fetch` with `X-CSRF-TOKEN` or JSON typically triggers an **`OPTIONS` preflight**; if disallowed, the browser blocks that request path. **This does not replace CSRF tokens:**

- HTML forms with simple content types can still send **`POST` without CORS permission**.
- Overly permissive parsers might accept `text/plain` as JSON or mutate state on `GET`, bypassing the "JSON-only API" assumption.
- A misconfigured CORS allowlist reflecting any `Origin`, especially with credentials, weakens or eliminates those boundaries.
- Browser blocking of **response reads** does not guarantee **side effects did not happen**.

Never combine **`Access-Control-Allow-Origin: *`** with **`Allow-Credentials: true`**; allowlist only required origins, methods, and headers.

## 7. Spring Boot / Spring Security: Session APIs with CSRF Enabled

The following example targets **Spring Boot 3, Spring MVC, and Spring Security 6** for a web application authenticating via **session cookies**. Clients can be server-rendered HTML or a same-origin SPA. Spring Security provides **`CsrfFilter`**, which requires CSRF tokens on unsafe methods by default when CSRF protection is enabled.

### 7.1. SecurityFilterChain Keeping CSRF Enabled

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
class BrowserSessionSecurity {
    @Bean
    SecurityFilterChain browserSecurity(HttpSecurity http)
            throws Exception {
        return http
                .authorizeHttpRequests(auth -> auth
                        .requestMatchers("/public/**").permitAll()
                        .anyRequest().authenticated())
                .formLogin(Customizer.withDefaults())
                .csrf(Customizer.withDefaults())
                .build();
    }
}
~~~

**`CsrfFilter`** uses session-bound tokens by default and validates them before mutations. Spring Security 6 uses **deferred tokens** and **masking** against compression side channels; avoid outdated guides whose custom handlers disable those protections.

**`formLogin`** can return **`302`** redirects to login rather than `401` JSON for APIs; configure an appropriate entry point. **CSRF `403` differs from authorization `403`**, despite sharing the same status code.

### 7.2. Controller Protecting the Domain and Avoiding Work on GET

~~~java
import java.util.UUID;
import org.springframework.http.ResponseEntity;
import org.springframework.security.core.Authentication;
import org.springframework.web.bind.annotation.*;

interface OrderCommandService {
    void cancelAuthorized(String actor, UUID orderId, String reason);
}

record CancelOrder(String reason) {}

@RestController
@RequestMapping("/api/orders")
class OrderCommandController {
    private final OrderCommandService service;

    OrderCommandController(OrderCommandService service) {
        this.service = service;
    }

    @PostMapping("/{id}/cancel")
    ResponseEntity<Void> cancel(
            @PathVariable UUID id,
            @RequestBody CancelOrder command,
            Authentication authentication) {
        service.cancelAuthorized(
                authentication.getName(), id, command.reason());
        return ResponseEntity.noContent().build();
    }
}
~~~

**`cancelAuthorized`** checks tenant/order ownership, state transitions, and transactions; add validation, Problem Details, and idempotency as needed. **CSRF does not replace authorization.**

### 7.3. Server-Rendered HTML Forms

In HTML-rendered apps, the server injects the token into a **hidden field**. Spring Security integrates with supported form/view engines to supply the CSRF token. Resulting structure:

~~~html
<form method="post" action="/orders/123/cancel">
  <input type="hidden" name="_csrf"
         value="TOKEN_RENDERED_BY_TRUSTED_SERVER">
  <input name="reason" value="changed-my-mind">
  <button type="submit">Cancel order</button>
</form>
~~~

The token must be rendered per session by the server, **never a hardcoded placeholder**. This assumes a dedicated HTML form endpoint **/orders/.../cancel**; the JSON controller **/api/orders/.../cancel** uses `fetch` rather than disabling CSRF to avoid body issues.

### 7.4. Token Endpoint for a Same-Origin SPA

A same-origin SPA can fetch the CSRF token from an authenticated endpoint; for example:

~~~java
import java.util.Map;
import org.springframework.http.CacheControl;
import org.springframework.http.ResponseEntity;
import org.springframework.security.web.csrf.CsrfToken;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
class CsrfTokenController {
    @GetMapping("/api/csrf")
    ResponseEntity<Map<String, String>> csrf(CsrfToken token) {
        return ResponseEntity.ok()
                .cacheControl(CacheControl.noStore())
                .body(Map.of(
                        "headerName", token.getHeaderName(),
                        "token", token.getToken()));
    }
}
~~~

The endpoint receives **`CsrfToken`** from Spring Security, sets **`no-store`**, and never logs it or grants CORS to untrusted origins. In Spring Security 6, the token may be **masked**; send back the exact value accepted by the configured handler/repository.

### 7.5. Fetch Sending the Token Alongside Cookies per Policy

~~~javascript
async function cancelOrder(orderId, reason) {
  const tokenResponse = await fetch("/api/csrf", {
    credentials: "same-origin",
    cache: "no-store",
    headers: { Accept: "application/json" }
  });
  if (!tokenResponse.ok) {
    throw new Error("Cannot obtain CSRF token");
  }
  const { headerName, token } = await tokenResponse.json();

  const response = await fetch(
    "/api/orders/" + encodeURIComponent(orderId) + "/cancel",
    {
      method: "POST",
      credentials: "same-origin",
      headers: {
        "Content-Type": "application/json",
        [headerName]: token
      },
      body: JSON.stringify({ reason })
    }
  );
  if (!response.ok) {
    throw new Error("Cancel failed: HTTP " + response.status);
  }
}
~~~

Fetch defaults to **`credentials: "same-origin"`**; written explicitly here for test clarity. Never put tokens in URLs/logs; refresh them after session changes, and never retry `POST` infinitely. **XSS can still use the token**, so XSS/CSP defenses remain vital.

### 7.6. Cookie Flags Are Supporting Layers, Not Token Replacements

Example session cookie configuration in Spring Boot (requires HTTPS in production):

~~~properties
server.servlet.session.cookie.secure=true
server.servlet.session.cookie.http-only=true
server.servlet.session.cookie.same-site=lax
~~~

Constrain **`Domain`/`Path`**; the **`__Host-`** prefix enforces `Secure`, `Path=/`, and no `Domain`. Cookie flags **do not replace CSRF tokens or domain permissions**.

## 8. Cross-Origin SPAs and Cookies: Configuring CORS Without Dropping CSRF

**https://app.example.com** calling **https://api.example.com** is **cross-origin, same-site**. Fetch requires **`credentials: "include"`**, while the API needs a CORS allowlist and **still validates CSRF tokens**.

Example Spring Web MVC configuration bean for CORS:

~~~java
import java.util.List;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.web.cors.CorsConfiguration;
import org.springframework.web.cors.CorsConfigurationSource;
import org.springframework.web.cors.UrlBasedCorsConfigurationSource;

@Configuration
class BrowserCorsConfig {
    @Bean
    CorsConfigurationSource corsConfigurationSource() {
        CorsConfiguration config = new CorsConfiguration();
        config.setAllowedOrigins(
                List.of("https://app.example.com"));
        config.setAllowedMethods(
                List.of("GET", "POST", "PATCH", "DELETE", "OPTIONS"));
        config.setAllowedHeaders(
                List.of("Content-Type", "X-CSRF-TOKEN"));
        config.setAllowCredentials(true);

        UrlBasedCorsConfigurationSource source =
                new UrlBasedCorsConfigurationSource();
        source.registerCorsConfiguration("/api/**", config);
        return source;
    }
}
~~~

In `SecurityFilterChain`, add **`.cors(Customizer.withDefaults())`** to handle preflight; never echo arbitrary `Origin`s or use wildcards with credentials.

Corresponding client code:

~~~javascript
const csrfResponse = await fetch(
  "https://api.example.com/api/csrf",
  { credentials: "include", cache: "no-store" }
);
if (!csrfResponse.ok) throw new Error("CSRF init failed");
const csrf = await csrfResponse.json();

const result = await fetch(
  "https://api.example.com/api/orders/123/cancel",
  {
    method: "POST",
    credentials: "include",
    headers: {
      "Content-Type": "application/json",
      [csrf.headerName]: csrf.token
    },
    body: JSON.stringify({ reason: "user-requested" })
  }
);
~~~

If the SPA lives on a **different site**, cookies may need **`SameSite=None; Secure`**, yet third-party cookie blocking can still prevent them. Consider a **BFF/OAuth-OIDC** architecture rather than relaxing CORS/`SameSite` globally.

With **`CookieCsrfTokenRepository.withHttpOnlyFalse()`**, only the **CSRF** cookie is readable by JS; the **session cookie stays `HttpOnly`**. Spring Security 6 requires an SPA request handler compatible with **masked tokens**, especially across login/logout.

## 9. When Can a Stateless API Omit CSRF Tokens?

An API that **only accepts a Bearer `Authorization` header**, without ambient browser credentials, generally **does not face traditional CSRF**. The condition is being **truly bearer-only**, not merely labeled REST, JWT, or SPA.

| Architecture | CSRF Decision |
| --- | --- |
| Web login with session cookies | **Keep CSRF protection** for unsafe methods. |
| SPA storing JWT **inside an auto-sent cookie** | **CSRF protection still needed**. |
| Mobile/backend API, explicit Bearer header, zero ambient browser credentials | Can **disable CSRF on that specific security chain** after verifying the threat model. |
| HTTP Basic/cached credentials or browser mTLS | **Do not assume immune to CSRF**. |
| Application mixing web sessions and Bearer M2M | **Separate security chains** and route ownership cleanly. |

Example **separate** security chain for machine-to-machine endpoints:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.annotation.Order;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.annotation.web.configurers.AbstractHttpConfigurer;
import org.springframework.security.config.http.SessionCreationPolicy;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
class MachineApiSecurity {
    @Bean
    @Order(1)
    SecurityFilterChain machineApi(HttpSecurity http) throws Exception {
        return http
                .securityMatcher("/m2m/**")
                .sessionManagement(s -> s.sessionCreationPolicy(
                        SessionCreationPolicy.STATELESS))
                .csrf(AbstractHttpConfigurer::disable)
                .authorizeHttpRequests(auth -> auth
                        .anyRequest().hasAuthority("SCOPE_orders.write"))
                .oauth2ResourceServer(oauth -> oauth.jwt(
                        Customizer.withDefaults()))
                .build();
    }
}
~~~

This chain **matches only `/m2m/**`** and uses only Bearer tokens. In the same app, section 7's browser chain takes **`@Order(2)`** and **keeps CSRF enabled**; never allow cookie/session routes into the CSRF-exempt chain.

Bearer-only APIs must still defend against **XSS, token theft, replay, and BOLA**, and enforce TLS/scopes/tenant checks and idempotency; being CSRF-exempt does not make an API automatically secure.

## 10. Edge Cases for Browser APIs

- **Login CSRF:** an external page can try logging the victim into an **attacker-controlled account** to skew transaction context. Login forms and OAuth/OIDC redirects need CSRF/`state` protection, not just post-login business `POST`s.
- **Logout CSRF:** `GET`-based logout can be triggered via links/navigation. Prefer CSRF-protected `POST` or framework-supported logout flows, avoiding session changes via `GET`.
- **Cookie lifetime / session fixation:** bind CSRF tokens to session lifecycles; after authentication/logout/session rotation, clients may need to fetch a fresh token. Never retry unsafe `POST`s indefinitely with expired tokens.
- **Subdomain takeover / cookie injection:** an attacker controlling a same-site subdomain can undermine `SameSite` assumptions or naive double-submit. Scope hosts tightly, check `Origin`, and bind tokens to sessions.
- **WebSocket:** browsers attach cookies during WebSocket handshakes. If a server accepts upgrades from any origin, **cross-site WebSocket hijacking** becomes possible; verify **`Origin`**, session/permissions, and handshake/message authorization. Fetch CORS does not automatically protect WebSockets.
- **CORS preflight:** normally **`OPTIONS`** without cookies; process before authentication and do not require CSRF tokens on `OPTIONS`.
- **Response caching:** **`/api/csrf`** returning session-bound tokens needs **`Cache-Control: no-store`**, never public CDN caching or cross-user token mixing.

### 10.1. HTTP Statuses and Error Contract

| Scenario | Expected Outcome |
| --- | --- |
| No valid session or expired session cookie | **`401`** for JSON APIs if an entry point is configured; web form flows may **`302`** to login. |
| Logged in, missing/invalid CSRF token on `POST` | **`403 Forbidden`**, service is **not** invoked. |
| Valid CSRF token, lacks order permissions | **`403` or `404`** per domain policy; do not disclose order existence. |
| Valid CSRF and permissions, cancellation succeeds | **`204 No Content`** or status per API contract. |
| `GET`/`HEAD`/`OPTIONS` with no side effects | Return status per HTTP semantics; no CSRF token needed just to read. |
| Unsupported `Content-Type` or malformed JSON | **`415`/`400`** per contract; never disable CSRF to work around these errors. |

Do not treat every `403` as a CSRF failure. Use internal error codes, safely labeled metrics, and tracing to separate **CSRF rejection** from **access denied**. When returning Problem Details for CSRF errors, exclude tokens or session internals from the error body. On `403`, discourage clients from auto-retrying the same mutation until session/token state and user intent are resolved.

## 11. Testing CSRF Over HTTP and in Real Browsers

### 11.1. Minimum Test Matrix

| ID | Request / Environment | Expected |
| --- | --- | --- |
| C01 | `POST` with session, **no CSRF token** | **`403`**, service not invoked. |
| C02 | `POST` with session, wrong-session or tampered token | **`403`**, zero side effects. |
| C03 | `POST` with session and valid token, authorized actor | **`204`** per contract, exactly one mutation. |
| C04 | `POST` with valid token, actor does not own order | **`403`/`404`** from domain, no data leaked. |
| C05 | `GET /api/orders/{id}` without CSRF token | `GET` succeeds per authn/authz, **no state change**. |
| C06 | Cross-site HTML form with `SameSite=None` cookie | Mutation rejected without CSRF token, regardless of response readability. |
| C07 | SPA on an origin outside CORS allowlist | CORS blocks non-simple cross-origin scripts; server still blocks unsafe simple requests lacking CSRF. |
| C08 | Login/logout/session rotation while SPA holds old token | Old token not accepted by default; client fetches token for new session. |
| C09 | Controlled same-site cross-origin subdomain | Cannot bypass token/`Origin` policy solely via `SameSite`. |
| C10 | `/m2m/**` Bearer-only vs. `/api/**` cookie-session | Only M2M chain is CSRF-exempt; browser session routes stay protected. |

### 11.2. Spring MockMvc with spring-security-test

Assuming **BrowserSessionSecurity** and **OrderCommandController** from section 7, plus a test fixture granting order permission:

~~~java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.http.MediaType;
import org.springframework.test.web.servlet.MockMvc;

import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.*;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.*;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.*;

@SpringBootTest
@AutoConfigureMockMvc
class OrderCsrfIT {
    @Autowired MockMvc mvc;
    private static final String ID =
            "11111111-1111-4111-8111-111111111111";

    @Test
    void noCsrfTokenIsForbidden() throws Exception {
        mvc.perform(post("/api/orders/{id}/cancel", ID)
                .with(user("alice"))
                .contentType(MediaType.APPLICATION_JSON)
                .content("{\"reason\":\"requested\"}"))
            .andExpect(status().isForbidden());
    }

    @Test
    void invalidCsrfTokenIsForbidden() throws Exception {
        mvc.perform(post("/api/orders/{id}/cancel", ID)
                .with(user("alice"))
                .with(csrf().useInvalidToken())
                .contentType(MediaType.APPLICATION_JSON)
                .content("{\"reason\":\"requested\"}"))
            .andExpect(status().isForbidden());
    }

    @Test
    void validCsrfTokenAllowsAuthorizedCommand() throws Exception {
        mvc.perform(post("/api/orders/{id}/cancel", ID)
                .with(user("alice"))
                .with(csrf())
                .contentType(MediaType.APPLICATION_JSON)
                .content("{\"reason\":\"requested\"}"))
            .andExpect(status().isNoContent());
    }
}
~~~

**Prerequisites:** include **`spring-security-test`**, keep security filters active, and provide an **`OrderCommandService`** fixture where `alice` has cancel permission. If the service rejects due to a domain rule, the third test will return that domain error rather than `204`. `csrf()` is a `MockMvc` request post-processor; **it does not prove the browser received cookies and transmitted tokens properly**.

### 11.3. Real Browser Round-Trip Testing

In a permitted test environment, run browser automation or local/staging integration tests:

1. Log in, inspect **`Secure`/`HttpOnly`/`SameSite`** cookie flags, and obtain a token via **`GET /api/csrf`**; confirm **`no-store`** response.
2. Send `POST` with the cookie and **missing token** or **invalid token**: `403`, database unchanged.
3. Send `POST` with a valid token: expected business status; cancel must enforce owner checks.
4. Switch to an untrusted origin and submit an **HTML form**; verify browser cookie handling and zero server side effects.
5. From **`app.example.com`**, call **`api.example.com`** with `credentials: "include"` and CORS allowlist; test rejected origins and invalid preflights.
6. Log out/re-login or rotate sessions and confirm old-lifecycle tokens are rejected as designed.

**Do not rely solely on seeing "CORS blocked" in DevTools**: verify in the DB/audit log that no side effect occurred. For Browser API tests, behavior depends on real scheme, origin, `SameSite`, browser, and cookie settings; **`MockMvc` alone cannot simulate all of these**.

## 12. Exercise: Orders SPA and Staff Accounts

**Context:** frontend runs at **https://app.example.com**, backend at **https://api.example.com**. Staff log in via API session cookies. Someone proposes **`SameSite=None; Secure`** so the frontend can call the API and disabling CSRF because a CORS allowlist is present. An endpoint **`GET /api/orders/{id}/approve`** approves orders. The API also has **`/m2m/**`** routes for batch jobs using Bearer JWTs.

**Tasks:** (1) Classify origin/site for app and API. (2) Identify at least three risks in the proposal. (3) Recommend cookie flags, CSRF token flow, and CORS/`Origin` policy. (4) Refactor `GET approve` to the proper HTTP method. (5) Define the acceptable scope for disabling CSRF on `/m2m/**`. (6) Write at least four tests covering CSRF, resource permissions, and misconfiguration.

**Solution guide:** app and API are **cross-origin yet same-site** under matching HTTPS and registrable domain; `fetch` needs `credentials: "include"` and an origin allowlist. **Never disable CSRF on session routes**; issue tokens from a same-origin/allowlisted-origin endpoint, send them via headers on unsafe requests, and never put tokens in URLs or public caches. Set `Secure`, `HttpOnly` (on session), and `SameSite` matching the real flow; use **`SameSite=None` only when cross-site is truly required**. Move approve to **`POST`/`PATCH`** with token + domain authorization. Only the **Bearer-only stateless `/m2m/**`** chain may disable CSRF after verifying it accepts no ambient browser credentials. Test missing/invalid token (`403`), valid token without permission (rejected), untrusted-origin form leaving DB untouched, and CORS rejecting unknown origins.

## 13. Implementation Checklist

- [ ] Classify credentials: cookie/session, browser Basic/mTLS, or explicit Bearer header.
- [ ] **`GET`/`HEAD`/`OPTIONS`** execute no business commands; unsafe methods follow proper semantics.
- [ ] Session/ambient-credential routes validate **CSRF tokens** before side effects.
- [ ] Tokens have strong entropy, proper session binding, and never appear in URLs, logs, or public caches.
- [ ] Session cookies set **`Secure`, `HttpOnly`, `SameSite`, `Domain`/`Path`** properly over real HTTPS.
- [ ] **CORS allowlists**, `Origin`, and Fetch Metadata act as supporting layers, never replacing CSRF tokens.
- [ ] SPAs implement token retrieval/submission/refresh across login/logout/session rotation.
- [ ] Stateless Bearer-only routes live in an isolated security chain; never disable CSRF application-wide.
- [ ] Domain services still enforce tenant/object authorization, idempotency, and concurrency.
- [ ] Tests cover `403` on missing/invalid tokens, real browser flows, subdomains, redirects/CORS, and zero side effects.

**Conclusion:** **CSRF does not depend on whether an API is labeled REST, uses JSON, or uses JWTs; it depends on whether the browser automatically sends credentials**. For cookies/sessions, require **server-verified CSRF tokens**, sound cookie and origin policies, zero state mutations on `GET`, and intact **authentication and object-level authorization**. CORS and `SameSite` are supporting layers; exempt only endpoints genuinely free of ambient browser credentials, with explicit boundaries and tests.
