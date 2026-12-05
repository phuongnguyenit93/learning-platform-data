# Login Failure Messages and Limiting Identity Disclosure

## Lesson Objectives

A login screen does more than verify passwords. It also decides **what information is disclosed to an unauthenticated caller**. Even a single sentence like "Email not registered," "Account exists but is locked," or an unusually fast response can help an attacker guess **which usernames/emails exist in the system**, account status, which identity provider an account uses, or which recovery flows are permitted.

This lesson belongs to the **Login and Logout** chapter of the **SPRING_SECURITY_HTTP_PROTECTION** module. The scope focuses on **login failure messages, limiting identity disclosure, and combining them with Spring Security's HTTP/browser protection layers**: CSRF, CORS, sessions, security headers, CSP, HSTS, and the HTTP firewall. Examples are presented for both **Servlet/Spring MVC** and **Reactive/WebFlux**.

After this lesson, you can:

1. Analyze **account enumeration** and **identity disclosure** across messages, HTTP statuses, redirects, headers, body lengths, response times, and non-login flows.
2. Design login error messages that are **helpful to legitimate users without distinguishing existing from non-existing accounts** prior to sufficient proof of authentication.
3. Categorize **credential errors (401/redirect), CSRF errors (usually 403), rate limits (429), and service outages (5xx)** without turning them into identity-disclosure oracles.
4. Configure Spring Security **AuthenticationFailureHandler** for Servlet and **ServerAuthenticationFailureHandler** for Reactive/WebFlux.
5. Maintain **CSRF tokens on POST /login**, CORS allowlists, session lifecycles, cookie flags, CSP, and HTTPS while handling login failures.
6. Reduce leakage across **password reset, registration, invitations, SSO/OIDC, MFA, remember-me, and account lockouts**.
7. Design **rate limiting, auditing, logging, and user support** without exposing credentials or enabling denial-of-service against real users.
8. Write **MockMvc, WebTestClient, and end-to-end browser** tests covering response uniformity, usability, and side channels.

## 1. What Can a Small Flaw in an Error Message Reveal?

Suppose an application at https://accounts.example.com allows email-and-password login. Both cases below must be rejected:

~~~text
Case A: nobody@example.test      + any password
Case B: existing@example.test    + wrong password
~~~

If the application returns two different responses:

~~~http
HTTP/1.1 404 Not Found
Content-Type: application/json

{"error":"EMAIL_NOT_REGISTERED"}
~~~

and:

~~~http
HTTP/1.1 401 Unauthorized
Content-Type: application/json

{"error":"INCORRECT_PASSWORD"}
~~~

then an unauthenticated caller can tell **which emails already have an account**. They do not need the password; they just compare outcomes.

This risk is commonly called **account enumeration** or **username/email enumeration**. It can serve as reconnaissance for targeted phishing, password spraying, credential stuffing, harassment, or inferring whether a person uses a sensitive service.

### 1.1. Why Is "Unauthenticated" Still a Security Boundary?

A public endpoint like POST /login must allow unauthenticated users to submit credentials. However, **being allowed to send a request** does not entitle the sender to learn:

- Whether a specific email is registered.
- Which accounts are locked, disabled, unverified, or under fraud review.
- Whether a user has admin rights or belongs to a specific tenant, organization, or group.
- Whether an account uses password login, social login, SSO, or which MFA method.
- Recovery email addresses, phone numbers, or devices linked to someone else.
- Last login timestamp, failure counts, or password reset history.

Those details may belong to **someone who has proven ownership of the account** or authorized support staff, but **must not appear merely because a username was typed into a form**.

### 1.2. Trust Boundary Model

~~~mermaid
flowchart LR
    A["Unauthenticated browser / HTTP caller"] --> L["POST /login"]
    L --> CS["Spring Security: CSRF + auth pipeline"]
    CS --> P["AuthenticationProvider / user store"]
    P --> D{"Verification outcome"}
    D -->|Bad credentials| G["Failure handler: generic public response"]
    D -->|Restricted account| G
    D -->|Account not found| G
    D -->|Eligible| S["Authenticated session / MFA flow"]
    D --> T["Controlled internal audit"]
    G --> A
~~~

**Two information paths must remain distinct**: the path to an untrusted caller reveals only what is needed to proceed; the internal audit path preserves diagnostic detail under strict access control, retention, and personal-data limits.

### 1.3. Generic Public Messages Do Not Mean Merging Backend Outcomes

The backend still needs to distinguish:

- Account not found.
- Password mismatch.
- Account locked/disabled/expired.
- Credentials expired.
- Database or IdP connectivity errors.
- Rate-limit policies.
- Missing/invalid CSRF token.

**Never remove these internal checks.** The goal is to **normalize what is disclosed to untrusted callers**, while authentication conditions, permissions, and operational handling remain exact.

## 2. Account Enumeration Through More Channels Than a Message String

A system can show the exact same message "Invalid credentials" and still leak via other differences.

### 2.1. Map of Disclosure Channels

| Channel | Example leak | Impact |
| --- | --- | --- |
| **Response body text** | "Email does not exist" vs "Wrong password." | Guessing account existence. |
| **HTTP status** | 404 for missing user, 401 for existing user. | Enumerating accounts without reading body. |
| **JSON error code** | USER_MISSING vs PASSWORD_BAD sharing identical messages. | Clients infer status from the code. |
| **Redirect/Location** | /register when user missing; /login?locked=1 when user exists. | Distinguishing via URL or history. |
| **Headers** | One failure class adds custom headers, challenges, or different Set-Cookie. | Metadata side channel. |
| **Body length/type** | Error page noticeably larger only when account exists. | Classifying outcomes by response size. |
| **Response timing** | Missing user returns immediately; existing user runs expensive password hashing. | Timing-based enumeration. |
| **Rate-limit/lockout** | 429 only when username exists and has repeated failures. | Guessing accounts from throttle state. |
| **Outbound email/SMS** | Reset UI displays "Email sent" only when user has an account. | Inference via UI or workflow. |
| **Account registration** | "This email is already in use" before verifying ownership. | Exposes membership data. |
| **SSO/MFA/invitation** | "This account uses IdP X" or "phone ending in 1234" pre-auth. | Exposes auth mechanisms and identity data. |
| **Frontend telemetry** | Logging usernames, internal error codes, or exception names to analytics. | Leakage into third-party systems. |

Attackers can **compare multiple signals together**. Changing only the on-screen wording while keeping branching statuses, error codes, or redirects is usually insufficient.

### 2.2. Example: Changing Text While Leaking Through Error Codes

Avoid returning:

~~~json
{"code":"UNKNOWN_USER","message":"Unable to sign in."}
~~~

for missing emails and:

~~~json
{"code":"WRONG_PASSWORD","message":"Unable to sign in."}
~~~

for existing emails. Even though users see identical prose, any client or Network-tab inspector can separate the states.

A better public contract for **invalid credentials or unverified account states** is:

~~~http
HTTP/1.1 401 Unauthorized
Content-Type: application/json; charset=UTF-8
Cache-Control: no-store

{"code":"LOGIN_FAILED","message":"Unable to sign in with the provided credentials."}
~~~

This is an **illustrative contract**, not a mandate to use this exact wording or HTTP status in every app. For **HTML form login**, Spring Security typically **redirects to /login?error** instead of returning JSON 401. Either way, responses must be uniform across causes that **should not be disclosed**.

### 2.3. Differences in Response Timing

A hand-rolled authentication flow can fall into this trap:

~~~text
If user is not found:
    return error immediately in a few milliseconds

If user is found:
    compute CPU-intensive BCrypt/Argon2 password hash
    then return error
~~~

Callers can measure timing over repeated trials and spot a systematic difference.

Defensive principles:

- Never take a branch that **skips password verification entirely** only for non-existent users if that creates a measurable gap.
- Prefer standard Spring Security **AuthenticationProvider/PasswordEncoder** implementations that mitigate observable differences; if custom-built, ensure failure paths take comparable password-verification cost.
- Test timing across **multiple trials in a test environment**, never drawing conclusions from a single network call.
- Do not rely on a fixed sleep as a "silver bullet": system load, caches, dependencies, and concurrency still introduce variance, and sleeps can increase DoS exposure.
- Never promise "strictly constant-time HTTP responses"; aim to **reduce exploitable discrepancies**, paired with rate limiting, monitoring, and credential protection.

### 2.4. Error Pages and Browsers Are Part of the Surface

A screen might display a generic message while HTML still:

- Renders the exception name or username inside comments/debug elements.
- Inserts unescaped error messages from query parameters into the DOM.
- Redirects to **/login?reason=ACCOUNT_LOCKED**.
- Fires analytics events carrying **email/password** or internal reason fields.
- Returns different responses for **Accept: text/html** versus **application/json**.

Inspect **Network, rendered DOM, headers, redirects, and logs/telemetry**, not just the final screen.

## 3. Designing User Messages: Clear Without Over-Disclosing

### 3.1. Core Rule

Before the user proves ownership of an account, prefer **one generic message for errors related to account existence, credentials, or sensitive account status**.

Example for form login:

> Unable to sign in with the provided credentials. Please check your details or use account recovery.

Instead of:

> Email does not exist. Please register a new account.

Or:

> That email exists, but the password is wrong. The account is locked after three attempts.

The generic message should offer a **reasonable next step**, such as re-checking details, using forgot-password recovery, or contacting official support. Avoid overly vague messages that leave real users stuck.

### 3.2. States Grouped at the Public Boundary

| Internal authentication outcome | Pre-authentication message | System handling |
| --- | --- | --- |
| User/email does not exist | Generic login failed message. | Audit/throttle per policy; create no principal. |
| Wrong password | Generic login failed message. | Track password failure; create no principal. |
| Account disabled | Generic message before ownership is proven. | Keep account disabled; support via verified channel. |
| Account locked | Generic message or risk-assessed notice policy. | Apply lockout/throttle; avoid turning status into an oracle. |
| Credentials expired | Do not disclose sensitive status before appropriate verification. | Once identity is verified, route to secure password update flow. |
| Unverified email | Do not automatically reveal registered email from login screen. | Use out-of-band verification per policy. |
| Right password, MFA required | Can show MFA step after password factor is verified. | Do not grant full access before MFA completes. |
| Auth/IdP service unavailable | Temporary service unavailable message. | May return appropriate 503/5xx and log incident internally. |

**Never mask infrastructure outages as "wrong password" to hide operational issues.** When authentication cannot run due to a dependency failure, reflect a safe **service error**, avoiding both misleading users and corrupting telemetry.

### 3.3. When Can More Specific Information Be Shown?

Disclosure can increase once **strong proof of account ownership** is established. For example:

- After the password is verified, prompt to complete MFA.
- After the user signs in or verifies email/phone, show that a password update is required.
- Inside an authenticated dashboard, explain restricted permissions or upcoming session expiration.
- Authorized support staff following identity verification procedures can view additional details.

**A client-entered username/email is not proof of account ownership.** Evaluate assurance at every step, especially with SSO, passkeys, or passwordless flows.

### 3.4. UX That Helps Legitimate Users Without Creating an Oracle

You can improve usability by:

- Resetting the password field cleanly for retries while **never echoing entered passwords into HTML responses, URLs, or logs**.
- Retaining the username/email in client form state if UX and privacy allow; never reflect unescaped input.
- Offering **"Forgot password?"** or **"Need help?"** links identically whether an account exists or not.
- Enforcing consistent messages and attempt limits without leaking account existence.
- Supporting localization and accessibility with form-linked alerts via **role=alert** or equivalent.
- Letting password managers work naturally with username/password fields rather than breaking them with insecure UI tricks.
- Providing a bound workflow for MFA once needed without exposing account existence up front.

### 3.5. Never Return Passwords, Sessions, or Internal Exceptions

An error response must never contain:

~~~json
{
  "password": "example-secret",
  "sessionId": "opaque-session-id",
  "exception": "org.example.auth.UserAccountLockedException",
  "existingEmail": "existing@example.test",
  "hash": "$2a$12$..."
}
~~~

This is an **example of prohibited client-facing content**, illustrating types of data to strip. Even in debug setups, never pass exception objects, stack traces, password hashes, or session IDs into login endpoint responses.

## 4. Distinguishing HTTP Codes Without Turning Statuses into an Oracle

No single rule forces every application to return the exact same status for every error category; design around **error class** while **never distinguishing sensitive account states within the same class**.

| Scenario | Appropriate response | Avoid |
| --- | --- | --- |
| Form login bad credentials | **302 redirect to /login?error** or equivalent contract. | Different redirect paths based on user existence. |
| API login bad credentials | **401 Unauthorized** with generic error code. | 404 for missing user, 401 for wrong password. |
| POST login missing/bad CSRF token | Typically **403 Forbidden** from CsrfFilter. | Merging with password errors and disabling CSRF for convenience. |
| Rate-limited request | **429 Too Many Requests**, Retry-After if applicable. | Returning 429 strictly for real accounts in an observable way. |
| Authentication dependency down | **503 Service Unavailable** or appropriate 5xx. | Turning into fake 401 "wrong password" causing useless retries. |
| API requires auth, missing session/token | **401** or redirect per client contract. | Revealing any account status on unauthenticated calls. |
| Authenticated principal lacks resource permission | **403 Forbidden** (or 404 resource-hiding policy in some APIs). | Using permission errors to leak other accounts pre-auth. |
| Syntactically malformed input (not existence) | **400 Bad Request** per contract. | Implying a well-formed email corresponds to an account. |

### 4.1. 401 vs 403 During Login

- **401** generally indicates missing authentication or invalid credentials, especially in APIs. HTTP Basic/Bearer schemes have dedicated **WWW-Authenticate** header rules/challenges.
- **403** generally means the request was understood yet refused; **missing/invalid CSRF** in Spring Security can yield 403 before password checking even runs.
- **Default Spring Security HTML formLogin** typically **redirects on failure**, so a failed POST returns 302 to the login error page. That is fine for browser forms, though redirect chains still need inspection.
- **429** helps throttle traffic, yet if triggers/indicators differ between existing and non-existing usernames, throttling itself becomes an enumeration oracle.

Keep **equivalent responses across comparable credential failures**, without trying to collapse every CSRF failure, network failure, or outage into a single "wrong password" message.

### 4.2. Avoid Accidentally Returning Login HTML to an API Call

An SPA calls POST /login and gets a final 200 status after a **302 redirect to /login?error**. If frontend code only checks response.ok, it may assume **login succeeded** even though the final body is the HTML login page.

For SPAs, agree on a clean contract such as **204 for login success, 401 + generic JSON for credential failures**, and check **GET /api/me** to verify the principal post-login. This is a design choice, not formLogin's default.

### 4.3. Never Leak Identifiers via URLs/Redirects

Avoid redirecting to:

~~~http
Location: /login?error=UNKNOWN_USER&email=existing@example.test
~~~

Even if the browser displays generic text, URLs persist in history, logs, analytics, screenshots, or Referer headers per browser policy. A safer target is:

~~~http
Location: /login?error
~~~

The target page must display a **static** message, never inferring account state from arbitrary client-supplied query parameters.

## 5. Spring Security Servlet: Safe Form Login and Failure Messaging

In **Spring Security 6.x on Spring MVC/Servlet**, **formLogin** invokes AuthenticationManager/AuthenticationProvider and delegates failures to an **AuthenticationFailureHandler**. Traditional HTML forms typically redirect back to the login page with a generic alert.

### 5.1. FormLogin with a Single Failure Destination

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
class HtmlLoginSecurityConfig {

    @Bean
    SecurityFilterChain securityFilterChain(HttpSecurity http)
            throws Exception {
        return http
                .authorizeHttpRequests(auth -> auth
                        .requestMatchers("/assets/**", "/login", "/help/**")
                            .permitAll()
                        .anyRequest().authenticated())
                .formLogin(form -> form
                        .loginPage("/login")
                        .loginProcessingUrl("/login")
                        .failureUrl("/login?error")
                        .permitAll())
                .csrf(Customizer.withDefaults())
                .sessionManagement(session -> session
                        .sessionFixation(fixation ->
                                fixation.changeSessionId()))
                .build();
    }
}
~~~

This snippet assumes the app exposes **GET /login**, an AuthenticationProvider/UserDetailsService, and test credentials. **Default formLogin reads form parameters**, not JSON bodies. **POST /login still requires a CSRF token**; permitAll governs authorization, never bypassing CsrfFilter.

**failureUrl("/login?error")** sends all hidden credential/status failures to a single generic URL. Never route to /login?userMissing, /login?passwordBad, or /login?accountLocked based on account existence. With custom security chains, confirm the right chain handles /login.

### 5.2. Error Page Renders Only a Static Message

~~~java
import org.springframework.stereotype.Controller;
import org.springframework.web.bind.annotation.GetMapping;

@Controller
class LoginPageController {

    @GetMapping("/login")
    String login() {
        return "login";
    }
}
~~~

Thymeleaf template:

~~~html
<!doctype html>
<html lang="en" xmlns:th="http://www.thymeleaf.org">
<head>
  <meta charset="UTF-8">
  <title>Sign in</title>
</head>
<body>
  <h1>Sign in</h1>

  <p th:if="${param.error}" role="alert">
    Unable to sign in with the provided credentials.
    Please check your details or use account recovery.
  </p>

  <form th:action="@{/login}" method="post">
    <label for="username">Email or username</label>
    <input id="username" name="username" autocomplete="username">

    <label for="password">Password</label>
    <input id="password" name="password" type="password"
           autocomplete="current-password">

    <button type="submit">Sign in</button>
  </form>

  <a th:href="@{/help/password-reset}">Forgot password?</a>
</body>
</html>
~~~

The **th:if** expression checks the error parameter solely to toggle a static message. Never render exception messages, usernames, or account statuses directly into the page; nor should query parameters be treated as security proof that a login actually failed.

With Spring MVC/Thymeleaf integration, **RequestDataValueProcessor** typically injects the hidden CSRF parameter into POST forms using th:action. Inspect the **rendered HTML** in practice; if the token field is absent, fix token provisioning/rendering rather than **disabling CSRF**.

### 5.3. Never Output exception.getMessage to the Page

An anti-pattern:

~~~java
// NEVER do this in a public response.
String publicMessage = authenticationException.getMessage();
~~~

AuthenticationException may include provider details, account statuses, or messages varying per account. Even if a string looks generic today, it is not a privacy-guaranteed public API contract. Map outcomes to an **application-defined public error code**; keep detailed exceptions inside controlled internal channels.

Spring Security includes **SimpleUrlAuthenticationFailureHandler** for form-login failure redirects. Take care that custom code does not read stored exceptions from request/session and print them into HTML. Storing an exception internally for handling **never authorizes public disclosure**.

### 5.4. FormLogin Failures Differ from CSRF Failures

~~~text
POST /login, missing or invalid CSRF token
  → CsrfFilter rejects, typically 403
  → Never reaches AuthenticationFailureHandler

POST /login, valid CSRF but bad credentials
  → AuthenticationManager/Provider rejects
  → AuthenticationFailureHandler
  → Redirect /login?error or JSON 401 per contract
~~~

Diagnose CSRF errors via the session/token repository; never lump them into wrong-password errors and then disable CsrfFilter. Returning **different 401/403 codes across failure classes** does not cause account enumeration as long as neither class distinguishes user existence.

## 6. Spring Security Servlet: Uniform JSON 401 for SPAs

When an SPA makes fetch calls directly, HTML redirects are awkward. You can standardize on **204 for login success, generic JSON 401 for credential failures**, and **GET /api/me** to verify the principal post-login.

### 6.1. AuthenticationFailureHandler Returning a Generic Payload

~~~java
import java.io.IOException;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import org.springframework.security.core.AuthenticationException;
import org.springframework.security.web.authentication.AuthenticationFailureHandler;

final class JsonLoginFailureHandler
        implements AuthenticationFailureHandler {

    private static final String BODY =
            "{\"code\":\"LOGIN_FAILED\","
            + "\"message\":\"Unable to sign in with the provided credentials.\"}";

    @Override
    public void onAuthenticationFailure(
            HttpServletRequest request,
            HttpServletResponse response,
            AuthenticationException exception) throws IOException {

        // Never serialize exception details, username, or account status.
        response.setStatus(HttpServletResponse.SC_UNAUTHORIZED);
        response.setContentType("application/json;charset=UTF-8");
        response.setHeader("Cache-Control", "no-store");
        response.getWriter().write(BODY);
    }
}
~~~

The handler returns the **exact same status, code, and body** across credential and account-status failures that must not be distinguished pre-auth. Never echo usernames or exception classes. **Genuine infrastructure outages** can route to a generic service-failure branch (e.g., 503) driven by **incident type**, never account existence; avoid disguising a database outage as bad credentials.

### 6.2. SecurityFilterChain Configuration for SPAs

~~~java
import java.util.List;
import jakarta.servlet.http.HttpServletResponse;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;
import org.springframework.web.cors.CorsConfiguration;
import org.springframework.web.cors.CorsConfigurationSource;
import org.springframework.web.cors.UrlBasedCorsConfigurationSource;

@Configuration
class ServletSpaLoginSecurityConfig {

    @Bean
    SecurityFilterChain securityFilterChain(HttpSecurity http)
            throws Exception {
        return http
                .cors(Customizer.withDefaults())
                .authorizeHttpRequests(auth -> auth
                        .requestMatchers(HttpMethod.GET, "/csrf").permitAll()
                        .requestMatchers("/assets/**").permitAll()
                        .anyRequest().authenticated())
                .formLogin(form -> form
                        .loginProcessingUrl("/login")
                        .failureHandler(new JsonLoginFailureHandler())
                        .successHandler((request, response, auth) ->
                                response.setStatus(
                                        HttpServletResponse.SC_NO_CONTENT))
                        .permitAll())
                .csrf(Customizer.withDefaults())
                .sessionManagement(session -> session
                        .sessionFixation(fixation ->
                                fixation.changeSessionId()))
                .build();
    }

    @Bean
    CorsConfigurationSource corsConfigurationSource() {
        CorsConfiguration cors = new CorsConfiguration();
        cors.setAllowedOrigins(List.of("https://app.example.com"));
        cors.setAllowedMethods(List.of("GET", "POST"));
        cors.setAllowedHeaders(
                List.of("Content-Type", "X-CSRF-TOKEN"));
        cors.setAllowCredentials(true);

        UrlBasedCorsConfigurationSource source =
                new UrlBasedCorsConfigurationSource();
        source.registerCorsConfiguration("/csrf", cors);
        source.registerCorsConfiguration("/login", cors);
        source.registerCorsConfiguration("/api/**", cors);
        return source;
    }
}
~~~

This is an **alternative to the HTML form approach in section 5**; do not register two chains with overlapping matchers in the same application. A real app also needs an authentication provider, GET /csrf, GET /api/me, cookie settings, and API authorization.

**CORS** must allow **/csrf and /login**, not only /api/**. OPTIONS preflights normally omit session cookies and must pass CORS before auth filters can block them. Yet the actual POST /login still requires a valid CSRF token and valid credentials.

### 6.3. Pre-Login CSRF Token Endpoint for Anonymous Browsers

~~~java
import java.util.Map;
import org.springframework.http.CacheControl;
import org.springframework.http.ResponseEntity;
import org.springframework.security.web.csrf.CsrfToken;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
class PreLoginCsrfController {

    @GetMapping("/csrf")
    ResponseEntity<Map<String, String>> csrf(CsrfToken token) {
        return ResponseEntity.ok()
                .cacheControl(CacheControl.noStore())
                .body(Map.of(
                        "headerName", token.getHeaderName(),
                        "token", token.getToken()));
    }
}
~~~

Calling getToken() materializes deferred tokens per current Spring Security mechanics. An anonymous session may be created to hold the token; that is not user authentication. **Never publicly cache** CSRF responses, and never allow all origins with credentials to read them.

### 6.4. Frontend Submitting Form Parameters and Handling Statuses Correctly

~~~javascript
async function login(username, password) {
  const api = "https://api.example.com";
  const tokenResponse = await fetch(api + "/csrf", {
    credentials: "include",
    cache: "no-store"
  });
  if (!tokenResponse.ok) {
    showTemporaryLoginProblem();
    return;
  }

  const csrf = await tokenResponse.json();

  const response = await fetch(api + "/login", {
    method: "POST",
    credentials: "include",
    headers: {
      "Content-Type": "application/x-www-form-urlencoded",
      [csrf.headerName]: csrf.token
    },
    body: new URLSearchParams({ username, password }),
    redirect: "error"
  });

  if (response.status === 401) {
    showGenericLoginError();
    return;
  }
  if (!response.ok) {
    showTemporaryLoginProblem();
    return;
  }

  const me = await fetch(api + "/api/me", {
    credentials: "include",
    cache: "no-store"
  });
  if (!me.ok) {
    showTemporaryLoginProblem();
    return;
  }
  updateAuthenticatedUI(await me.json());
}
~~~

**showGenericLoginError, showTemporaryLoginProblem, and updateAuthenticatedUI** are frontend-implemented functions. Default formLogin expects **application/x-www-form-urlencoded**; JSON POSTs require a dedicated authentication filter/handler with matching CSRF checks.

After login, the pre-auth CSRF token may be cleared by **CsrfAuthenticationStrategy**; the frontend must fetch a fresh token before subsequent business POSTs. Never log passwords/tokens or embed credentials in URLs.

### 6.5. Public Error Codes Should Be Constrained

| Public code | Incident group | Display message |
| --- | --- | --- |
| **LOGIN_FAILED** | Credentials/account status that must stay hidden. | "Unable to sign in with the provided credentials." |
| **REQUEST_REJECTED** | Invalid request or CSRF token. | "Unable to process request. Please reload the page and try again." |
| **TOO_MANY_REQUESTS** | Policy-based throttling without creating an oracle. | "Too many attempts. Please try again later." |
| **SERVICE_UNAVAILABLE** | Temporary login dependency failure. | "Sign-in service is temporarily unavailable. Please try again later." |

Never return **UNKNOWN_USER, WRONG_PASSWORD, LOCKED_USER, or MFA_NOT_ENABLED** in public APIs before proving ownership. Responses within the same credential-failure class should share consistent Content-Type, Cache-Control, and schema.

## 7. Spring Security Reactive/WebFlux: ServerAuthenticationFailureHandler

**Spring Security WebFlux** uses **ServerHttpSecurity** and **SecurityWebFilterChain** instead of Servlet's HttpSecurity. When form login fails, the matching extension point is **ServerAuthenticationFailureHandler**.

### 7.1. Reactive Handler Returning Generic JSON

~~~java
import java.nio.charset.StandardCharsets;

import org.springframework.http.HttpStatus;
import org.springframework.http.MediaType;
import org.springframework.http.server.reactive.ServerHttpResponse;
import org.springframework.security.web.server.authentication
        .ServerAuthenticationFailureHandler;

import reactor.core.publisher.Mono;

final class ReactiveJsonLoginFailureHandler {

    static ServerAuthenticationFailureHandler create() {
        return (webFilterExchange, exception) -> {
            ServerHttpResponse response =
                    webFilterExchange.getExchange().getResponse();

            response.setStatusCode(HttpStatus.UNAUTHORIZED);
            response.getHeaders().setContentType(MediaType.APPLICATION_JSON);
            response.getHeaders().setCacheControl("no-store");

            byte[] body = (
                    "{\"code\":\"LOGIN_FAILED\","
                    + "\"message\":\"Unable to sign in with the provided credentials.\"}"
                    ).getBytes(StandardCharsets.UTF_8);

            return response.writeWith(Mono.just(
                    response.bufferFactory().wrap(body)));
        };
    }
}
~~~

This handler does not branch on UsernameNotFoundException, DisabledException, LockedException, or provider-specific messages. Public responses across the credential-failure class keep a **stable schema, status, and message**.

**This handler covers authentication failures only**, not CSRF rejections, CORS failures, or dependency outages. Handle those separately via the security chain and error contract rather than overwriting every exception with LOGIN_FAILED.

### 7.2. SecurityWebFilterChain Configuration

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.reactive
        .EnableWebFluxSecurity;
import org.springframework.security.config.web.server.ServerHttpSecurity;
import org.springframework.security.web.server.SecurityWebFilterChain;

@Configuration
@EnableWebFluxSecurity
class ReactiveSpaLoginSecurityConfig {

    @Bean
    SecurityWebFilterChain securityWebFilterChain(
            ServerHttpSecurity http) {

        return http
                .authorizeExchange(auth -> auth
                        .pathMatchers("/csrf", "/assets/**").permitAll()
                        .anyExchange().authenticated())
                .formLogin(form -> form
                        .authenticationFailureHandler(
                                ReactiveJsonLoginFailureHandler.create()))
                .csrf(Customizer.withDefaults())
                .build();
    }
}
~~~

This snippet assumes an authentication manager/provider and a reactive CSRF token endpoint exist. **Default form login success** may still redirect under active configuration; SPAs should customize **ServerAuthenticationSuccessHandler**/response contracts for non-redirect status codes rather than letting fetch follow redirects and mistake a 200 HTML page for success.

**Reactive failure handlers do not replace CSRF**: POST /login without a token can be rejected before the authentication failure handler runs. Test both separately with the same cookie/WebSession.

### 7.3. CORS Source for WebFlux SPAs

~~~java
import java.util.List;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.web.cors.CorsConfiguration;
import org.springframework.web.cors.reactive.CorsConfigurationSource;
import org.springframework.web.cors.reactive
        .UrlBasedCorsConfigurationSource;

@Configuration
class ReactiveLoginCorsConfig {

    @Bean
    CorsConfigurationSource corsConfigurationSource() {
        CorsConfiguration config = new CorsConfiguration();
        config.setAllowedOrigins(List.of("https://app.example.com"));
        config.setAllowedMethods(List.of("GET", "POST"));
        config.setAllowedHeaders(
                List.of("Content-Type", "X-CSRF-TOKEN"));
        config.setAllowCredentials(true);

        UrlBasedCorsConfigurationSource source =
                new UrlBasedCorsConfigurationSource();

        source.registerCorsConfiguration("/csrf", config);
        source.registerCorsConfiguration("/login", config);
        source.registerCorsConfiguration("/api/**", config);
        return source;
    }
}
~~~

Wire the source into **ServerHttpSecurity** for the SPA app:

~~~java
// Place inside the chosen SecurityWebFilterChain configuration:
http.cors(cors -> cors.configurationSource(corsConfigurationSource()));
~~~

Never mix **org.springframework.web.cors.reactive** with Servlet's UrlBasedCorsConfigurationSource. If CORS is managed at a gateway/edge or another WebFlux config, avoid overlapping or conflicting policies.

### 7.4. Avoiding Body Leaks During writeWith

WebFlux writes responses asynchronously, so handlers must return a **Mono<Void>** writing the response. Never call block() to wait for I/O in the request path. During exception handling, never write stack traces or raw AuthenticationExceptions into responses.

If the application defines a custom **WebExceptionHandler/ErrorWebExceptionHandler**, verify it **does not overwrite the generic response** with a detailed error page after the authentication failure handler responds. Also verify internal logs exclude form passwords and Authorization headers.

## 8. AuthenticationProvider and Response Timing

Limiting identity disclosure must be evaluated at the **AuthenticationProvider/UserDetailsService** level, not just inside the failure handler.

### 8.1. DaoAuthenticationProvider and UsernameNotFoundException

In Spring Security Servlet, **DaoAuthenticationProvider** uses UserDetailsService and PasswordEncoder. Exception branches can include:

- **UsernameNotFoundException** when UserDetailsService finds no user.
- **BadCredentialsException** when credentials fail.
- **DisabledException, LockedException, AccountExpiredException, CredentialsExpiredException** based on account status.
- Infrastructure exceptions when the user store/identity service is unreachable.

**AbstractUserDetailsAuthenticationProvider** offers **hideUserNotFoundExceptions** (commonly enabled by default) to translate user-not-found errors into a generic bad-credentials exception instead of exposing UsernameNotFoundException directly.

Important note: **hiding exception types does not automatically equalize response times or every branch in other layers**. Custom UserDetailsServices or AuthenticationProviders must be audited separately.

### 8.2. Do Not Create Early-Return Error Branches Yourself

A pseudo-code anti-pattern:

~~~text
user = findByEmail(request.email)

if user == null:
    return USER_MISSING immediately

if !passwordEncoder.matches(request.password, user.passwordHash):
    return WRONG_PASSWORD

return authenticated
~~~

Even if the frontend later maps both messages to LOGIN_FAILED, the "user not found" branch skips **password hash verification**, creating a measurable gap.

Prefer a **proven authentication provider** that mitigates user-not-found timing differences; if custom-built, ensure the failure path **does not intentionally skip all expensive work solely when an account is absent**. Dummy hashes used for missing accounts must match the real PasswordEncoder format rather than inventing malformed hashes that introduce new discrepancies.

### 8.3. Timing Evaluations Should Be Statistical

Timing is a **difficult side channel to eliminate completely** due to network jitter, caches, GC, databases, thread scheduling, load balancers, hash algorithms, and rate limiting.

A useful **staging** check:

1. Create at least two **test inputs**: an existing test account and a non-existent identifier.
2. For the existing account, intentionally submit a **wrong** password; never test with real user credentials.
3. For the non-existent identifier, use input of similar structure and length.
4. Supply valid CSRF tokens and sessions for both so you do not accidentally measure **403s from CsrfFilter**.
5. Send a **small, bounded batch of requests**, interleaving order while recording server-side latency.
6. Compare medians, distributions, and sub-step timings to check for repeatable divergence.
7. Account for cache warm-up, multiple instances, connection reuse, throttling state, and provider errors.
8. Fix the root cause in authentication branching or provider config; never slap arbitrary random sleeps over bugs.

Never apply a universal fixed threshold like "under 20 ms difference is safe"; confidence depends on your threat model and measurement setup.

### 8.4. Never Compare Passwords as Plain Strings

For passwords, use an appropriate **PasswordEncoder** and store **one-way password hashes** with strong cost parameters per current policy. Never store plaintext passwords, use `equals` against database strings, or invent custom crypto.

API-level verification example:

~~~java
import org.springframework.security.crypto.password.PasswordEncoder;

final class PasswordVerifier {
    private final PasswordEncoder encoder;

    PasswordVerifier(PasswordEncoder encoder) {
        this.encoder = encoder;
    }

    boolean verify(String rawPassword, String storedHash) {
        return encoder.matches(rawPassword, storedHash);
    }
}
~~~

This example is **not a complete AuthenticationProvider**; it does not handle user-not-found timing or account statuses. Real apps should use an integrated **AuthenticationManager/Provider** and configured PasswordEncoder while keeping internal distinctions out of public responses.

### 8.5. Do Not "Downgrade" Provider Outages to Hide Accounts

Suppose the database is unavailable. If the backend converts that failure into **BadCredentialsException**, the frontend shows "Wrong password" and prompts the user to retry repeatedly, risking account lockouts or lost work.

Provide a **generic public service error code** such as SERVICE_UNAVAILABLE without naming databases, IdP endpoints, stack traces, or specific users. Distinguishing **an unverifiable authentication outage** from **verified wrong credentials** is essential for reliable operations.

### 8.6. MFA, Account Lockouts, and Defense Costs

Locking accounts after repeated failures helps curb brute force, yet can also be abused to **lock out legitimate users** or create enumeration oracles through status differences.

Balanced practices:

- Rate limit across **multiple signals** (IP, device, session, normalized identifier, risk) with plans for distributed attacks.
- Never return "this account is locked" solely from an unauthenticated identifier when privacy policy requires hiding status.
- Design step-up challenges or ownership-channel verification to minimize disruption for legitimate users.
- Prevent attackers from locking accounts indefinitely without recovery paths and monitoring.
- Never store/display **an account's failure count** before ownership is proven.
- Never treat MFA or CAPTCHA as replacements for generic failure messages and credential verification.

## 9. CSRF, Sessions, and Browsers: Do Not Misdiagnose Login Failures

In cookie/session-based applications, POST /login is an **authentication-state-changing action**. Even unauthenticated browsers need a CSRF token under protected form login.

### 9.1. GET /login and POST /login

~~~text
GET /login
  → Login page can issue CSRF token for anonymous session

POST /login + token
  → CsrfFilter verifies request
  → AuthenticationProvider verifies credentials/account
  → AuthenticationFailureHandler on bad credentials
     or authentication success + session strategy when valid
~~~

A POST missing a CSRF token is rejected **before** password evaluation. Thus a CSRF 403 does not cause account enumeration when all usernames are equally blocked; meanwhile, the app should still guide users cleanly to reload the form.

### 9.2. Do Not Use CORS as an Authentication Filter

- **Same-Origin Policy (SOP)** restricts JavaScript from reading cross-origin data in browsers.
- **CORS** is a server policy declaring which origins' JavaScript may read cross-origin responses and send browser-controlled requests.
- **CSRF tokens** verify unsafe browser requests using auto-attached credentials against a repository.
- **Authentication** establishes the principal.
- **Authorization** enforces resource permissions.

CORS **does not stop all form POSTs**, does not block direct HTTP clients, and does not verify passwords. Likewise, returning an exact **Access-Control-Allow-Origin** does not prevent login error responses from leaking account existence to allowed origins or non-browser clients.

### 9.3. Cookies and Multiple Tabs

Design session cookies with **Secure, HttpOnly, SameSite, and appropriate Path/Domain**. Use the **__Host-** prefix when Secure, Path=/, and no Domain hold:

~~~http
Set-Cookie: __Host-APPSESSION=opaque; Path=/; Secure; HttpOnly; SameSite=Lax
~~~

Secure/HttpOnly cookies protect sessions rather than directly solving enumeration. One tab may log in/out and rotate the session cookie while another tab holds stale UI state. After successful login, old CSRF tokens may be cleared/rotated; the frontend must fetch a fresh token before business POSTs.

Never invalidate an active authenticated session solely because **an unattributed credential-error request** arrived without a clear policy; if an endpoint supports account switching or re-authentication, model state transitions and CSRF/session lifecycles explicitly.

### 9.4. Notes on 403, 401, and Redirects

| Browser sees | Likely meaning | Do NOT do |
| --- | --- | --- |
| 403 before reaching provider. | Missing/wrong CSRF token. | Disable CSRF site-wide. |
| 401 JSON on bad credentials. | API AuthenticationFailureHandler. | Return per-account exception details. |
| 302 to /login?error. | Form login failure per HTML contract. | Use status-specific query parameters. |
| 401 from /api/me after login attempt. | No authenticated session or cookie omitted. | Conclude the email does not exist. |
| OPTIONS /login returns 401/403. | Preflight blocked by CORS/auth/gateway. | Force cookies onto OPTIONS or skip credential checks. |
| Fetch throws CORS error. | Browser blocked from reading response. | Assume server never processed request or auto-retry endlessly. |
| Login succeeds, next POST gets 403. | Pre-login CSRF token was cleared. | Persist old tokens in localStorage forever. |

### 9.5. Cookie/CSRF Repositories in SPAs

If an SPA uses **HttpSessionCsrfTokenRepository**, exposing GET /csrf for credentialed browser requests works cleanly. If using **CookieCsrfTokenRepository** with JavaScript reading XSRF-TOKEN, account for **raw tokens vs XOR-masked tokens** in Spring Security 6; the request handler must match what the frontend sends.

**Never set HttpOnly=false on the session cookie just because the frontend needs a CSRF token.** A JS-readable CSRF cookie and a session ID cookie play distinct security roles.

## 10. Password Reset, Registration, and Invitations: Enumeration Does Not Stop at /login

A product with generic login messages can still leak its user list if **/forgot-password**, **/register**, or **/invitation/status** vary responses by account existence.

### 10.1. Forgot Password: Same Message for Every Valid Email Format

A leaky design:

~~~text
POST /forgot-password with non-existent email
  → 404 "Account does not exist"

POST /forgot-password with existing email
  → 200 "Password reset email sent"
~~~

A better contract for **syntactically valid** requests:

~~~http
HTTP/1.1 202 Accepted
Content-Type: application/json; charset=UTF-8
Cache-Control: no-store

{"message":"If this address can be used for recovery, instructions will be sent through the registered channel."}
~~~

This does not mean sending emails to unregistered addresses. The server only sends **recovery links** to verified/registered addresses per policy, while **keeping public responses agnostic of existence**.

Even so, the API must prevent spam/abuse, enforce rate limits, and watch email-sending costs. If existing accounts **send email synchronously** before responding while missing accounts return immediately, identical status/body still has a **timing leak**. Use queues/async workflows and comparable handling, without promising strict constant time.

### 10.2. Reset Tokens Do Not Replace CSRF Tokens

A **password reset token** is sent via email or an ownership channel, has a short expiration, is purpose-bound, and is usually single-use. It **differs from the CSRF token** on a POST form.

When the user submits a new password:

- Verify the reset token is valid, unexpired, bound to the account, and unused.
- Keep reset tokens out of logs, analytics, Referer headers, or shared URLs.
- Validate new password strength and hash via a secure PasswordEncoder.
- Decide whether to revoke old sessions/refresh tokens after password reset.
- If the form uses auto-sent sessions/cookies, evaluate **CSRF** independently of the reset token.
- Never reveal identifier existence via reset-token error responses when privacy requires hiding it.

A reset link carrying a secret in its URL is sometimes part of recovery protocols, yet must minimize leaks via Referrer-Policy, caches, logs, analytics, and exchanging it into a secure reset session; never leak tokens to third-party sites.

### 10.3. Registration and Already-Existing Emails

Sign-up forms often report "Email already in use," helping real users while letting outsiders probe membership.

Options to weigh per product:

| Design | Advantage | Trade-off/risk |
| --- | --- | --- |
| **Immediate existence notice** | Simple UX. | Enables enumeration; unsuitable for sensitive services. |
| **Always accept request, verify via email** | Limits disclosure before caller proves email ownership. | More complex UX; needs rate limits/anti-spam. |
| **Unified "sign up or sign in" flow** | Can reduce branching responses. | Must carefully manage tokens, account linking, and session correlation. |
| **Public membership services** | Account existence may already be public. | Still must hide sensitive statuses, MFA, recovery emails, or credentials. |

**You cannot hide all existence signals** on a service with public user profiles; choose based on threat model, privacy duties, and UX. Even when public profiles exist, that never justifies leaking **whether a password was wrong, if an account is locked, or which SSO it uses**.

### 10.4. Invitations, Magic Links, and Passwordless Login

An endpoint like:

~~~text
POST /invite/lookup?email=person@example.test
~~~

returning "Invitation pending for Organization X" to anyone knowing the email can reveal personal-to-enterprise relationships.

For **magic links/passwordless login**, initial responses should avoid distinguishing whether an account exists if security policy requires it. Links/tokens must:

- Be time-limited, purpose-bound, and scope-controlled.
- Be delivered solely through verified ownership channels; never returned in public HTTP responses.
- Prevent replay or cross-browser login when protocol correlation is required.
- Never apply to another account merely because a client supplied a different email/username.
- Enforce rate limits and email/SMS sending quotas.
- Never expose full phone numbers or emails on unauthenticated UIs.

### 10.5. Account Linking Can Create Subtle Leaks

A user logs in via a social provider, and the system notices the email matches an existing local account. Responding with:

> This email already has a password account; please enter your password to link.

can reveal in certain flows that **the email holds an account on this app** to someone who has not yet proven ownership of that email.

Check whether the email is **provider-verified**, claim trustworthiness, linking consent, active user session, and re-authentication policies. Only link accounts after verifying these conditions, never automatically merging accounts based solely on matching email strings.

## 11. SSO/OAuth2/OIDC, MFA, and Sensitive States

### 11.1. Federated Login Also Has Failure Responses

In **OAuth2/OIDC login**, failures occur when:

- **state** does not match any pending authorization request.
- The authorization code is expired, already used, or substituted.
- **PKCE** verification fails.
- The **ID token** has an invalid issuer/audience/signature/nonce.
- The provider is temporarily down.
- The IdP user does not satisfy application policy.
- Account mapping/linking is rejected.

Never dump raw error_description, raw tokens, emails, subject IDs, tenants, or provider diagnostics into browser redirects.

A suitable public message is:

> Unable to complete sign-in through the selected provider. Please try again or contact support.

Internal audits should capture the exact protocol failure for investigation. **Never mask protocol errors by skipping state, PKCE, nonce, issuer, or audience checks** just to let logins succeed.

### 11.2. CSRF in OAuth2 Login Differs from a Form POST

In session-based username/password forms, a **CSRF token** binds the login request to a valid flow. In OAuth2 Authorization Code Flow, **state** binds the callback to the client/browser-initiated authorization request; **PKCE** binds the code to the verifier; and **nonce** binds OIDC ID tokens where applicable.

Never substitute OAuth2 state for CSRF tokens on business POSTs, nor demand arbitrary form CSRF tokens on GET callbacks when protocol state/correlation handles binding properly.

If an IdP uses **form_post response mode**, analyze SameSite cookies, the POST callback endpoint, CSRF matchers, and protocol verification specifically. Only grant a narrow CSRF exception to that protocol callback **when protected by full state/token validation**, never disabling CSRF site-wide.

### 11.3. When Can the MFA Step Be Disclosed?

Returning **"Account X has MFA enabled on phone ending in 1234"** upon receiving only a username discloses both account existence and phone details.

Once the user has **proven the password factor** or completed another trusted identification step, the app can advance to the specific MFA challenge per policy. Still:

- Never grant full session/permissions before MFA finishes.
- Never return TOTP secrets, recovery codes, or credential factors in client responses.
- Never trust client-supplied "mfaVerified=true" to skip the second factor.
- Early-stage error screens must still hide whether an account has MFA enabled.
- Avoid overly specific hints of recovery phone numbers/emails before proving ownership.
- Protect OTP and recovery flows against brute force/abuse independently.

### 11.4. Locked/Disabled Accounts: Operations vs Privacy

Support teams sometimes want an exact "Account is locked" message. Showing that to anyone typing an email enables enumeration.

A balanced strategy:

1. Before proving ownership, show a generic **"unable to sign in"** message.
2. When an account is restricted, send instructions via a **verified channel** when appropriate and spam-safe.
3. After strong verification or inside an authenticated dashboard, display detailed status as needed.
4. Internal audits keep the exact reason for operations under strict access control, never printed to untrusted clients.
5. Never make account lockouts an unlimited penalty triggerable by outsiders without recovery paths.

### 11.5. IdP or Tenant Lists Can Also Be Sensitive

A page taking an email and immediately saying "You must use Company Y's SSO" can reveal **which tenant or company owns that email**. In enterprise systems, **home realm discovery** improves UX yet requires privacy review.

Depending on the product:

- Reveal IdP choices only after ownership verification or trusted organization context.
- Use domain-based routing when enterprise identity is already public and the risk is accepted.
- Never equate organization/tenant lookup with system access permission.
- Rate-limit lookups, audit queries, and avoid revealing detailed membership to unauthenticated callers.

## 12. Rate Limiting, Bot Protection, and Logging Without Disclosing Identity

Generic messages are only one layer. Login endpoints also need traffic shaping, brute-force defense, and auditing without turning those controls into leaks.

### 12.1. Multi-Dimensional Rate Limiting

| Signal | Value | Risk if used alone |
| --- | --- | --- |
| **Client IP** | Throttles a source sending excessive requests. | NAT/shared IPs and botnets skew counts; proxy headers can be spoofed. |
| **Normalized username/email** | Detects password spraying against one account. | Throttling only existing users creates an enumeration/DoS oracle. |
| **Browser/session/device signal** | Correlates attempts sharing context. | Can be cleared/forged and carries privacy concerns. |
| **Network/ASN/risk score** | Classifies anomalous traffic. | False positives, hard to explain, requires data governance. |
| **Global/concurrency limits** | Protects auth service from overload. | Can impact legitimate users system-wide. |
| **Identity provider limits** | Protects upstream IdP/APIs. | Provider error payloads may vary per tenant/account. |

Applications need **recovery paths for legitimate users**, defenses against weaponized lockouts, and false-positive monitoring. Measure and tune thresholds continuously rather than setting arbitrary numbers and forgetting them.

### 12.2. Returning 429 Without Revealing Account Existence

A leaky pattern:

~~~text
If username has an account and failure count is high → 429
If username has no account                          → 401
~~~

Outsiders can exploit 429 as an **account-existence oracle**.

A better policy throttles based on **request source, normalized identifier, and independent risk**, keeping public responses free of account-existence confirmation. No single algorithm fits every product, so test thresholds and responses symmetrically across existing and non-existing accounts.

If returning **Retry-After**, ensure its value does not inadvertently expose the lockout state of a specific account.

### 12.3. CAPTCHAs and Challenges Are Also a Side Channel

If CAPTCHA appears only for registered emails or when a real user's failure counter hits a threshold, outsiders can guess account existence.

When CAPTCHA/challenges are needed, trigger them on **request risk or traffic signals** using permitted indicators; avoid varying public responses solely on account existence. Never treat CAPTCHA as a substitute for CSRF, PasswordEncoder, or MFA.

### 12.4. Logging: Diagnostic Detail Without Exposing Secrets

An audit record might look like:

~~~json
{
  "event": "AUTHENTICATION_FAILED",
  "resultCategory": "BAD_CREDENTIALS",
  "requestId": "test-request-id-42",
  "loginChannel": "FORM",
  "originCategory": "SAME_ORIGIN",
  "timestamp": "2026-11-26T08:00:00Z"
}
~~~

This is a **structural example**, not real production logs. Keep internal failure categories for operations, governed by RBAC, masking, retention, and personal-data protection rules.

**Never log**:

- Passwords, OTPs, recovery codes, or auth secrets.
- Full session IDs, CSRF tokens, or Bearer/refresh tokens.
- Raw Authorization, Cookie, or Set-Cookie headers.
- Password reset URLs containing tokens or OAuth authorization codes.
- Stack traces carrying sensitive data on unprotected log sinks.
- Plaintext usernames/emails when unnecessary for investigation or lacking proper data-handling basis.

If correlating attempts per identifier while avoiding plaintext storage, consider a **keyed HMAC** over the normalized identifier with managed key rotation and restricted access. **Unsalted plain hashes** of guessable email sets do not guarantee anonymity.

### 12.5. Spring Security Authentication Events

Spring Security publishes **authentication success/failure events** when wired properly. Applications can listen to these events to measure failure rates, spot trends, and feed audits.

Never forward raw AuthenticationException or Authentication objects to third-party analytics; they may hold principal metadata or provider details. Map strictly to a **restricted audit schema**, and avoid double-counting if both a failure handler and a listener record events.

### 12.6. Real Client IP Behind a Reverse Proxy

In production:

~~~text
Browser → CDN/WAF → Reverse proxy → Spring Security
~~~

External clients can inject **X-Forwarded-For, Forwarded, or X-Real-IP** headers. If the backend trusts them blindly, attackers can bypass rate limits, spoof others' IPs, or poison audits.

Configure a **trusted proxy chain**, strip/overwrite client-supplied forwarded headers at the edge, and derive host/scheme/IP solely from trusted hops. Spring Boot forwarding settings **do not prove a proxy is trusted**; enforce edge/network controls too.

### 12.7. Monitoring Failure Rates Without Exposing Identity

Operations dashboards can aggregate:

- Failed login rates by endpoint, auth path, or release version.
- 401/403/429/5xx counts over time and region without listing user emails.
- CSRF failures on POST /login and CORS preflight rejections.
- Password-spraying/credential-stuffing indicators by risk tier.
- UserDetailsService/IdP latency, password-hash latency, and rate-limiter activity.
- Success rate of real users completing recovery/MFA after failures.

Account-level metrics require strict access control and privacy governance; public or vendor dashboards must not list arbitrary identifiers.

## 13. Testing Servlet: Identical Public Output for Missing User and Wrong Password

The goal of testing is **ensuring account existence never alters the public response within the same login-failure class**. Scenarios must supply valid CSRF tokens so they reach the authentication provider instead of merely comparing CsrfFilter 403s.

### 13.1. Comparison Matrix to Cover

| Case | Credentials / state | Expected public response |
| --- | --- | --- |
| A | Well-formed email, **no account**. | Generic LOGIN_FAILED, JSON 401 or generic error redirect. |
| B | Existing account, **wrong password**. | Same response class as A. |
| C | **Disabled** account without proven ownership. | Account status hidden in public response per policy. |
| D | **Locked** account, unverified credentials. | Lock status not turned into a public oracle. |
| E | Valid user + right password. | Succeeds per flow, establishes expected authenticated principal. |
| F | Missing/invalid CSRF token. | Rejected by CsrfFilter; credentials unchecked and principal unchanged. |
| G | Identity store temporarily unavailable. | Safe service error, never faked as bad credentials. |
| H | Excessive requests per policy. | Throttled without leaking account existence. |
| I | JSON sent to default formLogin. | Matches form-parameter contract or returns safe request error. |

Cases A–D should compare **status, code, body, headers, and redirects**, alongside timing and rate-limit tests. Case E differs because the user proved valid credentials — never break valid logins trying to hide existence.

### 13.2. MockMvc: Missing Account vs Wrong Password

With Spring Security Test:

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.springframework.security.test.web.servlet.request
        .SecurityMockMvcRequestPostProcessors.csrf;
import static org.springframework.test.web.servlet.request
        .MockMvcRequestBuilders.post;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.web.servlet.MockMvc;
import org.springframework.test.web.servlet.MvcResult;

@SpringBootTest
@AutoConfigureMockMvc
class PublicLoginFailureMvcTest {

    @Autowired
    MockMvc mvc;

    private MvcResult failedLogin(String username) throws Exception {
        return mvc.perform(post("/login")
                .with(csrf())
                .param("username", username)
                .param("password", "definitely-wrong-test-password"))
            .andReturn();
    }

    @Test
    void unknownAccountAndWrongPasswordHaveSamePublicResponse()
            throws Exception {

        // Test fixture user known@example.test exists.
        MvcResult unknown = failedLogin("nobody@example.test");
        MvcResult wrongPassword = failedLogin("known@example.test");

        assertEquals(401, unknown.getResponse().getStatus());
        assertEquals(401, wrongPassword.getResponse().getStatus());

        assertEquals(
                unknown.getResponse().getContentAsString(),
                wrongPassword.getResponse().getContentAsString());

        assertEquals(
                unknown.getResponse().getContentType(),
                wrongPassword.getResponse().getContentType());

        assertEquals(
                unknown.getResponse().getHeader("Cache-Control"),
                wrongPassword.getResponse().getHeader("Cache-Control"));

        assertFalse(unknown.getResponse().getContentAsString()
                .contains("UsernameNotFoundException"));
    }
}
~~~

**Assumptions:** The test app uses **JsonLoginFailureHandler** from section 6, has fixture **known@example.test**, the test password is always wrong, and no differing throttle triggers between the two calls. If using **HTML formLogin redirects**, compare status, Location, and the **rendered final login HTML** across the same credential-failure class.

This test checks basic output equivalence, yet **does not disprove timing side channels, password-reset enumeration, or account-based throttling**. Add dedicated tests for those.

### 13.3. Testing CSRF Statuses Separately

~~~java
import static org.springframework.security.test.web.servlet.request
        .SecurityMockMvcRequestPostProcessors.csrf;
import static org.springframework.test.web.servlet.request
        .MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result
        .MockMvcResultMatchers.status;

// Inside a MockMvc-configured test class:
mvc.perform(post("/login")
        .param("username", "known@example.test")
        .param("password", "test-secret"))
    .andExpect(status().isForbidden());

mvc.perform(post("/login")
        .with(csrf().useInvalidToken())
        .param("username", "known@example.test")
        .param("password", "test-secret"))
    .andExpect(status().isForbidden());
~~~

Even with valid test credentials, **missing/invalid CSRF tokens must never create an authenticated principal** in session-based form login. When formLogin returns JSON 401 on bad credentials, this 403 test confirms **request protection** is distinct from **authentication failure**.

### 13.4. Testing Locked/Disabled Accounts Do Not Leak

Create **locked@example.test** or **disabled@example.test** fixtures in the test environment and attempt login without proven ownership per policy. Compare:

- HTTP status and Content-Type.
- Public error code/message.
- Location redirect.
- Headers such as WWW-Authenticate, Cache-Control, or custom error headers.
- Body size, rendered DOM, and auxiliary JSON fields.
- Absence of stack traces, exception types, or account status in the response.
- No change to authenticated principal or privileged session creation.

Also verify the provider still **blocks locked/disabled accounts from signing in**. Generic messaging must never bypass account status enforcement.

### 13.5. Testing Valid Credentials Is a Separate Requirement

A test user with valid credentials must pass authentication and receive the configured session/permissions, rather than "hiding existence" so aggressively that every login fails.

With MFA, passing the password step can place the user into an **MFA pending state** without granting full app permissions. Verify sensitive APIs stay blocked until the second factor passes.

### 13.6. Testing Login Failures Do Not Leak Credentials in Logs

Use a test logging appender or controlled staging observability to verify:

- Passwords, OTPs, session IDs, and CSRF tokens never appear in full.
- POST /login request bodies are not logged verbatim at proxies/WAFs/gateways.
- Internal events like ACCOUNT_LOCKED stay inside authorized audit channels, never public responses.
- Authentication events neither duplicate records nor attach raw principal credentials.
- Logs carry request/correlation IDs for tracing without encoding identifiers or account statuses.

## 14. Testing WebFlux and End-to-End Browser Behavior

### 14.1. WebTestClient: Both Credential Failures Must Share One Public Code

With SecurityWebFilterChain and ReactiveJsonLoginFailureHandler configured:

~~~java
import static org.springframework.security.test.web.reactive.server
        .SecurityMockServerConfigurers.csrf;

import org.springframework.http.MediaType;
import org.springframework.web.reactive.function.BodyInserters;

// webTestClient bound to the WebFlux test application.
// Test account known@example.test exists in fixtures.

webTestClient
    .mutateWith(csrf())
    .post().uri("/login")
    .contentType(MediaType.APPLICATION_FORM_URLENCODED)
    .body(BodyInserters.fromFormData(
            "username", "nobody@example.test")
            .with("password", "wrong-test-password"))
    .exchange()
    .expectStatus().isUnauthorized()
    .expectBody()
    .jsonPath("$.code").isEqualTo("LOGIN_FAILED");

webTestClient
    .mutateWith(csrf())
    .post().uri("/login")
    .contentType(MediaType.APPLICATION_FORM_URLENCODED)
    .body(BodyInserters.fromFormData(
            "username", "known@example.test")
            .with("password", "wrong-test-password"))
    .exchange()
    .expectStatus().isUnauthorized()
    .expectBody()
    .jsonPath("$.code").isEqualTo("LOGIN_FAILED");
~~~

This is an **illustrative snippet**, not a complete test class. It assumes WebFlux formLogin accepts form data and the handler returns JSON 401. Full uniformity checks should capture and compare **headers and the complete response body**, not just a single JSONPath code.

**WebTestClient.mutateWith(csrf())** is a spring-security-test helper; it **does not simulate full browser cookies/CORS/CSRF lifecycles**. Add multi-request integration tests with a cookie jar/WebSession to verify sessions and tokens.

### 14.2. Browser Conditions for Accurate Layer Testing

Suppose frontend https://app.example.com calls backend https://api.example.com.

In DevTools:

1. Open **Network** and enable Preserve log to see **OPTIONS, POST, and redirects**.
2. Verify GET /csrf succeeds with valid CORS and Cache-Control on the actual response.
3. Submit a non-existent identifier and dummy password; record status, body, headers, Location, and timing.
4. Submit an existing test account with a wrong password; compare public responses.
5. Check the UI renders the right message with no account status/exceptions in the DOM.
6. Inspect Cookie/Set-Cookie and any browser cookie-blocking reasons.
7. Test password reset, registration, and MFA discovery under the same account-existence rules.
8. Verify proxies/gateways do not log passwords or sensitive fields.
9. On a successful login, call GET /api/me to verify principal and session.
10. Verify logout clears sessions/credentials per policy rather than trusting UI state.

**Never use real people's credentials or unauthorized production accounts**. Perform side-channel testing only in staging or owner-approved environments with bounded traffic.

### 14.3. DevTools Checklist for Leakage Signals

| DevTools panel | Observe | Warning sign |
| --- | --- | --- |
| **Network → Status** | 401/403/302/429/5xx by error class. | Existing and non-existing accounts get different statuses in the same credential-failure class. |
| **Network → Headers** | Location, Cache-Control, custom error headers, Set-Cookie. | Header or redirect carries account status or email. |
| **Network → Response** | Final JSON/HTML, content length. | Message or internal error code varies by account. |
| **Network → Timing** | Latency across comparable test calls. | Non-existent accounts consistently return noticeably faster. |
| **Application → Cookies** | Session/CSRF cookies, Domain, Path, Secure, SameSite. | Mis-scoped cookie causes 403s mistaken for credential failures. |
| **Console** | CSP/CORS/Mixed Content logs. | Browser policy blocked login, yet UI claims email is unregistered. |
| **Sources/DOM** | Rendered error messages and data attributes. | Frontend hides account status via CSS while leaving it in the DOM. |
| **Network → Initiator** | Form submit/XHR/redirect chain. | Unintended automatic retries on bad credentials or duplicate calls. |

### 14.4. curl Inspects Responses, Not Full Browser Rules

In a test environment you own:

~~~bash
# Simulates preflight to the SPA login endpoint only.
curl -i -X OPTIONS "https://api.example.com/login" \
  -H "Origin: https://app.example.com" \
  -H "Access-Control-Request-Method: POST" \
  -H "Access-Control-Request-Headers: content-type,x-csrf-token"
~~~

To test **real credential errors**, you need a **valid CSRF token and cookie jar** matching the backend rather than sending tokenless POSTs and reading 403s. A test harness can persist cookies across GET /csrf and POST /login.

**curl does not enforce SOP, CORS, SameSite, or CSP like a browser**. It can spoof Origin/Sec-Fetch-Site freely, so those headers never authenticate non-browser HTTP clients.

### 14.5. Measuring Timing Side Channels Under Controlled Conditions

A test report should document:

- UserDetailsService/AuthenticationProvider and PasswordEncoder configurations.
- Target environment/version/instance, warm-up state, and background load.
- **Bounded** request counts and interleaved trial ordering.
- Latency distribution for non-existent users vs existing test accounts with wrong passwords.
- Whether rate limits, CAPTCHA, session invalidation, or caches influenced runs.
- Whether separate service branches exist per tenant, IdP, or record status.
- Mitigations: removing abnormal early returns, using standard providers, tuning session stores, fair rate limiting.
- Impact on real users and server capacity when adjusting password-hash cost or delays.

Saying "we added a 100 ms sleep" is insufficient proof of safety; examine empirical test data and the overall threat model.

### 14.6. Regression Testing After Changing AuthenticationProvider

When switching from a local user store to LDAP, SAML, OIDC, or a custom service, old tests may cover local username/password errors while missing new provider error payloads.

Add tests for:

- Provider unreachable/timeout.
- Unmapped user, inactive user, or unauthorized tenant.
- MFA pending/cancelled.
- State/nonce/PKCE mismatch on OIDC callback.
- SSO account-linking conflicts.
- Account deactivated after session creation.
- Password expiration or forced re-authentication.
- Proxy/CORS errors during callbacks/redirects.
- Localization across supported languages.

Never forward **raw error_description** values from an IdP into application HTML or JSON for unauthenticated browsers.


## 15. Troubleshooting Login Errors Without Opening New Disclosure Channels

A login error can stem from **authentication**, **CSRF**, **CORS**, **CSP**, **cookies/sessions**, **IdPs**, **proxies**, or **rate limiting**. Diagnosing the exact layer speeds up fixes and avoids "fixing" bugs by weakening security policies.

### 15.1. Symptom and Investigation Table

| Symptom | Layer to inspect | Resolution |
| --- | --- | --- |
| Missing email returns 404, existing email with wrong password returns 401. | Public failure mapping. | Standardize public credential error without distinguishing account existence. |
| Same message, different JSON error codes. | API error schema. | Unify public codes across hidden credential/status failures. |
| Same body, different redirects. | FormLogin failureUrl/handler. | Use one generic failure target; keep username/reason out of Location. |
| Existing accounts consistently take longer. | UserDetailsService, PasswordEncoder, cache. | Check early returns and password verification path; measure statistically. |
| 429 triggers only for real users. | Rate-limiting/lockout policy. | Design throttling without creating an account oracle. |
| CAPTCHA appears only for registered emails. | Bot/risk challenge. | Trigger on request risk rather than existence alone. |
| POST /login with right password returns 403. | CsrfFilter, session/token repository. | Check CSRF before diagnosing as credential errors. |
| SPA /csrf returns 401 pre-login. | Authorization matcher. | Permit anonymous token fetch; keep CSRF on POST login. |
| OPTIONS /login returns 401, no POST seen. | CORS/preflight/gateway. | Run CORS before auth with exact allowed origins/methods/headers. |
| Login POST succeeds on server yet frontend reports CORS. | Actual response CORS/redirects. | Check Network actual response and session state. |
| POST returns 302 to login page, then 200 HTML. | Form login redirect vs SPA fetch. | Agree on 204/401 contract or handle redirects explicitly. |
| Login succeeds, next business POST gets 403. | Stale pre-auth CSRF token. | Fetch fresh token; verify principal/permissions. |
| Username appears in error query string. | Redirect/logs/history/Referrer. | Never put identifiers into error Location/URLs. |
| Error form renders unexpected HTML/JS. | Output encoding/XSS. | Escape data, use safe template output, enforce CSP. |
| Forgot-password returns 200/404 by email. | Recovery enumeration. | Generic public response; send instructions only to verified owners. |
| Registration says "email already exists" on sensitive app. | Signup UX/privacy. | Switch to email-verification flow or document accepted risk. |
| OIDC error exposes email/issuer/token. | OAuth failure handler/callback. | Map to generic public error; log safely; keep state/token checks. |
| Locked user still gets logged in by UI. | AuthenticationProvider/account policy. | Enforce internal status checks; only generalize public messages. |
| Login breaks again after browser reload. | Cookie Secure/SameSite/Path, session store. | Network Cookies/Set-Cookie, session TTL, and reverse proxy. |
| Bug occurs on only one server instance. | Unshared user/session/CSRF store. | Check shared repository, secrets, and cache config. |
| Auth service outage shows "Wrong password." | Infrastructure exception mapping. | Return generic service error without faking credential mismatch. |
| Failed logins log raw request bodies. | Access/HTTP logging, WAF/APM. | Disable/mask credentials and sensitive headers. |
| Rate limit bypassed via X-Forwarded-For. | Trusted proxy chain. | Sanitize forwarded headers at the edge. |
| Login page embedded by external site. | CSP frame-ancestors/X-Frame-Options. | Set policy on HTML login responses, not just JSON APIs. |
| Login UI breaks after adding CSP. | script-src/form-action/connect-src. | Check HTML document CSP and allowlist legitimate targets. |

### 15.2. Diagnostic Order

1. Identify **origin, URL, method, content type, and security chain** of the request.
2. Check whether the browser actually sent POST or was blocked first by CSP/CORS/Mixed Content.
3. For POST /login, verify **valid CSRF token and matching session cookie**; otherwise, password validation never ran.
4. Inspect what **AuthenticationFailureHandler/ServerAuthenticationFailureHandler** returned and whether a redirect happened.
5. Compare **non-existent user** vs **existing user with wrong password** in tests: status, body, public code, headers, Location.
6. Check remaining branches: locked/disabled accounts, service outages, rate limits, MFA.
7. Measure timing and step breakdown in a test environment with bounded traffic.
8. Inspect frontend DOM, logs, and analytics for accidental exception or account leaks.
9. Audit **password reset, registration, and OIDC/SSO** for residual account-existence leaks.
10. Use controlled internal logs to find root causes and fix the right layer without loosening CSRF/CORS/auth.

### 15.3. HTTPS, HSTS, and Security Headers on HTML Login

A login page should enforce HTTPS and protective headers:

~~~http
Strict-Transport-Security: max-age=31536000
Content-Security-Policy: default-src 'self'; script-src 'self'; form-action 'self'; frame-ancestors 'none'; object-src 'none'; base-uri 'self'
X-Content-Type-Options: nosniff
Referrer-Policy: strict-origin-when-cross-origin
Cache-Control: no-store
~~~

**This is an illustrative policy**, not a copy-paste rule for every app. If the login page relies on legitimate IdP/partner scripts or form actions, adjust directives accordingly. Enable HSTS **includeSubDomains** only after inventorying HTTPS support across all subdomains. HSTS protects transport in policy-aware browsers; it **does not hide account existence** or replace CSRF.

CSP must be attached to the **HTML document response of the login/frontend page**. Configuring CSP solely on a cross-origin JSON API does not protect the HTML login page.

### 15.4. HTTP Firewall and Request Parsing

Spring Security's HTTP firewall, reverse proxies, or WAFs can reject malformed requests before the authentication provider runs — for example, unusual URL encoding, disallowed methods, or malformed headers. That **differs from credential failures** and must not be "fixed" by blindly disabling firewall rules.

If two layers parse paths, hosts, or methods differently, audit **HTTP request parsing, allowed paths, and proxy normalization**. Never use "frontend origin only" or "internal IP only" as a replacement for AuthenticationManager.

### 15.5. Supporting Users Without Disclosing Account Status

Safe user-support guidance:

- Ask users to verify the **official site URL** and double-check entered details.
- Point to **forgot password**, ensuring reset responses never confirm email existence.
- For SSO, link to the **official sign-in page** or organization selector using trusted context.
- When an account is restricted, deliver detailed guidance over a **verified channel**.
- Never ask users to send passwords, OTPs, backup codes, or session cookies to support.
- Never ask for screenshots showing Authorization, Set-Cookie, reset links, or sensitive data.
- Support agents must not disclose account status to callers who only provide a username/email.

The goal is not hiding every technical failure from users, but **giving the right level of detail strictly to verified owners**.

## 16. Case Studies: Limiting Identity Disclosure

### Scenario A — Missing Email vs Wrong Password

POST /login with a non-existent email returns "Email not registered"; a registered email with the wrong password returns "Wrong password." What is the issue?

**Answer:** **Account enumeration**. Unauthenticated callers can discover existing emails. Return one uniform public response across both credential-failure cases while keeping detailed reasons in access-controlled internal audits.

### Scenario B — Same Prose, Different HTTP Status

The backend returns "Unable to sign in" in both cases, yet uses status 404 when the email does not exist and 401 when the password is wrong. Is this safe?

**Answer:** No. HTTP status still differentiates outcomes. Check **status, JSON code, body, headers, and redirects** together, not just displayed text.

### Scenario C — Different JSON Error Codes

An SPA only displays "Login failed," yet the API returns UNKNOWN_USER for missing emails and INVALID_PASSWORD for existing ones. Does it still leak accounts?

**Answer:** Yes. Any client or Network-tab inspector can read the public error code. Return a unified **LOGIN_FAILED** code before account ownership is proven.

### Scenario D — Redirect Contains Account Status

Form login fails and redirects to /login?reason=LOCKED when locked, and /login?reason=BAD_PASSWORD when password is wrong. Is it safe if the UI ignores the reason parameter?

**Answer:** No. URLs, Location headers, browser history, logs, and analytics still disclose status. Redirect to a **single generic error URL** such as /login?error.

### Scenario E — User-Not-Found Responds Much Faster

A custom AuthenticationProvider returns immediately when no user is found, while running BCrypt when the user exists. Even with identical response bodies, can accounts be probed?

**Answer:** There is a **timing enumeration** risk. Audit the password verification path, use standard providers, and run statistical timing checks in tests; do not rely solely on a fixed sleep.

### Scenario F — Every Failure Returns 401, Including Database Outages

The identity store is unreachable, yet the backend always returns "Invalid email or password" to keep messages generic. Is that right?

**Answer:** Avoid masking infrastructure failures as bad credentials. Return **503 with a generic service message** without exposing databases or stack traces, and without differing by account existence.

### Scenario G — 429 Only for Real Users

A rate limiter increments a counter stored on the account record. Real emails hit 429 on the fifth attempt; missing emails always get 401. What is the risk?

**Answer:** **429 becomes an account-existence oracle**, and attackers can lock out real users. Apply multi-signal rate limiting with fair, DoS-resistant responses and throttling.

### Scenario H — CAPTCHA Appears Only for Registered Emails

The UI shows a CAPTCHA whenever the backend finds the account, while non-existent emails never trigger CAPTCHA. Is this a leak despite generic messages?

**Answer:** Yes. Triggering challenges differently signals existence. Base challenge triggers on request/traffic risk rather than account existence alone.

### Scenario I — No CSRF Token, POST /login Gets 403

A tester submits a missing email and an existing email with wrong password to POST /login; both return 403. The tester concludes anti-enumeration is airtight. Correct?

**Answer:** No. Both may have been **rejected by CsrfFilter before reaching authentication**, meaning account lookup was never tested. Supply valid CSRF tokens and matching sessions during tests.

### Scenario J — JSON POST Sent to Default formLogin

An SPA sends JSON username/password and receives the HTML login page. A developer claims that proves no matching account exists. Reasonable?

**Answer:** No. **Default formLogin reads form parameters**, not JSON. Check API contracts and redirect chains before inferring credential results.

### Scenario K — GET /csrf Returns 401

An SPA needs a pre-login token, yet the backend locks GET /csrf behind authentication. Users cannot log in. Should CSRF be disabled on POST /login?

**Answer:** No. Allow anonymous callers to obtain tokens from the proper endpoint while keeping CSRF on login. **Login CSRF** applies even before authentication.

### Scenario L — OPTIONS /login Lacks Cookies

Browsers send OPTIONS preflight, and the gateway returns 401 for missing session cookies. The team wants the browser to attach Cookie to OPTIONS. What should be done?

**Answer:** Configure **CORS before authentication** at the proper layer; preflights normally carry no session cookies. The actual POST must still pass CSRF and credential verification.

### Scenario M — Password Reset Returns 404 for Missing Email

The login API uses generic messages, yet /forgot-password returns 404 when the account does not exist. Is enumeration solved?

**Answer:** No. Recovery endpoints are another leak vector. Return a generic notice like **"If this address is registered, instructions will be sent"** and deliver messages only via valid ownership channels.

### Scenario N — Generic Reset Response, Differing Timing

For existing accounts, the server sends email synchronously before returning 202; missing accounts return immediately. What risk remains?

**Answer:** A **timing side channel** in the reset workflow. Use queued/async processing and controlled comparable execution paths, alongside abuse limits and performance monitoring.

### Scenario O — Registration Announces Email Already Exists

A service needing member privacy has a sign-up form telling anyone "This email already has an account." Should this UX stay?

**Answer:** This requires privacy evaluation. For sensitive services, use a **generic email-verification/registration flow** requiring callers to prove email ownership before receiving details.

### Scenario P — MFA Hint Shown Before Authentication

Entering just an email reveals the account enabled TOTP and has a recovery phone ending in 1234. Appropriate?

**Answer:** Avoid by default. This discloses account and factor metadata before proving ownership. Only display policy-approved details after sufficient verification.

### Scenario Q — Password Verified First, Then MFA Prompted

A user submits the right password and is prompted for OTP. Must MFA status be completely hidden at this stage?

**Answer:** Not necessarily. Once the password factor is verified, the app can present the MFA step per flow; **never grant full permissions before the second factor succeeds**.

### Scenario R — OIDC Failure Handler Prints Raw Exception

An OAuth2/OIDC callback is rejected due to state mismatch. The error page prints the entire exception, issuer, subject, and auth request URL. Appropriate?

**Answer:** No. Display a **generic provider-login failure message**, keeping protocol details in internal audits; always enforce state/PKCE/nonce/issuer/audience checks rather than dropping validation to hide errors.

### Scenario S — SSO Home Realm Discovery

Entering only an email causes an API to return the tenant/IdP name and managing organization. What is the risk?

**Answer:** Potential disclosure of **membership/organization**. Depending on domain publicity and UX needs, tie disclosure to trusted context or ownership verification, and rate-limit discovery.

### Scenario T — Account Locked Before Proving Ownership

Someone enters another user's email and sees "This account is locked due to suspicious activity." Should this be shown publicly?

**Answer:** Usually no. This is **account-state disclosure**. Keep public errors generic and deliver detailed guidance via a verified channel, while the backend continues blocking locked-account logins.

### Scenario U — Frontend Reflects Identifier via innerHTML

The login page renders the user-entered username inside an error message using unescaped innerHTML. Beyond enumeration, what vulnerability exists?

**Answer:** **DOM XSS** risk. Use textContent or auto-escaping template engines, never concatenate untrusted input into HTML, and enforce CSP on the HTML document.

### Scenario V — Analytics Logs Raw Request Body

AuthenticationFailureHandler returns a generic message, yet the gateway ships POST request bodies containing passwords to analytics. Are credentials safe?

**Answer:** No. Logging/telemetry is also a data boundary. Never persist passwords/OTPs/tokens, and restrict audit fields, access controls, and retention.

### Scenario W — IP Rate Limit Trusts Client X-Forwarded-For

Attackers rotate X-Forwarded-For on every request to evade rate limits. Root cause?

**Answer:** The backend trusts **unverified forwarded headers**. Sanitize headers at the proxy, trust only a verified proxy chain, and never rely solely on client-supplied IPs.

### Scenario X — MockMvc Tests with with(csrf()) All Pass

Login tests for missing accounts and wrong passwords both return 401 with code LOGIN_FAILED. Is enumeration guaranteed absent elsewhere?

**Answer:** Not yet. Also verify **bodies/headers/redirects, locked accounts, rate limits, timing, recovery/registration/SSO**, browsers, and production infrastructure. with(csrf()) only clears the CSRF filter.

### Scenario Y — Network Error Reported as Missing Account

The frontend catches all fetch errors and displays "Email not registered." What are the consequences?

**Answer:** It misleads users and fabricates account-existence claims. Distinguish **server authentication failures, CORS/network failures, and service outages**; never infer account state from fetch exceptions.

### Scenario Z — Generic Public Error, Detailed Internal Audit

The API returns LOGIN_FAILED for missing users, wrong passwords, and locked accounts; internal audits record reason codes under RBAC without credentials. Sound approach?

**Answer:** Yes, provided the system **still enforces account policies**, does not disguise outages as wrong passwords, restricts audit access, and verifies side channels. This follows **minimal public disclosure, sufficient internal diagnostics**.

## 17. Pre-Release Implementation and Testing Checklist

### 17.1. Public Login Error Contract

- [ ] **Missing user** and **existing user + wrong password** produce equivalent public messages.
- [ ] **Locked, disabled, expired, and unverified** states are disclosed only at evaluated trust/ownership levels.
- [ ] **HTTP status, public code, body, Location, and headers** do not branch on account existence within the same failure class.
- [ ] HTML form login uses one generic error URL, e.g., **/login?error**, without username/status query params.
- [ ] SPA uses a clear contract: generic credential failure, principal verification on auth success, separate service errors.
- [ ] Exception classes, stack traces, password hashes, user records, tenants, and MFA settings stay out of public responses.
- [ ] Authentication dependency outages are not disguised as **wrong password** when credentials were not verified.
- [ ] Public messages give clear next steps and support accessibility and localization.
- [ ] User input is output-encoded; never pass untrusted usernames/exceptions into innerHTML.
- [ ] Never treat an **error** query parameter as authorization proof or login state.

### 17.2. Spring Security Servlet

- [ ] Active SecurityFilterChain for GET/POST /login is verified, with no unintended overlapping chains.
- [ ] AuthenticationProvider/UserDetailsService accurately checks passwords, account status, and internal rules.
- [ ] **AuthenticationFailureHandler** maps hidden credential errors to an appropriate generic public response.
- [ ] For HTML forms, **failureUrl** does not distinguish account existence.
- [ ] For SPAs, JSON failure responses specify clear status, schema, body, and caching headers.
- [ ] **POST /login retains CSRF protection** with cookies/sessions; permitAll does not disable CsrfFilter.
- [ ] Login templates render real hidden CSRF tokens; missing/invalid tokens are rejected pre-auth.
- [ ] Session ID is protected against fixation on success; failures never grant an authenticated principal.
- [ ] **DaoAuthenticationProvider/PasswordEncoder** and user-not-found paths are evaluated for timing.
- [ ] Custom authentication never sets SecurityContext while skipping session strategies/persistence.

### 17.3. Spring Security WebFlux/Reactive

- [ ] Uses **SecurityWebFilterChain/ServerHttpSecurity**; never mixes Servlet classes.
- [ ] **ServerAuthenticationFailureHandler** returns a uniform public response on invalid credentials.
- [ ] WebSession and CSRF repository issue/resolve tokens properly for anonymous form login.
- [ ] Reactive Mono pipelines write responses cleanly without calling block() in the request path.
- [ ] OAuth2 login/redirects handle errors cleanly without serializing raw provider exceptions.
- [ ] If the SPA expects JSON on success, configure **ServerAuthenticationSuccessHandler** per contract rather than default redirect.
- [ ] WebFlux CORS source uses the reactive package with explicit allowed origins/methods/headers.
- [ ] WebTestClient verifies credential failures and CSRF failures separately.

### 17.4. Non-Login Flows

- [ ] **Forgot-password** never reveals account existence via public status, body, or redirect.
- [ ] Reset emails/SMS go only through valid ownership channels with anti-spam/rate limits.
- [ ] Reset tokens enforce expiration, purpose binding, anti-replay, and leak prevention in logs/Referrer.
- [ ] Registration clearly enforces an email-disclosure policy aligned with product privacy needs.
- [ ] Invitation and magic-link flows do not leak membership/tenant data beyond authorized scope.
- [ ] OIDC/OAuth2 callbacks enforce **state/PKCE/nonce/issuer/audience** validation without leaking exceptions/tokens.
- [ ] MFA challenges only reveal eligible factors after required proof of ownership.
- [ ] SSO tenant discovery is reviewed for organization and account-existence disclosure risks.
- [ ] Remember-me, token refresh, and account switching neither corrupt user state nor skip authentication checks.
- [ ] Auth state changes are tested across login/logout/sessions and multiple tabs.

### 17.5. Rate Limiting, Privacy, and Observability

- [ ] Throttles prevent outsiders from detecting real accounts via **429/Retry-After** or CAPTCHA appearance.
- [ ] Password-spraying/credential-stuffing defenses handle real traffic without allowing attacker-triggered indefinite lockouts.
- [ ] Legitimate users have valid recovery paths when hitting rate limits or lockouts.
- [ ] Client IPs come from a **trusted proxy chain**, never arbitrary X-Forwarded-For headers.
- [ ] Audits store internal resultCategory without raw passwords, tokens, session IDs, or excess personal data.
- [ ] Log access control, retention, encryption, and exports are enforced.
- [ ] Third-party telemetry never receives POST /login request bodies or raw exceptions.
- [ ] Metrics track 401/403/429/5xx, auth latency, CSRF errors, and IdP availability at safe aggregation levels.
- [ ] Correlation IDs never encode account existence, credentials, or sensitive state.
- [ ] No public "check if email exists" endpoint is added solely for frontend UX convenience at the expense of the threat model.

### 17.6. Browser and HTTP Protections

- [ ] Login pages run over HTTPS, with properly scoped **Secure/HttpOnly/SameSite/Path/Domain** cookies.
- [ ] HSTS is deployed with appropriate host scope; enable includeSubDomains only after verifying HTTPS across subdomains.
- [ ] HTML login pages carry CSP with **script-src/form-action/frame-ancestors**, not just JSON APIs.
- [ ] Error pages do not publicly cache session data; endpoints like GET /csrf enforce **no-store**.
- [ ] SPA CORS allowlists never reflect arbitrary Origins with credentials.
- [ ] OPTIONS preflights run before auth where needed; actual POSTs still pass CSRF/auth.
- [ ] Gateways, WAFs, HTTP firewalls, and Spring parse URLs/methods/headers consistently.
- [ ] Error responses never leak stack traces, framework internals, or account statuses via headers.
- [ ] Browser console/DevTools show no unintended third-party calls carrying usernames, passwords, or reset tokens.

### 17.7. Negative and Regression Testing

- [ ] **Known user + wrong password** and **unknown user + password** share the exact same public response class.
- [ ] Tests compare **status, body, public code, Content-Type, Cache-Control, and Location**.
- [ ] Locked/disabled accounts remain hidden prior to ownership verification per policy.
- [ ] Missing/invalid CSRF tokens return appropriate errors without creating authenticated principals.
- [ ] Valid credentials succeed, session fixation is defended, and API authorization works.
- [ ] Authentication dependency outages return safe service errors without leaking internal setup.
- [ ] Password reset, registration, invitations, and SSO are tested for enumeration across all entry points.
- [ ] Rate limiting, CAPTCHA, and lockouts do not form public username oracles.
- [ ] Staging timing tests run under controlled, bounded request budgets; never conclude from one measurement.
- [ ] MockMvc/WebTestClient verify public responses while browser tests verify cookies, redirects, CORS, and CSP.
- [ ] Multi-instance deployments and reverse proxies neither create account-dependent response differences nor drop CSRF/sessions.
- [ ] QA verifies logs, APM, and analytics exclude credentials and sensitive exceptions.

## 18. Key Takeaways

1. **Login failure messages form an information-disclosure boundary**, not merely UX copy. Unauthenticated callers have no automatic right to learn whether an email exists or what state an account is in.
2. **Account enumeration spans many channels**: messages, HTTP statuses, error codes, redirects, headers, body sizes, timing, CAPTCHAs, throttles, and reset/registration/SSO flows.
3. Across **non-existent usernames** and **existing usernames with wrong passwords**, prefer **one equivalent public response** in code/body/status/redirect within the same contract while keeping internal checks intact.
4. **Hiding account existence does not mean dropping account policies.** Locked accounts stay blocked; real IdP/database outages need internal diagnostics and appropriate service errors.
5. Evaluate **DaoAuthenticationProvider/PasswordEncoder** and response timing. Unifying exception messages alone does not eliminate timing channels, and fixed sleeps are not a complete cure.
6. In **Servlet**, use **AuthenticationFailureHandler** or formLogin's failureUrl for generic messages. In **WebFlux**, use **ServerAuthenticationFailureHandler** and ensure reactive responses never serialize exceptions.
7. **Cookie/session-based POST /login still requires a CSRF token**. CsrfFilter 403s differ from credential-failure 401s/redirects; **permitAll and CORS do not replace CSRF protection**.
8. SPAs need a clean frontend/backend contract: **401 LOGIN_FAILED** for bad credentials, **204 or a defined success contract** for valid login, and principal verification via a protected endpoint.
9. **Forgot-password, registration, magic links, invitations, MFA, and OIDC/SSO** need matching disclosure limits; fixing POST /login alone is not enough.
10. **Rate limiting and account lockouts** must curb brute force without turning 429/CAPTCHA into account-probing oracles or DoS vectors against real users.
11. **Internal audits can hold richer detail than public responses**, provided passwords, tokens, session IDs, and personal data are protected by access control, retention, and logging policies.
12. **Layered HTTP/browser defense** combines TLS/HSTS, cookie flags, CSP, CORS, CSRF, sessions, proxy/HTTP firewalls, and authorization; no single layer hides all sensitive data by itself.
13. **Core test:** both credential-failure cases produce equivalent public responses; invalid-CSRF calls never reach the auth provider; valid accounts sign in cleanly; no internal data leaks via network, UI, logs, or side channels.

## Guiding References

When implementing in practice, consult the **Spring Security Reference matching your project's version**; APIs, paths, and defaults may vary across versions:

- [Spring Security Reference — Servlet Form Login](https://docs.spring.io/spring-security/reference/servlet/authentication/passwords/form.html)
- [Spring Security Reference — Servlet DaoAuthenticationProvider](https://docs.spring.io/spring-security/reference/servlet/authentication/passwords/dao-authentication-provider.html)
- [Spring Security Reference — Servlet CSRF](https://docs.spring.io/spring-security/reference/servlet/exploits/csrf.html)
- [Spring Security Reference — Reactive Form Login](https://docs.spring.io/spring-security/reference/reactive/authentication/passwords/form.html)
- [Spring Security Reference — Reactive CSRF](https://docs.spring.io/spring-security/reference/reactive/exploits/csrf.html)
- [Spring Security Reference — MockMvc Security Testing](https://docs.spring.io/spring-security/reference/servlet/test/mockmvc/index.html)

**Closing principle:** Identify **who is asking, what ownership they have proven, and what information genuinely needs to be disclosed**. Grant further detail only upon matching trusted evidence; keep the rest inside security handling and internal audits.



