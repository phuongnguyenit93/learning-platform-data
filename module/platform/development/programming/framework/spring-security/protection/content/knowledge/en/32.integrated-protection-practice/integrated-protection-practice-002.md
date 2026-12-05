# Designing CSRF for an SPA with Login and Logout Flows

> **Chapter:** Integrated Practice  
> **Module:** `SPRING_SECURITY_HTTP_PROTECTION` — practicing HTTP/browser defense in Spring Security: CSRF, CORS, headers, CSP, HSTS, HTTP firewall, and sessions for both Servlet and Reactive.  
> **Focus:** An SPA sends asynchronous requests via JavaScript while **still using session cookies** for authentication. You need to protect **POST login, business mutations, and POST logout**, and re-fetch the CSRF token at the exact moments when the session/authentication changes.

## 1. Problem Statement and Expected Outcomes

You are designing a profile management application consisting of:

- A JavaScript SPA frontend at `https://portal.example.test`.
- A Spring Boot backend exposing `GET /csrf` for the frontend to fetch tokens.
- `POST /login` to verify username/password and establish an authenticated session.
- `GET /api/session` to confirm the user is signed in.
- `GET /api/profile` returning private data.
- `PATCH /api/profile` to update user information.
- `POST /api/orders` to create orders.
- `POST /logout` to invalidate the session.
- Static assets `/assets/**`, the SPA entry page `/`, and health probes classified separately.

The application uses the `JSESSIONID` cookie (Servlet) or its Reactive session cookie equivalent; JavaScript does **not** hold the session ID as a Bearer token. The browser automatically sends cookies according to host/path/SameSite/credentials policies.

**Protection requirement:** No unsafe request using a session cookie may alter state without a valid CSRF token. Login and logout are also unsafe requests. Old tokens must not be reused by the frontend after authentication success or logout; the application must enforce session, CSRF, authorization, and ownership checks together.

### 1.1. Learning Objectives

After this lesson, the learner should be able to:

1. Explain **why an SPA is still vulnerable to CSRF** when authentication relies on cookies, even for JSON APIs.
2. Distinguish between session cookies, CSRF tokens, `SameSite`, `Origin`, CORS, and bearer headers.
3. Map the flow **bootstrap → fetch CSRF → login → fetch new CSRF → operate → logout → fetch new CSRF**.
4. Build a `GET /csrf` contract backed by a session-based synchronizer token protected with `no-store`.
5. Configure Spring Security **Servlet/MVC** with default CSRF, SPA-friendly `formLogin` status handlers, `logout`, and session fixation protection.
6. Write frontend `fetch` calls with proper `credentials`/`X-CSRF-TOKEN`, keeping tokens out of URLs and logs.
7. Understand `CookieCsrfTokenRepository`/`XSRF-TOKEN`, `X-XSRF-TOKEN`, deferred tokens, and XOR/BREACH handling in Spring Security 6/7.
8. Identify **Reactive WebFlux** differences: `ServerHttpSecurity`, `CsrfWebFilter`, `WebSession`, and matching repositories.
9. Configure credentialed CORS accurately when the SPA and API are cross-origin; distinguish *same-site* from *same-origin*.
10. Test login CSRF, logout CSRF, token mismatch, session expiry, cookie rotation, proxy/CDN behavior, and positive/negative authorization.
11. Write a regression matrix, an operations checklist, and troubleshoot 403 errors **without disabling CSRF**.

**Guiding conclusion:** "SPA" does not mean "stateless API" where CSRF can be turned off. The deciding question is **whether the browser automatically attaches credentials**.

## 2. Choose the Authentication Model Before Choosing CSRF

| Model | Credentials Auto-Sent by Browser? | CSRF Requirement |
|---|---|---|
| SPA + session cookie | **Yes**, when cookie policy permits | **Requires** CSRF on unsafe requests |
| SPA + JWT/access token **in a cookie** | **Yes** | **Still requires CSRF evaluation**, even though the token is a JWT |
| SPA + Bearer header added explicitly by JS, no cookie fallback | Bearer header is not auto-sent by HTML forms | CSRF is usually not the primary risk for bearer-only APIs; still need XSS/token safeguards |
| BFF using session cookie in browser, server calls downstream | Browser → BFF still auto-sends cookies | **Requires CSRF at BFF** for unsafe requests |
| HMAC Webhook | No browser session | Auth/signature + anti-replay; CSRF exemption can be narrowly scoped |
| Traditional MVC forms | Session cookie auto-sent | Hidden form field CSRF token |
| Cross-origin SPA calling cookie API | Cookies may auto-send when `credentials: include` and policy permits | CSRF **and** CORS/Origin/cookie policy; CORS does not replace CSRF |

**Never infer from HTTP methods or JSON responses that an API does not need CSRF.** If a route accepts cookie-based auth, a browser can be induced to send unwanted requests to it.

### 2.1. Target Architecture: Same-Origin SPA + Backend

```mermaid
flowchart LR
    B["Browser\nhttps://portal.example.test"] -->|"GET /csrf + Cookie"| S["Spring Boot\nCSRF & session"]
    B -->|"POST /login + X-CSRF-TOKEN"| S
    S -->|"204 + Set-Cookie session"| B
    B -->|"New GET /csrf"| S
    B -->|"PATCH /api/profile + cookie + token"| S
    B -->|"POST /logout + cookie + token"| S
    S -->|"204 + invalidate session"| B
```

In the primary example, SPA assets and the API share the **same origin**. Browser `fetch` can use `credentials: "same-origin"`. There may be a reverse proxy/CDN in front, but the browser sees one consistent origin.

### 2.2. What Is Same-Origin vs. Same-Site?

- `https://portal.example.test` and `https://portal.example.test/api`: **same-origin**, because scheme/host/port match.
- `https://app.example.test` and `https://api.example.test`: **cross-origin**, though typically **same-site** when scheme and registrable domain align.
- `https://portal.example.test:8443` and `https://portal.example.test`: **cross-origin** due to different ports.
- `https://app.example.test` and `https://unrelated.example.net`: cross-site and cross-origin.

`SameSite` cookies and CORS operate on different concepts. Do not set `SameSite=None` just because two subdomains are cross-origin when requests remain same-site under browser semantics.

### 2.3. Browser POSTs Are Not Always AJAX

An attacker-controlled page can submit an HTML form `POST` to the target application. CORS can prevent scripts from reading responses, but it does not always stop the browser from sending requests with cookies. Thus a JSON/REST endpoint still needs CSRF if it accepts session cookies.

## 3. Threat Model for SPA Login/Logout

Assets to protect:

- Authenticated session cookie: must not leak or be accepted across unauthorized contexts.
- CSRF token: bound to the right repository/session or security contract.
- Username/password: never leaked via URLs, logs, or telemetry.
- Account data and orders: authorization and object ownership.
- Login/session lifecycle: prevent attackers from fixing sessions or forcing users into an attacker's session.
- Logout: prevent external sites from forcing logouts via forged requests.
- CORS/Host/forwarding: never grant token read access to non-allowlisted origins.
- CDN cache: never cache tokens, sessions, or user-specific responses.

### 3.1. Three Distinct CSRF Scenarios

| Scenario | Attack Vector | Consequence |
|---|---|---|
| **Login CSRF** | A third party induces the victim's browser to POST login using attacker-controlled credentials | Victim may use the app under the attacker's account, generating data the attacker can observe |
| **Action CSRF** | An external site submits POST/PATCH to an API while the browser holds a valid session | Unintended changes to profile, orders, or application state |
| **Logout CSRF** | An external site triggers an unchecked POST or GET logout | Forces user sign-out, disrupting workflows or assisting chained attacks |

Login CSRF is **not** exempt under "not logged in yet, so no token needed." An anonymous session can hold a CSRF token specifically to protect **POST login**.

### 3.2. What a CSRF Token Does Not Prevent

- XSS within a trusted origin: malicious scripts can read CSRF tokens and initiate requests.
- Session hijacking: an attacker holding a real session cookie has separate access paths.
- IDOR: User A holding a valid token must still be blocked from viewing User B's data.
- Leaked bearer tokens: CSRF does not replace token storage, scoping, or expiry.
- Broken object authorization and stored XSS.
- Proxy/CDN leaks of private responses or tokens.

Therefore CSP, output encoding, session security, authorization, and caching policies remain mandatory.

## 4. State Machine: Which Token Does the SPA Hold When?

Let `T0` be the pre-login token, `T1` the post-login token, and `T2` the post-logout token.

```mermaid
stateDiagram-v2
    [*] --> AnonymousNoToken
    AnonymousNoToken --> AnonymousWithT0: GET /csrf
    AnonymousWithT0 --> AuthenticatedNeedsRefresh: POST /login + T0 succeeds
    AuthenticatedNeedsRefresh --> AuthenticatedWithT1: GET /csrf
    AuthenticatedWithT1 --> AuthenticatedWithT1: PATCH /api/profile + T1
    AuthenticatedWithT1 --> AnonymousNeedsRefresh: POST /logout + T1
    AnonymousNeedsRefresh --> AnonymousWithT2: GET /csrf
    AnonymousWithT2 --> AuthenticatedNeedsRefresh: POST /login + T2
```

**Key point in Spring Security Servlet:** `CsrfAuthenticationStrategy` and `CsrfLogoutHandler` can clear the old token upon authentication success or logout success. In versions using **deferred loading**, the response to login/logout does not necessarily issue a new token cookie immediately. The frontend must proactively fetch a fresh token.

### 4.1. Behavior Flow Table

| Step | Request | Session/CSRF | Expected Result |
|---|---|---|---|
| 1 | `GET /csrf` | Anonymous session, token T0 | 200 JSON, `no-store` |
| 2 | `POST /login` + T0 | Credentials, anonymous cookie | 204 success; authentication established |
| 3 | `GET /csrf` | Authenticated session | Fresh/valid token T1 |
| 4 | `PATCH /api/profile` + T1 | Session cookie + token header | Accepted if authorized |
| 5 | `POST /logout` + T1 | Session cookie + token | Invalidated, 204 |
| 6 | `GET /csrf` | Post-logout anonymous session | Fresh token T2 if SPA remains open |
| 7 | `POST /login` + T2 | Log in again | T1 is never reused |

This is a **behavioral model** for testing. Never hardcode assumptions that tokens are always UUIDs, always differ on every GET, or that cookie session IDs follow a fixed format. A repository may return the same expected token across GETs within the same session.

### 4.2. Why Fetch Before Login?

If POST login is CSRF-protected and the SPA lacks a token, the request is rejected before the password is even checked. The frontend must call the bootstrap GET endpoint to obtain the token/cookie/session per repository contract.

### 4.3. Why Refresh Immediately After Login?

Because the pre-login token may be cleared during authentication. If the frontend keeps T0 and sends a PATCH, the backend returns 403 even though the user logged in cleanly. This is the classic cause of "login succeeds, but the very first action always gets 403."

### 4.4. Why Refresh After Logout?

If the SPA does not reload the page and lets the user sign in again, the token used for POST logout may have been cleared. The frontend must clear the old token from state and fetch T2 before the next POST login.

### 4.5. Multi-Tab, Session Timeout, and Reconnect

- Logging out in Tab A leaves Tab B holding a stale token and an invalidated cookie.
- Session timeout can invalidate the CSRF token or leave the request unauthenticated.
- Logging in via another tab can rotate the session ID and token.
- Refreshing the page must re-bootstrap the token per contract.
- Network retries may replay unsafe requests; never automatically retry a mutation solely on 403 or timeout.
- The SPA needs clear UX: inform the user of session expiry, refresh CSRF, and ask the user to re-confirm the action.

## 5. Choosing the CSRF Repository: Lab Default Option

**Recommended primary option here:** `HttpSessionCsrfTokenRepository` (Servlet default) paired with **`GET /csrf` returning JSON**; the client stores the token in memory and sends it in the `X-CSRF-TOKEN` HTTP header.

Why?

1. The frontend does not need to read a CSRF cookie via `document.cookie`.
2. The token is bound to Spring's session-backed repository.
3. Login/logout token refreshes are straightforward to design.
4. Avoids extra XOR/BREACH compatibility handling for raw cookie-read tokens.
5. Easy to test `GET /csrf`, headers, and the CSRF lifecycle on the server.
6. The same frontend API contract works when migrating the backend to WebFlux, though server internals differ.

**Protection requirement:** `GET /csrf` exposes session-sensitive data; set `no-store` and **CDN bypass**. Never allow CORS reads of this token from untrusted origins.

### 5.1. Comparison of Options

| Pattern | Where Server Stores Expected Token | How JS Obtains Token | Notes |
|---|---|---|---|
| Synchronizer token + `/csrf` | Servlet `HttpSession` | JSON response `token` | Primary lab pattern |
| Cookie CSRF repository | `XSRF-TOKEN` cookie | JS reads cookie, sends `X-XSRF-TOKEN` | Not the session auth cookie; XOR/BREACH and cookie scope |
| HTML/meta bootstrap | Session/request | Script reads `meta` tag | Good for same-origin server-rendered HTML |
| Custom response header | Per repository | Script reads exposed header | Prevent CDN caching or broad CORS exposure |
| HMAC-signed double-submit | Cookie + server secret/identity binding by custom design | Cookie + header | Threat model and crypto implementation must be reviewed |
| Bearer-only API | No browser auto-cookie auth | No CSRF token needed for bearer-only flow | Must have zero cookie fallback |

Never invent a custom repository storing one global token for all users; every request must validate against the token repository tied to the proper session/security principal.

## 6. Servlet: Configuring a Session-Based SPA SecurityFilterChain

The lab targets **Spring Boot 3.x + Spring Security 6.x + Spring MVC/Servlet + Java 17+**. A same-origin SPA submits form-encoded logins and JSON AJAX mutations. For Spring Security 7.x or Spring Boot 4.x, check migration guides and exact runtime package/API names.

### 6.1. Security Configuration

```java
package example.spa;

import jakarta.servlet.http.HttpServletResponse;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.http.SessionCreationPolicy;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
public class SpaSecurityConfig {

    @Bean
    SecurityFilterChain spaChain(HttpSecurity http) throws Exception {
        http
            .authorizeHttpRequests(auth -> auth
                .requestMatchers(HttpMethod.GET, "/", "/csrf",
                    "/assets/**", "/error").permitAll()
                .requestMatchers(HttpMethod.POST, "/login").permitAll()
                .requestMatchers("/api/**").authenticated()
                .anyRequest().denyAll())
            .csrf(Customizer.withDefaults())
            .formLogin(login -> login
                .loginProcessingUrl("/login")
                .successHandler((request, response, authentication) -> {
                    response.setHeader("Cache-Control", "no-store");
                    response.setStatus(
                        HttpServletResponse.SC_NO_CONTENT);
                })
                .failureHandler((request, response, exception) -> {
                    response.setHeader("Cache-Control", "no-store");
                    response.setStatus(
                        HttpServletResponse.SC_UNAUTHORIZED);
                }))
            .logout(logout -> logout
                .logoutUrl("/logout")
                .invalidateHttpSession(true)
                .clearAuthentication(true)
                .logoutSuccessHandler(
                    (request, response, authentication) -> {
                        response.setHeader("Cache-Control", "no-store");
                        response.setStatus(
                            HttpServletResponse.SC_NO_CONTENT);
                    }))
            .sessionManagement(session -> session
                .sessionCreationPolicy(SessionCreationPolicy.IF_REQUIRED)
                .sessionFixation(fixation -> fixation.changeSessionId()));

        return http.build();
    }
}
```

**Why not disable CSRF?** Because `POST /login`, `POST /logout`, and `PATCH /api/profile` all use the session cookie. This configuration keeps `CsrfFilter` active for unsafe methods. `permitAll` is strictly an authorization policy and does not bypass CSRF.

**Meaning of 204/401:** Avoids Spring form-login's default HTML redirects in AJAX calls. The SPA detects login success via 204 and failure via 401. This authentication flow is handled by Spring Security; never write a custom controller to compare passwords and set sessions manually.

### 6.2. Missing Dependencies/Configs in the Skeleton

A production app must also add:

- Authentication provider/`UserDetailsService` and `PasswordEncoder`.
- Controllers for `/csrf`, `/api/session`, and business endpoints.
- Frontend SPA build and asset routing.
- Bean Validation, owner/role authorization, and observability.
- TLS/proxy/forwarding and session cookie policies.
- CSRF rate limiting/invalidation/UX handling.
- Test fixtures for Alice/Bob and server sessions.

This sample configuration is not a full buildable project; compile and test against the Spring Security version selected by your project.

### 6.3. Default Form Login Expects URL-Encoded Forms

`UsernamePasswordAuthenticationFilter` reads `username` and `password` from **request parameters** by default, typically sent as:

```http
POST /login HTTP/1.1
Content-Type: application/x-www-form-urlencoded
Cookie: JSESSIONID=<anonymous-session>
X-CSRF-TOKEN: <T0>

username=alice&password=<user-input>
```

**Do not POST JSON** `{"username":"alice","password":"..."}` to `/login` expecting Spring `formLogin` to parse JSON by default. If you want a pure JSON login API, design an explicit authentication converter/filter or version-appropriate mechanism while preserving CSRF and session fixation defenses; that is an extension exercise.

### 6.4. Authorization Is a Separate Layer

`/api/**.authenticated()` does not prevent User A from editing User B's profile. The service must derive identity from `Authentication`/principal rather than trusting a client-supplied owner ID. Admin endpoints need explicit role rules and dedicated tests; this lab snippet only outlines the session-based area.

### 6.5. Session Fixation and Logout

`changeSessionId()` rotates the session ID after login on supporting Servlet containers. Logout must invalidate the server-side session. Never treat clearing a frontend `csrf` variable or redirecting to `/login` as real logout.

## 7. Servlet: Implementing GET /csrf

Servlet Spring Security can inject `CsrfToken` into a controller when the request passes through the security chain. A simple endpoint:

```java
package example.spa;

import org.springframework.http.CacheControl;
import org.springframework.http.ResponseEntity;
import org.springframework.security.web.csrf.CsrfToken;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
public class CsrfBootstrapController {

    @GetMapping("/csrf")
    public ResponseEntity<CsrfToken> csrf(CsrfToken csrfToken) {
        return ResponseEntity.ok()
            .cacheControl(CacheControl.noStore())
            .body(csrfToken);
    }
}
```

Example response:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store
Set-Cookie: JSESSIONID=<opaque>; Path=/; Secure; HttpOnly; SameSite=Lax

{
  "headerName": "X-CSRF-TOKEN",
  "parameterName": "_csrf",
  "token": "<server-issued-token>"
}
```

**`GET /csrf` does not have to return `Set-Cookie` on every call.** With `HttpSessionCsrfTokenRepository`, the token is retrieved/created per session; if a session already exists, no new cookie is necessary. The response body values are illustrative, not a fixed token format.

### 7.1. Security Requirements for the Endpoint

- Allow anonymous `GET /csrf` so the login flow can bootstrap a token.
- Support only safe GET/HEAD methods; never attach state-changing behavior to GET.
- Emit `Cache-Control: no-store` and **bypass CDN/shared caches**.
- Do not grant cross-origin read permission outside the allowlist.
- Avoid `Vary: Cookie` cache keys to "safely share"; the cache must bypass completely.
- Never log tokens in app/proxy/WAF/CI artifacts.
- If the SPA is on another origin, use exact credentialed CORS, never wildcards.
- Rate limits may be applied per threat model, without locking out unauthenticated token bootstrap.

### 7.2. Token Endpoint Before and After Login

`GET /csrf` must work **before login** and after logout. If blocked behind `authenticated()`, the frontend cannot obtain T0 to send a CSRF-protected `POST /login`.

After login succeeds, the frontend must call this endpoint again. If the authentication strategy cleared the pre-login token, a fresh token is issued for the authenticated session.

### 7.3. Avoid Emitting Tokens on Every Response

A `@ControllerAdvice` attaching tokens to every response forces token materialization on every request and increases exposure in logs and caches. An explicit `/csrf` endpoint with strict cache controls and thorough tests is easier to audit for SPAs.

## 8. SPA Frontend: A Minimal Fetch Client

JavaScript example running on the **same origin** as the API; cross-origin APIs require `credentials: "include"` and a dedicated credentialed CORS contract.

```javascript
let csrf = null; // Keep in memory only; never log or persist long-term.

async function refreshCsrf() {
  const response = await fetch("/csrf", {
    method: "GET",
    credentials: "same-origin",
    cache: "no-store",
    headers: { Accept: "application/json" }
  });

  if (!response.ok) {
    throw new Error("Unable to fetch CSRF token");
  }

  const data = await response.json();
  if (!data.token || !data.headerName) {
    throw new Error("Invalid CSRF contract");
  }

  csrf = { token: data.token, headerName: data.headerName };
  return csrf;
}

async function login(username, password) {
  await refreshCsrf(); // T0 of the anonymous session.

  const response = await fetch("/login", {
    method: "POST",
    credentials: "same-origin",
    cache: "no-store",
    headers: {
      "Content-Type": "application/x-www-form-urlencoded",
      [csrf.headerName]: csrf.token
    },
    body: new URLSearchParams({ username, password })
  });

  if (response.status !== 204) {
    // Do not include username, password, or token in errors/logs.
    throw new Error("Login failed");
  }

  // Spring Security may have cleared T0 after auth success.
  csrf = null;
  await refreshCsrf(); // T1 for the next unsafe request.
}

async function updateProfile(displayName) {
  if (!csrf) await refreshCsrf();

  const response = await fetch("/api/profile", {
    method: "PATCH",
    credentials: "same-origin",
    cache: "no-store",
    headers: {
      "Content-Type": "application/json",
      [csrf.headerName]: csrf.token
    },
    body: JSON.stringify({ displayName })
  });

  if (!response.ok) {
    // 401/403 may be due to session expiry, CSRF, or missing permissions.
    // Do not automatically replay mutations multiple times.
    throw new Error("Unable to update profile");
  }
}

async function logout() {
  if (!csrf) await refreshCsrf();

  const response = await fetch("/logout", {
    method: "POST",
    credentials: "same-origin",
    cache: "no-store",
    headers: { [csrf.headerName]: csrf.token }
  });

  if (response.status !== 204) {
    throw new Error("Logout not confirmed");
  }

  // Session invalidated; the old session's token is no longer valid.
  csrf = null;
  await refreshCsrf(); // T2 if the SPA still renders the login screen.
}
```

**Premise:** Spring Security configured in Section 6 returns 204 on login/logout success; `/api/profile` has a PATCH handler and proper user authorization. Do not copy this for a cross-origin API while leaving `same-origin` and then conclude CORS failed.

### 8.1. Call Sequence

Initial frontend bootstrap:

```javascript
await refreshCsrf();
// Only then allow the user to submit the login form.
```

After login, the frontend **never** reuses T0. After logout, the frontend discards T1. On page refresh, call `GET /csrf` again.

### 8.2. 401 vs. 403

- `401` typically indicates authentication is required (depending on the entry point).
- `403` may indicate an invalid CSRF token or insufficient permissions for an authenticated user.
- `302` may indicate an uncustomized form-login entry point returning HTML redirects to API calls.
- A CDN/WAF can also return 403 before reaching Spring.

The frontend must not assume every 403 is CSRF and must not blindly retry unsafe operations. Use a clear error contract, request correlation, and side-effect checks.

### 8.3. Where Never to Store or Send CSRF Tokens

- Never place tokens in URL query strings, bookmarks, or analytics events.
- Never log tokens from `response.json()`, public network traces, or telemetry.
- Never store session credentials in `localStorage`; keep CSRF tokens in memory whenever possible.
- Send the token header only to responses/endpoints on trusted origins.
- Never attach tokens automatically to requests targeting other domains; the fetch wrapper must scope URLs explicitly.
- Never send the token on GET requests "just to be safer"; avoid leakage and unexpected behavior.

### 8.4. Multi-Tab SPAs

Each tab may hold a stale token after a logout/login in another tab. When a request is rejected:

1. Determine current authentication/session status.
2. Refresh the token via `GET /csrf` when appropriate.
3. Inform the user via UX and ask them to re-confirm submitting the action.
4. Never blindly replay `POST /api/orders` or `PATCH`, as network retries can cause duplicate side effects.
5. Consider `BroadcastChannel`/storage events solely to sync **login state**, never to broadcast raw CSRF tokens across origins.

## 9. Business Controller and Data Authorization

Example AJAX PATCH endpoint:

```java
import jakarta.validation.Valid;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.Size;
import org.springframework.http.CacheControl;
import org.springframework.http.ResponseEntity;
import org.springframework.security.core.Authentication;
import org.springframework.web.bind.annotation.*;

record ProfilePatch(
    @NotBlank @Size(max = 80) String displayName
) {}

@RestController
class ProfileApiController {

    private final ProfileService profiles;

    ProfileApiController(ProfileService profiles) {
        this.profiles = profiles;
    }

    @PatchMapping("/api/profile")
    ResponseEntity<Void> update(
            @Valid @RequestBody ProfilePatch patch,
            Authentication authentication) {

        profiles.updateDisplayName(
            authentication.getName(),
            patch.displayName());

        return ResponseEntity.noContent()
            .cacheControl(CacheControl.noStore())
            .build();
    }
}
```

`ProfileService` is project-provided and must look up accounts **by principal/server identity**, never trusting a `userId` sent by the frontend.

### 9.1. A Valid CSRF Token Does Not Grant Authorization

If Alice holds a valid session and T1 but calls `PATCH /api/users/bob`, the server must still reject it via object ownership checks. CSRF protects against forgery; it does not replace authorization.

### 9.2. Separate Input Validation from XSS Defense

`@Size` and `@NotBlank` constrain input; if `displayName` is later rendered into HTML, output escaping is required. CSP limits XSS impact but does not replace escaping; XSS within the SPA origin itself can steal tokens fetched from `/csrf`.

## 10. Login CSRF: Testing the Pre-Authenticated Entry Point

Attack scenario:

```text
1. Attacker creates attackerAccount.
2. Attacker induces the victim's browser to send POST /login
   with attackerAccount's credentials.
3. Without CSRF verification, the victim may become logged in
   to the attacker-controlled account.
4. Victim enters sensitive personal data into that account,
   which the attacker can later view.
```

This is why `POST /login` requires CSRF protection even though the requester is not authenticated yet.

### 10.1. Negative Test Expectations

| Request | Cookie | CSRF | Credentials | Expected Result |
|---|---|---|---|---|
| `GET /csrf` | Not logged in | Not required | None | 200 token |
| `POST /login` | Anonymous session | **Missing** | Valid | 403, **not authenticated** |
| `POST /login` | Anonymous session | **Invalid** | Valid | 403 |
| `POST /login` | Anonymous session | Valid T0 | Invalid | 401 |
| `POST /login` | Anonymous session | Valid T0 | Valid | 204, authenticated, rotates session |
| Post-login `PATCH` | Authenticated session | **Old T0** | N/A | 403 per CSRF lifecycle |
| Post-login `PATCH` | Authenticated session | **New T1** | N/A | CSRF passes, proceeds to authz/validation |

If a tokenless login POST returns 401 or 302 instead of 403, investigate whether the request reached `CsrfFilter`, which filter chain matched, or whether a WAF/gateway altered the response.

### 10.2. Tokens Can Be Issued for Anonymous Sessions

Anonymous users can still hold a session storing their CSRF token; not all sessions are authenticated. This is valid and necessary for the pre-login CSRF flow.

### 10.3. Session Fixation Protection

After login, Servlet Spring Security runs a session fixation protection strategy that rotates the session ID. Verify both **pre- and post-login** session IDs and T0/T1 tokens, not just the 204 status.

## 11. Logout CSRF: Logout Must Be an Unsafe Method

`POST /logout` mutates authentication state. With CSRF enabled, Servlet Spring Security protects logout by method and token by default.

### 11.1. Incorrect Implementations

- `GET /logout` for link convenience, allowing external sites to force logout via links or images.
- `POST /logout` without a token because "it's just logout."
- Only clearing the frontend `csrf` variable without calling server logout.
- Calling `/logout` without verifying the server session was invalidated.
- Keeping T1 after logout and reusing it for the next login.
- Putting logout requests or stateful redirects into a shared CDN cache.

### 11.2. Correct Logout Flow

```text
Authenticated session S1 + CSRF T1
    |
    | POST /logout
    | Cookie: JSESSIONID=S1
    | X-CSRF-TOKEN: T1
    v
Spring Security LogoutFilter
    -> invalidate session
    -> clear SecurityContext
    -> clear expected CSRF token
    -> 204 response
    v
SPA drops local token/user state
    -> GET /csrf -> anonymous token T2
    -> GET /api/session -> unauthorized
```

**Verification:** Subsequent requests using cookie/session S1 must lose access, even if the browser retains the cookie value until cookie clearing/expiry takes effect. Verify `Set-Cookie` deletion matches the original cookie's name, path, and domain.

### 11.3. If Logout Returns 403

Check first:

- Is the browser still sending the session cookie with the right `credentials` setting?
- Do the CSRF header name and value match the current session's token?
- Did the session expire or rotate due to login in another tab?
- Is a proxy stripping `X-CSRF-TOKEN` or `Cookie`?
- Did the request reach `LogoutFilter` or get blocked earlier by `CsrfFilter`?
- Is a WAF/edge returning the 403?

Never disable CSRF on logout as a "quick fix." If the session expired and the SPA needs to return to the login view, handle anonymous state explicitly rather than treating every 403 as a successful logout.

## 12. Second Option: XSRF-TOKEN Cookie + AJAX Header

Some SPA frameworks expect:

```http
Set-Cookie: XSRF-TOKEN=<token>; Path=/; Secure; SameSite=Lax
```

JavaScript reads that cookie and sends:

```http
X-XSRF-TOKEN: <token>
```

In Servlet Spring Security, `CookieCsrfTokenRepository` defaults to cookie `XSRF-TOKEN` and header `X-XSRF-TOKEN`. This CSRF cookie is **not an auth cookie**; the auth cookie must remain `HttpOnly=true`.

### 12.1. Configuring the Cookie Repository (Servlet)

Example for Spring Security 6.1+ supporting `setCookieCustomizer`:

```java
import org.springframework.security.web.csrf.CookieCsrfTokenRepository;

CookieCsrfTokenRepository repo =
    CookieCsrfTokenRepository.withHttpOnlyFalse();

repo.setCookieCustomizer(cookie -> cookie
    .secure(true)
    .sameSite("Lax")
    .path("/")
);

// Wire into the csrf(...) DSL inside SecurityFilterChain:
// csrf.csrfTokenRepository(repo);
```

**Choose the cookie option only when needed.** For a same-origin SPA, `/csrf` + session repository avoids exposing a token cookie to JS. For a CSRF cookie, `HttpOnly=false` is an intentional setting so JS can read it, while `JSESSIONID` remains `HttpOnly=true`.

### 12.2. Deferred Tokens and Spring Security 6 BREACH/XOR Handling

Spring Security 6 uses `XorCsrfTokenRequestAttributeHandler` by default to expose a masked token via the request attribute to mitigate BREACH. However, JavaScript reading the `XSRF-TOKEN` cookie sees only the **plain token**.

If the server expects the XOR-masked value while AJAX sends the plain cookie value in the header, POSTs may return 403. Never solve this by disabling CSRF or exposing the auth cookie to JavaScript.

Spring Security documentation prescribes a **custom `CsrfTokenRequestHandler`** that accepts plain headers while retaining XOR handling for form/attribute tokens, and eagerly materializes deferred tokens when a new cookie must be issued after login/logout.

### 12.3. Compatible Request Handler Pattern for 6.x

```java
import java.util.function.Supplier;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import org.springframework.security.web.csrf.CsrfToken;
import org.springframework.security.web.csrf.CsrfTokenRequestAttributeHandler;
import org.springframework.security.web.csrf.CsrfTokenRequestHandler;
import org.springframework.security.web.csrf.XorCsrfTokenRequestAttributeHandler;
import org.springframework.util.StringUtils;

final class SpaCsrfTokenRequestHandler
        implements CsrfTokenRequestHandler {

    private final CsrfTokenRequestHandler plain =
        new CsrfTokenRequestAttributeHandler();
    private final CsrfTokenRequestHandler xor =
        new XorCsrfTokenRequestAttributeHandler();

    @Override
    public void handle(
            HttpServletRequest request,
            HttpServletResponse response,
            Supplier<CsrfToken> csrfToken) {
        // Still provide masked token in request attribute.
        xor.handle(request, response, csrfToken);

        // Force token loading if cookie needs to be issued/reissued.
        csrfToken.get();
    }

    @Override
    public String resolveCsrfTokenValue(
            HttpServletRequest request, CsrfToken csrfToken) {

        // SPA sends plain token from cookie via X-XSRF-TOKEN header.
        String value = request.getHeader(csrfToken.getHeaderName());

        CsrfTokenRequestHandler delegate =
            StringUtils.hasText(value) ? plain : xor;

        return delegate.resolveCsrfTokenValue(request, csrfToken);
    }
}
```

Wiring into `http.csrf`:

```java
CookieCsrfTokenRepository repository =
    CookieCsrfTokenRepository.withHttpOnlyFalse();

repository.setCookieCustomizer(cookie -> cookie
    .secure(true).sameSite("Lax").path("/"));

http.csrf(csrf -> csrf
    .csrfTokenRepository(repository)
    .csrfTokenRequestHandler(
        new SpaCsrfTokenRequestHandler()));
```

**Scope:** This is a Servlet pattern for Spring Security versions supporting those APIs. It is an **alternative** to session repository + `/csrf`—do not attach both configurations to the same chain expecting the framework to merge them. Test against the real version, filter ordering, cookie path, and login/logout lifecycle.

### 12.4. Spring Security 7.x Introduces a New SPA DSL in Some Versions

Current Spring Security documentation may provide a shorthand configuration:

```java
// Only when the specific Spring Security version supports the spa() API:
http.csrf(csrf -> csrf.spa());
```

Supported APIs vary by release. **Do not copy `spa()` into Spring Security 6.x without checking the version.** Even with the shortcut, you must still verify session cookies, `XSRF-TOKEN` cookies, raw headers, login/logout rotation, and cache/proxy behavior.

### 12.5. Cookie Injection and Double-Submit Risk

A naive "cookie token equals header token" design can be undermined if an untrusted subdomain can inject cookies via Domain/Path scope. Never treat a JS-readable CSRF cookie as an authentication secret, and never roll a custom double-submit scheme without a reviewed session-binding or HMAC design.

Prefer host-only/narrow domain scopes, HTTPS, same-origin BFF, and server-side session tokens unless there is a specific requirement otherwise.

## 13. Auth Cookie ≠ CSRF Cookie

| Attribute | Auth/Session Cookie | CSRF Cookie (if cookie repo chosen) |
|---|---|---|
| Function | Points to authenticated server session | Token carrier for JS to put in header |
| Common Name | `JSESSIONID`/`SESSION` | `XSRF-TOKEN` |
| `HttpOnly` | **true** normally | May be **false** when JS must read it |
| `Secure` | **true** on public HTTPS | Should also be true on public HTTPS |
| `SameSite` | Per login/SPA contract | Per host/path/flow specifics |
| `Domain` | Prefer host-only | Do not broaden needlessly |
| `Path` | Matches public URL | JS must be able to read it and match API path |
| After login/logout | Session changes/destroyed | Token may be cleared/re-issued |

**Never weaken the session cookie** just so the frontend can read a CSRF token. With `/csrf` JSON, the session cookie stays `HttpOnly` and the frontend receives the token via a same-origin request protected by SOP/CORS.

### 13.1. Spring Boot Servlet Cookie Config

```yaml
server:
  servlet:
    session:
      timeout: 20m
      cookie:
        secure: true
        http-only: true
        same-site: lax
        path: /
```

This property configures the **Servlet** session cookie in the matching Spring Boot version. Spring Session or custom serializers may use different configs; inspect real `Set-Cookie` headers to see which component owns it.

### 13.2. `SameSite=None` Is Not the Default Fix

Use `SameSite=None; Secure` only if the browser truly requires the cookie in a cross-site context per contract; some browsers further restrict third-party cookies. Never set `None` to "fix" CORS or 403 CSRF errors when two subdomains are actually same-site.

### 13.3. Cookie Scope and Frontend Domain

If the SPA runs at `app.example.test` and the API runs at `api.example.test`:

- A host-only session cookie at `api.example.test` can be sent by the browser when `fetch` uses `credentials: "include"` and cookie policy permits.
- JavaScript at `app.example.test` **cannot read** a host-only `XSRF-TOKEN` cookie belonging to `api.example.test` via `document.cookie`.
- Therefore the `GET https://api.example.test/csrf` JSON pattern with a CORS allowlist is usually cleaner than broadening the cookie `Domain` to `.example.test`.
- Never open `Domain=.example.test` just to "fix token access" without evaluating subdomain trust.
- Never send raw CSRF tokens to any untrusted origin.

## 14. WebFlux/Reactive: Equivalent Design, Different APIs

WebFlux applications do not use Servlet `HttpSecurity`, `HttpSession`, or `HttpServletRequest`. Use:

- `ServerHttpSecurity` and `SecurityWebFilterChain`.
- `CsrfWebFilter`.
- `WebSession` and `WebSessionServerCsrfTokenRepository` by default.
- `ServerWebExchange`/`ServerHttpResponse` for responses.
- `CookieServerCsrfTokenRepository` if choosing cookie tokens.

### 14.1. Baseline Reactive Chain

```java
import org.springframework.context.annotation.Bean;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.web.server.ServerHttpSecurity;
import org.springframework.security.web.server.SecurityWebFilterChain;

@Bean
SecurityWebFilterChain reactiveSpa(ServerHttpSecurity http) {
    return http
        .authorizeExchange(auth -> auth
            .pathMatchers(HttpMethod.GET,
                "/", "/csrf", "/assets/**").permitAll()
            .pathMatchers(HttpMethod.POST, "/login").permitAll()
            .pathMatchers("/api/**").authenticated()
            .anyExchange().denyAll())
        .csrf(Customizer.withDefaults())
        .formLogin(Customizer.withDefaults())
        .logout(Customizer.withDefaults())
        .build();
}
```

**Important note:** Default reactive `formLogin` redirects (it does not return 204 like the customized Servlet sample); an SPA expecting JSON or status-only success/failure must configure `ServerAuthenticationSuccessHandler`/`ServerAuthenticationFailureHandler` and `ServerLogoutSuccessHandler` for its version. **Do not copy the JavaScript from Section 8 expecting 204** without customizing this reactive chain.

### 14.2. Reactive GET /csrf Reading Token from Exchange

`CsrfWebFilter` places a `Mono<CsrfToken>` in exchange attributes under its class name. Example endpoint:

```java
import org.springframework.http.CacheControl;
import org.springframework.http.ResponseEntity;
import org.springframework.security.web.server.csrf.CsrfToken;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.server.ServerWebExchange;
import reactor.core.publisher.Mono;

@RestController
class ReactiveCsrfBootstrapController {

    @GetMapping("/csrf")
    Mono<ResponseEntity<CsrfToken>> csrf(ServerWebExchange exchange) {
        Mono<CsrfToken> token =
            exchange.getAttribute(CsrfToken.class.getName());

        if (token == null) {
            return Mono.error(new IllegalStateException(
                "CSRF token exchange attribute not configured"));
        }

        return token.map(value -> ResponseEntity.ok()
            .cacheControl(CacheControl.noStore())
            .body(value));
    }
}
```

With a properly configured WebFlux security context, subscribing to the `Mono` materializes the token per repository. Test `GET /csrf` **through the full WebFlux pipeline**, not just an isolated controller unit test. Depending on Spring Security version, matching injection/model-attribute patterns may be used.

### 14.3. Reactive Cookie Repository if Needed

```java
import org.springframework.security.web.server.csrf.CookieServerCsrfTokenRepository;

http.csrf(csrf -> csrf.csrfTokenRepository(
    CookieServerCsrfTokenRepository.withHttpOnlyFalse()
));
```

This goes **inside the `ServerHttpSecurity` DSL**, not Servlet `HttpSecurity`. Reactive also uses an XOR request handler by default in 6.x+ releases; if JS reads plain cookie tokens, verify handler/header/BREACH compatibility for your version rather than assuming one repository line suffices.

### 14.4. Reactive Lifecycle Also Requires Login/Logout Testing

Default reactive stacks protect unsafe methods and require POST for logout. With `WebSession`, the CSRF token and session auth lifecycle must be tested: T0 before login, fresh token after success, POST logout, and token for subsequent login. **Do not assume reactive handlers behave identically to Servlet's `CsrfAuthenticationStrategy`**; verify with `WebTestClient` and a browser.

### 14.5. Spring Boot Reactive Cookie Config

```yaml
server:
  reactive:
    session:
      cookie:
        secure: true
        http-only: true
        same-site: lax
        path: /
```

Never configure `server.servlet.session.cookie.*` in a pure WebFlux app and claim the session cookie is `Secure`. Actual settings also depend on Spring Session or a `WebSessionIdResolver`.

## 15. CORS for Cross-Origin SPA and API

Suppose:

```text
SPA: https://app.example.test
API: https://api.example.test
```

This is **cross-origin**, even though typically **same-site**. Browser `fetch` requires:

```javascript
const response = await fetch(
  "https://api.example.test/csrf", {
    credentials: "include",
    cache: "no-store"
  }
);
```

The server must configure CORS:

- `Access-Control-Allow-Origin: https://app.example.test` (never wildcard with credentials).
- `Access-Control-Allow-Credentials: true` when allowing credentialed requests.
- Methods/headers matching `POST /login`, `PATCH /api/profile`, `POST /logout`, and `X-CSRF-TOKEN`.
- `Vary: Origin`/preflight headers when responses vary by origin; CDN cache keys and edge CORS policies must match.
- Preflight `OPTIONS` requests **do not carry auth cookies** by browser semantics; CORS must run before authentication rules that would reject `OPTIONS`.
- Never allow an untrusted origin to read `/csrf` JSON.

### 15.1. Example Servlet CORS Configuration

```java
import java.util.List;
import org.springframework.context.annotation.Bean;
import org.springframework.web.cors.CorsConfiguration;
import org.springframework.web.cors.UrlBasedCorsConfigurationSource;

@Bean
UrlBasedCorsConfigurationSource corsConfigurationSource() {
    CorsConfiguration config = new CorsConfiguration();
    config.setAllowedOrigins(List.of("https://app.example.test"));
    config.setAllowedMethods(List.of(
        "GET", "POST", "PATCH", "OPTIONS"));
    config.setAllowedHeaders(List.of(
        "Content-Type", "X-CSRF-TOKEN", "X-XSRF-TOKEN"));
    config.setAllowCredentials(true);
    config.setMaxAge(600L);

    UrlBasedCorsConfigurationSource source =
        new UrlBasedCorsConfigurationSource();
    source.registerCorsConfiguration("/**", config);
    return source;
}
```

Add to Servlet `SecurityFilterChain`:

```java
http.cors(Customizer.withDefaults());
```

With an appropriate `UrlBasedCorsConfigurationSource`, Spring Security integrates CORS automatically. If multiple chains/beans or another stack are present, bind `configurationSource` explicitly per chain. Do not register multiple `CorsFilter`s with uncontrolled ordering.

### 15.2. Prefer Same-Origin When Possible

If the SPA can be served via a BFF or the same public origin, the architecture is simpler: no CORS needed for browser requests, host-only cookies, and same-origin CSP and CSRF endpoints. This is not a strict requirement; cross-origin can be secure when cookies, CORS, CSRF, and the edge are completely designed.

### 15.3. CORS Controls Read Permission, Not CSRF

A cross-origin page can still trigger certain requests without reading the response. Therefore, when a CSRF token is missing or invalid, the backend must reject the mutation **regardless** of CORS configuration.

### 15.4. Example Preflight

```http
OPTIONS /api/profile HTTP/1.1
Origin: https://app.example.test
Access-Control-Request-Method: PATCH
Access-Control-Request-Headers: content-type,x-csrf-token
```

Expect the response to permit only the configured origins, methods, and headers. A successful `OPTIONS` preflight does not prove `PATCH` passes authentication, CSRF, or authorization.

## 16. HTTPS, Session Cookies, and HSTS

### 16.1. Public TLS and Internal Hops May Differ

```text
Browser HTTPS
  → CDN/TLS terminator
  → Internal HTTP to Spring Boot
```

The application may observe `scheme=http` if trusted forwarded headers are not applied. This affects redirects, OAuth callbacks, HSTS, and secure-state cookie serializers.

### 16.2. Session Cookies Must Be Secure on Public HTTPS

Example:

```http
Set-Cookie: JSESSIONID=<opaque>; Path=/; Secure; HttpOnly; SameSite=Lax
```

Despite an internal HTTP hop, **browser-facing HTTPS connections** require `Secure=true` on session cookies. Never set `secure=false` just to test internal HTTP origin endpoints with `curl`.

### 16.3. Forwarded Trust Boundary

The edge must strip/overwrite client `Forwarded`/`X-Forwarded-*` headers, verify public Host/TLS/SNI, and block direct-origin bypass. Servlet `ForwardedHeaderFilter` or Reactive `ForwardedHeaderTransformer` only **parses** headers; it cannot prove an Internet client did not spoof them.

### 16.4. Spring Boot Forwarding Strategy by Version

Boot 2.2–4.1 typically uses:

```yaml
server:
  forward-headers-strategy: framework
```

Starting in Spring Boot 4.2, use the `server.request.header.forwarded.strategy` namespace per its documentation (`framework`/`web-server`/`none`), with `X-Forwarded-Prefix` handling opt-in per contract. Never keep both old and new properties together.

### 16.5. HSTS/HTTPS Policy Does Not Replace CSRF

HSTS instructs the browser to prefer HTTPS for a remembered host after receiving the policy over valid HTTPS. It says nothing about whether session cookies are protected against CSRF. Review domains before enabling `includeSubDomains`/`preload` and designate a single HSTS owner (edge or Spring Security).

## 17. Cache-Control: Protecting Tokens and Authenticated Responses

Routes that **must never be shared-cached**:

| Route | Why? |
|---|---|
| `GET /csrf` | Per-session token; must be returned only to the matching browser |
| `POST /login` | Authentication response / `Set-Cookie` |
| `POST /logout` | Session invalidation / `Set-Cookie` clearing |
| `GET /api/session` | Current user's name and status |
| `GET /api/profile` | Private profile |
| `PATCH /api/profile` | Mutation, auth/CSRF-dependent |
| `POST /api/orders` | Mutation, may contain user-private outcome |
| OAuth authorization/callback if any | State/nonce/session correlation |
| HTML containing bootstrap token | Token/nonce tied to browser session |

`Cache-Control: no-store` should be emitted by the origin, and CDN caching must be configured to **bypass**. A viewer response policy that merely injects `no-store` right before sending to the browser **does not fix objects already stored by the CDN**.

### 17.1. Cache HITs May Never Reach Spring

If a CDN caches `GET /csrf` or `GET /api/profile` under a shared key, Bob could receive Alice's token or response body on a cache HIT without the request ever hitting Spring Security. Cache bypass is mandatory on these routes.

### 17.2. `Set-Cookie` Alone Does Not Prevent Caching

There is no universal rule that "responses with `Set-Cookie` are never cached by a CDN." Behavior depends on CDN policy and mode; inspect the real configuration and test with two browser sessions.

### 17.3. Cache Static Assets Separately

Hashed JS/CSS like `/assets/app.a12b.js` can be publicly cached with an appropriate TTL when bodies do not vary by session. Never reuse that policy for `/csrf`, login HTML, OAuth redirects, or private APIs.

## 18. CORS, CSP, and Fetch Metadata as Defense-in-Depth

### 18.1. CSP Reduces XSS Risk

Example CSP for a same-origin SPA:

```http
Content-Security-Policy: default-src 'self'; script-src 'self'; connect-src 'self'; object-src 'none'; base-uri 'self'; frame-ancestors 'none'
```

Real configurations must account for static assets, WebSockets, IdP redirects/forms, and nonces/hashes as needed. Never enable `unsafe-inline` casually just to get an SPA running. Same-origin XSS can read `/csrf` JSON and issue authenticated requests as the user; CSRF tokens do not replace CSP or output encoding.

### 18.2. Fetch Metadata / Origin Checks

`Sec-Fetch-Site`, `Origin`, and `Referer` headers can help reject cross-site browser requests per threat model, but they do not replace CSRF tokens and may be absent in certain clients or proxies. Never use `X-Forwarded-Host` as an allowed origin list.

### 18.3. Clickjacking

SPAs containing sensitive action forms need appropriate `frame-ancestors`/frame policies. If legitimate iframe embedding is required, allowlist exact origins instead of dropping site-wide frame protections.

### 18.4. HTTP Firewall and Route Normalization

Servlet `StrictHttpFirewall` rejects encoded or ambiguous paths before security matching. Proxy rewrites from `/app/api/**` to `/api/**` must not create CSRF bypasses or route requests to the wrong bearer-only chain. Test URL-encoded slashes, dot segments, and semicolons against staging policy; never relax the firewall to compensate for a misconfigured proxy.

## 19. Multiple SecurityFilterChains: Browser vs. Bearer-Only API

A single system may serve both:

- `/api/web/**`: SPA session cookie + CSRF.
- `/api/m2m/**`: Bearer header-only, stateless, no session fallback.

**Disable CSRF only on the narrowly matched machine chain.** Never disable it across all `/api/**` while web APIs still use cookies.

### 19.1. Example Servlet Chain for Bearer-Only

```java
import org.springframework.context.annotation.Bean;
import org.springframework.core.annotation.Order;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.annotation.web.configurers.AbstractHttpConfigurer;
import org.springframework.security.config.http.SessionCreationPolicy;
import org.springframework.security.web.SecurityFilterChain;

@Bean
@Order(1)
SecurityFilterChain machineApi(HttpSecurity http) throws Exception {
    return http
        .securityMatcher("/api/m2m/**")
        .sessionManagement(session -> session
            .sessionCreationPolicy(SessionCreationPolicy.STATELESS))
        .csrf(AbstractHttpConfigurer::disable)
        .oauth2ResourceServer(oauth -> oauth.jwt(Customizer.withDefaults()))
        .authorizeHttpRequests(auth -> auth
            .anyRequest().authenticated())
        .build();
}
```

The browser chain must carry `@Order(2)` (or explicit ordering), retain `csrf(defaults)`, and avoid matching `/api/m2m/**`. Ensure overall chain ordering prevents unintended matcher overlap.

### 19.2. Mandatory Negative Test

With a real logged-in browser session, send `GET /api/m2m/orders` with **only the Cookie and no `Authorization: Bearer` header**. Expect rejection. `STATELESS` alone does not guarantee no custom filter falls back to cookies; verify it explicitly.

### 19.3. Webhooks

Webhooks with HMAC signatures and anti-replay protection can be exempted from CSRF **narrowly by route and method**, provided the signature is verified over the exact body, replay protection is enforced, and session cookies are never accepted as credentials. Do not turn `/api/**` into a wildcard CSRF exception.

## 20. MockMvc: Testing Tokens and Login Lifecycle on Servlet

The tests below assume a Spring Boot test app containing `SpaSecurityConfig`, `CsrfBootstrapController`, `ProfileApiController`, test user store, and service fixtures. Use `spring-security-test`, not standalone controller tests.

### 20.1. Pre-Login CSRF Bootstrap

```java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.mock.web.MockHttpSession;
import org.springframework.test.web.servlet.MockMvc;
import org.springframework.test.web.servlet.MvcResult;

import static org.junit.jupiter.api.Assertions.*;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.*;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.*;

@SpringBootTest
@AutoConfigureMockMvc
class SpaCsrfIT {

    @Autowired MockMvc mvc;

    @Test
    void anonymousCanObtainCsrfBeforeLogin() throws Exception {
        MvcResult result = mvc.perform(get("/csrf"))
            .andExpect(status().isOk())
            .andExpect(header().string(
                "Cache-Control", org.hamcrest.Matchers.containsString(
                    "no-store")))
            .andExpect(jsonPath("$.token").isNotEmpty())
            .andExpect(jsonPath("$.headerName").value("X-CSRF-TOKEN"))
            .andReturn();

        MockHttpSession session =
            (MockHttpSession) result.getRequest().getSession(false);
        assertNotNull(session);
    }
}
```

**Premise:** The token is session-backed, the controller materializes the token, and the test context includes security filters and MVC. Never compare the token against a hardcoded string.

### 20.2. Login Missing CSRF Must Be Rejected

```java
@Test
void loginWithoutCsrfIsRejected() throws Exception {
    mvc.perform(post("/login")
            .contentType("application/x-www-form-urlencoded")
            .param("username", "alice")
            .param("password", "fixture-password"))
        .andExpect(status().isForbidden());
}
```

This test verifies only token absence; add a separate test **logging in with a valid session/token** to prove the positive path.

### 20.3. Old Token Invalidated After Successful Login

Skeleton test reading the JSON response from `GET /csrf`:

```java
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;

@Autowired ObjectMapper mapper;

@Test
void loginRequiresFreshCsrfTokenAfterSuccess() throws Exception {
    MvcResult bootstrap = mvc.perform(get("/csrf"))
        .andExpect(status().isOk())
        .andReturn();

    MockHttpSession session =
        (MockHttpSession) bootstrap.getRequest().getSession(false);
    assertNotNull(session);
    String oldId = session.getId();

    JsonNode pre = mapper.readTree(
        bootstrap.getResponse().getContentAsString());
    String t0 = pre.get("token").asText();

    mvc.perform(post("/login")
            .session(session)
            .header("X-CSRF-TOKEN", t0)
            .contentType("application/x-www-form-urlencoded")
            .param("username", "alice")
            .param("password", "fixture-password"))
        .andExpect(status().isNoContent());

    assertNotEquals(oldId, session.getId());

    MvcResult after = mvc.perform(get("/csrf").session(session))
        .andExpect(status().isOk())
        .andReturn();
    JsonNode post = mapper.readTree(
        after.getResponse().getContentAsString());
    String t1 = post.get("token").asText();

    assertNotEquals(t0, t1);
}
```

**Important note:** This test assumes the MockMvc session fixture updates when `changeSessionId()` runs and that auth success clears the token. With different session implementations or Spring Security versions, inspect how cookies/sessions are preserved in tests and adjust accordingly. Never treat a single unit test as proof that production cookie rotation works.

### 20.4. Unsafe API Missing/Invalid Token Rejected Before Side Effects

Use an authenticated test request to isolate CSRF verification from password/session setup:

```java
import static org.mockito.Mockito.*;
import static org.springframework.security.test.web.servlet.request
    .SecurityMockMvcRequestPostProcessors.*;

@Test
void profilePatchWithoutCsrfIsRejected() throws Exception {
    mvc.perform(patch("/api/profile")
            .with(user("alice").roles("USER"))
            .contentType("application/json")
            .content("{\"displayName\":\"Forged\"}"))
        .andExpect(status().isForbidden());

    verifyNoInteractions(profileService);
}

@Test
void profilePatchWithInvalidCsrfIsRejected() throws Exception {
    mvc.perform(patch("/api/profile")
            .with(user("alice").roles("USER"))
            .with(csrf().useInvalidToken())
            .contentType("application/json")
            .content("{\"displayName\":\"Forged\"}"))
        .andExpect(status().isForbidden());
}

@Test
void profilePatchWithValidCsrfCanProceed() throws Exception {
    mvc.perform(patch("/api/profile")
            .with(user("alice").roles("USER"))
            .with(csrf())
            .contentType("application/json")
            .content("{\"displayName\":\"Alice\"}"))
        .andExpect(status().isNoContent());
}
```

`profileService` is a mocked fixture injected into the test context via `@MockitoBean` (Spring Framework 6.2+) or equivalent. The 204 assertion and service interactions must map to the real controller. `with(user())` **does not** prove real cookies/sessions traverse a proxy; it tests filter logic in isolation.

### 20.5. Logout Without Token Does Not Terminate Session

```java
@Test
void logoutWithoutCsrfIsRejected() throws Exception {
    mvc.perform(post("/logout")
            .with(user("alice").roles("USER")))
        .andExpect(status().isForbidden());
}
```

A positive logout test must use a **real authenticated session** to prove `invalidateHttpSession`. `with(user())` is not a login flow.

### 20.6. Object Authorization Beyond CSRF

Alice having a valid session and CSRF token must **not** be able to modify Bob's orders. Test `PATCH /api/orders/{bobId}` with a valid token and verify it is rejected by owner authorization; never confuse a CSRF 403 with an authz 403.

## 21. Reactive WebTestClient: Positive/Negative on WebFlux

For a WebFlux test app with `SecurityWebFilterChain`/`CsrfWebFilter` and matching handlers:

```java
import org.junit.jupiter.api.Test;
import org.springframework.http.MediaType;
import static org.springframework.security.test.web.reactive.server
    .SecurityMockServerConfigurers.csrf;
import static org.springframework.security.test.web.reactive.server
    .SecurityMockServerConfigurers.mockUser;

@Test
void reactiveMutationWithoutCsrfIsForbidden() {
    webTestClient.mutateWith(mockUser("alice").roles("USER"))
        .patch().uri("/api/profile")
        .contentType(MediaType.APPLICATION_JSON)
        .bodyValue("{\"displayName\":\"Forged\"}")
        .exchange()
        .expectStatus().isForbidden();
}

@Test
void reactiveMutationWithCsrfCanProceed() {
    webTestClient.mutateWith(mockUser("alice").roles("USER"))
        .mutateWith(csrf())
        .patch().uri("/api/profile")
        .contentType(MediaType.APPLICATION_JSON)
        .bodyValue("{\"displayName\":\"Alice\"}")
        .exchange()
        .expectStatus().isNoContent();
}
```

**Premise:** `webTestClient` is bound to the full reactive security application with a matching PATCH route. `mockUser()`/`csrf()` do not test real `WebSession` cookies, login/logout lifecycles, or CDN behavior. Supplement with HTTP server integration tests and browser E2E.

### 21.1. Verifying Reactive `/csrf`

- Anonymous GET returns token with `no-store` response.
- GET token materializes `WebSession` as required by the repository.
- POST login uses the pre-login token and session cookie.
- Post-login requests use the new token for unsafe operations.
- POST logout requires a token and invalidates `WebSession`.
- Post-logout private requests are no longer authenticated.
- If using the cookie repository, verify plain header/XOR handling per Spring Security version.

## 22. Browser E2E: Verifying Cookies, Token Refresh, and Logout

MockMvc does not fully simulate `SameSite`, `Secure`, cross-origin CORS, or the browser cookie jar. Use Playwright/Cypress or a browser test harness against a **staging environment with valid HTTPS**.

### 22.1. Real Flow Checklist

1. Clean browser profile opens the SPA.
2. SPA calls `GET /csrf` successfully, not publicly cached.
3. SPA sends POST login with valid token; 204 response.
4. Session cookie is stored by browser with appropriate `Secure`, `HttpOnly`, `SameSite`, and `Path`.
5. SPA calls `GET /csrf` again and receives a token for the authenticated session.
6. SPA sends PATCH profile with new token → succeeds, DB reflects the right user.
7. A PATCH request omitting the token while keeping the cookie → blocked, DB unchanged.
8. SPA sends POST logout with valid token → 204, session invalidated.
9. GET private API after logout → 401/redirect per API contract.
10. SPA calls `GET /csrf` after logout and logs in again → succeeds.
11. Another tab holding an old token → rejected/UX refresh, no duplicate mutation.

### 22.2. Playwright Cookie Attribute Check

```typescript
import { test, expect } from '@playwright/test';

test('SPA login cookie + CSRF lifecycle', async ({ page }) => {
  const base = process.env.STAGING_PUBLIC_BASE_URL;
  if (!base) throw new Error('Missing staging public URL');

  await page.goto(base);
  await page.getByLabel('Username').fill(
    process.env.E2E_USERNAME ?? '');
  await page.getByLabel('Password').fill(
    process.env.E2E_PASSWORD ?? '');
  await page.getByRole('button', { name: 'Sign In' }).click();

  await expect(page.getByTestId('signed-in-user')).toBeVisible();

  const cookies = await page.context().cookies(base);
  const session = cookies.find(
    c => c.name === 'JSESSIONID' || c.name === 'SESSION');

  expect(session).toBeDefined();
  expect(session?.secure).toBe(true);
  expect(session?.httpOnly).toBe(true);

  await page.getByRole('button', { name: 'Sign Out' }).click();
  await expect(page.getByTestId('signed-in-user'))
    .not.toBeVisible();
});
```

This is a **test sketch** requiring the project's UI selectors and synthetic credentials. To prove the T0→T1→T2 transition, assert against network requests and server state without saving tokens into artifacts or logs.

### 22.3. Do Not Automatically Replay Mutations After 403

If PATCH returns 403, the SPA can fetch `GET /csrf` to prepare for the next attempt, but **must not unconditionally auto-retry PATCH**. Reasons: 403 may come from authorization, WAF, or business rules; a network error may also occur after a side effect already executed. Let the user confirm retrying.

### 22.4. Session Expiry and Login from Another Tab

Two-tab test:

- Tab A is logged in; Tab B holds an older in-memory token.
- Tab A logs out; Tab B submits a mutation → must not execute.
- Tab B prompts re-login or token refresh per UX.
- Never leak tokens or session IDs across cross-origin popups or message channels.

## 23. Testing Through Reverse Proxy / CDN

The public URL may differ from the backend:

```text
Browser: https://portal.example.test:9443/spa/api/profile
Ingress: /spa/api/profile -> /api/profile
Spring:  http://app.internal:8080/api/profile
```

### 23.1. Illustrative Nginx Configuration

```nginx
server {
    listen 9443 ssl;
    server_name portal.example.test;

    # TLS/certificate, default vhost deny, and network policy
    # are configured separately in production.

    location /spa/ {
        proxy_pass http://app.internal:8080/;

        proxy_set_header Host portal.example.test:9443;
        proxy_set_header Forwarded "";
        proxy_set_header X-Forwarded-Proto https;
        proxy_set_header X-Forwarded-Host portal.example.test;
        proxy_set_header X-Forwarded-Port 9443;
        proxy_set_header X-Forwarded-Prefix /spa;
        proxy_set_header X-Forwarded-For $remote_addr;
    }
}
```

If using a Boot version where forwarded prefixes are opt-in, configure the right strategy/`use-prefix`. **Do not hardcode `/csrf` in the SPA if the real browser only exposes `/spa/csrf`**; use an API base URL from deployment config or a consistent relative path builder.

### 23.2. Deployment-Path CSRF Failures

| Symptom | Likely Root Cause |
|---|---|
| `GET /csrf` 404 | Wrong prefix/rewrite; route never reaches Spring |
| GET token succeeds, POST login 403 | Cookie not sent by browser, missing header, cached token, or wrong session |
| Login 204, first PATCH 403 | T0 cleared after login; SPA has not fetched T1 yet |
| POST logout 403 | Stale token, expired session, wrong cookie Path, or stripped header |
| Cross-origin SPA fails OPTIONS | CORS/filter ordering or CDN caching preflight variants |
| Safari / other browsers fail | SameSite/third-party-cookie policy or cross-site topology |
| HSTS present in Spring, missing at edge | HTTPS detection or CDN header rewrite |
| Alice's token goes to Bob | `GET /csrf` shared-cached by CDN or broken session isolation |

### 23.3. Negative Header Spoofing Test

```bash
curl -i \
  -H 'Forwarded: proto=http;host=attacker.example' \
  -H 'X-Forwarded-Proto: http' \
  -H 'X-Forwarded-Host: attacker.example' \
  -H 'X-Forwarded-Prefix: /admin' \
  'https://portal.example.test:9443/spa/csrf'
```

Run only against authorized staging environments. The edge must strip/overwrite or reject forged headers; never let generated URLs, cookie Paths, or CORS policies be steered by client input. Block direct-origin bypass to `app.internal:8080`.

### 23.4. Alice/Bob CDN Test

Create two real sessions:

```text
Alice GET /spa/csrf -> T_A (CDN BYPASS)
Bob   GET /spa/csrf -> T_B (CDN BYPASS)
Alice GET /spa/csrf -> token belonging to Alice's session
Bob   GET /spa/csrf -> token belonging to Bob's session
```

Not every GET by Alice has to return different token bytes; test **session isolation and cache bypass**, not just whether `T_A != T_B`. Also verify `GET /api/profile` never serves Alice's body to Bob.

## 24. Distinguishing Error Statuses

| Status | Possible Meaning | How to Diagnose |
|---|---|---|
| `200 /csrf` | Token endpoint works | Verify no-store, session binding, CORS |
| `204 /login` | Custom login success | Verify session rotation and T1 |
| `401 /login` | Bad credentials per custom handler | Ensure no username enumeration leak |
| `302 /login` | Default redirect or auth entry point | Distinguish HTML/form vs. API contract |
| `403 PATCH` | CSRF, authorization, or WAF | Trace rejecting layer and check side effects |
| `404 /csrf` | Ingress rewrite/routing | Inspect prefix and backend path |
| `204 /logout` | Custom logout success | Verify real session invalidation |
| `401 private after logout` | Session no longer authenticated | Confirm not receiving cached 200 |
| `OPTIONS 204/200` | Preflight handled | Does not prove POST passes CSRF |

**Never rely on status codes alone.** For CSRF failures, inspect token/session, selected chain, `CsrfFilter`/`CsrfWebFilter`, and side effects; for proxy errors, inspect request IDs and tier logs.

## 25. Regression Test Matrix

| Case | Expected Result |
|---|---|
| Anonymous `GET /csrf` | 200, no-store, token from repository |
| Anonymous login missing token | 403, not authenticated |
| Anonymous login invalid token | 403 |
| Anonymous login valid token, wrong password | 401 |
| Anonymous login valid token, valid password | 204, authenticated session |
| Login session fixation | Session ID rotates or matches version policy |
| Unsafe request using T0 after login | Rejected |
| Unsafe request using T1 after login | Passes CSRF, proceeds to authz/validation |
| Authenticated PATCH missing token | Rejected, no side effects |
| Authenticated PATCH invalid token | Rejected, no side effects |
| Authenticated PATCH valid token, unauthorized | Rejected by authorization |
| Authenticated PATCH valid token, authorized | Business action executes once |
| Logout POST missing token | Session not invalidated |
| Logout POST invalid token | Session not invalidated |
| Logout POST valid T1 | 204, session invalidated |
| GET private after logout | Not authenticated |
| Log in again after logout | Fetch T2; never reuse T1 |
| Another tab holding old token | No unintended mutation |
| Session timeout | 401/403 per contract, refresh/re-login UX |
| CSRF endpoint from unknown Origin | Blocked from reading token via CORS |
| Valid cross-origin SPA | Exact CORS origin + credentials |
| OPTIONS preflight | Right headers/methods/origin, no auth redirect |
| SameSite/secure cookie | Browser sends cookie per public HTTPS topology |
| Cookie CSRF raw header (if cookie repo chosen) | Verify XOR/BREACH handler for exact version |
| Auth cookie HttpOnly | JavaScript cannot read JSESSIONID |
| CDN cache HIT/MISS `/csrf` | Bypass; sessions never mixed |
| CDN cached private API | No cached 200 leaked across users |
| CSRF + URL prefix | Path/backend matchers and headers accurate |
| Forwarded spoof | Does not alter host/proto/path/CORS policy |
| Direct backend bypass | Blocked at network layer |
| Bearer-only API with cookie-only request | No cookie fallback |
| WebFlux/Servlet parity | CSRF lifecycle accurate on deployed stack |
| CSP/XSS | No script injection on trusted origin |
| Logging | No tokens, cookies, or passwords leaked |
| Rollback | App config + proxy/CDN rules synchronized |

## 26. Symptom-Based Debugging

### 26.1. SPA Loads Page, but POST Login Returns 403

**Check:** Was `GET /csrf` called before login? Was the token materialized? Does the browser hold the anonymous session cookie? Did `POST /login` send the exact `X-CSRF-TOKEN`? Is `Content-Type` form-encoded? Did the CDN cache the token? Did a proxy strip cookies/headers? Never disable CSRF.

### 26.2. Login Returns 204, but First PATCH Returns 403

**Typical cause:** `CsrfAuthenticationStrategy` cleared T0, and the SPA has not fetched T1. Call `GET /csrf` after login and use the returned token for PATCH instead of the pre-login token.

### 26.3. Cannot Log In Again After Logout

The frontend is still using the cleared T1. Reset token state and bootstrap T2. Check cookie/session expiry and confirm `/csrf` allows anonymous access.

### 26.4. `XSRF-TOKEN` Cookie Exists, but Header Still Gives 403

In Spring Security 6, the XOR/BREACH request handler may expect a masked token while JS sends the plain cookie token. Review the cookie repo + handler config; use the custom SPA handler or a version supporting the SPA DSL. Never touch the `HttpOnly` auth session cookie to "fix" this.

### 26.5. Works Locally Same-Origin, Fails Cross-Origin on Staging

Inspect CORS allowlist/preflight/credentials, `SameSite`, cookie `Domain`/`Path`, third-party-cookie policies, or port-changing redirects. Use browser DevTools + ingress traces rather than testing cookieless `curl`.

### 26.6. React App Fetching `/csrf` Receives HTML Instead of JSON

The server may be redirecting to `/login` because `/csrf` requires authentication, or the edge may be serving `index.html` for all routes. Check `Content-Type`, status, `Location`, and route matching order. `response.json()` failing is only the symptom.

### 26.7. Logout Returns 204, but User Still Reaches Private APIs

Check session invalidation, distributed session stores, browser cookies, caching, and authentication fallbacks/remember-me. Do not treat 204 as sufficient; test a private GET using the old session.

### 26.8. Token Appears Unchanged Between Two GETs

The token repo may retain the same expected token for the session lifetime; not rotating **on every GET** is not automatically a bug. Verify lifecycle transitions **after auth success and logout**, session separation, and non-caching instead of forcing per-request rotation.

### 26.9. MockMvc Passes, but Browser Gets 403

MockMvc `with(csrf())` injects a token directly into the test and does not prove cookies, `Origin`, CORS, or ingress behavior. Run E2E with real sessions and inspect request headers and browser storage.

### 26.10. 403 Response Never Reaches Spring

A WAF, CDN, or ingress may reject the request before the backend. Correlate request IDs, edge rules, origin logs, and selected chains. Do not modify Spring Security when a WAF issued the 403.

## 27. Capstone Scenario

A WebFlux service serves an API at `https://api.example.test`; the SPA lives at `https://app.example.test`. These two subdomains are same-site yet cross-origin. Users authenticate via session cookies. The team configures:

```text
GET /csrf       -> JSON token
POST /login     -> form-login
PATCH /api/me   -> WebSession + CSRF
POST /logout    -> logout
CDN              caches all GET /api/** by URL
```

Incidents:

1. The team disables CSRF on `/login` because anonymous login POSTs returned 403.
2. The SPA fetches T0 once at bootstrap and reuses it across login and logout.
3. CORS sets `Access-Control-Allow-Origin: *` and `Access-Control-Allow-Credentials: true`.
4. The frontend uses `credentials: "same-origin"` when calling `api.example.test`.
5. The API issues a host-only `XSRF-TOKEN` cookie on `api.example.test`, and frontend JS at `app.example.test` tries to read it via `document.cookie`.
6. The CDN shared-caches `GET /csrf` by URL.
7. `POST /logout` is changed to `GET /logout`.
8. A custom filter trusts `X-Forwarded-Host` from Internet requests.

### 27.1. Questions

1. Why is a token needed before `POST /login`?
2. Why must T0 not be reused after login or logout?
3. When SPA and API are cross-origin, what do `credentials` and CORS require?
4. Can a script on another subdomain read a host-only CSRF cookie?
5. Why must the CDN never cache `GET /csrf`?
6. Why is GET logout unsafe?
7. Can you switch to the JSON token endpoint and keep the session cookie `HttpOnly`?
8. What must the positive/negative test plan and rollback plan include?

### 27.2. Suggested Answers

1. Login CSRF can trap a victim into an attacker-controlled account; POST login must be protected.
2. Tokens may be cleared on authentication/logout; each transition requires re-bootstrapping a fresh token.
3. `credentials: "include"` with an exact allowlisted Origin, proper allow-credentials, exact methods/headers, no wildcards, and browser testing; evaluate `SameSite` separately.
4. No. Scripts on `app.example.test` cannot read a host-only cookie belonging to `api.example.test`. Use `GET /csrf` JSON with a CORS allowlist or a security-reviewed cookie scope.
5. Tokens are bound to sessions; a CDN HIT can hand the wrong user's token and bypass Spring Security.
6. GET side effects allow forced logout via links or images; use POST + token.
7. Yes. Session-based `/csrf` JSON is the primary lab pattern and never requires JS to read `JSESSIONID`.
8. Test login/rotation, PATCH with missing/invalid/valid tokens, logout, 401 after logout, Alice/Bob CORS, cookie flags, cache bypass, spoofed headers, and browser E2E; rollback covers app, ingress, CDN rules, and cache purging as needed.

**Takeaway:** A 403 after login can be **security working as intended** when the SPA sends a stale token—not evidence to disable CSRF. Investigate lifecycle, credentials, and deployment contracts.

## 28. Practical Grading Rubric

| Criterion | Weight | Passing Criteria |
|---|---:|---|
| Cookie-SPA threat model | 10% | Covers login/action/logout CSRF and bearer-only boundary |
| Token lifecycle | 20% | T0/T1/T2, refresh after login/logout, session expiry |
| Servlet/WebFlux config | 15% | CSRF enabled, login/logout/route contracts match stack |
| Frontend fetch | 15% | Correct credentials, headers, no secrets in URLs/logs |
| Cookie/CORS/SameSite | 15% | Secure/HttpOnly, exact origins, preflight |
| Cache/proxy/headers | 10% | No-store + bypass, trusted forwarding, CSP/HSTS |
| Regression tests | 15% | Positive/negative coverage for CSRF, auth, logout, cache, roles |
| **Total** | **100%** | No critical security gaps remaining |

**Critical failure:** Disabling CSRF on cookie-session APIs; tokenless login; GET logout; wildcard CORS credentials; missing `Secure` on public HTTPS session cookies; shared CDN caching tokens/private bodies across users; trusting client tokens as authorization proof.

## 29. Deployment and Acceptance Checklist

- [ ] Determined whether SPA auth is cookie-based or bearer-only; never inferred from JSON/API routes.
- [ ] Session cookies auto-send → CSRF enabled for all unsafe browser requests.
- [ ] `GET /csrf` is anonymously accessible to bootstrap login tokens.
- [ ] CSRF endpoint returns token and headerName per real repository, with `no-store` and CDN bypass.
- [ ] CSRF tokens are never placed in URLs, logs, analytics, or public caches.
- [ ] `POST /login` requires a CSRF token and proper form encoding.
- [ ] Login success 204/response contract is clear, server validates credentials, and session fixation protection runs.
- [ ] Frontend refreshes the token right after login; never uses T0 for the first mutation.
- [ ] Frontend sends the token header on PATCH/POST/DELETE with `credentials` matching origin topology.
- [ ] Missing/invalid CSRF tokens produce zero side effects.
- [ ] Authorization and service ownership are still verified when the CSRF token is valid.
- [ ] `POST /logout` requires a token and invalidates the session.
- [ ] `GET /logout` is never exposed for UI convenience.
- [ ] Frontend clears the stale token and bootstraps T2 if remaining in the SPA after logout.
- [ ] Session expiry, multi-tab state, refresh, failed login, and failed logout have clear UX.
- [ ] Unsafe mutations are never automatically retried after 403 or network ambiguity.
- [ ] Session cookie has `HttpOnly=true`, `Secure=true`, and reviewed `SameSite`/`Path`/`Domain`.
- [ ] CSRF cookie (if used) is separate from auth cookie; JS-readable only when genuinely needed.
- [ ] `CookieCsrfTokenRepository` + XOR handler/BREACH behavior tested for exact Spring Security version.
- [ ] `csrf.spa()` is not copied to versions lacking the API.
- [ ] WebFlux uses `ServerHttpSecurity`/`CsrfWebFilter`/`WebSession` properly.
- [ ] Spring Session or custom cookie resolvers do not conflict with Boot cookie properties.
- [ ] Same-origin SPAs do not open unnecessary CORS rules.
- [ ] Cross-origin SPAs use exact origin allowlists, `allowCredentials`, and proper preflight handling.
- [ ] CORS never uses wildcards for credentialed requests.
- [ ] `SameSite` is evaluated by same-site rules rather than confused with same-origin.
- [ ] Host-only XSRF cookies are not mistakenly read by scripts on a different subdomain.
- [ ] CSP, output escaping, and XSS defenses remain intact; CSRF tokens do not replace XSS protection.
- [ ] TLS/HSTS has clear ownership and redirects preserve public host/port/prefix.
- [ ] Edge strips/overwrites client `Forwarded`/`X-Forwarded-*` headers and blocks direct-origin bypass.
- [ ] CDN bypasses login/logout/CSRF/session/private APIs; verified with Alice/Bob/anonymous.
- [ ] No stale tokens cached and User A's `Set-Cookie` is never served to User B.
- [ ] Real browser cookie/CSRF flows tested, not just MockMvc `with(csrf())`.
- [ ] Servlet tests cover pre/post-login, missing/invalid/valid tokens, logout, and session rotation.
- [ ] Reactive tests cover the full WebFlux pipeline, `WebSession` CSRF, and logout.
- [ ] Cookie-only requests to bearer-only machine APIs are tested and rejected.
- [ ] Negative tests cover Host/proto/prefix spoofing, URI normalization, and WAF 403 sources.
- [ ] Logs and test reports contain no session IDs, passwords, CSRF tokens, or JWTs.
- [ ] Rollback covers app versions, configs, CDN/cache rules, and cache purging when needed.

## 30. Official Documentation and References

Select documentation **matching your running Spring Security/Spring Boot version**; APIs can change between 6.x and 7.x, especially SPA helpers, handlers, and auto-configuration.

1. [Spring Security — Servlet CSRF](https://docs.spring.io/spring-security/reference/servlet/exploits/csrf.html): session repository, token endpoint, deferred/XOR tokens, login/logout lifecycle, and SPA handling.
2. [Spring Security — WebFlux CSRF](https://docs.spring.io/spring-security/reference/reactive/exploits/csrf.html): `CsrfWebFilter`, `WebSession` repository, cookie repository, and login/logout.
3. [Spring Security — Servlet Form Login](https://docs.spring.io/spring-security/reference/servlet/authentication/passwords/form.html): username/password filter, authentication success/failure.
4. [Spring Security — Logout](https://docs.spring.io/spring-security/reference/servlet/authentication/logout.html): CSRF and logout action.
5. [Spring Security — Session Management](https://docs.spring.io/spring-security/reference/servlet/authentication/session-management.html): session fixation, expired sessions, and authenticated sessions.
6. [Spring Security — Servlet CORS](https://docs.spring.io/spring-security/reference/servlet/integrations/cors.html): CORS must run before preflight security authorization.
7. [Spring Security — WebFlux CORS](https://docs.spring.io/spring-security/reference/reactive/integrations/cors.html): Reactive CORS integration.
8. [Spring Security — Servlet Testing](https://docs.spring.io/spring-security/reference/servlet/test/mockmvc/index.html): `MockMvc`, `csrf()`, `user()`.
9. [Spring Security — WebFlux Testing](https://docs.spring.io/spring-security/reference/reactive/test/web/csrf.html): `WebTestClient` and reactive CSRF testing.
10. [Spring Boot — Application Properties](https://docs.spring.io/spring-boot/appendix/application-properties/index.html): Servlet/Reactive session cookie config.
11. [OWASP — CSRF Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Cross-Site_Request_Forgery_Prevention_Cheat_Sheet.html): synchronizer tokens, login CSRF, defense-in-depth.
12. [OWASP — Session Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html): cookie/session lifecycle, fixation protection.
13. [OWASP — Cross-Site Scripting Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Cross-Site_Scripting_Prevention_Cheat_Sheet.html): output encoding and XSS.
14. [MDN — Set-Cookie](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Set-Cookie): Secure, HttpOnly, SameSite, Domain, Path.
15. [MDN — CORS](https://developer.mozilla.org/en-US/docs/Web/HTTP/Guides/CORS): browser preflight and credentialed CORS.
16. [RFC 9111 — HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111.html): no-store, private, shared cache, and Vary.
17. [Playwright — Browser Testing](https://playwright.dev/docs/intro): browser E2E, cookies, and network behavior.

**Remember:** An SPA using **session cookies** is still a browser application with CSRF risk, even when requests use JSON and `fetch`. Start with **GET /csrf** before login, send T0 to **POST /login**, refresh the token after authentication success, use T1 for unsafe business actions and **POST /logout**, and fetch T2 if the SPA stays active after logout. In Spring Security 6+, pay attention to **deferred tokens and XOR/BREACH** when choosing a CSRF cookie repository. Layer defenses with `Secure`/`HttpOnly`/`SameSite` cookies, exact-origin CORS, CSP/XSS defenses, owner authorization, `no-store`/CDN bypass, and trusted forwarding. Only when positive and negative tests pass on **real Servlet or WebFlux**, along with a browser and public proxy, can you conclude the login–logout flow is consistently protected.
