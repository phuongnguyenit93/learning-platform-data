# Systems Serving Both Browsers and Machine-to-Machine Clients

## Learning Objectives

After completing this lesson in the **Application Integration** chapter, learners can:

- Analyze a Spring Security system serving both **browser users** and **machine-to-machine (M2M) clients** simultaneously, rather than forcing a single HTTP/security policy onto every request.
- Explain the difference between **ambient session cookies sent automatically by browsers** and **OAuth2 Bearer access tokens actively attached by M2M callers**; determine where CSRF enforcement is required.
- Design isolated URL regions/security chains for **browser pages/forms/APIs** and **integration APIs**, avoiding matcher ordering errors, authentication fallbacks, and authorization bypasses.
- Integrate **form login, session fixation protection, CSRF tokens, and logout** for browsers alongside **client credentials, token validation, scopes, audience, and resource-level authorization** for M2M.
- Configure examples for both **Spring Security Servlet/Spring MVC** (`HttpSecurity`/`SecurityFilterChain`) and **Reactive/WebFlux** (`ServerHttpSecurity`/`SecurityWebFilterChain`).
- Distinguish **CORS, SameSite, CSP, HSTS, HTTP firewall, TLS, proxy headers**, and **CSRF**; understand which layer protects which client.
- Define appropriate error contracts: **login redirects** for HTML navigations versus **`401`/`403` with `WWW-Authenticate`** where appropriate for M2M.
- Write negative/positive tests proving **cookie-only calls cannot authenticate M2M APIs**, Bearer tokens do not create browser sessions, and browser POSTs with missing/wrong CSRF tokens cause zero side effects.
- Handle deployment scenarios involving **load balancers, shared session stores, gateways, OAuth issuers, mTLS, secret rotation, and observability**.
- Apply a checklist to preserve security boundaries whenever introducing new endpoints, clients, or authentication mechanisms.

## 1. The Integration Problem: Two Client Types, One Application

Suppose an order management platform must serve two audiences at once:

1. **Staff using browsers** to view dashboards, edit profiles, approve orders, and log out. This flow uses SSR HTML or an SPA and relies on **session cookies**.
2. **Partner systems or scheduled workers** calling an API to report order processing states. With no interactive user at a screen, they use the **OAuth2 client credentials grant** to obtain an access token and send **`Authorization: Bearer ...`** to the Resource Server.

Two requests look like ordinary HTTP yet carry credentials from completely different sources:

~~~http
POST /web/profile HTTP/1.1
Host: platform.example.com
Cookie: JSESSIONID=browser-session
Content-Type: application/x-www-form-urlencoded

displayName=Alice&_csrf=session-token
~~~

~~~http
POST /integrations/jobs HTTP/1.1
Host: platform.example.com
Authorization: Bearer opaque-or-jwt-access-token
Content-Type: application/json

{"externalJobId":"partner-42","state":"DONE"}
~~~

The first request relies on an **ambient credential**: the browser attaches the cookie automatically when cookie policies allow. The second relies on an **explicitly client-attached credential** validated by the Resource Server per access token policy.

If you configure `csrf.disable()` globally because "M2M APIs don't need CSRF," browser POSTs lose protection. If you enable form login across every route, M2M callers may receive **302 redirects to `/login`** instead of machine-friendly `401` errors. And if the M2M API accepts `JSESSIONID`, cookie-only requests can pass authentication even though the design expects Bearer tokens.

**Core issue:** The system does not merely have two clients—it has **two distinct threat models and two authentication contracts** coexisting side by side.

### 1.1. Partitioning Diagram

~~~mermaid
flowchart LR
    B[Staff browser] -->|HTTPS + session cookie + CSRF on POST| E[Public HTTPS edge]
    M[Partner worker / CLI] -->|HTTPS + Bearer access token| E
    E -->|/web/**, /login, /logout| W[Browser security chain]
    E -->|/integrations/**| A[M2M resource-server chain]
    W --> S[(Session store)]
    A --> I[JWT decoder / Token introspection]
    W --> D[Domain services and database]
    A --> D
    M -->|client_credentials| AS[Authorization Server]
    AS -->|Access token scoped for API| M
~~~

This diagram shows **two security chains inside one Spring application**. They can also be deployed as separate services if isolation or infrastructure demands it; the credential principles and browser–M2M boundary stay the same.

Within the **SPRING_SECURITY_HTTP_PROTECTION** module, this architecture sits at the intersection of **CSRF, CORS, security headers, CSP, HSTS, HTTP firewall, and session protection** on both Servlet and Reactive. No single protection layer secures the whole system on its own.

### 1.2. Profile Each Client Before Writing Configuration

| Attribute | Browser user | M2M client |
|---|---|---|
| Actor | End user with roles/authorities | Application/service/partner with client identity |
| Typical credential | `JSESSIONID` or `SESSION` cookie | `Authorization: Bearer access_token` |
| Who sends it? | Browser **attaches cookie automatically** per policy | SDK/CLI/service **explicitly sets header** |
| Credential issuance | Form login, OIDC web login, BFF session | OAuth2 client credentials or equivalent workload identity |
| CSRF protection | Essential on cookie-authenticated unsafe requests | Typically no cookie-style CSRF **when genuinely bearer-only** |
| Unauthenticated response | HTML login redirect or API `401` depending on request type | `401` with Bearer challenge where appropriate |
| Insufficient permission | `403` error page or API response | `403`; may include `insufficient_scope` |
| Lifetime | Session timeout, login/logout, session fixation | Access token TTL, secret rotation, token revocation |
| Browser CORS | Required if JS calls cross-origin | Unnecessary for non-browser HTTP clients |
| Business authorization | User and user/tenant resources | Client/service, scopes, partner/tenant resources |

### 1.3. A Session Cookie Is Not a Bearer Token

A **Session ID** only lets the server look up a session and `SecurityContext` per configuration. Never render the session ID into a hidden form field, never use it as a CSRF token, and never send it inside an `Authorization: Bearer` header like an access token.

Conversely, a signed JWT **stored in an `HttpOnly` cookie** remains an **ambient browser-sent credential**, so it does not become bearer-only simply because the token format is JWT or the API is marked stateless.

## 2. Threat Model: Why One Global CSRF Rule Cannot Fit Both

### 2.1. Browsers Face CSRF When Automatically Sending Cookies

Suppose staff member Alice is logged into `https://platform.example.com`. If another page tricks her browser into submitting:

~~~http
POST /web/profile HTTP/1.1
Host: platform.example.com
Cookie: JSESSIONID=SESSION_ALICE
Content-Type: application/x-www-form-urlencoded

displayName=AttackerChosen
~~~

the cookie may be attached automatically depending on `SameSite` and site context. If the server processes the POST without verifying a CSRF token, a forged action executes under Alice's session.

Under `/web/**`, the CSRF layer must require a **submitted token** from a form or header matching the **expected token** managed by the session-bound repository.

### 2.2. Bearer-Only M2M Has a Different CSRF Profile

A partner machine sends:

~~~http
POST /integrations/jobs HTTP/1.1
Host: platform.example.com
Authorization: Bearer ACCESS_TOKEN_PARTNER_42
Content-Type: application/json

{"externalJobId":"partner-42","state":"DONE"}
~~~

An ordinary external website does not know `ACCESS_TOKEN_PARTNER_42` and cannot make a browser automatically fetch the worker's token and inject that header.

**CSRF checks may be exempted on this route group** once all of these are proven:

- M2M routes accept **only** client-placed Bearer access tokens.
- They **reject** session cookies, JWT cookies, browser-cached Basic auth, browser client certificates, or SSO gateways restoring sessions on those routes.
- The security chain has a strict matcher and no other filter performs secondary cookie authentication before or after it.
- No browser-auth endpoint like `/integrations/refresh` accidentally lands inside the CSRF-exempt region.
- Tokens strictly enforce issuer, audience, scope, client identity, and per-resource authorization.
- Tests verify **cookie-only requests** fail while **valid Bearer requests** succeed.

**Disabling CSRF does not make Bearer tokens safer.** The primary threats shift to **token theft, replay, client secret leaks, wrong issuer/audience/scope, and broken object-level authorization**.

### 2.3. Matrix Pairing Credentials and Appropriate Defenses

| Request | Credential backend actually accepts | CSRF on unsafe request? | Reason |
|---|---|---|---|
| Browser form POST | Session cookie | **Yes** | Browser sends cookie automatically |
| Same-origin SPA calling browser API | Session cookie + JSON | **Yes** | JSON does not prevent CSRF by itself |
| Cross-origin yet same-site SPA | Session cookie + CORS | **Yes** | CORS does not replace CSRF |
| Browser sending JWT in cookie | `HttpOnly` JWT cookie | **Needs evaluation and usually yes** | Cookie remains ambient |
| M2M using Bearer header exclusively | Explicitly attached service header | **Usually no cookie-style CSRF needed** | Zero cookie/browser credential fallback |
| SPA calling bearer-only API | JS-attached Bearer | **May exempt if bearer-only proven** | Access token in JS memory is not auto-sent |
| M2M API also accepting cookies | Bearer **or** session cookie | **Not eligible for general exemption** | Ambient credential path exists |
| Browser→BFF→M2M API | Cookie browser→BFF, Bearer BFF→API | **Yes at the BFF** | Downstream Bearer does not remove CSRF at browser entry |
| Refresh endpoint using refresh cookie | Refresh token cookie | **Evaluate separately** | Ambient cookie affecting token lifecycle |
| API using HTTP Basic in browsers | Basic cached/auto-sent in some contexts | **Needs evaluation** | `Authorization` header alone does not prove explicit client placement |

### 2.4. CORS Does Not Replace CSRF or Authentication

**CORS** controls whether JavaScript on an external origin is allowed by the browser to read responses and issue certain cross-origin requests. An HTML form can still **send a request** without CORS allowing the page to read the response.

When M2M callers are server-to-server HTTP clients, **browser CORS offers zero protection against them**. An attacker holding a leaked Bearer token can invoke the API with `curl` without any CORS-allowlisted `Origin`.

### 2.5. XSS Can Still Bypass CSRF Intent

Malicious script executing **inside the legitimate browser origin** can read CSRF tokens from HTML or token endpoints and call endpoints under the user's session. Thus, CSRF tokens do not replace **output encoding, CSP, DOM sanitization, dependency hygiene, and per-resource authorization**.

## 3. Designing a Non-Overlapping URL Contract

This lesson uses **two distinct functional zones**:

| Public endpoint | Client | Authentication | CSRF policy |
|---|---|---|---|
| `GET /login` | Browser | Anonymous access to login page | No token required on GET |
| `POST /login` | Browser | Form authentication | **CSRF required** |
| `GET /web/profile` | Browser | Session cookie | Read-only GET |
| `POST /web/profile` | Browser | Session cookie | **CSRF required** |
| `POST /logout` | Browser | Session cookie | **CSRF required** |
| `GET /assets/**` | Browser | Anonymous asset reads | Read-only GET |
| `POST /integrations/jobs` | M2M | OAuth Bearer token only, `SCOPE_jobs:write` | May exempt once bearer-only proven |
| `GET /integrations/jobs/{id}` | M2M | OAuth Bearer token only, `SCOPE_jobs:read` | Read-only GET |
| `GET /integrations/health` | Internal per policy | Not public by default | Separate health/actuator from business routes |
| `POST /web/api/profile` (if SPA exists) | Browser JS | Session cookie | **CSRF header required** |

There is no rule that "JSON APIs are stateless" simply because a path starts with `/api`. **Routes and accepted credentials** determine the security policy.

### 3.1. Why Separate Routes Instead of Dual-Auth on One Endpoint?

A single `POST /orders` controller accepting both `JSESSIONID` and Bearer tokens complicates:

- Deciding **which authentication wins** if both cookie and Bearer arrive;
- Debugging `401`/`403` vs. redirects;
- Knowing where CSRF must apply;
- Applying quotas and audit trails for human vs. machine principals;
- Enforcing permissions by user vs. client;
- Keeping Spring Security chains aligned with gateway/proxy rewrites.

A system may **intentionally** share an endpoint across both groups, but only with explicit **credential precedence and anti-downgrade rules**, tested with combined cookie+header inputs. Here, splitting `/web/**` and `/integrations/**` makes boundaries far easier to verify.

### 3.2. Fail Closed for Unexpected URLs

Routes **outside `/integrations/**`** must never accidentally land in the Resource Server chain and lose CSRF protection. A fallback web chain can require authentication, or a dedicated deny-all chain can lock down non-public paths.

**Common mistake:** Putting `securityMatcher("/**")` on the higher-priority M2M chain and assuming the browser chain behind it will still run. In Spring Security, **only the first matching chain executes** per request; subsequent chains do not stack to "add back" CSRF.

## 4. Browser Flow: Sessions, Forms, CSRF, and Logout

### 4.1. Standard Sequence

~~~mermaid
sequenceDiagram
    actor U as Alice
    participant B as Browser
    participant S as Browser Security Chain
    participant R as Session + CSRF repository
    participant C as Web Controller/Service

    B->>S: GET /login
    S->>R: Create/load token for initial session
    S-->>B: HTML login form + CSRF token
    U->>B: Enter username/password
    B->>S: POST /login + cookie + submitted CSRF
    S->>R: Compare expected vs submitted
    S->>S: Authenticate, session fixation protection
    S-->>B: Redirect + active session cookie
    B->>S: GET /web/profile + cookie
    S->>C: Read profile for principal Alice
    C-->>B: HTML form + valid CSRF token
    B->>S: POST /web/profile + cookie + token
    S->>R: CSRF validation
    S->>C: Authorize, transactional update
    C-->>B: Redirect to GET (PRG)
    B->>S: POST /logout + cookie + CSRF
    S->>S: Log out and clear session/authentication
    S-->>B: Redirect to login per policy
~~~

Preserve HTTP method semantics:

- **GET** only reads or renders forms; never trigger business mutations such as deleting orders or logging out immediately.
- **POST/PUT/PATCH/DELETE** perform state changes and pass through the CSRF filter per default or explicit matchers.
- **POST login** can still require CSRF even though the user is **not yet logged in** (login CSRF).
- **POST logout** requires a token when using browser sessions; `GET /logout` may render a confirmation page without logging out automatically.
- **Post/Redirect/Get (PRG)** prevents accidental resubmission on Refresh, **but does not replace CSRF or idempotency keys**.

### 4.2. Session Cookies and CSRF Tokens Are Not the Same

~~~http
Set-Cookie: JSESSIONID=opaque-random-id; Path=/; Secure; HttpOnly; SameSite=Lax
~~~

- `JSESSIONID` is the **session lookup credential**, sent automatically by the browser when policy permits.
- `HttpOnly` keeps JavaScript from reading the session ID, **not from triggering browser cookie attachment**.
- `SameSite=Lax/Strict` narrows cross-site contexts without eliminating all vectors (notably same-site cross-origin); it **never replaces CSRF tokens**.
- CSRF tokens go in **hidden form fields** or custom HTTP headers; never embed the session ID in forms.

### 4.3. When Browsers Use an SPA Instead of HTML Forms

With `fetch("/web/api/profile", {...})` authenticated by a session cookie, the SPA must explicitly attach the token:

~~~javascript
const response = await fetch("/web/api/profile", {
  method: "POST",
  credentials: "same-origin",
  headers: {
    "Content-Type": "application/json",
    "X-CSRF-TOKEN": csrfTokenFromApp
  },
  body: JSON.stringify({ displayName: "Alice" })
});
~~~

`csrfTokenFromApp` must be obtained from the repository/request handler via HTML, a meta tag, or a proper JSON endpoint—**never guessed**. In Spring Security Servlet, rendered form tokens may be **XOR-masked**; SPA/cookie raw tokens may need a dedicated handler depending on version. Never resolve a mismatch by disabling CSRF system-wide.

If the frontend runs on a different origin, the browser also enforces **CORS** and `fetch.credentials`; enabling CORS never eliminates CSRF when authentication relies on cookies.

## 5. M2M Flow: Client Credentials → Access Token → Resource Server

### 5.1. No Browser User in This Grant

In OAuth 2.0's **client credentials grant**, a confidential client authenticates to the Authorization Server and receives an access token to act under the **client's own permissions**, not on behalf of a staff member sitting at a browser.

~~~mermaid
sequenceDiagram
    participant M as Partner Worker
    participant AS as Authorization Server
    participant API as Spring Resource Server
    participant D as Job Service/Database

    M->>AS: POST token endpoint, grant_type=client_credentials
    AS->>AS: Authenticate client, check policy, audience, scopes
    AS-->>M: access_token + expires_in + token_type Bearer
    M->>API: POST /integrations/jobs + Bearer token
    API->>API: Verify issuer/signature/audience/expiry
    API->>API: Check SCOPE_jobs:write and client identity
    API->>D: Partner/job authorization, validate and persist
    D-->>API: Result
    API-->>M: 2xx or machine-parseable error
~~~

**Note:** Spring Security OAuth2 Resource Server only **validates** incoming access tokens on the API; it is not an **Authorization Server** by default and does not mint tokens from client credentials. The Authorization Server is typically a separate trusted component or product.

### 5.2. Example Request to the Token Endpoint

~~~http
POST /oauth2/token HTTP/1.1
Host: auth.example.com
Content-Type: application/x-www-form-urlencoded
Authorization: Basic BASE64_OF_CLIENT_ID_AND_SECRET

grant_type=client_credentials&scope=jobs%3Awrite
~~~

This illustrates **one client authentication method at the Authorization Server**; token endpoints may also require `private_key_jwt` or mTLS depending on provider policy. Using `Authorization: Basic` on **server→Authorization Server** calls does not mean a browser-accessible Resource API accepting Basic auth can skip CSRF.

Response:

~~~json
{
  "access_token": "opaque-access-token-value",
  "token_type": "Bearer",
  "expires_in": 600,
  "scope": "jobs:write"
}
~~~

The token format may be opaque or JWT; **do not assume one or the other** solely from the `access_token` field name. Tokens must carry the target Resource API's **audience**, least-privilege scopes, and an appropriate TTL.

### 5.3. Partner Worker Explicitly Attaches Bearer

~~~http
POST /integrations/jobs HTTP/1.1
Host: platform.example.com
Authorization: Bearer opaque-access-token-value
Content-Type: application/json
Idempotency-Key: job-event-42

{"externalJobId":"42","state":"DONE"}
~~~

`Idempotency-Key` is an optional application pattern to prevent duplicate writes on client retries; it is **not a CSRF token**, and the Resource Server does not magically provide exactly-once processing just from the header's presence.

M2M clients should:

- Store **client credentials and access tokens** in a secret store or process memory per policy, never hardcoded in repositories;
- Enforce HTTPS/TLS verification and never write Bearer tokens into request/response logs;
- Cache access tokens responsibly and refresh proactively before expiration per policy;
- Handle `401` (rejected token), `403` (missing scope/permission), and `429`/`503` with bounded backoff;
- Never blindly retry non-idempotent operations;
- Enforce **client/partner/tenant** permissions and object-level authorization server-side.

### 5.4. Never Treat an M2M Client as an Arbitrary End User

Under `client_credentials`, tokens may carry `client_id`, `azp`, or `sub` depending on the Authorization Server. Never **assume `sub` is always a human user or always equals `client_id`**. The Resource Server should:

1. Verify the token came from a trusted issuer for the expected audience;
2. Extract client identity from the provider-guaranteed claim per configuration;
3. Map the client to its authorized partner/service account;
4. Verify that partner owns or can access `externalJobId`/tenant;
5. Audit by **client identity and action**, rather than inventing "user Alice" without a formal delegation flow.

When M2M genuinely acts **on behalf of a user**, use a proper **delegation/token-exchange model** with verifiable user proof—never let JSON payloads pass a `userId` as an identity claim.

## 6. Partition Security by Credential Source, Not by Content-Type

These heuristics are **insufficient**:

- "The request uses `Content-Type: application/json`, so CSRF doesn't apply." False: browsers can still attach cookies and servers can accept equivalent requests.
- "JWTs are stateless, so there is no CSRF." False whenever a JWT travels in a cookie.
- "M2M sends `Authorization`, so token checks aren't needed." False: Bearer tokens can expire, leak, or carry wrong audience/scopes.
- "CORS restricts origins, so POSTs cannot be forged." False: CORS does not block all HTTP requests or non-browser callers.
- "Configuring `SessionCreationPolicy.STATELESS` proves there is no cookie fallback." Insufficient if custom filters or gateways still authenticate cookies.
- "Any request with a Bearer header can skip CSRF on any route." False if browser routes still authenticate via cookies.

**Implementation principle:** Partition via `securityMatcher`, define **one explicit authentication entry point and credential contract** per zone, and test all missing, invalid, combined, and cross-zone credential combinations.

## 7. Design Matrix Before Writing Code

| Property | Browser chain | M2M Resource Server chain |
|---|---|---|
| URLs | `/login`, `/logout`, `/web/**`, `/assets/**` | `/integrations/**` |
| Authentication | Form login or browser SSO → session | OAuth2 Bearer access token |
| Authentication storage | `HttpSession`/`WebSession` | Never store security context in browser sessions |
| CSRF | **Enabled** on unsafe requests | May be **exempted** once bearer-only is proven |
| Form login / HTTP Basic | Controlled form login | Disable form login and HTTP Basic |
| JWT / opaque validation | Not the browser auth mechanism by default | Issuer, signature/active, audience, timestamps, scopes |
| Authorization | Roles + user/tenant permissions | Scopes + client/partner/tenant permissions |
| Unauthenticated error | Login redirect for HTML or `401` for browser APIs | **`401` Bearer** |
| Permission error | `403` / UI error | **`403`**, optionally Bearer `insufficient_scope` |
| CORS | Only if cross-origin browser JS calls API | Usually unnecessary for M2M HTTP clients |
| Session cookie | Appropriate `Secure; HttpOnly; SameSite` | Never used to authenticate |
| Audit | Redacted user identity + session context | Redacted client identity + partner + token metadata |
| Testing | GET form → POST valid/missing/wrong token → logout | Valid/invalid/wrong-audience/wrong-scope Bearer; cookie-only fails |

## 8. Servlet/Spring MVC: Two Non-Overlapping SecurityFilterChains

### 8.1. Dependencies and Assumptions

The example below uses Spring Boot with Servlet MVC and modern Spring Security, with corresponding dependency groups:

~~~text
spring-boot-starter-web
spring-boot-starter-security
spring-boot-starter-oauth2-resource-server
spring-boot-starter-thymeleaf
spring-security-test                       (test scope)
spring-boot-starter-test                   (test scope)
~~~

Use versions managed by the Spring Boot BOM; avoid mixing incompatible Spring Security artifacts manually. This example omits a real user store/password encoder; applications must configure a `UserDetailsService` or authentication provider plus their own integration service and database.

**Security contract:**

- `/integrations/**`: **M2M Resource Server** validating Bearer JWTs; rejects form login, Basic auth, and session cookies.
- Remaining paths: **Browser chain** with form login, session cookies, and CSRF on unsafe requests; unexpected routes require authentication or explicit denial per policy.
- Each request enters **only the first chain whose matcher matches**, never both sequentially.

### 8.2. High-Priority, Narrowly Scoped M2M Chain

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.annotation.Order;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.annotation.web.configurers.AbstractHttpConfigurer;
import org.springframework.security.config.http.SessionCreationPolicy;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
class ServletHybridSecurityConfig {

    @Bean
    @Order(1)
    SecurityFilterChain machineToMachine(HttpSecurity http)
            throws Exception {

        return http
            .securityMatcher("/integrations/**")
            .authorizeHttpRequests(auth -> auth
                .requestMatchers(HttpMethod.POST, "/integrations/jobs")
                    .hasAuthority("SCOPE_jobs:write")
                .requestMatchers(HttpMethod.GET, "/integrations/jobs/**")
                    .hasAuthority("SCOPE_jobs:read")
                .anyRequest().denyAll()
            )
            .sessionManagement(session -> session
                .sessionCreationPolicy(SessionCreationPolicy.STATELESS))

            .formLogin(AbstractHttpConfigurer::disable)
            .httpBasic(AbstractHttpConfigurer::disable)
            .logout(AbstractHttpConfigurer::disable)

            .oauth2ResourceServer(oauth -> oauth
                .jwt(Customizer.withDefaults()))

            // Exempt only because this chain is strictly bearer-only.
            .csrf(AbstractHttpConfigurer::disable)

            .build();
    }

    @Bean
    @Order(2)
    SecurityFilterChain browser(HttpSecurity http) throws Exception {
        return http
            .authorizeHttpRequests(auth -> auth
                .requestMatchers(
                    "/login", "/assets/**", "/css/**", "/error"
                ).permitAll()
                .requestMatchers("/web/**").authenticated()
                // Do not leave new URLs open by accident.
                .anyRequest().authenticated()
            )
            .formLogin(login -> login
                .loginPage("/login")
                .defaultSuccessUrl("/web/profile", false)
                .permitAll()
            )
            .logout(logout -> logout
                .logoutUrl("/logout")
                .logoutSuccessUrl("/login?logout")
            )
            // Keep CSRF enabled for browser POST/PUT/PATCH/DELETE.
            .csrf(Customizer.withDefaults())
            .build();
    }
}
~~~

**Rationale behind each choice:**

1. `@Order(1)` + `securityMatcher("/integrations/**")` ensures M2M requests match the Bearer-only chain first.
2. `/integrations/jobs` requires `SCOPE_jobs:write` on POST; unexpected methods/paths hit `denyAll()` rather than accepting any valid Bearer token.
3. `SessionCreationPolicy.STATELESS` prevents this chain from saving/restoring `SecurityContext` in sessions. Bearer-only guarantees still require **auditing custom filters and gateways**, not just this setting.
4. `formLogin`, `httpBasic`, and `logout` are disabled on the **M2M chain** to avoid login redirects, Basic prompts, or logout endpoints bleeding into integration paths.
5. `oauth2ResourceServer(...jwt)` uses the configured `JwtDecoder`. Spring never mints JWTs inside a Resource Server.
6. Only the M2M chain calls `csrf(...disable)`; the browser chain keeps CSRF enabled. **Never copy `disable` into the browser chain.**
7. The browser chain has no `securityMatcher`, acting as the **fallback** for URLs outside the M2M chain. If exposing health/actuator or static routes, apply explicit matchers/management-port policies and tests.
8. `.anyRequest().authenticated()` on the browser chain does not replace business authorization; controllers/services must verify per-resource permissions.
9. If custom Servlet filters run outside Spring Security or a reverse proxy validates cookies itself, you must still audit **every accepted credential path**.

**Chain-order warning:** `requestMatchers` inside `authorizeHttpRequests` only determines authorization **after a chain has been selected**—it **never** substitutes for `securityMatcher`. Placing `@Order(2)` ahead of the M2M chain without constraining the browser matcher would pull integration requests into the form-login/session chain.

### 8.3. Do Not Enable CORS Just Because You Have M2M

Batch workers, CLIs, and server-to-server HTTP libraries **do not need** browser CORS to call a Resource API. The M2M chain above intentionally omits `http.cors()`.

If a **real browser SPA** also calls `/integrations/**` cross-origin with a Bearer header, that introduces a browser client: add a strict CORS allowlist and preflight support on the M2M chain while hardening browser token handling and XSS. Never turn on `Access-Control-Allow-Origin: *` or reflect arbitrary `Origin` headers simply because non-browser partners omit `Origin`.

## 9. Configuring the JWT Resource Server for M2M Clients

### 9.1. Issuer and Trust Keys

A Spring Boot Resource Server can read the issuer URI from YAML:

~~~yaml
spring:
  security:
    oauth2:
      resourceserver:
        jwt:
          issuer-uri: https://auth.example.com/realms/platform
~~~

This URI is illustrative; replace it with your **managed production issuer**. The Resource Server builds a `JwtDecoder` to verify signatures against the issuer's trusted keys and enforce default/configured token constraints.

**Add audience validation for your Resource API** per your API/version. A validly signed token issued for a **different API** must never be accepted on `/integrations/jobs`.

### 9.2. Claims and Checks to Enforce

| Claim / check | Requirement |
|---|---|
| `iss` | Matches the trusted Authorization Server issuer |
| Signature / JWK / `alg` | Valid signature; allowed algorithm/key per trust policy; supports key rotation |
| `aud` | Contains the platform's **Resource API** identifier |
| `exp` and `nbf` | Token is valid within an acceptable time window |
| `scope` or `scp` | Grants permission for the requested operation |
| `client_id`/`azp`/`sub` | Identifies the **M2M client** per issuer contract without assuming a human user |
| Token type / use | Accept only proper access tokens; reject OIDC ID tokens |
| Tenant / partner binding | Client may act only on its authorized resources |
| Revocation / policy | Enforce appropriate TTLs, revocation, or introspection where needed |

### 9.3. Customizing JwtDecoder with an Audience Validator

Example configuring a Resource Server with a trusted JWK Set URL, combining issuer/timestamp checks and an audience validator:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.oauth2.core.OAuth2Error;
import org.springframework.security.oauth2.core.OAuth2TokenValidator;
import org.springframework.security.oauth2.core.OAuth2TokenValidatorResult;
import org.springframework.security.oauth2.jwt.DelegatingOAuth2TokenValidator;
import org.springframework.security.oauth2.jwt.Jwt;
import org.springframework.security.oauth2.jwt.JwtDecoder;
import org.springframework.security.oauth2.jwt.JwtValidators;
import org.springframework.security.oauth2.jwt.NimbusJwtDecoder;

@Configuration
class MachineJwtValidationConfig {

    private static final String ISSUER =
        "https://auth.example.com/realms/platform";

    private static final String JWKS =
        "https://auth.example.com/realms/platform/protocol/openid-connect/certs";

    private static final String AUDIENCE = "platform-integration-api";

    @Bean
    JwtDecoder jwtDecoder() {
        NimbusJwtDecoder decoder = NimbusJwtDecoder
            .withJwkSetUri(JWKS)
            .build();

        OAuth2TokenValidator<Jwt> audience = jwt -> {
            if (jwt.getAudience().contains(AUDIENCE)) {
                return OAuth2TokenValidatorResult.success();
            }

            return OAuth2TokenValidatorResult.failure(
                new OAuth2Error(
                    "invalid_token",
                    "Token is not intended for the integration API",
                    null));
        };

        decoder.setJwtValidator(
            new DelegatingOAuth2TokenValidator<>(
                JwtValidators.createDefaultWithIssuer(ISSUER),
                audience));

        return decoder;
    }
}
~~~

This is a **custom bean option**, unnecessary if property-driven audience validation in your Spring version suffices. When defining a custom `JwtDecoder` bean, remember it overrides auto-configured decoders; never stack competing JWT configs and guess which wins.

**Never hardcode issuers or JWKS URLs in production code**; load them from controlled environment configuration under change review. Never fetch signing keys from unverified `jku` or `iss` URLs inside incoming tokens without a trusted allowlist, as that enables token confusion or SSRF.

### 9.4. SCOPE_* Does Not Replace Partner-Level Authorization

Spring Security Resource Server maps standard `scope`/`scp` claims to authorities like `SCOPE_jobs:write` depending on the converter. Yet holding `jobs:write` does not allow a client to update **every partner's jobs**.

The service must verify:

- Client identity from an **issuer-guaranteed claim**;
- Partner/tenant ownership of both job and client;
- Permitted operations for that client;
- Idempotency, ordering, and event consistency;
- Quotas, rate limits, and M2M audit logging.

If the issuer uses a non-standard scope claim or format, configure `JwtAuthenticationConverter` per the issuer's contract and **test the resulting authorities**.

### 9.5. Choosing Opaque Access Tokens

An Authorization Server may emit **opaque tokens** instead of JWTs. The Resource Server then uses introspection against the Authorization Server:

~~~yaml
spring:
  security:
    oauth2:
      resourceserver:
        opaquetoken:
          introspection-uri: https://auth.example.com/oauth2/introspect
          client-id: ${INTROSPECTION_CLIENT_ID}
          client-secret: ${INTROSPECTION_CLIENT_SECRET}
~~~

In the M2M security chain, replace:

~~~java
.oauth2ResourceServer(oauth -> oauth
    .jwt(Customizer.withDefaults()))
~~~

with:

~~~java
.oauth2ResourceServer(oauth -> oauth
    .opaqueToken(Customizer.withDefaults()))
~~~

These are **two distinct configurations for different token contracts**. `client-secret` for introspection must come from a secret manager or secure environment, never plaintext in Git. The Resource Server must check `active`, lifetime, scope, and audience per the introspection contract without caching revoked tokens indefinitely.

`Introspection` is a backend→Authorization Server call, not browser CORS.

## 10. Servlet Browser: Rendering Forms with CSRF Tokens

### 10.1. Custom GET Login Controller

When `formLogin(login -> login.loginPage("/login"))` is configured, the app must serve the GET login page:

~~~java
import org.springframework.stereotype.Controller;
import org.springframework.web.bind.annotation.GetMapping;

@Controller
class LoginController {

    @GetMapping("/login")
    String login() {
        return "auth/login"; // templates/auth/login.html
    }
}
~~~

Do not create a competing `@PostMapping("/login")` alongside `UsernamePasswordAuthenticationFilter` when using default `formLogin` processing URLs. Spring Security processes the POST login; `permitAll` does not disable CSRF.

### 10.2. Thymeleaf Login Form

~~~html
<!-- templates/auth/login.html -->
<!doctype html>
<html xmlns:th="http://www.thymeleaf.org">
<head>
  <meta charset="UTF-8">
  <title>Sign In</title>
</head>
<body>
  <h1>System Sign In</h1>

  <p th:if="${param.error}">Invalid username or password.</p>
  <p th:if="${param.logout}">You have been logged out.</p>

  <form action="/login" method="post">
    <label for="username">Username</label>
    <input id="username" name="username"
           autocomplete="username" required>

    <label for="password">Password</label>
    <input id="password" name="password" type="password"
           autocomplete="current-password" required>

    <input type="hidden"
           th:name="${_csrf.parameterName}"
           th:value="${_csrf.token}">

    <button type="submit">Sign In</button>
  </form>
</body>
</html>
~~~

`_csrf` is a request attribute populated by Spring Security MVC integration. Rendered tokens may be **XOR-masked**; never compare the HTML value directly to the raw token in `HttpSession`, and never derive tokens from the session ID.

When using `th:action="@{/login}"` with Spring/Thymeleaf integration, the CSRF hidden field **may be auto-inserted** by the request data value processor. Inspect the rendered HTML to avoid emitting duplicate `_csrf` fields. When deploying under a context path like `/portal`, hardcoded `/login` URLs break—prefer context-path-aware URLs while checking auto-insertion.

### 10.3. User Profile Form Controller

~~~java
import java.security.Principal;
import org.springframework.stereotype.Controller;
import org.springframework.ui.Model;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestParam;

@Controller
class BrowserProfileController {

    private final BrowserProfileService profiles;

    BrowserProfileController(BrowserProfileService profiles) {
        this.profiles = profiles;
    }

    @GetMapping("/web/profile")
    String form(Principal principal, Model model) {
        model.addAttribute(
            "displayName", profiles.displayNameOf(principal.getName()));
        return "web/profile";
    }

    @PostMapping("/web/profile")
    String update(Principal principal,
                  @RequestParam String displayName) {

        profiles.updateIfAuthorized(
            principal.getName(), displayName);

        return "redirect:/web/profile"; // Post/Redirect/Get
    }
}
~~~

`BrowserProfileService` is a **hypothetical application service** needing validation, database persistence, object-level authorization, transactions, and auditing. Never trust a client-submitted `username` field to identify the user; this example uses the authenticated principal from `SecurityContext`.

`web/profile.html` template:

~~~html
<form action="/web/profile" method="post">
  <label for="displayName">Display Name</label>
  <input id="displayName" name="displayName"
         th:value="${displayName}" required>

  <input type="hidden"
         th:name="${_csrf.parameterName}"
         th:value="${_csrf.token}">

  <button type="submit">Save</button>
</form>

<form action="/logout" method="post">
  <input type="hidden"
         th:name="${_csrf.parameterName}"
         th:value="${_csrf.token}">
  <button type="submit">Log Out</button>
</form>
~~~

**UI security:** Use auto-escaping constructs such as `th:text`/escaped attributes; never render untrusted input as raw HTML. Every write action must enforce authorization server-side rather than merely hiding buttons in templates.

### 10.4. Session Fixation, Timeout, and Logout

A form-login app typically applies **session fixation protection** at login, rotating the session ID. Pre-login CSRF tokens may also be cleared and re-issued.

With multiple tabs, if tab A logs out while tab B retains a stale form/token, POSTs from tab B may receive `401`/redirect or `403` depending on session state. That is expected security behavior; provide UX to reload or re-authenticate rather than **disabling CSRF for stale forms**.

When using remember-me, OIDC, or SSO, local logout does not automatically revoke sessions or tokens at the IdP or partners; explicitly document logout scope in your architecture.

## 11. Servlet M2M Controller and Object-Level Authorization

M2M APIs return JSON instead of HTML views. The sample controller below assumes the token already cleared Bearer authentication in `/integrations/**`:

~~~java
import java.util.Map;
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.security.oauth2.server.resource.authentication.JwtAuthenticationToken;
import org.springframework.web.bind.annotation.*;

@RestController
class PartnerJobApi {

    private final PartnerJobService jobs;

    PartnerJobApi(PartnerJobService jobs) {
        this.jobs = jobs;
    }

    record JobUpdate(String externalJobId, String state) {}

    @PostMapping("/integrations/jobs")
    ResponseEntity<Map<String, String>> submit(
            JwtAuthenticationToken authentication,
            @RequestBody JobUpdate input) {

        String clientId = authentication.getToken()
            .getClaimAsString("client_id");

        if (clientId == null || clientId.isBlank()) {
            // Application requires the claim per issuer contract.
            return ResponseEntity.status(HttpStatus.FORBIDDEN).build();
        }

        if (input.externalJobId() == null
                || input.externalJobId().isBlank()) {
            return ResponseEntity.badRequest().build();
        }

        // Service enforces client -> partner -> job mapping.
        String receipt = jobs.applyIfAuthorized(
            clientId, input.externalJobId(), input.state());

        return ResponseEntity.status(HttpStatus.ACCEPTED)
            .body(Map.of("receiptId", receipt));
    }
}
~~~

**Condition:** `JwtAuthenticationToken` applies when the M2M chain uses JWTs. With opaque tokens, the principal/claims API differs: read client identity from `OAuth2AuthenticatedPrincipal`/introspection attributes per contract instead of casting to JWT.

**Important:** This example reads `client_id` **guaranteed by the issuer and verified by the decoder**. Some issuers use `azp` or `sub` for client credentials; map and test explicitly rather than inferring `clientId` from the JSON request.

`PartnerJobService` must implement validation, partner isolation, replay/idempotency, state transitions, and auditing. **Never trust a `clientId` sent inside the request body**, even when the caller holds a valid access token.

### 11.1. Machines Are Not Browser Users

Under the `client_credentials` grant, there is no human "Alice at a screen" unless an explicit delegation protocol exists. Audit records should distinguish:

~~~text
Actor type: MACHINE
Client ID: partner-worker-42
Partner: partner-42
Operation: submit-job-state
Resource: job-42
Token scope: jobs:write
Outcome: allowed/denied
~~~

from:

~~~text
Actor type: HUMAN
User ID: alice
Session auth: web-login
Operation: edit-profile
Outcome: allowed/denied
~~~

Never log raw access tokens or session IDs, and keep sensitive claims out of uncontrolled telemetry.

## 12. M2M OAuth2 Client: Fetching Access Tokens Properly

### 12.1. ClientRegistration Lives on the API Caller

In a Java worker service using Spring Security OAuth2 Client, a `client_credentials` configuration looks like:

~~~yaml
spring:
  security:
    oauth2:
      client:
        registration:
          platform-partner:
            provider: platform-issuer
            client-id: ${PARTNER_CLIENT_ID}
            client-secret: ${PARTNER_CLIENT_SECRET}
            authorization-grant-type: client_credentials
            scope: jobs:write
        provider:
          platform-issuer:
            token-uri: https://auth.example.com/oauth2/token
~~~

**This configures the M2M caller**, not the Resource Server validating Bearer tokens. `PARTNER_CLIENT_SECRET` must come from a secret manager or secure environment, never committed to Git. `${...}` placeholders here represent environment variables wired in the actual project.

### 12.2. Spring Security OAuth2AuthorizedClientManager for Services

Using the OAuth2 Client API independently of Servlet requests:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.oauth2.client.OAuth2AuthorizedClientManager;
import org.springframework.security.oauth2.client.OAuth2AuthorizedClientProvider;
import org.springframework.security.oauth2.client.OAuth2AuthorizedClientProviderBuilder;
import org.springframework.security.oauth2.client.AuthorizedClientServiceOAuth2AuthorizedClientManager;
import org.springframework.security.oauth2.client.registration.ClientRegistrationRepository;
import org.springframework.security.oauth2.client.OAuth2AuthorizedClientService;

@Configuration
class PartnerClientCredentialsConfig {

    @Bean
    OAuth2AuthorizedClientManager partnerAuthorizedClientManager(
            ClientRegistrationRepository registrations,
            OAuth2AuthorizedClientService clients) {

        OAuth2AuthorizedClientProvider provider =
            OAuth2AuthorizedClientProviderBuilder.builder()
                .clientCredentials()
                .build();

        AuthorizedClientServiceOAuth2AuthorizedClientManager manager =
            new AuthorizedClientServiceOAuth2AuthorizedClientManager(
                registrations, clients);

        manager.setAuthorizedClientProvider(provider);
        return manager;
    }
}
~~~

This belongs in the **Spring worker client application** (requiring `spring-boot-starter-oauth2-client` or equivalent), not inside the Resource Server just to validate tokens.

### 12.3. Acquiring a Token and Calling Over HTTP

~~~java
import org.springframework.security.oauth2.client.OAuth2AuthorizeRequest;
import org.springframework.security.oauth2.client.OAuth2AuthorizedClient;
import org.springframework.security.oauth2.client.OAuth2AuthorizedClientManager;

class PartnerTokenSupplier {

    private final OAuth2AuthorizedClientManager manager;

    PartnerTokenSupplier(OAuth2AuthorizedClientManager manager) {
        this.manager = manager;
    }

    String currentToken() {
        OAuth2AuthorizeRequest request =
            OAuth2AuthorizeRequest
                .withClientRegistrationId("platform-partner")
                .principal("partner-batch-service")
                .build();

        OAuth2AuthorizedClient client = manager.authorize(request);

        if (client == null || client.getAccessToken() == null) {
            throw new IllegalStateException(
                "No access token issued for worker");
        }

        return client.getAccessToken().getTokenValue();
    }
}
~~~

`principal("partner-batch-service")` here is the **service's authorized-client storage key**, not an assertion of human user Alice. Client credentials are still verified by the Authorization Server per registration.

Illustrative Java HTTP client call:

~~~java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;

class PartnerApiCaller {

    private final PartnerTokenSupplier tokenSupplier;
    private final HttpClient http = HttpClient.newHttpClient();

    PartnerApiCaller(PartnerTokenSupplier tokenSupplier) {
        this.tokenSupplier = tokenSupplier;
    }

    int sendJobState(String jobId) throws Exception {
        // Simplified example; real apps use a JSON serializer,
        // input validation, and idempotency keys.
        String json = "{\"externalJobId\":\"" + jobId
            + "\",\"state\":\"DONE\"}";

        HttpRequest request = HttpRequest.newBuilder(
                URI.create("https://platform.example.com/integrations/jobs"))
            .header("Authorization",
                "Bearer " + tokenSupplier.currentToken())
            .header("Content-Type", "application/json")
            .POST(HttpRequest.BodyPublishers.ofString(json))
            .build();

        HttpResponse<Void> response = http.send(
            request, HttpResponse.BodyHandlers.discarding());

        return response.statusCode();
    }
}
~~~

**Demo caveat:** Never concatenate JSON manually from external inputs in production; use a proper JSON serializer and validate inputs. Add bounded retry, backoff, and observability for network failures, token expiry, and secret rotation. Never send Bearer tokens to untrusted origins or follow unexpected redirects.

### 12.4. Token Lifecycle and Retries

| Scenario | M2M client behavior |
|---|---|
| Token nearing expiration | Acquire/refresh a fresh token via `OAuth2AuthorizedClientManager`/provider policy |
| Invalid/expired token, API `401` | Inspect issuer/token error and refresh within bounded limits—no infinite loops |
| Insufficient scope, API `403` | Do not retry with identical permissions; fix policy/grant scopes via process |
| API returns `429`/`503` | Retry with backoff, jitter, retry budget, and idempotency |
| Connection timeout after POST | Outcome unknown; rely on idempotency keys where business rules require |
| Client secret rotation | Store secrets externally; rotate gracefully to avoid outages |
| Leaked access token | Revoke/rotate per provider, tighten scopes/TTL, audit usage |
| M2M loses partner access | Revoke mapping and enforce resource authorization immediately rather than waiting for JWT expiry |

## 13. Reactive/WebFlux: Two SecurityWebFilterChains in One Application

### 13.1. Do Not Copy Servlet Classes into WebFlux

The browser/M2M threat model is identical, but the enforcement APIs differ:

| Responsibility | Servlet / Spring MVC | Reactive / Spring WebFlux |
|---|---|---|
| Security chain | `SecurityFilterChain` | `SecurityWebFilterChain` |
| Security builder | `HttpSecurity` | `ServerHttpSecurity` |
| Chain URL matcher | `securityMatcher(...)` | `securityMatcher(ServerWebExchangeMatcher)` |
| Session | `HttpSession` | `WebSession` |
| Session-based CSRF | `HttpSessionCsrfTokenRepository` | `WebSessionServerCsrfTokenRepository` |
| CSRF filter | `CsrfFilter` | `CsrfWebFilter` |
| Auth context persistence | Servlet `SecurityContextRepository` | Reactive `ServerSecurityContextRepository` |
| JWT validator | `JwtDecoder` | `ReactiveJwtDecoder` |
| Opaque validation | `OpaqueTokenIntrospector` | `ReactiveOpaqueTokenIntrospector` |
| Testing | `MockMvc` | `WebTestClient` |

Browsers still attach cookies automatically on browser routes, and M2M callers still attach Bearer headers. Running on Reactor/Netty neither eliminates CSRF nor performs JWT audience validation automatically.

### 13.2. M2M WebFilterChain: Never Persist Browser Sessions

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.annotation.Order;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.reactive.EnableWebFluxSecurity;
import org.springframework.security.config.web.server.ServerHttpSecurity;
import org.springframework.security.web.server.SecurityWebFilterChain;
import org.springframework.security.web.server.context.NoOpServerSecurityContextRepository;
import org.springframework.security.web.server.util.matcher.ServerWebExchangeMatchers;
import org.springframework.security.web.server.csrf.WebSessionServerCsrfTokenRepository;

@Configuration
@EnableWebFluxSecurity
class ReactiveHybridSecurityConfig {

    @Bean
    @Order(1)
    SecurityWebFilterChain integrations(ServerHttpSecurity http) {
        return http
            .securityMatcher(
                ServerWebExchangeMatchers.pathMatchers("/integrations/**"))
            .authorizeExchange(auth -> auth
                .pathMatchers(HttpMethod.POST, "/integrations/jobs")
                    .hasAuthority("SCOPE_jobs:write")
                .pathMatchers(HttpMethod.GET, "/integrations/jobs/**")
                    .hasAuthority("SCOPE_jobs:read")
                .anyExchange().denyAll()
            )
            .securityContextRepository(
                NoOpServerSecurityContextRepository.getInstance())
            .formLogin(ServerHttpSecurity.FormLoginSpec::disable)
            .httpBasic(ServerHttpSecurity.HttpBasicSpec::disable)
            .logout(ServerHttpSecurity.LogoutSpec::disable)
            .oauth2ResourceServer(oauth -> oauth
                .jwt(Customizer.withDefaults()))
            // Only on proven Bearer-only M2M routes.
            .csrf(ServerHttpSecurity.CsrfSpec::disable)
            .build();
    }

    @Bean
    @Order(2)
    SecurityWebFilterChain browser(ServerHttpSecurity http) {
        return http
            .authorizeExchange(auth -> auth
                .pathMatchers("/login", "/assets/**", "/error").permitAll()
                .pathMatchers("/web/**").authenticated()
                .anyExchange().authenticated()
            )
            .formLogin(login -> login.loginPage("/login"))
            .logout(Customizer.withDefaults())
            .csrf(csrf -> csrf.csrfTokenRepository(
                new WebSessionServerCsrfTokenRepository()))
            .build();
    }
}
~~~

**Important points:**

- The browser chain sits after `/integrations/**` and keeps CSRF enabled. `WebSession` login cookies apply only to browser routes per policy.
- `NoOpServerSecurityContextRepository` stops M2M authentication from persisting in `WebSession`; each token is validated on the current request.
- `oauth2ResourceServer().jwt()` requires a trusted `ReactiveJwtDecoder` enforcing issuer, audience, expiry, and algorithms; YAML properties never replace object-level authorization.
- Never attach `CookieServerCsrfTokenRepository` to the M2M chain. If a browser SPA uses a cookie repository for `/web/api/**`, configure its request handler/raw-token handling intentionally inside the **browser chain**.
- With multiple `SecurityWebFilterChain`s, test `@Order` and matchers against **real post-proxy URLs** so unexpected routes never open publicly.
- WebSession logout behavior can differ from Servlet. If policy requires **invalidating the entire `WebSession`**, configure an appropriate handler (such as `WebSessionServerLogoutHandler`) and verify post-logout access rather than assuming logout clears everything automatically.
- These classes target **WebFlux**; never run them alongside Servlet `HttpSecurity` in the same app where chain resolution becomes ambiguous.

### 13.3. JWT Validation for Reactive

In a WebFlux project, you can configure the issuer URI:

~~~yaml
spring:
  security:
    oauth2:
      resourceserver:
        jwt:
          issuer-uri: https://auth.example.com/realms/platform
~~~

When custom audience validation is needed, configure a `ReactiveJwtDecoder` with appropriate validators—such as `NimbusReactiveJwtDecoder` using trusted JWKS plus `JwtValidators.createDefaultWithIssuer` and an `OAuth2TokenValidator<Jwt>`. Understand how custom decoder beans override auto-configuration.

If the issuer emits opaque tokens, switch to `.opaqueToken(...)` with a trusted `ReactiveOpaqueTokenIntrospector`; never assume opaque tokens have three JWT parts.

### 13.4. WebFlux Form Login GET: Resolving the Reactive Token

In standard `CsrfWebFilter` setups, the exchange carries `Mono<CsrfToken>`. GET login exposes the resolved token to the model:

~~~java
import org.springframework.security.web.server.csrf.CsrfToken;
import org.springframework.stereotype.Controller;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.reactive.result.view.Rendering;
import org.springframework.web.server.ServerWebExchange;
import reactor.core.publisher.Mono;

@Controller
class ReactiveLoginController {

    @GetMapping("/login")
    Mono<Rendering> login(ServerWebExchange exchange) {
        Mono<CsrfToken> publisher =
            exchange.getAttribute(CsrfToken.class.getName());

        return publisher.map(token ->
            Rendering.view("auth/login")
                .modelAttribute("_csrf", token)
                .build());
    }
}
~~~

This relies on the exchange attribute provided by `CsrfWebFilter`. If using a custom handler or different Spring version, verify the API supplying the token to templates. **Never call `block()` on the publisher inside a reactive controller.**

Templates can render hidden `_csrf` fields just like Servlet; tokens remain bound to the active `WebSession` and request handler.

### 13.5. WebFlux Form GET and POST Using WebSession

Hypothetical reactive service:

~~~java
interface ReactiveBrowserProfileService {
    reactor.core.publisher.Mono<String> displayNameOf(String username);
    reactor.core.publisher.Mono<Void> updateIfAuthorized(
        String username, String displayName);
}
~~~

Illustrative controller:

~~~java
import org.springframework.http.HttpStatus;
import org.springframework.security.web.server.csrf.CsrfToken;
import org.springframework.stereotype.Controller;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.reactive.result.view.Rendering;
import org.springframework.web.server.ResponseStatusException;
import org.springframework.web.server.ServerWebExchange;
import reactor.core.publisher.Mono;

@Controller
class ReactiveBrowserProfileController {

    private final ReactiveBrowserProfileService profiles;

    ReactiveBrowserProfileController(
            ReactiveBrowserProfileService profiles) {
        this.profiles = profiles;
    }

    @GetMapping("/web/profile")
    Mono<Rendering> view(ServerWebExchange exchange) {
        Mono<CsrfToken> csrf =
            exchange.getAttribute(CsrfToken.class.getName());

        return Mono.zip(exchange.getPrincipal(), csrf)
            .flatMap(pair -> profiles
                .displayNameOf(pair.getT1().getName())
                .map(name -> Rendering.view("web/profile")
                    .modelAttribute("displayName", name)
                    .modelAttribute("_csrf", pair.getT2())
                    .build()));
    }

    @PostMapping("/web/profile")
    Mono<String> update(ServerWebExchange exchange) {
        // WebFlux reads form data through ServerWebExchange.
        return Mono.zip(
                exchange.getPrincipal(),
                exchange.getFormData())
            .flatMap(pair -> {
                String name = pair.getT2().getFirst("displayName");

                if (name == null || name.isBlank()) {
                    return Mono.error(new ResponseStatusException(
                        HttpStatus.BAD_REQUEST, "Invalid name"));
                }

                return profiles.updateIfAuthorized(
                    pair.getT1().getName(), name);
            })
            .thenReturn("redirect:/web/profile");
    }
}
~~~

Notable detail: in WebFlux, `exchange.getFormData()` cleanly reads `application/x-www-form-urlencoded` bodies without porting Spring MVC `@RequestParam` assumptions blindly. `CsrfWebFilter` validates the submitted token before the controller runs.

`ReactiveBrowserProfileService` must use non-blocking data access rather than running blocking JDBC on the event loop; user/tenant authorization remains in the service layer.

## 14. WebFlux M2M Controller by Client Identity

In the JWT Resource Server chain, WebFlux extracts the authenticated principal from `ServerWebExchange`:

~~~java
import java.util.Map;

import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.security.oauth2.server.resource.authentication.JwtAuthenticationToken;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.server.ResponseStatusException;
import org.springframework.web.server.ServerWebExchange;

import reactor.core.publisher.Mono;

@RestController
class ReactivePartnerJobApi {

    private final ReactivePartnerJobService jobs;

    ReactivePartnerJobApi(ReactivePartnerJobService jobs) {
        this.jobs = jobs;
    }

    record JobUpdate(String externalJobId, String state) {}

    @PostMapping("/integrations/jobs")
    Mono<ResponseEntity<Map<String, String>>> submit(
            ServerWebExchange exchange,
            @RequestBody Mono<JobUpdate> input) {

        return Mono.zip(exchange.getPrincipal(), input)
            .flatMap(pair -> {
                JwtAuthenticationToken authentication =
                    (JwtAuthenticationToken) pair.getT1();

                String clientId = authentication.getToken()
                    .getClaimAsString("client_id");

                if (clientId == null || clientId.isBlank()) {
                    return Mono.error(new ResponseStatusException(
                        HttpStatus.FORBIDDEN, "Missing client identity"));
                }

                JobUpdate update = pair.getT2();
                if (update.externalJobId() == null
                        || update.externalJobId().isBlank()) {
                    return Mono.error(new ResponseStatusException(
                        HttpStatus.BAD_REQUEST, "externalJobId is required"));
                }

                return jobs.applyIfAuthorized(
                        clientId,
                        update.externalJobId(),
                        update.state())
                    .map(receipt -> ResponseEntity
                        .status(HttpStatus.ACCEPTED)
                        .body(Map.of("receiptId", receipt)));
            });
    }
}
~~~

`ReactivePartnerJobService` is assumed to return `Mono<String>` while enforcing state validation, partner/job ownership, idempotency, and transactions. With opaque tokens, the principal type differs—never hardcode casts to `JwtAuthenticationToken`.

**Never trust a self-reported `clientId` in the JSON payload over verified Authorization Server claims.** `client_id` may have different names across issuers; build an explicit adapter if supporting multiple issuers.

## 15. Browser CORS, M2M, and Reverse Proxies

### 15.1. Does M2M Need CORS?

**No, if callers are services, CLIs, or native HTTP libraries.** CORS is enforced solely by browsers when JavaScript touches cross-origin resources. Server-to-server clients call APIs directly with Bearer headers without browser CORS.

However, if the platform also has an SPA calling a **browser session API** from another origin:

~~~text
SPA: https://spa.example.com
Browser API: https://platform.example.com/web/api/profile
~~~

then that browser API needs a CORS allowlist, preflight support, `credentials:"include"`, and aligned cookie attributes—**plus CSRF tokens** on POSTs because session cookies are ambient.

CORS settings must never cause M2M routes to start accepting session cookies as authentication.

### 15.2. Example Servlet CORS Only for Browser APIs (When Needed)

~~~java
import java.util.List;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.web.cors.CorsConfiguration;
import org.springframework.web.cors.UrlBasedCorsConfigurationSource;

@Configuration
class BrowserApiCorsConfig {

    @Bean
    UrlBasedCorsConfigurationSource corsConfigurationSource() {
        CorsConfiguration cfg = new CorsConfiguration();
        cfg.setAllowedOrigins(List.of("https://spa.example.com"));
        cfg.setAllowedMethods(List.of(
            "GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"));
        cfg.setAllowedHeaders(List.of(
            "Content-Type", "X-CSRF-TOKEN"));
        cfg.setAllowCredentials(true);
        cfg.setMaxAge(1800L);

        UrlBasedCorsConfigurationSource source =
            new UrlBasedCorsConfigurationSource();
        source.registerCorsConfiguration("/web/api/**", cfg);
        return source;
    }
}
~~~

To activate it, wire `.cors(Customizer.withDefaults())` into the **browser chain**, not necessarily the M2M chain. Preflight must run before session authentication. If SPA and API are cross-site, evaluate `SameSite=None; Secure` and **third-party cookie blocking**, not just CORS.

**Never** combine `Access-Control-Allow-Origin: *` with `Access-Control-Allow-Credentials: true`, and never reflect arbitrary `Origin`s; only controlled frontends should read responses or CSRF tokens.

### 15.3. Simpler with a Same-Origin SPA

If HTML/assets and `/web/api/**` share `https://platform.example.com` behind a reverse proxy, `fetch("/web/api/...")` usually **needs no CORS**, yet still requires CSRF tokens on session-cookie POSTs.

M2M `/integrations/**` still uses client-placed Bearer tokens. Sharing a public hostname does not eliminate the need to **separate routes, chains, and credentials**.

### 15.4. Reverse Proxies Must Preserve the Path Contract

~~~mermaid
flowchart LR
    B[Browser] --> P[HTTPS reverse proxy]
    M[M2M service] --> P
    P -->|/web/**, /login, /logout| W[Browser chain]
    P -->|/integrations/**| I[Bearer-only chain]
    P -->|/assets/**| S[Static assets]
~~~

When configuring Nginx or a gateway:

- Never rewrite `/integrations/jobs` into `/jobs` if Spring matchers/routes expect `/integrations/**`.
- Never inject `Authorization` from a session cookie onto M2M paths unless a gateway/BFF **explicitly secures the browser boundary**.
- Never strip M2M `Authorization` headers, and never write raw tokens to access logs.
- Trust `Forwarded`/`X-Forwarded-*` headers only from managed proxies; never accept spoofed hosts/schemes from the Internet.
- Block direct public access to internal backend ports so TLS/WAF/gateway policies cannot be bypassed.
- If upstream paths split across separate microservices, keep access token validation and authorization at the Resource Server or trusted gateway—never trust requests solely because they originate on an internal network.
- Consider **separate rate limits** for browser sessions vs. M2M clients, distinguishing users and partners in audits.

### 15.5. Simplified Nginx URL Routing Example

~~~nginx
# Routing illustration only; production requires proper TLS, timeouts, WAF,
# headers, logging policy, and upstream health checks.
server {
    listen 443 ssl;
    server_name platform.example.com;

    ssl_certificate     /etc/ssl/example/platform.crt;
    ssl_certificate_key /etc/ssl/example/platform.key;

    location /integrations/ {
        proxy_pass http://spring-platform:8080;
        proxy_set_header Host $host;
        proxy_set_header X-Forwarded-Proto $scheme;
        proxy_set_header X-Forwarded-Host $host;
    }

    location /web/ {
        proxy_pass http://spring-platform:8080;
        proxy_set_header Host $host;
        proxy_set_header X-Forwarded-Proto $scheme;
        proxy_set_header X-Forwarded-Host $host;
    }

    location /login {
        proxy_pass http://spring-platform:8080;
        proxy_set_header Host $host;
        proxy_set_header X-Forwarded-Proto $scheme;
    }

    location /logout {
        proxy_pass http://spring-platform:8080;
        proxy_set_header Host $host;
        proxy_set_header X-Forwarded-Proto $scheme;
    }
}
~~~

**This is not a complete proxy config.** `proxy_pass http://spring-platform:8080;` without a trailing URI suffix preserves public paths as illustrated. Writing `proxy_pass .../;` inside `location /integrations/` causes Nginx to **strip/replace the prefix**, breaking routes and matchers.

Any CORS preflight must reach the right browser security configuration without hitting a login redirect. Verify how the proxy forwards or strips `Cookie` and `Authorization` per route group.

## 16. Cookies, CSP, HSTS, and HTTP Firewall in a Hybrid System

### 16.1. Browser Session Cookies

Sample session cookie:

~~~http
Set-Cookie: JSESSIONID=opaque; Path=/; Secure; HttpOnly; SameSite=Lax
~~~

- `Secure` requires proper HTTPS between browsers and the edge.
- `HttpOnly` mitigates JS reading the session ID directly, yet browsers still attach it automatically.
- `SameSite=Lax/Strict` narrows cross-site cookie contexts **without replacing CSRF**.
- Keep `Domain` host-only by omitting it when only one host needs the cookie; never broaden it across all subdomains as a quick fix.
- `Path` should align with public URLs, though it is not a strong authorization boundary between apps on the same host.

In a Spring Boot Servlet app issuing cookies via the Servlet container, configure e.g.:

~~~yaml
server:
  servlet:
    session:
      cookie:
        secure: true
        http-only: true
        same-site: lax
~~~

If using Spring Session, a custom serializer, or WebFlux `WebSession`, configure **the layer that actually issues the cookie** and inspect `Set-Cookie` behind the proxy.

### 16.2. HSTS, HTTPS, and TLS for Both Browsers and M2M

- Public browser hosts should serve HTTPS and emit `Strict-Transport-Security` per policy; use `includeSubDomains`/preload only when all subdomains in scope are HTTPS-ready.
- M2M clients must **verify server certificates**. HSTS is a browser policy—never assume M2M HTTP libraries honor HSTS.
- Transmitting client credentials or Bearer tokens over plain HTTP invites eavesdropping; always enforce TLS.
- For sensitive partners, consider **mTLS, DPoP, or sender-constrained tokens** supported by your Authorization Server; never claim plain Bearer tokens resist replay.
- Reverse proxies terminating TLS must forward accurate scheme/host headers and keep secrets out of logs.

### 16.3. CSP and XSS Belong on the Browser Side

Whether browser HTML is rendered by Spring/Thymeleaf or served by Nginx, CSP must appear on **that HTML response**.

~~~http
Content-Security-Policy: default-src 'self'; script-src 'self'; object-src 'none'; base-uri 'self'; frame-ancestors 'none'
~~~

This is a **baseline**; production CSP must match actual frontend assets and use nonces/hashes/Trusted Types where appropriate. CSP does not replace escaping/sanitization, session/CSRF protections, or resource authorization.

If a cross-origin SPA calls a browser API, SPA CSP needs `connect-src` for that API origin while the API enforces CORS. CSP on M2M JSON responses **never protects browser HTML**.

### 16.4. Security Headers on M2M APIs

JSON APIs that do not render HTML still have response responsibilities:

- `Cache-Control: no-store` or an appropriate private policy for sensitive data;
- Accurate `Content-Type: application/json` and `X-Content-Type-Options: nosniff` where appropriate;
- `WWW-Authenticate: Bearer ...` on authentication/scope failures per RFC 6750;
- Minimal error payloads that never echo JWTs or opaque tokens;
- Never returning HTML login redirects to workers;
- Never letting proxies/CDNs cache private responses and leak data across partners.

Never treat CSP or `X-Frame-Options` on JSON responses as substitutes for JWT validation, issuer/audience/scope checks, or object-level authorization.

### 16.5. HTTP Firewall and Chain Matching

The HTTP firewall rejects anomalous requests/paths before matchers evaluate them. Proxy path rewrites, encoded slashes, semicolons, duplicate slashes, or forwarded hosts can shift which chain or endpoint handles a request.

**Never relax `StrictHttpFirewall` globally** to patch malformed client URLs. Standardize the URL contract, validate allowed paths/methods, and add boundary regression tests.

## 17. Error Contracts and Observability for Both Groups

| Scenario | Browser chain | M2M chain |
|---|---|---|
| Unauthenticated | Redirect `/login` for HTML; `401` for configured browser APIs | `401 Unauthorized` Bearer |
| Authenticated, lacking permission | `403` or UI error | `403 Forbidden` |
| Missing/wrong CSRF on POST | Typically `403`, zero side effects | CSRF skipped only on proven bearer-only chain |
| Wrong JWT issuer/audience/expiry | JWT not used for browser auth in this example | `401` |
| Valid scope, wrong partner/job | Enforce user permissions on browser endpoints | `403`/`404` per resource authorization |
| CORS preflight | Handled before auth if SPA is cross-origin | Unneeded unless M2M routes also serve browsers |
| Logout | POST with CSRF clearing browser session | No browser logout for M2M; rotate/revoke tokens/secrets per OAuth |
| Log contents | Masked user/session metadata | Client ID/partner/correlation ID; never log Bearer |

**Never** write raw `Cookie`, `Set-Cookie`, `Authorization`, `X-CSRF-TOKEN`, access tokens, refresh tokens, or client secrets into logs, traces, or support tickets. Log safe metadata instead: selected chain, method/path, principal type (`HUMAN`/`MACHINE`), auth outcome, scope failure, and correlation ID.

## 18. Test Matrix: Proving Both Security Paths Stay Isolated

### 18.1. Minimum Per-Endpoint Test Cases

| ID | Request path | Credentials and tokens | Expected outcome |
|---|---|---|---|
| **HY-01** | `GET /login` | Unauthenticated | Login HTML contains CSRF token |
| **HY-02** | `POST /login` | Valid credentials + valid CSRF token | Login succeeds per policy |
| **HY-03** | `POST /login` | Valid credentials, missing/wrong CSRF | Rejected; no authenticated session created |
| **HY-04** | `GET /web/profile` | Valid browser session | Renders user page, no data modified |
| **HY-05** | `POST /web/profile` | Browser session + valid CSRF | Passes CSRF; updates if authorized |
| **HY-06** | `POST /web/profile` | Browser session, missing CSRF | `403`, **zero side effects** |
| **HY-07** | `POST /web/profile` | Browser session + wrong CSRF | `403`, zero side effects |
| **HY-08** | `POST /logout` | Browser session + valid CSRF | Logs out; old session no longer authenticated |
| **HY-09** | `POST /logout` | Browser session, missing CSRF | Rejected; stays logged in |
| **HY-10** | `POST /integrations/jobs` | Valid Bearer JWT + write scope | Passes Resource Server; processed per partner |
| **HY-11** | `POST /integrations/jobs` | No Bearer | `401`, no job created |
| **HY-12** | `POST /integrations/jobs` | **Valid browser session cookie only** | **`401`/unauthenticated**, no job created |
| **HY-13** | `POST /integrations/jobs` | Valid Bearer **and** any browser cookie | Permissions follow Bearer client; cookie never escalates |
| **HY-14** | `POST /integrations/jobs` | JWT with wrong signature/issuer/audience/expiry | `401`, zero side effects |
| **HY-15** | `POST /integrations/jobs` | Valid JWT missing `jobs:write` | `403`, no job created |
| **HY-16** | `POST /integrations/jobs` | Valid-scope JWT, client does not own job | `403`/`404` per policy, zero side effects |
| **HY-17** | `POST /web/profile` | M2M Bearer token only, **no browser session** | Not treated as logged-in browser user |
| **HY-18** | `GET /integrations/jobs/{id}` | Bearer with read scope, matching partner | Returns permitted data |
| **HY-19** | `GET /integrations/jobs/{id}` | Partner A Bearer targeting Partner B resource | Rejected; no data leaked |
| **HY-20** | Undeclared route | Misrouted cookie or Bearer | Never publicly exposed or routed to wrong chain |
| **HY-21** | `OPTIONS /web/api/**` (if cross-origin SPA) | Cookieless preflight | Handled per CORS allowlist before auth |
| **HY-22** | `OPTIONS /integrations/**` from browser | No CORS if non-browser contract | Never confuse CORS with authentication |
| **HY-23** | M2M call after rotation | Fresh vs. expired old token | Old token rejected; new token works per policy |
| **HY-24** | Stale browser form across logout/re-login | Old CSRF token + changed session | Safely rejected; no data written |
| **HY-25** | M2M POST retry with same idempotency key | Valid Bearer, duplicate event | Handled per idempotency design; no duplicate writes |
| **HY-26** | API behind reverse proxy | Standard public paths/headers | Matches right chain; auth/CSRF policies intact |

**HY-12 and HY-17 are the decisive boundary tests.** They guarantee browser sessions cannot exercise machine privileges and machine tokens cannot masquerade as logged-in browser users.

### 18.2. Negative Tests Must Assert Zero Side Effects

For rejected requests, never stop at asserting `401`/`403`:

~~~text
Before: partnerJobs.count("partner-42") = 12
Send POST /integrations/jobs with browser cookie, no Bearer
HTTP: 401 per M2M chain
After: partnerJobs.count("partner-42") = 12
Event: no JobSubmitted emitted
Audit success: none
~~~

For browsers:

~~~text
Before: profile(Alice).displayName = "Alice"
Send POST /web/profile under Alice's session, missing _csrf
HTTP: 403 per browser CSRF policy
After: profile(Alice).displayName = "Alice"
Event: no ProfileChanged emitted
~~~

Use isolated test fixtures per test and verify database/event stores afterward; a filter must never let a controller write data before failing.

## 19. MockMvc: Testing Two Chains in Servlet

### 19.1. Positive M2M POST Using the `jwt()` Test Helper

`spring-security-test` lets you inject a mock authenticated JWT principal in `MockMvc`. The example below assumes `PartnerJobService` is backed by a test/fake stub accepting the job and returning a receipt, and `/integrations/jobs` returns `202 Accepted`.

~~~java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.http.MediaType;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.test.web.servlet.MockMvc;

import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.jwt;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

@SpringBootTest
@AutoConfigureMockMvc
class HybridMachineServletTests {

    @Autowired MockMvc mvc;

    @Test
    void machineBearerWithScopeCanPostWithoutCsrfToken()
            throws Exception {

        mvc.perform(post("/integrations/jobs")
                .with(jwt()
                    .jwt(j -> j
                        .subject("partner-worker")
                        .claim("client_id", "partner-worker-42"))
                    .authorities(new SimpleGrantedAuthority(
                        "SCOPE_jobs:write")))
                .contentType(MediaType.APPLICATION_JSON)
                .content("{\"externalJobId\":\"42\","
                    + "\"state\":\"DONE\"}"))
            .andExpect(status().isAccepted());
    }

    @Test
    void missingBearerIsUnauthorized() throws Exception {
        mvc.perform(post("/integrations/jobs")
                .contentType(MediaType.APPLICATION_JSON)
                .content("{\"externalJobId\":\"42\","
                    + "\"state\":\"DONE\"}"))
            .andExpect(status().isUnauthorized());
    }

    @Test
    void bearerWithoutWriteScopeIsForbidden() throws Exception {
        mvc.perform(post("/integrations/jobs")
                .with(jwt()
                    .jwt(j -> j
                        .subject("partner-worker")
                        .claim("client_id", "partner-worker-42"))
                    .authorities(new SimpleGrantedAuthority(
                        "SCOPE_jobs:read")))
                .contentType(MediaType.APPLICATION_JSON)
                .content("{\"externalJobId\":\"42\","
                    + "\"state\":\"DONE\"}"))
            .andExpect(status().isForbidden());
    }
}
~~~

**Important limitation:** `with(jwt())` injects a mock JWT principal and authorities in tests; it **does not run cryptographic verification** of a real access token against JWKs, issuer, audience, or expiry. Thus, this proves scope rules and CSRF exemption on the route, **not that your JWT decoder is configured securely**.

### 19.2. Cookie-Only Calls to M2M Must Be Rejected

Simple test with a fake cookie:

~~~java
import jakarta.servlet.http.Cookie;

@Test
void randomSessionCookieDoesNotAuthenticateMachineApi()
        throws Exception {

    mvc.perform(post("/integrations/jobs")
            .cookie(new Cookie("JSESSIONID", "not-a-real-session"))
            .contentType(MediaType.APPLICATION_JSON)
            .content("{\"externalJobId\":\"42\","
                + "\"state\":\"DONE\"}"))
        .andExpect(status().isUnauthorized());
}
~~~

Place this inside a test class wired with `MockMvc mvc`. It proves a **fake** cookie does not authenticate the route, yet the stronger test uses a **real logged-in browser session**.

You can populate an `HttpSession` with a browser `SecurityContext` to verify the stateless policy:

~~~java
import java.util.List;
import org.springframework.mock.web.MockHttpSession;
import org.springframework.security.authentication.UsernamePasswordAuthenticationToken;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.security.core.context.SecurityContext;
import org.springframework.security.core.context.SecurityContextHolder;
import org.springframework.security.web.context.HttpSessionSecurityContextRepository;

@Test
void machineChainIgnoresBrowserSessionAuthentication()
        throws Exception {

    SecurityContext browserContext =
        SecurityContextHolder.createEmptyContext();

    browserContext.setAuthentication(
        new UsernamePasswordAuthenticationToken(
            "alice",
            null,
            List.of(new SimpleGrantedAuthority("ROLE_USER"))
        ));

    MockHttpSession loggedInBrowserSession = new MockHttpSession();
    loggedInBrowserSession.setAttribute(
        HttpSessionSecurityContextRepository.SPRING_SECURITY_CONTEXT_KEY,
        browserContext);

    mvc.perform(post("/integrations/jobs")
            .session(loggedInBrowserSession)
            .contentType(MediaType.APPLICATION_JSON)
            .content("{\"externalJobId\":\"42\","
                + "\"state\":\"DONE\"}"))
        .andExpect(status().isUnauthorized());
}
~~~

This simulates a **valid `SecurityContext`**, rather than full browser login/password E2E. It is meaningful only when the M2M `SecurityFilterChain` is active in `MockMvc` with `SessionCreationPolicy.STATELESS`.

**Required integration layer:** Perform a **real** browser login via `POST /login` using a test user fixture, capture the server-issued session cookie, and call `/integrations/jobs` with only that cookie and no Bearer header. Confirm rejection and verify business data remains untouched.

### 19.3. Browser POSTs Missing/Wrong CSRF Must Still Be Rejected

~~~java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;

import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.csrf;
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.user;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.redirectedUrl;

@SpringBootTest
@AutoConfigureMockMvc
class HybridBrowserServletTests {

    @Autowired org.springframework.test.web.servlet.MockMvc mvc;

    @Test
    void browserPostWithCorrectCsrfGoesThrough() throws Exception {
        mvc.perform(post("/web/profile")
                .with(user("alice"))
                .with(csrf())
                .param("displayName", "Alice New"))
            .andExpect(status().is3xxRedirection())
            .andExpect(redirectedUrl("/web/profile"));
    }

    @Test
    void browserPostWithoutCsrfIsRejected() throws Exception {
        mvc.perform(post("/web/profile")
                .with(user("alice"))
                .param("displayName", "Must Not Save"))
            .andExpect(status().isForbidden());
    }

    @Test
    void browserPostWithWrongCsrfIsRejected() throws Exception {
        mvc.perform(post("/web/profile")
                .with(user("alice"))
                .with(csrf().useInvalidToken())
                .param("displayName", "Must Not Save"))
            .andExpect(status().isForbidden());
    }
}
~~~

`with(user("alice"))` supplies a mock user to separate CSRF checks from unauthenticated errors. `with(csrf())` does not prove HTML templates render tokens properly or browsers store cookies. Add full round-trip tests that GET the login/profile form, extract the real HTML token, and POST within the same session.

### 19.4. Testing That Bearer Does Not Authenticate the Browser Chain

On `/web/profile`, a request carrying **only an M2M Bearer token** and no browser user session must **never be treated as a logged-in browser user**:

~~~text
POST /web/profile
Authorization: Bearer <machine-token>
Content-Type: application/x-www-form-urlencoded

displayName=Changed&_csrf=some-token

Expected:
  - Does not update profile under machine privileges as a human user;
  - Redirects to login or returns 403 per browser chain;
  - Never creates or upgrades a browser session from a machine token.
~~~

In real tests, pass only the Bearer header—**never add `with(user())`**, which would inject a principal and invalidate the negative test.

### 19.5. Testing Real Signed JWTs to Cover the Decoder

Alongside `with(jwt())`, include HTTP integration tests covering:

- JWTs signed by a **test issuer/JWKS** matching trusted configuration;
- Valid/invalid `iss`, valid/invalid `aud`, active/expired `exp`, sufficient/missing `scope`;
- Resource Server receiving a **real `Authorization: Bearer ...` header**;
- Tampered or bad-signature tokens returning `401`;
- Tokens from another issuer rejected even if validly signed by another test key;
- Tokens from the right issuer yet wrong audience rejected;
- Valid tokens lacking scope or partner ownership returning `403` (or matching policy).

You can use a test Authorization Server, a test token signer, or a stub `JwtDecoder` to exercise filter/response paths. **Stub decoders do not prove real signature verification**; choose the test layer matching your verification goal.

## 20. Reactive WebTestClient: Separating M2M and Browser Chains

### 20.1. M2M Requests with `mockJwt()`

~~~java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.context.ApplicationContext;
import org.springframework.http.MediaType;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.test.web.reactive.server.WebTestClient;

import static org.springframework.security.test.web.reactive.server.SecurityMockServerConfigurers.mockJwt;
import static org.springframework.security.test.web.reactive.server.SecurityMockServerConfigurers.springSecurity;

@SpringBootTest
class HybridReactiveMachineTests {

    @Autowired ApplicationContext context;

    WebTestClient client() {
        return WebTestClient.bindToApplicationContext(context)
            .apply(springSecurity())
            .build();
    }

    @Test
    void machineCanSubmitWithWriteScope() {
        client().mutateWith(mockJwt()
                .jwt(jwt -> jwt
                    .subject("partner-worker")
                    .claim("client_id", "partner-worker-42"))
                .authorities(new SimpleGrantedAuthority(
                    "SCOPE_jobs:write")))
            .post().uri("/integrations/jobs")
            .contentType(MediaType.APPLICATION_JSON)
            .bodyValue("{\"externalJobId\":\"42\","
                + "\"state\":\"DONE\"}")
            .exchange()
            .expectStatus().isAccepted();
    }

    @Test
    void noBearerFails() {
        client()
            .post().uri("/integrations/jobs")
            .contentType(MediaType.APPLICATION_JSON)
            .bodyValue("{\"externalJobId\":\"42\","
                + "\"state\":\"DONE\"}")
            .exchange()
            .expectStatus().isUnauthorized();
    }

    @Test
    void wrongScopeFails() {
        client().mutateWith(mockJwt()
                .jwt(jwt -> jwt
                    .subject("partner-worker")
                    .claim("client_id", "partner-worker-42"))
                .authorities(new SimpleGrantedAuthority(
                    "SCOPE_jobs:read")))
            .post().uri("/integrations/jobs")
            .contentType(MediaType.APPLICATION_JSON)
            .bodyValue("{\"externalJobId\":\"42\","
                + "\"state\":\"DONE\"}")
            .exchange()
            .expectStatus().isForbidden();
    }
}
~~~

This example assumes the reactive M2M controller `/integrations/jobs` returns `202 Accepted` with a fake/test service. `mockJwt()` does not verify production `ReactiveJwtDecoder`, audience, or issuer wiring.

### 20.2. Browser WebSession POST Must Retain CSRF

~~~java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.context.ApplicationContext;
import org.springframework.test.web.reactive.server.WebTestClient;
import org.springframework.web.reactive.function.BodyInserters;

import static org.springframework.security.test.web.reactive.server.SecurityMockServerConfigurers.csrf;
import static org.springframework.security.test.web.reactive.server.SecurityMockServerConfigurers.mockUser;
import static org.springframework.security.test.web.reactive.server.SecurityMockServerConfigurers.springSecurity;

@SpringBootTest
class HybridReactiveBrowserTests {

    @Autowired ApplicationContext context;

    WebTestClient client() {
        return WebTestClient.bindToApplicationContext(context)
            .apply(springSecurity())
            .build();
    }

    @Test
    void browserFormWithTokenCanRedirect() {
        client().mutateWith(mockUser("alice"))
            .mutateWith(csrf())
            .post().uri("/web/profile")
            .body(BodyInserters
                .fromFormData("displayName", "Alice New"))
            .exchange()
            .expectStatus().is3xxRedirection();
    }

    @Test
    void browserFormWithoutTokenIsRejected() {
        client().mutateWith(mockUser("alice"))
            .post().uri("/web/profile")
            .body(BodyInserters
                .fromFormData("displayName", "Must Not Save"))
            .exchange()
            .expectStatus().isForbidden();
    }
}
~~~

To test a **real** browser `WebSession`, GET the login page to obtain token and cookie, POST login with that cookie and token, and then POST `/web/profile`. Using only `mockUser()` never tests session fixation, login/logout, or cookie policies.

### 20.3. Reactive Cookie-Only M2M Boundary

A realistic integration test:

~~~text
1. Client A: GET /login -> Cookie SESSION=A and CSRF token
2. Client A: POST /login -> authenticates browser session A'
3. Client A: GET /web/profile -> confirm authenticated
4. Client A: POST /integrations/jobs with Cookie: SESSION=A' only,
   no Authorization header
   -> 401, no job created
5. Client B: POST /integrations/jobs with valid Bearer JWT,
   no cookie -> 202 per partner permissions
6. Client B: POST with wrong-audience JWT -> 401
7. Client B: POST with valid JWT lacking scope -> 403
~~~

`WebTestClient` bound to the context is an HTTP test client, **not a browser**; preserve cookies across requests explicitly. To test `SameSite`, browser auto-sending, or CORS, use real browser automation against a public HTTPS origin.

## 21. End-to-End Integration on Public Endpoints

### 21.1. Simultaneous Dual-Client Test Run

In an authorized test environment (fixture data, test accounts):

**Browser branch**

1. Open `GET /login` and verify the HTML form contains a real CSRF token.
2. Log in with a test user, follow redirects, and inspect `Secure; HttpOnly; SameSite` on the session cookie.
3. GET `/web/profile` with the active session and collect the post-login form CSRF token.
4. POST an update with the token; confirm PRG and updated data.
5. POST missing/wrong tokens under the same session; confirm `403` and unchanged data.
6. POST valid logout; confirm subsequent requests are no longer authenticated.
7. Submit an old form from another tab; confirm the server rejects invalidated tokens/sessions.

**M2M branch**

1. Test worker obtains an access token from the test Authorization Server via `client_credentials`.
2. Call `POST /integrations/jobs` with a **real Bearer header** and no cookies.
3. Verify issuer/audience/scope/partner identity and expected contract response.
4. Test missing Bearer, tampered JWT, expired JWT, wrong audience, and insufficient scope.
5. Test with **only a real browser session cookie**; M2M must not authenticate.
6. Test valid Bearer paired with an unrelated browser cookie; permissions must come from the machine token without cookie escalation.
7. Assert database/events remain unchanged on rejected calls.
8. Exercise key rotation and client-credential rotation in test environments per provider policy.

**Proxy / infrastructure branch**

1. Send traffic through the **public HTTPS URL**, not solely localhost upstream.
2. Confirm `/web/**` and `/integrations/**` forward cleanly without path distortion.
3. Confirm login redirects never fire on M2M `401` responses.
4. Inspect `WWW-Authenticate`, `Cache-Control`, and error payloads.
5. Confirm logs and proxies never store raw `Authorization`, `Cookie`, `Set-Cookie`, or CSRF tokens.
6. Across multiple scaled nodes, verify browser sessions stay consistent and M2M JWT/JWKS validation handles rotation uniformly.

### 21.2. Two States That Must Never Cross

~~~text
Browser logged in as Alice:
  GET /web/profile + cookie => matches browser chain
  POST /integrations/jobs + cookie only => MUST NOT authenticate

Partner worker holding Bearer:
  POST /integrations/jobs + Bearer => matches M2M chain
  POST /web/profile + Bearer only => MUST NOT become user Alice
~~~

**This is the single highest-value verification** whenever two authentication systems coexist in one application.

### 21.3. Avoid Mis-Simulating Browser Behavior

- `curl` can manually send cookies even when `SameSite` would block them in browsers; great for testing **server chains**, not browser policy.
- `MockMvc` `with(user())` and `WebTestClient` `mockUser()` never verify real form login or session cookies.
- `with(jwt())`/`mockJwt()` never verify real cryptographic JWT signatures or audience validators.
- Browser automation alone cannot prove cryptographic validation if it only passes valid provider tokens; pair it with HTTP integration/test-issuer signing tests.
- A `401`/`403` status alone is not enough—assert **zero side effects** and **zero cross-partner/cross-user data leaks**.

## 22. Tricky Production Scenarios

### 22.1. Leaked M2M Token Without CSRF

A Bearer token can be replayed by whoever holds it until it expires unless sender-constrained. If leaked in logs, CI output, or chat, an attacker calls the Resource API **directly** without needing browser CSRF.

Defenses:

- Short access token TTLs, least-privilege scopes/audience;
- Client secret rotation, secret managers, zero token logging;
- Rate limiting, anomaly detection, and partner-level quotas;
- Token revocation/introspection where applicable;
- Sender-constrained tokens (mTLS/DPoP) supported end-to-end by issuer and resource server for high-sensitivity workloads.

Never "add a CSRF token" to an M2M API and treat that as fixing token theft; address credential protection at the root.

### 22.2. Authentication Fallback Introduced by an SSO Gateway

Suppose a gateway sits in front of Spring and does:

~~~text
Browser sends SESSION cookie -> Gateway authenticates user
-> Gateway injects Authorization: Bearer <internal-token>
-> Spring /integrations/** receives Bearer
~~~

Spring sees only a Bearer header, yet the **browser→gateway edge still uses an ambient cookie**. If the gateway lets browser POSTs reach integration paths and upgrades cookies into internal Bearer tokens, exempting CSRF on the Resource Server is **not enough**.

Enforce CSRF or isolate/block routes at the browser-facing gateway/BFF. If M2M routes are not meant for browsers, **never allow the gateway to translate browser sessions into M2M credentials**.

### 22.3. Multi-Node Browser Sessions vs. Stateless M2M

~~~mermaid
flowchart LR
    B[Browser cookie] --> L[Load Balancer]
    M[M2M Bearer] --> L
    L --> A[Spring node A]
    L --> C[Spring node B]
    A --> STORE[(Shared session store)]
    C --> STORE
    A --> AS[Trusted JWKS/introspection]
    C --> AS
~~~

The browser chain needs a consistent session store or session affinity: if the CSRF token and `SecurityContext` live on node A while a POST hits node B without finding the session, users get random `403`s or login redirects.

The stateless M2M chain needs no browser session store for authentication, yet requires reliable decoders, JWKS caches/introspection, and consistent key rotation across nodes. Never work around session issues with `csrf.disable()`.

### 22.4. Session Cookie Scope on a Shared Public Host

When browser and M2M routes share `platform.example.com`, browsers may **automatically send cookies** to `/integrations/**` if `Path=/`. This **does not create CSRF** as long as the M2M chain **strictly ignores cookies and authenticates only Bearer tokens**.

Even so, the cookie still travels on HTTP requests and could leak into misconfigured proxy logs. You may consider `Path=/web` if all browser login/logout/auth flows fit cleanly—bearing in mind **`Path` is not an authorization boundary** and can break `/login` or `/logout`. Never rely on `Path` alone without running cookie-only fallback tests.

### 22.5. A New Route Changes the Threat Model

Suppose a team adds:

~~~text
POST /integrations/oauth/refresh
Cookie: REFRESH_TOKEN=...
~~~

inside the CSRF-exempt `/integrations/**` region. That is a **major architectural change**: the new endpoint accepts an ambient cookie credential and violates the bearer-only premise.

Required actions:

1. Move the route into a dedicated browser/session chain with CSRF protection, or
2. Design explicit Origin/CSRF/refresh-token protections on a separate matcher;
3. Test the full login/refresh lifecycle, cookie scope, `SameSite`, and Origin/Fetch Metadata if used;
4. Update threat models for every security chain.

Never inherit `csrf.disable()` merely because a new endpoint starts with `/integrations`.

## 23. Troubleshooting Hybrid Browser + M2M Systems

| Symptom | Likely cause | How to investigate |
|---|---|---|
| M2M receives `302 Location: /login` | Request hit browser chain instead of Resource Server chain | Check `@Order`, `securityMatcher`, and proxy path rewrites |
| Browser POST `/web/profile` succeeds without CSRF | CSRF disabled globally or request matched M2M chain | Inspect matchers/CSRF config and check zero side effects |
| M2M call with only browser cookie updates a job | Session auth fallback or gateway translating cookie to Bearer | Audit all auth sources and chains; run valid cookie-only test |
| M2M without Bearer returns `403` instead of `401` | Wrong entry point, wrong chain, or blocked by another layer | Check filter chain, exception type, and Bearer `WWW-Authenticate` |
| Valid Bearer returns `401` | Mismatched JWT issuer/audience/signature/expiry/JWK or malformed token | Inspect decoder/validator safely without logging raw tokens |
| Valid Bearer returns `403` | Missing `SCOPE_jobs:write` or client lacks job ownership | Check authority mapping and clientId/partner ownership |
| Validly signed JWT for another API is accepted | Missing `aud` check | Add audience validator and wrong-audience tests |
| Browser loops back to login after signing in | Session cookie not saved/sent or `SecurityContext` not persisted | Inspect DevTools `Cookie`/`Set-Cookie`, `Secure`/`SameSite`/`Path`, session store |
| First browser POST after login gets `403` | Pre-login CSRF token invalidated or wrong form/header value | Fetch fresh form/token in active session; check XOR masking |
| Browser `GET /logout` logs out immediately | Logout customized to side-effecting GET | Switch to POST with CSRF or a confirmation page |
| Old form in another browser tab returns `403` | Another tab logged out/in or session expired | Prompt reload/re-login instead of disabling CSRF |
| M2M receives HTML login page instead of `401` JSON | Form login or default entry point handling M2M | Separate chains, disable `formLogin` on M2M, check path |
| CORS preflight `OPTIONS` returns `401` | Authentication runs before CORS or wrong route matched | Wire CORS before auth; preflights carry no Bearer token |
| CORS error despite `curl` M2M succeeding | Non-browser M2M clients ignore CORS | Configure CORS only if real browser JS clients call the route |
| JWT contains `jobs:write` scope, yet authority is missing | Issuer uses a different claim or converter mapping differs | Inspect `scope`/`scp` claims and `JwtAuthenticationConverter` |
| `client_credentials` token acts as human user Alice | Misconfigured principal/delegation mapping treating `clientId` as `userId` | Separate `MACHINE` vs. `HUMAN` actors and partner bindings |
| Proxy turns `401`/`403` into `200` HTML | SPA fallback or custom error-page rewrite | Never rewrite integration API errors to `index.html` |
| Tokens appear in access logs or traces | Gateway logs headers or client debug logging enabled | Redact `Authorization` and secrets; tighten log retention |
| Browser session cookie travels to `/integrations/**` | Cookie uses `Path=/` on shared host | Harmless if M2M chain ignores cookies; verify zero auth fallback |
| M2M POST executes twice on timeout retry | Missing idempotency or retry policy | Enforce idempotency keys, unique constraints, and transactions |
| Browser gets intermittent `403`s when scaling | Session/expected CSRF token not shared across nodes | Check shared session store/sticky sessions, TTL, and serializer |
| M2M JWT gets intermittent `401`s during key rotation | Stale JWKS cache or clock skew | Check issuer metadata, key rotation handling, clocks, and caches |
| HTTP Basic works unexpectedly on M2M | Chain left `httpBasic` enabled or gateway fallback exists | Disable Basic on bearer-only chain and test |
| `GET /integrations/health` is publicly exposed | Overly broad health/management route policy | Isolate actuator/health, network rules, and security matchers |
| M2M gets `404` behind proxy yet works upstream | Proxy strips `/integrations` prefix, causing chain mismatch | Compare public URI against backend-received URI |
| Web route accepts Bearer token as browser user login | Shared JWT filter attached to browser routes | Separate chains and test Bearer-only on browser routes |
| New cookie refresh endpoint skips CSRF | Matched by overly broad M2M matcher | Move route and re-evaluate ambient credentials |
| HSTS/CSP appears on API only, not HTML | HTML served by proxy/CDN outside Spring | Emit headers where browser HTML is actually served |
| Browser vulnerable to clickjacking | Missing `frame-ancestors`/framing headers on HTML | Add CSP/framing headers (never as a CSRF substitute) |

### 23.1. Per-Request Diagnostic Sequence

~~~text
Step 1: Identify HTTP method and post-proxy URL.
Step 2: Identify which SecurityFilterChain / SecurityWebFilterChain matched.
Step 3: Identify actual credentials sent:
    - Browser cookie?
    - Bearer header?
    - Both?
    - Neither?
Step 4: Identify the expected client:
    - Browser HUMAN -> session + CSRF
    - M2M MACHINE -> Bearer + scope/partner
Step 5: Verify authentication outcome:
    - Missing/invalid -> 401/redirect per contract
    - Valid yet lacking permission -> 403/404 per policy
Step 6: For unsafe browser requests, inspect CSRF token,
        repository, and session state.
Step 7: Confirm data and domain events suffered no unintended mutations.
Step 8: Inspect cookies/headers/proxy, then run two-chain regression tests.
~~~

**Never diagnose solely from an HTTP status code.** A `403` can come from CSRF, authorization, or a gateway rule. Inspect the exception class, matched chain, and secret-scrubbed metadata.

## 24. Secure Implementation Checklist

| Item | Acceptance criterion |
|---|---|
| **URL partitioning** | Browser and M2M use clean, auditable matchers |
| **Chain ordering** | Narrow M2M matcher at higher priority; browser fallback covers other URLs |
| **Browser auth** | Form/OIDC session authenticated with session fixation protection |
| **Browser CSRF** | Login, logout, and all unsafe browser requests validate tokens |
| **Browser cookies** | `Secure`, `HttpOnly`, `SameSite`, right host/path over HTTPS |
| **Browser GETs** | Zero side effects, including `GET /logout` |
| **M2M auth** | Bearer header only on integration chain; cookie-only rejected |
| **M2M statelessness** | Never use `HttpSession`/`WebSession` to restore Resource Server auth |
| **JWT trust** | Signature, issuer, audience, `exp`/`nbf`/JWK, and algorithms validated |
| **Opaque trust** | Trusted introspection enforcing active status, audience, and scopes |
| **Client identity** | Map `client_id`/`sub` per issuer contract; never impersonate human users |
| **Authorization** | Endpoint scopes plus partner/tenant/object-level permissions |
| **Client credentials** | Secret manager, rotation, never hardcoded or logged |
| **Token lifecycle** | Clear TTL, refresh/re-acquisition, key rotation, and revocation policies |
| **Retry/idempotency** | Bounded backoff and idempotency keys per M2M semantics |
| **CORS** | Enabled only when cross-origin browser JS exists; cookieless preflight |
| **CSP** | Emitted on real browser HTML; XSS/DOM sinks controlled |
| **HSTS/TLS** | Public HTTPS; M2M clients verify server certificates |
| **HTTP firewall** | Path/URL rules never relaxed arbitrarily |
| **Reverse proxy** | Preserves routes/methods/headers; blocks direct backend access |
| **Session store** | Multi-node consistent for browser sessions |
| **Response contracts** | Sensible browser redirects; M2M `401`/`403`/Bearer challenge |
| **Zero secret logs** | `Cookie`, `Authorization`, CSRF tokens, and secrets redacted |
| **Tests** | Browser CSRF + M2M token validation + two-way no-fallback checks |
| **Zero side effects** | Every `401`/`403` creates zero domain transactions/events |
| **Change review** | Adding auth methods, cookies, or routes triggers CSRF re-evaluation |

## 25. Guided Practice Exercises

### Exercise 1 — Drawing the Authentication Boundary

A platform exposes:

~~~text
GET  /login
POST /login
GET  /web/dashboard
POST /web/approve-order
POST /integrations/report
POST /integrations/token-refresh
~~~

`/integrations/report` accepts only worker Bearer access tokens, while `/integrations/token-refresh` relies on a browser refresh cookie.

**Question:** Can you configure `securityMatcher("/integrations/**").csrf(disable)`?

**Suggested answer:** No—applying that broadly is unsafe while the refresh endpoint accepts a browser cookie. Keep `/integrations/report` in the bearer-only zone, and move the cookie-based refresh endpoint to a zone enforcing anti-CSRF/Origin checks and token lifecycle protections. Never base security matchers purely on path prefixes.

### Exercise 2 — Can a Browser Cookie Call the M2M API?

A browser is logged in as Alice with a valid `JSESSIONID`. A script sends `POST /integrations/jobs` without a Bearer header, and the browser attaches the cookie automatically.

**Question:** What must happen?

**Suggested answer:** The integration chain must not authenticate Alice via the session cookie; the request must be rejected (typically `401`) with no job written. If it succeeds, the system has an authentication fallback or chain mismatch, invalidating any CSRF exemption.

### Exercise 3 — Validly Signed JWT with Wrong Audience

An access token issued by the Authorization Server for `inventory-api` carries `SCOPE_jobs:write` and a valid signature. A client sends it to `/integrations/jobs` on `platform-integration-api`.

**Suggested answer:** The Resource Server must reject it because `aud` lacks the target resource, typically returning `401`. Having a valid scope never overrides audience constraints. Add wrong-audience tests using a test issuer/decoder with a real validator.

### Exercise 4 — Browser POST Gets 403 After Login

A user logs in successfully, yet a form opened prior to login submits the old CSRF token and gets `403`.

**Suggested answer:** Inspect session/token lifecycle: authentication can rotate the session ID or invalidate pre-login CSRF tokens. Reload the form/token for the new session rather than disabling CSRF. Across multiple nodes, verify session store consistency.

### Exercise 5 — M2M Receives a 302 HTML Login Redirect

A worker calls `POST /integrations/jobs` with a valid Bearer token yet receives `302 /login`, even though local direct controller tests passed.

**Suggested answer:** Inspect public vs. upstream URLs, chain `@Order`, and `securityMatcher`; the request likely fell into the browser chain or a proxy rewrote the path. M2M endpoints need a Resource Server entry point, never form-login redirects.

### Exercise 6 — Partner Modifies Another Tenant's Job

Partner A holds a valid token with `jobs:write` and submits a job ID belonging to Partner B. The controller checks only the scope and saves.

**Suggested answer:** This is an **object-level authorization / tenant isolation** failure, not a CSRF or JWT signature issue. The service must bind `client identity → partner → job`, block the write, and have zero-side-effect tests.

### Exercise 7 — M2M Retries and Duplicate Transactions

A worker POSTs a job state, hits a read timeout, and retries. The server already processed the first request and inserts a duplicate record on the second.

**Suggested answer:** Implement idempotency keys, unique constraints, duplicate-event handling, and retry budgets. CSRF tokens do not solve idempotency.

### Exercise 8 — OAuth2 `client_credentials` in a Spring Service

Implement a worker service using `OAuth2AuthorizedClientManager` to fetch an access token from the provider and call `POST /integrations/jobs`.

**Acceptance criteria:** Client secret read from a secret manager/environment config, token placed solely in the Bearer header, HTTPS verified, tokens never logged, expiry/`401`/`403` policies handled, and provider/token responses tested.

## 26. Self-Assessment Questions

**Question 1.** Why shouldn't you disable CSRF application-wide simply because the system includes a Bearer-authenticated M2M API?

**Answer:** Browser routes still authenticate via ambient session cookies automatically attached by browsers. CSRF exemptions must be isolated strictly to **genuinely bearer-only** routes—never login, logout, form POSTs, or cookie-refresh endpoints.

**Question 2.** How do `SecurityFilterChain` and `SecurityWebFilterChain` differ?

**Answer:** They belong to different stacks: Servlet/Spring MVC uses `HttpSecurity` and `SecurityFilterChain`, whereas Reactive/WebFlux uses `ServerHttpSecurity` and `SecurityWebFilterChain`. Both match chains by matcher, yet their APIs, sessions, and filters differ.

**Question 3.** If two chains match the same request, does Spring Security combine them?

**Answer:** No. Spring Security selects the **first matching chain** in order. Hence `@Order` and `securityMatcher` must be designed carefully; an overly broad browser chain placed first can hijack M2M requests.

**Question 4.** Can a valid `JSESSIONID` cookie authenticate `/integrations/jobs`?

**Answer:** No, if the chain is genuinely bearer-only. Test that cookie-only requests create no authentication in the M2M chain; if cookies are accepted, either eliminate the fallback or protect the browser path with CSRF.

**Question 5.** A partner's JWT has a valid signature and `jobs:write` scope. Why must you still verify `aud`?

**Answer:** A valid signature only proves who signed the token; `aud` specifies which Resource API it was issued for. Without `aud` checks, tokens intended for another API can be replayed against yours.

**Question 6.** Who does the `client_credentials` grant represent?

**Answer:** It typically represents the **client/service itself** acting under client-level permissions, not an interactive browser user. Token claims should map to a machine client identity per issuer contract.

**Question 7.** Does every `Authorization` header make CSRF irrelevant?

**Answer:** No. Browsers can cache and auto-send HTTP Basic credentials, and gateways can convert cookies into Bearer headers. Evaluate who attaches the credential and every credential type the server accepts.

**Question 8.** A worker calls the API via `curl`, and browser CORS does not allowlist the worker's origin. Must the API change CORS?

**Answer:** No. `curl` and server-to-server HTTP clients are unaffected by browser CORS. M2M security relies on HTTPS, access tokens, scopes, and authorization, not `Origin` headers.

**Question 9.** Why aren't `with(jwt())` and `mockJwt()` sufficient to test JWT signature verification?

**Answer:** Those helpers inject mock authentication in tests without sending real tokens through the decoder, issuer metadata, or JWKS. Use HTTP integration with a test JWT signer or real decoder/validator tests to prove validation.

**Question 10.** If an API receives both a valid Bearer token and a browser cookie simultaneously, how should permissions be resolved?

**Answer:** On a bearer-only M2M route, permissions must derive strictly from the **Bearer client identity**; the cookie must never escalate privileges or override the principal. Test combined-credential requests to detect unintended precedence or fallbacks.

**Question 11.** Should access tokens or client secrets be logged when diagnosing `401` errors?

**Answer:** No. Log the matched chain, issuer/audience mismatch category, scope failure, request ID, and redacted outcome—never raw tokens or secrets.

**Question 12.** If browsers and M2M share one public hostname, must you split the app into two processes to be secure?

**Answer:** Not strictly required. Route/security-chain isolation with thorough boundary tests can secure a single deployment. Separate processes/hosts can add defense-in-depth and decoupling, yet do not automatically fix auth fallbacks, gateway translations, or broken authorization.

**Question 13.** A browser POST with a session cookie and no CSRF token gets `403`. Can session fixation protection replace CSRF?

**Answer:** No. Session fixation protection stops attackers from fixing a pre-login session ID; CSRF tokens verify unsafe requests carrying cookies. They complement rather than replace each other.

**Question 14.** An M2M partner already holds `SCOPE_jobs:write`; why can't it modify another tenant's job?

**Answer:** Scopes authorize an operation type, not cross-tenant access. The server must enforce client/partner/tenant ownership on every job.

**Question 15.** Is returning an HTML login redirect to an M2M caller missing a Bearer token reasonable?

**Answer:** No. M2M callers expect `401 Unauthorized` with a Bearer challenge per policy; an HTML redirect signals the request hit the wrong chain or entry point.

## Conclusion

A system **serving both browsers and machine-to-machine clients** cannot treat every request as a uniform "web request." **Browsers** attach ambient session cookies automatically when policy allows, meaning unsafe actions like login, profile updates, and logout require CSRF tokens alongside session fixation protection, `Secure/HttpOnly/SameSite` cookies, and user authorization. **M2M clients** explicitly attach `Authorization: Bearer` tokens from OAuth2 client credentials, requiring JWT/opaque validation, issuer/audience/expiry checks, scopes, client identity mapping, object-level authorization, secret rotation, and replay/abuse protections.

On **Spring Security Servlet**, use `SecurityFilterChain`/`HttpSecurity` to isolate `/integrations/**` from the browser fallback; on **Reactive/WebFlux**, use `SecurityWebFilterChain`/`ServerHttpSecurity` with `WebSession` and reactive CSRF/token equivalents. **Restrict CSRF exemptions strictly to M2M bearer-only chains after proving zero cookie/Basic/gateway fallbacks**; keep CSRF active on web chains.

CORS, CSP, HSTS, HTTP firewall, reverse proxies, and HTTPS complement the architecture: CORS governs cross-origin browser JS rather than blocking `curl`/workers; CSP and output encoding mitigate XSS on HTML; HSTS/TLS protect transport; and HTTP firewalls plus clean route matching keep requests on the intended chain.

**The strongest verification comes from boundary tests:** valid browser cookies **cannot call** M2M APIs without Bearer; M2M Bearer tokens **never establish** browser user sessions; browser requests with missing/wrong CSRF tokens **write no data**; and tokens with wrong issuer, audience, scope, or partner ownership are rejected with zero side effects. That is how the defense layers of **SPRING_SECURITY_HTTP_PROTECTION** integrate cohesively when serving multiple client classes at once.

## References

- [Spring Security — Multiple HttpSecurity Instances (Servlet)](https://docs.spring.io/spring-security/reference/servlet/configuration/java.html#_multiple_httpsecurity_instances): multiple security chains and request matchers.
- [Spring Security — OAuth2 Resource Server JWT (Servlet)](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/jwt.html): Bearer authentication, JWT decoders, claims, and scope authorities.
- [Spring Security — OAuth2 Resource Server Opaque Tokens (Servlet)](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/opaque-token.html): token introspection.
- [Spring Security — OAuth2 Resource Server JWT (Reactive)](https://docs.spring.io/spring-security/reference/reactive/oauth2/resource-server/jwt.html): Reactive JWT validation and authentication.
- [Spring Security — OAuth2 Resource Server Opaque Tokens (Reactive)](https://docs.spring.io/spring-security/reference/reactive/oauth2/resource-server/opaque-token.html): Reactive introspection.
- [Spring Security — Servlet CSRF Protection](https://docs.spring.io/spring-security/reference/servlet/exploits/csrf.html): CSRF tokens, form login/logout, and `HttpSession` repositories.
- [Spring Security — WebFlux CSRF Protection](https://docs.spring.io/spring-security/reference/reactive/exploits/csrf.html): `CsrfWebFilter` and `WebSession` tokens.
- [Spring Security — Servlet CORS Integration](https://docs.spring.io/spring-security/reference/servlet/integrations/cors.html): CORS before authentication.
- [Spring Security — Reactive CORS Integration](https://docs.spring.io/spring-security/reference/reactive/integrations/cors.html): WebFlux CORS.
- [Spring Security — Servlet HTTP Security Response Headers](https://docs.spring.io/spring-security/reference/servlet/exploits/headers.html): CSP, HSTS, and browser headers.
- [Spring Security — OAuth2 Client Core](https://docs.spring.io/spring-security/reference/servlet/oauth2/client/core.html): `OAuth2AuthorizedClientManager` and client credentials.
- [RFC 6749 — OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): `client_credentials` grant.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): `Authorization: Bearer`, errors, and token security.
- [RFC 8725 — JWT Best Current Practices](https://www.rfc-editor.org/rfc/rfc8725): JWT validation, audience, and algorithm confusion.
- [OWASP — Cross-Site Request Forgery Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Cross-Site_Request_Forgery_Prevention_Cheat_Sheet.html): threat models, synchronizer tokens, `SameSite`, and defense in depth.
- [OWASP — REST Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/REST_Security_Cheat_Sheet.html): Bearer, JWT, access control, and safe API operations.
