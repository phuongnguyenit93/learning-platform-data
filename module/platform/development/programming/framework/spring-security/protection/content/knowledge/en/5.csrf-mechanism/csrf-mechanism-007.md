# Distinguishing CSRF Tokens from Session IDs and Access Tokens

## Learning Objectives

After this lesson in the **CSRF Mechanism** chapter, learners can:

- Accurately explain the three concepts—**CSRF token**, **session ID**, and **access token**—by function, issuer, consumer, and HTTP transport.
- Answer three distinct questions: **Which session is sending the request?**, **Which resources is the request authorized to access?**, and **Does this state-changing request satisfy CSRF protection?**
- Distinguish **browser-automatically-sent credentials** from values **actively sent** by a form or JavaScript, and understand how token storage/transport impacts CSRF risk.
- Analyze scenarios involving JWT access tokens in cookies, access tokens in the `Authorization` header, session cookies, and CSRF tokens in forms/headers.
- Avoid confusing CSRF tokens with **authentication cookies**, `refresh token`s, `OAuth state`, or anti-duplicate-submission tokens.
- Apply these concepts accurately when configuring Spring Security **Servlet** and **Reactive/WebFlux**, and when interpreting `401`/`403` test results.
- Recognize design flaws such as using session IDs as CSRF tokens, using access tokens as CSRF tokens, placing secrets in URLs, or disabling CSRF merely because an API is called "JWT/stateless".

## 1. Three Token Types, Three Security Questions

Suppose an application exposes an endpoint to update a shipping address:

~~~http
POST /account/shipping-address HTTP/1.1
Host: app.example.com
Cookie: JSESSIONID=SID_A
Content-Type: application/x-www-form-urlencoded

city=HaNoi
~~~

A **Session ID** like `SID_A` helps the server look up a logged-in session, such as Alice's. From this session, the server retrieves account details, permissions, and session data.

In another architecture, an API may require an **access token**:

~~~http
PATCH /api/account/shipping-address HTTP/1.1
Host: api.example.com
Authorization: Bearer eyJ...
Content-Type: application/json

{"city":"HaNoi"}
~~~

An access token is a credential checked by a resource/API to decide under which scope of authority a request may be processed. In OAuth 2.0, it represents access delegated to a client according to scopes/claims and the resource server's policies. In custom implementations, applications may likewise refer to their API token as an access token.

Neither case directly answers: **was a state-changing request initiated by a legitimate application page in accordance with CSRF defense?** If the browser can automatically send authentication cookies on a request triggered by another website, the server can identify the right user while still processing a forged action.

A **CSRF token** is an additional value used to verify the legitimacy of such requests. It is sent by a legitimate client via a **form field or HTTP header** and verified by the server against the expected token/context.

> **Three non-interchangeable roles:** A session ID identifies a **session**; an access token grants/represents **authority to call an API**; a CSRF token helps verify **the legitimate source of a state-changing request** when the browser automatically sends credentials.

A CSRF token does not constitute absolute proof that "the user clicked the button". It mitigates a specific attack model: an external page can cause a browser to issue a request, yet ordinarily cannot read tokens issued by the application within a trusted origin. If XSS executes inside the target origin, an attacker can read and use the token.

~~~mermaid
flowchart LR
    B[Browser / HTTP client] -->|Cookie session ID| S[Look up user session]
    B -->|Authorization Bearer access token| A[Check API access permissions]
    B -->|Form or header CSRF token| C[Verify CSRF token]
    S --> D[Security checks and request processing]
    A --> D
    C --> D
~~~

The diagram illustrates **three functions**; it does not mean every request must simultaneously use all three token types. A session-based app typically uses session IDs and CSRF tokens; a bearer-only API may not use session cookies at all.

## 2. General Comparison Table

| Criterion | Session ID | Access Token | CSRF Token |
|---|---|---|---|
| **Primary purpose** | Look up or identify a user/application session | Prove permission to access an API/resource under an auth/authorization model | Verify a state-changing request carries a value supplied by a legitimate flow |
| **Issuer** | Session management system | Authorization server or API credential issuer | Application/CSRF defense mechanism |
| **Verifier** | Session infrastructure, authentication/security context | Resource server or token authentication layer | CSRF filter/repository/request handler |
| **Relationship to user** | Tied to **a session**, usually holding authenticated context | Can represent a user, client, or delegated authority depending on flow | Usually tied to the protected **session/context**, or verified via cookie/token policy |
| **Typical format** | Unpredictable string, e.g. `JSESSIONID`/`SESSION` cookie | Opaque string or JWT; not necessarily JWT | Random string, optionally masked or signed depending on model |
| **Common transport** | Browser-auto-attached cookie | `Authorization: Bearer ...` header; some apps place it in a cookie | `_csrf` hidden field or `X-CSRF-TOKEN`/`X-XSRF-TOKEN` header |
| **Secret needing protection?** | **Yes, highly sensitive** because holding a valid SID allows session hijacking | **Yes, highly sensitive** because anyone holding a valid bearer token wields its permissions | **Yes**, to keep off-origin sites from reading/guessing it; not an independent login credential |
| **Expiration/invalidation** | Session lifecycle; session ID rotation, logout, timeout | `exp`/lifetime, revocation, issuance and verification policies | Repository/session lifecycle and events like login, logout, token rotation |
| **Prevents CSRF on its own?** | **No** | **Not by token nature alone**; transport method affects CSRF feasibility | **Directly part of CSRF defense** |
| **Replaces auth/authorization?** | Helps identify authentication context; the string itself is not a business permission check | Credential checked during API authentication/scope evaluation | **No** |

Strings may all be called "tokens", yet **naming does not determine function**. You must clearly identify where each is issued, how the client sends it, what the server validates, and what authority is granted upon validation.

## 3. Session ID: A Session Lookup Key, Not a CSRF Token

### 3.1. How Does a Session ID Work?

In a server-rendered application using Spring MVC and servlet sessions, the typical sequence is:

1. The browser submits login credentials to the application.
2. After authentication, the application maintains the user's context in session management.
3. The browser receives a session cookie, typically `JSESSIONID` in a Servlet container depending on configuration.
4. On subsequent requests, the browser **automatically selects and sends the cookie** if hostname, path, protocol, and cookie policies match.
5. The server uses the session ID to locate the session and look up authentication/authority info per Spring Security configuration.

Illustration:

~~~http
HTTP/1.1 200 OK
Set-Cookie: JSESSIONID=sid-random-opaque; Path=/; Secure; HttpOnly; SameSite=Lax
~~~

~~~http
GET /profile HTTP/1.1
Host: app.example.com
Cookie: JSESSIONID=sid-random-opaque
~~~

`Secure` limits cookie transmission to appropriate secure connections; `HttpOnly` prevents ordinary JavaScript from reading the cookie via `document.cookie`; `SameSite` restricts certain cross-site contexts. **These attributes do not turn a session cookie into a CSRF token.**

### 3.2. Why Doesn't a Session ID Prove Request Intent?

An external website can trigger a request to the application via an HTML form, link, or navigation. The browser can still automatically send the session cookie to the target application **if cookie policies allow that request**. The external website does not need to know the session ID string to trigger a request carrying the victim's session.

An example scenario depending on cookie conditions:

~~~html
<form method="post" action="https://app.example.com/profile/email">
  <input type="hidden" name="email" value="attacker@example.test">
</form>
<script>
  document.forms[0].submit();
</script>
~~~

If the request carries the session cookie and the server requires no CSRF token, the email change can execute under the victim's identity.

Note: `SameSite=Lax` cookies are usually **not** sent in cross-site form POSTs. You cannot claim every off-site form is exploitable. To confirm, inspect whether the cookie is actually present in the request, whether the endpoint accepts it, and whether the server checks CSRF. Cases with `SameSite=None; Secure`, same-site cross-origin requests, or browser exceptions/policies must be evaluated individually.

### 3.3. Is Using the Session ID as a CSRF Token Safe?

**It should not be done.** There are two independent issues:

- **Moving an authentication credential to an exposed location:** If the server renders `JSESSIONID` into a hidden field, HTML/DOM and request-recording mechanisms can leak the session ID. An attacker who obtains the session ID can directly hijack the session unless extra protections exist.
- **Failing to separate purpose and lifecycle:** A session ID is an authentication credential for the session; a CSRF token needs a dedicated issuance/verification mechanism. Mixing them makes secret isolation, rotation, and incident diagnosis difficult.

Example **never to apply**:

~~~html
<!-- Flawed design: exposes session ID as a CSRF token -->
<input type="hidden" name="_csrf" value="JSESSIONID_VALUE">
~~~

A session-bound CSRF token should be **generated independently and unpredictably**, stored bound to the server session, and exposed via a token representation in forms/headers. Never take the raw session ID as a public form value.

### 3.4. Session Fixation Differs from CSRF

**Session fixation** occurs when an attacker causes a victim to use a session identifier already known/controlled by the attacker; once the victim logs in, the attacker can exploit that session in certain weak configurations. Defense generally involves **rotating the session ID upon authentication**, rejecting untrusted session IDs, and proper cookie/session management.

**CSRF** exploits the browser automatically sending credentials on a request not actively initiated by the user from the application. Rotating the session ID at login is essential for other threats, yet **does not replace CSRF tokens** on state-changing requests.

## 4. Access Token: An API Credential, Not Inherently a CSRF Token

### 4.1. Access Tokens Are Not Necessarily JWTs

An access token can take the form of:

- **Opaque token:** A string that need not carry client-readable/decodable data; the resource server verifies it via an appropriate mechanism (such as introspection).
- **JWT access token:** A signed JSON Web Token structure containing claims like `iss`, `aud`, `exp`, `scope`/`scp` depending on the system.

Both are **API credentials**. A JWT signature (if present) only lets the verifier confirm integrity/issuer and claim constraints; it **does not inherently guarantee an HTTP request is immune to CSRF**.

Example token sent via header:

~~~http
GET /api/orders HTTP/1.1
Host: api.example.com
Authorization: Bearer ACCESS_TOKEN_VALUE
~~~

The resource server validates the token per configuration and determines access rights. The token may represent a user, a service/client, or a delegated grant; not every access token is tied to a browser session.

### 4.2. Key Point: Who Places the Access Token into the HTTP Request?

**Case A — client explicitly attaches the Bearer header:**

~~~javascript
const accessToken = getAccessTokenFromTrustedClientState();

await fetch("/api/orders", {
  method: "POST",
  headers: {
    "Authorization": "Bearer " + accessToken,
    "Content-Type": "application/json"
  },
  body: JSON.stringify({ productId: "P123", quantity: 1 })
});
~~~

In this model, the browser **does not automatically attach** the application's access token to every form/navigation; legitimate client code explicitly adds the `Authorization` header. An external website ordinarily lacks the token to do so, and HTML forms cannot auto-generate bearer headers.

**Conditional conclusion:** If the API **only** accepts this credential, with no cookie/session/Basic or other automatically sent credential accepted, the risk of **traditional CSRF based on automatic credentials** is typically lower. Nevertheless, you must still guard against XSS, bearer token theft, misconfigured CORS, overly broad permissions, and alternate authentication paths.

**Case B — the same access token placed inside a cookie:**

~~~http
HTTP/1.1 200 OK
Set-Cookie: ACCESS_TOKEN=jwt-or-opaque-value; Path=/; Secure; HttpOnly; SameSite=None
~~~

If the API inspects the `ACCESS_TOKEN` cookie as a credential, the browser can **automatically send the cookie** on qualifying requests. An external page can then trigger an authenticated request even though the token inside the cookie is a validly signed JWT.

~~~http
POST /api/orders HTTP/1.1
Host: api.example.com
Cookie: ACCESS_TOKEN=jwt-or-opaque-value
Content-Type: application/x-www-form-urlencoded

productId=P123&quantity=1
~~~

When the cookie is sent and the endpoint accepts impactful simple requests, **CSRF risk remains unless proper protection is in place**. `HttpOnly` prevents JavaScript from reading the cookie, not the browser from automatically sending it.

> **Do not conclude "An API using JWT needs no CSRF."** Ask specifically: *Is the token sent automatically by the browser in a cookie, or added explicitly by client code in a header? Which authentication paths does the backend accept?*

### 4.3. "Stateless" Does Not Mean "CSRF-Free"

An application may avoid storing `HttpSession`, simply verify JWT signatures from a cookie, and call that architecture **stateless**. That describes **how the server manages authentication state**—it does not change the browser's automatic cookie attachment.

| Architecture | Actual Credential | Needs CSRF Assessment? |
|---|---|---|
| Spring MVC using session cookies | `JSESSIONID` sent automatically | **Yes**, especially for state-changing requests |
| WebFlux using WebSession cookies | `SESSION` or configured cookie sent automatically | **Yes** |
| REST API verifying JWT from a cookie | Cookie containing access token sent automatically | **Yes** |
| REST API accepting only client-attached `Authorization` bearer tokens | No browser-auto-sent credential | **Typically not subject to cookie-style CSRF**, after verifying all auth paths |
| API accepting both `Authorization` and cookies | At least one auto-sent auth path | **Yes**, for the cookie-based path |
| API using browser-cached/auto-sent HTTP Basic | Browser may attach credentials automatically | **Needs assessment** based on browser and server behavior |

Freedom from traditional cookie-style CSRF in a bearer-header architecture **does not imply you should store access tokens in `localStorage`**. Tokens can be stolen via XSS if stored where scripts can read them. Architectural decisions must weigh CSRF, XSS, session management, lifetimes, and revocation together.

### 4.4. The Resource Server Must Still Validate the Access Token

Regardless of CSRF choices, the resource server must still validate access tokens: issuer, signature/verifiability, expiration, audience, scopes/authorities, permission policies, and revocation state where applicable.

CSRF tokens **cannot** substitute for these checks. A request with a valid CSRF token yet lacking a required API access token still lacks access rights. Conversely, a valid access token in a cookie still does not replace a CSRF token in cookie-based models.

## 5. CSRF Token: Supplementary Proof for State-Changing Requests

### 5.1. Session-Synchronized Mechanism

A common approach is the **Synchronizer Token Pattern**:

1. The application issues a random token independent of the session ID.
2. The server stores the expected token in `HttpSession` or `WebSession`.
3. Legitimate pages receive a token representation via HTML or an appropriate channel.
4. When sending `POST`, `PUT`, `PATCH`, or `DELETE`, the client actively puts the token into a form parameter or header.
5. Spring Security compares the submitted token against the expected token of **the request's exact session** and rejects missing/wrong ones.

Illustration:

~~~text
Session A:
    sessionId = SID_A      <-- auth/session lookup credential (browser sends cookie)
    principal = Alice
    csrfToken = CSRF_A     <-- expected token stored server-side

GET /profile/edit (using SID_A)
    Returns HTML form containing CSRF_A or a masked form of CSRF_A

POST /profile/email (using SID_A)
    Cookie: JSESSIONID=SID_A
    Form: _csrf=CSRF_A
    Server: submitted matches Session A's expected --> pass CSRF step
~~~

If a request carries cookie `SID_A` yet another session's CSRF token `CSRF_B`, the server must reject it. An attacker opening their own session to fetch their own CSRF token **must not** be able to send valid requests for a victim's session.

### 5.2. Are Cookie Tokens (Double-Submit) Different from Session IDs?

Some SPAs use a **dedicated CSRF cookie**, often named `XSRF-TOKEN`. Same-origin JavaScript reads this value and returns it via the `X-XSRF-TOKEN` header.

~~~http
POST /api/preferences HTTP/1.1
Cookie: ACCESS_TOKEN=...; XSRF-TOKEN=csrf-value
X-XSRF-TOKEN: csrf-value
Content-Type: application/json

{"theme":"dark"}
~~~

Two cookies appear here with **two distinct purposes**:

- `ACCESS_TOKEN` is the authentication credential, potentially auto-attached by the browser.
- `XSRF-TOKEN` participates in **CSRF verification**; the client must still **actively** transmit a matching copy via header.

A simple double-submit repository merely compares cookie and header copies. Because token cookies can face **cookie injection** in certain domain/subdomain setups, stronger designs use **HMAC signatures binding tokens to sessions**. Do not mistake standard `CookieCsrfTokenRepository` for automatic server-side verification of a session-bound HMAC.

**A CSRF cookie is not a session cookie** even though both are cookies; their functions and verification rules are completely different.

### 5.3. Why Isn't a CSRF Token a Login Credential?

An attacker knowing a CSRF token **does not automatically** obtain the matching session or access token. If they send only:

~~~http
POST /profile/email HTTP/1.1
X-CSRF-TOKEN: A_VALID_CSRF_TOKEN
Content-Type: application/json

{"email":"attacker@example.test"}
~~~

without a valid session or authentication credential, the CSRF token grants them no privilege to change Alice's email. **A valid CSRF token only passes one check; authentication and authorization remain separate responsibilities.**

Still, to limit the risk of an attacker combining it with an auto-sent session, CSRF tokens must be protected from exposure via XSS, URLs, logs, or accidental third-party sharing.

### 5.4. Tokens Need Not Have the Exact Same Format When Issued vs. Verified

In modern Spring Security configurations, request handlers can **XOR-mask tokens** when outputting HTML to mitigate response-compression side channels (BREACH). The client returns the masked value; the handler decodes it back to the canonical token before comparing with the expected token.

~~~text
Raw CSRF token stored in session: R

Form render 1 --> masked(R, random1) = M1
Form render 2 --> masked(R, random2) = M2

M1 differs from M2 yet can still represent the same R.
Handler decodes M1 or M2 before verifying R.
~~~

That **does not** turn a CSRF token into a session ID, create an access token, or mean the canonical token necessarily rotates on every GET.

## 6. Comparing Transport Channels: When Is CSRF Actually Viable?

### 6.1. Automatic Cookies vs. Explicit Headers

| Request | What Does the Browser Auto-Attach? | What Must the Client Actively Supply? | Consequence |
|---|---|---|---|
| Same-origin form POST using session | Session cookie if eligible | CSRF token in hidden field | CSRF filter verifies token for the session |
| External-site form POST | Session cookie **if policies allow** | Attacker usually lacks valid CSRF token | CSRF defense rejects if missing/invalid |
| SPA `fetch` with bearer header | Cookies if present and `credentials` match | Access token in `Authorization`; possibly CSRF token if auto-sent credentials are used | Depends on actual authentication mechanism |
| API using access token in cookie | Auth cookie may be auto-sent | CSRF token in form/header if endpoint needs protection | JWT in a cookie does not eliminate CSRF |
| API accepting only app-set Bearer headers | No bearer auto-sent on off-origin forms | Bearer token known only to legitimate client | Traditional CSRF is hard if no other auto-sent credential exists |

With `fetch`, `credentials: "include"` does not bypass `SameSite`, `Secure`, or browser cookie policies. With simple HTML forms, external pages can issue cross-site requests without needing CORS permission to read responses.

### 6.2. SameSite Helps but Does Not Replace Tokens

- `SameSite=Strict` typically omits cookies from cross-site requests.
- `SameSite=Lax` typically omits cookies on cross-site form POSTs, yet can send them on safe **top-level GET navigations**.
- `SameSite=None; Secure` permits cookies in many cross-site contexts if other browser policies allow.
- Two subdomains can be **cross-origin yet same-site**. `SameSite` is not an origin check.

Hence, a state-changing `GET /delete-account` endpoint remains dangerous design; GET can be triggered by a link from another site when `Lax` cookies are sent. Never expect the CSRF filter to block `GET` because Spring Security treats GET as safe by default.

### 6.3. CORS Does Not Issue or Replace CSRF Tokens

CORS defines when JavaScript on one origin can read responses and perform requests needing preflight. It **does not replace server-side CSRF token verification** for POSTs relying on automatically sent cookies.

Even when an attack site's JavaScript cannot read the response, a form POST may already have been sent and processed by the server. Conversely, `fetch` requests carrying custom `Authorization` or CSRF headers in cross-origin JavaScript can trigger preflight; CORS design must be evaluated separately.

## 7. Spring Security Servlet: Role of Each Token in Configuration

### 7.1. Form Login Application with HttpSession

In Spring Security Servlet, components play distinct roles:

- `HttpSession` and the session cookie enable looking up the user's session context.
- `CsrfFilter` enforces CSRF checks on protected requests.
- `HttpSessionCsrfTokenRepository` manages a **separate** CSRF token stored per session.
- `CsrfTokenRequestHandler` reads submitted tokens from forms/headers and handles token representations.

Illustrative configuration:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;
import org.springframework.security.web.csrf.HttpSessionCsrfTokenRepository;

@Configuration
class ServletSessionSecurity {

    @Bean
    SecurityFilterChain securityFilterChain(HttpSecurity http) throws Exception {
        return http
            .authorizeHttpRequests(auth -> auth
                .requestMatchers("/assets/**").permitAll()
                .anyRequest().authenticated())
            .formLogin(Customizer.withDefaults())
            .csrf(csrf -> csrf
                .csrfTokenRepository(new HttpSessionCsrfTokenRepository()))
            .build();
    }
}
~~~

`HttpSessionCsrfTokenRepository` makes the session-backed expected token explicit; in standard web setups CSRF is enabled by default, so explicitly declaring the repository may not be required.

When the browser submits the POST:

~~~http
POST /profile/email HTTP/1.1
Cookie: JSESSIONID=SID_A
Content-Type: application/x-www-form-urlencoded

email=new@example.test&_csrf=CSRF_A_OR_MASKED_VALUE
~~~

Spring Security uses the session cookie to identify session A and uses the repository/handler to verify the CSRF token. Controllers run only after the request clears this defense alongside other checks.

### 7.2. Rendering the CSRF Token Without Exposing the Session ID

In a Thymeleaf template supplied with Spring Security's `_csrf` request attribute:

~~~html
<!-- HTML template -->
<form method="post" action="/profile/email">
  <label for="email">New email</label>
  <input id="email" name="email" type="email" required>

  <input type="hidden"
         th:name="${_csrf.parameterName}"
         th:value="${_csrf.token}">

  <button type="submit">Save</button>
</form>
~~~

The template uses the **CSRF token** provided by the framework; it **never** puts `JSESSIONID` or a cookie access token into the hidden field.

In integrations using `th:action` or a request data value processor, the framework may automatically add the CSRF hidden field; inspect rendered HTML to avoid duplicating fields. The snippet uses a static `action` to illustrate explicit insertion.

### 7.3. Resource Server Accepting Bearer Tokens

An API accepting only bearer tokens in headers can configure a resource server:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
class BearerOnlySecurity {

    @Bean
    SecurityFilterChain apiSecurityFilterChain(HttpSecurity http) throws Exception {
        return http
            .securityMatcher("/api/**")
            .authorizeHttpRequests(auth -> auth
                .anyRequest().authenticated())
            .oauth2ResourceServer(oauth2 -> oauth2.jwt())
            .build();
    }
}
~~~

This is only a **resource server configuration illustration**; running it requires proper decoder/issuer/JWK configuration. The snippet above **does not automatically disable CSRF**. Spring Security may still demand CSRF tokens on POSTs depending on the active security chain.

If the API genuinely authenticates **exclusively** via client-set bearer headers and uses no browser-auto-sent credentials, the team may decide to exempt CSRF **within that API scope** after evaluating the threat model. Never infer that merely calling `oauth2ResourceServer(...jwt())` eliminates all CSRF risk.

For an isolated API where these conditions are verified, you can explicitly configure:

~~~java
// Apply only to the /api/** chain already assessed as Bearer-only.
http.csrf(csrf -> csrf.disable());
~~~

This line is a **conditional choice**, not a recommendation to disable CSRF application-wide. If the same chain accepts login cookies or browser-auto-sent HTTP Basic, revisit the design immediately.

### 7.4. If an API Reads Access Tokens from Cookies

If an application writes a filter reading JWTs from `Cookie: ACCESS_TOKEN=...` to authenticate APIs, it has turned the access token into an **automatically sent credential**. A JWT authentication filter does not double as a CSRF token; CSRF protection is still needed for state-changing requests.

Always check APIs accepting **both** bearer headers and cookies: an external page can target the cookie path even if the legitimate frontend primarily uses headers.

## 8. Spring Security Reactive/WebFlux: Same Purpose, Different API

In WebFlux:

- `WebSession` can be identified by a session cookie matching reactive configuration.
- `CsrfWebFilter` enforces CSRF verification.
- `WebSessionServerCsrfTokenRepository` stores expected CSRF tokens per `WebSession`.
- `ServerHttpSecurity` configures the security chain for WebFlux.

Example:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.reactive.EnableWebFluxSecurity;
import org.springframework.security.config.web.server.ServerHttpSecurity;
import org.springframework.security.web.server.SecurityWebFilterChain;
import org.springframework.security.web.server.csrf.WebSessionServerCsrfTokenRepository;

@Configuration
@EnableWebFluxSecurity
class ReactiveSessionSecurity {

    @Bean
    SecurityWebFilterChain springSecurityFilterChain(ServerHttpSecurity http) {
        return http
            .authorizeExchange(exchange -> exchange
                .pathMatchers("/assets/**").permitAll()
                .anyExchange().authenticated())
            .formLogin(Customizer.withDefaults())
            .csrf(csrf -> csrf
                .csrfTokenRepository(new WebSessionServerCsrfTokenRepository()))
            .build();
    }
}
~~~

If WebFlux acts as a bearer JWT resource server rather than using `WebSession`, the threat model likewise depends on **how the bearer token is placed into requests**. An access token verified from a client-attached `Authorization` header differs from that same token sent by the browser inside a cookie.

### 8.1. Accessing the CSRF Token in Reactive Views

In a WebFlux flow with `CsrfWebFilter`, the token can be exposed as a `Mono<CsrfToken>` exchange attribute. Controllers/views can resolve the Mono and pass the token to templates depending on view-engine integration:

~~~java
import org.springframework.security.web.server.csrf.CsrfToken;
import org.springframework.stereotype.Controller;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.reactive.result.view.Rendering;
import org.springframework.web.server.ServerWebExchange;
import reactor.core.publisher.Mono;

@Controller
class ReactiveProfilePage {

    @GetMapping("/profile/edit")
    Mono<Rendering> edit(ServerWebExchange exchange) {
        Mono<CsrfToken> csrf = exchange.getAttribute(
                CsrfToken.class.getName());

        return csrf.map(value -> Rendering.view("profile/edit")
            .modelAttribute("_csrf", value)
            .build());
    }
}
~~~

This example assumes the security web filter attached `Mono<CsrfToken>` to the exchange. Real apps may have automatic view integration; what must remain intact is that **forms receive a CSRF token**, never a `WebSession` ID or bearer access token as a substitute.

## 9. Lifecycles and Leakage Risks: Three Tokens Requiring Distinct Protections

### 9.1. Typical Lifecycles

| Event | Session ID | Access Token | CSRF Token |
|---|---|---|---|
| **Login** | May be newly created/rotated to prevent session fixation | May be issued via separate auth/authorization flow | May be newly generated or pre-auth token cleared depending on config |
| **Repeated API calls** | Usually retained until session rotates/expires | Valid until expiration/revocation; new tokens may be issued | Session-bound token can be reused; masked output may change on each render |
| **Logout** | Session is usually destroyed or stripped of auth context | Check revocation/expiration policies: logging out of a web session does not auto-revoke all access tokens | Session-bound token may become invalid when session expires/clears |
| **Two tabs in same session** | Usually share session cookie | Depends on client token storage | Can share canonical token if per-session |
| **Password change/privilege revocation** | Depends on session invalidation policy | Depends on `exp`/revocation/introspection and server policy | Does not replace any credential invalidation policy |

Never assume logging out in one UI automatically **revokes every access token** ever issued by the system. These are separate lifecycle mechanisms and may need independent revocation policies.

### 9.2. Where Are Tokens Placed and What Risks Arise?

| Location / Transport | Session ID | Access Token | CSRF Token |
|---|---|---|---|
| `HttpOnly; Secure` cookie | Usually suitable for session cookies | Usable, yet browser auto-sends it so CSRF must be assessed | Usable if pages have **another channel** to fetch tokens for forms/headers |
| Cookie readable by JavaScript | Never use for sensitive session credentials | Exposed to theft via XSS; weigh carefully | May be needed for SPAs reading `XSRF-TOKEN` cookie |
| `Authorization` header | Not typical for session cookies | Very common for Bearer access tokens | Never "stuff" an access token here and call it CSRF |
| `X-CSRF-TOKEN` or `X-XSRF-TOKEN` header | **Do not send SID here as CSRF** | **Do not send bearer access tokens here as CSRF** | Standard transport channel for CSRF tokens |
| Hidden field in HTML form | **Never put session ID here** | **Never embed access tokens here** | Standard transport channel when rendered properly |
| URL/query string | Avoid due to credential exposure | Avoid due to token exposure | Avoid because tokens leak via logs, history, `Referer` |

An access token is a bearer credential needing strict protection. A CSRF token does not independently authenticate users, yet if leaked can help an attacker bypass a defense while the browser auto-sends session cookies. Hence **none of the three should be written directly to logs or telemetry**.

### 9.3. CSRF Tokens Do Not Defend Against XSS

If an attacker can execute JavaScript inside the application's origin (XSS), they can use the active browser session to issue requests, read CSRF tokens from forms/DOM or readable cookies, and perform operations appearing legitimate to the CSRF filter.

CSRF tokens guard against forged requests **from another origin lacking token access**; they do not eliminate the need for CSP, output encoding, script controls, and session protection. That is why the **SPRING_SECURITY_HTTP_PROTECTION** module examines multiple HTTP and browser defenses together.

## 10. Other Tokens Not to Confuse

### 10.1. Refresh Tokens

A **refresh token** is used to request new access tokens from an authorization server under the corresponding grant flow. It is neither an access token used directly to call every resource API nor a CSRF token.

If a refresh token is stored in an automatically sent cookie and the refresh endpoint has side effects or issues credentials, evaluate CSRF and enforce appropriate request origin constraints. Being named "refresh" does not stop automatic cookie transmission.

### 10.2. OAuth `state` and PKCE

In many browser-based OAuth 2.0/OpenID Connect flows, the `state` parameter binds the **authorization request** to the **authorization response**, mitigating CSRF/login-flow swapping at the callback. It has a specific purpose and lifecycle spanning **one authorization transaction**.

- `state` is not an access token for calling APIs.
- `state` is not a session ID.
- `state` is not a CSRF token for all subsequent post-login business POSTs.
- **PKCE** binds an authorization code to the initiating client via `code_verifier`/`code_challenge`, addressing a different risk class; it does not replace CSRF checks on business forms.

An application may need **both** `state`/PKCE validation on OAuth callbacks and CSRF tokens on data-modifying POSTs.

### 10.3. Idempotency Keys and Replay-Prevention Nonces

A payment API may accept an `Idempotency-Key` to prevent duplicate processing when a client retries an operation. That key does not distinguish requests coming from forged websites; conversely, a CSRF token does not guarantee exactly-once processing.

The two mechanisms address **different risks** and can work together on financially impactful requests.

## 11. Testing to Distinguish Security Layers Properly

### 11.1. Empirical Matrix

Assume the application has an authenticated session A holding CSRF token A:

| Request | Session/Access Credential | CSRF Token | Expected Interpretation |
|---|---|---|---|
| Valid POST from A | Session A | Token A | Passes CSRF step; still needs authorization/validation |
| Forged POST carrying cookie A | Session A auto-sent by browser | Missing token | Rejected by CSRF when chain is properly protected |
| POST carrying cookie A | Session A | Token B from another session | Rejected if expected token is bound to session |
| POST with CSRF token A only | No login credential | Token A | Does not grant permission to modify A's data |
| Bearer-only API with valid access token | `Authorization: Bearer ...` | No CSRF token | Depends on API CSRF policy; **do not** treat bearer token as CSRF token |
| JWT-in-cookie API | Auto-sent JWT cookie | No CSRF token | Vulnerable to CSRF if browser sends cookie and server skips checks |
| POST with right token, insufficient privileges | Valid session/access token | Valid token | Can pass CSRF yet still be rejected by authorization |

HTTP status codes can be affected by login redirects, authentication entry points, access-denied handlers, and filter order. A `403` response does not automatically prove CSRF rejection; nor does `401` substitute for CSRF validation.

### 11.2. Testing Spring Security Servlet with MockMvc

With an existing `POST /profile/email` endpoint protected by `SecurityFilterChain` returning `204 No Content` on valid update, you can test:

~~~java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.web.servlet.MockMvc;

import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.csrf;
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.user;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

@SpringBootTest
@AutoConfigureMockMvc
class CsrfVsSessionTests {

    @Autowired MockMvc mvc;

    @Test
    void authenticatedSessionDoesNotReplaceCsrfToken() throws Exception {
        mvc.perform(post("/profile/email")
                .with(user("alice"))
                .param("email", "new@example.test"))
            .andExpect(status().isForbidden());
    }

    @Test
    void validCsrfTokenPassesCsrfCheck() throws Exception {
        mvc.perform(post("/profile/email")
                .with(user("alice"))
                .with(csrf())
                .param("email", "new@example.test"))
            .andExpect(status().isNoContent());
    }

    @Test
    void wrongCsrfTokenIsRejected() throws Exception {
        mvc.perform(post("/profile/email")
                .with(user("alice"))
                .with(csrf().useInvalidToken())
                .param("email", "new@example.test"))
            .andExpect(status().isForbidden());
    }
}
~~~

Here `with(user("alice"))` is **mock authentication** for testing and does not necessarily replicate real browser sessions/cookies. `with(csrf())` supplies a valid test token without testing browser form parsing. To prove proper session binding, add integration tests creating **two independent sessions** and swapping tokens A/B.

### 11.3. Testing Reactive with WebTestClient

With `spring-security-test` and Spring Security attached to `WebTestClient`:

~~~java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.context.ApplicationContext;
import org.springframework.test.web.reactive.server.WebTestClient;

import static org.springframework.security.test.web.reactive.server.SecurityMockServerConfigurers.csrf;
import static org.springframework.security.test.web.reactive.server.SecurityMockServerConfigurers.mockUser;
import static org.springframework.security.test.web.reactive.server.SecurityMockServerConfigurers.springSecurity;

@SpringBootTest
class ReactiveCsrfVsSessionTests {

    @Autowired ApplicationContext context;

    private WebTestClient client() {
        return WebTestClient.bindToApplicationContext(context)
            .apply(springSecurity())
            .build();
    }

    @Test
    void authenticationWithoutCsrfTokenIsInsufficient() {
        client().mutateWith(mockUser("alice"))
            .post().uri("/profile/email")
            .exchange()
            .expectStatus().isForbidden();
    }

    @Test
    void csrfTokenPassesCsrfLayer() {
        client().mutateWith(mockUser("alice"))
            .mutateWith(csrf())
            .post().uri("/profile/email")
            .exchange()
            .expectStatus().isNoContent();
    }
}
~~~

This example assumes WebFlux has a suitable endpoint requiring no body or accepting the body, returning `204`, and authorizing the mock user. In real apps, include request body/content type and adjust assertions to match business outcomes. These tests demonstrate that **mock users do not replace CSRF tokens**; they do not verify `Authorization` access-token flows or real sessions.

### 11.4. Browser Testing to Distinguish Auto-Sent Credentials

In an authorized environment, open DevTools and perform:

1. Log in and inspect `Set-Cookie` to determine whether a **session** or **access token** cookie is used by the server to authenticate.
2. Open a valid form and check for hidden `_csrf` or CSRF metadata/headers as designed.
3. Submit and verify the request carries both the **credential** and **CSRF token**; confirm the server handles it properly.
4. Remove the CSRF token while keeping the credential; confirm the state-changing request is blocked.
5. Supply a CSRF token from another session; confirm the token cannot be reused for the current session when session binding is required.
6. Supply only the CSRF token without credentials; confirm the token does not turn into login/authorization rights.
7. If the API uses bearer headers, check exactly **who attaches `Authorization`**; if the same token sits in a cookie, check whether the browser sends it automatically cross-site.
8. Distinguish CORS preflight errors, `SameSite`-dropped cookies, missing CSRF tokens, and missing API permissions.

HTTP clients like cURL/Postman can add any `Cookie` or header manually, which helps test server behavior yet **does not prove** a browser will send those cookies from an external website.

## 12. Common Misconceptions and Corrections

| Statement | Assessment and Correct Understanding |
|---|---|
| "`JSESSIONID` is unpredictable, so we can use it as the CSRF token." | **Flawed design.** A session ID is a highly sensitive authentication credential and must not be placed in forms/DOM for CSRF verification. |
| "Access tokens are signed JWTs, so they automatically prevent CSRF." | **False.** A JWT signature verifies integrity/issuer; if stored in an automatically sent browser cookie, CSRF risk remains. |
| "The API stores no sessions, so CSRF is definitely impossible." | **False.** JWTs in cookies or browser-sent Basic credentials still require CSRF assessment. |
| "A valid CSRF token means the user is authenticated." | **False.** CSRF tokens do not replace authentication/authorization. |
| "Having an `Authorization` header prevents CSRF." | **Insufficient.** You must know whether the client explicitly sets it, whether the API accepts other automatic credentials, and what CSRF policy applies. |
| "`HttpOnly` keeps cookie tokens safe from CSRF." | **False.** `HttpOnly` prevents JavaScript from reading cookies, not browsers from sending them automatically. |
| "`SameSite=Lax` blocks all CSRF." | **False.** GET navigations, same-site cross-origin requests, and other cookie/browser behaviors still exist. |
| "If CORS blocks reading responses, CSRF cannot happen." | **False.** Simple cross-site forms can still send requests and cause state changes. |
| "CSRF tokens replace CSP/XSS defense." | **False.** XSS in the app's origin can read or use valid tokens. |
| "OAuth `state` is an access token." | **False.** `state` binds authorization requests/responses; access tokens grant API access. |
| "`Idempotency-Key` is a CSRF token." | **False.** It prevents duplicate processing, not forged cross-site submissions. |

## 13. Self-Check Questions

**Question 1.** A valid form POST contains cookie `JSESSIONID=SID_A` and field `_csrf=T_A`. Which value identifies the session and which verifies CSRF?

**Answer:** `SID_A` looks up the session; `T_A` is the submitted CSRF token compared against session A's expected token. Both serve separate roles.

**Question 2.** An API validates a JWT in `Authorization` attached by legitimate JavaScript. An external page submits a form POST without a bearer header. Is this traditional CSRF simply because the server uses JWTs?

**Answer:** Not sufficient to conclude CSRF exists. If the API accepts only bearer headers and the browser does not auto-attach that credential on off-origin forms, traditional auto-credential CSRF is unlikely. Still evaluate all auth paths and defend against XSS/token theft.

**Question 3.** The same JWT is placed in an `HttpOnly; Secure; SameSite=None` cookie, and the API uses that cookie to authenticate POSTs. How does the risk change?

**Answer:** The browser can automatically send the JWT cookie in permitted cross-site contexts. If an external page triggers a validly formatted request and the API lacks CSRF defenses, CSRF risk persists. `HttpOnly` does not change this.

**Question 4.** An API returns `403` on a POST with a valid login cookie yet missing `_csrf`. Does that automatically prove the user lacks permissions?

**Answer:** No. `403` may come from the CSRF filter blocking before authorization/business logic runs. Inspect the security chain, appropriate error details, and test with a valid token.

**Question 5.** CSRF token strings differ across two HTML renders, yet both POSTs succeed. Does that prove the session ID or access token rotated?

**Answer:** No. CSRF tokens can be XOR/masked with different randomness per response while the canonical token, session ID, and access token stay unchanged.

**Question 6.** An app uses OAuth redirect with `state`, then allows editing profile data via a form. Can CSRF tokens be omitted from the form since `state` was checked on the callback?

**Answer:** No. `state` protects a step in the authorization flow. Profile-editing POSTs relying on automatically sent cookies still need proper CSRF protection.

## Conclusion

**Session IDs**, **access tokens**, and **CSRF tokens** serve distinct roles even though all are loosely called "tokens". A session ID looks up a **session**; an access token is a **credential checked by a resource server for access rights**; a CSRF token is a **value actively sent by the client so the server can verify state-changing requests**. One token cannot silently fulfill the responsibilities of the others.

In Spring Security, the decisive criterion for CSRF risk is **whether credentials are automatically attached by the browser**. Session cookies and cookies holding JWTs can both enable CSRF when cookie policies permit; client-attached bearer tokens in `Authorization` follow a different threat model. On **Servlet**, CSRF is enforced via `CsrfFilter` and token repositories/request handlers; on **Reactive/WebFlux**, the corresponding roles belong to `CsrfWebFilter` and `ServerCsrfTokenRepository`. Maintain this clear distinction when configuring, testing, and diagnosing interactions among CSRF, CORS, CSP, HSTS, security headers, HTTP firewall, and session protection in the **SPRING_SECURITY_HTTP_PROTECTION** module.
